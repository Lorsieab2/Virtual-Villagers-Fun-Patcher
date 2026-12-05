# Fixing the skin masks from the owner's descriptions (2026-12-03)

The shipped skin marks (`assets/skin_tones/owner_edits/<game>/<sheet>/mask.png` and `skin_01.png` ..
`skin_10.png`) are fixed from the owner's outfit and head descriptions
(`docs/skin-tones/outfit-and-head-descriptions.md`) and the anatomy of the sheets. This file is the method in
full, so the work can be done again from the repository alone.

- VV1, VV2 and VV3: `scripts/skin_masks_from_descriptions.py` does every step below.
- VV4 and VV5: a second helper made the fixed masks by the method in the section "VV4 and VV5" below. They are
  brought into the shipped marks by `scripts/skin_masks_from_descriptions.py --apply-masks`.

No `.xcf` is opened or written. The shipped marks are read from the repository and written back to it. Nothing of
a game's art is committed.

## The owner's rules this follows

From the owner's directive of 2026-12-03 (`docs/skin-tones/owner-directives`) and the owner's messages that day:

- Mask from anatomy and evidence, never from colour alone. Colour only decides between what the anatomy allows.
- Eye whites next to pupils are never skin. 2026-12-04: "Keep eyebrows lips and eye color normal. And eye
  whites." Eyebrows, lips, eyes and eye whites keep the game's own art in every tone.
- A bald scalp is skin; grey or white hair stays hair; wrinkles stay. Old head N is young head N with balding.
- Grass and straw skirts and covers are never skin. "mainly the tan grass skirts are the problem".
- "make sure to fix the skin-cloth problems": skin-coloured cloth is made cloth from garment regions, cross-outfit
  anatomy and the descriptions. The review list is only for pixels that truly cannot be decided.
- VV2 woman 5: the cream swirls are part of the cloth, including where they touch the arms and legs. Skin stays
  only on the arms, lower legs and feet outside the dress. This answer is recorded in the descriptions file.
- "make sure the clothes are consistently unshaded by skin": no garment pixel may be skin in one frame while the
  same garment is cloth in the others.
- "be careful and make sure to color hands and feet when walking or doing other animations": bare hands and bare
  feet are skin in every frame.
- "some clothes still have stray pixels on them": small toned specks on cloth, away from real skin, are swept
  out of every frame.
- "if i didn't specify any bracelets or anklets assume theyre connected": skin runs unbroken from the arm into
  the hand and from the leg into the foot in every frame, unless a bracelet, cuff or anklet is described there.

## Inputs

1. The game's own art: each game's `Images` folder. It is passed on the command line and never copied:
   `--images <folder>`, where `<folder>` holds `Virtual Villagers - A New Home/Images`,
   `Virtual Villagers - The Lost Children/Images` and `Virtual Villagers - The Secret City/Images`.
2. The shipped marks: `--marks`, which defaults to `assets/skin_tones/owner_edits`.
3. The descriptions: `--descriptions`, which defaults to `docs/skin-tones/outfit-and-head-descriptions.md`.
   The `## VVn outfits` and `## VVn heads` sections are read, one `- man N:` or `- woman N:` line each.

## Sheets, rows and families

- Each row of a body or action sheet is one outfit, in every frame (column) of that row.
  Row `r` of `<sex>_bodies<across><down>` or `<sex>_actions0<down>` is outfit `10 * down + r`.
- Heads (`<sex>_heads`, and `<sex>_heads_old` in VV2 and VV3): row `r` is head `r`.
- A family is the set of sheets that share the same frames:
  - all `bodies0*` sheets;
  - all `bodies1*` sheets;
  - all `actions*` sheets;
  - the heads together with the old heads.
- The anatomy atlas of a family gives, for each pixel position of a cell, the share of all its rows whose shipped
  mark has skin there. Arms, hands, legs and feet are skin in most outfits, so they score high. A torso inside a
  shirt scores low.
