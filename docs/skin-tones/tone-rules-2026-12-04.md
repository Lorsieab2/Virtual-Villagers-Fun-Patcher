# Skin Tones: the tone rules as the owner set them on 2026-12-03/04

This records the owner's rules for which tone a villager gets, word for word, and how the code does each one,
so the work can be redone without asking again. The code is `src/vv_skin_tones.py` (Python) and
`native/vvfp_skin_tones/skin_tone_rules.h` (the DLL); `tests/test_skin_tones.py` holds the two together.

## The owner's words

- "here's how inheritance should work for skin tones= describe vv5 head inheritance first" -- then, after the
  description: "ok perfect i like the inheritance rule fr skin tones"
- "Game default's skin tone is considered a tone, sort it by color within the skin tone scale. it can be inherited
  by villagers too."
- "game's own skin tone should be renamed to Base Game Tone or something like that. Default/Base Game is my
  suggestion"
- "when new villagers are selected or arrive like from events, villager selection in vv4/5 etc, they get a random
  skin tone"
- "oh and i want a toggle in the skin tones patches: random inheritance = instead of following the head rules
  inheritance, vlillagers get randonly assigned a random skin tone when born, including games own"
- "that random inheritance should also have a slider attached to it: chance of random skin tone (20% = default for
  owners defaults) and random inheritance on for owners defaults too"
- "hmmmmm.... i'm thinking, maybe for owners defaults the chance of random skin tone inheritance is..... 100!" /
  "for every single game even vv and vf"
- "hmmm... i change my mind. my preferred skin tone is the game's own, with random skin tone inheritance and 100%
  random chance in owners defaults." / "all games vv vf"
- "for the default skin tone option: use the heads inheritance method. players set whatever their preferred skin
  tone is (should not be specified)"
- "Please put in red at the beginning of the patch description "IMPORTANT: Before patching, please check Settings
  beside this patch's name to configure how skin tones work in-game.""
- "i think default should be skin tone 1, then porcelain etc."
- Porcelain: "i'm thinkin porcelain looks too pink." then, with a picture of the earlier Porcelain #fbe3d7: "mske
  porcelain more like this but the shading can stay pink"

## What the code does

| Rule | How |
|---|---|
| Eleven tones | The ten tones plus Default/Base Game (the game's own art, kept as 15). |
| The scale | Default/Base Game is FIRST in every game, then Porcelain, Fair and the rest light to dark (the owner's later word, replacing the first plan of placing it by its measured color). `scale(game)` / `vvfp_skin_tone_at`. |
| Head rule | Unchanged from the games' head roll, now on the RANK (place on the scale): 95 in 100 the parents' average rank, give or take one; 5 in 100 any of the eleven; twins and triplets copy the first unless the Twins and triplets sliders say otherwise (below); a parent not known counts as the other parent. |
| Random people | Founders, arrivals, event and cheat villagers, VV4/VV5 villager selection: any of the eleven, or the Preferred tone 4 in 5 (the rest one of the other ten). |
| Preferred skin tone | No preference, Default/Base Game, or any tone. File `VVFP Skin Tones.txt`: `0`, `1`..`10` or `15`. |
| Random inheritance | A tick and a "Chance of random skin tone" slider (1-100%) in the Skin Tones Settings window. File `VVFP Skin Tones Random Inheritance.txt`: the chance, `0` when off. A baby rolled at the conception gets any of the eleven with that chance, else the head rule. |
| Twins and triplets (2026-12-08) | Three sliders in the same window, 0-100 in steps of 5: Same tone, Each inherits from the parents, Each random (the owner: "twins and triplets can get either the same skin tone, inherit from parents or random skin tone!!! (PUT A SETTING IN SKIN TONE SETTINGS!!!!!!!!) FOR OWNERS DEFAULTS  EQUAL CHANCE OF ALL 3 OUTCOMES", then "OH AND PUT A SLIDER SO WE CAN ADJUST THE CHANCE OF EACH OUTCOME!!!!! 0-100"). Each multiple birth rolls ONE outcome for all its extra babies, chance = slider / sum of the three (shown live beside the sliders); all three 0: Same tone (a note under the sliders says so). The first baby is never changed. File `VVFP Skin Tones Twins.txt`: `<same> <inherit> <random>`. The Birth record says `Twins and triplets skin tone: <outcome>` under the baby's `Skin tone:` line. `native/vvfp_skin_tones/skin_tone_twins.h`, `twins_outcome` in `src/vv_skin_tones.py`. |
| Players' defaults | Preferred = No preference; Random inheritance off (babies by the head rule); Twins and triplets 100 / 0 / 0 (twins and triplets match, as before). |
| Owner's Defaults | Preferred = No preference; Random inheritance on at 50%: half the babies get any of the eleven tones, half follow the head rule (the owner, 2026-12-04, first 100%: "for owners defaults i want my entire village to roughly be equal across all skin tones including default"; then: "maybe for owners defaults there should be a 50:50 random:head inheritance chance."; confirmed 2026-12-06: "no preference, 50% random", which replaces the earlier "my preferred skin tone is the game's own ... 100% random" above); Twins and triplets 100 / 100 / 100, an equal chance of each outcome (the owner, 2026-12-08). All VV and VF games. |
| Lists | Change Appearance and Change Appearance for All list the eleven tones in scale order: Default/Base Game first. |
| Porcelain | Lit skin #fbe3d7; its shadows take the hue and chroma of #f2cfcf, more the deeper the shadow (`SHADOW_TINT` in `src/vv_skin_tone_art.py`). |
| Red IMPORTANT line | The patch description starts with a **bold** "IMPORTANT: ..." segment; the patcher shows a bold segment that starts "IMPORTANT:" in red (`IMPORTANT_PREFIX`, `IMPORTANT_COLOR`). The data stays plain Markdown bold. |
