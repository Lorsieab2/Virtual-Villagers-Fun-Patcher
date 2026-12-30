"""The "Check for Updates" link sits at the top and opens the project's GitHub page.

This replaces a much larger file that tested a version-comparison machine: the
patcher used to query GitHub's API for the newest tag, parse both versions,
order prereleases below their final release, and handle every way a network
call can fail. The owner asked for the link to simply open a page instead,
which deletes all of that -- first the releases page, and now (the owner's
later request) the base GitHub repository, whose page shows the latest
release. The build version is printed under the link so the comparison is the
player's to make.

What still matters, and is checked here:

  * The link is at the TOP, beside the description, not in a footer.
  * It opens this repository's base GitHub page, exactly the owner's URL.
  * The build version is visible next to it, or the link tells the player
    nothing actionable.
  * Nothing in the module reaches the network any more, so the patcher cannot
    hang or fail on a check it no longer performs.
"""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI = ROOT / "src" / "vv_fun_patcher_gui.py"

sys.path.insert(0, str(ROOT / "src"))

from transparency import PATCHER_VERSION  # noqa: E402
from vv_fun_patcher_gui import RELEASES_PAGE  # noqa: E402

# The owner: the link goes to the base repository, not the releases page.
EXPECTED_RELEASES_PAGE = (
    "https://github.com/Lorsieab2/Virtual-Villagers-Fun-Patcher/"
)


class ReleasesLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = GUI.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def _imported(self) -> set[str]:
        names: set[str] = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names.add(node.module.split(".")[0])
        return names

    def test_it_points_at_the_repository_page_exactly(self) -> None:
        """The owner supplied this URL directly; a near-miss is not good enough."""
        self.assertEqual(RELEASES_PAGE, EXPECTED_RELEASES_PAGE)

    def test_the_link_exists_and_opens_that_page(self) -> None:
        self.assertIn('"Check for updates", self._open_releases_page', self.source)
        handler = next(
            node
            for node in ast.walk(self.tree)
            if isinstance(node, ast.FunctionDef)
            and node.name == "_open_releases_page"
        )
        opens = [
            node
            for node in ast.walk(handler)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "open"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "webbrowser"
        ]
        self.assertEqual(len(opens), 1, "the link must open exactly one page")
        self.assertIsInstance(opens[0].args[0], ast.Name)
        self.assertEqual(opens[0].args[0].id, "RELEASES_PAGE")

    def test_the_link_is_at_the_top_beside_the_description(self) -> None:
        """Not in a footer under the status box, which is where it started."""
        blurb = self.source.find("blurb_row = ttk.Frame(outer)")
        self.assertNotEqual(blurb, -1, "the description row is gone")
        link = self.source.find('"Check for updates"')
        self.assertNotEqual(link, -1, "the link is gone")
        status = self.source.find("status_box = ttk.LabelFrame(")
        self.assertNotEqual(status, -1, "the status box is gone")
        self.assertLess(
            link, status,
            "the link must be built before the status box, i.e. at the top",
        )
        self.assertLess(
            abs(link - blurb), 900,
            "the link must sit with the description, not elsewhere",
        )

    def test_the_link_is_underlined_at_the_users_own_font_size(self) -> None:
        """Adopted from the VF2 patcher, which hit both of these.

        Without the underline the link reads as static text beside the version
        number and gets reported as missing while it is on screen and working.
        And a hardcoded point size shrinks it on any setup where TkDefaultFont
        has been enlarged for readability, while every label around it stays
        large -- the opposite of making it noticeable. So the font must be a
        copy of TkDefaultFont with underline turned on.
        """
        start = self.source.find("def _folder_link(")
        self.assertNotEqual(start, -1, "the link helper is gone")
        end = self.source.find("\n    def ", start + 1)
        helper = self.source[start:end]
        self.assertIn('tkfont.nametofont("TkDefaultFont").copy()', helper)
        self.assertIn("link_font.configure(underline=True)", helper)
        # Scoped to the link helper on purpose: headings elsewhere pick a
        # deliberate size, and that is a separate question from links, which
        # must track whatever size the user reads at.
        self.assertNotRegex(
            helper,
            r"font=\(\s*[\"']",
            "the link must not hardcode a font family or point size",
        )

    def test_the_link_is_packed_to_the_right(self) -> None:
        self.assertIn('update_box.pack(side="right"', self.source)

    def test_the_build_version_is_shown_next_to_the_link(self) -> None:
        """Without it the link cannot tell the player anything useful."""
        self.assertIn("ttk.Label(update_box, text=PATCHER_VERSION)", self.source)
        self.assertNotEqual(PATCHER_VERSION.strip(), "")

    def test_the_old_footer_is_gone(self) -> None:
        self.assertNotIn("footer = ttk.Frame(outer)", self.source)

    def test_nothing_reaches_the_network_any_more(self) -> None:
        """A link cannot hang; a version check could.

        The point of going direct is that there is no request left to time
        out, be rate limited, or return malformed JSON.
        """
        self.assertNotIn("urllib", self._imported())
        for gone in (
            "LATEST_RELEASE_API",
            "fetch_latest_release_tag",
            "parse_version",
            "UPDATE_CHECK_TIMEOUT_SECONDS",
        ):
            with self.subTest(symbol=gone):
                self.assertNotIn(gone, self.source)

    def test_no_third_party_package_is_imported(self) -> None:
        """The README promises the patcher needs no third-party packages."""
        # The patcher's own modules; vv_save_backup (Back Up Saves) and
        # vv_tribe_rename (Rename Tribe) and vv_log_tools (Check / Repair
        # Logs) and vv_how_to_use (the "?" guides) are held to the same
        # promise below; patcher_files (where the patcher's own files go)
        # imports only the standard library.
        own = {"vv_fun_patcher", "transparency", "vv_save_backup", "vv_save_clock", "vv3_second_faction", "vv_tribe_rename", "vv_log_tools",
               "vv_log_additions", "vv_last_names", "vv_how_to_use", "patcher_files",
               "vv_genealogy", "vv_family_tree", "vv_gdiplus", "vv_line_colours", "vv_genealogy_window", "vv_tree_editor_tools",
               "vv_number_names", "vv_cut_names", "vv_save_layout", "vv_long_paths", "vv_repair_copies", "vv_move_old_names", "vv_memory_needs", "vv_move_to_save_folders", "vv_shorten_names", "vv_villager_info", "vv_relationships",
               "vv_log_decisions", "vv_log_contradictions", "vv_answered_questions",
               "vv_startup_questions", "vv_graves", "vv_lost_titles", "vv1_parents_restore",
               # Restore Heathen Masks (New Believers, the owner, 2026-11-22).
               "vv5_heathen_masks_restore",
               # Skin Tones: the tone table and rules, the patch-time tone pictures, the "?" preview (2026-11-28).
               "vv_skin_tones", "vv_skin_tone_art", "vv_skin_tone_preview",
               "vv_corrupt_skills", "vv_golden_child_revive", "vv5_heathen_ages", "vv5_heathen_top_up", "vv5_heathen_puzzles", "vv_reconcile", "vv_reconcile_view", "vv_titles_file", "vv_history_revision",
               "vv_original_look", "vv_misfiled_records", "vv_sex_changes",
               # Revive's snapshots made afterwards by Repair Saves & Logs (v1.35.101).
               "vv_revive_backfill",
               # Records for villagers gone from the Village History with none (the owner, 2026-12-06).
               "vv_missing_deaths",
               # Changes between saves recovered from the Village History (the owner, 2026-12-06).
               "vv_skill_changes",
               # Origins changes between saves recovered from the Village History (the owner, 2026-12-06).
               "vv_origins_changes_backfill",
               # Records the logs never had that the logs prove (the owner, 2026-12-06).
               "vv_log_retro_records",
               # The mask a Former Heathen rejoined with, given back by Repair (v1.35.98).
               "vv5_rejoined_masks",
               # The parents by their sex, put right by Repair (the owner, 2026-11-27; v1.35.101).
               "vv_parents_follow_sex",
               # New Believers' log words in both wordings, and the rewrite's role titles (Guardians of Isola, 2026-11-23).
               "vv_isolan_words", "vv_guardians_role_titles",
               # The Conception and Birth records the saved village never held (v1.35.97).
               "vv_not_kept",
               # The games' text bytes as Windows-1252 (every reader), and the games' fonts and the letters
               # the patcher makes for them (v1.35.87).
               "vv_game_text", "vv_font_glyphs",
               # Unicode 18.0: the character properties, grapheme clusters and normalization every version-
               # dependent check reads (v1.35.90).
               "vv_unicode18",
               # Long names: the whole name of a name longer than its field, and older logs' '?' names
               # rewritten by Repair Saves & Logs (v1.35.89).
               "vv_long_names", "vv_legacy_names",
               # Copy Player Slot (the owner, 2026-10-31) and its window.
               "vv_copy_slot", "vv_copy_slot_window",
               # Move Player Slot (the owner, 2026-11-22), the Copy Player Slot window's Move choice.
               "vv_move_slot",
               # Delete Player Slot (the owner, 2026-11-23), its Delete choice.
               "vv_delete_slot",
               # The Recycle Bin call every delete shares, paths too long for it refused (standard library only).
               "vv_recycle",
               # Backups (the owner, 2026-11-09): each backup's vital statistics and its window.
               "vv_backup_details", "vv_backup_details_window",
               "vv_vv2_totems", "vv_vv2_totem_store", "vv_tool_fonts",
               # The horizontal scroll bars every window's scrolling areas share (the owner, 2026-11-11).
               "vv_scrollbars",
               # Both scroll bars, always shown, on every window (the owner, 2026-12-12; tkinter only).
               "scroll_both",
               # A worker thread's queue, read on the window's own thread: workers never call Tk (tkinter only).
               "vv_tk_inbox",
               # Village Solidarity's numbers (the owner, 2026-11-17): the GUI reads its slider's strength from it.
               "vv_village_scores",
               # Village Solidarity and the games' own island events (the owner, 2026-11-20): the tag table.
               "vv_stock_event_solidarity",
               # Game Mechanics (the owner, 2026-10-22): its window, the page and each game's module,
               # found by name (importlib) and so listed here for the release zip.
               "vv_game_mechanics_window", "vv_game_mechanics", "vv_game_mechanics_vv1", "vv_game_mechanics_vv2", "vv_game_mechanics_vv3",
               "vv_game_mechanics_vv4", "vv_game_mechanics_vv5", "vv_game_mechanics_life", "vv_game_mechanics_counts",
               "vv_game_mechanics_farmers", "vv_game_mechanics_farmers_vv1", "vv_game_mechanics_farmers_vv2",
               "vv_game_mechanics_farmers_vv3", "vv_game_mechanics_farmers_vv4", "vv_game_mechanics_farmers_vv5",
               "vv_game_mechanics_death", "vv_game_mechanics_genetics", "vv_game_mechanics_catchup",
               "vv_game_mechanics_powers_vv5", "vv_game_mechanics_chances", "vv_game_mechanics_chances_vv1",
               "vv_game_mechanics_chances_vv2", "vv_game_mechanics_chances_vv3", "vv_game_mechanics_chances_vv4",
               "vv_game_mechanics_chances_vv5", "vv_game_mechanics_events", "vv_game_mechanics_events_vv1",
               "vv_game_mechanics_events_vv2", "vv_game_mechanics_events_vv3", "vv_game_mechanics_events_vv4",
               "vv_game_mechanics_events_vv5", "vv_game_mechanics_faith_vv5",
               "vv_game_mechanics_items_vv1", "vv_game_mechanics_items_vv2", "vv_game_mechanics_items_vv3",
               "vv_game_mechanics_items_vv4", "vv_game_mechanics_items_vv5", "vv_game_mechanics_parity",
               "vv_game_mechanics_hidden","vv_game_mechanics_hidden_vv1", "vv_game_mechanics_hidden_vv2",
               "vv_game_mechanics_hidden_vv3", "vv_game_mechanics_hidden_vv4", "vv_game_mechanics_hidden_vv5",
               "vv_game_mechanics_nursery",
               "vv_game_mechanics_tech_time",
               # More Island Events (the owner, 2026-11-12): the Aspiring Adventurer's text and its page entry.
               "vv_aspiring_adventurer", "vv_game_mechanics_adventurer",
               # ...and The Cave Explorers' (A New Home).
               "vv_cave_explorers",
               # ...and The Climb's (The Lost Children).
               "vv_the_climb",
               # ...and The Troubling Signs' (The Secret City).
               "vv_troubling_signs",
               # ...and Diving for Treasure's (The Secret City).
               "vv_diving_for_treasure",
               # ...and The Playful Dolphins' (The Tree of Life).
               "vv_playful_dolphins",
               # ...and The Mysterious Mask's (The Tree of Life).
               "vv_mysterious_mask",
               # ...and The Remembrance Ceremony's and The Rumblings' (all five games), with their page entries.
               "vv_remembrance_ceremony", "vv_the_rumblings", "vv_game_mechanics_ceremony",
               # More Children Behaviors (v1.35.97): its page lines.
               "vv_game_mechanics_children_play",
               # Isola Grand Event Collection (v1.35.97): its page entry.
               "vv_game_mechanics_collection",
               # No Safeguards for Island Events (v1.35.97): its page lines.
               "vv_game_mechanics_no_safeguards",
               # Player Events (v1.35.97): the patcher window's Player Events section.
               "vv_player_events_ui",
               # Stew Recipes (the owner, 2026-11-10): its window and its pages.
               "vv_stew_recipes_window", "vv_stew_recipes",
               # Skin Tones for Everyone (the owner, 2026-12-08): its window and its rules.
               "vv_skin_tones_window", "vv_skin_tones_everyone",
               # Heathen Tribe (the owner, 2026-12-27): its window and its page.
               "vv5_heathen_tribe_window", "vv5_heathen_tribe",
               # Custom Island Event Library (the owner, 2026-11-12): its window and the event format.
               "vv_cie_library_window", "vv_cie_graph",
               # Picture Studio (the owner, 2026-10-31): its window, the shared image code and each game's
               # renderer, found by name (importlib) and so listed here for the release zip.
               "vv_picture_studio", "vv_unicode_font", "vv_picture_image", "vv_pictures_common", "vv_pictures_carried", "vv_pictures_skin", "vv_pictures_vv1", "vv_pictures_vv2",
               "vv_pictures_vv3", "vv_pictures_vv4", "vv_pictures_vv5",
               # Its Text tab (the owner, 2026-11-01).
               "vv_pictures_text_tab", "vv_pictures_text", "vv_glyph_maker",
               # Picture Studio's Everything tab (the owner, 2026-11-01): the tab, the shared asset code, the JPEG
               # reader and each game's table, found by name.
               "vv_picture_studio_everything", "vv_pictures_assets", "vv_jpeg", "vv_assets_vv1", "vv_assets_vv2",
               "vv_assets_vv3", "vv_assets_vv4", "vv_assets_vv5",
               # Translations (the owner, 2026-11-01): the window, the game side and the shared file format.
               "vv_translations_window", "vv_translations", "vv_translation_format", "vv_translations_github",
               # The Picture tab's live preview scene (the owner, 2026-12-09).
               "vv_picture_preview",
               # The patcher's window and taskbar icon, the chosen game's own (the owner, 2026-12-09).
               "vv_patcher_icon",
               # Custom Save Folder (the owner, 2026-12-11): the copy's save folder and its window.
               "vv_save_folder", "vv_save_folder_window",
               # Custom Stuff: the lists and their window.
               "vv_custom_stuff", "vv_custom_stuff_window"}
        # The picture kit (src/picture_kit, a package copied from the Fish & Plant Tycoon Fix Patcher; its shipped
        # files are listed in build_release.py as src/picture_kit/...; numpy is optional and only tried there).
        allowed = set(sys.stdlib_module_names) | own | {"picture_kit"}
        self.assertIn('"src/picture_kit/filter_preview.py"', (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8"))
        self.assertEqual(self._imported() - allowed, set())
        # Every one of them ships in the release zip: a module the patcher imports but the zip leaves
        # out stops it the moment that feature is opened (vv_save_layout, the v1.35.64 previews).
        release = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        for module in sorted(own):
            with self.subTest(ships=module):
                self.assertIn(f'"src/{module}.py"', release)
        for module, may_import in (
            # Its game-speed changes replay each game's own speed routine (vv_save_clock), which
            # imports nothing of the patcher's.
            ("vv_save_backup", {"vv_save_clock", "vv3_second_faction", "vv_long_paths",
                                "vv_save_folder",    # the copy's save folder, the one resolver (Custom Save Folder, the owner, 2026-12-11)
                                "vv_save_layout"}),  # the log folders a player may move (moved logs; standard library only)
            ("vv_save_clock", set()),
            # Copy Player Slot: Rename Tribe's slot reading and name rule, Back Up Saves, the per-save layout;
            # function-level: the villagers as Last Names reads them, the refuse-if-running helper, the
            # shared Like and Dislike Words boundaries and The Lost Children's ElderTotems.dat.
            ("vv_copy_slot", {"vv_save_backup", "vv_save_layout", "vv_long_paths", "vv_tribe_rename", "vv_last_names",
                              "vv_log_tools", "vv_move_to_save_folders", "vv_vv2_totem_store",
                              "vv_genealogy_window"}),   # a copied tree named as the Family Tree Maker names it
            # Its window: the copy, the slot reading, and the GUI's grab and scrolled page (function-level).
            ("vv_copy_slot_window", {"vv_copy_slot", "vv_delete_slot", "vv_move_slot", "vv_save_backup",
                                     "vv_tribe_rename", "vv_fun_patcher_gui", "vv_tree_editor_tools",
                                     "vv_recycle"}),   # the Delete result's paths too long for the Recycle Bin
            # Delete Player Slot: Move's discovery, the repair copies' index, Back Up Saves, and the Recycle Bin
            # call it shares with the translations and the Custom Island Event Library.
            ("vv_delete_slot", {"vv_copy_slot", "vv_long_paths", "vv_move_slot", "vv_repair_copies", "vv_save_backup",
                                "vv_tribe_rename", "vv_recycle"}),
            # The Recycle Bin call: the standard library only, so every delete may import it.
            ("vv_recycle", set()),
            # Move Player Slot: Copy Player Slot's transforms, Back Up Saves, the per-save layout; function-
            # level: the villagers as Last Names reads them, the Repairs log, the shared words boundaries, the
            # Family Tree Maker's tree name.
            # The repair copies' index too (its lines follow a moved copy).
            ("vv_move_slot", {"vv_copy_slot", "vv_long_paths", "vv_repair_copies", "vv_save_backup", "vv_save_layout",
                              "vv_tribe_rename",
                              "vv_last_names", "vv_log_tools", "vv_move_to_save_folders", "vv_genealogy_window"}),
            # The patcher's data that names the village moves with a rename (function-level imports):
            # the answered questions' decisions, and The Lost Children's ElderTotems.dat.
            # ...and the one link test (vv_recycle.is_link), so a log note is never written through a junction.
            # ...and each log once, by its real path (vv_long_paths.unique_by_real), when two log folders are one.
            ("vv_tribe_rename", {"vv_save_backup", "vv_log_additions", "vv_log_decisions", "vv_vv2_totem_store", "vv_long_names",
                                 "vv_recycle", "vv_long_paths"}),
            ("vv_log_tools", {"vv_save_backup", "vv_log_additions", "vv_last_names", "vv_genealogy",
                              "vv_cut_names", "vv_save_layout", "vv_log_decisions",
                              "vv_repair_copies",      # the copies kept before repairs: short names, an index
                              "vv_log_contradictions",
                              # Check Saves & Logs' NOTE for older logs' '?' names (v1.35.89).
                              "vv_legacy_names",
                              # Check Saves & Logs' NOTE for corrupted skill values (v1.35.70).
                              "vv_corrupt_skills",
                              "vv_reconcile",          # the read-only reconciliation (2026-10-11)
                              "vv_answered_questions",  # a real answer is never asked again (v1.35.80)
                              "vv_number_names",       # numbers a looks change gave, taken off (v1.35.80 update)
                              # Repair's original looks proved by the logs (function-level, v1.35.85).
                              "vv_original_look",
                              # Repair's revival snapshots for those who left before them (function-level, v1.35.101).
                              "vv_revive_backfill",
                              # Repair gives back the mask a Former Heathen rejoined with (v1.35.98).
                              "vv5_rejoined_masks",
                              # ...and a Heathen's own mask, the checklist's next row (v1.35.98).
                              "vv5_heathen_masks_restore",
                              # the parents by their sex in the save, after the logs (v1.35.101)
                              "vv_parents_follow_sex",
                              # PATCHER_VERSION: the repair copies are named for the running build.
                              "transparency"}),
            # The parents by their sex (the owner, 2026-11-27): the logs and the Repairs log it reads and plans, and
            # (function-level) the save's villagers and per-villager files as Last Names reads them, the save layout
            # and A New Home's departed list.
            ("vv_parents_follow_sex", {"vv_log_additions", "vv_log_tools", "vv_last_names", "vv_save_layout",
                                       "vv1_parents_restore",
                                       # the Original Looks file re-keyed with the child (Codex, #887)
                                       "vv_original_look"}),
            # The original looks behind Change Appearance's Reset to original (v1.35.85): the per-save
            # files' places, and the logs and villagers its backfill reads (function-level).
            ("vv_original_look", {"vv_save_layout", "vv_last_names", "vv_reconcile", "vv_log_additions",
                                  "vv_log_decisions"}),
            # Revive's snapshots made afterwards (v1.35.101): the per-save files' places, the games' text bytes, and
            # (function-level) the saves and backups, the logs' Death records and the like words it reads.
            ("vv_revive_backfill", {"vv_save_layout", "vv_game_text", "vv_log_tools", "vv_save_backup", "vv_last_names",
                                    "vv_log_additions", "vv_lost_titles"}),
            # Records for villagers gone from the Village History with none (the owner, 2026-12-06): the logs, the
            # per-save files' places, and (function-level) the graves, the save and the revival backfill's dry run.
            ("vv_missing_deaths", {"vv_log_tools", "vv_save_layout", "vv_log_additions", "vv_graves", "vv_last_names",
                                   "vv_game_text", "vv_revive_backfill"}),
            # Changes between saves (the owner, 2026-12-06): the logs, the per-save files' places, and
            # (function-level) the Village History snapshots and their matching (vv_missing_deaths).
            ("vv_skill_changes", {"vv_log_tools", "vv_save_layout", "vv_log_additions", "vv_missing_deaths"}),
            # Origins changes between saves (the owner, 2026-12-06): the same, and (function-level) the skills as
            # Changes between saves reads them (vv_skill_changes).
            ("vv_origins_changes_backfill", {"vv_log_tools", "vv_save_layout", "vv_log_additions", "vv_missing_deaths",
                                             "vv_skill_changes"}),
            # Records the logs never had that the logs prove (the owner, 2026-12-06): the per-save files' places,
            # and (function-level) the logs, the Village History snapshots and the Name changed chains.
            ("vv_log_retro_records", {"vv_save_layout", "vv_log_additions", "vv_missing_deaths", "vv_last_names",
                                      "vv_log_tools"}),
            # The player's "Retroactively edit records?" No answers (vv_log_decisions).
            # ...and the save slot's own log folders (vv_save_layout).
            # New Believers' log words in both wordings (Guardians of Isola, 2026-11-23): the generated role titles only.
            ("vv_isolan_words", {"vv_guardians_role_titles"}),
            ("vv_guardians_role_titles", set()),
            ("vv_log_additions", {"vv_isolan_words", "vv_log_tools", "vv_tribe_rename", "vv_genealogy", "vv_log_decisions",
                                  # the Golden Child repair: the save's villagers as Last Names reads them
                                  "vv_last_names",
                                  # the Apprentice repair: the grave rule and which patches the exe has
                                  "vv_graves", "vv_game_mechanics",
                                  "vv_long_names",             # whole long names (v1.35.89)
                                  "vv_log_contradictions", "vv_save_layout", "vv_reconcile",
                                  "vv_answered_questions",     # answered questions held back (v1.35.80)
                                  "vv_number_names",           # numbers a looks change gave (v1.35.80 update)
                                  "vv_misfiled_records",       # records moved to their own save's log (2026-10-31)
                                  # the rejoined villagers' masks, listed in Repair's checklist (v1.35.98)
                                  "vv5_rejoined_masks",
                                  # ...and the Heathens' own masks, the row after it (v1.35.98)
                                  "vv5_heathen_masks_restore",
                                  # the parents by their sex, a row of Repair's checklist (v1.35.101)
                                  "vv_parents_follow_sex",
                                  # records for villagers gone with none, a row of Repair's checklist (2026-12-06)
                                  "vv_missing_deaths",
                                  # skill changes between saves, a row of Repair's checklist (2026-12-06)
                                  "vv_skill_changes",
                                  # Origins changes between saves, a row of Repair's checklist (2026-12-06)
                                  "vv_origins_changes_backfill",
                                  # records the logs never had that the logs prove (2026-12-06)
                                  "vv_log_retro_records"}),
            # Records written into another save's log (2026-10-31): the logs and every slot's village as Repair
            # reads them (function-level imports); each log once, by its real path (vv_long_paths.unique_by_real).
            ("vv_misfiled_records", {"vv_log_additions", "vv_save_layout", "vv_reconcile",
                                     "vv_answered_questions", "vv_long_paths"}),
            # The always-on read-only reconciliation of records, logs and files (the owner, 2026-10-11), and
            # the pickers' background run of it.
            ("vv_reconcile", {"vv_save_layout", "vv_long_paths", "vv_repair_copies", "vv_log_tools", "vv_last_names", "vv_lost_titles",
                              "vv_log_additions", "vv_genealogy", "vv_tribe_rename", "vv_log_decisions",
                              "vv1_parents_restore", "vv_titles_file",
                              "vv_save_backup",        # a backup first, when an answer settles a custom title (v1.35.71)
                              "vv_answered_questions"}),   # the tree's "the same villager?" answers (v1.35.80 update)
            ("vv_reconcile_view", {"vv_reconcile"}),
            ("vv_log_decisions", {"vv_save_layout"}),
            # Answered questions (the owner, v1.35.80): kept in the Log Decisions file; the village header
            # and the questions they are matched with (function-level imports).
            ("vv_answered_questions", {"vv_log_decisions", "vv_log_additions", "vv_log_tools", "vv_tribe_rename",
                                       "vv_reconcile"}),
            # Records that contradict each other (Check / Repair Saves & Logs).
            ("vv_log_contradictions", {"vv_log_tools", "vv_save_layout", "vv_log_additions", "vv_last_names",
                                       "vv_log_decisions",     # the answers kept for the readers (audit66)
                                       "vv_answered_questions"}),   # ...and kept by their fact (v1.35.80)
            # Giving last names re-keys the Family Tree Maker's edits (vv_family_tree.renamed_keys).
            ("vv_last_names", {"vv_custom_stuff",    # the player's own last names
                               "vv_log_tools", "vv_save_backup", "vv_log_additions", "vv_family_tree",
                               "vv_tribe_rename", "vv_genealogy", "vv_save_layout",
                               "vv_startup_questions",
                               "vv_log_decisions",     # its renames kept for the answers (v1.35.80)
                               "vv_titles_file",       # two villagers of one title identity, told apart by the looks it keeps (v1.35.72)
                               "vv1_parents_restore",  # A New Home's parents file's departed list (v1.35.79)
                               "vv_long_paths"}),      # the Repairs logs walked without entering a junction
            # The queue of questions the patcher asks when it opens (the owner, v1.35.66).
            ("vv_startup_questions", set()),
            ("patcher_files", set()),
            ("vv_how_to_use", set()),
            # The Family Tree Maker and the Village Matchmaker.
            # The tree shows a name the Villager Details screen cut by the logs' full name.
            # ...and A New Home's parents file under either folder name (vv_save_layout).
            ("vv_genealogy", {"vv_isolan_words", "vv_misfiled_records", "vv_log_tools", "vv_last_names", "vv_log_additions", "vv_tribe_rename",
                              "vv_long_names",          # whole long names (v1.35.89)
                              "vv_cut_names", "vv_save_layout", "vv_log_decisions", "vv_lost_titles", "vv_family_tree",
                              # An answered "I renamed them" joins the two records (v1.35.77); a
                              # function-level import, as vv_reconcile imports vv_genealogy.
                              "vv_reconcile",
                              # A New Home's parents file's departed list, read as Restore reads it (v1.35.79).
                              "vv1_parents_restore",
                              # "The same villager?" answers kept in Answered questions (v1.35.80 update).
                              "vv_answered_questions",
                              # The Family Tree's automatic marks: the graves' titles and each living villager's
                              # Custom title as the Villager Info tab reads them (function-level, 2026-10-22).
                              "vv_graves", "vv_villager_info",
                              # Master of a skill: the save's skills as Reset Corrupted Skills reads them.
                              "vv_corrupt_skills",
                              # Each villager's skin tone, from the Skin Tones file and the logs' names
                              # (function-level, the owner 2026-12-03: "record skin tone in all ... family trees").
                              "vv_skin_tones"}),
            # Restoring cut names renames through Last Names; likes compare as vv_log_tools says (v1.35.68).
            ("vv_cut_names", {"vv_last_names", "vv_save_backup", "vv_log_additions", "vv_log_tools",
                              "vv_genealogy"}),
            # Fix grave information: the graves' fingerprints and writes through Last Names.
            ("vv_graves", {"vv_isolan_words", "vv_last_names", "vv_log_tools", "vv_save_backup", "vv_log_additions",
                           "vv_log_decisions",
                           # old graves' jobs: the save's skills where vv_corrupt_skills reads them
                           "vv_corrupt_skills"}),
            # Restoring titles a likes / dislikes change took away (the owner, v1.35.68).
            ("vv_lost_titles", {"vv_last_names", "vv_log_tools", "vv_save_backup", "vv_save_layout",
                                "vv_log_additions", "vv_titles_file"}),
            # The Custom Titles file, version 3 and 2 (native/shared/custom_titles.h; v1.35.70).
            ("vv_titles_file", set()),
            # Restore A New Home Parents: the copies of the parents file, the Repairs Made note.
            ("vv1_parents_restore", {"vv_log_tools", "vv_save_backup", "vv_save_layout", "vv_long_paths",
                                     "vv_repair_copies"}),
            # Restore Heathen Masks (the owner, 2026-11-22): the save and its files through Last Names' reader and
            # writer, the logs as Repair reads them (function-level), the Repairs Made note.
            ("vv5_heathen_masks_restore", {"vv_isolan_words", "vv_last_names", "vv_log_tools", "vv_save_backup", "vv_save_layout",
                                           "vv_log_additions", "vv_game_text",
                                           "vv5_rejoined_masks"}),   # whether the game has Keep Masks
            # Reset corrupted skill values (the owner, v1.35.70): the save through Last Names' reader and writer.
            ("vv_corrupt_skills", {"vv_last_names", "vv_log_tools", "vv_save_backup", "vv_tribe_rename",
                                   "vv_save_layout"}),
            # The Lost Children's Esteemed Elders' totems (the owner, 2026-10-19): the save through Last
            # Names' reader and writer, the Deaths log's elders, the village header as Reset corrupted
            # skill values reads it.
            ("vv_vv2_totems", {"vv_last_names", "vv_log_tools", "vv_save_backup", "vv_log_additions",
                               "vv_corrupt_skills", "vv_save_layout",
                               # Its renamed-answer check reads the reconciliation answers, as a
                               # function-level import (the same as vv_genealogy's).
                               "vv_reconcile",
                               # the patcher's own renames kept in the Log Decisions file (v1.35.80)
                               "vv_log_decisions",
                               # ElderTotems.dat, when the save keeps its totems there (function-level).
                               "vv_vv2_totem_store"}),
            ("vv_vv2_totem_store", {"vv_last_names", "vv_log_tools", "vv_save_backup", "vv_save_layout",
                                    "vv_vv2_totems",
                                    # the tribe's name binds a file of a village with no villager left
                                    # (function-level, as vv_corrupt_skills's)
                                    "vv_tribe_rename",
                                    "vv_save_folder"}),  # the copy's save folder, the one resolver (Custom Save Folder, the owner, 2026-12-11)
            ("vv_family_tree", {"vv_genealogy", "vv_number_names", "vv_log_tools", "vv_gdiplus", "vv_save_layout", "vv_line_colours",
                                # each skin tone's head sheet name (function-level, 2026-12-03)
                                "vv_skin_tone_art"}),
            ("vv_gdiplus", {"vv_family_tree"}),
            ("vv_line_colours", {"vv_family_tree", "vv_gdiplus"}),
            ("vv_genealogy_window", {"vv_family_tree", "vv_gdiplus", "vv_line_colours", "vv_genealogy", "vv_save_backup",
                                     "vv_tribe_rename", "vv_tree_editor_tools", "vv_last_names", "vv_log_tools",
                                     "vv_number_names", "vv_villager_info", "vv_reconcile_view",
                                     "vv_history_revision",      # Hide villagers not in the current save (v1.35.73)
                                     "vv_answered_questions",    # "the same villager?" asked in the tree (v1.35.80 update)
                                     "vv_tool_fonts"}),          # the tool windows' fonts (the VF1 patcher's)
            # Remove a restarted tribe's villagers from the history (the owner, v1.35.73).
            ("vv_history_revision", {"vv_log_tools", "vv_log_additions", "vv_reconcile", "vv_save_backup", "vv_long_paths"}),
            # The Family Tree Maker's Villager Info tab (the owner, 2026-10-10).
            ("vv_villager_info", {"vv_family_tree", "vv_genealogy", "vv_last_names",
                                 "vv_save_layout", "vv_log_additions", "vv_titles_file", "vv_relationships",
                                 "vv_skin_tones",        # the skin tone's name (function-level, 2026-12-03)
                                 # its head pictures reach Tk as bytes (load_photo; Tk's file reader is flaky)
                                 "vv_tree_editor_tools"}),
            # Its Relationships section (the owner, 2026-10-28): the village model, and the tab's own words
            # for a name (function-level).
            ("vv_relationships", {"vv_genealogy", "vv_villager_info"}),
            # Number Duplicate Names renames through Last Names; its Repairs Made record names the tribe
            # as the save does (vv_tribe_rename).
            ("vv_number_names", {# the records that say a villager came back (function-level; Codex, #1074)
                                 "vv_log_retro_records", "vv_golden_child_revive",
                                 "vv_genealogy", "vv_last_names", "vv_save_backup", "vv_log_additions",
                                 "vv_save_layout", "vv_tribe_rename"}),
            ("vv_tree_editor_tools", {"vv_family_tree", "vv_gdiplus", "vv_tool_fonts"}),
            # The save folder's folder and file names, old and new (the owner, 2026-10-09).
            ("vv_save_layout", set()),
            # Paths of any length (the owner, 2026-11-20), and the copies kept before repairs.
            # ...and the one link test, vv_recycle.is_link (standard library only), so no walk enters a junction.
            ("vv_long_paths", {"patcher_files", "vv_recycle"}),
            ("vv_repair_copies", {"vv_long_paths", "vv_save_layout"}),
            ("vv_shorten_names", {"vv_long_paths", "vv_repair_copies", "vv_save_backup", "vv_save_layout"}),
            # Game Mechanics: the slot's save named as every repair tool names it (function-level), and its window.
            ("vv_game_mechanics", {"vv_tribe_rename",
                                   "vv_save_folder",  # the copy's save folder, the one resolver (Custom Save Folder, the owner, 2026-12-11)
                                   "vv_game_mechanics_tech_time",  # 0.1-10x Tech Cost: the multiplier read from the exe (function-level)
                                   "vv_last_names",    # the villagers, as Last Names reads them (function-level)
                                   "vv_game_mechanics_counts",  # the Village counts group (function-level)
                                   "vv_game_mechanics_chances",  # the old-age roll's exact odds (function-level)
                                   "vv_fun_patcher",  # the patcher's own applied-patch check of the exe (function-level)
                                   "patcher_files"}),  # the patch log's names, read at any path length
            # ...and the Minimum Detail tick box's words as the chosen translation shows them (function-level).
            ("vv_game_mechanics_window", {"vv_game_mechanics", "vv_save_backup", "vv_tribe_rename", "vv_tool_fonts",
                                          "vv_translations"}),
            # Picture Studio: the window, the pure-Python image code (no Pillow), the save and the patcher's own
            # files as the log checker reads them (function-level), and each game's renderer.
            ("vv_picture_studio", {"vv_picture_image", "vv_pictures_common", "vv_pictures_text_tab",
                                   "vv_picture_studio_everything"}),
            ("vv_pictures_text_tab", {"vv_picture_image", "vv_pictures_text", "vv_unicode_font", "vv_fun_patcher"}),  # the last two: function-level
            ("vv_unicode_font", {"vv_font_glyphs", "vv_picture_image"}),
            ("vv_pictures_text", {"vv_picture_image", "vv_glyph_maker", "vv_font_glyphs"}),
            ("vv_glyph_maker", {"vv_picture_image"}),
            # A toned sheet's name ("vvfp_skin_NN_<sheet>") is made by vv_pictures_skin (function-level).
            ("vv_picture_image", {"vv_pictures_skin"}),
            # Skin Tones in Picture Studio: the patch's own marking and recolour, and the tones' names.
            ("vv_pictures_skin", {"vv_picture_image", "vv_skin_tone_art", "vv_skin_tones"}),
            # The Everything tab: its asset code, which reads each game's table (by name) and the JPEG reader.
            ("vv_picture_studio_everything", {"vv_picture_image", "vv_pictures_assets"}),
            ("vv_pictures_assets", {"vv_picture_image", "vv_jpeg"}),
            ("vv_jpeg", {"vv_picture_image"}),
            *((f"vv_assets_vv{n}", {"vv_picture_image", "vv_pictures_assets"}) for n in range(1, 6)),
            # ...and the Skin Tones file's kept tones (vv_skin_tones).
            ("vv_pictures_common", {"vv_picture_image", "vv_log_tools", "vv_save_backup", "vv_save_layout",
                                    "vv_skin_tones",
                                    "vv_save_folder"}),  # the copy's save folder, the one resolver (Custom Save Folder, the owner, 2026-12-11)
            # ...and every item a villager can carry, named (vv_pictures_carried).
            ("vv_pictures_carried", {"vv_picture_image"}),
            *((f"vv_pictures_vv{n}", {"vv_picture_image", "vv_pictures_common", "vv_pictures_carried",
                                      "vv_pictures_skin"})
              for n in (1, 3, 4, 5)),
            # The Lost Children's Elder Totems store, read and bound to the save by Repair's own reader
            # (function-level; Codex, PR #660).
            ("vv_pictures_vv2", {"vv_picture_image", "vv_pictures_common", "vv_pictures_carried", "vv_vv2_totem_store",
                                 "vv_pictures_skin"}),
            # Each game's module: the page's words, and the speed found as Back Up Saves finds it.
            # ...and each game's Death and graves lines (src/vv_game_mechanics_death.py) and Island events catalog.
            *((f"vv_game_mechanics_vv{n}", {"vv_game_mechanics", "vv_save_backup", "vv_game_mechanics_life",
                                            "vv_game_mechanics_death", "vv_game_mechanics_events",
                                            "vv_game_mechanics_events_vv2",
                                            # The Secret City's audit cites the chance helpers (at_most, chance).
                                            "vv_game_mechanics_chances",
                                            # The Nursery School lines (The Tree of Life).
                                            "vv_game_mechanics_nursery",
                                            # The Tree of Life: Food Mastery's rounding for the net's average.
                                            "vv_game_mechanics_farmers",
                                            # The Tree of Life: the living villagers, as Last Names reads them,
                                            # to bind the yellow fruit tree's file (function-level).
                                            "vv_last_names",
                                            # More Children Behaviors' lines.
                                            "vv_game_mechanics_children_play",
                                            # Village Solidarity's lines.
                                            "vv_game_mechanics_solidarity",
                                            # The Secret City: the Tribal Chief's Directing work (function-level).
                                            "vv_game_mechanics_chief_vv3"})
              for n in range(1, 5)),
            # New Believers also has its God powers group in its own module.
            ("vv_game_mechanics_vv5", {"vv_game_mechanics", "vv_save_backup", "vv_game_mechanics_life",
                                       "vv_game_mechanics_death", "vv_game_mechanics_powers_vv5",
                                       "vv_game_mechanics_events", "vv_game_mechanics_faith_vv5",
                                       "vv_game_mechanics_nursery",
                                       # More Children Behaviors' lines.
                                       "vv_game_mechanics_children_play",
                                       # Village Solidarity's lines.
                                       "vv_game_mechanics_solidarity",
                                       # Adjustable Max Divine Energy's slider file, beside the game.
                                       "patcher_files"}),
            # More Children Behaviors: the page's words only.
            ("vv_game_mechanics_children_play", {"vv_game_mechanics"}),
            # Village Solidarity: the page's words and the slider's numbers.
            ("vv_game_mechanics_solidarity", {"vv_game_mechanics", "vv_village_scores", "vv_stock_event_solidarity"}),
            # The games' own island events' tags: none of the patcher's modules.
            ("vv_stock_event_solidarity", set()),
            # The Secret City's Tribal Chief: the page's words, the villagers as Last Names reads them (function-level).
            ("vv_game_mechanics_chief_vv3", {"vv_game_mechanics", "vv_last_names"}),
            # God powers: the Spirituality roll's exact odds from the shared Chances helpers.
            ("vv_game_mechanics_powers_vv5", {"vv_game_mechanics", "vv_game_mechanics_chances"}),
            # Death and graves: the graves and Deaths log as Fix grave information reads them, the villagers as
            # Last Names reads them, the record layouts of the people and clocks (all function-level).
            ("vv_game_mechanics_death", {"vv_game_mechanics", "vv_graves", "vv_last_names",
                                         "vv_game_mechanics_life"}),
            # The Island events catalogs: the shared renderer (the Room line's population mode, function-level),
            # and each game's events.
            ("vv_game_mechanics_events", {"vv_game_mechanics", "vv_game_mechanics_life",
                                          "vv_game_mechanics_collection",
                                          # No Safeguards' page lines; More Frequent Island Events' setting file
                                          # beside its companion (function-level)
                                          "vv_game_mechanics_no_safeguards", "patcher_files"}),
            ("vv_game_mechanics_no_safeguards", {"vv_game_mechanics"}),
            ("vv_game_mechanics_collection", {"vv_game_mechanics", "vv_game_mechanics_adventurer"}),
            *((f"vv_game_mechanics_events_vv{n}", {"vv_game_mechanics", "vv_game_mechanics_events",
                                                  # More Island Events' The Aspiring Adventurer
                                                  "vv_game_mechanics_adventurer",
                                                  # ...and The Remembrance Ceremony and The Rumblings
                                                  "vv_game_mechanics_ceremony"})
              for n in (1, 2, 3, 4, 5)),
            ("vv_game_mechanics_ceremony", {"vv_remembrance_ceremony", "vv_the_rumblings",
                                            "vv_game_mechanics_events",
                                            # the rare roll's words (fix/97-release-1)
                                            "vv_game_mechanics_adventurer"}),
            ("vv_remembrance_ceremony", set()),
            ("vv_the_rumblings", set()),
            ("vv_game_mechanics_adventurer", {"vv_aspiring_adventurer", "vv_cave_explorers", "vv_the_climb",
                                              "vv_troubling_signs", "vv_diving_for_treasure",
                                              "vv_playful_dolphins", "vv_mysterious_mask",
                                              "vv_game_mechanics_events"}),
            ("vv_aspiring_adventurer", set()),
            ("vv_cave_explorers", set()),
            ("vv_the_climb", set()),
            ("vv_troubling_signs", set()),
            ("vv_diving_for_treasure", set()),
            ("vv_playful_dolphins", set()),
            ("vv_mysterious_mask", set()),
            # The people and clocks: the villagers as Last Names reads them, the per-save files' places.
            ("vv_game_mechanics_life", {"vv_game_mechanics", "vv_last_names", "vv_save_layout",
                                        "vv_game_mechanics_farmers",
                                        # The technology times under the tech points (function-level).
                                        "vv_game_mechanics_tech_time",
                                        # Each villager's skills where the saved entry keeps them (function-level;
                                        # the Cooking Pit and Hand of Bloom estimates, 2026-11-08).
                                        "vv_corrupt_skills",
                                        # The meal companion's number beside it, in the patcher's folder
                                        # (function-level; the Hungrier Villagers line, 2026-11-17).
                                        "patcher_files",
                                        # The Villagers group: each villager, health, Faith and the Heathens
                                        # (function-level; the owner, 2026-11-26).
                                        "vv_game_mechanics_villagers"}),
            ("vv_game_mechanics_farmers", set()),
            *((f"vv_game_mechanics_farmers_vv{n}", {"vv_game_mechanics_farmers"}) for n in range(1, 6)),
            # The Genetics group: the villagers and their parents as Last Names reads them (function-level).
            ("vv_game_mechanics_genetics", {"vv_game_mechanics", "vv_last_names"}),
            # The Chances groups: the shared table, and each game's rolls (found by name).
            ("vv_game_mechanics_chances", {"vv_game_mechanics"}),
            *((f"vv_game_mechanics_chances_vv{n}", {"vv_game_mechanics", "vv_game_mechanics_chances"})
              for n in (1, 2, 3, 4, 5)),
            # The Time away (catch-up) group: the speed as Back Up Saves finds it, the villagers as Last Names
            # reads them (function-level).
            ("vv_game_mechanics_catchup", {"vv_game_mechanics", "vv_save_backup", "vv_last_names"}),
            # New Believers' Faith and Heathens group: the villagers, and Heathen Tribe Expansion and Evolution's
            # slider and options files in the patcher's folder (function-level).
            ("vv_game_mechanics_faith_vv5", {"vv_game_mechanics", "vv_game_mechanics_life", "patcher_files"}),
            # Village counts: the statistics log's place, the villagers, the Esteemed Elders' totems, The Tree of
            # Life's puzzles (all function-level).
            ("vv_game_mechanics_counts", {"vv_isolan_words", "vv_game_mechanics", "vv_game_mechanics_life", "vv_last_names",
                                          "vv_save_layout", "vv_vv2_totems", "vv_vv2_totem_store",
                                          "vv_game_mechanics_vv4", "vv_game_mechanics_vv2"}),
        ):
            tree = ast.parse((ROOT / "src" / f"{module}.py").read_text(encoding="utf-8"))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    imported.add(node.module.split(".")[0])
            with self.subTest(module=module):
                # Every reader of the games' own text bytes reads them the one way (v1.35.87): Windows-1252,
                # every byte kept.  vv_game_text imports only the standard library.  Any window may use the
                # shared horizontal scroll bars (vv_scrollbars, tkinter only; the owner, 2026-11-11) and the shared
                # always-on bars (scroll_both, tkinter only; the owner, 2026-12-12).  Any tool that
                # matches villagers may read the save's Sex Changes log (vv_sex_changes, the save layout only).
                # Any log reader may skip the records the saved village never held (vv_not_kept, no imports).
                # Any window may hand a worker thread's results to its own thread (vv_tk_inbox, tkinter only).
                self.assertEqual(imported - set(sys.stdlib_module_names) - may_import
                                 - {"vv_game_text", "vv_unicode18", "vv_scrollbars", "scroll_both", "vv_sex_changes",
                                    "vv_not_kept", "vv_tk_inbox"},
                                 set())
        tree = ast.parse((ROOT / "src" / "vv_game_text.py").read_text(encoding="utf-8"))
        own_imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                       for alias in node.names}
        own_imports |= {node.module.split(".")[0] for node in ast.walk(tree)
                        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0}
        # The games' text rule reads Unicode 18.0 (v1.35.90), which imports only the standard library.
        self.assertEqual(own_imports - set(sys.stdlib_module_names), {"vv_unicode18"})
        tree = ast.parse((ROOT / "src" / "vv_unicode18.py").read_text(encoding="utf-8"))
        own_imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                       for alias in node.names}
        own_imports |= {node.module.split(".")[0] for node in ast.walk(tree)
                        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0}
        self.assertEqual(own_imports - set(sys.stdlib_module_names), set())
        tree = ast.parse((ROOT / "src" / "vv_scrollbars.py").read_text(encoding="utf-8"))
        own_imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                       for alias in node.names}
        own_imports |= {node.module.split(".")[0] for node in ast.walk(tree)
                        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0}
        self.assertEqual(own_imports - set(sys.stdlib_module_names), {"scroll_both"})
        tree = ast.parse((ROOT / "src" / "scroll_both.py").read_text(encoding="utf-8"))
        own_imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                       for alias in node.names}
        own_imports |= {node.module.split(".")[0] for node in ast.walk(tree)
                        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0}
        self.assertEqual(own_imports - set(sys.stdlib_module_names), set())


if __name__ == "__main__":
    unittest.main()
