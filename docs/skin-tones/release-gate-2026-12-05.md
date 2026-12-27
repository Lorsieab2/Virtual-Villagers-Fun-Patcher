# The v1.35.103 release gate: every VV head and body (2026-12-05)

## Why

The owner, 2026-12-05, word for word: "Check all the heads and bodies for the release".

Every head, body, action, carrying and big Change Appearance sheet of VV1-VV5 (115 sheets) was checked two ways:

1. **By number**, with `scripts/skin_marks_audit.py` and a release-gate audit of every cell: tone layers that
   differ from `mask.png`, part shares (a tone layer weaker than the sprite, so the game's light skin shows
   through), toned eye whites (the rule of `scripts/skin_vv45_heads_full.py`), light untoned pixels closed in by
   toned skin, and toned pixels of a green, blue or purple hue.
2. **By eye**: every sheet toned in Ebony (the darkest tone) and Porcelain (the lightest) beside the game art,
   frame by frame, by four reviewers (VV1+VV2, VV3, VV4, VV5), and every fix below looked at again before and
   after (added pixels red, removed pixels cyan).

## The numbers

| Game | Sheets | Layer mismatches | Part shares (before, main) | Part shares (now) | Toned eye whites |
|---|---|---|---|---|---|
| VV1 | 17 | 0 | 19,540 | 0 | 0 |
| VV2 | 23 | 0 | 27,872 | 0 | 0 |
| VV3 | 23 | 0 | 22,625 | 0 | 0 |
| VV4 | 26 | 0 | 0 | 0 | 0 |
| VV5 | 26 | 0 | 0 | 0 | 0 |

The part shares went with the body sweep (`body-sweep.md`); the eye whites with `vv45-heads-full-skin.md` and
the head sweep. The audit's light-pixel and off-hue counts are not defects by themselves (an eye white beside a
brown iris, a white necklace, a green vine's edge blended into the skin); the by-eye check is what found the
cells below.

The held baby (`carrying.png`, cell column 3, row 0) is the same art in VV1-VV5 and its mark is the same in all
five (60 pixels). VF1's baby is a different drawing (49x22 against 35x15), so it has its own mark.

## The fixes (`scripts/skin_release_gate.py`)

Each cell the check found wrong is listed in the script's `ITEMS` with what it needs. Only those frames change.

| Game | Sheet | What was wrong |
|---|---|---|
| VV1 | male_heads row 4 | frame 0: a light patch of the face untoned |
| VV1 | female_heads, vvfp_grey_female_heads row 16 | frames 2-4: the nape under the cap untoned (frames 0-1 tone it) |
| VV1 | female_bodies01, female_bodies11, female_actions01 rows 8, 9 | women 18 and 19's yellow-white necklace toned; woman 12's orange top (row 2, frame 8) |
| VV2 | female_heads row 26, female_heads_old row 26 | the jaw and chin's lower edge untoned |
| VV2 | female_heads row 16, female_heads_old row 8 | a patch of the face untoned |
| VV2 | male_heads row 0 | a light forehead patch untoned |
| VV2 | male_heads row 7 | frames 4-5: the eye whites toned |
| VV2 | male_heads_old row 12 | the brown hair beside the face toned |
| VV2 | male_heads_old row 14 | frame 0: the face's light middle untoned |
| VV2 | female_bodies00, female_bodies10, female_actions00, female_actions02 | cloth toned and skin left out (women 0, 4, 7, 14, 24) |
| VV2 | male_bodies01 rows 6, 8; male_actions01 row 6 | man 16's khaki tunic and man 18's spotted shoulder cloth toned |
| VV3 | female_heads, female_heads_old, male_heads (frame 7) | the face looking up: its chin and jaw untoned (women 0, 3, 5, 7, 28, 29; old women 3, 5, 7, 19, 24, 25, 28, 29; men 15, 16, 18, 19) |
| VV3 | female_bodies01, 02, 11, 12; female_actions01; male_actions02 row 7 | light specks on the edges of arms and legs, and legs seen through straw skirts, untoned |
| VV4 | BigHeads10 rows 0, 4, 5, 6 | the forehead under the hair, the hairline and the chin untoned |
| VV4 | male_heads10 rows 0, 2, 17, 21 | the bald scalp or forehead untoned; rows 11 and 16 a patch of the face |
| VV4 | male_bodies02 row 8 (man 28) | frames 0-7: the bare back and the feet below the fur cuffs untoned |
| VV4 | female_bodies12 row 7 | frames 6-7: light specks on the edge |
| VV5 | BigHeads00, BigHeads10 | eyebrows toned (rows 5, 8, 17, 18, 22, 23, 24, 28); hair strands over the face toned (rows 24, 28); the tie of row 10; row 11's forehead (BigHeads10) |
| VV5 | female_bodies00, 01, 10, 11; male_bodies02; male_actions00; BigBodies row 6 | the legs seen through the straw dress, light specks and the vine-wrapped torso's gaps untoned |