- The carried baby (`carrying`) is not changed.
- Colours are compared in OKLab, from `scripts/skin_tone_preview.py`'s `to_oklab`.
- An outfit's own skin colours come from its interior mark pixels where the atlas is at least 0.5.

## What the descriptions turn into

Each outfit line is turned into flags. The functions are `outfit_flags` and `head_flags` in the script.

| Flag | Words that set it | Region rule |
|---|---|---|
| covered | "only (the) hands and feet" | no growth; a stricter colour test off the core |
| bare | shirtless, bare midriff, bikini, tube top, shoulderless, one-shoulder, one-sleeved, sleeveless | the torso may be skin; growth is allowed further from the core |
| same_as N | "same as man/woman N" (not "same sprite as") | anatomy is taken from outfit N, cell by cell |
| tan_skirt | "tan/beige/cream skirt" | a skin-coloured skirt: no skin below the top except hands and feet |
| long | "long ... dress/skirt", "robe", "feet show" | a long dress: below the top, skin only where long dresses show it |
| skin_cloth | "part of the cloth" | skin-coloured pattern on a dress: skin only outside the dress outline |
| bald (heads) | bald, shaved, buzz cut | the scalp may grow skin |

## Steps for each row (`fix_sheet`)

### 1. Removals

1. Off-hue pixels: a marked pixel whose hue is more than 12 degrees outside the row's skin hue band, with chroma
   above 0.045. These are cloth, accessories and markings.
2. Eye whites (heads): near-white pixels (lightness above 0.72, chroma below 0.035) touching a dark pixel
   (lightness below 0.40).
3. Same sprite (`same_as N`):
   - where the frame's silhouette matches outfit N's (IoU at least 0.9), skin only where N has skin, plus one
     pixel into atlas-core positions;
   - elsewhere, N's skin with a two-pixel margin.
4. Off the atlas core: a marked pixel where the atlas is below 0.25 stays only if its colour is within 0.035
   (0.022 when covered) of the outfit's own core skin.
5. Long skirts and dresses (`tan_skirt`, or `long` and not covered):
   - The waist is the last row in the upper 60% of the figure where clearly-not-skin pixels span at least 40% of
     the figure's width. Clearly not skin means more than 0.05 from the arm colour.
   - Below the waist, skin is kept only where two of the three long-dress outfits (excluding skin-coloured ones)
     with the closest outline in that frame have skin, dilated by one pixel. These are the hands and feet.
   - For a tan skirt this cuts everywhere below the waist. For other long dresses it cuts only where the atlas is
     below 0.5, so a leg in a slit or a foot under the hem stays skin.
6. Skin-coloured pattern (`skin_cloth`, VV2 woman 5). In each frame, the three plain dresses with the closest
   outline in that frame say where skin shows:
   - in the upper 45% of the figure (the arms): skin where two of them have it, dilated by one pixel;
   - below that (the hands, lower legs and feet outside the dress): skin only where all three have it, plus one
     pixel where the atlas is at least 0.7.
   - also below that, the bare legs outside the dress: in each column, the pixels below the dress's lowest
     clearly-cloth pixel, or the whole column when the dress does not reach it, where the atlas is at least 0.3.
     Clearly cloth means inside the figure and more than 0.08 from the arms' colour.
   This way the swirls lying against the legs stay cloth, and the lower legs below the hem stay skin.
7. Men's tops (shirt, top, vest, poncho, robe or overalls, and not bare): the torso zone is removed. The torso
   zone is the positions that are skin in at least 40% of shirtless outfits and under 30% of clothed ones.
8. Islands in clothed outfits: marked patches wholly off the core (atlas below 0.25) that touch neither core skin
   nor the figure's edge are cloth. A hand ends an arm and a shoulder joins one; a pattern patch on a dress joins
   nothing.

### 2. Additions

The mask grows into pixels of skin material that have at least 3 marked neighbours and are within 0.022 of the
row's skin.

