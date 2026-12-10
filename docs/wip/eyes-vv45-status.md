# WIP: neat eye whites on VV4/VV5 heads (paused 2026-12-10)

Paused on the owner's word ("pause for now I'm gonna travel put everything on github now"). Branch
`fix/eyes-vv45`, started from the head of `fix/gate-103-lips` (PR #988, since merged into main). Not merged with
main yet, no PR opened.

## The owner's request (2026-12-10)

Of VV4 male_heads10 row 20 frame 5 on Ebony: "fix this guy's eyes. the right one should be like the left. same for
all heads", then "i mean the right eye is not a neat circle like the left one. and the smeared eye too."  Earlier the
same day: "the eye whites are already correct so the rest of the light pixels are skin" (so no eye white grows past
the stock art).

Rule as relayed: each eye's untoned white is a neat shape like the cleaner eye mirrored (allow for 3/4 views and
profiles); a chipped stock eye-white pixel gets untoned; light pixels beside the eye outside that shape (the smear)
get toned. Never tone iris, pupil, brow, lashes, the drawn lid line, hair, headbands, masks, face paint or lips.

## What is done (committed on this branch)

- `scripts/skin_gate_eyes_vv45_2026_12_10.py`: the reviewed list `SMEARS` (103 frames, 263 pixels) and its writer
  (`--write` puts each pixel in at the sprite's alpha on mask.png and every skin_XX.png, then re-pins the manifest).
- The marks are WRITTEN for all twelve VV4/VV5 head sheets (`assets/skin_tones/owner_edits/vv4|vv5/<sheet>/`) and
  `assets/skin_tones/owner_edits/manifest.json` is re-pinned.
- `scripts/skin_marks_audit.py`: `owner_eye_smears()` puts the list in the owner-approved column (quote and date).
- `tests/test_skin_gate_eyes_vv45.py`: new tests (list size, VV4/VV5 heads only, the owner's frame, not a lip or a
  crown, marked on every layer at the sprite's alpha, counted only as owner-approved).
- `tests/test_skin_marks_audit_exceptions.py`: APPROVED pins updated for the new pixels.

Per sheet (frames, pixels): VV4 male_heads00 8/11, male_heads10 12/20, female_heads00 5/11, female_heads10 3/9,
BigHeads00 13/43, BigHeads10 8/28; VV5 male_heads00 10/15, male_heads10 13/22, female_heads00 4/10,
female_heads10 2/3, BigHeads00 12/55, BigHeads10 13/36. Untoned (chipped whites): 0 -- the audit already reads
"eye whites toned" 0 on VV4/VV5 and no chipped white was found.

The owner's frame, VV4 male_heads10 r20 f5: `"22:21-22 23:21-22 24:19"` (the white strip across the nose bridge cut
back to one pixel beside each iris, and the cream pixel under the left eye). The same face in VV5 male_heads10 r20 f5
gets the same five pixels.

Audit totals (VV4 / VV5), before -> after: owner-approved 379 / 67 -> 501 / 208; white left out 728 / 410 ->
730 / 413; light left out 149 / 91 -> 149 / 92; every other count unchanged; eye whites toned and part shares 0.
VV1-VV3 unchanged (another helper does those).

## What is left

1. **Run the skin tests** (`tests/test_skin*.py`, with the games' art in `research/game-images`). The run was
   stopped by the pause, so nothing is confirmed yet; expect to fix pins if another test counts these sheets' marks.
2. **Look at the small white-left-out / light-left-out rises** (+2/+3 and +1): pixels the cuts left closed in by skin.
   Decide whether to add them to the list or leave them.
3. **Owner/coordinator check by eye** of the pages (stock | Ebony before | after | Porcelain before | after | Ebony
   after zoomed on the eyes), VV4 male_heads10 r20 f5 first. Rebuild them with `docs/wip/eyes-vv45/mosaic.py` against
   the marks BEFORE this branch's mark commit (e.g. a worktree at the branch point) -- after the write, "before" and
   "after" render the same.
4. Merge origin/main into the branch (no rebase), commit without "WIP:", then a PR.

## How the list was made (`docs/wip/eyes-vv45/`)

- `detect2.py <repo> <out dir> [vv4 vv5] [--only game:stem:row:frame]`: the detector. Per head frame it finds iris
  blobs (unmarked dark or colored pixels with unmarked light on their row, with a dark/colored heart), pairs two at
  one height, then proposes:
  - the strip between the eyes: on a row where unmarked light runs unbroken from one iris to the other, the light
    further from each iris than the widest outer white of either eye (that row or the next); both eyes must show an
    outer white; dropped if the cut leaves the two whites joined;
  - frontal faces only (eyes equally far from the face's sides): a cream pixel (chroma >= 0.045) right under an iris
    where the other eye, mirrored, has no light.
  Light = unmarked, L >= 0.75 with chroma < 0.09 or iris-tinted, or hueless gray L >= 0.5. Writes one npz per sheet
  and `list.txt`.
- `review.py <repo> <npz dir> <out dir>`: compact review pages (eye crop: stock outlined | Ebony before | after).
- `todict.py <npz dir> <out dir>`: drops the rejected frames (REJECT inside) and prints the SMEARS lines.
- `mosaic.py <repo> <npz dir> <out dir> --first vv4:male_heads10:20:5`: the 6-column pages.
- `zoomgrid.py`: one frame with a coordinate grid (stock | Ebony | mask), for checking single pixels.

Rejected by eye (19 frames): VV4 male_heads00/10 r23 f5; female_heads00 r12 f4, r17 f4; female_heads10 r12 f4,
r25 f3; VV5 male_heads10 r24 f6, r26 f0; male_heads00 r26 f0, r26 f3; female_heads00 r13 f6, r20 f4, r24 f5;
female_heads10 r15 f2, r25 f2, r25 f5; BigHeads00 r15 f5; BigHeads10 r7 f4, r15 f5 (profiles, face edge, face
paint/masks, hair, and cuts that left a ragged white).

Earlier tries that failed: the first eyes.py (toned cheeks, face edges and brows; mirrored the narrow far eye in 3/4
views), and the eye gate's own pupil finder, which merged the owner's man's left eye with his brow and missed his
right eye. The row-run model above replaced both.
