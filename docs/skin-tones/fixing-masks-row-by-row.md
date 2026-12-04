# Fixing the VV1-VV3 skin marks row by row (2026-12-04)

## Why

The owner, 2026-12-04, after looking at the skin tone check sheets of main (after #911):

> Theres heads where the skin isnt totaly colored in esp close to the hairline
> Why in the heck are the tan clothes still colored? And the first male head?

The rules this round follows (owner):

- hair and cloth are never skin: tan, khaki, straw, orange and blond included;
- faces are filled up to the hairline;
- hands join arms and feet join legs;
- brows, lips, eye color and eye whites stay untoned;
- every `skin_NN` layer follows `mask.png`.

## How the rows were found

Every row of every VV1, VV2 and VV3 sheet was looked at by eye: the game art beside the same row toned Ebony
(the darkest tone, where a wrong mark shows most). A row is listed when it had toned hair, toned cloth, or skin left
untoned. The eye check is the gate: a row is changed only when it was seen wrong, and every changed row was looked at
again after the fix.

## The script

`scripts/skin_mask_row_fixes.py` holds the list of rows (`ROWS`) and the operation each gets. It reads the
committed marks, changes only the listed rows, writes the marks back, makes every `skin_NN` layer follow `mask.png`
and pins the manifest again.

```
python scripts/skin_mask_row_fixes.py --images <folder holding "Virtual Villagers - <title>/Images"> --write
python scripts/skin_mask_row_fixes.py --images <...> --only vv2:male_heads:19   # one row, to look at
```

Run it on the marks of main (`git checkout origin/main -- assets/skin_tones/owner_edits` first): it is not meant to
be run twice over its own output.

### The operations

Each row is told apart by color (OKLab) against two palettes of its own, taken over all its frames:

- **skin**: marked pixels where at least 80% of the sheet's rows have skin (`rf >= 0.8`), L >= 0.22, kept to
  those within 0.12 of their median. On heads only the lower half of each face is sampled (cheeks and chin), as a
  fringe can cover the forehead.
- **rest** (hair or cloth): unmarked pixels where under 15% of rows have skin, and, for `hair` and `cloth`, marked
  pixels where under 5% of rows have skin; never a pixel next to the skin sample.

`hair` (heads) and `cloth` (bodies): a marked pixel nearer the rest than the skin is taken out. Where 70% or more of
the rows have skin (faces, arms, hands) it must be twice as near the rest as the skin. On heads a pale yellow
highlight (L >= 0.95, chroma >= 0.05) is never taken out: the bald scalps are full of it, so it is skin.

`fill` (heads and bodies): the skin palette is taken again from all the row's marked pixels (L >= 0.22). Then, up to
six steps, an unmarked pixel next to the mark in the same frame (where at least 20% of rows have skin) is put in when
it is

- within 0.05 of the skin and nearer it than 0.7 times its distance to the rest, or within 0.10 and nearer than 0.5
  times; or
- a highlight: within 25 degrees of the skin's hue, at least half its chroma, no darker than its median, and nearer
  the skin than the rest; or
- shading: within 15 degrees of the skin's hue, 0.6 to 1.5 times its chroma, L from the median - 0.30 to the median
  + 0.15, and nearer than 0.8 times its distance to the rest;

and in every case within 50 degrees of the skin's hue, so green or blue face paint is never put in.

On heads the holes inside the face (untoned pixels the mark goes all the way round) are not grown into: they are the
brows, eyes and lips.

Then, on heads, the forehead's pale highlight between the hairline and the brows (VV2 man 0, "the first male head")
is put in by color, as the brows and eyes cut it off from the rest of the face: an unmarked pixel where at least 30%
of rows have skin, L >= 0.85, chroma >= 0.06, hue 40 to 115 degrees, and nearer the skin than 0.8 times its distance
to the rest. No feature is pale, colorful and yellow: eye whites are near gray, brows dark and lips red. After both operations, specks of three pixels or fewer apart from the rest of a frame's mark
are taken out.

`skirt` (with `cloth`; VV3 women 12, 18 and 19, whose descriptions give a lavender skirt with the feet showing, a
long tan skirt and a tan skirt): below the waist (the lower 65% of each frame's height) a long skirt covers the
legs, where most outfits show skin, so there a marked pixel nearer the cloth than the skin comes out without the
"twice as near" guard.

`bald` (with `fill`; VV1 men 15, 16 and 19, VV2 man 29 young and old): the scalp is skin where most
heads have hair, so the fill is not held to where 20% of rows have skin, the rest palette is what lies two pixels or
more off the mark, and the holes in the top third of the head (untoned scalp highlights, no feature is there) may be
filled.

`cap` (VV2 man 22, almost bald): his short hair has the colors of his scalp's shading, so it is found by place: the
top four rows of the head in each frame, and the next row where it is darker (L < 0.80), are hair.

### The owner's close-ups (2026-12-04, later the same day)

- VV1 man 19, the gold robe (`male_bodies01`, `male_bodies11` and `male_actions01` row 9): "color the left
  thigh and the neck", "and the right knee". The owner's word here is newer than the description ("only the hands
  and feet are uncovered"), so it wins.
- VV1 woman 3, the slate-purple dress (`female_bodies00`/`10` and `female_actions00` row 3, and VV2 woman 23 on
  `female_bodies02`/`12` and `female_actions02` row 3): "hand uncolored".
- VV1 woman 9, the red crop top (row 9 of the same VV1 sheets, and VV2 woman 29 on row 9 of the VV2 ones):
  "fix midriff". The small pale specks on the thighs between the skirt's strips are bare leg, so they are toned.
- VV1 woman 5, the pastel kimono (row 5 of the VV1 sheets): "too much of the chest is colored only a tiny bit of
  neck is showing".
- The close-up face of VV3 woman 8 and the whole faces of VV2 woman 17 and VV3 woman 17.

Those rows use these operations:

`free` (with `fill`): the skin is cut off from the mark by cloth, hair or a feature, or it lies where few rows have
skin. Up to eight steps, any unmarked pixel within four pixels of the mark in the same frame (never a face's
feature hole) is put in. The pixel must be within 0.15 of the skin, nearer the skin than 0.8 times its distance to
the rest, and within 35 degrees of the skin's hue. On these heads only the hair where under 15% of heads have skin is
taken out, so the face stays whole.

`midriff`: the bare band is skin in deep shade, muted brown-pink and far darker than the lit skin. It is told
apart from the saturated red cloth by its proportions: red at least 110, green 0.38 to 0.80 of red, and blue 0.6
to 0.95 of green. It is grown from the mark a pixel at a time.

`neck`: the mark is cut out of the middle of the chest (within 3 pixels of the hot-pink waistband's middle) from
four rows under the top of the frame down to the waistband, so only the neck is left.

### The held baby

The owner: "the baby sprites are identical across all 5 vv games + vf1 (not vf2)". The held baby is
`carrying.png` column 3, row 0 (x 120-159, its top 25 rows). Every visible pixel of it is the same in VV1-VV5. The
differences VV4 and VV5 show are only the color values of fully transparent pixels. VV5's mark is the most complete
(the whole face, with the eyes and the purple hair tuft left out), so VV1, VV2 and VV3 take it.

## Rows left as they are, on purpose

- VV1 and VV2 man 1 (body 1): shirtless; the cream between the red tattoos is skin
  (`outfit-and-head-descriptions.md`).
- VV1 and VV2 man 14 (body 14): shirtless; the pale chest is skin.
- VV1 man 7 (body 7): black shirt with arm markings; whether its tan bands are skin is for the owner to say.
- VV2 man 5: the pure white patch on the forehead is for the owner to say (from the #911 round).

## Checked against the owner's descriptions

Every listed row was checked against `outfit-and-head-descriptions.md`; where a description names what a piece is,
the description wins over color. VV2 man 16's tan shirt and pants, VV2 woman 4's tan dress, VV2 woman 7's long white
dress, VV2 woman 20's coral dress, VV2 man 23's white shirt, VV3 woman 26's leafy dress and VV3 man 27's grass skirt
are cloth; VV2 man 5's yellow sleeves stay cloth (only his feet are filled); men 15 and 16 of VV1/VV2 are shirtless.
Bald heads (VV1 men 15, 16, 19; VV2 man 29) are skin over the whole scalp, with their sideburns, face markings,
brows, eyes and lips left as they are. VV2 man 22 is "blond buzz cut, almost bald (scalp mostly skin)": the buzz
cut is hair, the rest skin. VV3 man 28 has "faint light brown hair in the middle", so his scalp is only filled
where it touches the mark and not into that hair.

Rows where the picture and the description may disagree, for the owner:

- VV1 man 7 (body 7): tan bands on the arms; the description gives "arm markings", which keep their color.
- VV2 man 10 (head 10): the description says "no headband"; a band shows across the head in some frames.
- VV2 man 5 (head 5): a pure white patch on the forehead.
- VV3 women 18 and 19 (bodies 18, 19): the skirts are tan cloth, but in a few back-facing frames some skirt
  pixels are as near the skin's shading as the cloth's and stay toned.

## Checking

`tests/test_skin_tone_layers_follow_mask.py` and `tests/test_skin_tone_owner_edits.py` check the written marks;
`tests/test_skin_mask_row_fixes.py` checks the operations on small made-up rows.