How a cell is fixed (the script's docstring has the details):

- **fill / free / bald**: an unmarked pixel touching the frame's skin that is close to the row's own marked skin
  colors (nearer them than to the row's hair and cloth), or a highlight or shading of the skin's hue, is put in.
  Never an eye white, the ring around it, a brow or a dark feature. On a body only a notch or a gap the skin
  closes around grows (4 or more of its 8 neighbors skin), so a cloth beside the skin stays out.
- **chin**: below the marked face only, a pixel of the skin's hue and its colors or colorfulness, with skin on 3
  or more sides.
- **cloth / brows / eyes**: a marked pixel nearer the row's hair and cloth than its skin comes out (never the
  skin's dark outline; a pixel the face closes all around stays); a brow is a marked pixel in the band above the
  eyes, as wide as the eyes, far from the lower face's colors and of another hue; an eye white is a near-white
  pixel touching a pupil.

Every tone layer follows `mask.png` whole, and the manifest is pinned again.

    python scripts/skin_release_gate.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

## The eye fix (2026-12-07)

The numeric audit of every head sheet (untoned light pixels in skin, toned eye whites, brows or lips, toned hair
or cloth, part shares) found whole eyes toned as skin: a brown iris and the gray shading of an eye white were
marked, so in Ebony an eye read as a white ring or crescent round a dark blob. It was worst on the VV4 and VV5
BigHeads (about 2,000 to 2,400 pixels a sheet) and touched every head sheet of VV1-VV5 (45 to 270 pixels a sheet),
1,866 frames in all. `skin_anatomy.eye_whites` needs the white to touch the pupil itself, and a brown iris often
lies between them.

`scripts/skin_gate_eyes_2026_12_07.py` takes each frame's whole eye out of the mark: the pupil, its iris, its
white (touching the iris on the pupil's rows, near it) and, on BigHeads, one round of the white's gray shading.
A pupil with no white beside it, or not sitting in the face, is no eye. Lit cream skin beside an eye stays skin.
VV2 man 5's white forehead patch (owner-ruled skin) is skipped. Only mark pixels come out, every tone layer
follows `mask.png` whole, and the manifest is pinned again.

    python scripts/skin_gate_eyes_2026_12_07.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

The same audit found lips and brows toned as skin (a BigHeads man's pink mouth went dark brown in Ebony; VV5
BigHeads rows 3, 16 and 24 had their brows toned). `scripts/skin_gate_lips_brows_2026_12_07.py` takes them out,
measured against each frame's own skin: lips are pinker, red to pink and darker than the skin, under the eyes and
between their outer edges (a cheek's blush, outside them and not darker, stays skin); brows are the dark pixels
inside the mark in the band above the eye whites (hair over the forehead there comes out too, as hair). Where
`skin_anatomy.eye_whites` finds no eye (a brown iris again), the eye fix's own eyes are used. Face paint toned as skin (the green stripes of
the VV4/VV5 BigHeads row 1 and 3 men, VV2 man 10, VV4/VV5 man 3) comes out too: a marked pixel of a hue no skin has
(green, blue or purple), as "Face paint, beads, headbands, eyes keep their colour" (outfit-and-head-descriptions.md)
says. 7,862 pixels in all, most on the VV4/VV5 BigHeads.

    python scripts/skin_gate_lips_brows_2026_12_07.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

Found by the same audit, and ruled by the owner on 2026-12-07 ("Fix both"): the untoned pink dots on VV5
female_heads00 row 9 frames 0-3 are blush (skin), and the white highlight under the headband and the white specks
on the cheeks and chin of VV3 male_heads row 6 are highlights (skin). `scripts/skin_gate_cheeks_highlights_2026_12_07.py`
puts them in the mark, on those two heads and the same heads grown old (female_heads10 row 9, male_heads_old row 6):
the blush is a light pink dot low at the front edge of a side or three-quarter view (a pink dot with skin all round
it is a mouth, and the girl's front frames and her look up keep their lips); a highlight is a near-white piece in
the skin that touches no iris and no eye white (the eye whites, the red headband and the hair stay). 8 + 8 blush
pixels and 35 + 21 highlight pixels. After a second look in Ebony (a pink-white speck on frame 5's lower right
cheek, a light pixel or two near the chin on frames 1, 4 and 6), a pale warm speck below the irises (lower lid,
cheek, chin; never a hueless or blue eye white, never the lips' pink) is a highlight too, and a white that
`eye_whites` takes for an eye but that touches no iris is no eye (the old man's frame 1 highlight under the
headband): 12 + 17 more pixels (male_heads frames 1: 2, 3: 1, 4: 3, 5: 4, 6: 2; male_heads_old frames 1: 7, 3: 1,
4: 3, 5: 3, 6: 2, 7: 1). Its `--scan` lists what the same rules find on the other rows and the
other-sex sheets; none was clearly the same thing (the VV5 side views' pink dot at the face's front edge is drawn
on men too, where it is the mouth), so nothing else changed.

    python scripts/skin_gate_cheeks_highlights_2026_12_07.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

## The forehead fix (2026-12-08)

The owner, of the Ebony and Porcelain renders of VV1 male_heads row 5 and VV4 female_heads00 row 12: "Theres still
light pixels in the hairline", with the earlier rule "its better to go up to the hairline and paint instead of trying
to avoid it". The art draws a light highlight band or light specks on the forehead just under the hair (cream or
yellow, often lighter than any other skin of the head); the marks left them out, so on a dark tone they stayed pale.
`scripts/skin_gate_forehead_2026_12_08.py` puts every such pixel between the hair's edge and the eyes in the mark, by
position: skin-colored and light, in the band just above the face or in the rows over the eyes. Hair stays out: a
neutral gray (white and gray hair), anything more colorful than the skin (blond hair), the hair joined to the cap,
a light strand that runs on up into the hair, the hair's edge at the outline; and the eyes and the pink and purple
brow marks. 3,262 pixels in one pass from the marks as they were (VV1 141, VV2 587, VV3 852, VV4 975, VV5 707).
`tests/test_skin_gate_forehead.py` holds the owner's two rows and a head row of every game to it, pins the owner's
pixels, and pins white and blond hair over the forehead as hair.

    python scripts/skin_gate_forehead_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

Then (the owner's coordinator, of a yellow-green speck left in VV4 female_heads00 row 12 frame 4, y 16 x 25: "take
it"): after the band, a lone light speck touching the mark or the band just put in -- every unmarked pixel round it at
least `FORE_SPECK` 0.15 darker -- goes in when it is at most `FORE_TOUCH_L` 0.18 under the middle skin (the band's
own cutoff is 0.10). Nothing the release tests take for an eye's white (`skin_head_sweep.eye_whites` for VV1-VV3,
`skin_vv45_heads_full.eye_whites` for VV4 and VV5) is ever put in: a lone light dot with dark all round it can be a
tiny eye. Run again once from the marks as they were before the forehead fix, this adds 148 such specks to the 3,262
and takes nothing out.

## The named hair fix (2026-12-08)

The owner found pale hair toned as skin in VV2 female_heads_old rows 23-27 (a dark block in the hair of a back view,
the top of a head), VV3 female_heads_old row 26 frame 1, VV4 BigHeads10 row 28 frame 5 and VV5 BigHeads10 row 24
frame 3. That hair is the color of the skin, so `scripts/skin_gate_hair_named_2026_12_08.py` takes it out of those
cells only, by anatomy from the eyes: the forehead reaches at most half the eye-to-chin height over the eyes and a
quarter of the eyes' span past them; the face at most 0.7 of the eye-to-chin height past the eyes on either side, and
at the eyes' rows no farther out than the face below them; the hair joined to the cap (`skin_anatomy.hair_region`)
and any piece of the mark not touching the eyes come out; a frame with no eye (a back view) keeps only the cheek on
the head's edge. 1,220 pixels out in one pass (VV2 883, VV3 143, VV4 10, VV5 184); every tone layer loses the same
pixels. `tests/test_skin_gate_hair_named.py` pins hair and face pixels of each named cell, in the mask and every tone
layer.

    python scripts/skin_gate_hair_named_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

## The brows pass (2026-12-08)

Brows are never skin (the face mask keeps only eyes, brows, lips and hair untoned), and the marks had gray, brown and
olive brows in them over the eyes. `scripts/skin_gate_brows_2026_12_08.py` finds them from the eye whites
(`skin_anatomy.eye_whites`), not by color alone, frame by frame:

- **the band:** the marked pixels `BROW_TOP` 6 to `BROW_BOTTOM` 2 rows over an eye white's top row, over its columns
  and `BROW_SIDE` 2 more on either side;
- **brow-colored:** a pixel there `BROW_DARK` 0.15 or more darker (OKLab L) than the frame's middle skin (median of the
  mark), or at least `BROW_SOFT` 0.05 darker and either grayer (chroma under `BROW_GRAY` 0.5 of the skin's) or
  `BROW_HUE` 25 degrees or more off the skin's hue (hair-colored);
- **the lash line stays:** an 8-connected piece of those that touches the eye white (no skin row between; the white
  grown through the light, hueless unmarked pixels joined to it, L >= `BROW_WHITE_L` 0.75 and chroma <
  `BROW_WHITE_C` 0.06) is the lash line, an eye feature the 12-07 contrast rule keeps toned.

Every other brow-colored piece in the band comes out, in the mask and every tone layer. The owner's hand-ruled cells
(`skin_gate_eyes_2026_12_07.SKIP`) are left alone. One pass from the marks of `0f0404088`: VV1 450 pixels in 156
frames, VV2 860 in 344, VV3 1,548 in 440, VV4 3,863 in 793, VV5 3,924 in 719. The forehead wins: a half-light pixel at the top of the forehead can be `BROW_DARK` under the frame's middle skin and still light enough for the forehead rule (`skin_gate_forehead_2026_12_08.forehead`); every pixel taken that the forehead rule puts back (not a release-test eye white) went back, 351 over the five games (18 of them, VV1 men's temple hair and VV5 BigHeads hair strands, came out again with the fixes below). `tests/test_skin_gate_brows.py` pins
VV5 BigHeads10 row 3 frame 2, VV4 BigHeads10 row 11 frame 1 and VV5 BigHeads00 row 0 frame 0 (brow pixels out of the
mask and every layer, face pixels in) and a drawn eye whose lash line stays.

    python scripts/skin_gate_brows_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

## The eye-white sweep (2026-12-08)

An eye white is never skin. The release tests hold every head mark to the whites their detectors find
(`skin_head_sweep.eye_whites` for VV1-VV3, less the owner's "tone" boxes; `skin_vv45_heads_full.eye_whites` for VV4
and VV5), and 643 such pixels were still in the masks (VV1 47, VV2 91, VV3 189, VV4 183, VV5 133; mostly eye corners).
`scripts/skin_gate_eye_whites_2026_12_08.py` takes every one out of the mask and every tone layer; nothing is added. The owner's own answers stay skin: the "tone" boxes, and the VV3 headband man's pale specks and highlights (`OWNER_SPECKS`, pinned in `tests/test_skin_gate_cheeks_highlights.py`; 49 of them went back), which `tests/test_skin_head_sweep.py` now leaves out as it does the boxes.
`tests/test_skin_head_sweep.py` and `tests/test_skin_vv45_heads_full.py` pass with the game art present.

## VV1 men's heads row 0: the temple hair (2026-12-08)

The temple hair and the hair over the forehead of VV1 male_heads row 0 were marked as skin. That hair is the skin's
own hue, only darker, so `scripts/skin_gate_temple_hair_2026_12_08.py` takes it by the eyes (the unmarked near-white
pixels inside the head) and by lightness against the face from the eyes' top row down: over the eyes (not the lash row
just over them), a marked pixel `TEMPLE_SOFT` 0.04 or more darker than the face is hair; down to the eyes' bottom row,
one `TEMPLE_DARK` 0.12 darker, or `TEMPLE_SOFT` darker and `TEMPLE_HUE` 12 degrees off the face's hue (the temples).
264 pixels out, row 0 only. `tests/test_skin_gate_hair_named.py` pins frame 5.

## The gate triage (2026-12-08)

Run again (dry), `scripts/skin_release_gate.py` lists its 284 items; 190 would still change something, because each
fill and cut grows from the mark it is given (it was written to run once). Each was looked at beside the art, and the
real ones were fixed in the marks by `scripts/skin_gate_triage_2026_12_08.py` (fixed pixel lists, not a re-run):

- **real:** brow ends and hair strands over the BigHeads' foreheads and cheeks (VV5 BigHeads00 rows 8, 17, 18, 24, 28;
  BigHeads10 rows 5, 8, 10, 18, 23, 24) and two eye-white pixels (VV2 male_heads row 7): the gate's own 181 pixels
  come out. VV2 male_heads_old row 12: the gate saw a few pixels of a bigger fault, a gray-brown hair patch on the
  side of the head toned as skin; the patch comes out whole (every marked piece of 5 or more pixels under 0.06
  chroma; the face there is 0.07-0.11): 214 pixels. VV2 female_heads_old row 26 frames 2 and 3: the named hair fix
  had taken the cheek and jaw with the hair; the 45 face pixels go back.
- **false:** every other fill, free and chin item. The pixels they would add are brows, lips, the lash line, the
  hairline and skin-colored hair (VV2 female_heads row 26, VV3 female_heads rows 28-29, female_heads_old rows 24, 25,
  29, VV4 BigHeads10 rows 0, 4, 5, male_heads10, VV5 BigHeads10 row 11), the neck under blond curls, straw skirts
  (VV3 female_bodies01/11, female_actions01) and fur (VV5 female_bodies12 row 4). The 12-07 feature rules and the
  12-08 brows and hair passes took those out on purpose. The body cloth items (VV1 female_bodies01/11 and
  female_actions01, VV2 female_bodies00/10, female_actions00, male_bodies01, male_actions01) would take the skin's own
  shaded edge beside a strap, a necklace or a sleeve.

`tests/test_skin_gate_triage.py` pins the real ones.

## The Ebony review: bald crowns and face lines (2026-12-08)

Two faults showed at 8x on Ebony after the brows pass.

**Bald crowns.** VV4's balding man (BigHeads10 row 11, the brown-haired man with the bald crown) had a solid black
bar where the pale scalp inside the hair ring is, and dark slivers between the bangs. Most of the crown was unmarked
(so it kept its light art color), a strip of it was marked, and the hair's shadow under it and between the strands was
in the mark and crushed to black. `scripts/skin_gate_scalp_2026_12_08.py`, on the bald and receding heads only:

- **hair shadow out:** a marked pixel above the eyes' top row, `SHADOW` 0.20 or more darker than the face (the mark's
  middle lightness from the eyes down), joined to the hair directly or through other such pixels, comes out; down to
  the eyes' bottom row (the temples), `SHADOW_EYES` 0.30 darker, joined to hair away from the eyes.
