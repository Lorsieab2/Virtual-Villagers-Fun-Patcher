# Light spots on VV1-VV5 heads: WIP status (2026-12-11)

Branch `fix/light-spots`, off PR #991's head (eafe8dc61).

## The owner's words (relayed 2026-12-11)

- "Make sure all light spots are covered on the face!!! Tell vv too"
- "Look at the hair color first and note its shape"
- "And use learning to paint the right pixels!!!"

Only the eyes, brows, lips and hair stay untoned. Every other light pixel on a face is skin.

## The coordinator's plan

1. **Find the hair first.** On each head, find the hair's palette (its colors) and its shape: hairline, bangs, sideburns, buns, strands over the face. A light or orange-tan pixel inside that shape that matches the palette is hair. Any other light face pixel is skin, unless it is an eye white or iris, a brow or a lip.
2. **Train a small pixel classifier** on the labels we trust.
   - The labels: the current marks, the reviewed lists, eyes, lips, OUT/UNTONE and the hair shape.
   - Report the held-out accuracy per game, plus the skin/hair/eye confusion.
3. **Let the classifier propose the untoned face pixels.**
   - Render Ebony before/after pages, biggest changes first, and send them to the coordinator for review by eye.
   - The final marks come from a reviewed list, `scripts/skin_gate_light_spots_2026_12_11.py`, with tests, the same way as the earlier gates.
   - Keep the classifier in `scripts/` so the VF chat can reuse it.

VF found the spots in these places, so check them first on Ebony:
- temples, sideburns and the hairline next to black or gray hair;
- rims beside the eyes and brows;
- dots along the jaw and cheek outline.

The likely cause is the "orange/yellow things are not skin" cut (`ORANGE_HUES` / `orange_out`: hue 50-110, chroma above the row's complexion) in the automatic mask builder. The shipped marks are the `owner_edits` layers, so a listed pixel does get toned.

## Done

- `scripts/skin_pixel_classifier.py` is written but not run yet. It has no paths and no game names. It has:
  - `hair_of` (hair mass, palette-grown shape, palette distance);
  - `features` (19 features per pixel);
  - `labels`;
  - `train` / `predict` (scikit-learn `HistGradientBoostingClassifier`; scikit-learn 1.9.1 is installed);
  - `confusion`.
- `docs/wip/light-spots/run.py` is the VV driver. Run it as `python -B docs/wip/light-spots/run.py <repo> <out dir> [vv1 ... vv5]`.
  - Per game it builds the labels and features for every head frame. It uses the repo's eye-white rules plus the owner's OUT list and UNTONE as the eye guard, and LIPS for the lips.
  - Every third head row is held out for the accuracy and confusion numbers.
  - It writes `<game>_<stem>.npz` (add/hold), `list.txt` and `report.txt`.
  - Candidates are untoned pixels with OKLab L of 0.45 or more inside the face hull, joined to marked skin, and never an eye or a lip.
  - A candidate becomes an add when the model says skin with p of at least 0.5 and the pixel is not in the hair shape.

## Label leak fixed (2026-12-11, after the restart)

The VF chat found the leak. `to_skin` was 0 on every marked pixel. `in_hair_shape` grew only through unmarked pixels. Both let the model learn "unmarked = not skin" (VF1: 0 adds of 197k candidates).

- Both are gone from `FEATURES`. The hair shape is now only a gate: a pixel inside it is never added.
- The fallback eyes and the hair mass no longer look at the marks inside the face.
- `tests/test_skin_pixel_classifier.py` marks and unmarks pixels inside a synthetic face and checks that no feature of any pixel changes. It fails on the old code.

## Not done: resume here

1. Run the driver on VV4 first (the trial run was stopped for the restart and gave no results), then on all five games. Read `report.txt` and check the accuracy and confusion.
2. Render Ebony before/after pages, largest changes first. The sweep's page tools can be adapted for this: per-sheet pages, plus a page of the largest changes.
3. Send the pages and per-game counts to the coordinator before committing anything final.
4. After review, write `scripts/skin_gate_light_spots_2026_12_11.py` and its tests.
   - Follow the pattern of `skin_gate_highlights_sweep_2026_12_10.py`: a reviewed list plus DOUBTFUL, and a `--write` that puts pixels in at the sprite's alpha and re-pins the manifest.
   - Hook it into `skin_marks_audit.py` (owner-approved) and the eye-white test exemption in `tests/test_skin_vv45_heads_full.py`.
   - Re-count the APPROVED pins.
   - Keep the coordinator's rejects held: `vv1:female_heads:0:3`, and every frame of `vv3:male_heads_old:10`.
   - Keep the approved holds: light hair such as the vv5 BigHeads10 r25 dreadlocks, and the real eye whites of the big heads.
   - Copy VV1 adds to the grey heads where the art is identical.
5. Run the skin, sprite, manifest and release tests (`pytest -k "skin or sprite or manifest or release"`), then delete this file and `docs/wip/light-spots/`, and open the PR.
