# Skin marks for the VV1 old heads (Grey Hair at 55)

## What the owner said (2026-12-04, verbatim)

- "Oh do my vv1 old heads mod too"
- "Theyre just recolors of the young heads except these male heads:
  16: thin strip of hair in middle of head and fu manchu mustache
  19 has a long beard"

## Where they come from

Grey Hair at 55 (`native/vv1_grey_hair`) ships two sheets of its own: `assets/vv1_grey_hair/vvfp_grey_male_heads.png`
and `vvfp_grey_female_heads.png`. Both are 280x1300, 7 frames by 20 rows, laid out exactly like the game's
`male_heads.png` and `female_heads.png`. Skin Tones already tones them in the game: `sheets_of(1)` in
`src/vv_skin_tone_art.py` lists them, and "VVFP Skin Tones.dll" draws their toned copy for a gray villager. Until
now they had no marks, so their skin came from the toner's color mask (`mask_for`). The marks are now in
`assets/skin_tones/owner_edits/vv1/vvfp_grey_<sex>_heads/` (`mask.png` and `skin_01`..`skin_10`), where the
toner picks them up without any code change.

## How the marks are made

    python scripts/skin_grey_heads.py --images <folder with "Virtual Villagers - A New Home/Images"> --write

It needs the game's young head sheets, because the old sheets are compared against them, pixel for pixel.

1. Start from the young head's skin, same row and frame. That is the VV1 young head marks in
   `owner_edits/vv1/<sex>_heads`, after the head sweep and the eye-white fix of PR #920 (`--young` picks the
   marks folder).
2. Keep a young skin pixel only where the old sheet kept its color, within 0.04 in OKLab. The recolor never
   touches skin, so this drops the hair (now gray), the brows, man 16's strip and Fu Manchu mustache, and man
   19's beard.
3. A young skin pixel the recolor shaded but left skin-colored (chroma at least 0.05, hue 20 to 110 degrees)
   stays skin. These are the soft edges beside the new strip, mustache and beard.
4. Never skin:
   - an eye white (the same test as the head sweep);
   - a gray pixel (chroma under 0.02, L between 0.45 and 0.90).
5. Every skin pixel is whole skin in every tone.

## Checks

`tests/test_skin_grey_heads.py` checks three things:
- A made-up head: the gray hair, a new beard and the eye whites are left out, and the face is kept.
- In the shipped marks, every tone is whole skin, with nothing outside the mask.
- No eye white is marked, and men 16 and 19 have no gray hair pixel marked.

Rows changed: all 20 rows of both sheets (there were no marks before).

Left as they are: man 0's art keeps a few orange pixels at the edge of his gray brows. Brows are never skin, so
they stay untoned.
