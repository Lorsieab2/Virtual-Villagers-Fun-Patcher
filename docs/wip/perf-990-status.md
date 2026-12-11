# WIP: PR #990 (Sharp Picture speed) -- status and resume steps

Delete this file before #990 merges.

## Done
- ResetEx gets a copy of the present parameters (Codex thread resolved).
- The harness checks a window -> screen size -> window round trip: one device, 2 ResetEx, never made again (all five games).
- Transparency log regenerated. CI was green on 1fbc81523.
- tools/perf/measure.py now also reports:
  - time to window;
  - RAM (working set, private, peak) at the start and end of the measured stretch;
  - disk read/write during it;
  - the process's GPU memory;
  - `--settle` (wait for loading);
  - window actions (minimize, restore, away, back).
- Live, isolated (saves redirected to a throwaway Documents folder; the owner's Documents\LDW snapshotted file by file before and after each run, unchanged every time):
  - VV1, the game's own Options > Fullscreen On/Off + Done: window 1536x1152 <-> full screen 2560x1600 twice, minimize/restore twice while full screen, away/back.
    - The picture was right in every screenshot. No crash; clean quit.
    - A focus steal by another program minimized the full-screen window once; restore brought it back correct.

## Live checks still owed (after the restart)
1. VV5 full-screen toggle cycle (run was in progress at the restart).
   - VV5 Options clicks in the 4:3 window: Options 0.344,0.865; On 0.411,0.538; Off 0.525,0.538; Done 0.5,0.792.
   - Full screen 16:10 with bars: x' = 0.0833 + 0.833 x.
2. Big Window path (VV1 copy patched with big_window + fix_vanilla_bugs) toggle cycle.
3. Village popups with a COPY of a mature owner save, placed only in the redirected Documents.
   - Popups: Villager Details, island event / Pick Island Event list, tech screen, screen changes.
   - Compare before (main) and after (this branch).
4. Performance-standards profile (section 14), per game, with mature saves:
   - original picture (the redirect-only build with the picture hooks off) vs main vs this branch;
   - frame-time consistency, CPU, GPU, RAM, VRAM, time to window, disk, memory growth over a long run, two games at once.
5. Then the frame-timer investigation (new branch perf/frame-timer): disassembly first, live checks after.

## How the isolated live runs are built
- A scratch copy of the DLL source (never committed) adds the HD helper's Documents redirect (SHGetSpecialFolderPathA, CSIDL_PERSONAL -> VVFP_TEST_DOCUMENTS) to the NORMAL build, so the frame path is the shipped one.
- An environment switch leaves the picture hooks off for the baseline.
- Before = origin/main source, after = this branch.