- Skin material: lightness, chroma and hue inside the row's skin range, from the 3rd to 98th percentiles.
- Gates:
  - bodies: atlas at least 0.5, or at least 0.12 when bare;
  - long, tan-skirt and skin-cloth rows: never into a removed pixel;
  - heads: only bald heads (atlas at least 0.03, up to 6 steps);
  - covered outfits: never.
- Growth runs 3 steps.

## Checks across frames (`fix_game`)

1. Cloth consistency (`cloth_consistency`). This runs one pass over the fixer's masks, per outfit, across all its
   frames in bodies0, bodies1 and actions:
   - cloth = colours of its unmasked inner pixels;
   - skin = colours of its masked pixels where the atlas is at least 0.5;
   - a masked pixel within 0.012 of the cloth, and 2.5 times nearer the cloth than the skin, is cloth.
   The palettes are never rebuilt from an already-fixed mask, so the check cannot feed on itself.
2. Hands and feet (`hands_and_feet`). In each frame, these pixels are restored when a rule took them out and
   their colour is within 0.035 of the outfit's own hands and feet:
   - pixels the old marks called skin where the atlas is at least 0.7 (hands, feet and forearms in nearly every
     outfit);
   - pixels in the bottom eight rows of the figure (the feet).
   A tan skirt or skin-coloured cloth is left as its rule made it, because that rule already keeps the closest
   dresses' hands and feet. This way the hem stays cloth.
   With a described same sprite ("same as woman 4"), they come back only where that outfit has skin, one pixel
   either way.
3. Bare skin (`bare_skin`, the audit of 2026-12-04: a bare back, a lower leg and foot, and a hand and forearm
   were left untoned). In each body and action frame the mask grows a pixel a step, up to 15 steps, into the
   opaque pixels beside it that are this frame's own skin: within 0.04 of its masked pixels where at least half
   of all outfits have skin, and coloured like it (chroma above 0.03, between half and 1.4 times the skin's, so
   never white or grey cloth nor brighter markings and medallions; nothing more than 10 degrees yellower and
   1.1 times as colourful, as yellow markings are),
   and where at least one outfit in five has skin. For a shirtless or bare outfit the
   skin is its own masked pixels anywhere in the frame, and its shadow is skin too (its hue within 15 degrees, its
   colourfulness, up to 0.30 darker but never lighter, so lighter markings keep their colour); the cross-frame cloth check does not hold those back. Beside a
   skin-coloured skirt or cloth the mask grows only where half of all outfits have skin, within 0.025 of the
   skin, and never into pixels drawn in strands (straw and grass: lightness spread above 0.06 over 3 by 3
   pixels), so the skirt stays cloth.
4. Stray pixels (`stray_sweep`, the owner, 2026-12-04: "some clothes still have stray pixels on them"). This runs
   on every body and action frame. Each 8-connected patch of the mask is cloth when it is:
   - 2 pixels or fewer, and nowhere a usual hand, foot or forearm (atlas below 0.7);
   - 8 pixels or fewer, and nowhere usual bare skin (atlas below 0.5);
   - 20 pixels or fewer, and wholly off the core (atlas below 0.25).
   A patch that touches the figure's outline (a hand or the neck showing past the cloth) or lies in the bottom
   eight rows of the figure (a foot) is kept, so bare hands, necks and feet stay toned. A speck on cloth sits
   inside the figure.
