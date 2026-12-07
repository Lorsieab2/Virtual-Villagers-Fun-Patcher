# Skin audit fixes of 2026-12-06 (classes A-G)

The audit of 2026-12-06 checked every toned VV1-VV5 head and body sheet, numerically and by eye. It found seven
classes of mask defect. `scripts/skin_audit_fixes_2026_12_06.py` fixes them with rules over every frame, never with
lists of pixels, anatomy first (the owner's directive of 2026-12-03). The shared rules live in
`scripts/skin_anatomy.py`.

Rules kept: only eyes, brows, lips and hair stay untoned; every other bare-skin pixel is toned; clothing is never
toned. Only masks and rules are committed; no game art is committed.

| Class | Defect | Rule (root cause fixed) |
|---|---|---|
| A | Hair toned as skin (blond, gray-blond, golden) | `skin_anatomy.hair_region`: the region joined to the hair cap above the eyes, grown through pixels nearer the cap's colors than the face's. Lit skin (a bald or balding scalp, a lit forehead) never joins it, and a face looking up (no cap above the eyes) has none. Marked pixels in it come out, except the ring touching the face. Gray or gray-blond hair joined to the top of the head (colorless next to the face of the row's front frame, the same person) comes out whole, with no ring, along with small marked specks left inside it, but only above the eye line of the row's front frame (below it, shaded skin is as colorless as gray hair). `skin_head_sweep.py` and `skin_hairline_sweep.py` now run this same rule (`skin_anatomy.hair_out`), so a rerun of either never puts that hair back. |
| B | Forehead patches and eyelids left untoned | `skin_anatomy.eye_whites`, the round-pupil rule: a compact, round pupil (with its iris) beside a sizable hueless white on the same rows. A bang tip or lash line is never a pupil. An eye's white lies in its pupil's box (`skin_anatomy.eye_boxes`: the pupil's width times 2.5, no higher than just above the pupil); anything white outside the box but inside the face is the forehead. A small patch closed in mostly by the face, above the eyes, is toned unless it is an eye, a hueless white, or a brow or lash (darker than the face's middle by 0.10). `skin_hairline_sweep` uses this rule now. `skin_head_sweep.eye_whites` keeps its broader rule, because it is the guard `test_no_head_mark_has_an_eye_white` relies on. |
| C | Light halo on VV2-VV5 body outlines | An outline pixel beside the marked skin, of the skin's hue and not much darker, with no cloth inside it, is toned. So is the 1-px light band between the skin and its dark drawn outline, when the skin is just inside it and no cloth touches it. Both C rules keep to the skin's hue (40 degrees) unless the pixel is near-gray. The dark drawn outline stays as it is. |
| D | Blush dots and freckles left untoned | A dot of up to 4 px that the face closes in, below the eyes and away from the face's middle (the lips sit in the middle), is toned. By position too: between the eyes and the mouth line (the lowest 40% of the face, where the lips are one blob), an unmarked pixel of a color with 4 or more toned neighbors is a cheek's blush: toned. The lips (the biggest blob below the eyes that is redder than the face) are never toned, wherever the mouth sits (a three-quarter face's mouth is off-center). B and D tone a pixel only when it is near the face's hue (25 degrees) and no darker than a brow, so an iris, a pupil or hair is never toned; and a new mark on an eye's white by the broad rules (`skin_head_sweep.eye_whites`, `skin_vv45_heads_full.eye_whites`) is taken back. |
| E | Clothing toned | A small marked island in the cloth, bordered by cloth of its own lightness and unlike the frame's other skin in color, comes out. So does a marked pixel with 6 of 8 neighbors of cloth with the same texture (lightness and hue). `skin_release_gate.ITEMS` notes that its free fill reached VV3 woman 18's skirt. |
| F | Bare skin left untoned | The gate's free fill now covers VV4 `male_bodies02` row 8, frames 8-15, and VV5 `female_bodies12` row 4, frames 0, 1 and 6. `ITEMS` lists both. |
| G | Old and young heads disagree | In a frame where at least half of an old head's art matches its young head's pixel for pixel, the old mark copies the young mark on those pixels. An eye's white is never copied. VV1's gray heads are left out (the coordinator's call). |
| T | VV1 man 3's fur trim toned | The owner, 2026-12-06: he wears a shawl (collar and shoulder caps, with fur at its edge) and crossed X straps over a bare chest and back, plus shorts. The shawl, its fur edge, the straps and the shorts are clothing; the neck, the bare chest and back between the straps, the arms and the legs are skin. The skin is the cream art; the shawl and straps are the brown (the owner confirmed `male_actions00` row 3 frame 6 as toned: the cream V on his back is skin). In every frame of his row (`male_bodies00`, `male_bodies10` and `male_actions00`, row 3; the `*01`/`*11` sheets hold men 10-19), a marked piece that ends above his belt and is no taller than half the shoulder-to-belt height is the shawl's fur edge and comes out. The arms and the bare back run down to the belt or past it and stay toned, and so does the compact cream spot inside the collar at the top of his middle (his neck, at most 8 px across). Position decides, never color. An arm is never trim (the owner, 2026-12-06: "the arms when walking back-first to the screen"; the reviewer: an arm attached at the shoulder or elbow is skin): a short piece with a longer skin piece straight below it, across an armband of up to 4 rows, is the upper arm or the bare back above the arm, and stays toned. So the back-walking upper arms (`male_bodies00` frames 2, 3, 5; `male_bodies10` frames 8 and 15), the front-walking upper arms under the shawl (`male_bodies00` frames 8, 9, 12, 14, 15, and frame 10, whose armband is 4 rows tall) and the cream triangle of bare back (`male_bodies10` frames 11-13, the owner: "skin") stay toned; the strip on top of the shoulder (`male_bodies00` frames 0-7, the owner's Q1) still comes out. |

## Guard on every head

After every rule above, a head pixel the rules newly toned is taken back if it is a feature, never skin: a brow,
lash or outline (darker than the row's skin by 0.25), a lip (red and more colorful than the skin), an iris, face paint
or hair of a hue no skin has (blue, green or purple), colorless gray hair, an eye's white, or a color nearer the row's
hair and cloth than its skin (the audit's bleed test: pale gray brows, blond hair edges). The row's skin is measured
on the marks the rules started from (main's). So no head can gain a toned feature.

The other way: a pixel main toned that the rules took out is put back when it is light skin at the mask's edge (the
audit's halo test: warm, light, nearer the row's skin than its hair or cloth), unless it is a brow, lip, iris or eye
white. So the hair rules cannot eat the lit glow at a hairline. Past the one ring touching the skin the rules kept
(measured frame by frame, from the mark without the ring of hair rule A keeps, so a second ring of hair is never put
back), a pixel is put back only with the skin's own color strength (chroma at least half the face's, taken from the row's
front frame as the gray cap takes it, since the starting marks can hold toned hair): pale gray-blond or olive hair can share the starting marks' palette (main had toned it, as on VV2 old man
23's blond-olive hair), so nearness cannot decide there and that hair stays out, while a lit forehead between bangs
(VV5 old woman 6) is still put back.

Bodies (VV2-VV5) get the same bleed guard on the pixels the rules newly toned (mostly C's outline and band pixels):
one nearer the row's cloth than its skin (with a margin, 0.75 instead of the audit's 0.6, because the audit samples
its palettes per cell), or of a hue no skin has (green, blue, purple), is a cloth edge and is taken back. F's free-fill
rows are left alone (the owner named them bare skin). VV1 bodies are not touched.

Heads the owner's descriptions call fully bald (`outfit-and-head-descriptions.md`: "bald" with no "except", "almost",
"mostly", "buzz" or "balding"; VV1 men 15, 16 and 19, VV2-VV5 man 29) skip the hair rule A: the lit scalp is skin.
The gray-hair cap takes a pixel only when its chroma is under half the face's (0.5; lit forehead skin is above that).
On a young head the descriptions call bald in any measure (balding, mostly or almost bald, bald except ...), the
gray cap never takes a pixel as light as the frame's marked skin's middle or lighter: that is the lit scalp, and
highlights are skin. An old head (VV1's gray heads, VV2/VV3 `*_old`, VV4/VV5 `*heads10` and `BigHeads10`) gets no such
exception, though its description is its young head's: its light top is gray hair, and gray hair is hair, never skin
(the review of 2026-12-07; `skin_anatomy.old_head`, `lit_scalp`). A BigHeads row is that
number's man (frames 0-2) and woman (frames 3-5), so the descriptions reach the portraits too (VV4 and VV5 `BigHeads`
row 29, the bald man, now keeps his whole scalp). The description helpers live in `skin_anatomy` (`head_text`,
`fully_bald`, `balding`, `old_head`, `lit_scalp`).

`skin_head_sweep.py` and `skin_hairline_sweep.py` run rule A itself (`skin_anatomy.hair_out`, with
`row_face_chroma` and `gray_cap`), so a rerun of either never puts back the hair rule A took out: the hair joined to
the cap comes out
but for the ring touching the face (the head sweep takes it out; the hairline sweep never grows into it), gray hair
joined to the top of the head comes out whole but for a young balding head's lit scalp, a fully bald head has no
hair rule, and the eyes are the round-pupil eyes (`skin_anatomy.eye_whites`) or, in a frame with none, any white
beside a pupil (`skin_anatomy.eyeish`). The head sweep still takes the broad eye whites out
(`skin_head_sweep.eye_whites`, the guard the tests rely on). The sweeps are growth tools and do not run the audit's
other guards (the feature guard, the per-cell edits): a rerun still grows skin elsewhere, so this script must be run
after them, from main's marks, as below.

VV1 bodies now get C (the outline and halo band) and the body bleed guard, like VV2-VV5, checked by eye. They do not
get E: VV1's pale yellow skin is the color of its yellow and cream cloth, and E took a hand in front of a yellow tunic
for an island of cloth (`male_bodies11` row 9 frame 0). Man 3's row is left to T alone (the owner checked it frame by
frame). E's neighbor count reads a padded copy of the cell, never wrapping round its edges.

## Per-cell edits

Four cells stayed wrong after two rounds of rules (and four VV4 pixels were found in round 3's check). Each gets an explicit edit, drawn by region from the anatomy
(`CELL_EDITS` in the script, applied last; rows and columns inside the cell):

| Cell | Edit |
|---|---|
| VV2 `male_heads` row 5 frames 4 and 5 (man 5) | The white forehead patch (the owner: skin) is toned: the art in rows 17-19 above the eye boxes (his pupils are on rows 22-23), but never a pixel as dark as his brows or hair. The broad eye-white rule (`skin_head_sweep.eye_whites`) calls this patch white, so `test_no_head_mark_has_an_eye_white` leaves out exactly these 'tone' boxes. |
| VV2 `male_heads_old` row 23 frames 0 and 3 (old man 23, side views) | The gray cap above and behind the eye (the eye is on rows 21-23) comes out: frame 0 rows 12-25, columns 12-24; frame 3 rows 12-25, columns 18-30, and rows 12-20, columns 12-18. |
| VV3 `female_bodies01` row 8 frames 1, 11 and 12, `female_actions01` row 8 frame 16 (woman 18) | The straw skirt, from the waist (below the red belt) to the hem, comes out; a hand on the skirt joined to its arm stays, and the legs below the hem stay. Frame 1: rows 33-49, columns 12-39; frame 11: rows 32-51; frame 12: rows 32-49, columns 15-39; actions frame 16: rows 34-53. |
| VV4 `BigHeads10` row 22 frame 1 (33,38) and (33,43), row 23 frame 0 (28,56); `male_heads10` row 23 frame 5 (13,18) | Round 3's pixel-by-pixel check of the 48 VV4 head pixels main toned and the rules took out: these four are forehead or hairline skin, so they are toned again. The other 44 stay untoned: lips (BigHeads10 row 0), brows (male_heads10 rows 4, 5, 18, 29; BigHeads10 row 29), eye whites and irises (man 29), hair strands (BigHeads10 rows 5, 13, 25, 28; BigHeads00 row 28's light-brown hair band; male_heads10 row 28's faint hair), and mouths (male_heads10 rows 11, 21). |
| VV5 `BigHeads00` row 28 frames 3, 4 and 5 (woman 28, portrait) | The peach band under her bangs, over her eyes, is her eyebrows (the owner, 2026-12-06: "yes eyebrows"), as VV4 woman 22's band. A 'brow' edit: in the box from under the bangs down to the eyes' top row (frame 3 rows 34-39, columns 33-58; frame 4 rows 35-40, columns 30-56; frame 5 rows 35-41, columns 26-53), every marked pixel 12 degrees or more redder than the face below the box comes out; the yellow forehead skin in the box stays. |
| VV2 `female_heads` row 19 (woman 19) | No edit needed: after the D rule and the lips guard, the cheek blush is toned; only her eyes (white and pink-red iris) and her lips stay untoned. |

## Left alone on purpose

- VV1 bodies are not touched by E (see above).
- VV5 `male_bodies12` row 7 was checked by eye. The toned pixels there are his bare chest and limbs between the
  white fur, so it is not bleed.
- VV4 `BigHeads00` row 22's peach band is her eyebrows (the owner, 2026-12-06), and `BigHeads10` row 2's salmon
  brows are brows too. Both stay untoned.

## Run

    python scripts/skin_audit_fixes_2026_12_06.py --images <folder with "Virtual Villagers - <title>/Images"> --write

The script starts from main's marks (restore them first: `git checkout <main> -- assets/skin_tones`; a second pass over its own output stacks the rules). It writes `mask.png` and `skin_01..10.png` for each changed sheet, and re-pins
`manifest.json`. It uses at most 4 worker processes (`--workers`).
