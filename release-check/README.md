# v1.35.104 release check, phase 1: the tests CI skips

Throwaway branch, cut from main aa1581a41. Not for merging.

CI runs the normal suite on every push. Phase 1 is everything CI does **not** run: the tests it skips.
The list comes from main's CI run 49148157541 (commit 8162381, all six shards' JUnit reports).
Only five test files changed between 8162381 and aa1581a41, and none of them adds a test that needs the games.

That run had 14,227 cases: 8,683 ran and 5,544 skipped. They skip because:

- 28 are on the conftest RELEASE_ONLY list, plus the farmers VVFP_RELEASE gates (tests/test_game_mechanics_farmers_vv1..vv5).
- About 5,070 need the stock games, their art or their game data, which are gitignored.
- Three whole files skip at collection: test_vv2_stuck_walks_native, test_vv2_stuck_villager_emulation and test_keep_carried_vv1.
- 186 need a package or Tk that CI lacks.
- 158 or more need the MSVC toolchain.
- 54 are withdrawn features and always skip.
- About 40 more need something else: the Story TEST build, SDL2.dll or a large village.

## Files

| File | What it is |
|---|---|
| `node-ids.txt` | All 5,544 ids, one per line. A bare file path (the three whole files) means every test in it. |
| `shard-0.txt` .. `shard-5.txt` | The same ids split by CI shard: 888, 1069, 1011, 944, 687 and 945. |
| `ids-per-file.tsv` | The number of ids in each file (564 files), with its CI shard. |
| `vvfp_select.py` | A pytest plugin. With `VVFP_SELECT_LIST=<list>`, it keeps only the listed ids and deselects the rest. `VVFP_SELECT_MODE=drop` does the opposite. |
| `run_phase1.py` | The parallel runner. |

The runner follows scripts/run_tests_parallel.py:

- one pytest process per file, with `--release`;
- `src` on PYTHONPATH, and a short `--basetemp`;
- largest files first;
- each failing file is run again alone.

It also writes per-file JUnit XML, `-rfE` output and `progress.jsonl`, with faulthandler set as in CI.

## (a) Command lines

From the repository root, with requirements-dev installed and Tk available. PyYAML is also needed: one CI skip is "could not import 'yaml'".

```
python release-check/run_phase1.py 6
python release-check/run_phase1.py 6 0,1,2      # only some CI shards
python release-check/run_phase1.py 6 3,4,5 <out dir>
```

