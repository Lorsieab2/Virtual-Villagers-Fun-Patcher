# VV1 bodies: the owner's outfit review and the body sweep (2026-12-04)

## Why

The owner looked at every VV1 outfit one by one (game art beside the same rows toned Ebony, from main at
109c5680c) and marked these to fix, word for word:

| Outfit | The owner |
|---|---|
| female body 2 | "The hand in the actions row is uncolored" |
| female body 3 | "Small bright pixel bottom row" |
| female body 4 | "Arm uncolored 3rd to last walk framw" |
| female body 5 | "Some bright pixels on the arms and bottom of feet" |
| female body 6 | "R elbow uncolored in walking" |
| female body 7 | "R shoulder uncolored in sitting frame" |
| female body 8 | "Arm holes uncolored" |
| female body 9 | "Midriff when bending down uncolored" |
| female body 11 | "Tiny light pixel when sitting down" |
| female body 13 | "Midriffs on bottom row" |
| female body 15 | "Light pixels bottom row" |
| female body 16 | "Color bottom of feet" |

Female bodies 0, 1, 10, 12, 14 and 17 were "Good" (17: "Meh fine"); then the owner stopped the one-by-one review
("Just make sure the heads are colored correctly"). The rest of the VV1 bodies, women and men, were swept for the same
kinds of misses.

## The two causes

1. **Part shares.** Some marked body pixels had a tone layer (`skin_01` .. `skin_10`) with less alpha than the
   sprite itself, so part of the game's own light skin showed through as a bright speck in a dark tone. About 3-7%
   of the marked pixels of every VV1, VV2 and VV3 body, action and carrying sheet were like that. Now every marked
   pixel is whole skin in every tone. The VV4 and VV5 body sheets (BigBodies and carrying included) had no part
   shares.
2. **Skin left out of the mark** (VV1 bodies and actions): lit edges of arms and legs, soles, armholes, elbows,
   and skin cut off from the marked skin by cloth (a forearm below a cuff, a midriff between top and skirt).
3. **Light specks left out** (VV2-VV5 bodies, actions and BigBodies, 2026-12-05, "Check all the heads and bodies
   for the release"): single light pixels on arms, shoulders, toes and soles inside the marked skin, found by the
   numeric audit (`scripts/skin_marks_audit.py`). An unmarked pixel of a skin hue, no darker than the frame's skin
   middle less 0.10, not near-white (L 0.80 and chroma under 0.05: beads, shell necklaces, eye whites, white cloth),
   with 6 or more of its 8 neighbors skin, is skin; 3 rounds. Nothing else is grown on those games: their marks
   were drawn row by row from the owner's descriptions, and the audit found only the specks inside them. Thin dark
   lines (tattoos, straps) are darker than that and stay out.

## The script

```
python scripts/skin_body_sweep.py --images <folder with the games' "Virtual Villagers - <title>" folders> --write
```

It reads the committed marks, works one sheet row (one outfit) and one frame at a time, writes the marks back and
pins `manifest.json` again (its CRLF line ends are kept). Without `--write` it only prints how many pixels each row
would gain. `--only vv1:female_actions00 ...` limits it to some sheets, `--games vv2 vv3 vv4 vv5` to some games. Run it once,
on the marks of main: run again on its own output it would grow the marks further, because the palettes are
measured on the marks it is given.

For each VV1 row, from the row's marked skin:

- **The palettes.** The skin is the row's marked pixels; the cloth is its unmarked pixels at least 2 pixels away
  from them. Skin left out of the mark sits among that "cloth", so the cloth drops the colors within 0.04 (OKLab) of
  the skin -- except for the outfits whose cloth the owner's descriptions (`outfit-and-head-descriptions.md`) give a
  skin-like, tan, yellow or white color: men 0, 5, 8, 9, 12, 13, 15, 17, 18, 19 and women 1, 2, 5, 12, 16, 17, 18,
  19 (`SKIN_LIKE_CLOTH`). There the cloth is kept whole, so a white shirt or a yellow robe is never taken for skin.
- **Growing.** An unmarked pixel beside the skin, or in a hole of it, that is nearer the skin than the cloth and
  within 0.10 of the skin (0.07 in a hole) is skin; a soft (part-clear) edge pixel needs only to be within 1.3
  times. Up to 12 rounds.
- **Light specks.** An unmarked pixel at least as light as the skin's middle, with 6 or more of its 8 neighbors
  skin, is skin.
- **Islands** (not for the skin-like-cloth outfits). An unmarked patch whose every pixel has the skin's own colors
  (within 0.04) and is nearer the skin than the cloth, touching the background or within 6 pixels of the marked
  skin, is skin.
- **Twins.** Woman 5 is woman 4's sprite in a yellow-pink kimono (the descriptions). Where woman 4 (swept first)
  has no skin is woman 5's cloth; woman 4's skin is woman 5's skin where it passes the skin-against-cloth test.
- **By hand** (`HAND`). The owner's items the rules cannot reach: (sheet, row, frame) and a seed pixel; the region
  of the skin's hue and chroma joined to the seed, nearer the skin than the cloth, is added. Used for woman 2's
  hands below her white sleeves and man 19's raised hands, both in the actions row.

Never added: dark pixels (outlines, black bands, tattoo lines, markings), odd hues (blue, green, purple), and
anything not touching the skin unless it is an island or a hand item.

## How it was checked

Every FIX item was looked at by eye at 6x: the game art (added pixels boxed) beside Ebony before and Ebony after.
Then every VV1 outfit, women and men, was looked at the same way (all walk sheets and the actions row), the
skin-like-cloth outfits most closely (man 0's white shirt, man 19's robe, women 17-19's white necklaces and tops).
Owner-facing before/after pictures, one per outfit, are named "female body 2.png" and so on.

## The audit

`python scripts/skin_marks_audit.py --images <same folder>` counts, per game and sheet, one frame at a time: part
shares; light pixels left out inside the skin (6 or more of 8 neighbors marked, at least as light as the skin's
middle); near-white pixels left out the same way; eye whites, brows (dark), lips and odd hues (blue, green,
purple) toned, inside the mark and on its outline apart. After this branch, on every VV1-VV5 body, action,
carrying and BigBodies sheet: part shares 0; light left out 0 to 6 per sheet (pixels that touch the background
on one side); dark toned inside 0 to 27 (one or two pixels a frame: folds at an ankle band or between the legs,
which the toner shades dark); odd hue toned inside 0 to 20 (one or two pixels a frame: yellow-green shine at hue
110-125 on lit arms and legs, or a sliver of dark cloth seen between the legs, as VV5 man 7's teal skirt). Near-white left out is
jewelry (shell necklaces, beads), white cloth and teeth. On the outline, dark and odd-hue pixels are the sprite's
outline and the blend of skin and cloth; they keep their shading. The heads are counted in
`head-features-out.md`.

## Left as it is

- **Woman 3, actions row, bending frame 3:** one very light pixel on the shoulder is marked skin already. It is the
  art's own shine (the lightest skin of the row), and the tone keeps a little of the shine. Changing that is a
  change to how the tones shade, not to the marks.
