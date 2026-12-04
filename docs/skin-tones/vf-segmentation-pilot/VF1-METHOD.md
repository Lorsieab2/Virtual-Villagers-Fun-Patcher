# VF skin segmentation pilot, 2026-12-03: method

The same file is in the VF1 and VF2 pilot folders. The numbers are in each game's `PILOT REPORT.txt`.

## What was read, and what was not

- **Read:** the game art and the current mask in `layers\<sheet>\` ("Game art (locked).png" and "Skin mask.png").
- **Not read:** the .xcf files. No GIMP was used, as the owner directed.
- **No owner paint:**
  - VF has no exported owner paint: there is no `edited\<sheet>.npz` and no `kept_mask.png` anywhere in the workbench.
  - So nothing could be scored against the owner's own cut. Accuracy was measured by a stratified visual audit instead (below).
- **What "current" means:**
  - "Current" means `layers\<sheet>\Skin mask.png`, the 11-26 colour-rule mask.
  - The .xcf colour layers may differ from it: the 11-28 orange cut, and any owner paint since.
- **Material info in the game files:** searched first (Directive 3). Neither game has any:
  - `C:\vf1\v17-suite-vanilla` (543 files) and `C:\vf2w\b202-release\work\vanilla_runtime_payload` (1,835 files) hold no masks, palettes, colourisation maps or alternate skins for the people.
  - The character sheets are baked PNGs.
  - The `.fmap` files are furniture footprints, and the `LightSourceMask*.png` files are light glows.
  - VF has only heads00/10, bodies00, actions00, sit00, bigheads00/10 and highrez_bodies_final2. There are no bodies01-12 as in VV.

## Step 0: measure the anatomy idea before building on it

`scripts\measure_invariance.py` measures the anatomy idea; results are in `00 measure_invariance.txt`.

- **Bodies.** The same pose across 50 outfits has the same silhouette (median IoU 0.93 to 1.00).
  - 55-62% of skin pixels have exactly the same RGB as the most common skin colour at that spot.
  - Only 8.5-11.6% of non-skin pixels do.
  - So exposed anatomy repeats, and clothing does not. The idea holds for bodies.
- **Heads.** Silhouette IoU is 0.73-0.87, and only 30-33% of face pixels repeat.
  - The rows are DIFFERENT faces.
  - The sheet also repeats hairstyles in several colours, so blond hair recurs across rows.
  - The idea is weak for heads.

## Methods tried, and why each failed (rule 18)

| Version | What it did | Result | Why |
|---|---|---|---|
| A, v1-v2 (bodies) | Cross-outfit anchors (2+ other outfits show the same colour, OKLab < 0.015, at that spot of that pose), seeded growing inside the pose envelope, a per-spot reference-colour check | REJECTED | The audit found 17% of skin missed (current: 9%). Skin beside clothing gets outfit-specific baked shading, so it never repeats: necklines, rims and a midriff shown by one outfit. VF1 is worse (only about 55% of skin kept): VF1 renders repeat less exactly. |
| Heads v1 | Exact recurrence on heads | REJECTED | Blond hair recurs across rows, so whole blond heads became "skin" (row 44). |
| Heads v2 | Per-spot face colour consensus | REJECTED | Faces differ between rows, so foreheads and cheeks were missed. |
| Heads v3 | Face core plus the person's own palette | REJECTED | In back views the "core" is hair, so the palette became blond and hair was painted. |
| Heads v4 | Colour mask inside the face envelope; outside it, uncertain | REJECTED | The audit found 88-100% of the flagged pixels were real high foreheads and bald scalps. Hairlines differ by row. |
| Scalp "smoothness" | Tested before use (`00 measure_scalp.txt`) | NOT USED | It does not separate scalp from hair: the bald rows score 0.10 lightness spread, more than many hair pieces at 0.05-0.07. |

## The pilot method (v5b bodies, v4b heads): colour evidence AND anatomy, never colour alone

**Bodies** (`*_bodies00`, `*_actions00`, `*_sit00`, `highrez_bodies_final2`, and the VF2 Holiday sheets):

1. **Anchors.** A pixel is an anchor where 2 or more OTHER outfit rows show the same colour (OKLab < 0.015) at the same spot of the same pose, and the colour is skin-like (hue 30-112, chroma 0.02-0.17, L 0.30-0.995).
   - Only other rows vote, so nothing is learned from the outfit being decided.
   - The material range is a prior and was never widened.
2. **Colour pieces need anatomy.** A connected piece of the colour mask with at least one anchor is skin; its rims and feet come with it. A piece with NO anchor is UNCERTAIN, left unchanged and flagged. That covers a dress print, a beige sash, or a midriff only one outfit shows.
3. **Anatomy additions must join skin.** An anchor the colour mask missed is added only if its piece joins confirmed skin. Otherwise it is uncertain: several outfits SHARE khaki trousers and socks.
4. **Holiday sheets (held out).** The anchors come from the matching pose of the game's own sheets:
   - frames 0-31 from bodies00, 32-46 from actions00, 47-55 from sit00;
   - the portrait from the women's column of highrez_bodies_final2.
   - No Holiday pixel helps decide a Holiday pixel.

**Heads** (`*_heads00/10`, `bigheads00/10`; each age is segmented on its own):

- The face envelope is the spots where 25% or more of the OTHER rows have skin.
- Skin is the colour mask inside the envelope, plus colour pieces that JOIN the face skin (forehead, scalp, ear).
- Colour pieces that do not touch the face are uncertain.
- Skin-like pixels next to skin that the colour rule left out are flagged, not added.
- Result: on heads the pilot mask is almost exactly the current mask. **Anatomy only flags; it adds and removes nothing.**

**Four classes** (`four classes (native).png`): definite skin, definite non-skin, mixed boundary, and uncertain.
- Mixed boundary is a skin pixel with part alpha, or beside non-skin. It takes the tone at its alpha share.
- Uncertain pixels are NEVER recoloured. Every `diff check.txt` proves 0 of them changed.

**Young and old heads** (`scripts\age_pairs.py`, `age pairs <game>.txt`, `age pairs\`):
- Each pair is classified first: same geometry with a hair colour change, local age changes, altered hair, altered face, or a mix.
- Transitions are listed as candidates only: hair to skin, skin to hair, hair to transparent, changed skin, recoloured hair.
- Old heads are segmented on their own sheet, never copied from the young mask.

## Owner rule 2026-12-03: eye whites beside a pupil are protected

- Every head and portrait sheet is covered (`scripts\eyes.py`, run inside `segment.py`): heads00/10, bigheads00/10, highrez_bodies_final2 and the Holiday portraits.
- **Iris or pupil:** a pixel that is dark (L < 0.50) or coloured off the skin hue range, and is not hair.
- **Eye white:**
  - light (L > 0.72) and low chroma (C < 0.045);
  - within 2 px of an iris, grown only through light, low-chroma pixels and at most 5 px from the iris;
  - pieces are 3 px up to 2% of a cell.
- Eye whites become the red protected class (facial detail). They are never skin, and they never change.
- **Edge pixels:** a skin pixel touching an eye white takes the tone only at its skin share.
  - The share is where its chroma sits between the eye white and the nearby skin.
  - It is stored as `_share.npy`.
- `diff check.txt` reports "protected eye whites changed 0 (must be 0)".
- Nothing is widened: the rule only removes pixels from skin, or scales their recolour down.

## Validation (mask and recolour separately)

- **Containment (rule 15):** per look, dimensions and alpha are identical, nothing changes outside the mask, and no uncertain pixel changes. See `diff check.txt` and the diff maps.
- **Mask accuracy:**
  - `scripts\audit.py` splits each audited sheet into disjoint strata: A both masks skin; B new only; C/C2 current only; D neither but new-uncertain; E neither but skin-coloured (hard negatives).
  - It draws 8 random pixels per stratum, which were judged by eye at 9x with context: S skin, C clothing, H hair, F facial detail, ? cannot tell.
  - From those come the estimated clothes, hair and facial-detail painted and the skin missed, as % of opaque pixels with a 95% interval. VV's denominators are given too: wrong % of painted, missed % of skin.
  - The intervals are WIDE (8 samples a stratum). The sharpest part is the disagreement strata B and C2, where the two masks differ and the audit says which is right.
  - The judging is the pilot's, not the owner's.
- **Recolour accuracy:**
  - Between neighbouring skin pixels whose lightness differs (> 0.01 OKLab): the share whose order flips, and the share flattened (< 0.002).
  - The recoloured skin's chroma, hue and lightness spread.
- **Look:** Replace (the approved recolour: VV shade(), sheen, Ebony LIT_KEEP 0.85), in S10 Ebony and S2 Fair. Filter A (tint) was shown on 2026-12-03, and the owner chose Replace.

## Reproduce

Run `sh scripts\run_pilot.sh VF1` (or `VF2`). It waits for `C:\vf2w\heavy.lock`. It is read only: no .xcf, no GIMP, no game files.

The audits: `python scripts\audit.py make <bench> <pilot> <sheet> --seed 7`, judge the picture into `audit <sheet> - labels.json`, then `audit.py score`.
