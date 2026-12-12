# Remove the "mixer" versions of island events (plan, phase 1)

The owner, 2026-12-11: "by the way, the mixer event combos often don't make sense. i would like to remove the "mixer"
versions of island events but keep the ability for players to make their own. kind of structured more the "The
Aspiring Adventurer" and "The Cooking Contest"."

This page is the investigation and the plan. Nothing has been removed yet. The questions at the end are for the owner.

## 1. What the "mixer" is: three separate systems

The patcher has three things called "mixer". All three put pieces together at build time or at draw time, instead of
playing one event that was written as a whole.

| # | System | Made by | Ships as | Reaches the game today? |
|---|---|---|---|---|
| A | **The Living Event Engine** (LE): a premise ("seed") + two cast villagers, each with a random personality word + 3-5 generic "approach" buttons + a good / bad-or-mixed / rare "archetype" ending for each button | `src/vv_living_mixer.py` from `data/living_events/bank.json` | `Events\le_<cat>.pak` + `le_<cat>.lst`, 12 series | **Yes**, all 5 games |
| A2 | **MC situations** (same engine, second bank): 95 situations, 4 approaches each, 2 outcomes written for each approach (760 outcomes) | same | `Events\mc_<cat>.pak` + `.lst`, 6 series | **Yes**, all 5 games |
| B | **Mixer versions of the static events** (`living_st_*`): up to 3 copies of every collection event, with its choices in another order, and on about one in three the personality "frame" sentence added after the first page (or, for events with nothing to reorder, a random ending left out) | `scripts/living_from_static.py` | `Events\st_<source>.pak` + `.lst`, 58-59 series | **Yes**, all 5 games |
| C | **Procedural events**: setups, approaches and outcomes from *different* events of one "situation family", composed in the game at draw time | `scripts/procedural_pieces.py`, `src/vv_procedural.py` (Python twin), `native/vvfp_story_upgrades/story_procedural.inc` (composer) | built-in: `assets/event_collection/pieces/pieces-*.pcb` (373 files, 8.7 MB); players': `Events\pl_<x>.pcb` | Built-in: **no** (in the release zip, but no `vvN_isola_grand_event_collection_feature.json` row installs a `.pcb`). Players' own pieces: **yes** |

Note the names that look alike but are **not** mixer events and stay: the "Living Events: ..." volumes (`lv_med`,
`lv_life`, `lv_circle`, `lv_peoples`, `lv_unseen`, `lv_ways`, `lv_auth`; `data/event_collection/living/`) are whole,
hand-built static events.

## 2. Three real examples of combinations that do not make sense

All three are what ships now (decoded from the shipped packs / regenerated with `vv_living_mixer.generate()`).

1. **LE, `living_le_cel_01`, version 1** (title "Celebration and Play"): "The village leader cooks a disappointing
   feast. Ana, a curious teenager, and Kai, a warm child, disagree about what should happen next. Their status alone
   does not settle the matter." Buttons: "Seek the Affected Person's Wishes", "Try a Magical Method If Available",
   "Wait and Gather Evidence", "Make a Joke If Everyone Is Comfortable". Behind "Seek the Affected Person's Wishes",
   one ending in three is the rare archetype "The central villager leaves for a time and their fate remains unknown.",
   which **makes the teenager disappear** (`vanish`, protection "allow"). Behind "Try a Magical Method If
   Available": "An unexpected birth or reunion changes the day's priorities."
2. **LE, `living_le_fam_02`, version 1** ("Family and Friendship"): "Two siblings disagree about caring for an aging
   relative." The two villagers then cast are "a musician" and "a visiting Isolan", not the siblings. "Seek the
   Affected Person's Wishes" can end with "A rare creature is glimpsed, but no one can agree what it was."; "Decline to
   Participate" with "An important heirloom is lost and cannot be recovered." (each one in three).
3. **Static mixer version, `living_st_df6169`** (The Undertow, B001): the first page has a villager caught in a rip
   current past the reef. The version adds the frame after it: "(Subject), a playful villager, and (friend), a stubborn
   villager, disagree about what should happen next. Their status alone does not settle the matter." That is said in the middle
   of a drowning. The same sentence is added to The Struck Tree and The Night of the Big Wind in the same pack.

