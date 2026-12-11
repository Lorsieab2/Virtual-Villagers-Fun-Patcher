# HD Remaster (approach 2) for VV1-VV5: status (updated 2026-12-11)

Branch `feat/hd-approach2-vv1`, draft PR #987. Not merged and not released. Paused at the owner's request ("pause for now I'm gonna travel").

## What works, per game

All five games have the same code. It has not been seen in a running game yet.

| | VV1 | VV2 | VV3 | VV4 | VV5 |
|---|---|---|---|---|---|
| Hook sites confirmed (capstone + IDA on copies), byte-checked against the stock exes in tests | yes | yes | yes | yes | yes |
| Loader + Ex blitter detours through `native/shared/install_sites.h` (both or neither) | yes | yes | yes | yes | yes |
| SDL_UpperBlit / SDL_FreeSurface / SDL_FillRect import slots (fills go to the kit's `ua_filled`) | yes | yes | yes | yes | yes |
| One D3D9Ex device and one present with the AI 4K Filter; HD drawn over the filter, with HD Mix | yes | yes | yes | yes | yes |
| 4x art made at patch time (`src/vv_hd_art.py`) | made on a test copy | made on a test copy | made on a test copy | made on a test copy | made on a test copy |
| HD skin files (mask, LUTs, cells) written and checked against the format | yes | yes | yes | yes | yes |
| Live check / speed numbers | not done | | | not done | not done |

**The patch-time runs (2026-12-10/11)** used copies of each game's Images folder and the kit's shared waifu2x (cunet, noise 0). A re-patch reuses the art, which is keyed by the source's SHA-256.

| | VV1 | VV2 | VV3 | VV4 | VV5 |
|---|---|---|---|---|---|
| Pictures | 155 | 185 | 218 | 346 | 409 |
| With 4x art | 150 | 176 | 209 | 333 | 388 |
| Left to the filter (failed the 4x4 averages-back check) | 5 | 9 | 9 | 13 | 21 |
| 4x art, first time (minutes) | about 19 | 12.0 | about 24 | 36.7 | 39.7 |
| HD skin files (minutes) | 1.6 | 4.4 | 4.6 | 3.6 | 3.8 |
| On disk (MB, art + skin files) | 345 | 351 | 567 | 712 | 980 |
| VRAM if all resident: lossless / DXT5 | 1.25 GB / 313 MB | 1.48 GB / 379 MB | 1.93 GB / 494 MB | 3.56 GB / 912 MB | 4.31 GB / 1.08 GB |
| Skin sheets / LUT files | 15 / 150 | 23 / 230 | 23 / 230 | 26 / 260 | 26 / 260 |

Notes:
- **The pictures left to the filter** are soft translucent effects every time: algae, bubbles, spray, waterfalls, clouds, fog, sunbeams and light rays, VV4/VV5's trophy bars, and VV5's spell backing and front.
- **The times were measured on a busy PC** (other helpers ran games and tests, with about 1 GB of RAM free). VV3's run stopped once on an out-of-memory error in the check. The check now uses int32 and one premultiplied copy, and the run was resumed with the art it had already made.
- **VV4 and VV5 don't fit** the kit's budget lossless (half the free texture memory, 256 MB to 1.5 GB). They depend on the kit's on-demand loading, or on "Compressed art". The patch time of 40+ minutes needs worker processes or a progress bar the owner accepts.

**What the 4x art looks like** (sample crops on gray and on a checkerboard, 1x nearest vs HD):
- **Good:** backgrounds, map tiles, huts, buttons and the bitmap font are clean and sharp, with no blocking.
- **Soft transparency is eroded.** This is the biggest defect. Faint alpha shrinks or vanishes:
  - VV2's villager shadow (`peep_shadow1`) keeps 44% of its alpha, `bird_shadow` 22%, `waves_proto` 32%, and the sparkle and dust strips 57-73%;
  - 21 of VV2's 125 transparent pictures, and 13 of VV1's 94, keep less than 90% of their alpha;
  - the rainbow's faint frames disappear, and arrow glows get narrower.

  The 4x4 check doesn't catch it, because an alpha of 20 dropping to 0 is inside UA_TOL (24). A fix is for the kit's upscaler (FP's), for example an alpha channel upscaled smoothly instead of by waifu2x, or a relative tolerance at low alpha.
- **Dark rims on sprite edges.** Heads and bodies get a thin dark outline that the 1x art doesn't have, most visible on light skin and legs.
- **Small faces are redrawn.** On 40x65 heads, waifu2x changes the features: thicker eyebrows, a larger or open mouth, round cartoon eyes, lost lashes, and hair strands smoothed into bands. Overlapping legs can merge.

**Safety and speed:**
- If HD fails, it turns off for the session and the filter keeps drawing.
- Watchdog: if 3 windows of 90 frames average over 40 ms a frame, HD turns off.
- Art is sent to the kit's worker when HD starts or when a picture is loaded.

## The owner's decisions

- **Owner's Defaults:** "Owners defaults = 50% 4k filter + lossless art". Sharp Full Screen Picture is on at Strength 50, HD is on (`HD=1`), and the art is lossless (`HDCompressed=0`). The filter runs under the HD art.
- **Default Patches:** HD off.
- **"Compressed art (for weak computers)":** a checkbox in the Sharp Picture row's Settings window, off in both. It writes `HDCompressed=1` (the kit's key), and the DLL sets the kit's `ua_compressed` from it.
- **No game art ships:** the 4x art is made at patch time from the player's own game, the same rule as Skin Tones.
- **Skin in HD uses a mask plus a tone LUT,** with no per-tone 4x copies. The format was agreed with FP, and VF uses the same. `<sheet>` is the name of the sheet's 4x art file without ".png", which is the last part of the kit's listing key: `male_heads.png` for `images/male_heads.png.png`. All three files sit in the **same folder as that art file** (`Upscaled Art/images/`):
  - per sheet, a 1x mask `hd_mask_<sheet>.png` (the share 0..255 in r = g = b = a);
  - per sheet, `hd_cells_<sheet>.txt` holding "cw ch";
  - per tone and sheet, `hd_lut_NN_<sheet>.png`: 256 wide, indexed by Rec.601 luminance `(77R+150G+29B)>>8` of the untoned art; one row per cell, row = y * columns + x; the toned RGB;
  - each row is filled from the exact pairs: pairs sharing a luminance are averaged, gaps are interpolated linearly, ends are held flat, and rows with no skin are identity gray.

  The patcher writes these when Skin Tones is on. They were named `vvfp_skinmask_<sheet>` and written beside the listing before 2026-12-10; that changed to the kit's contract, and `tests/test_sharp_picture.py` pins it against `upscaled_art.key`.

## FP's kit v8 (feat/kit-v8; final hashes come after FP's full test run: pull them in, never hand-edit kit files)

- Toned sheets need no new call. `ua_loaded(surface, "...vvfp_skin_NN_<sheet>")` is recognized: the kit strips the prefix, finds `<sheet>`'s 4x art, and tones it on its worker with `hd_mask_<sheet>.png`, `hd_lut_NN_<sheet>.png` and `hd_cells_<sheet>.txt`.
- Toned art goes through the 4x4-averages-back check and the cache. Only tones that are actually drawn are made.
- The GPU art budget is half the card's free texture memory (256 MB to 1.5 GB), plus a third more loaded ahead. Stale preloads are dropped when art or skin files change, and preloads are released with the device.

## Open CI items

- CI passed on c8e1813e0 (no-numpy HD Art; the release list) on 4a23b2939 (the skin files' names and folder) and on e3368c1c3 (the check's int32 memory fix).
- The all-or-none emulator cases skip locally (no stock inputs in the worktree); CI runs them.

## Waiting on FP's kit (picture kit 8.0-pre)

- `ua_loaded` will queue the art job itself. When it does, drop VV's early send (`hd_preload`, `hd_preload_one`).
- The skin shader that reads the masks and LUTs.
- Art cache, DXT compression, load-ahead and canvas sizing: the kit's. VV builds no cache.
- The kit was updated byte for byte to feat/kit-v8 6219b8b: `upscaled_art.h` is 62f2f718..., `upscaled_art.hlsl` is fa37e39d....

## What's left

1. Check CI on the head and fix anything it finds.
2. **Live check:** VV1 first, then VV5. A script is prepared but has not been run. It has these phases:
   - **prep:** copy the read-only vanilla game, then patch the copy with the AI 4K Filter at 50, HD Mix 100 and Skin Tones. The art already made is seeded first, so the patch reuses it. Set windowed mode, and record every real save file's time and size.
   - **smoke:** the title screen for 20 s, quit, then compare.
   - **run filter / hd / hdfilter:** 40 s busy measurements with FP's `game_driver.py`, so the numbers match FP's. The three runs are the AI 4K Filter alone, HD over a 0-strength filter, and HD plus the filter at 50 (Owner's Defaults). Each run is checked against the snapshot afterwards.
   - **check** and **clean:** clean deletes only the test's own save folder and copies.

   **A renamed exe alone does not isolate VV1-VV3.** Every published VV1/VV2/VV3 build wraps GetModuleFileNameA to report the stock basename (the name-crash immunity), and the game names its save folder from that, so a renamed copy would still use the owner's real Documents\LDW\<Title> folder. The script therefore puts the TEST build of "VVFP Sharp Picture.dll" (compiled with VVFP_TEST) in the copy and sets `VVFP_TEST_DOCUMENTS` to a throwaway folder: the game's Documents (CSIDL_PERSONAL) becomes that folder. It keeps the renamed exe too, for VV4/VV5, which aren't wrapped.

   Before the first run, confirm two things: the startup loader accepts the test DLL in place of the shipped one, and the game finds its Documents only through SHELL32's SHGetSpecialFolderPathA (the import the test DLL redirects).

   The title-screen-to-village clicks come from the smoke run's screenshot. Still to measure live: frame time on a screen change and a popup; RAM, VRAM and load time; screenshots of 1x vs filter vs HD.
3. Fix the 4x art defects above, which are FP's (the kit's upscaler): soft alpha, dark rims, and redrawn small faces. Consider worker processes for VV4/VV5's 40-minute patch.
4. Check what fits on an Intel integrated GPU: 1.25 GB (VV1) to 4.3 GB (VV5) lossless, or 313 MB to 1.08 GB as DXT5. The kit's budget is half the free texture memory, capped at 1.5 GB.
5. Night, dusk and weather tints: the games only import SDL_FillRect, which is followed. Tints drawn as blits are followed by the blit hooks. Check the rest live.
6. Text has no HD, because there is no font art.
7. When FP's `ua_loaded` queueing ships, pull the kit and remove the early send.

## How to resume

Check out `feat/hd-approach2-vv1`. Build with `scripts/build_vvfp_sharp_picture.ps1`; re-pin the DLL's SHA-256 in the five `data/vvN_sharp_picture_feature.json` files if it changed. Then run `tests/test_sharp_picture.py`, `tests/test_picture_kit.py`, `tests/test_translations_patch_coverage.py` and `tests/test_companion_installs_all_or_none.py`. waifu2x comes from `WAIFU2X_EXE` or a `Tools\waifu2x` folder beside the patcher.
