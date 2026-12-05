# VV4/VV5 heads: whole skin, and no eye white toned

## What the owner said (2026-12-04, verbatim)

- "Heads still ahve lots of bright pixels. Both male and esp Female"
- Eye whites are never toned (relayed rule).

## What was checked and changed

On the VV1-VV3 heads the bright specks came mostly from part shares. Some head pixels were marked as skin, but
their tone layer's alpha was below the sprite's own, as low as 16 of 255, so the light stock color showed through
(PR #920, `docs/skin-tones/head-sweep.md`).

- **Part shares:** the VV4/VV5 head sheets (`female_heads00/10`, `male_heads00/10` and `BigHeads00/10`) have
  none. Every marked pixel was already whole skin in every tone, so there was nothing to change.
- **Eye whites:** these were toned on every one of these sheets. The slightly off-white edge and corner pixels of
  the whites were marked as skin, which made the eyes look smaller in dark tones. 17,435 pixels in all came out:
  - VV4: female 853 + 964, male 884 + 1,047, BigHeads 2,594 + 2,538.
  - VV5: female 771 + 850, male 831 + 832, BigHeads 2,659 + 2,612.

An eye white is a near-white pixel (OKLab L at least 0.80, chroma under 0.05) touching a pupil or an iris, plus
the near-white touching those.
- A pupil is a dark patch (L under 0.45) of at most 16 pixels, or 64 on the 80x100 BigHeads.
- An iris is a blue, green or purple pixel with chroma at least 0.05.
- A highlight away from the eyes is still skin.

Nothing is added to any mask. Every tone layer stays whole skin on the mask.

## Run it

    python scripts/skin_vv45_heads_full.py --images <folder with the games' "Virtual Villagers - <title>" folders> --write

Then re-pin the manifest (the script does this), keeping its CRLF line endings.

## Checks

`tests/test_skin_vv45_heads_full.py` checks three things:
- Every tone follows the mask whole.
- The eye-white test finds an eye white and leaves a highlight alone.
- `NoEyeWhiteIsToned` (it needs the games' art in `research/game-images`, so it skips on CI) fails if any VV4/VV5
  head mark has an eye white.