- Arguments: workers (default 6), CI shards (default `0,1,2,3,4,5`), and the output folder (default `<temp>/vvfp-release-104`).
- Results go to `summary.txt`, `progress.jsonl`, `logs/` and `junit/`.
- The shard split is scripts/ci_test_shard.py's split for 6 shards. It deals files out by byte size, so a checkout with other line endings than CI's (CRLF, Git for Windows' default) may put a file in a different shard. The set of tests is the same either way.

For each file, the runner runs:

```
set PYTHONPATH=src;release-check
set VVFP_RELEASE=1
set VVFP_SELECT_LIST=release-check\node-ids.txt
set VVFP_SELECT_MODE=keep
python -X faulthandler -m pytest -q -rfE --release -p no:cacheprovider -p vvfp_select ^
    -o faulthandler_timeout=600 --basetemp=<short temp>\vvp1\par_<file stem> ^
    --junit-xml=<out>\junit\par_<file stem>.xml tests\<file>.py
```

- For tests/test_event_collection_files.py, use `faulthandler_timeout=3600`, as CI does.
- Without the runner, one process for everything also works. CI's notes say one process per file is safer, because of native faults in the emulator files.

```
set PYTHONPATH=src;release-check
set VVFP_RELEASE=1
set VVFP_SELECT_LIST=release-check\node-ids.txt
python -m pytest -q -rfE --release -p vvfp_select tests
```

Environment variables:

- Required: `VVFP_RELEASE=1`. `--release` sets it too.
- Do **not** set `VVFP_ALLOW_NO_FIXTURES`. With the games staged it must not be needed.
- Optional: `VVFP_FARMERS_CYCLE=all` runs every LIVE_CYCLE seed, not only seed 1. It is much slower.
- Optional: `VVFP_KAL_TREE=<dir>`, a copy of a large village, for its one test.
- Optional: `VVFP_SDL2_DLL=<path>`. See below.

## (b) Staging

Everything below is gitignored. It is never committed.

1. **Stock executables.** Each must be a *writable* copy, never the installed game. Some tests overwrite or delete their copy, and a read-only copy fails them. Each must match data/builds.json.

   | Game | File | SHA-256 |
   |---|---|---|
   | vv1 | `Virtual Villagers - A New Home.exe` | 1EC790B927741081D5CE13A48FB76983A4FD4336EA08F89317872643760AF03D |
   | vv2 | `Virtual Villagers - The Lost Children.exe` | 46C1503C209255C9CDEFA941DB2F449C8CF8E2CDD5C7D13CD975326E377ED677 |
   | vv3 | `Virtual Villagers - The Secret City.exe` | 8BC5DB382D02BC5C21AD5F607580D60FF44A6519CC7EB133F03113BAACAE6503 |
   | vv4 | `Virtual Villagers - The Tree of Life.exe` | 6D27A429FFCA5F1F71FDD7ECA761ED1BB67E85F976494BA178B3D7BE01F1B220 |
   | vv5 | `Virtual Villagers - New Believers.exe` | 92946781980220E9D1A2E6C573925519934608F5215F4A0F8CE3B90088C5C65D |

   Put each in **both** places:
   - `research/stock-executables/<file>` (all five in one folder);
   - `inputs/<game>-stock-copy/<file>`, for example `inputs/vv1-stock-copy/Virtual Villagers - A New Home.exe`.

2. **Game art.** Put each game's `Images` folder at `research/game-images/<game title>/Images/`, for example `research/game-images/Virtual Villagers - The Tree of Life/Images/`. Do this for all five titles: A New Home, The Lost Children, The Secret City, The Tree of Life and New Believers.

3. **Game data**, under `research/game-data/`:
   - `vv2/grown_village.ldw`
   - `vv3/` (read by one test)
   - `vv4/cmap.dat`
   - `vv5/lcmap.dat` and `vv5/image_sizes.json`

4. **SDL2.dll** (optional, for test_big_window, test_fullscreen_mouse and test_sharp_picture). Use the games' own SDL2.dll 2.0.3, SHA-256 D197286029C12F95C519BB7F7E41D07C20CA134E66FD7E2B59015ED11551FABD. Put it in any `inputs/vvN-stock-copy/SDL2.dll`, or point `VVFP_SDL2_DLL` at it.

5. **Toolchain.** The MSVC x86 toolchain that the pins were built with (14.52) is needed by test_committed_dlls_match_their_source and test_dll_builds_are_deterministic. Both are release-only, and the other MSVC-gated tests need it too.

run_phase1.py does not check the staging. To check it first, use scripts/run_tests_parallel.py's check: `python -c "import sys; sys.path.insert(0, 'scripts'); import run_tests_parallel as r; print(r.missing_for_release())"` should print `[]`.

## (c) Known laptop-only causes (ignore them if they appear for these reasons)

These come from the v1.35.103 dry run on the laptop (main c5b0d2d4d). Each was checked there.

- **Read-only staged exes.** test_patcher `StockIntegrationTests::test_folder_validation_requires_the_expected_exe` and `::test_invalid_bulk_input_writes_nothing` fail with PermissionError. Copy the exes writable (step 1).
- **Long TEMP.** test_log_tools `ApprovalTests::test_exactly_the_slots_markers_are_cleared_...` failed for VV2-5 when TEMP was long. Fixed in #1023, which is on main, so it should no longer appear. It is not in phase 1 anyway.
- **CRLF checkout.** test_skin_tone_workbench `Guides::test_written_then_up_to_date` failed on the laptop's CRLF checkout. It is in phase 1. A failure here that names line endings only is this cause.
- **Venv launcher.** test_save_backup `WindowsProcessesTests::test_a_process_is_really_paused_and_resumed` fails when `sys.executable` is a Windows venv launcher: the launcher starts the real interpreter as a second process, so pausing the launcher's pid leaves the worker running. CI uses the real interpreter. It is not in phase 1.
- **Busy desktop.** test_save_backup's two refusal tests (`...cannot_be_opened...` and `...another_name...`) hit WinError 32 under load and pass when run alone. They are not in phase 1.
- **Missing MSVC 14.52.** The DLL-rebuild tests (step 5) fail or skip without the exact toolchain.
- **Missing stock art.** The laptop has only VV4 and VV5 art, so VV1-3 art tests skip there.
- **Tk on a busy desktop.** Window tests can be flaky under heavy load. Rerun them alone.
