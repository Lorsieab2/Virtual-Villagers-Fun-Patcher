# Upscaling tab: every picture setting in one place (plan, as decided)

The owner (2026-12-11): "please put the following in the Upscaling tab: widescreen vs black bars fullscreen / hd art /
4k filter / anything related to the above", and "if this doesnt exist it should be added under the upscale tab:: size
game to fit to screen (with/without black bars)". The owner's answers:

1. The AI 4K Filter's own on/off switch (the patch row "Sharp Full Screen Picture (AI 4K Filter)" on the Patches tab)
   moves to the Upscaling tab. Big Game Window and the full screen mouse fix stay where they are.
2. Stretching to the screen works always, even with the filter and HD art both off (the plain game picture made big).
3. The settings live ONLY on the Upscaling tab; their old places go.
4. (2026-12-12) "i want two settings mutually exclusive: Stretch to Screen, and off"; "i want stretch to screen off
   in owners defaults". Off keeps the game's own shape; turning the filter on does not change the choice.
5. (2026-12-12) Pixel-Sharp is fine for the plain big picture; no new kit style.

## Layout (one page per game)

```
Virtual Villagers - <game>
  Picture size:  ( ) Off (the game keeps its own shape)   ( ) Stretch to Screen   [?]
  [x] AI 4K Filter (Sharp Full Screen Picture)  [?]
        With the filter on, Off keeps the picture's shape with black bars at the sides; ...
        ( ) AI 4K Filter: ...        ( ) Pixel-Sharp: ...
        Strength: ... [slider 0-100]
  <HD art slot: an empty frame, filled by the HD renderer branch>
  <live preview>
```

## What each choice ships

"VVFP Sharp Picture.dll" (the companion) draws the picture; its "Sharp Picture.ini" says how. The kit already has a
plain style, Pixel-Sharp (each game pixel a whole-number block, only the seams softened: the original art, big), so
stretching without the filter needs **no kit change and no DLL change**:

| Filter | Picture size | Companion | Style= | Stretch= |
|---|---|---|---|---|
| off | Off | not installed (the game as without the patcher) | - | - |
| off | Stretch to Screen | installed | pixel-sharp | 1 |
| on | Off | installed | the chosen style + Strength | 0 (keeps its shape: black bars) |
| on | Stretch to Screen | installed | the chosen style + Strength | 1 |

The filter's tick is still the row's variable (vvN_sharp_picture), so Select All, Default Patches, Owner's Defaults,
the saved "fun_patches" list and the release defaults check keep working. The row is not drawn on the Patches tab and
its Settings window is removed. Stretch to Screen without the filter adds vvN_sharp_picture to the patch's ids (not
to the saved selection), with Style=pixel-sharp. The fit is per game (set_sharp_picture_fit(fit, game_id=None)).

## Compatibility

- Settings: the key "upscaling_fits" {vvN: "off"|"stretch"}. An older "bars" reads as Off. An older file without the
  key: each game whose filter is ticked takes the old "sharp_picture_fit" (bars -> Off, stretch -> Stretch to
  Screen), every other game Off -- the same build as before.
- Command line unchanged: --fun-patch vvN_sharp_picture with --sharp-picture-fit bars|stretch (bars = Off with the
  filter on), --sharp-picture-style and --sharp-picture-strength. Stretch without the filter there: the row with
  --sharp-picture-style pixel-sharp --sharp-picture-fit stretch.

## Defaults

- Default Patches: filter off, Stretch to Screen off (nothing installed), AI 4K Filter style, Strength 50.
- Owner's Defaults: filter on (AI 4K Filter, Strength 50), Stretch to Screen off (black bars).
- Select All: filter on, Stretch to Screen off. Deselect All: filter off, Stretch to Screen off.
- scripts/build_release.py checks both buttons.

## The HD art slot (for feat/hd-shadow-renderer-vv1)

HD is drawn by the same companion and reads HDScale= from the same ini. What the HD row needs from this layout:

- `self.upscaling_hd_frames[game]`: an empty ttk.Frame between the filter box and the preview on each game's page;
  the HD branch packs its "HD art: Disabled / 2x / 4x" choice into it (a per-game tk.IntVar, saved in its own key).
- `upscaling_companion_needed(filter_on, fit, hd_scale=0)` (module function in the GUI): the HD branch passes its
  scale, so HD alone also installs the companion (and `App._upscaling_fit_only_ids` passes it too).
- The ini: `sharp_picture_ini_text(game)` in src/vv_fun_patcher.py appends `HDScale=` (the kit's ini_text stays
  untouched).
- The preview: `App._upscaling_preview_settings(game)` returns (style, strength, stretch); HD can extend it.

## For the picture kit (FP chat): no kit change needed

- The style: plain game pixels made big -- Pixel-Sharp (`Style=pixel-sharp`). Strength= is ignored by that style.
- The fit: `Stretch=0` keeps the shape (black bars; a click on a bar does nothing), `Stretch=1` fills the screen.
- How it is chosen: the patcher installs Sharp Picture.dll when the filter is on OR Stretch to Screen is chosen; with
  the filter off it writes `Style=pixel-sharp` and `Stretch=1`.
- Generic settings key: `upscaling_fits` {game: "off"|"stretch"}; the filter tick stays each patcher's own patch id
  (VV: vvN_sharp_picture; FP: sharp_picture).
