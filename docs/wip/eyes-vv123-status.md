# VV1-VV3 neat eye whites: status (2026-12-10, paused)

The owner, 2026-12-10: "fix this guy's eyes. the right one should be like the left. same for all heads", then "i mean the right eye is not a neat circle like the left one. and the smeared eye too."

## Done (on this branch)

- `scripts/skin_gate_eyes_vv123_2026_12_10.py` holds the reviewed lists, per game, sheet, row and frame:
  - `UNTONE` (22 frames, 23 pixels): chipped stock eye-white pixels taken out of `mask.png` and every `skin_XX.png`.
  - `TONE` (8 frames, 10 pixels): cream smear pixels next to an eye, toned at the sprite's alpha.
  - Run `python scripts/skin_gate_eyes_vv123_2026_12_10.py --write` to write them and re-pin the manifest. It has already been run on this branch.
- Marks were written for the VV1-VV3 head sheets only, under `assets/skin_tones/owner_edits/vv1|vv2|vv3/`, and `manifest.json` was re-pinned.
- `scripts/skin_marks_audit.py` gained `owner_eyes()`. Those pixels count only as "owner-approved exceptions", never as eye whites toned, white left out or odd hue.
- Tests:
  - `tests/test_skin_gate_eyes_vv123.py` is new.
  - The `APPROVED` pins in `tests/test_skin_marks_audit_exceptions.py` were updated for vv1 male/female, vv2 all four and vv3 male/male_old/female.
  - All `tests/test_skin*.py` pass, except a last count pin that was fixed and re-run green.

### Audit totals, before -> after

| Game | Owner-approved | White left out | Light left out |
|---|---|---|---|
| VV1 | 0 -> 3 | 146 -> 146 | 46 -> 46 |
| VV2 | 36 -> 46 | 379 -> 377 | 59 -> 59 |
| VV3 | 52 -> 69 | 285 -> 282 | 92 -> 90 |

Eye whites toned stays at 0 everywhere.

## How the candidates were found (scratch tooling, not in the repo)

**1. Eyes.** Per head frame, the eyes are found with the pupil and iris rule of `scripts/skin_gate_eyes_2026_12_07.py`. Any "eye" that sits 1-4 rows above another eye is dropped as a brow.

**2. Chip candidates.** A chip is a marked pixel that meets all of these:
- near-white (L >= 0.80, chroma < 0.05);
- inside the filled white around the iris;
- on the iris rows ±1, and within 3 columns of the iris;
- with 2 or more 4-neighbors that are the eye's own untoned white.

**3. Smear candidates.** These are checked only on pairs of eyes at the same height whose stock whites are within 30% of each other in size. The cleaner eye's untoned light area is mirrored around the other iris. A smear pixel is an unmarked light pixel that meets all of these:
- outside that mirrored shape (with a 1 px tolerance);
- on the iris rows ±2;
- not on the face edge;
- with 3 or more marked neighbors;
- not a hueless pixel above the iris that touches a brow.

**4. Review.** Each candidate frame was rendered as stock | Ebony before | after | Porcelain before | after | Ebony after zoomed on the iris centers (10x), and checked by eye.

**5. What was rejected.** Rejected candidates included:
- brow ends, grey or white brows on the old and grey heads, and hair strands;
- the lid row;
- the white forehead patches (vv1 male r17 f5, vv2 male r6 f5);
- eyes whose two sides already match (vv1/vv2 female r1 f5, vv2 female r26 f5, grey female r2/r3 f5-6);
- 3/4 far eyes (vv2 male_old r25 f6).

**6. Dropped after the tests flagged them.**
- Toned pixels that are stock near-white: vv1 male / grey male r13 f5, vv2 male / male_old r9 f5, vv2 female / female_old r23 f5. The rule is that eye whites never shrink.
- vv3 female r9 f0 untone: the hairline test reads it as light skin.

**7. VV1 grey heads.** The `vvfp_grey_*` heads take the same pixels as the normal heads wherever the stock art is identical.

## Left to do

- The coordinator's by-eye check of the review pages. Regenerate them by rendering each listed frame against the marks of this branch's parent commit.
- Merge with the VV4/VV5 helper's branch. It also edits `owner_*` in `skin_marks_audit.py` and the `APPROVED` dict in `tests/test_skin_marks_audit_exceptions.py`, so expect small textual conflicts there.
- Then open a PR, after the owner returns.
