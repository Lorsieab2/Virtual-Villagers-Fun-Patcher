# Picture speed measuring tools (measurement only, never shipped)

These measure what Sharp Full Screen Picture (the AI 4K Filter, Pixel-Sharp) costs in a running game: CPU, GPU,
time per frame, and the time from a click or key to the new screen showing. They were written for the owner's
request of 2026-12-10 ("for the final release, please optimize the game speed with the upscale work as much as
possible"; the lag on popups and screen changes first). Results are in the pull request that added them and in
docs/4k-filter-design.md.

Nothing here is part of the patcher or of a release: no file is built by the release scripts, and the built
probe and injector must stay outside the repository.

## Files

- `perfprobe.c` -- `perfprobe.dll`: loaded into the game, it wraps the game's `SDL_UpdateTexture` and
  `SDL_RenderPresent` imports (whatever they hold: SDL2.dll or VVFP Sharp Picture.dll's hooks) and records per
  frame the time inside each, whether the picture is byte-identical to the previous one, and the client size, in
  shared memory. It writes no file.
- `inject.c` -- `inject.exe <pid> <probe dll> <picture width>`: loads the probe into a running test copy.
- `build.ps1 -OutDir <folder>` -- builds both (32-bit, static CRT). Optional `-VsTools`, `-SdkRoot`, `-SdkVersion`.
- `measure.py` -- starts a test copy, sizes its window (work area, or `--full`: the client area the screen's size,
  what full screen draws), injects the probe, records for N seconds, posts keys/clicks to the game's window only,
  then closes the game with WM_CLOSE (ends the process it started only if it has not quit after 20 s). Writes a
  JSON summary; `--shots` also saves pictures of the window (PrintWindow) to check the picture by eye.

## How to use

1. Build: `powershell -File tools\perf\build.ps1 -OutDir <a folder outside the repository>`.
2. Make a TEST COPY of a game install in a folder of its own, patch it with the patcher (Sharp Full Screen Picture
   + Fix Vanilla Bugs), set `FullScreen=0` in its `ldw.ini`, and rename its exe to a name no save folder has yet:
   the game keeps its saves in `Documents\LDW\<exe name>`, so a new name means a new, empty save folder. Never
   run a real install or a real save folder. Note the real save folders' times before and check them after.
3. Measure (VV5 shown; VV1-VV4 pictures are 800 wide):

   ```
   python tools\perf\measure.py "<copy>\VV5 Speed.exe" 1024 vv5_after.json 40 --tools <build folder> --full ^
       --keys "enter,enter,click:0.68:0.93,click:0.578:0.54" --shots
   ```

   For "before", put main's `VVFP Sharp Picture.dll` into the copy's `Virtual Villagers Fun Patcher Files`
   folder and run the same line.
4. Delete the test save folder afterwards (only the one named after the test exe).

## What the numbers mean

- `cpu_pct_of_one_core`: the game's process CPU time over wall time.
- `gpu3d_pct`: the GPU 3D engine utilization of the process (Windows performance counters, once a second).
- `update_ms`, `present_ms`: time the game's thread spends inside SDL_UpdateTexture / SDL_RenderPresent per frame
  (with the filter: the copy and upload / the filter's drawing and present).
- `identical_frames_pct`: frames whose picture is byte-identical to the one before (still screens, popups).
- `keys[]`: per posted key or click: `to_game_frame_ms` (until the game hands SDL its first changed picture),
  `to_presented_ms` (until that picture's SDL_RenderPresent returned: drawn and handed to the window -- the
  precise figure), `to_window_ms` (until a PrintWindow copy of the window shows a change; coarse: each copy of a
  big window takes tens of milliseconds, so it carries a floor of about 80-120 ms), `drawing_adds_ms`.
  Posted input is read when the game polls for it, so `to_game_frame_ms` varies by tens of milliseconds;
  `to_presented_ms - to_game_frame_ms` is the part the filter controls.
- The machine's load matters: compare before and after on the same machine, back to back.
