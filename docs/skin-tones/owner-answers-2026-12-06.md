# Skin Tones: the owner's answers of 2026-12-06

The release gate of 2026-12-05 (`release-gate-2026-12-05.md`) left some bodies to the owner. The owner's answers,
word for word, and what was done. The masks are changed by `scripts/skin_owner_answers_2026_12_06.py` (bodies)
and `scripts/skin_hairline_sweep.py` (every head), both run with `--images <game pictures> --write`, which also
pins `assets/skin_tones/owner_edits/manifest.json` again. No game art is in the repo; only the masks change.

Each person's rule is written for that person's own art and covers every frame of every sheet the person is in
(both walk sheets, the actions sheet and, where there is one, the big Change Appearance body in frame 0; frame 1 of
a big body row is the woman of the same number and is not touched). The same sprites were looked for in the other
games: none of these five is shared (VV1 and VV2 man 3 are two different drawings, each done with its own rule).

## The bodies

| Person | The owner | Done |
|---|---|---|
| VV5 man 18 (male_bodies01, male_bodies11, male_actions01 row 8; BigBodies row 18) | "he is wearing a medallion around his neck with a sleeveless tank top. you accidentally colored in the gold beads on his neck" | The bead strands (yellower than his skin and darker than its lit middle) and the gold pendant come out of the neck and shoulder band; his bare shoulders, arms and the neck between the strands are filled up to the beads and the tank top. The tank top stays untoned; the shins are as they were. The "khaki" the gate asked about is these bead strands. |
| VV5 man 28's shin band (BigBodies row 28) | "looks fine" | No change. |
| VV1 man 3 (male_bodies00, male_bodies10, male_actions00 row 3) | "looks ok except his brown clothed- shoulders are colored on accident" | The brown cape over his shoulders comes out; the skin's own outline beside lit skin stays. The leopard bands are as they were. |
| VV2 man 3 (male_bodies00, male_bodies10, male_actions00 row 3) | (the same answer) | The brown cloth over his shoulders, between the orange leopard bands, comes out; the bands are as they were. |
| VV4 man 28 (male_bodies02, male_bodies12, male_actions02 row 8; BigBodies row 28) | "that is a fur band. but you forgot to color the skin around the cream-colored feathers around his neck" | The skin around and between the cream neck feathers goes in (a patch of skin color, never a lone warm speck of feather shading); the feathers and the fur band below the knee stay untoned. |
| VV2 woman 20 (female_bodies02, female_bodies12, female_actions02 row 0) | "that half-toned leg is skin needs to be fixed" and "you also accidentally colored the dress a tiny bit in frame 6 (0-x from left)" | The red and pink dress comes out wherever it was toned (frame 6 and the others); the shaded leg under the skirt is filled from the toned leg in every frame. |
| VV2 man 23 (male_bodies02, male_bodies12, male_actions02 row 3) | "the man 23 is not open robed, that's a belt. he's wearing an entire shirt and pants but there's a little bit of accidental coloring on the belt" | The white shirt and the tan belt come out; his hands, neck and feet stay. |

## Every head: up to the hairline

The owner: "its better to go up to the hairline and paint instead of trying to avoid it."

On every head sheet of VV1-VV5 (young, old, the VV1 grey heads and the VV4/VV5 big heads) an unmarked pixel
touching the marked skin joins it, two rings at most (so never more than two pixels into the hair), when it is as
near the row's marked skin as `HAIRLINE_NEAR`, a lit pixel of the skin's hue, or the face's outer edge with skin
on three or more sides. Never added: an eye white or its rim, a brow (the gate's own brow test, in the band
above the eyes), a pixel the face closes all around (an eye, a mouth, a lip), anything darker than the skin's
middle by `DARK`, anything more colorful than the skin by `HAIRLINE_COLORFUL` (gold headbands, hair rings,
beads), and, on a face with eyes, anything lower than a few rows below the eyes (hair rings and locks hang beside
the cheeks there, never a hairline).

## Owner's Defaults for Skin Tones

The owner confirmed on 2026-12-06 that Owner's Defaults is "no preference, 50% random": every tone about equally
often (Default/Base Game included) and random inheritance on at 50%. The code already did this; the comment in
`src/vv_fun_patcher_gui.py` (`_owners_default_fun_patches`) that still quoted the earlier "game's own ... 100%
random" wish is corrected, and `tone-rules-2026-12-04.md` notes the confirmation.

## Left to the owner

- VV1 man 3, side frames 0 and 2: a lighter strip at the top of the shoulder, under the cape's edge, is still
  toned. It may be the upper arm showing under the cape or the cape's light fur edge.