Why it happens: the rare endings are as likely as the others (owner, 2026-11-15: "ignore weights"), the archetype
endings are generic sentences shared by every seed, and the approach buttons are drawn from generic families, not
written for the premise.

## 3. Counts per game (from `assets/event_collection/vvN/`)

| Game | Static event rows (stay) | Static draw entries (series count once) | LE rows / series | MC rows / series | Static mixer version rows / series | `.pak` files (MB) |
|---|---|---|---|---|---|---|
| VV1 | 4,331 | 1,067 | 119 / 12 | 94 / 6 | 4,335 / 58 | 76 (31.0) |
| VV2 | 4,312 | 1,069 | 119 / 12 | 94 / 6 | 4,316 / 58 | 76 (31.2) |
| VV3 | 4,331 | 1,075 | 119 / 12 | 94 / 6 | 4,336 / 58 | 76 (31.3) |
| VV4 | 4,349 | 1,079 | 119 / 12 | 94 / 6 | 4,354 / 59 | 77 (31.2) |
| VV5 | 4,402 | 1,102 | 120 / 12 | 95 / 6 | 4,405 / 59 | 77 (31.8) |

- LE: 1,200 variants (120 seeds x 10). Static mixer versions: 9,144 versions of 4,527 events, 1,562 with the frame
  (`docs/event-collection/living-from-static.md`). Built-in procedural pieces (not installed): 3,405 setups,
  14,845 approaches, 21,332 outcomes.
