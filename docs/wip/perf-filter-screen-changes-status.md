# WIP: picture filter speed (lag on popups and screen changes) -- status 2026-12-10

Branch `perf/filter-screen-changes`. Paused at the owner's request (travel). No PR opened yet.

The ask (owner, relayed 2026-12-10): speed up all upscaling and filter work, the AI 4K Filter (Sharp Full Screen
Picture), Pixel-Sharp, Big Game Window; fix the "noticeable lag with popups and changing screens" first. Later
directive: "Why not just cache all the graphics once and load once at runtime?" -- every GPU resource made once,
kept for the session, nothing recreated, recompiled, re-uploaded or reset on a popup or screen change; any table
computed once.

## How it was measured

- Patched copies of the five stock games (Sharp Full Screen Picture + Fix Vanilla Bugs), renamed exes
  ("VVn Speed Test.exe", and renamed stock copies for the vanilla baseline), windowed (`FullScreen=0`).
- A measurement-only probe DLL (never shipped, kept outside the repository) injected into the test copy wraps the
  game's SDL_UpdateTexture and SDL_RenderPresent import slots (on top of the filter's hooks) and records, per frame,
  the time inside each and the frame interval; it also notes whether the frame is byte-identical to the previous one.
- Process CPU time / wall time over 40 s; GPU 3D engine utilization of the process (performance counters).
- "Full-screen size": the window's client area set to the whole screen (2560x1600) without activating it, which is
  what full screen draws (VV5 then runs the 4x stage too). Real full screen was not used, to keep the screen free
  for another chat's live test that was running at the same time.
- The machine (Intel iGPU, the only Direct3D 9 adapter) was shared with other chats' test suites and a live VF
  test during all runs: absolute numbers are noisy; compare within a row.
