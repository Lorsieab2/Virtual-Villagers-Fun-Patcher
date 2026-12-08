# Skin Tones: the full workflow (as done on 2026-12-03), so it can be repeated

This folder holds everything needed to redo the skin-tone work for all 5 Virtual Villagers games and both
Virtual Families games without asking the owner again.

| File | What it is |
|---|---|
| `outfit-and-head-descriptions.md` | **The owner's descriptions of every outfit and head, word for word** (VV1-VV5, VF1, VF2; ~560 VV entries plus the VF unclear ones and VF rules). The authority for what is skin. |
| `owner-directives/owner-directive-2026-12-03.md` | The owner's three skin directives of 2026-12-03 (mask first from anatomy, never colour alone; diagnostics; pilot; review set), word for word as saved. |
| `vf-segmentation-pilot/` | The VF segmentation pilot of 2026-12-03: METHOD (what was tried, what failed and why, the method that works) and the PILOT REPORT numbers, for VF1 and VF2. |
| `workbench-README.txt`, `how-to-mark-skin-in-GIMP.txt` | How the GIMP workbench files are laid out and how the owner marks skin by hand. |
| `fixing-masks-from-descriptions.md` | (added with the mask PRs) How the descriptions are turned into the fixed masks, step by step, with the commands. |
| `head-sweep.md` | The VV1-VV3 head sweep of 2026-12-04 (no light pixels left in a face; whole skin in every tone; VV1 man 7's tan bands), with `scripts/skin_head_sweep.py`. |
| `grey-heads.md` | The skin marks of the VV1 old heads (Grey Hair at 55), made from the young heads' marks by `scripts/skin_grey_heads.py` (2026-12-04). |
| `vv45-heads-full-skin.md` | The VV4/VV5 heads of 2026-12-04: whole skin in every tone, and eye whites never toned (`scripts/skin_vv45_heads_full.py`). |
| `body-sweep.md` | The owner's VV1 outfit review of 2026-12-04 and how `scripts/skin_body_sweep.py` puts the left-out body skin in and makes every VV1-VV5 body mark whole skin. |
| `release-gate-2026-12-05.md` | The v1.35.103 release gate ("Check all the heads and bodies for the release"): the numbers, the cells fixed by `scripts/skin_release_gate.py`, the eye fix of 2026-12-07 (`scripts/skin_gate_eyes_2026_12_07.py`: whole eyes, brown irises included, out of every head mark) and its lips, brows and face paint fix (`scripts/skin_gate_lips_brows_2026_12_07.py`), and what is left to the owner. |
| `owner-answers-2026-12-06.md` | The owner's answers on the gate's list (VV5 man 18's medallion, VV1/VV2 man 3, VV4 man 28, VV2 woman 20 and man 23), put in by `scripts/skin_owner_answers_2026_12_06.py`, and the hairline rule for every head (`scripts/skin_hairline_sweep.py`). |
| `../../scripts/skin_tones/describe_sheets.py` | Makes the numbered pictures used for describing, and matches sprites between games. |

Game art is never in the repository. Every script takes the game's own `Images` folder as an argument.
Paths of the owner's PC that appear inside the verbatim documents (Downloads, OneDrive, `C:\vf1`, ...) record where
things were on the day; nothing here depends on them.

## The owner's rules for this work (word for word, 2026-12-03)

- "just show me all the outfits at once, then all the male heads, then all female ones, numbered!!! per game"
- "some are the same as vv1. send only the ones which you're questionng about"
- "oh and use the young heads as a base for the old ones. the old ones are just the young ones with balding and other alterations"
- "blegh. you can see what they are right and describe them yourself. run each by me and i;ll confirm if your descriptions right."
- "bleh one gender at a time outfits first"
- "which ones are you struggling fr in virtual families? please tell me they're fairly obvious"
- "oh and by the way: the baby carrying sprite has blue eyes, gray lips and white swaddling clothes"
- "no one in virtual families is bare chested."
- "just ask which ones youre unsure about" (VF2)
- "make sure to preserve eye whites next to the pupils" (VV and VF)
- "document everything on github from today so the skin tone work is 100% replicable in the future" / "put the
  descriptions and workflow verbatim" / "anything that's hard to replicate needs to have its workflow and
  specifications documented on github immediately"

## Sheet layout (what a "row" is)

- **VV outfits:** one outfit = one row number across `<sex>_bodies0X` and `<sex>_actions0X` (and the other body
  sheets of that block), where X is a block of 10 rows (cell 40 x 65). Outfit N = block N // 10, row N % 10.
  VV1 has 20 outfits per sex, VV2-VV5 have 30.
- **VV heads:** young heads `<sex>_heads` (VV1-VV3) or `<sex>_heads00` (VV4-VV5); old heads `<sex>_heads_old` or
  `<sex>_heads10`. Head N on the old sheet is the young head N plus balding and other ageing (owner rule).
- **VF:** 50 rows a sheet. bodies00 32 columns, heads00/10 12, bigheads 6, sit00 9, actions 15; the carried baby is
  cell 3 of carrying.png. VF2 has its own art throughout (no sprite is shared with VF1) and Holiday sheets.

## Step by step

1. **Numbered pictures, per game.**
   VV: `python scripts/skin_tones/describe_sheets.py overview --game VV1 --images "<VV1>/Images" --out <folder>`
   VF: `python scripts/skin_tones/describe_sheets.py vf-overview --game VF1 --images "<VF1>/Images" --out <folder>`
2. **Skip what is already described.** For each later game, match against the earlier ones and describe only the
   new rows:
   `python scripts/skin_tones/describe_sheets.py match --game VV3 --images "<VV3>/Images" --earlier VV1="<VV1>/Images" VV2="<VV2>/Images" --out <folder>`
   (shift up to 3 px, colour tolerance 40, >= 0.97 = same sprite; a strict exact match finds almost nothing,
   because the games re-export the same art with tiny differences). VF2 against VF1: `vf-match`.
   The matches found are recorded at the top of each game's section in the descriptions file (for example
   "VV5 outfits match VV4 for men 2, 6, 9-11, ...").
3. **Describe, one gender at a time, outfits first.** Claude writes a plain-word description of every new row
   (colours, garment, sleeves/legs, shoes, accessories, hair, eyes, glasses, face paint) and the owner confirms or
   corrects it. For Virtual Families, the owner asked only about the unclear rows. Every answer goes into
   `outfit-and-head-descriptions.md` the moment it is given.
4. **Turn the descriptions into masks** (see `fixing-masks-from-descriptions.md`): each description becomes region
   rules (shirtless = torso skin; long sleeves = arms cloth, hands skin; skirt or shorts = legs below the hem skin;
   bald = scalp skin; armbands, anklets, necklaces, earrings, tattoos, face paint = keep their colour; no shoes =
   feet skin; VF: no torso is ever skin), applied to the current mask with anatomy evidence (owner directive), on
   every sheet that shares the row, and to the old heads through the young head. Undecidable pixels are left
   unchanged and listed for the owner. Eye whites are never skin.
5. **Check before shipping:** sizes, cells and alpha unchanged; diff maps (nothing outside skin and boundary
   changes); look at every sheet, especially women's outfits and faces looking up; before/after previews in a light,
   a middle and the darkest tone.
6. **Ship:** the fixed masks become `assets/skin_tones/owner_edits/<game>/<sheet>/mask.png` and `skin_01.png` ..
   `skin_10.png` (+ `manifest.json`) through the scripts committed with the mask PR; then the release
   (full `--release` suite and the hard-check script, titled "(PREVIEW)").