5. Wrists and ankles (`wrists_and_ankles`, the owner, 2026-12-04: "please account for hands connected to arms
   and wrists. and legs and feet. if i didn't specify any bracelets or anklets assume theyre connected"). In each
   body and action frame, a hand- or foot-sized patch of skin (60 pixels or fewer) no more than four pixels from
   another patch is joined to it. The join goes through the pixels between them that are where limbs usually are
   (atlas 0.35 and up) and are the outfit's skin, not its cloth: within 0.035 of its skin colours, and a quarter
   nearer them than its cloth colours. At most 12 pixels join one pair.
   - A described bracelet, bangle or cuff leaves the wrists (the upper 70% of the figure) as they are. A described
     anklet or leg band leaves the ankles (the lower 30%) as they are.
   - On a skin-coloured skirt or cloth, only usual bare-skin positions (atlas 0.5 and up) are joined.
   - Where cloth really lies between, nothing is joined, so a sleeve or a pant leg stays cloth.
6. Faces (`face_features`, the owner, 2026-12-04: "Keep eyebrows lips and eye color normal. And eye whites."). On
   every head, young and old, eyebrows, lips, eyes, eye whites and hair are never skin, and every other pixel of
   the face, ears and neck is. Each test is against that head's own colours:
   - eye whites: near-white (lightness above 0.72, chroma below 0.03) within two pixels of a pupil or lash (a dark
     patch, lightness below 0.40, of 20 pixels or fewer, so not the hair), or up to two pixels beside a dark pixel
     below the top third of the face that is not the face's own outline, and level with the pupils (a row above
     or below at most): on a very pale face the near-white eyelids and eye corners are skin;
   - hair (the audit of 2026-12-04: blond, white, grey and light hair was toned; "Hair is never skin"). The
     head's skin is sampled where it must be: the cheeks, rows 2 to 8 under the eyes (eye whites where most heads
     have skin); with no eyes in sight, the neck (the mask's bottom six rows) or where 80 in 100 heads have skin,
     whichever is further from the head's own hair (its pixels away from the mask, and where heads seldom have
     skin). The mask that is that skin -- its colour within 0.05, its hue within 15 degrees at its colourfulness,
     or a smooth highlight or shading with at least half its chroma (grey hair has none) -- and is joined to the cheeks stays. Hair goes:
     - mask not joined to the cheeks, where under half of all heads have skin, or more than 0.08 from the skin and
       drawn in strands (light and dark side by side: lightness spread above 0.06 over 3 by 3 pixels), dark (0.25
       below the cheeks) or grey (under half the cheeks' chroma) -- smooth shading of the skin stays;
     - hair the skin's colour but another hue: when the head's own hair is more than 12 degrees yellower than the
       skin (blond, straw), a strand pixel past half the way from the skin's hue to the hair's; when it is redder
       (red-brown), a strand pixel past half the way that is also darker by 0.12, more than 0.06 from the skin and
       no more than 0.12 lighter than the head's own hair (the face's orange edge beside it is much lighter);
     - hair the skin's colour and hue: where under 15 in 100 heads have skin, more than two pixels from where 40
       in 100 have, and drawn in strands or more than six pixels from the cheeks (a jutting chin stays skin).
     Nothing is cut where 80 in 100 heads have skin (the chin, jaw, neck and middle of the face), and the grey
     tests take only pixels darker than the cheeks (a very pale face's near-white highlights are skin). Nor is the
     face's own rim beside the hair (the owner's Ebony check, 2026-12-04: a light band at the outer eye corners,
     the jaw and the chin): the skin's hue within 20 degrees, 0.6 to 1.6 times its chroma and no more than 0.20
     darker than the cheeks; or, where 35 in 100 heads have skin, its orange shading beside red-brown hair (hue
     within 45 degrees, the same chroma, more than 0.12 lighter than the head's hair and no more than 0.45 darker
     than the cheeks, beside a pixel of the face's own skin). A head
     described as bald, shaved or buzz-cut keeps its scalp: the owner says its scalp is skin.
   - then all the face's skin goes in (the owner, 2026-12-04: "reads like he has vitiligo with the coloring. Not
     all the skin is colored"). The face's colours are its inner pixels nearer the cheeks' skin than the head's
     own hair, so hair the old marks painted over the forehead or the side of the face (grey and white hair most
     of all) is not one of them and is not filled. The holes inside the face are filled, on their own; then the
     face grows out a pixel at a time (four steps, always run even when there were no holes to fill), where at
     least 30 in 100 heads have skin (any place on a bald head), with every pixel that is the
     face's colour (within 0.05), a lighter highlight of its hue (within 20 degrees, at least half its chroma), or
     its smooth shading (hue within 25 degrees, up to 0.30 darker and never below lightness 0.45, so dark hair
     stays out). On a very pale face (its cheeks lighter than 0.85) the near-white eyelids and eye corners
     (from two rows above the eye whites to two below, five pixels either side) are filled
     too (lightness above 0.35, with at least 30 in 100 of the cheeks' chroma: grey or white hair over the brows
     is not an eyelid). The hair cut above and the eye whites are never filled;
   - by place, around the eyes (the owner: "Mens heads need work esp in ligher tones bc their facial features are
     getting erased/colored"). Light and blond brows are close to the face's colour, so these go by where they are:
     - in the three rows above the eye whites, across them: the brows, where darker than the face's middle by
       0.15, a dark line (0.08 darker than the pixels around it) darker by 0.08, or yellower by 0.03 and darker
       by 0.04 (a blond brow) -- broad eyelid shading and light eyelids stay skin;
     - across the eyes: lashes, irises and pupils, where darker by 0.08 and more than 0.05 from every face colour;
     - in the ten rows below the eyes, across them: the nose and mouth lines (a dark line darker by 0.10, inside
       the face rather than on its edge, and more than 0.04 from every face colour) and the
       lips (pinker, a*, by 0.06 and more than 0.04 from every face colour) -- broad cheek and chin shading stays
       skin;
   - lips and coloured eyes: redder than the face's reddest (97th percentile of a*, + 0.03), or bluer or greener
     than its least yellow (3rd percentile of b*, − 0.04);
   - eyebrows, pupils and lashes: darker than the face's darkest (5th percentile, − 0.05) and more than 0.10 from
     every face colour;
   - the iris: a pixel touching an eye white that is 0.10 darker than the face's middle and more than 0.05 from
     every face colour -- but not the face's orange shading at the eye's outer corner (20 to 60 degrees redder
     than the skin, 0.6 to 1.6 times its chroma, lighter than 0.50: irises are black, grey, blue, green or dark
     brown);
   - anything near-black (lightness below 0.22: pupils, lashes, black hair), which is also never part of the
     face's colours; and grey or dark-grey hair: under 40 in 100 of the cheeks' chroma, more than 0.05 from
     every face colour and darker than its middle, or 0.25 darker than the face's middle with under 60 in 100 of the cheeks' chroma;
   - grey or white hair: chroma below 0.035 and more than 0.08 from every face colour;
   - any hair the old marks painted: more than 0.04 from every face colour, less than half as far from the
     head's own hair, and drawn in strands, dark (0.25 below the face's middle) or grey (under half its chroma):
     a smooth coloured highlight as yellow as blond hair stays skin.
   A lip or brow test never takes the face's outline against the background, which is the face's own shading,
   and no test takes that orange shading on the face's outermost pixels, beside a pixel of the face's own colour,
   when it is more than 0.15 lighter than the head's own hair (it is the hair's hue and redder than the face, but
   skin).
   Then hair specks go: patches of 6 pixels or fewer that do not touch the face. The pixels taken out are in
   `stray sweep.txt`, under each head.
   `wrist and ankle check.txt` lists, per sheet, the gaps closed, their pixels and the outfits, and the gaps left
   with cloth or a named band between them. The pixels taken out are listed per sheet and outfit in `stray sweep.txt`.