- The title screen was used (no save in the test folders). Popups were opened with clicks posted to the test
  window only (Start Over's "Are you sure" popup, Options, Help).

## Measurements so far

"before" = main's DLL; "after" = this branch. update / present = time the game's thread spends inside our
SDL_UpdateTexture / SDL_RenderPresent per frame.

| game, size, screen | build | CPU (% of one core) | GPU 3D | update ms (mean) | present ms (mean / p99 / max) |
|---|---|---|---|---|---|
| VV5, window 2538x1472 (2x), title (98% identical frames) | vanilla | 59 | -- | 5.6 (SDL's own) | 3.6 / 13.6 / 23 |
| | before | 58-77 | -- | 7.0-9.2 | 3.7-5.0 / 12-17 / 38-39 |
| | after (skip unchanged only) | 32-45 | -- | 5.3 | 0.15-0.3 / 5-7 / 14-31 |
| VV5, full-screen size 2560x1570 (4x), title | before | 81 | 39% | 10.1 | 5.7 / 14.6 / 28 |
| | after (skip unchanged only) | 29 | 1.4% | 5.6 | 0.1 / 3.5 / 26 |
| VV1, window (4x), animated title (0-5% identical) | vanilla | 25 | 6% | 2.4 | 2.4 / 8.8 / 15 |
| | before | 15-31 | 14-20% | 2.6 | 1.3-2.3 / 6-10 / 16-21 |
| | after (skip unchanged only) | 21-34 | 3-35% | 3.1-3.2 | 0.5-1.3 / 6 / 12-67 |
| VV1, full-screen size (4x), animated title | before | 79 | -- | 9.4 | 5.1 / 13.5 / 21 |
| | after2 (+ staged upload, no SDL upload) | 41 | 19% | 4.4 | 3.4 / 15 / 32 |

- VV2, VV3, VV4: test copies were patched but not measured yet.
- The final build (after2 + kernels cached once) passed tests/test_sharp_picture.py (13 passed, 49 subtests) but
  was not measured live yet; it differs from after2 only by the cached kernels.
- Popup and screen-change response (click to first changed pixel on screen): 60-130 ms before and after on VV5's
  title in a window, and 80-740 ms in VV1 for vanilla, before and after alike -- dominated by when the game
  samples the posted click, so this measure cannot separate the builds yet. No long frame was seen at a popup or
  screen change in any build (largest present around a change about 15 ms); the long intervals in the runs
  (0.4-8 s) all fall about 2 s after the probe starts, in vanilla too: the performance-counter query, not the game.
- Every build, vanilla too, runs at about 46 ms a frame (about 21 fps, not 30) in these runs: the game's
  SDL_Delay pacing meets the 15.6 ms Windows timer at 3 ticks. Seen with the window not active; not caused by the
  filter. Worth a separate look (Fix Vanilla Bugs candidate, timer resolution).

## Causes found

1. **Every frame was uploaded and drawn, even when nothing changed.** Title, menus and popups that stop the game's
   animation give 98-99.6% byte-identical frames, yet the filter ran all its passes and presented at 4x every time
   (VV5 full-screen size: 81% CPU, 39% GPU on a still screen). That GPU load also delays the frame that does change.
2. **The upload waited for the GPU.** Locking our DYNAMIC texture with DISCARD every frame waited for the GPU at
   full-screen size: our share of SDL_UpdateTexture was 4-7 ms a frame there (under 1 ms in a small window).
3. **SDL's own upload kept running for nothing.** SDL_UpdateTexture of SDL's texture costs 2.4 ms (VV1) to 5.6 ms
   (VV5) a frame, though SDL never draws while the filter does (it was kept only as the fallback picture).
4. **A new window size made the whole device again** (sp_free_device + sp_make_device: device, five shaders, all
   textures and targets). Only on a window size change (full screen on/off, resize, maximize), not on the game's own
   screen changes or popups -- the window size never changed during those in the runs.
5. Not a cause: shaders are already precompiled bytecode inside the DLL (fxc at build time); the 4x-to-2x
   step-down is one-way per session (no thrashing); Big Game Window is one SDL pass (nothing to speed up there).
6. Present itself costs 1-6 ms a frame at 4x (p99 up to 15 ms): driver and queue time while the GPU works. Not
   changed yet.

## What is changed (native/vvfp_sharp_picture/vvfp_sharp_picture.c)

All invisible: what is shown is the same, pixel for pixel.

- **Unchanged frames are skipped.** The game's picture is compared with the last one (row by row, into a copy kept
  in memory); a byte-identical picture is neither uploaded nor drawn, and nothing is presented -- the window
  already shows it. Drawn again after any SDL window event (the event filter sets a flag: shown, exposed, moved,
  resized, restored ...), after a resize, after a present that was not S_OK (occluded, mode change), and every 60
  frames regardless.
- **Upload through three system-memory textures used in turn** + UpdateTexture into a plain DEFAULT texture, so
  the game's thread never waits for the GPU at the upload.
- **SDL's texture is not updated while the filter draws**; sp_fail gives it the latest picture before SDL draws
  again, so the fallback still shows the current picture.
- **A new window size uses ResetEx** (9Ex keeps every shader, texture and target); the device is made again only
  if ResetEx fails. Timestamp queries are marked free after a reset.
- **The fit's kernels are worked out once** per window size and stage count, not every frame.
- Comments, the row's behavior text (scripts/build_sharp_picture_feature.py) and the five data rows re-pinned to
  the new DLL; the test DLL rebuilt.

## What is left

1. Measure the final DLL live in all five games (VV2-VV4 not measured at all yet), before/after, window and
   full-screen size; ideally in a village (needs a VV save copied into the test copy's own new save folder), where
   frames change all the time, and with real popups (island events) that stop the animation.
2. A better response measure for popups: drive the click with the game's own state (or a probe that timestamps the
   game's mouse read) instead of posted clicks, then compare click-to-pixel per build.
3. Present cost at 4x: consider SetMaximumFrameLatency(1) and/or skipping a frame's draw while the GPU is still busy
   with the last one (an event query, no waiting) -- measure the effect on lag first.
4. **Conflict with PR #983** (feat/picture-strength-103, open): it rewrites vvfp_sharp_picture.c onto the picture
   kit (native/common/sharp_picture.h, owned by the FP chat). After #983 merges, port this branch's changes:
   - for the FP chat (kit, sharp_picture.h -- not edited here): sp_ready should ResetEx on a new size instead of
     sp_free_device + sp_make_device (clear sp_q_pending after); sp_upload should use rotating D3DPOOL_SYSTEMMEM
     textures + UpdateTexture into a non-dynamic DEFAULT texture instead of LockRect(DISCARD) on a DYNAMIC one;
     sp_render should cache sp_kernel's results per (fit width, fit height, stages); Pixel-Sharp's pass gets the
     same skip of unchanged frames from the includer;
   - in VV's own vvfp_sharp_picture.c on the kit: the unchanged-frame skip (compare in sp_update_texture, the
     SDL_WINDOWEVENT flag in sp_filter, redraw every 60 frames, shown = PresentEx returned S_OK), and SDL's upload
     skipped while active with the catch-up in vv_fail.
5. Docs: add a "Speed" section to docs/4k-filter-design.md with the final numbers; transparency log entry if the
   release process needs one.
6. Then push, open the PR (not a draft if the tests pass), do not merge.

## How to resume

- Check out this branch in a new worktree (`git worktree add <folder> perf/filter-screen-changes`).
- Build: `scripts/build_vvfp_sharp_picture.ps1`, then `python scripts/build_sharp_picture_feature.py --no-build`.
- Tests: `tests/test_sharp_picture.py` needs `research/stock-executables` and `VVFP_SDL2_DLL` pointing at a stock
  SDL2.dll (about 15 minutes on a busy machine).
- The probe DLL, injector and measuring scripts lived in the session's scratchpad (not in the repository); rewrite
  them from "How it was measured" if the scratchpad is gone.
