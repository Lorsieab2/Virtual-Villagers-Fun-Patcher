# The VV1-VV3 head sweep: no light pixels left in a face

## What the owner asked (2026-12-04, verbatim)

- "Body 7 is correct looking, the tan bands are skin. The black ones are the markings"
- "Fix the white patxh head 5 vv2"
- "Color as skin head 10"
- "The heads have lots of light pixels and patches that should be colored. Check all games and vf"
- "Heads still ahve lots of bright pixels."
- "Heads still ahve lots of bright pixels. Both male and esp Female"
- "No teeth are anywhere. The cheeks need coloring"

The rule that follows: a pixel inside the face outline is skin unless it is an eye (white, iris, pupil), a brow, the
lips or hair. Highlights (even near-white), blush and rosy cheeks, soft edges against the background, and the blend
between skin and hair (when it looks more like the skin) are all skin. There are no teeth in the head art.

This sweep covers VV1-VV3: `male_heads` and `female_heads`, plus the `_old` sheets in VV2 and VV3. It also covers
VV1 man 7's arm bands. VV4/VV5 and VF are done in their own PRs.

## Run it

It runs on the committed marks after `scripts/skin_mask_row_fixes.py` (that fix is already in `main`):

    python scripts/skin_head_sweep.py --images <folder with "Virtual Villagers - <title>/Images"> --write

`--only game:sheet[:row]` limits the run. Every `skin_NN` layer then follows `mask.png`, and the manifest is pinned
again (keep its CRLF line endings, as in `main`).

## Two causes of the bright pixels

1. **Part-toned skin.** Older marks gave some face pixels a part share in every tone, as low as 16 of 255. That
   lets the game's own light color show through, so in Ebony they look like orange or white specks. About one face
   pixel in ten had a part share: 401 in VV1 women up to 1,454 in VV2 men. On the head sheets every skin pixel is
   now whole skin in every tone (`full_marks`). Bodies keep their soft edges.
2. **Skin left out of the mark.** Highlights, blush, shaded cheeks, the jaw, the ears and the hairline were never
   marked. The sweep puts them in, one frame at a time, and only adds.

## How a pixel is sorted (by its place in the face, then its color)

Per frame, from the face's own marked pixels (OKLab):

- **Dark** (pupils, brows, outlines): L under the face's middle less 0.30, and under 0.50.
- **Odd hue** (blue, green or purple irises; paint; ribbons): a hue no skin has (outside -40 to 110 degrees),
  unless gray.
- **Lips**: chroma at least 0.13, hue under 45 degrees, darker than the face. Blush is paler and softer, so it is
  skin.
- **Gray** (jewelry, the shadow of an eye's white): chroma under 0.03, L under 0.94.
- **Eye white**: near-white (L at least 0.94, chroma under 0.04) within 1 pixel of an iris or pupil. A pupil or
  brow is a dark patch of at most 16 pixels; dark hair is larger, so a near-white pixel beside the hair is a pale
  face's highlight and is skin.

**Eye whites are never skin, even where an older mark had them.** An eye's white is a near-white pixel (L at
least 0.80, chroma under 0.05) touching a pupil (a dark patch, L under 0.45, of at most 16 pixels) or an iris
(chroma at least 0.05, blue, green or purple), and the near-white touching those. The slightly off-white corner
and edge pixels of the whites are included, so the eye keeps its full size. These are taken out of every mask
first (2,857 pixels in the VV1-VV3 head marks, most of them from the marks before this sweep), and the sweep
never grows into them. The test `NoEyeWhiteIsToned` (it needs the games' art in `research/game-images`) fails
if any VV1-VV3 head mark or tone layer has one.

Then, up to 6 steps:

- **Inside the face** (the holes of the mark): every pixel that is none of the above is skin. A lone near-white
  speck that touches no part of an eye is a highlight, and is skin.
- **The outline**: a pixel beside the face is skin when it is nearer (OKLab) the face's skin than the row's hair.
  The hair is the unmarked pixels at least 5 pixels from the face, where under 15% of the sheet's heads have skin.
  A soft (part-transparent) edge pixel needs only to be within 1.3 times.
  - Skin left unmarked on a back or side view can look like hair that way. When under 25% of the "hair" has the
    face's own colors (within 0.03), and the hair is dark (its middle L under 0.60), those few pixels are taken as
    skin: they leave the hair, and an outline pixel within 0.03 of the skin is skin.
  - On light hair (blond, straw, gray, white) and almost bald heads, color cannot tell hair from skin, so only the
    strict test is used.
  - On black, gray or white hair (its middle chroma under 0.035: no color of its own), an outline pixel with at
    least 0.7 of the face's chroma and one of the face's own hues (10 degrees wider) is shaded skin, not hair.
  - A pink on the outline (hue under 20 degrees: a flower, a ribbon) is never grown into. A blush inside the face
    is still filled.
- **The lower outline against the background** (jaw, chin, lower cheek, below the face's middle row): a pixel
  beside the face and the background is skin, even when shaded dark, if it touches only the face, the background
  and other such outline pixels. A hair strand there touches more hair, and stays hair. Eye, lip, gray and odd-hue
  pixels are never added this way.
- Pixels that are dark, odd, lips, gray or eye white are never added. An almost bald head's short hair (VV2 man
  22, the top rows the row fix took out) stays hair.

## The owner's rows

- **VV2 man 5** (`male_heads` and `male_heads_old`, row 5): the white forehead patch is skin. The near-white
  (L at least 0.80, chroma under 0.08) that joins the face, down to row 20 of the cell, is toned. The eyes start
  at row 21 in every frame (read off the art).
- **VV2 man 15** (same sheets, row 15): the white patch over the eye, the same way, down to row 21.
- **VV2 man 10**: the yellow band is filled by the sweep itself, as the face's own skin.
- **VV1 man 7** (`male_bodies00`, `male_bodies10`, `male_actions00`, row 7): the tan bands were already toned and
  the black bands were not. The sweep adds the tan bands' own highlights and edges beside the marked skin: L at
  least 0.55, chroma at least 0.05, hue 40 to 90 degrees, 2 steps. His gold rope belt (about 96 degrees) stays
  out. That adds 21 pixels in all. No black pixel is marked.

## Checked by eye

Every head row of every sheet was looked at in review sheets: the game art beside Ebony, every frame. The close-up
frames and the rows the owner named were also looked at at 8-10x.

Left as they were, for the owner:

- VV2 man 18: pale strands in his orange hair were already toned before this sweep. The sweep only adds, so they
  stay.
- VV2 woman 21: part of the pink flower over the face in the side view was already toned before this sweep.
- VV2 man 10: his green face paint is untoned (it is not named as skin).
- VV3 old men 12 and 16 (`male_heads_old`): a few shaded pixels where the face meets the light brown or straw hair
  stay untoned. Their color sits between the skin's and the hair's, so the sweep cannot tell them apart.

On the body sheets (VV1 man 7) only the pixels put in change; every other pixel of those sheets is left exactly as
it was.