## Writing the marks (`--write`)

For every sheet and every tone:

- a pixel that is still skin keeps that tone's own soft edge, and a pixel the fix added is whole skin;
- alpha is share × sprite alpha / 255;
- `mask.png` is white wherever there is skin.

Then every tone layer of every sheet folder, the carried baby included, is made to follow its `mask.png`
(`match_layers`; the owner, 2026-12-04: "Use the newest masks for everything even picture studio"). Picture
Studio and the patch read `skin_NN.png` before `mask.png`. A layer pixel outside the mask is cleared, and a mask
pixel the layer lacks gets the mask's alpha. `tests/test_skin_tone_layers_follow_mask.py` checks that every
layer of VV1-VV3 covers exactly its mask's pixels.

Then `assets/skin_tones/owner_edits/manifest.json` is pinned again (`skin_tone_sheets.write_manifest`).
`scripts/build_release.py` ships every file the manifest names.

## Commands, in order

```
python scripts/skin_masks_from_descriptions.py --images <game images folder> --previews <out folder>
python scripts/skin_masks_from_descriptions.py --images <game images folder> --write
python scripts/skin_masks_from_descriptions.py --apply-masks vv5 <VV5 fixed-mask folder>
python -m pytest tests/test_skin_tone_owner_edits.py tests/test_skin_tone_workbench.py
```