- **Odds:** every series counts as one event in the collection's draw, so the mixer is 76-77 of about 1,150 draw
  entries per game (about 7%). Removing it makes each remaining collection event about 7% more likely. The event
  replacement slider (0-100, default 30, Owner's Defaults 50) and the stock events' own odds do not change.
- **Size:** about 31 MB of `.pak` per patched game (about 155 MB over five games) and 8.7 MB of `.pcb` in the
  release zip go away.

## 4. Where the mixer is wired in (everything the removal touches)

### Engine (`native/vvfp_story_upgrades/`, "VVFP Story Upgrades.dll"; rebuild the DLLs and re-pin)

- `story_living.inc`: the whole pack reader, variant ordering, history files (VLEH / VLEG), Pick and Library rows
  (`?living:<id>`). Remove.
- `story_procedural.inc`: the composer, `pc_index` / `pc_weight` / `pc_draw_group`, Pick rows "<title> (varies)",
  Library paths `?pieces:`. Remove (or keep only if the owner picks option 2 in question 4).
- `story_collection.inc`: `sc_choose_and_arm_run` (the procedural files in the draw, lines ~1220-1290); `sc_scan`'s
  `living_` rows go to the pack. A leftover `living_` row or `.pak` / `.pcb` file in an old install must be
  **ignored**, never an error.
- `story_more_events.inc` (`pc_pick_fill`), `story_graph.inc` (`pc_library_path` / `pc_library_load`),
  `vvfp_story_upgrades.c` (`pc_library_add`, `lv_village_reset`).
- 24 translated strings with `vvfp.story/story_procedural.*` / `story_living.*` stems in
  `data/translations/patcher_strings.json` (e.g. "%s (varies)", "A new island event, put together each time from the
  collection's pieces.").
- Comment only: `native/vvfp_more_island_events/adv_core.inc` L659.

### Build and data (repository)

- `scripts/build_event_collection_features.py`: stops writing `living-*.pak` and the living manifests; the five
  `data/vvN_isola_grand_event_collection_feature.json` rows lose their `.pak` pins (152-154 entries each).
- `scripts/living_from_static.py`, `scripts/living_bank_build.py`, `scripts/living_check.py`,
  `scripts/procedural_pieces.py`, `src/vv_living_mixer.py`, `src/vv_procedural.py`: retire. Mixer references in
  `scripts/build_event_content_tags.py`, `scripts/tag_village_solidarity.py`, `scripts/collection_check.py`,
  `scripts/collection_lib.py`, `scripts/collection_manifest.py`, `scripts/supply_effects.py`,
  `scripts/go_events/gen_go.py`, `scripts/go_events/gen_mie.py`, `src/vv_solidarity_endings.py`: clean up.
- Data: `assets/event_collection/vvN/living-*.pak` and `manifest-le_* / mc_* / st_*.txt`,
  `assets/event_collection/pieces/` (373 files), `data/procedural_pieces/` (`go_seeds.json`, `mie_seeds.json`),
  `data/event_collection/procedural_situations.json`, `procedural_never_with.json`,
  `data/event_collection/content_tags/living_engine.json`, `data/event_collection_index.json` (drop the
  `living_engine` section), the 9 `"mixer_only": true` graphs in `data/event_collection/mie/mie/` (they only feed
  `living_st_mie`; the real More Island Events events are native and stay). The "MIXER SEED" ledger notes in the
  balance and rewrite graphs (`"why": "the MIXER SEED: built as procedural pieces"`) stay as history.
- The owner's source texts (`docs/more-island-events/`, the frozen Living Engine source and its SHA-256) are kept
  unchanged.

### Patcher (Python GUI)

- `src/vv_game_mechanics_collection.py`: drop the "The Living Event Engine" section and the `living_st_` skip.
- `src/vv_cie_library_window.py`: the "Export as Mixer Pieces..." button (question 4).
- `src/vv_player_events.py`, `src/vv_player_events_ui.py`, `src/vv_owner_layout.py`: `Piece:` blocks, "MIXER SEED"
  blocks, the piece counts in the section (question 4).
- `src/vv_fun_patcher.py` `_LEGACY_COLLECTION_FILE` and `src/patcher_files.py`: **keep** recognizing `.pak` / `.pcb`
  so a re-patch and an unpatch still remove the old files.

### Docs and tests

- Docs: `docs/event-collection/living-events.md`, `living-pack.md`, `living-from-static.md`, `procedural-pieces.md`,
  `procedural-pieces-data.md`, `docs/player-events-format.md` section 6, `Player Events/` text that says "mixer".
- Tests to retire: `test_living_bank.py`, `test_living_fidelity.py`, `test_living_mixer.py`,
  `test_living_quality.py`, `test_living_runtime.py`, `test_procedural_pieces.py`, `tests/data/living_fixture/`.
  Tests to update: `test_collection_trigger.py`, `test_casualty_limit.py`, `test_content_notes_everywhere.py`,
  `test_game_mechanics_collection.py`, `test_guardians_wording_switches.py`, `test_mask_and_partner_carry.py`,
  `test_path_lengths.py`, `test_solidarity_added_events.py`, `test_pick_collection_list.py`,
  `test_player_events.py`, `test_97_review_sweep.py`, `test_aspiring_adventurer.py`, `test_go_events.py`, and the
  test DLL.

## 5. Saves, logs and events already played (must keep working)

- **Island Events logs** hold plain text written when the event played (`cg_title_logged`: the title with real names,
  the pages, "Disappeared in ..."). Nothing in the patcher reads a logged line back into a living or procedural id
  (no Python log reader references `living_` or `?pieces`), so old logs read exactly as before. Revive, Heathen kin
  and Statistics read the same text lines. A test will feed an old log with LE and `living_st` lines through the log
  readers to prove it.
- **An event in progress or queued** when the player updates: the run file keeps the event's own compiled bytes
  (procedural-pieces.md 4: "Nothing about a composed event is kept except the run file every queued event has (its
  .cieg bytes)"), so it finishes from those bytes without the pack. Phase 2 adds a native test: a run file of an LE
  variant and of a player-piece composition resumes with no `.pak` / `.pcb` installed.
- **History files** "Virtual Villagers N Living Events - Save S.dat" and "... Living Events <group> - Save S.dat" stay
  where they are; nothing reads them any more. They are never deleted on update (saves are read-only); Start Over
  keeps removing them as it does now.
- **Old installs:** a re-patch removes `Events\le_*`, `mc_*`, `st_*` (`.pak` and `.lst`) and any built-in `.pcb`.
  Until then the new DLL skips `living_` rows and ignores `.pak` files, so a half-updated folder cannot crash or
  draw a mixer event.
- **Pick Island Event / Library:** the LE, MC and "(varies)" rows go away. A purchase already queued keeps its own
  bytes (above).

## 6. What stays

- Every whole static event in the collection (about 4,300-4,400 rows per game), including The Cooking Contest
  (`data/event_collection/original/vv2_cooking_contest.json`, VV2) and the "Living Events:" volumes.
- More Island Events' native events (The Aspiring Adventurer, The Cave Explorers, The Climb, ...).
- The player's own events: the Custom Island Event editor and Library (`src/vv_cie_library_window.py`,
  `src/vv_cie_graph.py`, `story_custom*.inc`, `story_graph.inc`), Player Events' simple and full events
  (`docs/player-events-format.md` sections 2-5), Check File, Preview, the AI prompt (it already asks for whole,
  self-contained events in the owner's style and names The Aspiring Adventurer, The Cave Explorers, The Remembrance
  Ceremony, The Climb and The Troubling Signs).

### The structure players get: like The Aspiring Adventurer and The Cooking Contest

Both are one story written as a whole: named roles (The Cooking Contest: `cook1`, `cook2`, `judge`, ...), an opening,
a question with choices written for that situation, a first page for each choice, random endings written for that
choice, and variety *inside* the event from its own lists (The Cooking Contest's `{H}`, `{I}`: different dishes and
ingredients each time). That gives variety without mixing pieces of different events. The editor and the Player
Events "Full event" format already support all of it (roles, `Pool` lists, questions, random branches, effects).

### Does any "make your own" ability depend on the mixer?

- The Custom Island Event editor and Library: **no**. Its templates ("New from The Aspiring Adventurer", "New from The
  Cave Explorers") come from `data/cie_graphs/`, not from mixer data.
- **Yes, two things:** (1) Player Events `Piece:` blocks (`pl_<x>.pcb`, composed in the game), and (2) the Library's
  "Export as Mixer Pieces..." button. See question 4.

## 7. Plan (phase 2, after the owner's answers)

1. Branch `fix/remove-mixer-events`: stop building and shipping the packs and pieces; remove the engine code for LE,
   the static mixer versions and (per question 4) the built-in procedural pieces; DLL ignores leftovers.
2. Player-made events: per question 4. Add "New from The Cooking Contest" to the Library (question 5).
3. Game Mechanics page, docs, translations (drop the retired strings), tests as listed in section 4.
4. Tests: the old-log and old-run-file tests of section 5; a re-patch over a v1.35.103 folder removes every `.pak`
   and mixer `.lst`; no `living_` row in any manifest.
5. Rebuild the Story Upgrades DLLs and the five collection rows, full suite through the heavy-job runner, Codex
   review, ship in the next release.

## 8. Questions for the owner

1. **Scope.** Remove all three: the Living Event Engine combos (A), the mixer versions of the static events (B) and
   the built-in procedural pieces (C, which do not reach the game today anyway)? Recommended: yes, all three.
2. **MC situations (A2).** These 95 have outcomes written for each approach, so they read more like whole events.
   (a) Drop them with the rest, or (b) keep them as ordinary fixed events (one per situation, the owner's text, no
   mixing; kept as 6 series so the odds stay as they are now)? Recommended: (b), after you read a few.
3. **The 120 Living Engine premises and the 60 MIX examples.** Drop them from the game? Recommended: drop (their endings
   are the same generic archetype lines). The source text stays in `docs/` as reference.
4. **Players' own mixer pieces.** (1) Recommended: no more composing. On install, each of a player's setups becomes
   one whole event: the setup is the question, the approaches of its family are the choices, and the outcomes that
   answer each approach are that choice's random endings. That is the Aspiring Adventurer structure, and nothing a
   player wrote is lost. Check File says so. "Export as Mixer Pieces..." is removed ("Save as Player Event..."
   stays). (2) Keep composing, but only within the player's own file. (3) Remove `Piece:` support: such blocks are
   listed as not used.
5. **Templates.** Add "New from The Cooking Contest" to the Custom Island Event Library beside the two templates already
   there, so players start from an event with lists (`{H}`) for variety? The Cooking Contest is a VV2 event; the
   template would let the player choose the games.