- **scalp in:** the pale tan crown inside the hair ring (unmarked opaque pieces of 6 or more pixels, 4 or more rows
  above the eyes, OKLab L 0.70 or more, chroma 0.04-0.16, hue 50-100) goes in with what was marked of it; never a
  pixel the VV4/VV5 eye-white rule sees (a near-white sliver of forehead between the bangs). The art draws the crown
  about 0.1 darker than the lit forehead, and every tone keeps the art's whole dark shading, so whole it still went
  near black on Ebony. The crown (the topmost such piece in the frame) is whole on tones 1-5 and painted at
  `CROWN_SHARE` on tones 6-10 (235, 220, 205, 190, 180 of 255: the soft-edged weight the owner's "Paths" cuts use),
  so a little of its own light shows through. Other pieces (a pale sliver of forehead between the bangs) are whole
  skin in every tone.

  **Owner decision:** owner 2026-12-08: "sure A" — bald crowns on tones 6-10 may tone at partial strength so they
  read as dark-brown skin with a highlight; the only exception to the whole-skin rule.
  `tests/test_skin_vv45_heads_full.py` lists the excepted pixels by sheet, row, frame and pixel set (332 pixels:
  BigHeads10 rows 11 and 13 frames 0-2, male_heads10 row 13 frames 0-4 and 6) and holds every other pixel of every
  VV4/VV5 head to the whole-skin rule.

Every bald or receding head of the five games was looked at. The crowns are VV4 BigHeads10 rows 11 and 13 (frames
0-2) and male_heads10 row 13 (the same man, small; the pale streak on
male_heads10 row 11 is a red-haired man's hair shine, not a crown): 319 scalp pixels in. Hair shadow in the mark showed on
those and on VV5 BigHeads10 row 11 and BigHeads00 row 28 (black chunks at the hairline): 399 pixels out. VV5's bald
man (BigHeads10 row 13) and the other games' bald heads were already right.

**Face lines.** VV5's gray-haired man (BigHeads10 row 3) kept the yellow-green crow's-feet and cheek lines beside his
eyes in their light art color: bright yellow flecks on Ebony. They are wrinkle lines on the skin, so
`scripts/skin_gate_face_lines_2026_12_08.py` marks them: unmarked opaque yellow-green pieces (hue 95-140, chroma 0.09
or more, L 0.65-0.93, at most 4 pixels) from the eyes' top row to 4 rows under them, with nothing round them but the
mark, the eye whites and the head's see-through edge. Toned, they come out as a darker line like the other face lines.
20 pixels in 13 head frames (VV1 male_heads; VV4 male_heads00/10, female_heads10, BigHeads00/10; VV5 male_heads00/10,
female_heads00, BigHeads10); nothing comes out.

`tests/test_skin_gate_scalp_and_face_lines.py` pins both heads.

## Numeric audit at release (2026-12-08)

`scripts/skin_marks_audit.py --images research\game-images` on main after #965 (3183be42b). The owner's rule:
every count is 0 or explained. Every count below was traced pixel by pixel with the audit's own definitions, and
the biggest cells were looked at in the art and in Ebony. Nothing needed a change.

| Count | What it is | Status |
|---|---|---|
| Toned eye whites: VV2 23, VV3 49 (VV1, VV4, VV5 0) | The audit's broad rule (any near-white pixel touching a small dark patch) is wider than the gate's. VV2's 23 are all inside the owner's "tone" box for man 5's white forehead patch (male_heads row 5 frames 4-5; `skin_audit_fixes_2026_12_06.py` CELL_EDITS). VV3's 49 (male_heads 29, male_heads_old 20, all row 6, the headband man) are all among the owner's pinned pale specks and highlights (`skin_gate_eye_whites_2026_12_08.py` OWNER_SPECKS). No eye white is toned. The table above counts with the gate's rule, which skips both. | Explained (owner-ruled skin) |
| Lips toned: VV1 53, VV2 76, VV3 65, VV4 48, VV5 68 | Not the lips. The toner's lips (`lip_pixels`) are left out of the mark and recolored by `lip_piece`; only 4 of these 310 pixels are in them. The rest are pink-shaded skin the audit's red/pink rule catches: single pixels at a mouth corner or the lip's soft lower edge (165 pixels, one or two per frame), and cheek blush, pink eye corners and ear shading (145). In Ebony they read as skin shading, and every mouth keeps its lip color. | Explained (skin shading) |
| Dark toned, not on the edge: VV4 135, VV5 214 (VV1-VV3 0-3) | Heads: 43 (VV4) and 52 (VV5), nearly all the dark line inside a BigHeads mouth or between the lips (38 and 45 of them), the rest a nostril or eye-corner shadow. No brow or lash is toned. Bodies: 1 to 8 pixels a frame of deep skin shading: the gap between the legs and feet, an armpit, an elbow crease. One small item for the owner: VV5 BigBodies row 14 frame 1 (7 pixels) is a dark wrist band toned with the arm. | Explained; the wrist band is listed below |
| Part shares: VV4 332 (all other games 0) | Exactly the option A bald crowns: BigHeads10 rows 11 and 13 (280) and male_heads10 row 13 (52), partial on tones 6-10 by the owner's choice. | Explained (owner decision "sure A") |
| Light left out: 26-91 a game | Light pixels of hair, cloth or trim closed in by skin: a yellow hair strand by an eye (VV1 female_heads row 12 frame 6), the yellow trim of a headband (VV4 BigHeads00 row 27 frame 2), a pale hair edge on a cheek (VV1 female_heads row 1 frame 3). The biggest cells (6 and 4 pixels) are VV4 man 28's cream fur wrap and boots (male_actions02 row 8 frames 8 and 16), already an owner question below. | Explained |
| Light left out since this audit: VV4 91 to 111, VV5 26 to 46 (`skin_marks_audit.py` on main 081018534, 2026-12-13) | 83 pixels are newly counted (VV4 55, VV5 28) and 43 drop out (VV4 35, VV5 8). Explained, 40 of the 83: VV4 man 28's cream fur wraps (male_actions02 and male_bodies12 row 8, 22 pixels) and one bead of an orange necklace (female_actions01 row 7 frame 0), untoned by #1006 by the owner's rule ("FUR WRAPS", jewelry stays untoned); 8 eye-white pixels inside an eye that the owner's December 8 eye pass (#977) took out, among them New Believers' man 22, "Fix the guys right eye too" (VV5 male_heads00 row 22 frame 1; also VV4 BigHeads00/10 and VV5 BigHeads00 row 19 frame 3, VV4 female_heads00/10 row 29 frame 0, VV5 male_heads00/10 row 28 frame 1); 6 pixels beside an eye held for the owner in the DOUBTFUL lists of the 12-10 sweep and the 12-11 light spots (VV4 and VV5 male_heads00/10 row 7 frame 6, VV4 female_heads10 row 26 frame 7, VV5 female_heads00 row 28 frame 6); and 3 hair pixels that were never toned and are now closed in by toned skin (VV4 female_heads00 row 11 frame 7, female_heads10 row 24 frame 4, VV5 BigHeads00 row 28 frame 4). The other 43 are open: an owner question, not explained here. | 40 explained; 43 open |

## The owner's heads: hair patches, light foreheads, black-bead eyes, the held baby (2026-12-08)

`scripts/skin_gate_owner_heads_2026_12_08.py`, pinned by `tests/test_skin_gate_owner_heads.py`. The owner, from the
Details screen on dark tones:

- "For this head specifically remove the dark patches in the hair thx": VV2 man 21 (male_heads and male_heads_old
  row 21). The hair over his forehead and down his sideburns comes out in every frame that shows both eyes.
- "This guy's forehead and hairline are still light": VV2 man 7 (male_heads and male_heads_old row 7). The pale
  forehead under his white hair goes in in every frame, the old head's side view (frame 3) included; the white hair
  and the eyes stay untoned.
- "Fix this head too and any other heads where the eyes become black beads": VV2 woman 19 (female_heads row 19
  frame 6). Her soft gray-brown eye comes out of the mark with its iris and white.
- "Fix the guys right eye too": VV5 man 22 (male_heads00 and male_heads10 row 22). The near-white eye whites marked
  beside both eyes come out (frames 0, 1, 3, 4, 5, 7, and frame 6 of the old head).
- "Make sure all games have the bugs i mentioned fixed": the same passes on every head sheet of VV1-VV5:
  - A: hair marked as skin;
  - B: a light forehead under gray hair;
  - C: soft eyes;
  - D: marked eye whites.
- The held baby (carrying.png cell 3, the same face in all five games) was a flat dark disc on Ebony. Its mouth and
  one eye's white now keep the art. The face's pale edge by the bundle (4 near-white pixels of the face's warm hue:
  (10,23), (9,34), (14,33), (15,30) in the cell) is toned, so no pale square shows at the face's edge; the bundle,
  the eyes and the mouth are not.
- NO LIGHT SPECKS: a small piece the hair pass took out goes back in when it sits inside the head touching the new
  mark and no hair, or is much lighter than the hair round it (a lit skin pixel of the hair's hue, not a strand).

Pixels changed (out of the mark / into it):

| Game | Sheets |
|---|---|
| VV1 | male_heads 135/24; vvfp_grey_male_heads 117/4; female_heads 145/0; vvfp_grey_female_heads 103/11; carrying 2/4 |
| VV2 | male_heads 411/29; male_heads_old 271/39; female_heads 211/0; female_heads_old 188/7; carrying 2/4 |
| VV3 | male_heads 426/0; male_heads_old 509/12; female_heads 387/0; female_heads_old 321/3; carrying 2/4 |
| VV4 | male_heads00 357/0; male_heads10 453/21; female_heads00 338/0; female_heads10 341/7; BigHeads00 901/0; BigHeads10 1062/8; carrying 2/4 |
| VV5 | male_heads00 364/0; male_heads10 416/0; female_heads00 358/0; female_heads10 249/2; BigHeads00 1062/0; BigHeads10 890/2; carrying 2/4 |

Most of the "out" pixels are eye whites (pass D, one to a few pixels per frame at an eye's edge). The rest are hair
fringe at the hairline (A); the biggest A cells are VV4 BigHeads10 rows 14, 18 and 23 and VV5 BigHeads10 row 23.
The option A crowns, the owner's "tone" boxes, the pinned pale specks and the owner's hand-ruled eye cells are left
alone. Nothing the forehead gate would put back is taken out, and no pixel the release tests count as an eye white
is put in. For the owner to judge by eye: where A takes the hair's own edge pixels out, a thin rim in the hair's color
can show at the hairline on Ebony (for example VV5 BigHeads10 row 7 frame 1).

## The re-tone of light face pixels by the eyes (2026-12-13)

`scripts/skin_gate_retone_2026_12_13.py`, pinned by `tests/test_skin_gate_retone.py`. The owner's rules: only the eyes,
brows, lips and hair stay untoned (2026-12-04); "the eye whites are already correct so the rest of the light pixels
are skin" (2026-12-10: light forehead pixels are skin); "Make sure all light spots are covered on the face!!!"
(2026-12-11: no lone specks). The Virtual Villagers chat applied this re-tone under those rules; the owner did not
pick or review these pixels one by one.
Between this audit and 2026-12-13, "light left out" rose from 91 to 111 (VV4) and from
26 to 46 (VV5). Each newly counted pixel was traced through the marks of #977, #988, #991 and #1006 and checked by eye
(`notes/skin-retone-43/`). Two groups broke the rules, and 58 pixels in 42 head frames are now skin:

- 37 cream pixels at the bridge of the nose, under the eyes and one on a forehead (VV4 21, VV5 16). The owner's
  heads gate of 2026-12-08 (`skin_gate_owner_heads_2026_12_08.py` pass D) took them out as an eye's white. They are
  cream (the audit's chroma 0.05 or more), which the 12-10 sweep's own rule calls skin.
- 6 lone light pixels at the bridge of the nose (VV4 BigHeads00/10 and VV5 BigHeads00/10 row 22 frame 4, VV5
  BigHeads00 row 15 frame 4, VV5 BigHeads10 row 10 frame 1). They were never toned and were left as specks when the
  12-10 sweep and the 12-11 light spots toned the skin round them.
- 15 more light pixels of the same spots: the rest of a cream bar under an eye, the second bridge pixel and the top of
  the forehead spot. Toning only the counted pixel left two new lone specks.

Kept as they were: the eye whites inside an eye that pass D took out (8 counted, among them New Believers' man 22, "Fix
the guys right eye too"), the 6 pixels the 12-10 sweep and the 12-11 light spots hold for the owner, hair, and the fur
wraps and jewelry #1006 untoned.

| Count (`skin_marks_audit.py`, VV4 / VV5) | Before | After |
|---|---|---|
| Light left out | 111 / 46 | 88 / 26 |
| of it: the cream pixels by the eyes and on a forehead | 21 / 16 | 0 / 0 |
| of it: the lone bridge specks | 2 / 4 | 0 / 0 |
| White left out | 735 / 412 | 744 / 418 |
| Owner-approved exceptions | 1504 / 1216 | 1531 / 1247 |
| Every other count | | unchanged |

"Owner-approved exceptions" counts pixels covered by the owner's rules; for this re-tone that means the rules above,
not an approval of each pixel.

"White left out" grows by the eye whites now bordered by toned skin: the near-white pixels of an eye's own white
beside a re-toned pixel. Each was looked at, and none is skin. What remains of light left out is hair, cloth and
trim, eye pixels and pixels held for the owner, and the fur wraps and jewelry #1006 untoned.

## Left to the owner

These were found but not changed: either the rule cannot tell them apart from cloth or hair, or they may be
meant. Each is named by sheet, row (the outfit or head number in the sheet) and frame (column, from 0).

The owner answered VV5 men 18 and 28, VV1/VV2 man 3, VV4 man 28, VV2 woman 20 and VV2 man 23 on 2026-12-06:
see `owner-answers-2026-12-06.md`.

**VV5 men 18 and 28 (khaki):**

- Man 18's khaki: male_bodies01 row 8 frames 2, 5, 7, 13; male_bodies11 row 8 frames 0-7; male_actions01 row 8
  the shoulders and neck (most frames, strongest 4-16), the left shin frame 11, the ankle frame 10, the knee and
  shin frames 8-9; BigBodies row 18 frame 0, the left shin. Skin or a khaki wrap?
- Man 28's shin band: BigBodies row 28 frame 0 keeps a khaki band at the bottom of the shins untoned.
  male_bodies02/12 row 8 and male_actions02 row 8 tone the shins in every frame. Skin or a band?

**VV1-VV4:**

- VV1 and VV2 man 3's leopard torso bands: fur or skin?
- VV2 woman 20 (female_bodies12 row 0 frames 0, 1, 2, 6): the leg under the skirt half toned.
- VV2 man 23 (male_bodies12 row 3, male_actions02 row 3): the tan chest under the open robe toned in some frames.
- VV3 female_bodies01/11 row 4 notches; female_bodies10 row 9 frames 11-12; man 23 (male_bodies02/12,
  male_actions02 row 3) tan spots on the shirt; male_bodies00 row 3; male_bodies01/actions01 row 3 a shoulder
  patch; female_heads_old rows 17 and 26.
- VV4 woman 10 (female_actions01 row 0): the white top; man 28 (male_bodies12 row 8 frames 8-11): peach below
  the knee band, or a cream fur wrap; male_bodies12 row 9 a speck; BigHeads10 rows 11 and 13 the crown, row 9 a
  forehead bar; male_heads10 rows 5, 14, 23, 24; BigBodies row 4.
- VV4 heads the rule leaves alone: woman 3's gold headdress strings (BigHeads00/10 row 3, female_heads00/10 row
  3) lie as near the skin as the forehead under them; woman 23's flowers (BigHeads00 row 23); man 22's orange
  brows (BigHeads10 row 22); woman 20's hair over the face (female_heads10 row 20).
- Cells the rule found nothing to change in (still to look at by hand): VV4 male_heads00 row 11 frames 1, 2, 4,
  5, 6; male_heads10 row 11 frame 4; male_actions02 row 9 frames 0, 3-7; VV5 male_heads10 row 11 frames 1, 4, 6;
  VV2 male_heads_old row 7 frame 3; VV2 male_actions01 row 3 frames 4-5 (man 13's orange shirt); VV1
  female_bodies10 row 2 frame 8.
- VV5 woman 28's pale yellow-green skirt (female_bodies02 row 8), VV5 woman 15's hair (female_heads00/10 row
  15) and VV5 male_actions02 row 7 frame 8: the rule's change took skin with the cloth, so they were left.
- VV5 BigBodies row 14 frame 1: a dark wrist band is toned with the arm (7 pixels). Is it a band to leave out,
  or a skin crease?