The first command only reads. For each game it writes these into `<out folder>/<GAME>/`:

- `<sheet> - fixed mask.png`
- `<sheet> - before and after.png`: each row is Porcelain, Warm brown and Ebony, with the shipped marks on the
  left and the fixed marks on the right;
- `<sheet> - differences.png`: grey kept, green added, red taken out;
- `review list.txt`;
- `stray sweep.txt`: the stray pixels taken out, per sheet and outfit;
- `wrist and ankle check.txt`: the wrist and ankle gaps closed and left, per sheet.

## Validation

- Every fixed mask is the sheet's own size. There is no skin on a clear pixel.
- Recolouring with the fixed marks (`vv_skin_tone_art.recolour`) leaves alpha and every non-skin pixel exactly
  as the game's art.
- The before and after pictures and the difference maps were looked at sheet by sheet. Particular care went to:
  - the women's outfits;
  - long and tan skirts (VV3 women 12, 18 and 19; VV2 women 6, 7, 12, 17 and 20);
  - VV2 woman 5's dress;
  - VV1 woman 5's kimono, which is the same sprite as woman 4;
  - grass skirts (VV2 woman 21, VV3 woman 4, VV3 men 26 and 27, VV1/VV2 man 14);
  - faces looking up.
- `tests/test_skin_tone_owner_edits.py` checks the marks against the manifest and the sheets.

## VV4 and VV5

These were made by the method the helper wrote in "How these were made.txt", summarized here.

### Start

- The current mask is the workbench's `edits/<sheet>/skin_10.png`. All ten tones are identical in VV4 and VV5.
- Only removals are made.
- The output is a `<sheet> - fixed mask.png` per sheet: white is skin, black is not.

### Bodies

The same pose is compared across all 30 outfits of one sex.

- Skin marked in at least 40% of outfits at a spot is usual bare skin and is never touched.
- Rarer skin is judged by the description:
  - a shirtless torso or a bare midriff keeps its skin;
  - a covered torso loses rare skin over the torso;
  - inside a skirt, dress or pants area, rare skin cut off from the limbs is cloth;
  - for skin-coloured clothing, rare skin in the lower body is removed except within 2 px of usual bare skin.
- Grass and straw garments are removed in every frame.
  - The garment's colours are learned where only the garment can be, and the person's skin from their arms and
    shoulders. Each marked garment pixel goes to the nearer of the two.
  - Where legs or hands usually are, only strand-textured pixels count as grass.
  - Nothing below the garment's lowest pixel in each column is touched.
- Necklaces, bands and straps are removed where they were marked.
- The top 5 rows (the neck) are never removed.

### Heads and the carried baby

- Eye whites beside a pupil are removed.
- Specks of 8 px or less apart from the face are removed.
- Old heads were checked against the young head of the same number.
- The carried baby is unchanged.

### Bringing them in

`--apply-masks <game> <folder>` sets alpha to 0 in every tone file and in `mask.png` wherever the sheet's fixed
mask is black. Nothing is added. It then pins the manifest again.
