# Upscaling tab: every picture setting in one place (plan)

The owner (2026-12-11): "please put the following in the Upscaling tab: widescreen vs black bars fullscreen / hd art /
4k filter / anything related to the above", and "if this doesnt exist it should be added under the upscale tab:: size
game to fit to screen (with/without black bars)". The owner's answers:

1. The AI 4K Filter's own on/off switch (today the patch row "Sharp Full Screen Picture (AI 4K Filter)" on the
   Patches tab) moves to the Upscaling tab. Big Game Window and the full screen mouse fix stay where they are.
2. "Size game to fit screen" works always, even with the filter and HD art both off (the plain game picture made
   big), with a choice of black bars or stretch to fill a widescreen.
3. The settings live ONLY on the Upscaling tab; their old places go.

## Layout (one page per game, as today)

```
Virtual Villagers - <game>
  Fit to screen:  ( ) Off   ( ) Fit with black bars   ( ) Stretch to fill (widescreen)   [?]
  [x] AI 4K Filter  [?]
        ( ) AI 4K Filter: ...        ( ) Pixel-Sharp: ...
        Strength: ... [slider 0-100]
  <HD art slot: an empty frame, filled by the HD renderer branch>
  <live preview>
```

The Fit line is one row of three choices, so the preview keeps its place in the usual window.

## What each choice ships

"VVFP Sharp Picture.dll" (the companion) draws the picture; its "Sharp Picture.ini" says how. The kit already has a
plain style, Pixel-Sharp (each game pixel a whole-number block, only the seams softened: the original art, big), so
fit without the filter needs **no kit change and no DLL change**:

| Filter | Fit | Companion | Style= | Stretch= |
|---|---|---|---|---|
| off | Off | not installed (the game as today) | - | - |
| off | bars / stretch | installed | pixel-sharp | 0 / 1 |
| on | bars / stretch | installed | the chosen style + Strength | 0 / 1 |

The filter always fills the window or screen, so "Off" cannot go with the filter on: while the filter is ticked the
Off choice is greyed out, and ticking the filter with Fit on Off moves Fit to black bars (today's behavior).

The filter's tick is still the row's variable (vvN_sharp_picture), so Select All, Default Patches, Owner's Defaults,
the saved "fun_patches" list and the release defaults check keep working. The row is not drawn on the Patches tab and
its Settings window (bars/stretch) is removed. A fit without the filter adds vvN_sharp_picture to the patch's ids
(not to the saved selection), with Style=pixel-sharp.

Fit becomes per game (the patcher's set_sharp_picture_fit(fit, game_id=None), like the style and Strength).

## Compatibility

- Settings: the new key "upscaling_fits" {vvN: off|bars|stretch}. An older file without it: each game whose filter
  is ticked takes the old "sharp_picture_fit" (bars or stretch), every other game Off -- the same build as before.
- Command line unchanged: --fun-patch vvN_sharp_picture with --sharp-picture-fit bars|stretch,
  --sharp-picture-style and --sharp-picture-strength. Fit without the filter there: the row with
  --sharp-picture-style pixel-sharp.

## Defaults (unchanged)

- Default Patches: filter off, Fit Off (nothing installed), AI 4K Filter style, Strength 50.
- Owner's Defaults: filter on (AI 4K Filter, Strength 50; the owner 2026-12-09, and the release check), Fit black bars.
- Select All: filter on, Fit black bars.

## The HD art slot (for feat/hd-shadow-renderer-vv1)

HD is drawn by the same companion and reads HDScale= from the same ini. What the HD row needs from this layout:

- `self.upscaling_hd_frames[game]`: an empty ttk.Frame between the filter box and the preview on each game's page;
  the HD branch packs its "HD art: Disabled / 2x / 4x" choice into it (a per-game tk.IntVar, saved in its own key).
- `upscaling_companion_needed(filter_on, fit, hd_scale=0)` (module function in the GUI): the HD branch passes its
  scale, so HD alone also installs the companion.
- The ini: `sharp_picture_ini_text(game)` in src/vv_fun_patcher.py appends `HDScale=` (the kit's ini_text stays
  untouched).
- The preview: `App._upscaling_preview_settings(game)` returns (style, strength, stretch); HD can extend it.

## Removed / updated

- The patch row on the Patches tab and its Settings window (bars/stretch, the second Strength slider), the row's
  "IMPORTANT" line and the PATCH_SETTINGS_ROWS entry.
- Help: "sharp_picture_fit" becomes the Fit guide; "picture_styles" and the row guide reworded for the tab.
- Translations: new gui rows vvfp.gui/upscaling.* (scripts/build_patch_text_inventory.py); the old
  vvfp.gui/sharp_picture.* rows go.
- Tests: tests/test_sharp_picture.py, tests/test_picture_preview.py and the guides' tests.

## For the picture kit (FP chat): no kit change needed

Fit without the filter uses the kit's existing Pixel-Sharp style, so VV needs nothing new in the kit (no 7.4 for
this). What a patcher does, for FP/VF to copy:

- The style: plain game pixels made big -- Pixel-Sharp (`Style=pixel-sharp`): each game pixel a whole-number block,
  only the seams blended (no AI look, no blur). Strength= is ignored by that style.
- The fit: `Stretch=0` black bars (the picture keeps its shape; a click on a bar does nothing), `Stretch=1` stretch
  to fill the whole window or screen. Same keys as today, in "Sharp Picture.ini" ([Sharp Picture]).
- How it is chosen: the patcher installs Sharp Picture.dll when the filter is on OR the fit is not Off; with the
  filter off it writes `Style=pixel-sharp` and the fit's `Stretch=`. With the fit Off and the filter off, no DLL.
- Generic settings keys (patcher settings file): `upscaling_fits` {game: "off"|"bars"|"stretch"}; the filter tick
  stays each patcher's own patch id (VV: vvN_sharp_picture; FP: sharp_picture).
- Only if a patcher wants pure nearest-neighbor (no seam blending) would the kit need a new style (e.g.
  `Style=nearest`); VV does not ask for it unless the owner answers question 2 below that way.

## Questions for the owner

1. Fit in Default Patches: Off (nothing installed, as today) -- or black bars, so everyone gets the plain sharp
   picture by default?
2. Fit without the filter uses Pixel-Sharp (whole-number blocks, seams softened). OK as "the plain game picture made
   big", or must it be pure nearest-neighbor (that would be a picture kit change, the FP chat's)?
