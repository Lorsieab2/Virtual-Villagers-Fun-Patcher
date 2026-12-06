# Skin audit fixes of 2026-12-06 (classes A-G)

The audit of 2026-12-06 checked every toned VV1-VV5 head and body sheet, numerically and by eye. It found seven
classes of mask defect. `scripts/skin_audit_fixes_2026_12_06.py` fixes them with rules over every frame, never with
lists of pixels, anatomy first (the owner's directive of 2026-12-03). The shared rules live in
`scripts/skin_anatomy.py`.

Rules kept: only eyes, brows, lips and hair stay untoned; every other bare-skin pixel is toned; clothing is never
toned. Only masks and rules are committed; no game art is committed.

| Class | Defect | Rule (root cause fixed) |
|---|---|---|
| A | Hair toned as skin (blond, gray-blond, golden) | `skin_anatomy.hair_region`: the region joined to the hair cap above the eyes, grown through pixels nearer the cap's colors than the face's. Lit skin (a bald or balding scalp, a lit forehead) never joins it, and a face looking up (no cap above the eyes) has none. Marked pixels in it come out, except the ring touching the face. Gray or gray-blond hair joined to the top of the head (colorless next to the face of the row's front frame, the same person) comes out whole, with no ring, along with small marked specks left inside it, but only above the eye line of the row's front frame (below it, shaded skin is as colorless as gray hair). `skin_head_sweep.py` and `skin_hairline_sweep.py` now apply the same guard, so a rerun cannot put the hair back. |
| B | Forehead patches and eyelids left untoned | `skin_anatomy.eye_whites`, the round-pupil rule: a compact, round pupil (with its iris) beside a sizable hueless white on the same rows. A bang tip or lash line is never a pupil. An eye's white lies in its pupil's box (`skin_anatomy.eye_boxes`: the pupil's width times 2.5, no higher than just above the pupil); anything white outside the box but inside the face is the forehead. A small patch closed in mostly by the face, above the eyes, is toned unless it is an eye, a hueless white, or a brow or lash (darker than the face's middle by 0.10). `skin_hairline_sweep` uses this rule now. `skin_head_sweep.eye_whites` keeps its broader rule, because it is the guard `test_no_head_mark_has_an_eye_white` relies on. |
| C | Light halo on VV2-VV5 body outlines | An outline pixel beside the marked skin, of the skin's hue and not much darker, with no cloth inside it, is toned. So is the 1-px light band between the skin and its dark drawn outline, when the skin is just inside it and no cloth touches it. Both C rules keep to the skin's hue (40 degrees) unless the pixel is near-gray. The dark drawn outline stays as it is. |
| D | Blush dots and freckles left untoned | A dot of up to 4 px that the face closes in, below the eyes and away from the face's middle (the lips sit in the middle), is toned. By position too: between the eyes and the mouth line (the lowest 40% of the face, where the lips are one blob), an unmarked pixel of a color with 4 or more toned neighbors is a cheek's blush: toned. The lips (the biggest blob below the eyes that is redder than the face) are never toned, wherever the mouth sits (a three-quarter face's mouth is off-center). B and D tone a pixel only when it is near the face's hue (25 degrees) and no darker than a brow, so an iris, a pupil or hair is never toned; and a new mark on an eye's white by the broad rules (`skin_head_sweep.eye_whites`, `skin_vv45_heads_full.eye_whites`) is taken back. |
| E | Clothing toned | A small marked island in the cloth, bordered by cloth of its own lightness and unlike the frame's other skin in color, comes out. So does a marked pixel with 6 of 8 neighbors of cloth with the same texture (lightness and hue). `skin_release_gate.ITEMS` notes that its free fill reached VV3 woman 18's skirt. |
| F | Bare skin left untoned | The gate's free fill now covers VV4 `male_bodies02` row 8, frames 8-15, and VV5 `female_bodies12` row 4, frames 0, 1 and 6. `ITEMS` lists both. |
| G | Old and young heads disagree | In a frame where at least half of an old head's art matches its young head's pixel for pixel, the old mark copies the young mark on those pixels. An eye's white is never copied. VV1's gray heads are left out (the coordinator's call). |
| T | VV1 man 3's fur trim toned | The owner, 2026-12-06: the light strip on top of the shoulder under the cape is fur trim. In every frame of his row (`male_bodies00`, `male_bodies10` and `male_actions00`, row 3; the `*01`/`*11` sheets hold men 10-19), a marked piece that ends above his belt and is no taller than half the shoulder-to-belt height is the trim and comes out. The arms run down to the belt or past it and stay toned. Position decides, never color (the trim is close to the arm's color). |

## Left alone on purpose

- VV1 bodies are not touched by C or E.
- VV5 `male_bodies12` row 7 was checked by eye. The toned pixels there are his bare chest and limbs between the
  white fur, so it is not bleed.
- VV4 `BigHeads00` row 22's peach band is her eyebrows (the owner, 2026-12-06), and `BigHeads10` row 2's salmon
  brows are brows too. Both stay untoned.

## Run

    python scripts/skin_audit_fixes_2026_12_06.py --images <folder with "Virtual Villagers - <title>/Images"> --write

The script reads the current marks, writes `mask.png` and `skin_01..10.png` for each changed sheet, and re-pins
`manifest.json`. It uses at most 4 worker processes (`--workers`).
