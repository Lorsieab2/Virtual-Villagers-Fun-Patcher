# HD Remaster (approach 2) for VV1-VV5: status (paused 2026-12-10)

Branch `feat/hd-approach2-vv1`, draft PR #987. Not merged and not released. Paused at the owner's request ("pause for now I'm gonna travel").

## What works, per game

All five games have the same code. It has not been seen in a running game yet.

| | VV1 | VV2 | VV3 | VV4 | VV5 |
|---|---|---|---|---|---|
| Hook sites confirmed (capstone + IDA on copies), byte-checked against the stock exes in tests | yes | yes | yes | yes | yes |
| Loader + Ex blitter detours through `native/shared/install_sites.h` (both or neither) | yes | yes | yes | yes | yes |
| SDL_UpperBlit / SDL_FreeSurface / SDL_FillRect import slots (fills go to the kit's `ua_filled`) | yes | yes | yes | yes | yes |
| One D3D9Ex device and one present with the AI 4K Filter; HD drawn over the filter, with HD Mix | yes | yes | yes | yes | yes |
| 4x art made at patch time (`src/vv_hd_art.py`) | made once on a test copy | not run | not run | not run | not run |
| Live check / speed numbers | not done | | | not done | not done |

**The VV1 patch-time run** used a test copy and the kit's shared waifu2x (cunet, noise 0):
- 150 of 155 pictures have 4x art. The other 5 couldn't be read or failed the 4x4 averages-back check, and the filter draws them.
- It took about 19 minutes the first time; a re-patch reuses the art, which is keyed by the source's SHA-256.
- The art takes 341 MB on disk.
- With everything resident it needs about 1.25 GB of VRAM lossless, or about 313 MB as DXT5.

**Safety and speed:**
- If HD fails, it turns off for the session and the filter keeps drawing.
- Watchdog: if 3 windows of 90 frames average over 40 ms a frame, HD turns off.
- Art is sent to the kit's worker when HD starts or when a picture is loaded.

## The owner's decisions

- **Owner's Defaults:** "Owners defaults = 50% 4k filter + lossless art". Sharp Full Screen Picture is on at Strength 50, HD is on (`HD=1`), and the art is lossless (`HDCompressed=0`). The filter runs under the HD art.
- **Default Patches:** HD off.
- **"Compressed art (for weak computers)":** a checkbox in the Sharp Picture row's Settings window, off in both. It writes `HDCompressed=1` (the kit's key), and the DLL sets the kit's `ua_compressed` from it.
- **No game art ships:** the 4x art is made at patch time from the player's own game, the same rule as Skin Tones.
- **Skin in HD uses a mask plus a tone LUT,** with no per-tone 4x copies. The format was agreed with FP, and VF uses the same:
  - per sheet, a 1x mask `vvfp_skinmask_<sheet>` (the share 0..255 in r = g = b = a);
  - per sheet, `hd_cells_<sheet>.txt` holding "cw ch";
  - per tone and sheet, `hd_lut_NN_<sheet>.png`: 256 wide, indexed by Rec.601 luminance `(77R+150G+29B)>>8` of the untoned art; one row per cell, row = y * columns + x; the toned RGB;
  - each row is filled from the exact pairs: pairs sharing a luminance are averaged, gaps are interpolated linearly, ends are held flat, and rows with no skin are identity gray.

  The patcher writes these into "Upscaled Art" when Skin Tones is on.

## Open CI items

- Both failures on 4e0140b29 are fixed in 85c19ee55: install sites, and the translation exclusions for "Upscaled Art" and "Sharp Picture". A CI run on the new head is still to be checked.
- The all-or-none emulator cases skip locally (no stock inputs in the worktree); CI runs them.

## Waiting on FP's kit (picture kit 8.0-pre)

- `ua_loaded` will queue the art job itself. When it does, drop VV's early send (`hd_preload`, `hd_preload_one`).
- The skin shader that reads the masks and LUTs.
- Art cache, DXT compression, load-ahead and canvas sizing: the kit's. VV builds no cache.
- The kit was updated byte for byte to feat/kit-v8 6219b8b: `upscaled_art.h` is 62f2f718..., `upscaled_art.hlsl` is fa37e39d....

## What's left

1. Check CI on the head and fix anything it finds.
2. **Live check:** VV1 first, then VV5. Use a patched copy with a RENAMED exe and a new Documents\LDW folder, and use FP's `game_driver.py` / `busy_run.ps1` so the numbers match. Measure:
   - CPU/wall over 40 s, maximized, game time running: the AI 4K Filter alone vs HD on vs HD + filter;
   - frame time on a screen change and a popup;
   - RAM, VRAM and load time.

   Take screenshots of 1x vs filter vs HD.
3. Make the 4x art for VV2-VV5 and report patch time per game. Use worker processes if it's too slow.
4. Check whether 1.25 GB of lossless art fits on an Intel integrated GPU. If not, it depends on FP's per-screen subset or the compressed option.
5. Night, dusk and weather tints: the games only import SDL_FillRect, which is followed. Tints drawn as blits are followed by the blit hooks. Check the rest live.
6. Text has no HD, because there is no font art.
7. When FP's `ua_loaded` queueing ships, pull the kit and remove the early send.

## How to resume

Check out `feat/hd-approach2-vv1`. Build with `scripts/build_vvfp_sharp_picture.ps1`; re-pin the DLL's SHA-256 in the five `data/vvN_sharp_picture_feature.json` files if it changed. Then run `tests/test_sharp_picture.py`, `tests/test_picture_kit.py`, `tests/test_translations_patch_coverage.py` and `tests/test_companion_installs_all_or_none.py`. waifu2x comes from `WAIFU2X_EXE` or a `Tools\waifu2x` folder beside the patcher.
