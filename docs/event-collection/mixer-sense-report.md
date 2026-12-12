# Mixer island events: the sense check (scripts/mixer_sense_check.py)

The owner, 2026-12-11: "just make the combos make sense". Every Living Event Engine variant is made under the rules (src/vv_living_sense.py, data/living_events/sense_rules.json) and checked again before a pack is written; the static events' mixer versions follow R5 and R6. Generated; do not edit.

Kept: already sensible. Repaired: a cast, button, ending, frame or reorder changed to fit. Dropped: nothing sensible left (the premise or the static event's versions are not drawn).

| Game | LE premises kept | repaired | dropped | LE variants | Static events kept | repaired | dropped |
|---|---|---|---|---|---|---|---|
| VV1 | 60 | 59 | 0 | 1181 | 2248 | 2087 | 0 |
| VV2 | 60 | 59 | 0 | 1181 | 2227 | 2089 | 0 |
| VV3 | 60 | 59 | 0 | 1190 | 2241 | 2095 | 0 |
| VV4 | 60 | 59 | 0 | 1181 | 2248 | 2106 | 0 |
| VV5 | 60 | 60 | 0 | 1191 | 2286 | 2119 | 0 |

Elder deaths (one button of a variant at most, a villager of 55 or older, a support or give-them-space button): `living_le_art_03`, `living_le_art_09`, `living_le_emo_10`, `living_le_res_05`, `living_le_res_09`.

## The owner's MIX examples

| Premise | MIX | What changed |
|---|---|---|
| `le_ani_08` | repaired | cast nature_practitioner / council_member -> gardener / council_member; button le_cs_ani_a ending le_arc_good_08 -> le_arc_good_10; button le_cs_ani_a ending le_arc_mixed_05 -> le_arc_mixed_06; button le_cs_ani_c ending le_arc_good_04 -> le_arc_good_05; button le_cs_ani_d ending le_arc_good_07 -> le_arc_good_02; button le_cs_ani_d ending le_arc_mixed_08 -> le_arc_bad_05 |
| `le_ani_09` | repaired | cast fisher / weaver -> adult_villager / relative; button le_cs_ani_a ending le_arc_mixed_03 -> le_arc_bad_04; button le_cs_ani_c ending le_arc_good_08 -> le_arc_good_10; button le_cs_ani_c ending le_arc_bad_05 -> le_arc_bad_08 |
| `le_art_01` | repaired | cast visiting_isolan / master_scientist -> master_scientist / weaver; button le_cs_art_per_b ending le_arc_good_05 -> le_arc_good_10; button le_cs_art_per_c ending le_arc_good_08 -> le_arc_good_05; button le_cs_art_per_c ending le_arc_bad_05 -> le_arc_bad_06 |
| `le_art_02` | repaired | cast confident_novice / child -> weaver / council_member; button le_cs_art_per_b ending le_arc_good_04 -> le_arc_good_10; button le_cs_art_per_b ending le_arc_mixed_02 -> le_arc_bad_06; button le_cs_art_per_c ending le_arc_good_07 -> le_arc_good_05; button le_cs_art_per_c ending le_arc_bad_03 left out (its alternative le_arc_bad_09 kept); button le_cs_art_per_d ending le_arc_bad_04 -> le_arc_mixed_10 |
| `le_art_05` | repaired | cast nature_practitioner / council_member -> master_scientist / apprentice; button le_cs_art_per_a ending le_arc_good_08 -> le_arc_good_04; button le_cs_art_per_a ending le_arc_mixed_05 -> le_arc_mixed_03; button le_cs_art_per_d ending le_arc_good_07 -> le_arc_good_04; button le_cs_art_per_d ending le_arc_mixed_08 -> le_arc_mixed_10 |
| `le_art_08` | repaired | cast spiritual_elder / master_parent -> shy_craftsperson / adult_villager; button le_cs_art_per_a ending le_arc_good_05 -> le_arc_good_10; button le_cs_art_per_a ending le_arc_bad_09 -> le_arc_mixed_06; button le_cs_art_per_b ending le_arc_good_08 -> le_arc_good_07; button le_cs_art_per_b ending le_arc_mixed_10 -> le_arc_bad_09; button le_cs_art_per_d ending le_arc_good_04 -> le_arc_good_03; button le_cs_art_per_d ending le_arc_bad_02 -> le_arc_mixed_04 |
| `le_art_10` | repaired | cast master_healer / shy_craftsperson -> rookie / master_builder; button le_cs_art_per_a ending le_arc_good_07 -> le_arc_good_04; button le_cs_art_per_b ending le_arc_good_10 -> le_arc_good_04; button le_cs_art_per_c ending le_arc_bad_05 -> le_arc_bad_06 |
| `le_bel_01` | repaired | cast shy_craftsperson / confident_novice -> adult_villager / skeptical_observer; button le_cs_bel_a ending le_arc_good_08 -> le_arc_good_09; button le_cs_bel_a ending le_arc_bad_05 -> le_arc_mixed_09; button le_cs_bel_b ending le_arc_bad_06 -> le_arc_bad_04; button le_cs_bel_c ending le_arc_good_04 -> le_arc_good_09; button le_cs_bel_c ending le_arc_mixed_07 -> le_arc_bad_07; button le_cs_bel_d ending le_arc_good_07 -> le_arc_good_09; button le_cs_bel_d ending le_arc_bad_08 -> le_arc_mixed_01 |
| `le_bel_02` | repaired | cast caretaker / master_fisher -> child / spiritual_elder; button le_cs_bel_a ending le_arc_good_04 -> le_arc_good_09; button le_cs_bel_a ending le_arc_mixed_07 -> le_arc_mixed_09; button le_cs_bel_b ending le_arc_bad_08 -> le_arc_bad_04; button le_cs_bel_c ending le_arc_good_10 -> le_arc_good_09; button le_cs_bel_c ending le_arc_bad_09 -> le_arc_bad_01; button le_cs_bel_d ending le_arc_mixed_10 -> le_arc_mixed_01 |
| `le_bel_07` | repaired | cast musician / storyteller -> spiritual_elder / skeptical_observer; button le_cs_bel_a ending le_arc_good_10 -> le_arc_good_09; button le_cs_bel_b ending le_arc_mixed_10 -> le_arc_mixed_09; button le_cs_bel_c ending le_arc_good_06 -> le_arc_good_09; button le_cs_bel_d ending le_arc_bad_02 -> le_arc_bad_04 |
| `le_bel_08` | repaired | cast chief / master_builder -> spiritual_elder / adult_villager; button le_cs_bel_b ending le_arc_good_04 -> le_arc_good_09; button le_cs_bel_b ending le_arc_bad_02 -> le_arc_mixed_04; button le_cs_bel_c ending le_arc_good_07 -> le_arc_good_06; button le_cs_bel_c ending le_arc_bad_03 -> le_arc_bad_09; button le_cs_bel_d ending le_arc_good_10 -> le_arc_good_03 |
| `le_bel_09` | repaired | cast rookie / nature_practitioner -> skeptical_observer / spiritual_elder; first personality le_pers_skeptical -> pool; button le_cs_bel_a ending le_arc_good_07 -> le_arc_good_09; button le_cs_bel_a ending le_arc_mixed_03 -> le_arc_mixed_06; button le_cs_bel_b ending le_arc_good_10 -> le_arc_good_03; button le_cs_bel_c ending le_arc_bad_05 -> le_arc_mixed_09; button le_cs_bel_d ending le_arc_good_06 -> le_arc_good_01; button le_cs_bel_d ending le_arc_mixed_06 -> le_arc_mixed_01 |
| `le_cel_02` | repaired | cast council_member / gardener -> adult_villager / apprentice; button le_cs_cel_odd_a ending le_arc_good_04 -> le_arc_good_08; button le_cs_cel_odd_b ending le_arc_good_07 -> le_arc_good_10; button le_cs_cel_odd_b ending le_arc_bad_08 -> le_arc_mixed_08; button le_cs_cel_odd_c ending le_arc_mixed_09 -> le_arc_bad_03 |
| `le_cel_03` | repaired | cast spiritual_elder / master_parent -> adult_villager / adult_villager; button le_cs_cel_odd_a ending le_arc_good_05 -> le_arc_good_08; button le_cs_cel_odd_a ending le_arc_bad_09 -> le_arc_mixed_08; button le_cs_cel_odd_b ending le_arc_mixed_10 -> le_arc_bad_10; button le_cs_cel_odd_d ending le_arc_good_04 -> le_arc_good_10; button le_cs_cel_odd_d ending le_arc_bad_02 -> le_arc_bad_04 |
| `le_cel_04` | repaired | cast child / master_healer -> child / relative; button le_cs_cel_odd_a ending le_arc_bad_09 -> le_arc_mixed_08; button le_cs_cel_odd_d ending le_arc_good_09 -> le_arc_good_08; button le_cs_cel_odd_d ending le_arc_bad_02 -> le_arc_bad_04 |
| `le_cel_06` | repaired | cast skeptical_observer / fisher -> cook / apprentice; button le_cs_cel_odd_a ending le_arc_good_05 -> le_arc_good_08; button le_cs_cel_odd_a ending le_arc_mixed_09 -> le_arc_bad_06; button le_cs_cel_odd_d ending le_arc_good_04 -> le_arc_good_10 |
| `le_cel_07` | repaired | cast master_scientist / master_farmer -> adult_villager / teenager; button le_cs_cel_odd_a ending le_arc_bad_05 left out (its alternative le_arc_bad_07 kept); button le_cs_cel_odd_b ending le_arc_bad_06 -> le_arc_mixed_08; button le_cs_cel_odd_c ending le_arc_good_09 -> le_arc_good_08; button le_cs_cel_odd_d ending le_arc_good_02 -> le_arc_good_07; button le_cs_cel_odd_d ending le_arc_bad_08 -> le_arc_bad_10 |
| `le_cel_08` | repaired | cast relative / visiting_isolan -> storyteller / storyteller; button le_cs_cel_odd_a ending le_arc_good_05 -> le_arc_good_09; button le_cs_cel_odd_a ending le_arc_bad_09 -> le_arc_mixed_09; button le_cs_cel_odd_d ending le_arc_good_04 -> le_arc_good_09; button le_cs_cel_odd_d ending le_arc_bad_02 -> le_arc_mixed_10 |
| `le_cel_09` | repaired | cast master_farmer / relative -> spiritual_elder / fisher; button le_cs_cel_odd_b ending le_arc_mixed_02 -> le_arc_mixed_09; button le_cs_cel_odd_d ending le_arc_good_05 -> le_arc_good_08; button le_cs_cel_odd_d ending alternative le_arc_bad_02 left out |
| `le_cel_10` | repaired | cast magic_practitioner / musician -> adult_villager / adult_villager; button le_cs_cel_odd_b ending le_arc_good_04 -> le_arc_good_08; button le_cs_cel_odd_b ending le_arc_bad_02 -> le_arc_mixed_08; button le_cs_cel_odd_c ending le_arc_good_07 -> le_arc_good_10; button le_cs_cel_odd_c ending le_arc_mixed_03 -> le_arc_bad_03; button le_cs_cel_odd_d ending alternative le_arc_bad_02 left out |
| `le_emo_01` | repaired | cast storyteller / friend -> master_builder / apprentice; button le_cs_emo_fam_res_a ending le_arc_bad_03 -> le_arc_mixed_02; button le_cs_emo_fam_res_b ending le_arc_good_10 -> le_arc_good_04; button le_cs_emo_fam_res_b ending le_arc_bad_04 -> le_arc_mixed_01; button le_cs_emo_fam_res_c left out |
| `le_emo_05` | repaired | cast confident_novice / child -> shy_craftsperson / friend; button le_cs_emo_fam_res_b ending le_arc_good_04 -> le_arc_good_07; button le_cs_emo_fam_res_b ending le_arc_mixed_02 -> le_arc_mixed_04; button le_cs_emo_fam_res_c left out; button le_cs_emo_fam_res_d ending le_arc_good_10 -> le_arc_good_06; button le_cs_emo_fam_res_d ending le_arc_bad_04 -> le_arc_mixed_01 |
| `le_emo_07` | repaired | cast weaver / adult_villager -> chief / friend; button le_cs_emo_fam_res_a ending le_arc_mixed_05 -> le_arc_mixed_10; button le_cs_emo_fam_res_c left out; button le_cs_emo_fam_res_d ending le_arc_good_02 -> le_arc_good_07; button le_cs_emo_fam_res_d ending le_arc_mixed_08 -> le_arc_bad_09 |
| `le_emo_08` | repaired | cast friend / magic_practitioner -> adult_villager / spiritual_elder; second personality le_pers_skeptical -> pool; button le_cs_emo_fam_res_a ending le_arc_good_08 -> le_arc_good_09; button le_cs_emo_fam_res_a ending le_arc_bad_05 -> le_arc_mixed_09; button le_cs_emo_fam_res_b ending le_arc_mixed_06 -> le_arc_bad_04; button le_cs_emo_fam_res_c left out; button le_cs_emo_fam_res_d ending le_arc_bad_08 -> le_arc_bad_09 |
| `le_fam_03` | repaired | cast master_fisher / caretaker -> relative / teenager; button le_cs_emo_fam_res_a ending le_arc_good_09 -> le_arc_good_03; button le_cs_emo_fam_res_b ending le_arc_good_02 -> le_arc_good_07; button le_cs_emo_fam_res_b ending le_arc_bad_08 -> le_arc_bad_06; button le_cs_emo_fam_res_c ending le_arc_good_05 -> le_arc_good_01; button le_cs_emo_fam_res_d ending le_arc_good_08 -> le_arc_good_06; button le_cs_emo_fam_res_d ending le_arc_mixed_10 -> le_arc_bad_10 |
| `le_fam_06` | repaired | cast adult_villager / cook -> adult_villager / adult_villager; button le_cs_emo_fam_res_a ending le_arc_bad_05 -> le_arc_bad_04; button le_cs_emo_fam_res_b ending le_arc_mixed_06 -> le_arc_mixed_04; button le_cs_emo_fam_res_c ending le_arc_good_09 -> le_arc_good_01; button le_cs_emo_fam_res_d ending le_arc_good_02 -> le_arc_good_07; button le_cs_emo_fam_res_d ending le_arc_bad_08 -> le_arc_bad_01 |
| `le_fam_10` | repaired | cast rookie / nature_practitioner -> elderly_villager / relative; button le_cs_emo_fam_res_a ending le_arc_mixed_03 -> le_arc_mixed_09; button le_cs_emo_fam_res_c ending le_arc_bad_05 -> le_arc_bad_09; button le_cs_emo_fam_res_d ending le_arc_mixed_06 -> le_arc_bad_07 |
| `le_foo_01` | repaired | cast friend / magic_practitioner -> cook / adult_villager; button le_cs_foo_a ending le_arc_bad_05 left out (its alternative le_arc_bad_07 kept); button le_cs_foo_b ending le_arc_mixed_06 -> le_arc_mixed_08; button le_cs_foo_c ending le_arc_good_04 -> le_arc_good_08; button le_cs_foo_d ending le_arc_good_07 -> le_arc_good_10; button le_cs_foo_d ending le_arc_bad_08 -> le_arc_mixed_08 |
| `le_foo_02` | repaired | cast visiting_isolan / master_scientist -> cook / cook; button le_cs_foo_c ending le_arc_bad_05 -> le_arc_mixed_08 |
| `le_foo_03` | repaired | cast musician / storyteller -> child / relative; button le_cs_foo_a ending le_arc_bad_09 -> le_arc_mixed_08; button le_cs_foo_d ending le_arc_good_09 -> le_arc_good_08; button le_cs_foo_d ending le_arc_bad_02 -> le_arc_mixed_08 |
| `le_foo_06` | repaired | cast elderly_villager / apprentice -> adult_villager / adult_villager; button le_cs_foo_a ending le_arc_good_09 -> le_arc_good_08; button le_cs_foo_c ending le_arc_mixed_09 -> le_arc_mixed_08 |
| `le_foo_07` | repaired | cast adult_villager / skeptical_observer -> adult_villager / friend; button le_cs_foo_b ending le_arc_good_09 -> le_arc_good_08; button le_cs_foo_c ending le_arc_bad_03 left out (its alternative le_arc_bad_09 kept); button le_cs_foo_d ending le_arc_good_05 -> le_arc_good_07 |
| `le_foo_08` | repaired | cast fisher / weaver -> cook / rookie; button le_cs_foo_c ending le_arc_bad_05 -> le_arc_mixed_08; button le_cs_foo_d ending le_arc_mixed_06 -> le_arc_mixed_05 |
| `le_foo_09` | repaired | cast adult_villager / skeptical_observer -> gardener / cook; button le_cs_foo_b ending le_arc_good_09 -> le_arc_good_08; button le_cs_foo_c ending le_arc_bad_03 -> le_arc_mixed_08; button le_cs_foo_d ending le_arc_good_05 -> le_arc_good_10 |
| `le_gov_02` | repaired | cast skeptical_observer / fisher -> master_builder / apprentice; button le_cs_gov_oth_a ending le_arc_good_05 -> le_arc_good_04; button le_cs_gov_oth_a ending le_arc_mixed_09 -> le_arc_bad_10; button le_cs_gov_oth_b ending le_arc_good_08 -> le_arc_good_04 |
| `le_gov_03` | repaired | cast apprentice / elderly_villager -> rookie / council_member; button le_cs_gov_oth_a ending le_arc_good_04 -> le_arc_good_06; button le_cs_gov_oth_b ending le_arc_good_07 -> le_arc_good_03; button le_cs_gov_oth_b ending le_arc_mixed_08 left out (its alternative le_arc_mixed_04 kept); button le_cs_gov_oth_c ending le_arc_good_10 -> le_arc_good_02; button le_cs_gov_oth_d ending le_arc_bad_10 -> le_arc_bad_06 |
| `le_gov_05` | repaired | cast relative / visiting_isolan -> council_member / friend; button le_cs_gov_oth_a ending le_arc_good_05 -> le_arc_good_07; button le_cs_gov_oth_a ending le_arc_bad_09 -> le_arc_bad_08; button le_cs_gov_oth_b ending le_arc_good_08 -> le_arc_good_07; button le_cs_gov_oth_b ending le_arc_bad_10 -> le_arc_bad_06; button le_cs_gov_oth_d ending le_arc_good_04 -> le_arc_good_06; button le_cs_gov_oth_d ending le_arc_bad_02 -> le_arc_bad_09 |
| `le_gov_07` | repaired | cast magic_practitioner / musician -> adult_villager / council_member; button le_cs_gov_oth_b ending le_arc_good_04 left out (its alternative le_arc_good_07 kept); button le_cs_gov_oth_b ending le_arc_bad_02 -> le_arc_mixed_09; button le_cs_gov_oth_c ending le_arc_mixed_03 -> le_arc_mixed_05; button le_cs_gov_oth_d ending le_arc_good_10 -> le_arc_good_09 |
| `le_gov_09` | repaired | cast caretaker / master_fisher -> shy_craftsperson / chief; button le_cs_gov_oth_a ending le_arc_good_04 -> le_arc_good_06; button le_cs_gov_oth_b ending le_arc_good_07 -> le_arc_good_01; button le_cs_gov_oth_b ending le_arc_bad_08 -> le_arc_bad_06; button le_cs_gov_oth_c ending le_arc_good_10 -> le_arc_good_02 |
| `le_gov_10` | repaired | cast weaver / adult_villager -> master_builder / apprentice; button le_cs_gov_oth_a ending le_arc_mixed_05 -> le_arc_bad_10; button le_cs_gov_oth_b ending alternative le_arc_good_02 left out; button le_cs_gov_oth_b ending alternative le_arc_bad_02 left out; button le_cs_gov_oth_c ending le_arc_good_09 -> le_arc_good_04; button le_cs_gov_oth_d ending le_arc_mixed_08 -> le_arc_mixed_02 |
| `le_odd_03` | repaired | cast elderly_villager / apprentice -> adult_villager / skeptical_observer; button le_cs_cel_odd_a ending le_arc_good_09 -> le_arc_good_08; button le_cs_cel_odd_b ending le_arc_good_02 -> le_arc_good_10; button le_cs_cel_odd_b ending le_arc_bad_08 -> le_arc_mixed_08; button le_cs_cel_odd_c ending le_arc_good_05 -> le_arc_good_08; button le_cs_cel_odd_c ending le_arc_mixed_09 -> le_arc_mixed_04; button le_cs_cel_odd_d ending le_arc_bad_10 -> le_arc_mixed_08 |
| `le_odd_08` | repaired | cast master_farmer / relative -> musician / adult_villager; button le_cs_cel_odd_b ending le_arc_good_09 -> le_arc_good_08; button le_cs_cel_odd_b ending le_arc_mixed_02 -> le_arc_bad_10; button le_cs_cel_odd_c ending le_arc_bad_03 -> le_arc_mixed_08; button le_cs_cel_odd_d ending le_arc_good_05 -> le_arc_good_10; button le_cs_cel_odd_d ending le_arc_bad_04 -> le_arc_mixed_04 |
| `le_odd_09` | repaired | button le_cs_cel_odd_a ending le_arc_bad_03 -> le_arc_bad_04; button le_cs_cel_odd_b ending le_arc_good_05 -> le_arc_good_08; button le_cs_cel_odd_c ending le_arc_mixed_05 -> le_arc_mixed_03; button le_cs_cel_odd_d ending alternative le_arc_bad_02 left out |
| `le_oth_01` | repaired | cast master_fisher / caretaker -> musician / visiting_isolan; button le_cs_gov_oth_b ending le_arc_good_02 -> le_arc_good_10; button le_cs_gov_oth_b ending le_arc_bad_08 -> le_arc_bad_10; button le_cs_gov_oth_c ending le_arc_good_05 -> le_arc_good_09; button le_cs_gov_oth_d ending le_arc_good_08 -> le_arc_good_06 |
| `le_oth_02` | repaired | cast gardener / council_member -> spiritual_elder / visiting_isolan; button le_cs_gov_oth_b ending le_arc_good_02 -> le_arc_good_10; button le_cs_gov_oth_b ending le_arc_mixed_08 -> le_arc_mixed_09; button le_cs_gov_oth_c ending le_arc_good_05 -> le_arc_good_06; button le_cs_gov_oth_d ending le_arc_good_08 -> le_arc_good_02; button le_cs_gov_oth_d ending le_arc_bad_10 -> le_arc_mixed_05 |
| `le_oth_03` | repaired | cast child / master_healer -> adult_villager / visiting_isolan; button le_cs_gov_oth_a ending le_arc_good_10 -> le_arc_good_07; button le_cs_gov_oth_a ending le_arc_bad_09 -> le_arc_bad_08; button le_cs_gov_oth_b ending le_arc_bad_10 -> le_arc_mixed_04; button le_cs_gov_oth_d ending le_arc_bad_02 -> le_arc_mixed_02 |
| `le_oth_04` | repaired | cast master_parent / teenager -> adult_villager / visiting_isolan; button le_cs_gov_oth_a ending le_arc_good_02 -> le_arc_good_09; button le_cs_gov_oth_a ending le_arc_bad_03 -> le_arc_mixed_04; button le_cs_gov_oth_b ending le_arc_good_05 -> le_arc_good_06; button le_cs_gov_oth_b ending le_arc_bad_04 -> le_arc_bad_07; button le_cs_gov_oth_c ending le_arc_good_08 -> le_arc_good_05; button le_cs_gov_oth_c ending le_arc_mixed_05 -> le_arc_bad_02; button le_cs_gov_oth_d ending le_arc_bad_06 -> le_arc_mixed_02 |
| `le_oth_06` | repaired | cast apprentice / elderly_villager -> adult_villager / adult_villager; button le_cs_gov_oth_a ending le_arc_good_04 -> le_arc_good_08; button le_cs_gov_oth_b ending le_arc_mixed_08 left out (its alternative le_arc_mixed_04 kept) |
| `le_oth_09` | repaired | cast cook / spiritual_elder -> weaver / visiting_isolan; button le_cs_gov_oth_b ending le_arc_bad_02 -> le_arc_mixed_09; button le_cs_gov_oth_c ending le_arc_mixed_03 -> le_arc_bad_10; button le_cs_gov_oth_d ending le_arc_good_05 -> le_arc_good_01 |
| `le_oth_10` | repaired | cast teenager / cook -> child / storyteller; button le_cs_gov_oth_a ending le_arc_bad_05 left out (its alternative le_arc_bad_07 kept); button le_cs_gov_oth_b ending le_arc_mixed_06 -> le_arc_mixed_09; button le_cs_gov_oth_d ending le_arc_bad_08 -> le_arc_bad_10 |
| `le_per_03` | repaired | cast master_builder / rookie -> teenager / relative; button le_cs_art_per_a ending le_arc_good_10 -> le_arc_good_09; button le_cs_art_per_b ending le_arc_bad_10 -> le_arc_bad_04 |
| `le_per_05` | repaired | cast shy_craftsperson / confident_novice -> adult_villager / spiritual_elder; button le_cs_art_per_a ending le_arc_bad_05 left out (its alternative le_arc_bad_07 kept); button le_cs_art_per_b ending le_arc_bad_06 -> le_arc_mixed_09; button le_cs_art_per_c ending le_arc_good_04 -> le_arc_good_10; button le_cs_art_per_d ending le_arc_bad_08 -> le_arc_bad_04 |
| `le_per_07` | repaired | cast gardener / council_member -> adult_villager / friend; button le_cs_art_per_a ending le_arc_good_09 -> le_arc_good_02; button le_cs_art_per_b ending le_arc_good_02 -> le_arc_good_03; button le_cs_art_per_b ending le_arc_mixed_08 -> le_arc_mixed_01; button le_cs_art_per_c ending le_arc_good_05 -> le_arc_good_01; button le_cs_art_per_d ending le_arc_good_08 -> le_arc_good_06; button le_cs_art_per_d ending le_arc_bad_10 -> le_arc_mixed_10 |
| `le_per_08` | repaired | cast master_healer / shy_craftsperson -> adult_villager / spiritual_elder; button le_cs_art_per_a ending le_arc_good_07 -> le_arc_good_09; button le_cs_art_per_a ending le_arc_bad_03 -> le_arc_bad_04; button le_cs_art_per_b ending le_arc_good_10 -> le_arc_good_03; button le_cs_art_per_c ending le_arc_bad_05 -> le_arc_mixed_09; button le_cs_art_per_d ending le_arc_bad_06 -> le_arc_mixed_10 |
| `le_per_09` | repaired | cast master_scientist / master_farmer -> adult_villager / relative; button le_cs_art_per_a ending le_arc_bad_05 left out (its alternative le_arc_bad_07 kept); button le_cs_art_per_b ending le_arc_bad_06 -> le_arc_mixed_09; button le_cs_art_per_d ending le_arc_good_02 -> le_arc_good_01; button le_cs_art_per_d ending le_arc_bad_08 -> le_arc_bad_04 |
| `le_per_10` | repaired | cast council_member / gardener -> musician / friend; button le_cs_art_per_a ending le_arc_good_04 -> le_arc_good_08; button le_cs_art_per_b ending le_arc_bad_08 -> le_arc_bad_10; button le_cs_art_per_c ending le_arc_mixed_09 -> le_arc_bad_04 |
| `le_res_05` | repaired | cast storyteller / friend -> elderly_villager / caretaker; button le_cs_emo_fam_res_a ending le_arc_bad_03 -> le_arc_mixed_02; button le_cs_emo_fam_res_b ending le_arc_bad_04 -> le_arc_bad_07; button le_cs_emo_fam_res_c left out; button le_cs_emo_fam_res_d ending alternative le_arc_good_02 left out; button le_cs_emo_fam_res_d ending le_arc_bad_06 -> le_arc_bad_01 |
| `le_res_08` | repaired | cast master_builder / rookie -> caretaker / caretaker; button le_cs_emo_fam_res_a ending le_arc_good_10 left out (its alternative le_arc_good_07 kept); button le_cs_emo_fam_res_a ending le_arc_mixed_09 -> le_arc_mixed_02; button le_cs_emo_fam_res_b ending le_arc_bad_10 -> le_arc_mixed_01; button le_cs_emo_fam_res_c ending alternative le_arc_good_02 left out; button le_cs_emo_fam_res_d ending le_arc_good_09 -> le_arc_good_01; button le_cs_emo_fam_res_d ending le_arc_mixed_02 -> le_arc_bad_07 |
| `le_res_09` | repaired | cast cook / spiritual_elder -> master_healer / elderly_villager; button le_cs_emo_fam_res_a ending alternative le_arc_good_02 left out; button le_cs_emo_fam_res_b ending le_arc_good_09 -> le_arc_good_10; button le_cs_emo_fam_res_b ending le_arc_bad_02 -> le_arc_mixed_01; button le_cs_emo_fam_res_c left out; button le_cs_emo_fam_res_d ending le_arc_good_05 -> le_arc_good_10; button le_cs_emo_fam_res_d ending le_arc_bad_04 -> le_arc_bad_07 |
| `le_res_10` | repaired | cast chief / master_builder -> adult_villager / friend; button le_cs_emo_fam_res_b ending le_arc_good_04 -> le_arc_good_06; button le_cs_emo_fam_res_b ending le_arc_bad_02 -> le_arc_bad_07; button le_cs_emo_fam_res_c left out; button le_cs_emo_fam_res_d ending le_arc_good_10 left out (its alternative le_arc_good_07 kept); button le_cs_emo_fam_res_d ending le_arc_mixed_04 -> le_arc_bad_01 |

## Premises with skipped variants

| Premise | Variants | Skipped |
|---|---|---|

## Static events repaired or dropped

| Event | Title | Status | What changed |
|---|---|---|---|
| `adv01_three_people` | Three People, Three Answers | repaired | frame: its first page does not show the two at odds |
| `adv02_sky_changed_mind` | The Sky Changed Its Mind | repaired | frame: its first page does not show the two at odds |
| `adv03_advice_just_ears` | Not Advice, Just Ears | repaired | frame: its first page does not show the two at odds |
| `adv04_half_advice` | Half the Advice | repaired | frame: its first page does not show the two at odds |
| `adv06_exactly_told` | Exactly as Told | repaired | frame: its first page does not show the two at odds |
| `adv07_ignored_nothing` | Ignored, and Nothing Happened | repaired | frame: its first page does not show the two at odds |
| `adv09_shell_air` | The Shell in the Air | repaired | frame: its first page does not show the two at odds |
| `adv10_how_you_carry` | How You Carry a Basket | repaired | frame: its first page does not show the two at odds |
| `adv11_what_do_you` | And What Do YOU Think? | repaired | frame: its first page does not show the two at odds |
| `adv12_sleep` | Sleep on It | repaired | frame: its first page does not show the two at odds |
| `adv13_terrible_advice` | Terrible Advice from an Older Sibling | repaired | frame: its first page does not show the two at odds |
| `adv14_rest_says_person` | Rest, Says the Person Who Never Rests | repaired | frame: its first page does not show the two at odds |
| `adv15_builder_changes` | The Builder Changes (his/her) Mind | repaired | frame: its first page does not show the two at odds |
| `adv16_two_elders_two` | Two Elders, Two Answers | repaired | frame: its first page does not show the two at odds |
| `adv17_pebble_piles` | The Pebble Piles | repaired | frame: its first page does not show the two at odds |
| `adv18_what_would_tell` | What Would (he/she) Tell a Friend? | repaired | frame: its first page does not show the two at odds |
| `adv19_too_quick` | Too Quick | repaired | frame: its first page does not show the two at odds |
| `adv20_feedback_later` | Feedback, Later | repaired | frame: its first page does not show the two at odds |
| `adv21_shortcut` | The Shortcut | repaired | frame: its first page does not show the two at odds |
| `adv23_four_days_out` | Four Days Out of Seven | repaired | frame: its first page does not show the two at odds |
| `adv24_words_tip_tongue` | The Words on the Tip of the Tongue | repaired | frame: its first page does not show the two at odds |
| `adv25_honest_opinion` | An Honest Opinion, Please | repaired | frame: its first page does not show the two at odds |
| `adv26_should_i_say` | Should I Say Something? | repaired | frame: its first page does not show the two at odds |
| `adv27_rain_decides` | The Rain Decides | repaired | 1 question(s) keep the author's order |
| `adv28_picking_teams` | Picking Teams | repaired | frame: its first page does not show the two at odds |
| `adv29_elder_asks_young` | The Elder Asks the Young | repaired | frame: its first page does not show the two at odds |
| `adv30_dream_gave` | The Dream That Gave Advice | repaired | frame: its first page does not show the two at odds |
| `adv33_second_guessed` | Second-Guessed | repaired | frame: its first page does not show the two at odds |
| `adv35_after_fact` | After the Fact | repaired | frame: its first page does not show the two at odds |
| `adv37_what_spiritual` | What the Spiritual Leader Said | repaired | frame: its first page does not show the two at odds |
| `adv38_just_stop` | Just Stop Worrying | repaired | frame: its first page does not show the two at odds |
| `adv39_three_names` | Three Names for a Canoe | repaired | frame: its first page does not show the two at odds |
| `adv40_which_trade` | Which Trade? | repaired | frame: its first page does not show the two at odds |
| `adv41_yet` | Not Yet | repaired | frame: its first page does not show the two at odds |
| `adv42_right_probably` | (name2) Was Right, Probably | repaired | frame: its first page does not show the two at odds |
| `adv43_someone_been` | Someone Who's Been There | repaired | frame: its first page does not show the two at odds |
| `adv44_should_we_move` | Should We Move Closer to the Stream? | repaired | frame: its first page does not show the two at odds |
| `adv45_important` | The Very Important Decision | repaired | frame: its first page does not show the two at odds |
| `adv46_helpful_fix` | The Helpful Fix | repaired | frame: its first page does not show the two at odds |
| `adv47_hands_words` | Hands, Not Words | repaired | frame: its first page does not show the two at odds |
| `adv48_leader_asks` | The Leader Asks | repaired | frame: its first page does not show the two at odds |
| `adv49_same_fishing` | The Same Old Fishing Spot | repaired | frame: its first page does not show the two at odds |
| `all_beautification` | The Great Beautification Project | repaired | frame: its first page does not show the two at odds |
| `all_conundrums` | The Council of Conundrums | repaired | frame: its first page does not show the two at odds |
| `all_great_appointment` | The Appointment Scandal | repaired | frame: its first page does not show the two at odds |
| `all_invention_showcase` | The Invention Showcase | repaired | frame: its first page does not show the two at odds |
| `all_storytelling` | The Great Isolan Storytelling Contest | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `all_v20_between_life` | Between Life and Death | repaired | 1 question(s) keep the author's order |
| `all_v20_r1_should_not` | The Thing That Should Not Exist | repaired | frame: its first page names fewer than two cast villagers |
| `all_v21_c2_divided` | The Statue That Divided the Village | repaired | frame: an emergency on its first page |
| `all_v22_4_parents` | The Parent's Lesson | repaired | frame: its first page does not show the two at odds |
| `all_v23_1_practical` | The Practical Joke | repaired | frame: its first page does not show the two at odds |
| `all_v23_6_prank_war` | The Prank War | repaired | frame: its first page does not show the two at odds |
| `all_v27_07_secret` | The Friend's Secret | repaired | frame: its first page does not show the two at odds |
| `all_v27_08_cruel_joke` | The Cruel Joke | repaired | frame: its first page does not show the two at odds |
| `all_v27_09_kingdom` | The River Kingdom | repaired | frame: its first page does not show the two at odds |
| `all_v27_13_raft` | The Midnight Raft | repaired | frame: its first page does not show the two at odds |
| `all_v27_19_beam` | The Faulty Beam | repaired | frame: its first page does not show the two at odds |
| `all_v27_21_councilor` | The Loud Councilor | repaired | frame: its first page does not show the two at odds |
| `all_v27_36_hatchling` | The Strange Hatchling | repaired | frame: its first page does not show the two at odds |
| `all_v27_39_marriage` | The Quiet Marriage | repaired | frame: its first page does not show the two at odds |
| `all_v27_40_siblings` | The Sibling Rivalry | repaired | frame: its first page does not show the two at odds |
| `all_v27_41_promise` | The Childhood Promise | repaired | frame: its first page does not show the two at odds |
| `all_v27_42_special` | The Special Friend | repaired | frame: its first page does not show the two at odds |
| `all_v27_43_lovers` | The Lovers' Argument | repaired | frame: an emergency on its first page |
| `all_v27_44_courtship` | The Awkward Courtship | repaired | frame: its first page does not show the two at odds |
| `all_v27_45_coworkers` | The Rival Coworkers | repaired | frame: its first page does not show the two at odds |
| `all_v27_50_reunion` | The Reunion That Hurt | repaired | frame: its first page does not show the two at odds |
| `all_v27_51_apology` | The Caregiver's Apology | repaired | frame: its first page does not show the two at odds |
| `all_v27_52_unexpected` | The Friendship Nobody Expected | repaired | frame: its first page does not show the two at odds |
| `all_v27_55_deep_pool` | The Legend of the Deep Pool | repaired | frame: an ending harms a villager |
| `all_v27_56_empty_boat` | The Boat That Came Back Empty | repaired | frame: its first page does not show the two at odds |
| `anage02_secret_doll` | The Secret of the Doll | repaired | frame: its first page does not show the two at odds |
| `anage04_nursery` | The Nursery Whisper | repaired | frame: its first page does not show the two at odds |
| `anage07_apprentice` | The Apprentice Who Disagrees | repaired | frame: its first page does not show the two at odds |
| `anage08_hammock_debate` | The Hammock Debate | repaired | frame: its first page does not show the two at odds |
| `anage09_friend_left` | A Friend Is Left Out | repaired | frame: its first page does not show the two at odds |
| `anage11_unpopular` | The Unpopular Chief | repaired | frame: its first page does not show the two at odds |
| `anage15_marriage_needs` | A Marriage Needs Quiet | repaired | frame: its first page does not show the two at odds |
| `anage23_return` | The Return to the Workshop | repaired | frame: its first page does not show the two at odds |
| `anage25_elder_sees` | The Elder Who Sees a Pattern | repaired | frame: its first page does not show the two at odds |
| `anage26_forgotten` | The Forgotten Lullaby | repaired | frame: its first page does not show the two at odds |
| `anage27_slowest_walker` | The Slowest Walker | repaired | frame: its first page does not show the two at odds |
| `anage28_embarrassing` | The Embarrassing Ancestor | repaired | frame: its first page does not show the two at odds |
| `anage29_elder_wants` | The Elder Who Wants to Learn | repaired | frame: its first page does not show the two at odds |
| `anage30_word_always` | The Last Word Is Not Always Right | repaired | frame: its first page names fewer than two cast villagers |
| `anage31_question` | The Question Nobody Can Answer Alone | repaired | frame: its first page does not show the two at odds |
| `anage33_island_many` | The Island Day of Many Talents | repaired | frame: its first page does not show the two at odds |
| `anage35_nursery` | The Nursery and the Council | repaired | frame: its first page does not show the two at odds |
| `anage36_youngest` | The Youngest Witness | repaired | frame: its first page does not show the two at odds |
| `anchd01_shell_someone` | The Shell for Someone Special | repaired | frame: its first page does not show the two at odds |
| `anchd02_two_children` | Two Children, One Seat | repaired | frame: its first page does not show the two at odds |
| `anchd03_playground` | The Playground Promise | repaired | frame: its first page does not show the two at odds |
| `anchd04_unreturned` | The Unreturned Flower | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `anchd05_where_do` | Where Do Babies Come From? | repaired | frame: its first page does not show the two at odds |
| `anchd07_why_sky_blue` | Why Is the Sky Blue? | repaired | frame: its first page does not show the two at odds |
| `anchd08_why_does_toy` | Why Does the Toy Break? | repaired | frame: its first page does not show the two at odds |
| `anchd09_why_do_stuffed` | Why Do Stuffed Animals Have Ears? | repaired | frame: its first page does not show the two at odds |
| `anchd10_question_wrong` | The Question at the Wrong Moment | repaired | frame: its first page does not show the two at odds |
| `anchd11_child_feared` | The Child Who Feared Asking | repaired | frame: its first page does not show the two at odds |
| `anchd12_apprentice` | The Apprentice of Questions | repaired | frame: its first page does not show the two at odds |
| `anchd13_why_does_rain` | Why Does Rain Fall? | repaired | frame: its first page does not show the two at odds |
| `anchd14_where_does` | Where Does the Wind Go? | repaired | frame: its first page does not show the two at odds |
| `anchd15_why_do_shadows` | Why Do Shadows Follow Us? | repaired | frame: its first page does not show the two at odds |
| `anchd16_why_do_stars` | Why Do Stars Twinkle? | repaired | frame: its first page does not show the two at odds |
| `anchd17_why_does_bread` | Why Does Bread Rise? | repaired | frame: its first page does not show the two at odds |
| `anchd18_why_do_fish` | Why Do Fish Have Gills? | repaired | frame: its first page does not show the two at odds |
| `anchd19_why_do_leaves` | Why Do Leaves Change Color? | repaired | frame: its first page does not show the two at odds |
| `anchd20_why_does_hair` | Why Does Hair Grow? | repaired | frame: its first page does not show the two at odds |
| `anchd21_why_does` | Why Does Someone Have a Different Name? | repaired | frame: its first page does not show the two at odds |
| `anchd22_why_do_some` | Why Do Some People Dress Differently? | repaired | frame: its first page does not show the two at odds |
| `anchd23_why_do_people` | Why Do People Fall in Love? | repaired | frame: its first page does not show the two at odds |
| `anchd24_why_does_moon` | Why Does the Moon Change Shape? | repaired | frame: its first page does not show the two at odds |
| `anchd25_why_does_sea` | Why Does the Sea Taste Salty? | repaired | frame: its first page does not show the two at odds |
| `anchd26_why_do_we` | Why Do We Dream? | repaired | frame: its first page does not show the two at odds |
| `anchd27_why_do_people` | Why Do People Argue? | repaired | frame: its first page names fewer than two cast villagers |
| `anchd29_why_does` | Why Does Someone Cry When Happy? | repaired | frame: its first page does not show the two at odds |
| `anchd30_why_do_animals` | Why Do Animals Eat Other Animals? | repaired | frame: its first page does not show the two at odds |
| `anchd31_why_tide_today` | Why Is the Tide Different Today? | repaired | frame: its first page does not show the two at odds |
| `anchd32_why_do_some` | Why Do Some People Pray? | repaired | frame: its first page does not show the two at odds |
| `anchd33_why_does_metal` | Why Does Metal Get Hot? | repaired | frame: its first page does not show the two at odds |
| `anchd35_why_do_people` | Why Do People Get Old? | repaired | frame: its first page does not show the two at odds |
| `anchd36_why_does_fire` | Why Does the Fire Need Air? | repaired | frame: its first page does not show the two at odds |
| `anchd37_why_do_we` | Why Do We Remember Some Things? | repaired | frame: its first page does not show the two at odds |
| `anchd38_why_do_we_have` | Why Do We Have Different Opinions? | repaired | frame: its first page names fewer than two cast villagers |
| `anchd39_why_does` | Why Does a Butterfly Change? | repaired | frame: its first page does not show the two at odds |
| `anchd41_question_about` | The Secret Question About Growing Up | repaired | frame: its first page does not show the two at odds |
| `anchd42_why_did_friend` | Why Did the Friend Move Away? | repaired | frame: its first page does not show the two at odds |
| `anchd43_why_person` | Why Is That Person Alone? | repaired | frame: its first page does not show the two at odds |
| `anchd44_why_do_people` | Why Do People Make Art? | repaired | frame: its first page does not show the two at odds |
| `anchd45_why_do_people` | Why Do People Laugh at Mistakes? | repaired | frame: its first page does not show the two at odds |
| `anchd46_why_ocean_so` | Why Is the Ocean So Deep? | repaired | frame: its first page does not show the two at odds |
| `anchd47_child_asked` | The Child Who Asked Why | repaired | frame: its first page does not show the two at odds |
| `anexp01_fingerprints` | Fingerprints in Clay | repaired | frame: its first page names fewer than two cast villagers |
| `anexp04_flowers` | Flowers Without Words | repaired | frame: its first page does not show the two at odds |
| `anexp05_stick_figure` | The Stick-Figure Chronicle | repaired | frame: its first page does not show the two at odds |
| `anexp06_palm_leaf` | The Palm-Leaf Weaver | repaired | frame: its first page does not show the two at odds |
| `anexp08_long_paddle` | The Long Paddle | repaired | frame: its first page does not show the two at odds |
| `anexp09_rope_swing` | The Rope Swing | repaired | frame: its first page does not show the two at odds |
| `anexp11_playground` | A Playground of Sticks | repaired | frame: its first page does not show the two at odds |
| `anexp12_nursery_song` | The Nursery Song | repaired | frame: its first page does not show the two at odds |
| `anexp13_dress_many` | The Dress of Many Lives | repaired | frame: its first page does not show the two at odds |
| `anexp14_fashion_walk` | The Fashion Walk | repaired | frame: its first page does not show the two at odds |
| `anexp15_piercing` | The Piercing Decision | repaired | frame: its first page does not show the two at odds |
| `anexp16_mark_meaning` | A Mark With Meaning | repaired | frame: its first page does not show the two at odds |
| `anexp17_face_paint` | A Face of Paint | repaired | frame: its first page does not show the two at odds |
| `anexp18_basket_work` | The Old Basket's New Work | repaired | frame: its first page does not show the two at odds |
| `anexp19_driftwood` | The Driftwood Orchestra | repaired | frame: its first page does not show the two at odds |
| `anexp21_festival_mask` | The Festival Mask | repaired | frame: its first page does not show the two at odds |
| `anexp22_creature_reeds` | The Creature in the Reeds | repaired | frame: its first page does not show the two at odds |
| `anexp24_council_seat` | The Council Seat | repaired | frame: its first page does not show the two at odds |
| `anexp27_rule_nobody` | The Rule Nobody Remembers | repaired | frame: its first page does not show the two at odds |
| `anexp28_visitor_accent` | The Visitor's Accent | repaired | frame: its first page does not show the two at odds |
| `anexp29_ancestral` | The Ancestral Portrait | repaired | frame: its first page does not show the two at odds |
| `anexp31_shoreline` | The Shoreline Ledger | repaired | frame: its first page does not show the two at odds |
| `anexp32_sleepless` | The Sleepless Craftsperson | repaired | frame: its first page does not show the two at odds |
| `anexp33_overwhelmed` | The Overwhelmed Apprentice | repaired | frame: its first page does not show the two at odds |
| `anexp34_angry_thought` | The Angry Thought | repaired | frame: its first page does not show the two at odds |
| `anexp36_boundary_feast` | The Boundary at the Feast | repaired | frame: its first page does not show the two at odds |
| `anexp37_question` | The Question of Children | repaired | frame: its first page does not show the two at odds |
| `anexp38_man_weaves` | A Man Who Weaves | repaired | frame: its first page does not show the two at odds |
| `anexp39_elder_refuses` | The Elder Who Refuses a Seat | repaired | frame: its first page names fewer than two cast villagers |
| `anexp41_painted` | The Painted Protest | repaired | frame: its first page does not show the two at odds |
| `anexp44_solo` | The Unexpected Solo | repaired | frame: its first page does not show the two at odds |
| `anexp45_unwelcome_gift` | The Unwelcome Gift | repaired | frame: its first page does not show the two at odds |
| `anexp46_doll_two_faces` | The Doll with Two Faces | repaired | frame: its first page does not show the two at odds |
| `anexp47_sculptor` | The Sculptor's Mistake | repaired | frame: its first page does not show the two at odds |
| `anexp48_forest_race` | The Forest Race | repaired | frame: its first page does not show the two at odds |
| `anexp52_legend_every` | A Legend for Every Child | repaired | frame: its first page does not show the two at odds |
| `anexp53_quiet_parade` | The Quiet Parade | repaired | frame: its first page does not show the two at odds |
| `anexp54_unclaimed` | The Unclaimed Painting | repaired | frame: its first page does not show the two at odds |
| `anexp55_difficult` | The Difficult Apology | repaired | frame: its first page does not show the two at odds |
| `anexp56_strange_dream` | The Strange Dream | repaired | frame: its first page does not show the two at odds |
| `anexp57_unfair_match` | The Unfair Match | repaired | frame: its first page does not show the two at odds |
| `anexp58_scars_we_do` | The Scars We Do Not Explain | repaired | frame: its first page does not show the two at odds |
| `anexp59_difficult` | The Difficult Feeling | repaired | frame: its first page does not show the two at odds |
| `anexp61_market_repairs` | The Market of Repairs | repaired | frame: its first page does not show the two at odds |
| `anexp63_sky_smoke` | The Sky and the Smoke | repaired | frame: its first page does not show the two at odds |
| `anexp64_costume_hero` | The Costume of a Hero | repaired | frame: its first page names fewer than two cast villagers |
| `anexp65_unfashionable` | The Unfashionable Elder | repaired | frame: its first page names fewer than two cast villagers |
| `anexp67_argument_over` | The Argument Over Beauty | repaired | frame: its first page names fewer than two cast villagers |
| `anexp68_moonlit_tale` | The Moonlit Tale | repaired | frame: its first page does not show the two at odds |
| `anexp70_unspoken_rule` | The Unspoken Rule | repaired | frame: its first page does not show the two at odds |
| `anexp72_costume_crown` | The Costume and the Crown | repaired | frame: its first page does not show the two at odds |
| `anexp73_silent` | The Silent Instrument | repaired | frame: its first page names fewer than two cast villagers |
| `anfam01_unfinished` | The Unfinished Chores | repaired | frame: its first page does not show the two at odds |
| `anfam02_unwanted` | The Unwanted Dinner | repaired | frame: its first page names fewer than two cast villagers |
| `anfam04_words_table` | Words at the Table | repaired | frame: its first page does not show the two at odds |
| `anfam05_parent_sharp` | The Parent's Sharp Voice | repaired | frame: its first page does not show the two at odds |
| `anfam06_forgotten` | The Forgotten Promise | repaired | frame: its first page does not show the two at odds |
| `anfam07_best_friend` | The Best Friend's New Friend | repaired | frame: its first page does not show the two at odds |
| `anfam08_couple_grew` | The Couple Who Grew Apart | repaired | frame: its first page does not show the two at odds |
| `anfam09_elder` | The Elder's New Companion | repaired | frame: its first page does not show the two at odds |
| `anfam12_apprentice` | The Apprentice's Hurt Feelings | repaired | frame: its first page does not show the two at odds |
| `anfam13_unwelcome_joke` | The Unwelcome Joke | repaired | frame: its first page does not show the two at odds |
| `anfam17_neighbor_loud` | The Neighbor's Loud Singing | repaired | frame: its first page does not show the two at odds |
| `anfam18_missed` | The Missed Celebration | repaired | frame: its first page does not show the two at odds |
| `anfam19_parent_changed` | The Parent Who Changed the Rules | repaired | frame: its first page does not show the two at odds |
| `anfam20_reconciliation` | The Quiet Reconciliation | repaired | frame: its first page does not show the two at odds |
| `anfam21_child_took` | The Child Who Took Too Much | repaired | frame: its first page does not show the two at odds |
| `anfam22_sibling_wanted` | The Sibling Who Wanted Privacy | repaired | frame: its first page does not show the two at odds |
| `anfam24_apology_needed` | The Apology That Needed Time | repaired | frame: its first page does not show the two at odds |
| `anhs01_hammock` | The Hammock That Belonged to Everyone | repaired | frame: its first page does not show the two at odds |
| `anhs02_swing_above` | A Swing Above the Grass | repaired | frame: its first page does not show the two at odds |
| `anhs03_play_clearing` | The Play Clearing | repaired | frame: its first page does not show the two at odds |
| `anhs04_nursery_full` | A Nursery Full of Opinions | repaired | frame: its first page names fewer than two cast villagers |
| `anhs06_elder_counts` | The Elder Who Counts Clouds | repaired | frame: its first page names fewer than two cast villagers |
| `anhs07_embarrassing` | An Embarrassing Grandparent | repaired | frame: its first page does not show the two at odds |
| `anhs08_invention` | A Strange Invention | repaired | frame: its first page does not show the two at odds |
| `anhs10_totem_everyone` | The Totem Everyone Misread | repaired | frame: its first page does not show the two at odds |
| `anhs12_whose_word_law` | Whose Word Is Law? | repaired | frame: its first page does not show the two at odds |
| `anhs13_child_said` | The Child Who Said No | repaired | frame: its first page names fewer than two cast villagers |
| `anhs17_what_makes` | What Makes Humans Special? | repaired | frame: its first page does not show the two at odds |
| `anhs18_why_do_people` | Why Do People Look Different? | repaired | frame: its first page does not show the two at odds |
| `anhs21_friendship` | A Friendship With a Bruise | repaired | frame: its first page does not show the two at odds |
| `anhs22_jealous` | Jealous of the Applause | repaired | frame: its first page does not show the two at odds |
| `anhs31_scar_invites` | The Scar That Invites Questions | repaired | frame: its first page does not show the two at odds |
| `anhs34_name_another` | A Name From Another Shore | repaired | frame: its first page does not show the two at odds |
| `anhs36_without_lesson` | A Quiet Day Without a Lesson | repaired | frame: its first page does not show the two at odds |
| `anhs37_child_questions` | A Child Questions a Chief | repaired | frame: its first page does not show the two at odds |
| `anhs41_hard_clear` | A Hard Day for No Clear Reason | repaired | frame: its first page does not show the two at odds |
| `anhs42_unfair` | An Unfair First Impression | repaired | frame: its first page does not show the two at odds |
| `anjoy08_hilltop` | The Hilltop Stargazers | repaired | frame: its first page does not show the two at odds |
| `anjoy09_cave_echo` | The Cave Echo Contest | repaired | frame: its first page does not show the two at odds |
| `anjoy10_forest_story` | The Forest Story Circle | repaired | frame: its first page does not show the two at odds |
| `anjoy14_friendship` | The Friendship Anniversary | repaired | frame: its first page does not show the two at odds |
| `anjoy15_skill_mastery` | The First Skill Mastery | repaired | frame: its first page does not show the two at odds |
| `anjoy18_remarriage` | The Remarriage Celebration | repaired | frame: its first page does not show the two at odds |
| `anjoy20_friendly` | The Friendly Divorce | repaired | frame: its first page does not show the two at odds |
| `anjoy21_child_second` | The Child at the Second Wedding | repaired | frame: its first page does not show the two at odds |
| `anjoy22_anniversary` | The Anniversary Apart | repaired | frame: its first page does not show the two at odds |
| `anjoy24_ancestor_loved` | The Ancestor Who Loved Jokes | repaired | frame: its first page does not show the two at odds |
| `anjoy26_lost_village` | The Lost Village Marker | repaired | frame: its first page does not show the two at odds |
| `anjoy27_ancestor_chair` | The Ancestor's Strange Chair | repaired | frame: its first page does not show the two at odds |
| `anjoy29_ancestor_bad` | The Ancestor's Bad Recipe | repaired | frame: its first page does not show the two at odds |
| `anjoy30_tattoo_artist` | The Tattoo Artist's Consultation | repaired | frame: its first page does not show the two at odds |
| `anjoy33_elder_without` | The Elder Without Tattoos | repaired | frame: its first page does not show the two at odds |
| `anjus02_popular_bully` | The Popular Bully | repaired | frame: its first page does not show the two at odds |
| `anjus03_stolen_woven` | The Stolen Woven Doll | repaired | frame: its first page does not show the two at odds |
| `anjus06_punishment` | The Punishment Everyone Regrets | repaired | frame: its first page does not show the two at odds |
| `anjus09_elder_cannot` | The Elder Who Cannot Forget | repaired | frame: its first page does not show the two at odds |
| `anjus10_scar_nobody` | The Scar Nobody Asked About | repaired | frame: its first page does not show the two at odds |
| `anjus16_story` | A Story of Captivity | repaired | frame: its first page does not show the two at odds |
| `anjus17_child_worked` | The Child Who Worked Too Young | repaired | frame: its first page does not show the two at odds |
| `anjus20_missing_scout` | The Missing Scout | repaired | frame: its first page does not show the two at odds |
| `anjus21_memory_war` | A Memory of War | repaired | frame: its first page does not show the two at odds |
| `anjus23_joke_funny` | The Joke That Was Not Funny | repaired | frame: its first page does not show the two at odds |
| `anjus24_quiet_warning` | The Quiet Warning | repaired | frame: its first page does not show the two at odds |
| `anjus25_sleepless` | The Sleepless Apprentice | repaired | frame: its first page does not show the two at odds |
| `anjus26_dangerous_edge` | The Dangerous Edge | repaired | frame: its first page does not show the two at odds |
| `anjus27_child_asked` | The Child Who Asked Why | repaired | frame: its first page does not show the two at odds |
| `anjus28_rule_hurt` | The Rule That Hurt | repaired | frame: its first page does not show the two at odds |
| `anjus32_what_we_carry` | What We Carry Forward | repaired | frame: its first page names fewer than two cast villagers |
| `anmom01_wrong_wave` | The Wrong Wave | repaired | frame: its first page does not show the two at odds |
| `anmom03_afternoon` | A Quiet Afternoon | repaired | frame: its first page does not show the two at odds |
| `anmom04_child_question` | The Child's Question | repaired | frame: its first page does not show the two at odds |
| `anmom06_changed_hair` | The Changed Hair | repaired | frame: its first page does not show the two at odds |
| `anmom07_empty_place` | The Empty Place | repaired | frame: its first page does not show the two at odds |
| `anmom08_applause` | The Unexpected Applause | repaired | frame: its first page does not show the two at odds |
| `anrel01_shared_walk` | The First Shared Walk | repaired | frame: its first page does not show the two at odds |
| `anrel02_crush` | A Crush at Seventeen | repaired | frame: its first page does not show the two at odds |
| `anrel03_elderly` | The Elderly Sweethearts | repaired | frame: its first page does not show the two at odds |
| `anrel05_couple_chose` | The Couple Who Chose Each Other | repaired | frame: its first page does not show the two at odds |
| `anrel06_proposal_could` | The Proposal That Could Wait | repaired | frame: its first page does not show the two at odds |
| `anrel07_widow_loved` | The Widow Who Loved Again | repaired | frame: its first page does not show the two at odds |
| `anrel08_friendly` | The Friendly Rejection | repaired | frame: its first page does not show the two at odds |
| `anrel11_private_truth` | The Private Truth | repaired | frame: its first page does not show the two at odds |
| `anrel12_unspoken` | The Unspoken Ambition | repaired | frame: its first page does not show the two at odds |
| `anrel13_clothes_across` | The Clothes Across the Circle | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `anrel14_weaver_loved` | The Weaver Who Loved Every Color | repaired | frame: its first page does not show the two at odds |
| `anrel15_person_they` | The Person They Have Always Been | repaired | frame: its first page does not show the two at odds |
| `anrel16_beginning` | A New Beginning at Seventeen | repaired | frame: its first page does not show the two at odds |
| `anrel18_elder_form` | The Elder in a Different Form | repaired | frame: its first page does not show the two at odds |
| `anrel19_couple_name` | The Couple and the New Name | repaired | frame: its first page does not show the two at odds |
| `anrel20_partners` | The Partners Who Changed Together | repaired | frame: its first page does not show the two at odds |
| `anrel21_friend_needed` | The Friend Who Needed Time | repaired | frame: its first page does not show the two at odds |
| `anrel22_parent_wanted` | The Parent Who Wanted to Understand | repaired | frame: its first page does not show the two at odds |
| `anrel23_shy_couple` | The Shy Couple at the Feast | repaired | frame: its first page does not show the two at odds |
| `anrel24_courtship` | The Courtship That Ended Kindly | repaired | frame: its first page does not show the two at odds |
| `anrel25_matchmaker` | The Matchmaker Who Stepped Back | repaired | frame: its first page does not show the two at odds |
| `anrel28_apprentice` | The Apprentice Who Loved a Different Future | repaired | frame: its first page does not show the two at odds |
| `anrel30_changing_hair` | The Changing Hair Color | repaired | frame: its first page does not show the two at odds |
| `anrel32_young_friends` | The Young Friends' Promise | repaired | frame: its first page does not show the two at odds |
| `anrel35_friendship` | The Friendship That Became Family | repaired | frame: its first page does not show the two at odds |
| `anrel36_clothing_felt` | The Clothing That Felt Right | repaired | frame: its first page does not show the two at odds |
| `b001_undertow` | The Undertow | repaired | frame: its first page does not show the two at odds |
| `b006_struck_tree` | The Struck Tree | repaired | frame: its first page does not show the two at odds |
| `b007_night_big_wind` | The Night of the Big Wind | repaired | frame: its first page does not show the two at odds |
| `b010_cook_hated` | The Cook Who Hated Cooking | repaired | frame: its first page does not show the two at odds |
| `b016_grandchild_spell` | The Grandchild's Spell | repaired | frame: its first page does not show the two at odds |
| `b017_child_followed` | The Child Who Followed the Parrot | repaired | frame: its first page does not show the two at odds |
| `b019_mudslide` | The Mudslide | repaired | frame: its first page does not show the two at odds |
| `b020_cave_echoes` | The Cave of Echoes | repaired | frame: its first page does not show the two at odds |
| `b026_sleepwalker` | The Sleepwalker | repaired | frame: its first page does not show the two at odds |
| `b030_rival_builders` | The Rival Builders | repaired | frame: an emergency on its first page |
| `b031_bonesetter_choice` | The Bonesetter's Choice | repaired | frame: its first page does not show the two at odds |
| `b040_teaching_day` | The Teaching Day | repaired | frame: its first page does not show the two at odds |
| `b041_dance_shared` | The Dance of Shared Hearts | repaired | frame: its first page does not show the two at odds |
| `b043_baby_healers_door` | The Baby at the Healers' Door | repaired | frame: its first page does not show the two at odds |
| `b046_old_couple_wish` | The Old Couple's Wish | repaired | frame: its first page does not show the two at odds |
| `b047_turtle_nest` | The Turtle's Nest | repaired | frame: its first page does not show the two at odds |
| `b048_granary_floor` | The Granary Floor | repaired | frame: its first page does not show the two at odds |
| `b053_wrestling_match` | The Wrestling Match | repaired | frame: its first page does not show the two at odds |
| `b054_two_same_name` | Two of the Same Name | repaired | frame: its first page does not show the two at odds |
| `b059_paired_gourds` | The Paired Gourds | repaired | frame: its first page does not show the two at odds |
| `b060_gourd_cradle` | The Gourd Cradle on the River | repaired | frame: its first page does not show the two at odds |
| `b062_torch_fishers` | The Torch Fishers | repaired | 1 question(s) keep the author's order |
| `b063_wedding_night` | The Wedding Night Feast | repaired | frame: its first page does not show the two at odds |
| `b064_floating_chest` | The Floating Chest | repaired | frame: its first page does not show the two at odds |
| `b068_day_sun_went_dark` | The Day the Sun Went Dark | repaired | frame: its first page does not show the two at odds |
| `b072_canoe_didnt_come` | The Canoe That Didn't Come Back | repaired | frame: its first page does not show the two at odds |
| `b075_moon_charm` | The Moon Charm | repaired | frame: its first page does not show the two at odds |
| `b077_rope_bridge` | The Rope Bridge | repaired | frame: its first page does not show the two at odds |
| `b080_elder_hills` | The Elder in the Hills | repaired | frame: its first page does not show the two at odds |
| `b082_baby_hollow_log` | The Baby in the Hollow Log | repaired | frame: its first page does not show the two at odds |
| `b085_hailstones` | The Hailstones | repaired | frame: its first page does not show the two at odds |
| `b086_pond_two_moons` | The Pond of Two Moons | repaired | frame: its first page does not show the two at odds |
| `b092_shell_swap` | The Shell Swap | repaired | frame: its first page does not show the two at odds |
| `b093_leaking_roofs` | The Leaking Roofs | repaired | frame: its first page does not show the two at odds |
| `b094_baby_waves` | The Baby from the Waves | repaired | frame: its first page does not show the two at odds |
| `b101_carved_cradle` | The Carved Cradle | repaired | frame: its first page does not show the two at odds |
| `b102_great_bird_egg` | The Great Bird's Egg | repaired | frame: its first page does not show the two at odds |
| `b103_cracking_cliff` | The Cracking Cliff | repaired | frame: its first page does not show the two at odds |
| `b104_race_far_reef` | The Race to the Far Reef | repaired | frame: its first page does not show the two at odds |
| `b107_festival_masks` | The Festival Masks | repaired | frame: its first page does not show the two at odds |
| `b109_washing_stones` | The Washing Stones | repaired | frame: its first page does not show the two at odds |
| `b114_grandmother` | The Grandmother's Memory Charm | repaired | frame: its first page does not show the two at odds |
| `b122_night_roofs_flew` | The Night the Roofs Flew | repaired | frame: its first page does not show the two at odds |
| `b127_festival_masks` | The Festival Masks | repaired | frame: its first page does not show the two at odds |
| `b128_goat_path` | The Goat Path | repaired | frame: its first page does not show the two at odds |
| `b129_weaver_last_mat` | The Weaver's Last Mat | repaired | frame: its first page does not show the two at odds |
| `b130_raft_dawn` | The Raft at Dawn | repaired | frame: its first page does not show the two at odds |
| `b132_builders_wager` | The Builders' Wager | repaired | frame: an emergency on its first page |
| `b134_kite_hill_wish` | The Kite Hill Wish | repaired | frame: its first page does not show the two at odds |
| `b137_red_fish_supper` | The Red Fish Supper | repaired | frame: its first page does not show the two at odds |
| `b138_fisher_trip` | The Old Fisher's Last Trip | repaired | frame: its first page does not show the two at odds |
| `b139_bitter_berry_week` | The Bitter Berry Week | repaired | frame: its first page does not show the two at odds |
| `b141_lightning_tree` | The Lightning Tree | repaired | frame: its first page does not show the two at odds |
| `b143_too_many_babies` | Too Many Babies | repaired | frame: its first page does not show the two at odds |
| `b144_painter_pot` | The Painter's Pot | repaired | frame: its first page does not show the two at odds |
| `b145_rope_bridge` | The Rope Bridge | repaired | frame: its first page does not show the two at odds |
| `b147_children_spring` | The Children's Spring | repaired | frame: its first page does not show the two at odds |
| `b148_termite_year` | The Termite Year | repaired | frame: its first page does not show the two at odds |
| `b152_shadow_stayed` | The Shadow That Stayed | repaired | frame: its first page does not show the two at odds |
| `b153_love_charm_mix_up` | The Love Charm Mix-Up | repaired | frame: an ending harms a villager |
| `b155_grandmother_comb` | Grandmother's Comb | repaired | frame: its first page does not show the two at odds |
| `b156_old_well` | The Old Well | repaired | frame: its first page does not show the two at odds |
| `b158_shrine_basket` | The Shrine Basket | repaired | frame: its first page does not show the two at odds |
| `b159_teaching_turtle` | The Teaching Turtle | repaired | frame: its first page does not show the two at odds |
| `b160_path_wasnt_there` | The Path That Wasn't There | repaired | frame: its first page does not show the two at odds |
| `b161_double_fruit` | The Double Fruit | repaired | frame: its first page does not show the two at odds |
| `b162_mirror_shell` | The Mirror Shell | repaired | frame: its first page does not show the two at odds |
| `b163_dreaming_hammock` | The Dreaming Hammock | repaired | frame: an ending harms a villager; 1 question(s) keep the author's order |
| `b164_coconut_shy` | The Coconut Shy | repaired | frame: its first page does not show the two at odds |
| `b168_race_reef` | The Race to the Reef | repaired | frame: its first page does not show the two at odds |
| `b169_chore_spirit` | The Chore Spirit | repaired | frame: its first page does not show the two at odds |
| `b173_hammerhead` | The Hammerhead Shallows | repaired | frame: its first page does not show the two at odds |
| `b176_sunken_canoe` | The Sunken Canoe | repaired | frame: its first page does not show the two at odds |
| `b177_shared_gourd` | The Shared Gourd | repaired | frame: its first page does not show the two at odds |
| `b179_fern_remembers` | The Fern That Remembers | repaired | frame: its first page does not show the two at odds |
| `b181_hole_garden` | The Hole in the Garden | repaired | frame: an emergency on its first page |
| `b183_weed_year` | The Weed Year | repaired | frame: its first page does not show the two at odds |
| `b184_mask_face` | The Mask of No Face | repaired | frame: its first page does not show the two at odds |
| `b187_elder_hat` | The Elder's Hat | repaired | frame: its first page does not show the two at odds |
| `b188_thatcher_ladder` | The Thatcher's Ladder | repaired | frame: its first page does not show the two at odds |
| `b190_crab_moon` | The Crab Moon | repaired | frame: its first page does not show the two at odds |
| `b191_big_canoe` | The Big Canoe | repaired | frame: its first page does not show the two at odds |
| `b194_canoe_shed_baby` | The Canoe Shed Baby | repaired | frame: its first page does not show the two at odds |
| `b195_bitter_honey` | The Bitter Honey | repaired | frame: its first page does not show the two at odds |
| `b197_moth_many_summers` | The Moth of Many Summers | repaired | frame: its first page does not show the two at odds |
| `b198_jumping_rock` | The Jumping Rock | repaired | frame: its first page does not show the two at odds |
| `b199_chief_bad_day` | The Chief's Bad Day | repaired | frame: an emergency on its first page |
| `b200_spirit_old_age` | The Spirit of Old Age | repaired | frame: its first page does not show the two at odds |
| `b201_rain_drinker` | The Rain Drinker | repaired | frame: its first page does not show the two at odds |
| `b202_tag_champion` | The Tag Champion | repaired | frame: its first page does not show the two at odds |
| `b203_sleepy_spell` | The Sleepy Spell | repaired | frame: its first page does not show the two at odds |
| `b205_fastest_feet` | The Fastest Feet | repaired | frame: its first page does not show the two at odds |
| `b206_washing_stones` | The Washing Stones | repaired | frame: its first page does not show the two at odds |
| `b207_night_swim` | The Night Swim | repaired | frame: its first page does not show the two at odds |
| `b208_eel_under_rock` | The Eel Under the Rock | repaired | frame: its first page does not show the two at odds |
| `b209_twin_pond` | The Twin Pond | repaired | frame: its first page does not show the two at odds |
| `b211_frog_dance` | The Frog Dance | repaired | frame: its first page does not show the two at odds |
| `b214_mango_tree` | The Mango Tree | repaired | frame: its first page does not show the two at odds |
| `b215_wind_spirit_visit` | The Wind Spirit's Visit | repaired | frame: its first page does not show the two at odds |
| `b217_swapping_shells` | The Swapping Shells | repaired | frame: its first page does not show the two at odds |
| `b218_lost_little_ones` | The Lost Little Ones | repaired | frame: its first page does not show the two at odds |
| `b220_feather_crown` | The Feather Crown | repaired | frame: its first page does not show the two at odds |
| `b221_stone_teaches` | The Stone That Teaches | repaired | frame: an emergency on its first page |
| `b223_rain_copies` | The Rain of Copies | repaired | frame: its first page does not show the two at odds |
| `b225_fishing_contest` | The Fishing Contest | repaired | frame: its first page does not show the two at odds |
| `b229_mask_years` | The Mask of Years | repaired | frame: its first page does not show the two at odds |
| `b230_brave_child` | The Brave Child | repaired | frame: its first page does not show the two at odds |
| `b231_moon_bowl` | The Moon in the Bowl | repaired | frame: its first page does not show the two at odds |
| `b233_hut_raising_song` | The Hut-Raising Song | repaired | frame: its first page does not show the two at odds |
| `b237_mud_bath` | The Mud Bath | repaired | frame: its first page does not show the two at odds |
| `b239_long_night_fire` | The Long Night Fire | repaired | frame: its first page does not show the two at odds |
| `b241_night_roofs_flew` | The Night the Roofs Flew | repaired | frame: its first page does not show the two at odds |
| `b243_fever_bitter_root` | The Fever and the Bitter Root | repaired | frame: its first page does not show the two at odds |
| `b244_fisher_tide` | The Old Fisher's Last Tide | repaired | frame: its first page does not show the two at odds |
| `b246_vine_swing_over` | The Vine Swing Over the Gorge | repaired | frame: its first page does not show the two at odds |
| `b249_grandchild_spell` | The Grandchild's First Spell | repaired | frame: its first page does not show the two at odds |
| `b250_contest_best` | The Contest of Best Hands | repaired | frame: its first page does not show the two at odds |
| `b251_lightning_under` | The Lightning Under the Banyan | repaired | frame: an emergency on its first page |
| `b252_basket_mangroves` | The Basket in the Mangroves | repaired | frame: its first page does not show the two at odds |
| `b256_traveller` | The Traveller Who Collects Names | repaired | frame: an ending harms a villager |
| `b261_dream_sharing_tea` | The Dream-Sharing Tea | repaired | frame: its first page does not show the two at odds |
| `b268_mask_carver_faces` | The Mask Carver's New Faces | repaired | frame: its first page does not show the two at odds |
| `b270_festival_floating` | The Festival of Floating Lanterns | repaired | frame: its first page does not show the two at odds |
| `b271_polished_shell` | The Polished Shell Mirror | repaired | frame: its first page does not show the two at odds |
| `b273_elders` | The Elders' Anniversary Wish | repaired | frame: its first page does not show the two at odds |
| `b275_lights_reef` | The Lights on the Reef | repaired | frame: its first page does not show the two at odds |
| `b278_cook_lost_taste` | The Cook Who Lost (His/Her) Taste | repaired | frame: its first page does not show the two at odds |
| `b279_hermit_children` | The Hermit's Children | repaired | frame: its first page does not show the two at odds |
| `b280_two_carved_totems` | The Two Carved Totems | repaired | frame: its first page does not show the two at odds |
| `b281_lotus_opened_dawn` | The Lotus That Opened at Dawn | repaired | frame: its first page does not show the two at odds |
| `b285_masks_harvest` | The Masks of the Harvest Dance | repaired | frame: its first page does not show the two at odds |
| `b287_fever_burns_away` | The Fever That Burns Away Names | repaired | frame: its first page does not show the two at odds |
| `b289_huts_stilts` | The Huts on Stilts | repaired | frame: its first page does not show the two at odds |
| `b290_sleepwalker` | The Sleepwalker on the Cliffs | repaired | frame: its first page does not show the two at odds |
| `b293_potter_clay` | The Potter's Clay Figures | repaired | frame: its first page does not show the two at odds |
| `b294_eel_twin_pools` | The Eel of the Twin Pools | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `b299_oldest_hut_falls` | The Oldest Hut Falls Down | repaired | frame: its first page does not show the two at odds |
| `b304_waterfall_two` | The Waterfall of Two Rivers | repaired | frame: its first page does not show the two at odds |
| `b305_coconut_cried` | The Coconut That Cried | repaired | frame: its first page does not show the two at odds |
| `b306_pale_blossoms` | The Pale Blossoms of the Ridge | repaired | frame: its first page does not show the two at odds |
| `b312_apprentice_roof` | The Apprentice's First Roof | repaired | frame: its first page does not show the two at odds |
| `b315_storm_gourd` | The Storm Gourd | repaired | frame: an emergency on its first page |
| `b320_sister_hills` | The Little Sister of the Hills | repaired | frame: its first page does not show the two at odds |
| `b324_hollow_log_drum` | The Hollow-Log Drum | repaired | frame: an ending harms a villager |
| `b326_double_banana` | The Double Banana | repaired | frame: its first page does not show the two at odds |
| `b331_basket_turtle` | The Basket on the Turtle's Back | repaired | frame: its first page does not show the two at odds |
| `b333_two_looked_alike` | The Two Who Looked Alike | repaired | frame: its first page does not show the two at odds |
| `b336_lazy_river` | The Lazy River | repaired | frame: its first page does not show the two at odds |
| `b338_storm_season` | The Storm Season | repaired | frame: its first page does not show the two at odds |
| `b340_shell_doubles` | The Shell That Doubles | repaired | frame: its first page does not show the two at odds |
| `b341_octopus_fish_trap` | The Octopus in the Fish Trap | repaired | frame: its first page does not show the two at odds |
| `b345_games_hill` | The Games With the Hill Village | repaired | frame: its first page does not show the two at odds |
| `b349_teenagers_cave` | The Teenagers in the Cave | repaired | frame: its first page does not show the two at odds |
| `blf01_good_morning_sun` | Good Morning, Sun | repaired | frame: its first page does not show the two at odds |
| `blf02_joining` | Not Joining In | repaired | frame: its first page does not show the two at odds |
| `blf03_are_spirits_real` | Are Spirits Real? | repaired | frame: its first page does not show the two at odds |
| `blf05_offering_pig` | The Offering and the Pig | repaired | frame: its first page does not show the two at odds |
| `blf06_prayer_under` | A Prayer Under (his/her) Breath | repaired | frame: its first page does not show the two at odds |
| `blf07_blessing_canoe` | Blessing the Canoe | repaired | frame: its first page does not show the two at odds |
| `blf08_teen_stopped` | The Teen Who Stopped Believing | repaired | frame: its first page does not show the two at odds |
| `blf09_belief_seventy` | Belief at Seventy | repaired | frame: its first page does not show the two at odds |
| `blf10_question_fire` | The Question at the Fire | repaired | frame: its first page does not show the two at odds |
| `blf12_quiet_day` | A Quiet Day | repaired | frame: its first page does not show the two at odds |
| `blf13_pebble_shrine` | The Pebble Shrine | repaired | frame: its first page does not show the two at odds |
| `blf14_spiritual_leader` | The Spiritual Leader's Doubts | repaired | frame: its first page does not show the two at odds |
| `blf15_just_interested` | Just Not Interested | repaired | frame: its first page does not show the two at odds |
| `blf16_name_everyone` | The Name Everyone Uses Now | repaired | frame: its first page does not show the two at odds |
| `blf17_strong_arms` | Strong Arms | repaired | frame: its first page does not show the two at odds |
| `blf18_flowers_his_hair` | Flowers in His Hair | repaired | frame: its first page does not show the two at odds |
| `blf19_are_you_boy_girl` | Are You a Boy or a Girl? | repaired | frame: its first page does not show the two at odds |
| `blf20_stone_doesnt` | A Stone That Doesn't Cure Colds | repaired | frame: its first page does not show the two at odds |
| `blf21_moment_silence` | A Moment of Silence | repaired | frame: its first page does not show the two at odds |
| `blf22_night_walk` | The Night Walk | repaired | frame: its first page does not show the two at odds |
| `blf23_all_these_years` | All These Years, and We Never Asked | repaired | frame: its first page does not show the two at odds |
| `blf24_same_prayer` | The Same Prayer, Different Words | repaired | frame: its first page does not show the two at odds |
| `blf25_rain_song` | The Rain Song | repaired | frame: its first page does not show the two at odds |
| `blf26_isolan_feast` | An Isolan at the Feast | repaired | frame: its first page does not show the two at odds |
| `blf27_songs_across` | Songs Across the Clearing | repaired | frame: its first page does not show the two at odds |
| `blf28_old_charm_lost` | The Old Charm, Lost | repaired | frame: its first page does not show the two at odds |
| `blf29_brightest_wrap` | The Brightest Wrap on Isola | repaired | frame: its first page does not show the two at odds |
| `blf30_long_hair` | Long Hair | repaired | frame: its first page does not show the two at odds |
| `blf31_do_you_like` | Do You Like Anyone? | repaired | frame: its first page does not show the two at odds |
| `blf32_questions` | Questions for the Spiritual Leader | repaired | frame: its first page does not show the two at odds |
| `blf33_ready_tell` | Not Ready to Tell the Family | repaired | frame: its first page does not show the two at odds |
| `blf34_newcomer_prayers` | The Newcomer's Prayers | repaired | frame: its first page does not show the two at odds |
| `blf35_coming_back` | Coming Back to It | repaired | frame: its first page does not show the two at odds |
| `blf37_i_just_come` | I Just Come for the Singing | repaired | frame: its first page does not show the two at odds |
| `blf38_mask_carver` | The Mask Carver | repaired | frame: its first page does not show the two at odds |
| `blf39_two_ways_reading` | Two Ways of Reading the Sky | repaired | frame: its first page does not show the two at odds |
| `blf40_just` | Just (name1) | repaired | frame: its first page does not show the two at odds |
| `blf41_thanks_sea` | Thanks to the Sea | repaired | frame: its first page does not show the two at odds |
| `blf42_knocked_over` | The Knocked-Over Shrine | repaired | frame: its first page does not show the two at odds |
| `blf43_every_story_true` | Every Story Is True | repaired | frame: its first page does not show the two at odds |
| `blf44_food_wont_eat` | The Food (he/she) Won't Eat | repaired | frame: its first page does not show the two at odds |
| `blf46_way_dress` | The Different Way to Dress for the Festival | repaired | frame: its first page does not show the two at odds |
| `blf47_thinking_about` | Thinking About the Big Question | repaired | frame: its first page does not show the two at odds |
| `blf48_proud_odd` | Proud to Be Odd | repaired | frame: its first page does not show the two at odds |
| `blf49_nothing_explain` | Nothing to Explain | repaired | frame: its first page does not show the two at odds |
| `c5a003_potter_rival` | The Potter's Rival | repaired | frame: its first page names fewer than two cast villagers |
| `c5a009_alchemist_debt` | The Alchemist's Debt | repaired | frame: its first page does not show the two at odds |
| `c5a014_crystal_lens` | The Crystal Lens | repaired | frame: its first page does not show the two at odds |
| `c5a019_falling_contest` | The Falling Contest | repaired | frame: an emergency on its first page |
| `c5a026_bridge_calc` | The Bridge Calculation | repaired | frame: its first page does not show the two at odds |
| `c5a032_trial_balance` | The Trial of Balance | repaired | frame: its first page does not show the two at odds |
| `c5a047_conservator` | The Conservator's Choice | repaired | frame: its first page names fewer than two cast villagers |
| `c5b001_fireside_chorus` | Fireside Chorus | repaired | frame: its first page does not show the two at odds |
| `c5b002_old_story` | The Old Story | repaired | frame: its first page does not show the two at odds |
| `c5b003_small_gift` | A Small Gift | repaired | frame: its first page does not show the two at odds |
| `c5b004_patient_teacher` | The Patient Teacher | repaired | frame: its first page does not show the two at odds |
| `c5b006_hard_question` | The Difficult Question | repaired | frame: its first page does not show the two at odds |
| `c5b009_reach_stars` | The Reach of Stars | repaired | frame: its first page does not show the two at odds |
| `c5b010_where_spirits` | Where the Spirits Go | repaired | frame: its first page does not show the two at odds |
| `c5b012_life_ahead` | The Life Ahead | repaired | frame: its first page does not show the two at odds |
| `c5b013_old_mistake` | The Old Mistake | repaired | frame: its first page does not show the two at odds |
| `c5b014_unfair_blame` | The Unfair Blame | repaired | frame: its first page does not show the two at odds |
| `c5b015_braided_hair` | Braided Hair | repaired | frame: its first page does not show the two at odds |
| `c5b018_wandering` | The Wandering Worker | repaired | frame: its first page does not show the two at odds |
| `c5b020_quiet_meal` | The Quiet Meal | repaired | frame: its first page does not show the two at odds |
| `c5b021_forgotten_name` | The Forgotten Name | repaired | frame: its first page does not show the two at odds |
| `c5b022_borrowed_comb` | The Borrowed Comb | repaired | frame: its first page does not show the two at odds |
| `c5b025_long_goodbye` | The Long Goodbye | repaired | frame: its first page does not show the two at odds |
| `c5b026_new_neighbor` | The New Neighbor | repaired | frame: its first page does not show the two at odds |
| `c5b029_broken_toy` | The Broken Toy | repaired | frame: its first page does not show the two at odds |
| `c5b030_fairness` | The Question of Fairness | repaired | frame: its first page does not show the two at odds |
| `c5b031_smallest_helper` | The Smallest Helper | repaired | frame: its first page names fewer than two cast villagers |
| `c5b032_missing_hug` | The Missing Hug | repaired | frame: its first page does not show the two at odds |
| `c5b033_growing_child` | The Growing Child | repaired | frame: its first page does not show the two at odds |
| `c5b035_resemblance` | The Family Resemblance | repaired | frame: its first page names fewer than two cast villagers |
| `c5b036_handmade` | The Handmade Bracelet | repaired | frame: its first page does not show the two at odds |
| `c5b037_honest_answer` | The Honest Answer | repaired | frame: its first page does not show the two at odds |
| `c5b042_little_joke` | The Little Joke | repaired | frame: its first page does not show the two at odds |
| `c5b043_shared_secret` | The Shared Secret | repaired | frame: its first page does not show the two at odds |
| `c5b049_long_walk` | The Long Walk | repaired | frame: its first page does not show the two at odds |
| `c5b052_mended_shirt` | The Mended Shirt | repaired | frame: its first page does not show the two at odds |
| `c5b053_extra_portion` | The Extra Portion | repaired | frame: its first page does not show the two at odds |
| `c5b057_cloud_shapes` | The Cloud Shapes | repaired | frame: its first page names fewer than two cast villagers |
| `c5b059_future_village` | The Future Village | repaired | frame: its first page does not show the two at odds |
| `c5b061_old_rival` | The Old Rival | repaired | frame: an emergency on its first page |
| `c5b068_stolen_moment` | The Stolen Moment | repaired | frame: its first page does not show the two at odds |
| `c5b072_tradition` | The Little Tradition | repaired | frame: its first page does not show the two at odds |
| `c5b074_last_ember` | The Last Ember | repaired | frame: its first page does not show the two at odds |
| `c5b077_story_stars` | The Story of the Stars | repaired | frame: its first page does not show the two at odds |
| `c5b078_unspoken_worry` | The Unspoken Worry | repaired | frame: its first page does not show the two at odds |
| `c5b079_lost_argument` | The Lost Argument | repaired | frame: its first page names fewer than two cast villagers |
| `c5b080_forgiveness` | The Unexpected Forgiveness | repaired | frame: its first page does not show the two at odds |
| `c5b082_child_drawing` | The Child's Drawing | repaired | frame: its first page does not show the two at odds |
| `c5b083_future_elder` | The Future Elder | repaired | frame: its first page does not show the two at odds |
| `c5b084_difficult` | The Difficult Choice | repaired | frame: its first page does not show the two at odds |
| `c5b087_thankful` | The Thankful Apprentice | repaired | frame: its first page does not show the two at odds |
| `c5b088_weathered_hands` | The Weathered Hands | repaired | frame: its first page does not show the two at odds |
| `c5b089_uncertain` | The Uncertain Belief | repaired | frame: its first page does not show the two at odds |
| `c5b094_reconciliation` | The Quiet Reconciliation | repaired | frame: its first page does not show the two at odds |
| `c5b097_borrowed_story` | The Borrowed Story | repaired | frame: its first page does not show the two at odds |
| `c5b098_first_lesson` | The First Lesson | repaired | frame: its first page does not show the two at odds |
| `c5b099_evening` | The Evening Questions | repaired | frame: its first page does not show the two at odds |
| `c5b100_one_stayed` | The One Who Stayed | repaired | frame: its first page does not show the two at odds |
| `c5c002_rain_apology` | The Rain Apology | repaired | frame: its first page names fewer than two cast villagers |
| `c5c003_crooked_braid` | The Crooked Braid | repaired | frame: its first page does not show the two at odds |
| `c5c004_empty_nest` | The First Empty Nest | repaired | frame: its first page does not show the two at odds |
| `c5c006_friend_friend` | The Friend of a Friend | repaired | frame: its first page does not show the two at odds |
| `c5c009_pebbles` | The Pebble Collection | repaired | frame: its first page does not show the two at odds |
| `c5c014_seatmates` | The Unlikely Seatmates | repaired | frame: its first page does not show the two at odds |
| `c5c021_tidy_doorsteps` | The Quiet Competition | repaired | frame: its first page does not show the two at odds |
| `c5c024_real_friend` | The First Real Friend | repaired | frame: its first page does not show the two at odds |
| `c5c025_small_sandals` | The Too-Small Sandals | repaired | frame: its first page does not show the two at odds |
| `c5c026_unasked` | The Unasked Question | repaired | frame: its first page does not show the two at odds |
| `c5c029_apology_worked` | The Apology That Worked | repaired | frame: its first page does not show the two at odds |
| `c5c030_apology_didnt` | The Apology That Didn't | repaired | frame: its first page does not show the two at odds |
| `c5c033_pot_washer` | The Uncelebrated Helper | repaired | frame: its first page does not show the two at odds |
| `c5c035_great_nothing` | The Great Nothing | repaired | frame: its first page does not show the two at odds |
| `c5c041_bad_drawing` | The Bad Drawing | repaired | frame: its first page does not show the two at odds |
| `c5c042_long_walk_home` | The Long Walk Home | repaired | frame: its first page does not show the two at odds |
| `c5c043_wrong_name` | The Wrong Name | repaired | frame: its first page does not show the two at odds |
| `c5c047_last_stitch` | The Last Stitch | repaired | frame: its first page does not show the two at odds |
| `c5dn002_wrong` | The Wrong Apprenticeship | repaired | frame: its first page does not show the two at odds |
| `c5dn006_first_failure` | The First Failure | repaired | frame: its first page does not show the two at odds |
| `c5dn007_unfair` | The Unfair Comparison | repaired | frame: its first page does not show the two at odds |
| `c5dn009_first_candy` | The First Candy | repaired | frame: its first page does not show the two at odds |
| `c5dn011_crunch_contest` | The Crunch Contest | repaired | frame: its first page does not show the two at odds |
| `c5dn014_uninvited` | The Uninvited Taster | repaired | frame: its first page does not show the two at odds |
| `c5dn016_oddly_popular` | The Oddly Popular Stew | repaired | frame: its first page does not show the two at odds |
| `c5dn024_ring_mushrooms` | The Ring of Mushrooms | repaired | frame: its first page does not show the two at odds |
| `c5dn027_hair_string` | The Hair-String Harp | repaired | frame: its first page does not show the two at odds |
| `c5dn028_hollow_log` | The Hollow Log | repaired | frame: its first page does not show the two at odds |
| `c5dn030_sea_flute` | The Sea-Flute | repaired | frame: its first page does not show the two at odds |
| `c5dn031_night_wrong` | The Night of Wrong Notes | repaired | frame: its first page does not show the two at odds |
| `c5dn033_archery_lesson` | The Archery Lesson | repaired | frame: its first page does not show the two at odds |
| `c5dn034_archer_choice` | The Archer's Choice | repaired | frame: its first page does not show the two at odds |
| `c5dn035_shield_drum` | The Shield and Drum | repaired | frame: its first page does not show the two at odds |
| `c5dn038_hardened` | The Hardened Mentor | repaired | frame: its first page does not show the two at odds |
| `c5dn044_listening` | The Listening Bench | repaired | frame: its first page does not show the two at odds |
| `c5dn046_new_bed` | The New Bed | repaired | frame: its first page does not show the two at odds |
| `c5dn047_many_ones` | Too Many Little Ones | repaired | frame: its first page does not show the two at odds |
| `c5dn051_overheard` | The Overheard Remark | repaired | frame: its first page does not show the two at odds |
| `c5dn052_third_friend` | The Third Friend | repaired | frame: its first page does not show the two at odds |
| `c5dn054_false_alarm` | The False Alarm | repaired | frame: its first page does not show the two at odds |
| `c5dn055_secret_club` | The Secret Club | repaired | frame: its first page does not show the two at odds |
| `c5dn056_child_never` | The Child Who Never Cries | repaired | frame: its first page does not show the two at odds |
| `c5dn058_elder` | The Elder's Classroom | repaired | frame: its first page does not show the two at odds |
| `c5dn059_sleepover` | The First Sleepover | repaired | frame: its first page does not show the two at odds |
| `c5dn060_accidental` | The Accidental Holiday | repaired | frame: its first page does not show the two at odds |
| `c5dn062_name_nobody` | The Name Nobody Uses | repaired | frame: its first page does not show the two at odds |
| `c5dn064_last_seat` | The Last Seat | repaired | frame: its first page does not show the two at odds |
| `c5dn066_awkward` | The Awkward Reunion | repaired | frame: its first page does not show the two at odds |
| `c5dn069_unimportant` | The Unimportant Discovery | repaired | frame: its first page does not show the two at odds |
| `c5ev001_pattern_keeper` | The Pattern Keeper | repaired | frame: its first page does not show the two at odds |
| `c5ev002_rainproof` | The Rainproof Basket | repaired | frame: its first page does not show the two at odds |
| `c5ev003_doll_three` | The Doll with Three Names | repaired | frame: its first page does not show the two at odds |
| `c5ev004_moving_toy` | The Moving Toy | repaired | frame: its first page does not show the two at odds |
| `c5ev010_borrowed` | The Borrowed Needle | repaired | frame: its first page does not show the two at odds |
| `c5ev011_island_table` | The Island Table | repaired | frame: its first page does not show the two at odds |
| `c5ev012_shellfish_tide` | The Shellfish Tide | repaired | frame: its first page does not show the two at odds |
| `c5ev014_egg_debate` | The Egg Debate | repaired | frame: its first page does not show the two at odds |
| `c5ev018_sea_garden` | The Sea Garden | repaired | frame: its first page does not show the two at odds |
| `c5ev019_smoked_catch` | The Smoked Catch | repaired | frame: an emergency on its first page |
| `c5ev021_swimming` | The Swimming Lesson | repaired | frame: its first page does not show the two at odds |
| `c5ev027_cold_night` | The Cold Night | repaired | frame: its first page does not show the two at odds |
| `c5ev028_storm_listener` | The Storm Listener | repaired | frame: its first page does not show the two at odds |
| `c5ev029_flood_marker` | The Flood Marker | repaired | frame: its first page does not show the two at odds |
| `c5ev031_dance_knows` | The Dance No One Knows | repaired | frame: its first page does not show the two at odds |
| `c5ev034_confident` | The Confident Failure | repaired | frame: its first page does not show the two at odds |
| `c5ev035_doubting` | The Doubting Friend | repaired | frame: its first page does not show the two at odds |
| `c5ev037_strength` | The Strength Nobody Saw | repaired | frame: its first page does not show the two at odds |
| `c5ev048_gods_silence` | The Gods' Silence | repaired | frame: its first page does not show the two at odds |
| `day01_everything` | Everything Tastes Good Today | repaired | frame: its first page does not show the two at odds |
| `day02_grumpy_reason` | Grumpy for No Reason | repaired | frame: its first page does not show the two at odds |
| `day03_three_good` | Three Good Things Before Breakfast | repaired | frame: its first page does not show the two at odds |
| `day04_perfect_drying` | The Perfect Drying Wind | repaired | frame: its first page does not show the two at odds |
| `day05_sunburnt_nose` | Sunburnt Nose | repaired | frame: its first page does not show the two at odds |
| `day06_everywhere_goes` | Everywhere (name1) Goes | repaired | frame: its first page does not show the two at odds |
| `day08_song` | That Song | repaired | frame: its first page does not show the two at odds |
| `day09_goat_ate_lunch` | The Goat Ate Lunch | repaired | frame: its first page does not show the two at odds |
| `day10_just_time` | Just in Time | repaired | frame: its first page does not show the two at odds |
| `day12_everyone` | Everyone Is Cheerful Except (name1) | repaired | frame: its first page does not show the two at odds |
| `day13_nap_ate` | The Nap That Ate the Afternoon | repaired | frame: its first page does not show the two at odds |
| `day14_sand_everything` | Sand in Everything | repaired | frame: its first page does not show the two at odds |
| `day15_best_stick` | The Best Stick | repaired | frame: its first page does not show the two at odds |
| `day16_wall_fell_down` | The Wall That Fell Down | repaired | frame: its first page does not show the two at odds |
| `day17_hello_hello` | Hello, Hello, Hello | repaired | frame: its first page does not show the two at odds |
| `day18_tired_perfect` | Too Tired for a Perfect Day | repaired | frame: its first page does not show the two at odds |
| `day19_everything` | Everything Ripened at Once | repaired | frame: its first page does not show the two at odds |
| `day20_bird_door` | The Bird by the Door | repaired | frame: its first page does not show the two at odds |
| `day22_wet_sandals` | Wet Sandals | repaired | frame: its first page does not show the two at odds |
| `day23_puddle_day` | Puddle Day | repaired | frame: its first page does not show the two at odds |
| `day25_harder_day` | A Harder Day | repaired | frame: its first page does not show the two at odds |
| `day27_too_hot` | Too Hot | repaired | frame: its first page does not show the two at odds |
| `day29_first_ripe_melon` | The First Ripe Melon | repaired | frame: its first page does not show the two at odds |
| `day30_lost_knife_found` | Lost a Knife, Found a Shell | repaired | frame: its first page does not show the two at odds |
| `day31_praised_wrong` | Praised for the Wrong Thing | repaired | frame: its first page does not show the two at odds |
| `day32_wrong_name_three` | Wrong Name, Three Times | repaired | frame: its first page does not show the two at odds |
| `day33_fire_wouldnt` | The Fire That Wouldn't Light | repaired | frame: its first page does not show the two at odds |
| `day34_feeling_splendid` | Feeling Splendid | repaired | frame: its first page does not show the two at odds |
| `day35_jar_wont_open` | The Jar That Won't Open | repaired | frame: its first page does not show the two at odds |
| `day36_watching_rain` | Watching the Rain | repaired | frame: its first page does not show the two at odds |
| `day38_kind_reason` | Kind for No Reason | repaired | frame: its first page does not show the two at odds |
| `day39_mosquito_night` | The Mosquito Night | repaired | frame: its first page does not show the two at odds |
| `day40_restless` | Restless | repaired | frame: its first page does not show the two at odds |
| `day41_leave_me_please` | Leave Me Be, Please | repaired | frame: its first page does not show the two at odds |
| `day42_smell_fish_racks` | The Smell of the Fish Racks | repaired | frame: its first page does not show the two at odds |
| `day43_cloud_shapes` | Cloud Shapes | repaired | frame: its first page does not show the two at odds |
| `day44_misunderstanding` | The Little Misunderstanding | repaired | frame: its first page does not show the two at odds |
| `day45_bad_person` | A Bad Day for a Small Person | repaired | frame: its first page does not show the two at odds |
| `day46_bored_cross` | Bored and Cross | repaired | frame: its first page does not show the two at odds |
| `day47_best_mango_year` | The Best Mango of the Year | repaired | frame: its first page does not show the two at odds |
| `day48_perfect_skipping` | The Perfect Skipping Stone | repaired | frame: its first page does not show the two at odds |
| `day50_how_your_day` | How Was Your Day? | repaired | frame: its first page does not show the two at odds |
| `dep02_week_away` | The Week Away | repaired | frame: its first page does not show the two at odds |
| `dep03_too_much_carry` | Too Much to Carry | repaired | frame: its first page does not show the two at odds |
| `dep05_empty_side_hut` | The Empty Side of the Hut | repaired | frame: its first page does not show the two at odds |
| `dep07_canoe_kept_going` | The Canoe That Kept Going | repaired | frame: its first page does not show the two at odds |
| `dep08_sound_dogs_night` | The Sound of Dogs at Night | repaired | frame: an emergency on its first page |
| `dep12_running_away_big` | Running Away to the Big Rock | repaired | frame: its first page does not show the two at odds |
| `dep14_hut_too_big_now` | The Hut Is Too Big Now | repaired | frame: its first page does not show the two at odds |
| `dep15_walk_far_beach` | The Walk to the Far Beach | repaired | frame: its first page does not show the two at odds |
| `dep17_looking_back` | Looking Back | repaired | frame: its first page does not show the two at odds |
| `dep18_one_place_canoe` | One Place in the Canoe | repaired | frame: its first page does not show the two at odds |
| `dep20_moving_day` | Moving Day | repaired | frame: its first page does not show the two at odds |
| `dep21_home_already` | Home Already? | repaired | frame: its first page does not show the two at odds |
| `dep24_halfway_there` | Halfway There | repaired | frame: its first page does not show the two at odds |
| `dep26_will_you_go_away` | Will You Go Away Too? | repaired | frame: its first page does not show the two at odds |
| `dep28_leaving_fire` | Leaving the Fire Early | repaired | frame: its first page does not show the two at odds |
| `dep29_learning` | Learning Elsewhere | repaired | frame: its first page does not show the two at odds |
| `dep31_shell_each_day` | A Shell for Each Day | repaired | frame: its first page does not show the two at odds |
| `dep34_dog_wanted_come` | The Dog Who Wanted to Come | repaired | frame: its first page does not show the two at odds |
| `dep35_nobody_noticed` | Nobody Noticed | repaired | frame: its first page does not show the two at odds |
| `dep37_your_own_hut` | Your Own Hut | repaired | frame: its first page does not show the two at odds |
| `dep38_season_away` | The Season Away from the Canoes | repaired | frame: its first page does not show the two at odds |
| `dep39_way_home_written` | The Way Home, Written Down | repaired | frame: its first page does not show the two at odds |
| `dep41_saying_goodbye` | Saying Goodbye to a Hut | repaired | frame: an emergency on its first page |
| `dep43_first_sleepover` | The First Sleepover | repaired | frame: its first page does not show the two at odds |
| `dep44_borrowing_hut` | Borrowing a Hut | repaired | frame: its first page does not show the two at odds |
| `dep45_message_gourd` | The Message in the Gourd | repaired | frame: its first page does not show the two at odds |
| `dep46_walk_far_beach` | The Last Walk to the Far Beach | repaired | frame: its first page does not show the two at odds |
| `dep49_hill_where_you` | The Hill Where You Can See Both Ways | repaired | frame: its first page does not show the two at odds |
| `dep50_still_here` | Still Here | repaired | frame: its first page does not show the two at odds |
| `div03_ear_trumpet` | The Ear Trumpet | repaired | frame: its first page does not show the two at odds |
| `div04_map_arm` | The Map on (name1)'s Arm | repaired | frame: its first page does not show the two at odds |
| `div05_tallest_doorway` | The Tallest Doorway in the Village | repaired | frame: its first page does not show the two at odds |
| `div06_height_racks` | The Height of the Racks | repaired | frame: its first page does not show the two at odds |
| `div07_hat_weaver` | The Hat Weaver | repaired | frame: its first page does not show the two at odds |
| `div08_paint_around` | Paint Around It | repaired | frame: its first page does not show the two at odds |
| `div09_signs_water` | Signs on the Water | repaired | frame: its first page does not show the two at odds |
| `div10_baskets_path` | Baskets in the Path | repaired | frame: its first page does not show the two at odds |
| `div11_ask_first` | Ask First | repaired | frame: its first page does not show the two at odds |
| `div12_leg_fits` | The Leg That Fits | repaired | frame: its first page does not show the two at odds |
| `div13_smoky_festival` | The Smoky Festival | repaired | frame: its first page does not show the two at odds |
| `div15_garden` | In the Garden | repaired | frame: its first page does not show the two at odds |
| `div16_knot` | (name1)'s Knot | repaired | frame: its first page does not show the two at odds |
| `div17_windows_eyes` | Little Windows for the Eyes | repaired | frame: its first page does not show the two at odds |
| `div18_way_says_hello` | The Way (name1) Says Hello | repaired | frame: its first page does not show the two at odds |
| `div19_comb_snapped` | The Comb That Snapped | repaired | frame: its first page does not show the two at odds |
| `div20_nothing_comb` | Nothing to Comb | repaired | frame: its first page does not show the two at odds |
| `div23_looking_two_ways` | Looking Two Ways | repaired | frame: its first page does not show the two at odds |
| `div24_counting_twelve` | Counting to Twelve | repaired | frame: its first page does not show the two at odds |
| `div25_guarding` | Guarding the Crutches | repaired | frame: its first page does not show the two at odds |
| `div26_healer_watches` | The Healer Who Watches | repaired | frame: its first page does not show the two at odds |
| `div27_marks_wont_stay` | The Marks That Won't Stay Still | repaired | frame: its first page does not show the two at odds |
| `div28_something_hands` | Something for the Hands | repaired | frame: its first page does not show the two at odds |
| `div29_two_languages` | Two Languages at Dinner | repaired | frame: its first page does not show the two at odds |
| `div30_race` | The Race | repaired | frame: its first page does not show the two at odds |
| `div31_wobbly_pots` | The Wobbly Pots | repaired | frame: its first page does not show the two at odds |
| `div33_twenty_silver` | Twenty and Silver | repaired | frame: its first page does not show the two at odds |
| `div34_red_green` | The Red That Was Green | repaired | frame: its first page does not show the two at odds |
| `div35_four_hundred` | Four Hundred Freckles | repaired | frame: its first page does not show the two at odds |
| `div36_catching` | Not Catching | repaired | frame: its first page does not show the two at odds |
| `div37_big_marks` | Big Marks | repaired | frame: its first page does not show the two at odds |
| `div38_sign` | The Sign for (name2) | repaired | frame: its first page does not show the two at odds |
| `div39_grey_days` | The Grey Days | repaired | frame: its first page does not show the two at odds |
| `div40_shells_brace` | Shells on the Brace | repaired | frame: its first page does not show the two at odds |
| `div42_cuff` | The Cuff | repaired | frame: its first page does not show the two at odds |
| `div44_kids_look` | Kids Look | repaired | frame: its first page does not show the two at odds |
| `div45_only_ten` | Only Ten | repaired | frame: its first page does not show the two at odds |
| `div47_two_healers` | Two Healers, One Patient | repaired | 1 question(s) keep the author's order |
| `div48_where_goat_went` | Where the Goat Went | repaired | frame: its first page does not show the two at odds |
| `div49_muddiest_child` | The Muddiest Child | repaired | frame: its first page does not show the two at odds |
| `drm01_fish_bigger_me` | The Fish Bigger Than Me | repaired | frame: its first page does not show the two at odds |
| `drm02_everybody` | Everybody's Favorite Stew | repaired | frame: its first page does not show the two at odds |
| `drm03_hut_stilts` | The Hut on Stilts | repaired | frame: its first page does not show the two at odds |
| `drm04_top_island` | The Top of the Island | repaired | frame: its first page does not show the two at odds |
| `drm05_star_one_own` | A Star of One's Own | repaired | frame: its first page does not show the two at odds |
| `drm06_first_lesson` | The First Lesson | repaired | frame: its first page does not show the two at odds |
| `drm07_most_comfortable` | The Most Comfortable Hammock in the World | repaired | frame: its first page does not show the two at odds |
| `drm08_song_outlast_me` | A Song to Outlast Me | repaired | frame: its first page does not show the two at odds |
| `drm09_leader_line` | Leader of the Line | repaired | frame: its first page does not show the two at odds |
| `drm11_nose_flute` | The Nose Flute | repaired | frame: its first page does not show the two at odds |
| `drm12_every_fruit` | Every Fruit on the Island | repaired | frame: its first page does not show the two at odds |
| `drm13_close_enough` | Close Enough to Touch a Whale | repaired | frame: its first page does not show the two at odds |
| `drm15_canoe_own_making` | A Canoe of One's Own Making | repaired | frame: its first page does not show the two at odds |
| `drm17_night_highest` | A Night on the Highest Rock | repaired | frame: its first page does not show the two at odds |
| `drm20_someday_family` | Someday, a Family | repaired | frame: its first page does not show the two at odds |
| `drm21_island_never` | The Island (name1) Never Reached | repaired | frame: its first page does not show the two at odds |
| `drm22_leaf_wings` | The Leaf Wings | repaired | frame: its first page does not show the two at odds |
| `drm23_snort` | The Snort | repaired | frame: its first page does not show the two at odds |
| `drm24_sit_please` | Sit, Please | repaired | frame: its first page does not show the two at odds |
| `drm26_where_stream` | Where the Stream Begins | repaired | frame: its first page does not show the two at odds |
| `drm27_book_leaves` | The Book of Leaves | repaired | frame: its first page does not show the two at odds |
| `drm28_nobody_needs` | The Day Nobody Needs Anything | repaired | frame: its first page does not show the two at odds |
| `drm29_sunrise_sunset` | Sunrise and Sunset in One Day | repaired | frame: its first page does not show the two at odds |
| `drm30_dance` | The Dance | repaired | frame: its first page does not show the two at odds |
| `drm31_dream_quietly` | The Dream That Quietly Changed | repaired | frame: its first page does not show the two at odds |
| `drm32_two_friends_two` | Two Friends, Two Dreams | repaired | frame: its first page does not show the two at odds |
| `drm33_kite_carries` | The Kite That Carries Messages | repaired | frame: its first page does not show the two at odds |
| `drm34_tree_later` | A Tree for Later | repaired | frame: its first page does not show the two at odds |
| `drm35_two_fingers` | Two Fingers and a Whistle | repaired | frame: its first page does not show the two at odds |
| `drm36_pig_dreams` | The Pig of (name1)'s Dreams | repaired | frame: its first page does not show the two at odds |
| `drm37_cook_burns` | The Cook Who Burns Things | repaired | frame: its first page does not show the two at odds |
| `drm39_sharing_basket` | The Sharing Basket | repaired | frame: its first page does not show the two at odds |
| `drm40_what_everyone` | What Everyone Expected | repaired | frame: its first page does not show the two at odds |
| `drm41_mat_whole` | The Mat for the Whole Village | repaired | frame: its first page does not show the two at odds |
| `drm42_what_would_i_say` | What Would I Say to Them? | repaired | frame: its first page does not show the two at odds |
| `drm43_wish_jar` | The Wish Jar | repaired | frame: its first page does not show the two at odds |
| `drm44_beetle_name` | The Beetle with No Name | repaired | frame: its first page does not show the two at odds |
| `drm45_rock` | (name1)'s Rock | repaired | frame: its first page does not show the two at odds |
| `drm46_everyone` | Everyone's Favorite Food | repaired | frame: its first page does not show the two at odds |
| `drm48_master_last` | Master at Last | repaired | frame: its first page does not show the two at odds |
| `drm49_making_rain` | Making It Rain | repaired | frame: its first page does not show the two at odds |
| `fam201_hugs_kisses` | Hugs, Not Kisses | repaired | frame: its first page does not show the two at odds |
| `fam202_when_will_yours` | And When Will It Be Yours? | repaired | frame: its first page does not show the two at odds |
| `fam203_fun_one` | The Fun One | repaired | frame: its first page does not show the two at odds |
| `fam204_fish_nobody` | The Fish Nobody Bought | repaired | frame: its first page does not show the two at odds |
| `fam205_separate` | Separate Hammocks | repaired | frame: its first page does not show the two at odds |
| `fam206_raising_two` | Raising Two | repaired | frame: its first page does not show the two at odds |
| `fam207_quiet_siblings` | The Quiet Siblings | repaired | frame: its first page does not show the two at odds |
| `fam209_courting_fish` | Courting with Fish | repaired | frame: its first page does not show the two at odds |
| `fam210_children_thank` | No Children, Thank You | repaired | frame: its first page does not show the two at odds |
| `fam211_holding_hands` | Holding Hands at the Festival | repaired | frame: its first page does not show the two at odds |
| `fam212_flowers_frogs` | The Flowers and the Frogs | repaired | frame: its first page does not show the two at odds |
| `fam213_still_friends` | Still Friends | repaired | frame: its first page does not show the two at odds |
| `fam216_many_relatives` | Too Many Relatives | repaired | frame: its first page does not show the two at odds |
| `fam217_child_picked` | The Child Who Picked a Grandparent | repaired | frame: its first page does not show the two at odds |
| `fam218_parent_many` | One Parent, Too Many Hands Needed | repaired | frame: its first page does not show the two at odds |
| `fam219_cousin_always` | The Cousin Who Always Visits | repaired | frame: its first page does not show the two at odds |
| `fam220_right_now_love` | Not Right Now, Love | repaired | frame: its first page does not show the two at odds |
| `fam221_friends_live` | Friends Who Live Together | repaired | frame: its first page does not show the two at odds |
| `fam222_ceremony_they` | The Ceremony They Didn't Want | repaired | frame: its first page does not show the two at odds |
| `fam223_seen_two` | Seen as Two | repaired | frame: its first page does not show the two at odds |
| `fam224_partner_child` | The New Partner's Child | repaired | frame: its first page does not show the two at odds |
| `fam225_notes_bark` | Notes on Bark | repaired | frame: its first page does not show the two at odds |
| `fam226_little_jealous` | A Little Jealous | repaired | frame: its first page does not show the two at odds |
| `fam227_evening_walk` | The Evening Walk Alone | repaired | frame: its first page does not show the two at odds |
| `fam228_friends_after` | Friends, After All | repaired | frame: its first page does not show the two at odds |
| `fam229_friends_holding` | Old Friends Holding Hands | repaired | frame: its first page does not show the two at odds |
| `fam230_company_without` | Company Without Romance | repaired | frame: its first page does not show the two at odds |
| `fam231_id_like_raise` | I'd Like to Raise a Child | repaired | frame: its first page does not show the two at odds |
| `fam232_grandparent` | Grandparent Fishing Lessons | repaired | frame: its first page does not show the two at odds |
| `fam233_moving_out` | Moving Out | repaired | frame: its first page does not show the two at odds |
| `fam237_matchmaking` | The Matchmaking Children | repaired | frame: its first page does not show the two at odds |
| `fam238_family_worst` | The Family's Worst Jokes | repaired | frame: its first page does not show the two at odds |
| `fam239_two_huts_now` | Two Huts Now | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `fam241_gift_ran_away` | The Gift That Ran Away | repaired | frame: its first page does not show the two at odds |
| `fam243_when_are_you` | When Are You Going to Settle Down? | repaired | frame: its first page does not show the two at odds |
| `fam244_race_you_rock` | Race You to the Rock | repaired | frame: its first page does not show the two at odds |
| `fam245_two` | Two Grandparents, One Grandchild | repaired | frame: its first page does not show the two at odds |
| `fam246_first_say` | The First to Say It | repaired | frame: its first page does not show the two at odds |
| `fam247_everybody_uncle` | Everybody's Uncle, Everybody's Aunt | repaired | frame: its first page does not show the two at odds |
| `fam248_adopted` | The Adopted Tradition | repaired | frame: its first page does not show the two at odds |
| `fam249_much_affection` | Too Much Affection | repaired | frame: its first page does not show the two at odds |
| `fat05_first_hold` | The First Hold | repaired | frame: its first page does not show the two at odds |
| `fat06_feeding_test` | Feeding Is Not a Test | repaired | frame: its first page does not show the two at odds |
| `fat07_question` | The Unexpected Question | repaired | frame: its first page does not show the two at odds |
| `fat17_child_would_held` | The Child Who Would Not Be Held | repaired | 1 question(s) keep the author's order |
| `fat26_first_word` | The First Word | repaired | 1 question(s) keep the author's order |
| `fea01_fisher_fears` | The Fisher Who Fears Deep Water | repaired | frame: its first page does not show the two at odds |
| `fea02_small_fire_night` | A Small Fire at Night | repaired | frame: its first page does not show the two at odds |
| `fea03_when_thunder` | When the Thunder Comes | repaired | frame: its first page does not show the two at odds |
| `fea04_praise_doesnt` | The Praise That Doesn't Fit | repaired | frame: its first page does not show the two at odds |
| `fea05_faces_names` | Faces and Names | repaired | frame: its first page does not show the two at odds |
| `fea06_chickens` | The Chickens | repaired | frame: its first page does not show the two at odds |
| `fea07_left_out_game` | Left Out of the Game | repaired | frame: its first page does not show the two at odds |
| `fea08_knot_stomach` | The Knot in the Stomach | repaired | frame: its first page does not show the two at odds |
| `fea09_walls_roofs` | Walls, Not Roofs | repaired | frame: its first page does not show the two at odds |
| `fea10_something_stream` | Something in the Stream | repaired | frame: its first page does not show the two at odds |
| `fea11_new_baby` | The New Baby | repaired | frame: its first page does not show the two at odds |
| `fea12_ready` | Not Ready | repaired | frame: its first page does not show the two at odds |
| `fea13_contest` | The Contest | repaired | frame: its first page does not show the two at odds |
| `fea14_which_seeds` | Which Seeds? | repaired | frame: its first page does not show the two at odds |
| `fea15_rock_face` | The Rock with a Face | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `fea16_spider_corner` | The Spider in the Corner | repaired | frame: its first page does not show the two at odds |
| `fea17_checking_fire` | Checking the Fire | repaired | frame: its first page does not show the two at odds |
| `fea19_wrong_kind_hands` | The Wrong Kind of Hands | repaired | frame: its first page does not show the two at odds |
| `fea20_rumble` | The Rumble | repaired | frame: its first page does not show the two at odds |
| `fea21_under_palms` | Under the Palms | repaired | frame: its first page does not show the two at odds |
| `fea22_going_sea_caves` | Not Going Into the Sea Caves | repaired | frame: its first page does not show the two at odds |
| `fea23_goat_ledge` | The Goat on the Ledge | repaired | frame: its first page does not show the two at odds |
| `fea24_masks` | The Masks | repaired | frame: its first page does not show the two at odds |
| `fea25_will_remember` | Who Will Remember? | repaired | frame: its first page does not show the two at odds |
| `fea27_falling_dream` | The Falling Dream | repaired | frame: its first page does not show the two at odds |
| `fea28_new_fruit` | The New Fruit | repaired | frame: its first page does not show the two at odds |
| `fea29_too_small_see` | Too Small to See | repaired | frame: its first page does not show the two at odds |
| `fea30_what_will` | What Will the Teacher Think? | repaired | frame: its first page does not show the two at odds |
| `fea32_water_remembers` | The Water Remembers | repaired | frame: its first page does not show the two at odds |
| `fea34_rope_bridge` | The Rope Bridge | repaired | frame: its first page does not show the two at odds |
| `fea36_rain_rain` | Rain or No Rain | repaired | frame: its first page does not show the two at odds |
| `fea37_loose_tooth` | The Loose Tooth | repaired | frame: its first page does not show the two at odds |
| `fea38_under_canoe` | Under the Canoe Landing | repaired | frame: its first page does not show the two at odds |
| `fea39_new_hair` | The New Hair | repaired | frame: its first page does not show the two at odds |
| `fea40_gift_might_wrong` | The Gift That Might Be Wrong | repaired | frame: its first page does not show the two at odds |
| `fea41_words_welcome` | The Words of Welcome | repaired | frame: its first page does not show the two at odds |
| `fea43_too_good_last` | Too Good to Last | repaired | frame: its first page does not show the two at odds |
| `fea44_nothing_say` | Nothing to Say | repaired | frame: its first page does not show the two at odds |
| `fea45_sea_urchins` | Sea Urchins | repaired | frame: its first page does not show the two at odds |
| `fea46_waiting_answer` | Waiting for an Answer | repaired | frame: its first page does not show the two at odds |
| `fea48_question_nobody` | The Question Nobody Asked | repaired | frame: its first page does not show the two at odds |
| `fea49_high_rock` | The High Rock | repaired | frame: its first page does not show the two at odds |
| `fwk004_doorway_dream` | The Unfinished Dream | repaired | frame: its first page does not show the two at odds |
| `fwk007_forest_memory` | The Forest Remembers | repaired | frame: its first page does not show the two at odds |
| `fwk014_price_miracle` | The Price of a Miracle | repaired | frame: its first page does not show the two at odds |
| `fwk016_moon_followed` | The Moon That Followed | repaired | frame: its first page does not show the two at odds |
| `fwk017_broken_omen` | The Broken Omen | repaired | frame: its first page does not show the two at odds |
| `fwk018_unlucky_child` | The Unlucky Child | repaired | frame: its first page does not show the two at odds |
| `fwk020_fire_not_catch` | The Fire That Would Not Catch | repaired | frame: its first page does not show the two at odds |
| `fwk022_sacred_useful` | The Sacred and the Useful | repaired | frame: its first page does not show the two at odds |
| `fwk024_voice_volcano` | The Voice of the Volcano | repaired | frame: its first page does not show the two at odds |
| `fwk025_child_questions` | The Child Who Questioned Everything | repaired | frame: its first page does not show the two at odds |
| `fwk030_festival_signs` | The Festival Without Signs | repaired | frame: its first page does not show the two at odds |
| `fwk031_owns_wind` | Who Owns the Wind? | repaired | frame: its first page names fewer than two cast villagers |
| `fwk035_two_stories` | The Two True Stories | repaired | frame: its first page does not show the two at odds |
| `fwk036_unfair_harvest` | The Unfair Harvest | repaired | frame: its first page does not show the two at odds |
| `fwk041_trembling_hands` | The Healer's Trembling Hands | repaired | frame: its first page does not show the two at odds |
| `fwk042_builder_climb` | The Builder's Last Climb | repaired | frame: its first page does not show the two at odds |
| `fwk045_wrong_medicine` | The Wrong Medicine | repaired | frame: its first page does not show the two at odds |
| `fwk047_scholar_error` | The Scholar's Embarrassing Error | repaired | frame: its first page does not show the two at odds |
| `fwk050_explorer_risk` | The Reckless Explorer | repaired | frame: its first page does not show the two at odds |
| `fwk051_seamstress_face` | The Seamstress's New Face | repaired | frame: its first page does not show the two at odds |
| `fwk052_child_wants` | The Child Who Wants to Help | repaired | frame: its first page does not show the two at odds |
| `fwk054_rival_invite` | The Old Rival's Invitation | repaired | frame: its first page names fewer than two cast villagers |
| `fwk058_surpassed` | The Apprentice Who Surpassed the Master | repaired | frame: its first page does not show the two at odds |
| `he03_mask_hung_up_good` | The Mask Hung Up for Good | repaired | 1 question(s) keep the author's order |
| `he04_song_ones_before` | A Song for the Ones Before | repaired | frame: its first page does not show the two at odds |
| `he07_child_asks_about_hut` | The Child Who Asks About the Hut | repaired | frame: its first page does not show the two at odds |
| `he09_long_night_fire` | The Long Night Fire | repaired | frame: its first page does not show the two at odds |
| `he11_name_nobody_remembers` | The Name Nobody Remembers | repaired | frame: its first page does not show the two at odds |
| `he12_empty_place_fire` | The Empty Place at the Fire | repaired | frame: its first page does not show the two at odds |
| `he19_doing_their_own_way` | Doing It Their Own Way | repaired | frame: its first page does not show the two at odds |
| `he22_cold_snap_camp` | The Cold Snap at the Camp | repaired | frame: its first page does not show the two at odds |
| `he24_heathens_remembrance` | The Heathens' Remembrance | repaired | frame: its first page does not show the two at odds |
| `he25_heathen_toy_lost_found` | The Heathen Toy, Lost and Found | repaired | frame: its first page does not show the two at odds |
| `he27_missing_heathen_kids` | The Missing Heathen Kids | repaired | frame: its first page does not show the two at odds |
| `he30_argument_about_fire_pit` | The Argument About the Fire Pit | repaired | frame: an emergency on its first page; 1 question(s) keep the author's order |
| `he33_snoring_hut` | The Snoring Hut | repaired | frame: its first page does not show the two at odds |
| `he34_teaching_stone` | The Teaching Stone | repaired | frame: its first page does not show the two at odds |
| `he36_pig_camp` | Pig in the Camp | repaired | frame: its first page does not show the two at odds |
| `he37_mending_day` | Mending Day | repaired | frame: its first page does not show the two at odds |
| `he40_rain_dance_worked` | The Rain Dance That Worked, Probably | repaired | frame: its first page does not show the two at odds |
| `he41_twins_swapped_masks` | The Twins Who Swapped Masks | repaired | frame: its first page does not show the two at odds |
| `he43_elder_long_story` | The Elder's Long Story | repaired | frame: its first page does not show the two at odds |
| `he45_camp_night` | The Camp at Night | repaired | frame: its first page does not show the two at odds |
| `hea01_count_four_count` | Count to Four, Count to Six | repaired | frame: its first page does not show the two at odds |
| `hea02_tea_tastes` | The Tea That Tastes of Old Sandals | repaired | frame: its first page does not show the two at odds |
| `hea03_itchy_poultice` | The Itchy Poultice | repaired | frame: its first page does not show the two at odds |
| `hea04_under_breadfruit` | Under the Breadfruit Tree | repaired | frame: its first page does not show the two at odds |
| `hea05_second_opinion` | A Second Opinion | repaired | frame: its first page does not show the two at odds |
| `hea06_morning_walk` | The Morning Walk | repaired | frame: its first page does not show the two at odds |
| `hea07_spoon_canoe` | The Spoon That Was a Canoe | repaired | frame: its first page does not show the two at odds |
| `hea08_thank_you` | No, Thank You | repaired | frame: its first page does not show the two at odds |
| `hea09_hiccup_potion` | The Hiccup Potion | repaired | frame: its first page does not show the two at odds |
| `hea10_too_many_people` | Too Many People | repaired | frame: its first page does not show the two at odds |
| `hea11_same_steps_every` | The Same Steps Every Night | repaired | frame: its first page does not show the two at odds |
| `hea12_two_teas` | Two Teas | repaired | frame: its first page does not show the two at odds |
| `hea13_worrying_hour` | The Worrying Hour | repaired | frame: its first page does not show the two at odds |
| `hea14_morning_stretch` | The Morning Stretch | repaired | frame: its first page does not show the two at odds |
| `hea15_knot_bed` | The Knot by the Bed | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `hea16_something_hands` | Something for the Hands | repaired | frame: its first page does not show the two at odds |
| `hea17_things_healer` | The Things the Healer Doesn't Know | repaired | frame: its first page does not show the two at odds |
| `hea18_stone_game` | The Stone Game | repaired | frame: its first page does not show the two at odds |
| `hea20_count_three` | On the Count of Three | repaired | frame: its first page does not show the two at odds |
| `hea22_blessing` | The Blessing for the Headache | repaired | frame: its first page does not show the two at odds |
| `hea23_apprentice` | The Apprentice Forgets | repaired | frame: its first page does not show the two at odds |
| `hea24_resting_allowed` | Resting Is Allowed | repaired | frame: its first page does not show the two at odds |
| `hea25_grandmother` | Grandmother's Remedy | repaired | frame: its first page does not show the two at odds |
| `hea26_shaking_hands` | Shaking Hands, Steady Voice | repaired | frame: its first page does not show the two at odds |
| `hea27_cold_water_cure` | The Cold Water Cure | repaired | frame: its first page does not show the two at odds |
| `hea28_more_better` | More Is Not Better | repaired | frame: its first page does not show the two at odds |
| `hea29_my_story_tell` | Not My Story to Tell | repaired | frame: its first page does not show the two at odds |
| `hea30_grumpy_leg` | The Grumpy Leg | repaired | frame: its first page does not show the two at odds |
| `hea31_laughing_visit` | The Laughing Visit | repaired | frame: its first page does not show the two at odds |
| `hea32_burning_worries` | Burning the Worries | repaired | frame: its first page does not show the two at odds |
| `hea34_tight_chest` | The Tight Chest at the Market | repaired | frame: its first page does not show the two at odds |
| `hea36_ear_trumpet` | The Ear Trumpet | repaired | frame: its first page does not show the two at odds |
| `hea37_slower_wanted` | Slower Than (he/she) Wanted | repaired | frame: its first page does not show the two at odds |
| `hea38_steam_hut` | The Steam Hut | repaired | frame: its first page does not show the two at odds |
| `hea39_healer_carvings` | The Healer's Carvings | repaired | frame: its first page does not show the two at odds |
| `hea40_toothache` | The Toothache | repaired | frame: its first page does not show the two at odds |
| `hea41_calm_place` | The Calm Place | repaired | frame: its first page does not show the two at odds |
| `hea42_every_gloomy_day` | Not Every Gloomy Day | repaired | frame: its first page does not show the two at odds |
| `hea43_itch_nobody_can` | The Itch Nobody Can See | repaired | frame: its first page does not show the two at odds |
| `hea44_after_storm` | After the Storm | repaired | frame: its first page does not show the two at odds |
| `hea45_remedy_didnt` | The Remedy (name1) Didn't Want | repaired | frame: its first page does not show the two at odds |
| `hea46_swapped_cups` | The Swapped Cups | repaired | frame: its first page does not show the two at odds |
| `hea47_sitting_still` | Sitting Still | repaired | frame: its first page does not show the two at odds |
| `hea48_healer_bad_guess` | The Healer's Bad Guess | repaired | frame: its first page does not show the two at odds |
| `hea49_long_sleep` | The Long Sleep | repaired | frame: its first page does not show the two at odds |
| `hea50_hard_after_good` | A Hard Day After a Good Week | repaired | frame: its first page does not show the two at odds |
| `his01_festival_used` | The Festival That Used to Be in the Rain | repaired | frame: its first page does not show the two at odds |
| `his02_fisher_used_say` | As the Old Fisher Used to Say | repaired | frame: its first page does not show the two at odds |
| `his03_terraces_hill` | The Terraces on the Hill | repaired | frame: its first page does not show the two at odds |
| `his04_name_carved` | The Name Carved Twice | repaired | frame: its first page does not show the two at odds |
| `his05_song_nobody_can` | The Song Nobody Can Sing Well | repaired | frame: its first page does not show the two at odds |
| `his06_someone_lived` | Someone Small Lived Here | repaired | frame: its first page does not show the two at odds |
| `his07_path_nobody` | The Path Nobody Takes | repaired | frame: its first page does not show the two at odds |
| `his08_why_we_cover` | Why We Cover the Fires | repaired | frame: its first page does not show the two at odds |
| `his09_came_nothing` | Came with Nothing | repaired | frame: its first page does not show the two at odds |
| `his10_face_changed` | The Face That Was Changed | repaired | frame: its first page does not show the two at odds |
| `his11_feast_portions` | The Feast of Small Portions | repaired | frame: its first page does not show the two at odds |
| `his12_two_ways_tie` | Two Ways to Tie the Knot | repaired | frame: its first page does not show the two at odds |
| `his13_lullaby_nobody` | The Lullaby Nobody Understands | repaired | frame: its first page does not show the two at odds |
| `his14_gap_stones` | The Gap in the Stones | repaired | frame: its first page does not show the two at odds |
| `his15_year_pig` | The Year of the Pig | repaired | frame: its first page does not show the two at odds |
| `his16_apparently` | Very Old, Apparently | repaired | frame: its first page does not show the two at odds |
| `his17_wrong_hero` | The Wrong Hero | repaired | frame: its first page does not show the two at odds |
| `his18_unfinished` | The Unfinished Carving | repaired | frame: its first page does not show the two at odds |
| `his20_shell_money` | The Shell Money | repaired | frame: its first page does not show the two at odds |
| `his21_ending_changed` | The Ending That Changed | repaired | frame: its first page does not show the two at odds |
| `his22_stone_where_they` | The Stone Where They Stopped | repaired | frame: its first page does not show the two at odds |
| `his23_tidy_village` | The Tidy Village | repaired | frame: its first page does not show the two at odds |
| `his24_dish_everyone` | The Dish Everyone Pretends to Love | repaired | frame: its first page does not show the two at odds |
| `his25_grown_up_version` | The Grown-Up Version | repaired | frame: its first page does not show the two at odds |
| `his27_tally_sticks` | The Tally Sticks | repaired | frame: its first page does not show the two at odds |
| `his28_oldest_joke` | The Oldest Joke | repaired | frame: its first page does not show the two at odds |
| `his29_stone_resting` | The Stone That Is Resting | repaired | frame: its first page does not show the two at odds |
| `his30_wall_under_water` | The Wall Under the Water | repaired | frame: its first page does not show the two at odds |
| `his31_dance_eight` | The Dance for Eight | repaired | frame: its first page does not show the two at odds |
| `his32_forgotten_seeds` | The Forgotten Seeds | repaired | frame: its first page does not show the two at odds |
| `his33_handprints_cave` | The Handprints in the Cave | repaired | frame: its first page does not show the two at odds |
| `his34_feud_nobody` | The Feud Nobody Remembers Starting | repaired | frame: its first page does not show the two at odds |
| `his35_bundle_door` | The Bundle by the Door | repaired | frame: its first page does not show the two at odds |
| `his36_leader_nobody` | The Leader Nobody Remembers Anything About | repaired | frame: its first page does not show the two at odds |
| `his38_flood_line` | The Flood Line | repaired | frame: its first page does not show the two at odds |
| `his39_chant_nine_stars` | The Chant of Nine Stars | repaired | frame: its first page does not show the two at odds |
| `his40_remedy_wrong` | The Remedy That Was Wrong | repaired | frame: its first page does not show the two at odds |
| `his41_worn_nose` | The Worn Nose | repaired | frame: its first page does not show the two at odds |
| `his42_why_we_hop` | Why We Hop | repaired | frame: its first page does not show the two at odds |
| `his43_elder_there` | The Elder Who Was There | repaired | frame: its first page does not show the two at odds |
| `his44_wall_hooks` | The Wall of Hooks | repaired | frame: its first page does not show the two at odds |
| `his45_lost_black_pots` | The Lost Black Pots | repaired | frame: its first page does not show the two at odds |
| `his46_hiding_place` | The Hiding Place in the Cliff | repaired | frame: its first page does not show the two at odds |
| `his47_hero_cut_down` | The Hero Who Cut Down the Grove | repaired | frame: its first page does not show the two at odds |
| `his48_founding_play` | The Founding Play | repaired | frame: its first page does not show the two at odds |
| `his49_old_word_friend` | The Old Word for Friend | repaired | frame: its first page does not show the two at odds |
| `hon01_gate_left_open` | The Gate Left Open | repaired | frame: its first page does not show the two at odds |
| `hon02_stew_nobody` | The Stew Nobody Watched | repaired | frame: its first page does not show the two at odds |
| `hon03_returned_blunter` | Returned a Little Blunter | repaired | frame: its first page does not show the two at odds |
| `hon04_i_absolutely` | I Absolutely Love It | repaired | frame: its first page does not show the two at odds |
| `hon05_telling` | Not Telling | repaired | frame: its first page does not show the two at odds |
| `hon06_two_missing` | Two Missing Mangoes | repaired | frame: its first page does not show the two at odds |
| `hon07_confidently` | Confidently Wrong Directions | repaired | frame: its first page does not show the two at odds |
| `hon08_fibers_nobody` | The Fibers Nobody Soaked | repaired | frame: its first page does not show the two at odds |
| `hon09_message_didnt` | The Message That Didn't Arrive | repaired | frame: its first page does not show the two at odds |
| `hon10_too_late_ask` | Too Late to Ask | repaired | frame: its first page does not show the two at odds |
| `hon11_somebody_else` | Somebody Else's News | repaired | frame: its first page does not show the two at odds |
| `hon12_patch_only` | The Patch That Only Looked Finished | repaired | frame: its first page does not show the two at odds |
| `hon13_quite_cooked` | Not Quite Cooked | repaired | frame: its first page does not show the two at odds |
| `hon14_wrong_basket` | The Wrong Basket | repaired | frame: its first page does not show the two at odds |
| `hon15_asleep_bird` | Asleep on Bird Watch | repaired | frame: its first page does not show the two at odds |
| `hon16_five_fish` | Five Fish, Promised | repaired | frame: its first page does not show the two at odds |
| `hon17_net_stayed_long` | The Net That Stayed Too Long | repaired | frame: its first page does not show the two at odds |
| `hon18_gourds_where` | Gourds Where the Beans Should Be | repaired | frame: its first page does not show the two at odds |
| `hon19_technically_true` | Technically True | repaired | frame: its first page does not show the two at odds |
| `hon20_step_meant_fix` | The Step (name1) Meant to Fix | repaired | frame: its first page does not show the two at odds |
| `hon21_cover_me` | Cover for Me? | repaired | frame: its first page does not show the two at odds |
| `hon22_rain_drying` | The Rain and the Drying Racks | repaired | frame: its first page does not show the two at odds |
| `hon23_wrong_thing` | The Wrong Thing (name1) Taught | repaired | frame: its first page does not show the two at odds |
| `hon24_excuse_got_out` | The Excuse That Got Out of Hand | repaired | frame: its first page does not show the two at odds |
| `hon25_what_overheard` | What (name1) Overheard | repaired | frame: its first page does not show the two at odds |
| `hon26_canoe_small_leak` | The Canoe with a Small Leak | repaired | frame: its first page does not show the two at odds |
| `hon27_garden_didnt` | The Garden That Didn't Come Up | repaired | frame: its first page does not show the two at odds |
| `hon28_moon_follows` | The Moon That Follows People | repaired | frame: its first page does not show the two at odds |
| `hon29_too_much_basket` | Too Much in the Basket | repaired | frame: its first page does not show the two at odds |
| `hon30_mice_didnt_do` | The Mice Didn't Do It | repaired | frame: its first page does not show the two at odds |
| `hon31_one_more_cast` | One More Cast | repaired | frame: its first page does not show the two at odds |
| `hon32_cup_nobody_turn` | Last Cup, Nobody's Turn | repaired | frame: its first page does not show the two at odds |
| `hon33_necklace_went` | The Necklace That Went in the Sea | repaired | frame: its first page does not show the two at odds |
| `hon34_fire_went_out` | The Fire That Went Out | repaired | frame: its first page does not show the two at odds |
| `hon35_do_i_snore` | Do I Snore? | repaired | frame: its first page does not show the two at odds |
| `hon36_two_sets_muddy` | Two Sets of Muddy Footprints | repaired | frame: its first page does not show the two at odds |
| `hon37_plants_forgot` | The Plants (name1) Forgot | repaired | frame: its first page does not show the two at odds |
| `hon38_replacement_crab` | The Replacement Crab | repaired | frame: its first page does not show the two at odds |
| `hon39_lid` | The Lid | repaired | frame: its first page does not show the two at odds |
| `hon40_yes_yes_course` | Yes, Yes, of Course | repaired | frame: its first page does not show the two at odds |
| `hon41_comb_comes_home` | The Comb Comes Home | repaired | frame: its first page does not show the two at odds |
| `hon42_pretending_know` | Pretending to Know the Knot | repaired | frame: its first page does not show the two at odds |
| `hon43_leaf_hair` | The Leaf in (name2)'s Hair | repaired | frame: its first page does not show the two at odds |
| `hon44_pink_tunic` | The Pink Tunic | repaired | frame: its first page does not show the two at odds |
| `hon45_always_late` | Always a Little Late | repaired | frame: its first page does not show the two at odds |
| `hon46_honey_tree` | The Honey Tree | repaired | frame: its first page does not show the two at odds |
| `hon47_which_one_better` | Which One Is Better? | repaired | frame: its first page does not show the two at odds |
| `hon48_moved_stone` | The Moved Stone | repaired | frame: its first page does not show the two at odds |
| `hon49_confession` | A Very Old Confession | repaired | frame: its first page does not show the two at odds |
| `hon50_lie_became_true` | The Lie That Became True | repaired | frame: its first page does not show the two at odds |
| `hum01_peel_three` | One Peel, Three Villagers | repaired | frame: its first page does not show the two at odds |
| `hum02_puddle_deeper` | The Puddle That Was Deeper Than It Looked | repaired | frame: its first page does not show the two at odds |
| `hum03_stomach_joined` | The Stomach That Joined the Story | repaired | frame: its first page does not show the two at odds |
| `hum04_hammock_won` | The Hammock That Won | repaired | frame: its first page does not show the two at odds |
| `hum05_burp_came_back` | The Burp That Came Back | repaired | frame: its first page does not show the two at odds |
| `hum06_battle_fishy` | A Battle of Fishy Words | repaired | frame: its first page does not show the two at odds |
| `hum07_knock_knock_joke` | The First Knock-Knock Joke | repaired | frame: its first page does not show the two at odds |
| `hum08_wrong_hut` | The Wrong Hut | repaired | frame: its first page does not show the two at odds |
| `hum09_pot_wouldnt_come` | The Pot That Wouldn't Come Off | repaired | frame: its first page does not show the two at odds |
| `hum10_promised_prank` | The Promised Prank | repaired | frame: its first page does not show the two at odds |
| `hum11_piglet_escort` | The Piglet Escort | repaired | frame: its first page does not show the two at odds |
| `hum12_spin_kept_going` | The Spin That Kept Going | repaired | frame: its first page does not show the two at odds |
| `hum14_blame_pig` | Blame the Pig | repaired | frame: its first page does not show the two at odds |
| `hum15_midnight` | The Midnight Negotiation | repaired | frame: its first page does not show the two at odds |
| `hum16_coconut_knew` | The Coconut That Knew Where to Land | repaired | frame: its first page does not show the two at odds |
| `hum17_freshly_dyed_mat` | The Freshly Dyed Mat | repaired | frame: its first page does not show the two at odds |
| `hum18_riddle_answer` | The Riddle with No Answer | repaired | frame: its first page names fewer than two cast villagers |
| `hum20_echo_talked_back` | The Echo That Talked Back | repaired | frame: its first page does not show the two at odds |
| `hum22_potion_made` | The Potion That Made Everything Taste of Fish | repaired | frame: its first page does not show the two at odds |
| `hum23_charm_worked` | The Charm That Worked on Butterflies | repaired | frame: its first page does not show the two at odds |
| `hum24_slowest_sinking` | The Slowest Sinking | repaired | frame: its first page does not show the two at odds |
| `hum25_sand_everything` | Sand in Everything | repaired | frame: its first page does not show the two at odds |
| `hum26_snoring_duet` | The Snoring Duet | repaired | frame: its first page does not show the two at odds |
| `hum27_overripe_mango` | The Overripe Mango | repaired | frame: its first page does not show the two at odds |
| `hum28_purple_mouths` | Purple Mouths | repaired | frame: its first page does not show the two at odds |
| `hum30_breadfruit_joke` | The Breadfruit Joke | repaired | frame: its first page does not show the two at odds |
| `hum31_coconut_nobody` | The Coconut Nobody Could Open | repaired | frame: its first page does not show the two at odds |
| `hum33_covered_burrs` | Covered in Burrs | repaired | frame: its first page does not show the two at odds |
| `hum34_guava_sleeve` | The Guava in the Sleeve | repaired | frame: its first page does not show the two at odds |
| `hum35_inside_out` | Inside Out | repaired | frame: its first page does not show the two at odds |
| `hum36_pins_needles` | Pins and Needles | repaired | frame: its first page does not show the two at odds |
| `hum37_slapped_fish` | Slapped by a Fish | repaired | frame: its first page does not show the two at odds |
| `hum39_log` | It Was the Log | repaired | frame: its first page does not show the two at odds |
| `hum40_rope_swing` | The Rope Swing | repaired | frame: its first page does not show the two at odds |
| `hum41_frog_sang_along` | The Frog Who Sang Along | repaired | frame: its first page does not show the two at odds |
| `hum42_sticky_fingers` | Sticky Fingers | repaired | frame: its first page does not show the two at odds |
| `hum43_tug_war_nobody` | The Tug-Of-War Nobody Won | repaired | frame: its first page does not show the two at odds |
| `hum45_do_me_next` | Do Me Next | repaired | frame: its first page does not show the two at odds |
| `hum46_stilts` | The Stilts | repaired | frame: its first page does not show the two at odds |
| `hum47_much_soap_root` | Too Much Soap Root | repaired | frame: its first page does not show the two at odds |
| `hum48_grand_exit` | The Grand Exit | repaired | frame: its first page does not show the two at odds |
| `hum49_fishing_their` | Fishing in Their Sleep | repaired | frame: its first page does not show the two at odds |
| `hum50_washing_day_wind` | Washing Day Wind | repaired | frame: its first page does not show the two at odds |
| `il001_mister_pebbles` | Mister Pebbles | repaired | frame: its first page does not show the two at odds |
| `il002_villager_talks` | The Villager Who Talks to the Fish | repaired | frame: its first page does not show the two at odds |
| `il003_quiet_hands` | The Quiet Hands | repaired | frame: its first page does not show the two at odds |
| `il004_what_didnt_say` | What (name1) Didn't Say | repaired | frame: its first page does not show the two at odds |
| `il005_somewhere_else` | Somewhere Else Entirely | repaired | frame: its first page does not show the two at odds |
| `il006_talking` | The Talking-To | repaired | frame: its first page does not show the two at odds |
| `il008_worry_stone` | The Worry Stone | repaired | frame: its first page does not show the two at odds |
| `il011_great_inventor` | The Great Inventor | repaired | frame: its first page does not show the two at odds |
| `il012_wrong_dream` | The Wrong Dream | repaired | frame: its first page does not show the two at odds |
| `il013_important_list` | The Very Important List | repaired | frame: its first page does not show the two at odds |
| `il014_bravest_person` | The Bravest Person in the Village | repaired | frame: its first page does not show the two at odds |
| `il015_perfect` | The Almost Perfect Day | repaired | frame: its first page does not show the two at odds |
| `il016_secret_ambition` | The Secret Ambition | repaired | frame: its first page does not show the two at odds |
| `il017_unanswered` | The Unanswered Question | repaired | frame: its first page does not show the two at odds |
| `il018_other_path` | The Other Path | repaired | frame: its first page does not show the two at odds |
| `il019_compliment` | The Unexpected Compliment | repaired | frame: its first page does not show the two at odds |
| `il020_mystery_missing` | The Mystery of the Missing Thought | repaired | frame: its first page does not show the two at odds |
| `il021_small_envy` | The Small Envy | repaired | frame: its first page does not show the two at odds |
| `il022_famous_words` | The Famous Last Words | repaired | frame: its first page does not show the two at odds |
| `il023_thing_under_bed` | The Thing Under the Bed | repaired | frame: its first page does not show the two at odds |
| `il024_day_decisions` | The Day of No Decisions | repaired | frame: its first page does not show the two at odds |
| `il025_most_important` | The Most Important Discovery | repaired | frame: its first page does not show the two at odds |
| `il027_terrible_poet` | The Terrible Poet | repaired | frame: its first page does not show the two at odds |
| `il028_fear_success` | The Fear of Success | repaired | frame: its first page does not show the two at odds |
| `il029_private` | The Private Celebration | repaired | frame: its first page does not show the two at odds |
| `il030_worst_case` | The Worst-Case Scenario | repaired | frame: its first page does not show the two at odds |
| `il031_boring_afternoon` | The Boring Afternoon | repaired | frame: its first page does not show the two at odds |
| `il032_old_song` | The Old Song | repaired | frame: its first page does not show the two at odds |
| `il033_unreasonable` | The Unreasonable Grudge | repaired | frame: its first page does not show the two at odds |
| `il034_impossible` | The Impossible Question | repaired | frame: its first page does not show the two at odds |
| `il035_reluctant_hero` | The Reluctant Hero | repaired | frame: its first page does not show the two at odds |
| `il037_little_lie` | The Little Lie | repaired | frame: its first page does not show the two at odds |
| `il038_quiet_dreamer` | The Quiet Dreamer | repaired | frame: its first page does not show the two at odds |
| `il039_unexpected_tears` | The Unexpected Tears | repaired | frame: its first page does not show the two at odds |
| `il041_thirty_seven` | Thirty-Seven Steps | repaired | frame: its first page does not show the two at odds |
| `il043_have_i_done_this` | Have I Done This Before? | repaired | frame: its first page does not show the two at odds |
| `il044_adventure_got` | The Adventure That Got Bigger | repaired | frame: its first page does not show the two at odds |
| `il045_what_thinking` | What Is (name2) Thinking? | repaired | frame: its first page does not show the two at odds |
| `il046_too_old_this` | Too Old for This | repaired | frame: its first page does not show the two at odds |
| `il047_hidden_talent` | The Hidden Talent | repaired | frame: its first page does not show the two at odds |
| `il048_bad_day_wasnt` | The Bad Day That Wasn't | repaired | frame: its first page does not show the two at odds |
| `il050_argument_bird` | The Argument with the Bird | repaired | frame: its first page does not show the two at odds |
| `il051_favorite_place` | The Favorite Place | repaired | frame: its first page does not show the two at odds |
| `il052_morning_song` | The Morning Song | repaired | frame: its first page does not show the two at odds |
| `il053_changed_mind` | The Changed Mind | repaired | frame: its first page does not show the two at odds |
| `il054_older_inside` | A Little Older Inside | repaired | frame: its first page does not show the two at odds |
| `il055_letter_never` | The Letter (name1) Never Sent | repaired | frame: its first page does not show the two at odds |
| `il057_important_ritual` | The Important Ritual | repaired | frame: its first page does not show the two at odds |
| `il058_perfect_comeback` | The Perfect Comeback | repaired | frame: its first page does not show the two at odds |
| `il059_smell_rain` | The Smell of Rain | repaired | frame: its first page does not show the two at odds |
| `il060_am_i_today` | Who Am I Today? | repaired | frame: its first page does not show the two at odds |
| `il061_wobbly_friends` | Old Wobbly and Friends | repaired | frame: its first page does not show the two at odds |
| `il062_same_breakfast` | The Same Breakfast | repaired | frame: its first page does not show the two at odds |
| `il063_hummer` | The Hummer | repaired | frame: its first page does not show the two at odds |
| `il064_goodnight_trees` | Goodnight, Trees | repaired | frame: its first page does not show the two at odds |
| `il065_one_stone_day` | One Stone a Day | repaired | frame: its first page does not show the two at odds |
| `il067_weather_guess` | The Weather Guess | repaired | frame: its first page does not show the two at odds |
| `il068_emergency_snack` | The Emergency Snack | repaired | frame: its first page does not show the two at odds |
| `il069_first_cold_swim` | The First Cold Swim | repaired | frame: its first page does not show the two at odds |
| `il070_today_word` | Today's Word | repaired | frame: its first page does not show the two at odds |
| `il071_nose_scratch` | The Nose Scratch | repaired | frame: its first page does not show the two at odds |
| `il072_good_spoon` | The Good Spoon | repaired | frame: its first page does not show the two at odds |
| `il073_thank_you_water` | Thank You, Water | repaired | frame: its first page does not show the two at odds |
| `il074_once_year` | The Once-a-Year Haircut | repaired | frame: its first page does not show the two at odds |
| `il075_last_bite` | The Last Bite | repaired | frame: its first page does not show the two at odds |
| `il076_same_story_every` | The Same Story Every Night | repaired | frame: its first page does not show the two at odds |
| `il077_waving_canoes` | Waving at the Canoes | repaired | frame: its first page does not show the two at odds |
| `il079_tidy_stack` | The Tidy Stack | repaired | frame: its first page does not show the two at odds |
| `il080_lucky_side_bed` | The Lucky Side of the Bed | repaired | frame: its first page does not show the two at odds |
| `il081_fell_stream` | Who Fell in the Stream | repaired | frame: its first page does not show the two at odds |
| `il082_oldest_thing_i` | The Oldest Thing I Own | repaired | frame: its first page does not show the two at odds |
| `il083_where_tree_stood` | Where the Old Tree Stood | repaired | frame: its first page does not show the two at odds |
| `il085_toy_thatch` | The Toy in the Thatch | repaired | frame: its first page does not show the two at odds |
| `il086_great_crab_story` | The Great Crab Story | repaired | frame: its first page does not show the two at odds |
| `il088_giant_rock` | The Giant Rock | repaired | frame: its first page does not show the two at odds |
| `il089_thing_you` | The First Thing You Remember | repaired | frame: its first page does not show the two at odds |
| `il091_remember_this_me` | Remember This for Me | repaired | frame: its first page does not show the two at odds |
| `il092_taught_whom_swim` | Who Taught Whom to Swim | repaired | frame: its first page does not show the two at odds |
| `il095_leaf_whistle` | The Leaf Whistle | repaired | frame: its first page does not show the two at odds |
| `il096_halfway_along` | Halfway Along | repaired | frame: its first page does not show the two at odds |
| `il097_memory_wasnt` | The Memory That Wasn't Mine | repaired | frame: its first page does not show the two at odds |
| `il098_old_game` | The Old Game | repaired | frame: its first page does not show the two at odds |
| `il099_list_ages_ago` | The List from Ages Ago | repaired | frame: its first page does not show the two at odds |
| `il101_where_do_waves` | Where Do the Waves Come From? | repaired | frame: its first page does not show the two at odds |
| `il102_do_fish_sleep` | Do Fish Sleep? | repaired | frame: its first page does not show the two at odds |
| `il104_where_did_puddle` | Where Did the Puddle Go? | repaired | frame: its first page does not show the two at odds |
| `il105_sea_shell` | The Sea in the Shell | repaired | frame: its first page does not show the two at odds |
| `il106_stars_go_round` | The Stars Go Round | repaired | frame: its first page does not show the two at odds |
| `il107_blue_sea_clear` | Blue Sea, Clear Water | repaired | frame: its first page does not show the two at odds |
| `il108_which_way_up` | Which Way Is Up? | repaired | frame: its first page does not show the two at odds |
| `il111_where_does_wind` | Where Does the Wind Live? | repaired | frame: its first page does not show the two at odds |
| `il112_how_many_leaves` | How Many Leaves? | repaired | frame: its first page does not show the two at odds |
| `il113_spirals` | Spirals Everywhere | repaired | frame: its first page does not show the two at odds |
| `il114_end_rainbow` | The End of the Rainbow | repaired | frame: its first page does not show the two at odds |
| `il115_counting_thunder` | Counting the Thunder | repaired | frame: its first page does not show the two at odds |
| `il116_why_are_yawns` | Why Are Yawns Catching? | repaired | frame: its first page does not show the two at odds |
| `il117_birds_leave` | The Birds That Leave | repaired | frame: its first page does not show the two at odds |
| `il118_tide` | The Tide | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `il120_what_inside` | What's Inside a Stone? | repaired | frame: its first page does not show the two at odds |
| `il121_coconut` | The Coconut | repaired | frame: its first page does not show the two at odds |
| `il122_free_afternoon` | The One Free Afternoon | repaired | frame: its first page does not show the two at odds |
| `il123_visitor_knows` | The Visitor Who Knows Your Name | repaired | frame: its first page does not show the two at odds |
| `il124_gift` | The Gift | repaired | frame: its first page does not show the two at odds |
| `il125_one_more_thing` | One More Thing | repaired | frame: its first page does not show the two at odds |
| `il126_step_aside_dance` | The Step-Aside Dance | repaired | frame: its first page does not show the two at odds |
| `il127_new_face_fire` | The New Face at the Fire | repaired | frame: its first page does not show the two at odds |
| `il128_same_story_twice` | The Same Story Twice | repaired | frame: its first page does not show the two at odds |
| `il129_friend_loves` | The Friend Who Loves Nets | repaired | frame: its first page does not show the two at odds |
| `il130_laugh_wasnt` | The Laugh That Wasn't Welcome | repaired | frame: its first page does not show the two at odds |
| `il131_last_know` | The Last to Know | repaired | frame: its first page does not show the two at odds |
| `il132_surprise_isnt` | The Surprise That Isn't | repaired | frame: its first page does not show the two at odds |
| `il133_under_one_leaf` | Under One Leaf | repaired | frame: its first page does not show the two at odds |
| `il134_help_wanted` | Help Not Wanted | repaired | frame: its first page does not show the two at odds |
| `il135_matching_flower` | The Matching Flower | repaired | frame: its first page does not show the two at odds |
| `il136_secret_trusted` | The Secret (name1) Was Trusted With | repaired | frame: its first page does not show the two at odds |
| `il137_friend_across` | The Friend Across the Village | repaired | frame: its first page does not show the two at odds |
| `il138_carrying_contest` | The Carrying Contest | repaired | frame: its first page does not show the two at odds |
| `il139_one_thing` | One Thing | repaired | frame: its first page does not show the two at odds |
| `il140_giggles` | The Giggles | repaired | frame: its first page does not show the two at odds |
| `il141_straightest_row` | The Straightest Row | repaired | frame: its first page does not show the two at odds |
| `il142_looking_busy` | Looking Busy | repaired | frame: its first page does not show the two at odds |
| `il143_measuring_beans` | Measuring the Beans | repaired | frame: its first page does not show the two at odds |
| `il144_shelling_song` | The Shelling Song | repaired | frame: its first page does not show the two at odds |
| `il145_tool_fit` | The Tool That Fit | repaired | frame: its first page does not show the two at odds |
| `il146_five_minute_job` | The Five-Minute Job | repaired | frame: its first page does not show the two at odds |
| `il147_creak` | The Creak | repaired | frame: its first page does not show the two at odds |
| `il148_path_nobody` | The Path Nobody Notices | repaired | frame: its first page does not show the two at odds |
| `il149_experiment` | The Experiment That Smelled | repaired | frame: its first page does not show the two at odds |
| `il151_enormous_basket` | The Enormous Basket | repaired | frame: its first page does not show the two at odds |
| `il154_work_i_might` | The Work I Might Have Chosen | repaired | frame: its first page does not show the two at odds |
| `il155_stew_nobody` | The Stew Nobody Mentioned | repaired | frame: its first page does not show the two at odds |
| `il156_wrong_tool` | The Wrong Tool | repaired | frame: its first page does not show the two at odds |
| `il157_woodpile` | The Woodpile | repaired | frame: its first page does not show the two at odds |
| `il158_rainy_day` | The Rainy Day | repaired | frame: its first page does not show the two at odds |
| `il159_what_did_i_do` | What Did I Do All Day? | repaired | frame: its first page does not show the two at odds |
| `il161_all_myself` | All by Myself | repaired | frame: its first page does not show the two at odds |
| `il162_almost_dance` | The Almost Dance | repaired | frame: its first page does not show the two at odds |
| `il163_mud_bakery` | The Mud Bakery | repaired | frame: its first page does not show the two at odds |
| `il164_dinner` | Dinner by (name1) | repaired | frame: its first page does not show the two at odds |
| `il165_tired` | Not Tired | repaired | frame: its first page does not show the two at odds |
| `il166_big_one` | The Big One | repaired | frame: its first page does not show the two at odds |
| `il167_builders` | The First Day with the Builders | repaired | frame: its first page does not show the two at odds |
| `il168_scary_tree` | The Scary Tree | repaired | frame: its first page does not show the two at odds |
| `il169_night_turtles` | The Night of the Turtles | repaired | frame: its first page does not show the two at odds |
| `il170_shortcut` | The Shortcut | repaired | frame: its first page does not show the two at odds |
| `il171_chore_trade` | The Great Chore Trade | repaired | frame: its first page does not show the two at odds |
| `il172_what_will_you` | What Will You Be? | repaired | frame: its first page does not show the two at odds |
| `il173_hermit_crab` | The Hermit Crab Hotel | repaired | frame: its first page does not show the two at odds |
| `il175_treasure_map` | The Treasure Map | repaired | frame: its first page does not show the two at odds |
| `il176_secret_language` | The Secret Language | repaired | frame: its first page does not show the two at odds |
| `il177_grown_up_long` | The Grown-Up's Long Stories | repaired | frame: its first page does not show the two at odds |
| `il180_grown_up_job` | The Grown-Up Job of Waiting | repaired | frame: its first page does not show the two at odds |
| `il181_oldest_one` | The Oldest One | repaired | frame: its first page does not show the two at odds |
| `il182_how_are_you` | How Old Are You, Exactly? | repaired | frame: its first page does not show the two at odds |
| `il183_two_best_nappers` | The Two Best Nappers | repaired | frame: its first page does not show the two at odds |
| `il184_things_i_never` | Things I Never Did | repaired | frame: its first page does not show the two at odds |
| `il186_these_hands` | These Hands | repaired | frame: its first page does not show the two at odds |
| `il187_confident_advice` | The Confident Advice | repaired | frame: its first page does not show the two at odds |
| `il188_today_thank_you` | Not Today, Thank You | repaired | frame: its first page does not show the two at odds |
| `il189_too_many_things` | Too Many Things | repaired | frame: its first page does not show the two at odds |
| `il190_new_old_friend` | A New Old Friend | repaired | frame: its first page does not show the two at odds |
| `il193_sixty_years` | Sixty Years of Being Wrong About a Bird | repaired | frame: its first page does not show the two at odds |
| `il194_words_doesnt` | Words (name1) Doesn't Remember Saying | repaired | frame: its first page does not show the two at odds |
| `il195_before_dawn_club` | The Before-Dawn Club | repaired | frame: its first page does not show the two at odds |
| `il196_same_argument` | The Same Argument for Forty Years | repaired | 1 question(s) keep the author's order |
| `il198_wall_still` | The Wall That's Still Standing | repaired | frame: its first page does not show the two at odds |
| `il199_new_collection` | The New Collection | repaired | frame: its first page does not show the two at odds |
| `jus02_tree_line` | The Tree on the Line | repaired | frame: its first page does not show the two at odds |
| `jus03_drumming_after` | Drumming After Dark | repaired | frame: its first page does not show the two at odds |
| `jus04_child_made_pot` | The Child Who Made a New Pot | repaired | frame: its first page does not show the two at odds |
| `jus05_week_herb_garden` | A Week in the Herb Garden | repaired | frame: its first page does not show the two at odds |
| `jus06_canoe_keeper` | The Canoe-Keeper | repaired | frame: its first page does not show the two at odds |
| `jus07_everyone_sandals` | Everyone's Sandals Look the Same | repaired | frame: its first page does not show the two at odds |
| `jus08_night_cool_down` | A Night to Cool Down | repaired | frame: an emergency on its first page |
| `jus09_back_sunset` | Back by Sunset | repaired | frame: its first page does not show the two at odds |
| `jus11_mend_say` | Mend It, Not Say It | repaired | frame: its first page does not show the two at odds |
| `jus12_prank_went_far` | The Prank That Went Too Far | repaired | frame: its first page does not show the two at odds |
| `jus13_spawning_moon` | The Spawning Moon Rule | repaired | frame: its first page does not show the two at odds |
| `jus14_fruit_over_fence` | Fruit Over the Fence | repaired | frame: its first page does not show the two at odds |
| `jus15_nobody_has_fish` | Nobody Has to Fish with You | repaired | frame: its first page does not show the two at odds |
| `jus16_first_log` | First to the Log | repaired | frame: its first page does not show the two at odds |
| `jus17_upstream` | Upstream | repaired | frame: its first page does not show the two at odds |
| `jus18_council_got` | The Council Got It Wrong | repaired | frame: its first page does not show the two at odds |
| `jus19_fish_owes` | The Fish (name1) Owes | repaired | frame: its first page does not show the two at odds |
| `jus20_finders_keepers` | Finders Keepers | repaired | frame: its first page does not show the two at odds |
| `jus22_wait_your_turn` | Wait Your Turn | repaired | frame: its first page does not show the two at odds |
| `jus24_small_basket` | The Small Basket | repaired | frame: its first page does not show the two at odds |
| `jus25_buried_boundary` | The Buried Boundary Stones | repaired | frame: its first page does not show the two at odds |
| `jus27_where_rain_goes` | Where the Rain Goes | repaired | frame: its first page does not show the two at odds |
| `jus28_borrowing_cord` | The Borrowing Cord | repaired | frame: its first page does not show the two at odds |
| `jus29_sentence` | The Sentence | repaired | frame: its first page does not show the two at odds |
| `jus30_one_sent_away` | The One Who Was Sent Away | repaired | frame: its first page does not show the two at odds |
| `jus31_paddle_storm` | The Paddle and the Storm | repaired | frame: its first page does not show the two at odds |
| `jus32_tree_nobody` | The Tree Nobody Climbs | repaired | frame: its first page does not show the two at odds |
| `jus35_whose_pig_whose` | Whose Pig, Whose Melons | repaired | frame: its first page does not show the two at odds |
| `jus36_fish_post` | The Fish on the Post | repaired | frame: its first page does not show the two at odds |
| `jus37_where_night` | Where (name1) Was That Night | repaired | frame: its first page does not show the two at odds |
| `jus41_visitor` | The Visitor in the Storehouse | repaired | frame: its first page does not show the two at odds |
| `jus42_pig_vote` | The Pig Vote | repaired | frame: its first page does not show the two at odds |
| `jus43_second_chance` | A Second Chance at the Fire | repaired | frame: its first page does not show the two at odds |
| `jus44_running` | No Running, Technically | repaired | frame: its first page does not show the two at odds |
| `jus45_whose_dog_took` | Whose Dog Took the Sandals? | repaired | frame: its first page does not show the two at odds |
| `jus46_matter_council` | Not a Matter for the Council | repaired | frame: its first page does not show the two at odds |
| `jus47_sleeping_judge` | The Sleeping Judge | repaired | frame: an emergency on its first page |
| `jus48_food_fight` | The Food Fight | repaired | frame: its first page does not show the two at odds |
| `jus49_all_fish_stream` | All the Fish in the Stream | repaired | frame: its first page does not show the two at odds |
| `jus50_case_missing` | The Case of the Missing Fishhook | repaired | frame: its first page does not show the two at odds |
| `lbl002_child_looked` | The Child Who Looked Alike | repaired | frame: its first page does not show the two at odds |
| `lbl003_parent_stayed` | The Parent Who Stayed | repaired | frame: its first page does not show the two at odds |
| `lbl004_favorite_child` | The Favorite Child | repaired | frame: its first page names fewer than two cast villagers |
| `lbl005_second_marriage` | The Second Marriage | repaired | frame: its first page does not show the two at odds |
| `lbl006_unwelcome` | The Unwelcome Comparison | repaired | frame: its first page does not show the two at odds |
| `lbl007_long_silence` | The Long Silence | repaired | frame: its first page names fewer than two cast villagers |
| `lbl009_family_recipe` | The Family Recipe | repaired | frame: its first page does not show the two at odds |
| `lbl010_shared_birthday` | The Shared Birthday | repaired | frame: its first page does not show the two at odds |
| `lbl011_family_portrait` | The Last Family Portrait | repaired | frame: its first page does not show the two at odds |
| `lbl012_adoption` | The Unexpected Adoption | repaired | frame: its first page does not show the two at odds |
| `lbl013_confession_low` | The Confession at Low Tide | repaired | frame: its first page does not show the two at odds |
| `lbl014_special_friend` | The Special Friend | repaired | frame: its first page names fewer than two cast villagers |
| `lbl015_forgotten` | The Forgotten Invitation | repaired | frame: its first page does not show the two at odds |
| `lbl017_public` | The Public Embarrassment | repaired | frame: its first page does not show the two at odds |
| `lbl018_roommates` | The Unlikely Roommates | repaired | frame: its first page does not show the two at odds |
| `lbl019_third_wheel` | The Third Wheel | repaired | frame: its first page does not show the two at odds |
| `lbl020_interrupted` | The Interrupted Proposal | repaired | frame: its first page does not show the two at odds |
| `lbl021_former_friend` | The Former Friend | repaired | frame: its first page does not show the two at odds |
| `lbl022_secret_admirer` | The Secret Admirer | repaired | frame: its first page does not show the two at odds |
| `lbl023_honest_critic` | The Honest Critic | repaired | frame: its first page does not show the two at odds |
| `lbl024_wedding_without` | The Wedding Without Music | repaired | frame: its first page does not show the two at odds |
| `lbl028_stolen_trinket` | The Stolen Trinket | repaired | frame: its first page does not show the two at odds |
| `lbl029_cruel_joke` | The Cruel Joke | repaired | frame: its first page does not show the two at odds |
| `lbl030_first_crush` | The First Crush | repaired | frame: its first page does not show the two at odds |
| `lbl031_know_all` | The Know-It-All Returns | repaired | frame: its first page does not show the two at odds |
| `lbl032_unfair_rule` | The Unfair Rule | repaired | frame: its first page does not show the two at odds |
| `lbl033_missing_sibling` | The Missing Sibling | repaired | frame: its first page does not show the two at odds |
| `lbl034_unfinished_toy` | The Unfinished Toy | repaired | frame: its first page does not show the two at odds |
| `lbl035_dare_tell_truth` | The Dare to Tell the Truth | repaired | frame: its first page does not show the two at odds |
| `lbl041_first_steps` | The First Steps | repaired | frame: its first page does not show the two at odds |
| `lbl046_many_caregivers` | The Many Caregivers | repaired | frame: its first page does not show the two at odds |
| `lbl047_word_debate` | The First Word Debate | repaired | frame: its first page names fewer than two cast villagers |
| `lbl049_elder_voyage` | The Elder's Last Voyage | repaired | frame: its first page does not show the two at odds |
| `lbl050_unreliable` | The Unreliable Chronicle | repaired | frame: its first page does not show the two at odds |
| `lbl051_last_apprentice` | The Last Apprentice | repaired | frame: its first page does not show the two at odds |
| `lbl052_hobby_eighty` | The New Hobby at Eighty | repaired | frame: its first page does not show the two at odds |
| `lbl053_missing_name` | The Missing Name | repaired | frame: its first page does not show the two at odds |
| `lbl054_inherited_fear` | The Inherited Fear | repaired | frame: its first page does not show the two at odds |
| `lbl055_old_rival_gift` | The Old Rival's Gift | repaired | frame: its first page names fewer than two cast villagers |
| `lbl057_ancestor_tool` | The Ancestor's Tool | repaired | frame: its first page does not show the two at odds |
| `lbl058_final_lesson` | The Final Lesson | repaired | frame: its first page does not show the two at odds |
| `lbl059_elder_wouldnt` | The Elder Who Wouldn't Rest | repaired | frame: an ending harms a villager |
| `lbl063_fierce_crab` | The Fierce Little Crab | repaired | frame: its first page does not show the two at odds |
| `lbl064_butterfly` | The Butterfly Keeper | repaired | frame: its first page does not show the two at odds |
| `lbl067_strange_egg` | The Strange Egg | repaired | frame: its first page does not show the two at odds |
| `lbl068_creature_six` | The Creature with Six Legs | repaired | frame: its first page does not show the two at odds |
| `lbl070_shell_collector` | The Shell Collector's Regret | repaired | frame: its first page does not show the two at odds |
| `lbl072_last_nest` | The Last Nest | repaired | frame: its first page does not show the two at odds |
| `lbl075_unlit_beacon` | The Unlit Beacon | repaired | frame: its first page does not show the two at odds |
| `lbl079_hidden` | The Hidden Settlement | repaired | frame: its first page does not show the two at odds |
| `lbl084_message_canoe` | The Message in the Canoe | repaired | frame: its first page does not show the two at odds |
| `lbl085_stolen` | The Stolen Discovery | repaired | frame: its first page does not show the two at odds |
| `lbl087_prankster` | The Prankster's Warning | repaired | frame: its first page does not show the two at odds |
| `lbl088_quiet_expert` | The Quiet Expert | repaired | frame: its first page does not show the two at odds |
| `lbl089_failed` | The Failed Experiment | repaired | frame: its first page does not show the two at odds |
| `lbl090_overworked` | The Overworked Healer | repaired | frame: its first page does not show the two at odds |
| `lbl091_broken_tool` | The Broken Tool | repaired | frame: its first page does not show the two at odds |
| `lbl092_fair_promotion` | The Fair Promotion | repaired | frame: its first page does not show the two at odds |
| `lbl093_unwanted_mentor` | The Unwanted Mentor | repaired | frame: its first page does not show the two at odds |
| `lbl094_worker_strike` | The Worker's Strike | repaired | frame: an emergency on its first page |
| `lbl095_reputation` | The Reputation Reversed | repaired | frame: its first page does not show the two at odds |
| `lbl096_secret_helper` | The Secret Helper | repaired | frame: its first page does not show the two at odds |
| `lbl098_purple_hair` | The Purple Hair Incident | repaired | frame: its first page does not show the two at odds |
| `lbl099_crooked_outfit` | The Crooked Outfit | repaired | frame: its first page does not show the two at odds |
| `lbl100_awful_song` | The Awful Song | repaired | frame: its first page names fewer than two cast villagers |
| `lbl101_snack_dispute` | The Great Snack Dispute | repaired | frame: its first page names fewer than two cast villagers |
| `lbl102_talking_pig` | The Talking Pig | repaired | frame: its first page names fewer than two cast villagers |
| `lbl103_wandering` | The Wandering Laundry | repaired | frame: its first page does not show the two at odds |
| `lbl105_surprise_feast` | The Surprise Feast | repaired | frame: its first page does not show the two at odds |
| `lbl106_shell_orchestra` | The Shell Orchestra | repaired | frame: its first page does not show the two at odds |
| `lbl107_missing_sandal` | The Missing Sandal | repaired | frame: its first page does not show the two at odds |
| `lbl108_festival_bad` | The Festival of Bad Ideas | repaired | frame: its first page names fewer than two cast villagers |
| `lbl109_last_canoe` | The Last Canoe | repaired | frame: its first page does not show the two at odds |
| `lbl112_gods_silence` | The Gods' Silence | repaired | frame: its first page does not show the two at odds |
| `lbl115_forgotten` | The Forgotten Ceremony | repaired | frame: its first page does not show the two at odds |
| `lbl116_healer_doubt` | The Healer's Doubt | repaired | frame: its first page does not show the two at odds |
| `lbl117_animal_treaty` | The Animal Treaty | repaired | frame: its first page names fewer than two cast villagers |
| `lbl118_honest_election` | The Honest Election | repaired | frame: its first page does not show the two at odds |
| `lbl120_unanswered` | The Unanswered Origin | repaired | frame: its first page does not show the two at odds |
| `lca01_song_new_leader` | The Song of the New Leader | repaired | frame: its first page does not show the two at odds |
| `lca02_song_welcome` | The Song of Welcome | repaired | frame: its first page does not show the two at odds |
| `lca03_returning_canoes` | The Returning Canoes | repaired | frame: its first page does not show the two at odds |
| `lca04_song_many_voices` | The Song of Many Voices | repaired | frame: its first page does not show the two at odds |
| `lca05_name_worth` | A Name Worth Singing | repaired | frame: its first page does not show the two at odds |
| `lca06_festival` | The Festival of Small Victories | repaired | frame: an emergency on its first page |
| `lca08_apprentice_song` | The Apprentice's Song | repaired | frame: its first page does not show the two at odds |
| `lca09_song_everyone` | The Song That Everyone Knows | repaired | frame: its first page does not show the two at odds |
| `lca10_feast_many_homes` | The Feast of Many Homes | repaired | frame: its first page does not show the two at odds |
| `lca11_before_long` | Before the Long Voyage | repaired | frame: its first page does not show the two at odds |
| `lca12_builders_rhythm` | The Builders' Rhythm | repaired | frame: its first page does not show the two at odds |
| `lca14_stormwatchers` | The Stormwatchers | repaired | frame: its first page does not show the two at odds |
| `lca15_one_left_behind` | No One Left Behind | repaired | frame: its first page does not show the two at odds |
| `lca16_voices_young` | The Voices of the Young | repaired | frame: its first page does not show the two at odds |
| `lca17_harvesting` | The Harvesting Chorus | repaired | frame: its first page does not show the two at odds |
| `lca18_right_remain` | The Right to Remain | repaired | frame: its first page does not show the two at odds |
| `lca21_right_speak` | The Right to Speak | repaired | frame: its first page does not show the two at odds |
| `lca22_young_have` | The Young Have Something to Say | repaired | frame: its first page does not show the two at odds |
| `lca23_elder_challenge` | The Elder's Challenge | repaired | frame: its first page does not show the two at odds |
| `lca24_visitor_insult` | The Visitor's Insult | repaired | frame: its first page does not show the two at odds |
| `lca25_place_everyone` | A Place for Everyone | repaired | frame: its first page does not show the two at odds |
| `lca26_leader_must` | The Leader Must Listen | repaired | frame: its first page does not show the two at odds |
| `lca28_speech_ancestors` | A Speech for the Ancestors | repaired | frame: its first page does not show the two at odds |
| `lca29_freedom_believe` | The Freedom to Believe | repaired | frame: its first page does not show the two at odds |
| `lca30_village_own` | The Village's Own Story | repaired | frame: its first page does not show the two at odds |
| `lca31_leader_words` | The Leader's First Words | repaired | frame: its first page does not show the two at odds |
| `lca32_good_luck_path` | Good Luck on the Path | repaired | frame: its first page does not show the two at odds |
| `lca33_homecoming_song` | The Homecoming Song | repaired | frame: its first page does not show the two at odds |
| `lca35_roof_raising` | The Roof-Raising Song | repaired | frame: its first page does not show the two at odds |
| `lca36_song_before_hard` | The Song Before the Hard Choice | repaired | frame: its first page does not show the two at odds |
| `lca38_thanks_harvest` | Thanks for the Harvest | repaired | frame: its first page does not show the two at odds |
| `lca39_voice_cracked` | The Voice That Cracked | repaired | frame: its first page does not show the two at odds |
| `lca40_chant_too_long` | The Chant That Was Too Long | repaired | frame: its first page does not show the two at odds |
| `lca41_speech_nobody` | The Speech Nobody Heard | repaired | frame: its first page does not show the two at odds |
| `lca42_drum_circle` | The Drum Circle Dispute | repaired | frame: its first page does not show the two at odds |
| `lca43_song_contest` | The Song Contest Between the Huts | repaired | frame: its first page does not show the two at odds |
| `lca44_lullaby_exchange` | The Lullaby Exchange | repaired | frame: its first page does not show the two at odds |
| `lca45_fishers_call` | The Fishers' Call | repaired | frame: its first page does not show the two at odds |
| `lca46_unexpected_solo` | The Unexpected Solo | repaired | frame: its first page does not show the two at odds |
| `lca48_song_retiring` | The Song for a Retiring Leader | repaired | frame: its first page does not show the two at odds |
| `lca49_leader_listens` | A Leader Who Listens | repaired | frame: its first page does not show the two at odds |
| `lca50_right_disagree` | The Right to Disagree | repaired | frame: its first page does not show the two at odds |
| `lcb01_song_first_rain` | The Song of the First Rain | repaired | frame: its first page does not show the two at odds |
| `lcb02_promise_reef` | A Promise to the Reef | repaired | frame: its first page does not show the two at odds |
| `lcb03_tree_sheltered` | The Tree That Sheltered Us | repaired | frame: its first page does not show the two at odds |
| `lcb04_river_memory` | The River's Memory | repaired | frame: its first page does not show the two at odds |
| `lcb05_last_nest` | The Last Nest | repaired | frame: its first page does not show the two at odds |
| `lcb06_quiet_harvest` | The Quiet Harvest | repaired | frame: its first page does not show the two at odds |
| `lcb07_song_stars` | A Song for the Stars | repaired | frame: its first page does not show the two at odds |
| `lcb08_returning_seeds` | The Day of Returning Seeds | repaired | frame: its first page does not show the two at odds |
| `lcb11_song_those_never` | The Song for Those Who Never Returned | repaired | frame: its first page does not show the two at odds |
| `lcb14_song_without` | A Song Without Words | repaired | frame: its first page does not show the two at odds |
| `lcb18_memory_garden` | The Memory Garden | repaired | frame: its first page does not show the two at odds |
| `lcb21_new_verse` | The New Verse | repaired | frame: its first page does not show the two at odds |
| `lcb22_forgotten_melody` | The Forgotten Melody | repaired | frame: its first page does not show the two at odds |
| `lcb23_festival_nobody` | The Festival Nobody Planned | repaired | frame: its first page does not show the two at odds |
| `lcb24_two_villages` | The Two Villages' Chorus | repaired | frame: its first page does not show the two at odds |
| `lcb25_story_another` | The Story in Another Language | repaired | frame: its first page does not show the two at odds |
| `lcb26_song_many` | The Song of Many Beliefs | repaired | frame: its first page does not show the two at odds |
| `lcb27_child_would_sing` | The Child Who Would Not Sing | repaired | frame: its first page does not show the two at odds |
| `lcb28_tradition_hurt` | The Tradition That Hurt | repaired | frame: its first page does not show the two at odds |
| `lcb29_ceremony` | The Ceremony of New Beginnings | repaired | frame: its first page does not show the two at odds |
| `lcb30_future_ancestors` | The Future Ancestors | repaired | frame: its first page does not show the two at odds |
| `lcb31_names_those` | The Names of Those Before Us | repaired | frame: its first page does not show the two at odds |
| `lcb33_last_witness` | The Last Witness | repaired | frame: its first page does not show the two at odds |
| `lcb34_villager_does` | The Villager Who Does Not Pray | repaired | frame: its first page does not show the two at odds |
| `lcb49_grandfather` | The Grandfather's Tools | repaired | frame: its first page does not show the two at odds |
| `lcc01_we_will_defend` | We Will Defend Our Home | repaired | frame: its first page does not show the two at odds |
| `lcc02_watch_fires` | The Watch Fires | repaired | frame: its first page does not show the two at odds |
| `lcc03_warriors` | The Warriors' Practice | repaired | frame: its first page does not show the two at odds |
| `lcc04_plan_children` | The Plan for the Children | repaired | frame: its first page does not show the two at odds |
| `lcc05_war_chant` | The War Chant | repaired | frame: its first page does not show the two at odds |
| `lcc06_raiders_gardens` | Raiders at the Gardens | repaired | frame: its first page does not show the two at odds |
| `lcc07_night_conch_blew` | The Night the Conch Blew | repaired | frame: its first page does not show the two at odds |
| `lcc09_prisoner_stayed` | The Prisoner Who Stayed | repaired | frame: its first page does not show the two at odds |
| `lcc10_prisoner_ran` | The Prisoner Who Ran | repaired | frame: its first page does not show the two at odds |
| `lcc11_hostage_exchange` | The Hostage Exchange | repaired | frame: its first page does not show the two at odds |
| `lcc12_taken_child` | The Taken Child Returns | repaired | frame: its first page does not show the two at odds |
| `lcc13_shields_village` | The Shields of the Village | repaired | frame: its first page does not show the two at odds |
| `lcc15_ambush_forest` | The Ambush in the Forest | repaired | frame: its first page does not show the two at odds |
| `lcc16_feast_before` | The Feast Before the Watch | repaired | frame: its first page does not show the two at odds |
| `lcc19_shell_necklace` | The Shell Necklace of the Defenders | repaired | frame: its first page does not show the two at odds |
| `lcc20_raider_gift` | The Raider's Gift | repaired | frame: its first page does not show the two at odds |
| `lcc21_lookout_mistake` | The Lookout's Mistake | repaired | frame: its first page does not show the two at odds |
| `lcc22_spearhead_makers` | The Spearhead Makers | repaired | frame: its first page does not show the two at odds |
| `lcc23_canoe_wall` | The Canoe Wall | repaired | frame: its first page does not show the two at odds |
| `lcc25_peace_council` | The Peace Council | repaired | frame: its first page does not show the two at odds |
| `lcc26_truce_feast` | The Truce Feast | repaired | frame: its first page does not show the two at odds |
| `lcc27_long_spear` | The Long Spear Contest | repaired | frame: its first page does not show the two at odds |
| `lcc28_watchers_signal` | The Watchers' Signal | repaired | frame: an emergency on its first page |
| `lcc29_kept_caves` | The Kept Secret of the Caves | repaired | frame: its first page does not show the two at odds |
| `lcc30_raid_never_came` | The Raid That Never Came | repaired | frame: its first page does not show the two at odds |
| `lcc31_stolen_canoes` | The Stolen Canoes | repaired | frame: its first page does not show the two at odds |
| `lcc32_fire_arrows` | The Fire Arrows | repaired | frame: its first page does not show the two at odds |
| `lcc33_brave_runner` | The Brave Little Runner | repaired | frame: its first page does not show the two at odds |
| `lcc34_message_other` | The Message From the Other Island | repaired | frame: its first page does not show the two at odds |
| `lcc35_painted_faces` | The Painted Faces | repaired | frame: its first page does not show the two at odds |
| `lcc36_two_warriors` | The Two Warriors' Quarrel | repaired | frame: its first page does not show the two at odds |
| `lcc38_warrior_advice` | The Old Warrior's Advice | repaired | frame: its first page does not show the two at odds |
| `lcc39_night_swimmers` | The Night Swimmers | repaired | frame: its first page does not show the two at odds |
| `lcc40_last_raid_story` | The Last Raid Story | repaired | frame: its first page does not show the two at odds |
| `lcc41_guardian_dance` | The Guardian Dance at Dawn | repaired | frame: its first page does not show the two at odds |
| `lcc42_ransom_demand` | The Ransom Demand | repaired | frame: its first page does not show the two at odds |
| `lcc44_signal_drums` | The Signal Drums | repaired | frame: its first page does not show the two at odds |
| `lcc45_night_long_watch` | The Night of the Long Watch | repaired | frame: its first page does not show the two at odds |
| `lcc46_unwanted_weapon` | The Unwanted Weapon | repaired | frame: its first page does not show the two at odds |
| `lcc49_canoe_peace` | The Canoe of Peace | repaired | frame: its first page does not show the two at odds |
| `lcc50_day_defenders` | The Day of the Defenders | repaired | frame: its first page does not show the two at odds |
| `lcd02_teen_crush` | The Teen's Crush | repaired | frame: its first page does not show the two at odds |
| `lcd03_flowers_doorstep` | Flowers on the Doorstep | repaired | frame: its first page does not show the two at odds |
| `lcd04_love_poem` | The Love Poem | repaired | frame: its first page does not show the two at odds |
| `lcd05_serenade` | The Serenade | repaired | frame: its first page does not show the two at odds |
| `lcd06_where_should` | Where Should They Go for a Date | repaired | frame: its first page does not show the two at odds |
| `lcd07_first_kiss` | The First Kiss | repaired | frame: its first page does not show the two at odds |
| `lcd08_holding_hands` | Holding Hands at the Festival | repaired | frame: its first page does not show the two at odds |
| `lcd09_gift_went_wrong` | The Gift That Went Wrong | repaired | frame: its first page does not show the two at odds |
| `lcd10_rival_suitors` | The Rival Suitors | repaired | frame: its first page does not show the two at odds |
| `lcd11_shy_admirer` | The Shy Admirer | repaired | frame: its first page does not show the two at odds |
| `lcd12_friend_knew` | The Friend Who Knew | repaired | frame: its first page does not show the two at odds |
| `lcd13_love_song_nobody` | The Love Song Nobody Expected | repaired | frame: its first page does not show the two at odds |
| `lcd14_asking_family` | Asking the Family | repaired | frame: its first page does not show the two at odds |
| `lcd15_secret_proposal` | The Secret Proposal | repaired | frame: its first page does not show the two at odds |
| `lcd17_wedding_two` | The Wedding of Two Traditions | repaired | frame: its first page does not show the two at odds |
| `lcd18_how_many` | How Many Children | repaired | frame: its first page does not show the two at odds |
| `lcd19_breaking_news` | Breaking the News | repaired | frame: its first page does not show the two at odds |
| `lcd21_breakup` | The Breakup | repaired | frame: its first page does not show the two at odds |
| `lcd22_changing` | Changing Feelings | repaired | frame: its first page does not show the two at odds |
| `lcd23_divorce` | The Divorce | repaired | frame: its first page does not show the two at odds |
| `lcd25_choice_marry` | The Choice Not to Marry | repaired | frame: its first page does not show the two at odds |
| `lcd26_promise_between` | The Promise Between Friends | repaired | frame: its first page does not show the two at odds |
| `lcd27_matchmaker` | The Matchmaker Grandmother | repaired | frame: its first page does not show the two at odds |
| `lcd28_teen_heartbreak` | The Teen Heartbreak | repaired | frame: its first page does not show the two at odds |
| `lcd29_hut_two` | The Hut for Two | repaired | frame: its first page does not show the two at odds |
| `lcd30_anniversary` | The Anniversary | repaired | frame: its first page does not show the two at odds |
| `lcd31_gift_necklace` | The Gift of the Necklace | repaired | frame: its first page does not show the two at odds |
| `lcd32_courting_across` | Courting Across the Bay | repaired | frame: its first page does not show the two at odds |
| `lcd33_clumsy_dance` | The Clumsy Dance | repaired | frame: its first page does not show the two at odds |
| `lcd34_jealous_moment` | The Jealous Moment | repaired | frame: its first page does not show the two at odds |
| `lcd35_parents` | The Parents Who Disapprove | repaired | frame: its first page does not show the two at odds |
| `lcd36_gift_song_dawn` | The Gift of Song at Dawn | repaired | frame: its first page does not show the two at odds |
| `lcd37_teen_gift` | The Teen Gift | repaired | frame: its first page does not show the two at odds |
| `lcd38_lost_love` | The Lost Love Returns | repaired | frame: its first page does not show the two at odds |
| `lcd39_wedding_feast` | The Wedding Feast Disaster | repaired | frame: its first page does not show the two at odds |
| `lcd40_marriage_advice` | The Marriage Advice | repaired | frame: its first page does not show the two at odds |
| `lcd41_nervous_groom` | The Nervous Groom or Bride | repaired | frame: its first page does not show the two at odds |
| `lcd42_garland_pattern` | The New Garland Pattern | repaired | frame: its first page does not show the two at odds |
| `lcd43_meddling_cousins` | The Meddling Cousins | repaired | frame: its first page does not show the two at odds |
| `lcd44_breakup_song` | The Breakup Song | repaired | frame: its first page does not show the two at odds |
| `lcd45_proposal` | The Proposal at the Festival | repaired | frame: its first page does not show the two at odds |
| `lcd46_wedding_gift` | The Wedding Gift From the Village | repaired | frame: its first page does not show the two at odds |
| `lcd48_love_after_fifty` | Love After Fifty | repaired | frame: its first page does not show the two at odds |
| `lcd49_courting_canoe` | The Courting Canoe Race | repaired | frame: its first page does not show the two at odds |
| `lcd50_love_hut_rumor` | The Love Hut Rumor | repaired | frame: its first page does not show the two at odds |
| `lce01_arranged_match` | The Arranged Match | repaired | frame: its first page does not show the two at odds |
| `lce02_match_both` | The Match Both Wanted | repaired | frame: its first page does not show the two at odds |
| `lce04_leadership` | The Leadership Dispute | repaired | frame: an emergency on its first page |
| `lce08_apology_wasnt` | The Apology That Wasn't Enough | repaired | frame: its first page does not show the two at odds |
| `lce09_courage_forgive` | The Courage to Forgive, or Not | repaired | frame: its first page does not show the two at odds |
| `lce12_family_beyond` | The Family Beyond Blood | repaired | frame: its first page does not show the two at odds |
| `lce13_home_one_own` | A Home of One's Own | repaired | frame: its first page does not show the two at odds |
| `lce14_grandparent` | The Grandparent's Promise | repaired | frame: its first page does not show the two at odds |
| `lce15_people_assembly` | The People's Assembly | repaired | frame: its first page does not show the two at odds |
| `lce16_council` | The Council of Generations | repaired | frame: its first page does not show the two at odds |
| `lce17_unfair_bargain` | The Unfair Bargain | repaired | frame: its first page does not show the two at odds |
| `lce18_song_protest` | The Song of Protest | repaired | frame: its first page does not show the two at odds |
| `lce19_promise_equal` | The Promise of Equal Dignity | repaired | frame: its first page does not show the two at odds |
| `lce21_stolen_recipe` | The Stolen Recipe | repaired | frame: its first page does not show the two at odds |
| `lce22_borrowed_net` | The Borrowed Net | repaired | frame: its first page does not show the two at odds |
| `lce25_leader` | The Leader Who Overreached | repaired | frame: its first page does not show the two at odds |
| `lce26_elopement` | The Elopement | repaired | frame: its first page does not show the two at odds |
| `lce27_brother_debt` | The Brother's Debt | repaired | frame: its first page does not show the two at odds |
| `lce28_seat_elders_fire` | The Seat at the Elders' Fire | repaired | frame: an emergency on its first page |
| `lce29_wrong_accusation` | The Wrong Accusation | repaired | frame: its first page does not show the two at odds |
| `lce31_favorite_child` | The Favorite Child | repaired | frame: its first page does not show the two at odds |
| `lce32_leader_successor` | The Leader's Successor | repaired | frame: its first page does not show the two at odds |
| `lce33_dowry_question` | The Dowry Question | repaired | frame: its first page does not show the two at odds |
| `lce34_chief_mistake` | The Chief's Mistake | repaired | frame: an emergency on its first page |
| `lce36_feud_over_name` | The Feud Over a Name | repaired | frame: its first page does not show the two at odds |
| `lce37_elders_veto` | The Elders' Veto | repaired | frame: its first page does not show the two at odds |
| `lce38_neighbor_noise` | The Neighbor's Noise | repaired | frame: its first page does not show the two at odds |
| `lce40_boundary_stone` | The Boundary Stone | repaired | frame: its first page does not show the two at odds |
| `lce41_disputed_hero` | The Disputed Hero | repaired | frame: its first page does not show the two at odds |
| `lce42_healer_refused` | The Healer Who Refused | repaired | frame: its first page does not show the two at odds |
| `lce43_unwanted_suitor` | The Unwanted Suitor | repaired | frame: its first page does not show the two at odds |
| `lce44_hut_too_close` | The Hut Too Close | repaired | frame: its first page does not show the two at odds |
| `lce45_leader_wont_step` | The Leader Who Won't Step Down | repaired | frame: its first page does not show the two at odds |
| `lce46_family_secret` | The Family Secret | repaired | frame: its first page does not show the two at odds |
| `lce47_two_mothers` | The Two Mothers | repaired | frame: its first page does not show the two at odds |
| `lce48_contested` | The Contested Election | repaired | frame: its first page does not show the two at odds |
| `lce49_shamed_fisher` | The Shamed Fisher | repaired | frame: its first page does not show the two at odds |
| `lcf01_stone_sky` | The Stone From the Sky | repaired | frame: its first page does not show the two at odds |
| `lcf02_stone_tideline` | The Stone on the Tideline | repaired | frame: its first page does not show the two at odds |
| `lcf03_strengthened` | The Strengthened Stew | repaired | frame: its first page does not show the two at odds |
| `lcf04_last_resort` | The Last Resort | repaired | frame: its first page does not show the two at odds |
| `lcf05_untrained_hand` | The Untrained Hand | repaired | frame: its first page does not show the two at odds |
| `lcf06_master_burden` | The Master's Burden | repaired | frame: its first page does not show the two at odds |
| `lcf07_wishing_stone` | The Wishing Stone | repaired | frame: its first page does not show the two at odds |
| `lcf08_fertile_field` | The Fertile Field | repaired | frame: its first page does not show the two at odds |
| `lcf09_lucky_stone` | The Lucky Stone | repaired | frame: its first page does not show the two at odds |
| `lcf10_unlucky_stone` | The Unlucky Stone | repaired | frame: its first page does not show the two at odds |
| `lcf12_recharging_stone` | The Recharging Stone | repaired | frame: its first page does not show the two at odds |
| `lcf13_stone_story` | The Stone Story Night | repaired | frame: an emergency on its first page |
| `lcf14_channeling` | The Channeling | repaired | frame: its first page does not show the two at odds |
| `lcf15_stone_trader` | The Stone Trader | repaired | frame: its first page does not show the two at odds |
| `lcf17_overwhelmed` | The Overwhelmed Elder | repaired | frame: its first page does not show the two at odds |
| `lcf18_stone_pot` | The Stone in the Pot | repaired | frame: its first page does not show the two at odds |
| `lcf19_stone_spoke` | The Stone That Spoke | repaired | frame: its first page does not show the two at odds |
| `lcf20_stone_storm` | The Stone and the Storm | repaired | frame: its first page does not show the two at odds |
| `lcf21_two_schools` | The Two Schools at the Stream | repaired | frame: its first page does not show the two at odds |
| `lcf23_are_people` | Are People Entitled to the Land | repaired | frame: its first page does not show the two at odds |
| `lcf24_spirit_watchers` | The Spirit Watchers | repaired | frame: its first page does not show the two at odds |
| `lcf25_atheist_ceremony` | The Atheist and the Ceremony | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `lcf26_magic_debate` | The Magic Debate | repaired | frame: its first page does not show the two at odds |
| `lcf27_science_fishing` | The Science of Fishing | repaired | frame: its first page does not show the two at odds |
| `lcf28_healer_two_ways` | The Healer's Two Ways | repaired | frame: an emergency on its first page; 1 question(s) keep the author's order |
| `lcf29_child_asks` | The Child Who Asks Everything | repaired | frame: its first page does not show the two at odds |
| `lcf31_school_none` | The School of None | repaired | frame: its first page does not show the two at odds |
| `lcf32_lavastone_lesson` | The Lavastone Lesson | repaired | frame: its first page does not show the two at odds |
| `lcf33_lavastone` | The Lavastone Necklace | repaired | frame: its first page does not show the two at odds |
| `lcf34_fire_mountain` | The Fire From the Mountain | repaired | frame: its first page does not show the two at odds |
| `lcf36_measuring_stars` | The Measuring of the Stars | repaired | frame: its first page does not show the two at odds |
| `lcf37_sacred_spring` | The Sacred Spring | repaired | frame: its first page does not show the two at odds |
| `lcf38_spirit_weather` | The Spirit or the Weather | repaired | frame: its first page does not show the two at odds |
| `lcf40_master_lesson` | The Master's Last Lesson | repaired | frame: its first page does not show the two at odds |
| `lcf41_village_without` | The Village Without Magic | repaired | frame: its first page does not show the two at odds |
| `lcf42_stone_shard_foot` | The Stone Shard in the Foot | repaired | frame: its first page does not show the two at odds |
| `lcf44_lavastone_war` | The Lavastone War Story | repaired | frame: its first page does not show the two at odds |
| `lcf45_second_sight` | The Second Sight | repaired | frame: its first page does not show the two at odds |
| `lcf46_stone_chose` | The Stone That Chose | repaired | frame: its first page does not show the two at odds |
| `lcf47_science_hut` | The Science Hut Argument | repaired | frame: its first page does not show the two at odds |
| `lcf48_lucky_charm_shop` | The Lucky Charm Shop | repaired | frame: its first page does not show the two at odds |
| `lcf49_night_stones_all` | The Night the Stones All Glowed | repaired | frame: its first page does not show the two at odds |
| `lcf50_stone_returned` | The Stone Returned to the Sea | repaired | frame: its first page does not show the two at odds |
| `lcg01_weather_readers` | The Weather Readers | repaired | frame: its first page does not show the two at odds |
| `lcg02_shared_stores` | The Shared Stores | repaired | frame: its first page does not show the two at odds |
| `lcg03_traveling_song` | The Traveling Song | repaired | frame: its first page does not show the two at odds |
| `lcg05_terraces_three` | The Terraces and the Three Crops | repaired | frame: its first page does not show the two at odds |
| `lcg06_weaver` | The Weaver's Permission | repaired | frame: its first page does not show the two at odds |
| `lcg07_mountain_council` | The Mountain Council | repaired | frame: its first page does not show the two at odds |
| `lcg08_forest_medicine` | The Forest's Medicine | repaired | frame: its first page does not show the two at odds |
| `lcg09_young_keeper` | The Young Keeper of Stories | repaired | frame: its first page does not show the two at odds |
| `lcg10_navigator_doubt` | The Navigator's Doubt | repaired | frame: its first page does not show the two at odds |
| `lcg11_gift_cannot` | The Gift That Cannot Be Bought | repaired | frame: its first page does not show the two at odds |
| `lcg12_canoe_belongs` | The Canoe That Belongs to Everyone | repaired | frame: its first page does not show the two at odds |
| `lcg13_children_two` | The Children of Two Shores | repaired | frame: its first page does not show the two at odds |
| `lcg14_seed_keepers` | The Seed Keepers' Disagreement | repaired | frame: its first page does not show the two at odds |
| `lcg16_garden_many` | The Garden of Many Generations | repaired | frame: its first page does not show the two at odds |
| `lcg17_footprint` | The Footprint Readers | repaired | frame: its first page does not show the two at odds |
| `lcg18_words_our` | The Words Our Children Deserve | repaired | frame: its first page does not show the two at odds |
| `lcg19_village_would` | The Village That Would Not Disappear | repaired | frame: its first page does not show the two at odds |
| `lcg20_map_drawn` | The Map Drawn Without Us | repaired | frame: its first page does not show the two at odds |
| `lcg22_right_refuse` | The Right to Refuse | repaired | frame: its first page does not show the two at odds |
| `lcg23_knowledge_taken` | The Knowledge That Was Taken | repaired | frame: its first page does not show the two at odds |
| `lcg24_woman_led` | The Woman Who Led the Negotiations | repaired | frame: its first page does not show the two at odds |
| `lcg26_council_mistake` | The Council's Mistake | repaired | frame: its first page does not show the two at odds |
| `lcg27_young_woman` | The Young Woman's Ambition | repaired | frame: its first page does not show the two at odds |
| `lcg28_gathering` | The Gathering Everyone Could Attend | repaired | frame: its first page does not show the two at odds |
| `lcg29_song_many_forms` | The Song in Many Forms | repaired | frame: its first page does not show the two at odds |
| `lcg30_apprentice` | The Apprentice Who Needed a Different Lesson | repaired | frame: its first page does not show the two at odds |
| `lcg31_two_songs` | Two Songs, One Welcome | repaired | frame: its first page does not show the two at odds |
| `lcg32_visitor_wanted` | The Visitor Who Wanted to Stay | repaired | frame: its first page does not show the two at odds |
| `lcg33_feast_homes` | The Feast of Different Homes | repaired | frame: its first page does not show the two at odds |
| `lcg34_counting_knots` | The Counting Knots | repaired | frame: its first page does not show the two at odds |
| `lcg36_song_returning` | The Song of the Returning Rains | repaired | frame: its first page does not show the two at odds |
| `lcg37_stolen_fishing` | The Stolen Fishing Net | repaired | frame: its first page does not show the two at odds |
| `lcg38_young_historian` | The Young Historian | repaired | frame: its first page does not show the two at odds |
| `lcg39_children_asked` | The Children Who Asked Why | repaired | frame: its first page does not show the two at odds |
| `lcg40_young_advocates` | The Young Advocates | repaired | frame: its first page does not show the two at odds |
| `lcg41_village_own` | The Village's Own Questions | repaired | frame: its first page does not show the two at odds |
| `lcg42_house_many_hands` | The House of Many Hands | repaired | frame: its first page does not show the two at odds |
| `lcg44_song_about` | The Song About the Broken Bridge | repaired | frame: its first page does not show the two at odds |
| `lcg45_fishers_welcome` | The Fishers' Welcome Chant | repaired | frame: its first page does not show the two at odds |
| `lcg47_song` | The Song for the Uncelebrated | repaired | 1 question(s) keep the author's order |
| `lcg48_recipe_nobody` | The Recipe Nobody Wrote Down | repaired | frame: its first page does not show the two at odds |
| `lcg49_ancestors_were` | The Ancestors Were People Too | repaired | frame: its first page does not show the two at odds |
| `lcg50_game_became` | The Game That Became a Tradition | repaired | frame: its first page does not show the two at odds |
| `lch01_story_told_about` | The Story Told About Us | repaired | frame: its first page does not show the two at odds |
| `lch02_archive_lock` | The Archive With a Lock | repaired | frame: its first page does not show the two at odds |
| `lch03_history_written` | The History Written by Children | repaired | frame: its first page does not show the two at odds |
| `lch05_stolen_design` | The Stolen Design | repaired | frame: its first page does not show the two at odds |
| `lch07_research_village` | The Research the Village Asked For | repaired | frame: its first page does not show the two at odds |
| `lch09_results_belong` | The Results Belong to Everyone | repaired | frame: its first page does not show the two at odds |
| `lch10_woman_refused` | The Woman Who Refused to Be Interrupted | repaired | frame: its first page does not show the two at odds |
| `lch12_elder_public` | The Elder's Public Challenge | repaired | frame: its first page does not show the two at odds |
| `lch14_patient_voice` | The Patient's Voice | repaired | frame: its first page does not show the two at odds |
| `lch15_youth` | The Youth Declaration | repaired | frame: its first page does not show the two at odds |
| `lch16_language_nursery` | The Language of the Nursery | repaired | frame: its first page does not show the two at odds |
| `lch17_festival` | The Festival Designed by Children | repaired | frame: its first page does not show the two at odds |
| `lch18_apprentice` | The Apprentice Who Questioned Everything | repaired | frame: its first page does not show the two at odds |
| `lch19_children` | The Children Who Protected the Reef | repaired | frame: its first page does not show the two at odds |
| `lch20_names_mountains` | The Names of the Mountains | repaired | frame: its first page does not show the two at odds |
| `lch21_byname` | The Byname | repaired | frame: its first page does not show the two at odds |
| `lch23_seeds_came_home` | The Seeds That Came Home | repaired | frame: its first page does not show the two at odds |
| `lch24_food_we_choose` | The Food We Choose to Grow | repaired | frame: its first page does not show the two at odds |
| `lch25_feast_remembered` | The Feast of Remembered Foods | repaired | frame: its first page does not show the two at odds |
| `lch26_boundary_nobody` | The Boundary Nobody Agreed To | repaired | frame: its first page does not show the two at odds |
| `lch27_river_guardians` | The River's Guardians | repaired | frame: its first page does not show the two at odds |
| `lch28_gathering` | The Gathering Against Destruction | repaired | frame: its first page does not show the two at odds |
| `lch29_gift_conditions` | The Gift With Conditions | repaired | frame: its first page does not show the two at odds |
| `lch30_festival_many` | The Festival of Many Shores | repaired | frame: its first page does not show the two at odds |
| `lch31_day_many_hands` | The Day of Many Hands | repaired | frame: its first page does not show the two at odds |
| `lch33_village_tool` | The Village Tool Basket | repaired | frame: its first page does not show the two at odds |
| `lch34_song_working` | The Song of Working Together | repaired | frame: its first page does not show the two at odds |
| `lch35_bridge_everyone` | The Bridge for Everyone | repaired | frame: its first page does not show the two at odds |
| `lch38_roof_built_rain` | The Roof Built for the Rain | repaired | frame: its first page does not show the two at odds |
| `lch39_village_water` | The Village's Water Channels | repaired | frame: its first page does not show the two at odds |
| `lch40_canoe_makers` | The Canoe Makers' Experiment | repaired | frame: its first page does not show the two at odds |
| `lch41_festival_makers` | The Festival of Makers | repaired | frame: its first page does not show the two at odds |
| `lch42_painting_told` | The Painting That Told the Truth | repaired | frame: its first page does not show the two at odds |
| `lch43_craft_nearly` | The Craft That Nearly Vanished | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `lch46_sacred_grove` | The Sacred Grove's Future | repaired | frame: its first page does not show the two at odds |
| `lch48_festival` | The Festival of Terrible Singing | repaired | frame: its first page does not show the two at odds |
| `lch49_family_seeking` | The Family Seeking Shelter | repaired | frame: its first page does not show the two at odds |
| `lch50_names_we_carry` | The Names We Carry | repaired | frame: its first page does not show the two at odds |
| `lci01_land_taken` | The Land That Was Taken | repaired | frame: its first page does not show the two at odds |
| `lci02_returned` | The Returned Heirloom | repaired | frame: its first page does not show the two at odds |
| `lci04_forgotten` | The Forgotten Builders | repaired | frame: its first page does not show the two at odds |
| `lci05_council_without` | The Council Without a Voice | repaired | frame: its first page does not show the two at odds |
| `lci06_treaty_two` | The Treaty of Two Shores | repaired | frame: its first page does not show the two at odds |
| `lci07_burden` | The Burden of Leadership | repaired | frame: an emergency on its first page |
| `lci08_assembly` | The Assembly of Disagreement | repaired | frame: its first page does not show the two at odds |
| `lci09_people_decision` | The People's Decision | repaired | frame: its first page does not show the two at odds |
| `lci10_song_borrowed` | The Song That Was Borrowed | repaired | frame: its first page does not show the two at odds |
| `lci11_researcher` | The Researcher's Promise | repaired | frame: its first page does not show the two at odds |
| `lci12_market_many` | The Market of Many Crafts | repaired | frame: its first page does not show the two at odds |
| `lci13_ceremony` | The Ceremony Reimagined | repaired | frame: its first page does not show the two at odds |
| `lci14_festival` | The Festival Invented Yesterday | repaired | frame: its first page does not show the two at odds |
| `lci15_forgotten_craft` | The Forgotten Craft Returns | repaired | frame: its first page does not show the two at odds |
| `lci16_tradition` | The Tradition That Excluded | repaired | frame: its first page does not show the two at odds |
| `lci17_stranger_accent` | The Stranger's Accent | repaired | frame: its first page does not show the two at odds |
| `lci18_apprentice` | The Apprentice Nobody Chose | repaired | frame: its first page does not show the two at odds |
| `lci19_rumor_about` | The Rumor About the Newcomer | repaired | frame: its first page does not show the two at odds |
| `lci20_daughter_wanted` | The Daughter Who Wanted to Navigate | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `lci21_father_stayed` | The Father Who Stayed Home | repaired | frame: its first page does not show the two at odds |
| `lci22_marriage_nobody` | The Marriage Nobody Wanted | repaired | frame: its first page does not show the two at odds |
| `lci23_elder_became` | The Elder Who Became a Student | repaired | frame: its first page does not show the two at odds |
| `lci24_family_chose` | The Family That Chose Each Other | repaired | frame: its first page does not show the two at odds |
| `lci26_after_storm` | The Quiet After the Storm | repaired | frame: its first page does not show the two at odds |
| `lci27_villager_stopped` | The Villager Who Stopped Singing | repaired | frame: its first page does not show the two at odds |
| `lci29_elder` | The Elder's Independence | repaired | frame: its first page does not show the two at odds |
| `lci30_nest_beneath` | The Nest Beneath the Roof | repaired | frame: its first page does not show the two at odds |
| `lci31_animals_eating` | The Animals Eating the Harvest | repaired | frame: its first page does not show the two at odds |
| `lci32_turtle_net` | The Turtle in the Net | repaired | frame: its first page does not show the two at odds |
| `lci34_village_beloved` | The Village's Beloved Animal | repaired | frame: its first page does not show the two at odds |
| `lci35_forest_houses` | The Forest or the Houses | repaired | frame: its first page does not show the two at odds |
| `lci36_fishing_ban` | The Fishing Ban and the Flood | repaired | frame: its first page does not show the two at odds |
| `lci37_promise` | The Promise of Restoration | repaired | frame: its first page does not show the two at odds |
| `lci38_bridge_many` | The Bridge of Many Ideas | repaired | frame: its first page does not show the two at odds |
| `lci39_floating_garden` | The Floating Garden | repaired | frame: its first page does not show the two at odds |
| `lci40_child_found` | The Child Who Found the Error | repaired | frame: its first page does not show the two at odds |
| `lci41_school_beneath` | The School Beneath the Tree | repaired | frame: an emergency on its first page |
| `lci42_workers_refused` | The Workers Who Refused | repaired | frame: its first page does not show the two at odds |
| `lci43_harvest_unequal` | The Harvest That Was Unequal | repaired | frame: its first page does not show the two at odds |
| `lci45_festival_bad` | The Festival of Bad Inventions | repaired | frame: its first page does not show the two at odds |
| `lci46_necklace_story` | The Necklace With a Story | repaired | frame: its first page does not show the two at odds |
| `lci47_friendship` | The Friendship Across Generations | repaired | frame: its first page does not show the two at odds |
| `lci50_island_many` | The Island of Many Futures | repaired | frame: its first page does not show the two at odds |
| `lcj01_forgotten_word` | The Forgotten Word | repaired | frame: its first page does not show the two at odds |
| `lcj02_children` | The Children's Secret Language | repaired | frame: its first page does not show the two at odds |
| `lcj03_story_without` | The Story Without Words | repaired | frame: its first page does not show the two at odds |
| `lcj04_welcome_child` | The Welcome of a New Child | repaired | frame: its first page does not show the two at odds |
| `lcj05_children` | The Children's Assembly | repaired | frame: its first page does not show the two at odds |
| `lcj06_journey_alone` | The First Journey Alone | repaired | frame: its first page does not show the two at odds |
| `lcj07_coming_age` | The Coming-Of-Age Question | repaired | frame: its first page does not show the two at odds |
| `lcj08_game_ancestors` | The Game of the Ancestors | repaired | frame: its first page does not show the two at odds |
| `lcj09_youngest_teacher` | The Youngest Teacher | repaired | frame: its first page does not show the two at odds |
| `lcj10_elder_refuses` | The Elder Who Refuses to Retire | repaired | frame: its first page does not show the two at odds |
| `lcj11_song_long_years` | The Song of Long Years | repaired | frame: its first page does not show the two at odds |
| `lcj12_apprentice` | The Apprentice Becomes the Teacher | repaired | frame: its first page does not show the two at odds |
| `lcj13_forgotten_elders` | The Forgotten Elders' Gathering | repaired | frame: an emergency on its first page |
| `lcj14_wisdom_being` | The Wisdom of Being Wrong | repaired | frame: its first page does not show the two at odds |
| `lcj16_shared_harvest` | The Shared Harvest | repaired | frame: its first page does not show the two at odds |
| `lcj17_last_breadfruit` | The Last Breadfruit | repaired | frame: its first page does not show the two at odds |
| `lcj19_river_guardians` | The River's Little Guardians | repaired | frame: its first page does not show the two at odds |
| `lcj20_season_rest` | The Season of Rest | repaired | frame: its first page does not show the two at odds |
| `lcj21_promise_future` | The Promise to Future Generations | repaired | frame: its first page does not show the two at odds |
| `lcj22_healer_oath` | The Healer's Oath | repaired | frame: its first page does not show the two at odds |
| `lcj26_experiment` | The Experiment Everyone Saw | repaired | frame: its first page does not show the two at odds |
| `lcj27_knowledge` | The Knowledge Keepers | repaired | frame: its first page does not show the two at odds |
| `lcj28_right_learn` | The Right to Learn | repaired | frame: its first page does not show the two at odds |
| `lcj29_discovery_failed` | The Discovery That Failed | repaired | frame: its first page does not show the two at odds |
| `lcj32_artist_freedom` | The Artist's Freedom | repaired | frame: its first page does not show the two at odds |
| `lcj33_clothes_we` | The Clothes We Choose | repaired | frame: its first page does not show the two at odds |
| `lcj34_masterpiece` | The Masterpiece Nobody Wanted | repaired | frame: its first page does not show the two at odds |
| `lcj35_fair_exchange` | The Fair Exchange | repaired | frame: its first page does not show the two at odds |
| `lcj37_apprentice` | The Apprentice's Complaint | repaired | frame: its first page does not show the two at odds |
| `lcj38_price_promise` | The Price of a Promise | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `lcj39_return_distant` | The Return From Distant Shores | repaired | frame: its first page does not show the two at odds |
| `lcj40_isolan_talent` | The Great Isolan Talent Show | repaired | frame: its first page does not show the two at odds |
| `lcj41_festival` | The Festival of Ridiculous Hats | repaired | frame: its first page does not show the two at odds |
| `lcj42_village_favorite` | The Village's Favorite Joke | repaired | frame: its first page does not show the two at odds |
| `lcj44_song_voyagers` | The Song of the Voyagers | repaired | frame: its first page does not show the two at odds |
| `lcj45_canoe_builders` | The Canoe Builders' Gathering | repaired | frame: its first page does not show the two at odds |
| `lcj46_village_own` | The Village's Own Welcome | repaired | frame: its first page does not show the two at odds |
| `lcj47_fish_run` | The Fish Run | repaired | frame: its first page does not show the two at odds |
| `lcj48_knowledge_reef` | The Knowledge of the Reef Edge | repaired | frame: its first page does not show the two at odds |
| `lcj49_community` | The Community Workday | repaired | frame: its first page does not show the two at odds |
| `lcj50_gathering` | The Gathering of Storytellers | repaired | frame: its first page does not show the two at odds |
| `lif02_compliment_stuck` | The Compliment That Stuck | repaired | frame: its first page does not show the two at odds |
| `lif03_more_friends` | More Friends Than Pots | repaired | frame: its first page does not show the two at odds |
| `lif04_smaller_used` | Smaller Than It Used to Be | repaired | frame: its first page does not show the two at odds |
| `lif07_what_so_worried` | What (name1) Was So Worried About | repaired | frame: its first page does not show the two at odds |
| `lif08_schedule` | No Schedule | repaired | frame: its first page does not show the two at odds |
| `lif09_were_you_ever` | Were You Ever Sad? | repaired | frame: its first page does not show the two at odds |
| `lif10_children_helped` | The Children (name1) Helped Raise | repaired | frame: its first page does not show the two at odds |
| `lif11_best_year` | The Best Year | repaired | frame: its first page does not show the two at odds |
| `lif12_canoe_under_hut` | The Canoe Under the Hut | repaired | frame: its first page does not show the two at odds |
| `lif14_second_half` | The Second Half | repaired | frame: its first page does not show the two at odds |
| `lif17_enough` | Enough | repaired | frame: its first page does not show the two at odds |
| `lif19_joke_made` | The Joke That Made Everyone Laugh | repaired | frame: its first page does not show the two at odds |
| `lif21_wrong_about` | Wrong About (name2) | repaired | frame: its first page does not show the two at odds |
| `lif22_luck_effort` | Luck or Effort | repaired | frame: its first page does not show the two at odds |
| `lif26_moment_nobody` | The Moment Nobody Noticed | repaired | frame: its first page does not show the two at odds |
| `lif27_so_young_after` | Not So Young After All | repaired | frame: its first page does not show the two at odds |
| `lif29_right_all_along` | Right All Along | repaired | frame: its first page does not show the two at odds |
| `lif31_second_try` | The Second Try | repaired | frame: its first page does not show the two at odds |
| `lif32_slept_through` | Slept Through It | repaired | frame: its first page does not show the two at odds |
| `lif33_what_mattered` | What Mattered Most | repaired | frame: its first page does not show the two at odds |
| `lif34_rich_ways` | Rich in Strange Ways | repaired | frame: its first page does not show the two at odds |
| `lif35_angry_year` | The Angry Year | repaired | frame: its first page does not show the two at odds |
| `lif38_taking_stock` | Taking Stock at Harvest | repaired | frame: its first page does not show the two at odds |
| `lif40_carver_didnt` | The Carver (name1) Didn't Become | repaired | frame: its first page does not show the two at odds |
| `lif41_knew` | Who Knew? | repaired | frame: its first page does not show the two at odds |
| `lif43_long_way_round` | The Long Way Round | repaired | frame: its first page does not show the two at odds |
| `lif44_choice_still` | The Choice (name1) Still Isn't Sure About | repaired | frame: its first page does not show the two at odds |
| `lif45_late_some_things` | Too Late for Some Things | repaired | frame: its first page does not show the two at odds |
| `lif46_still_curious` | Still Curious | repaired | frame: its first page does not show the two at odds |
| `lif48_best_nothing` | The Best Day Was Nothing Special | repaired | frame: its first page does not show the two at odds |
| `lif49_version_left` | The Version Who Left | repaired | 1 question(s) keep the author's order |
| `lo01_fishing_song` | The Fishing Song | repaired | frame: its first page does not show the two at odds |
| `lo02_birds_threes` | Birds in Threes | repaired | frame: its first page does not show the two at odds |
| `lo03_itchy_palm` | The Itchy Palm | repaired | frame: its first page does not show the two at odds |
| `lo04_never_step_over` | Never Step Over a Digging Stick | repaired | frame: its first page does not show the two at odds |
| `lo05_same_dream` | The Same Dream | repaired | frame: its first page does not show the two at odds |
| `lo06_speak_them_they` | Speak of Them and They Appear | repaired | frame: its first page does not show the two at odds |
| `lo08_salt_over` | Salt Over the Shoulder | repaired | frame: its first page does not show the two at odds |
| `lo09_unlucky_number` | The Unlucky Number | repaired | frame: an ending harms a villager |
| `lo10_shooting_star` | The Shooting Star | repaired | frame: its first page does not show the two at odds |
| `lo11_one_those_days` | One of Those Days | repaired | frame: its first page does not show the two at odds |
| `lo12_knock_wood` | Knock on Wood | repaired | frame: its first page does not show the two at odds |
| `lo13_lucky_seat` | The Lucky Seat | repaired | frame: its first page does not show the two at odds |
| `lo14_moth_hut` | The Moth in the Hut | repaired | frame: its first page does not show the two at odds |
| `lo16_sneeze_means_true` | The Sneeze That Means It's True | repaired | frame: its first page does not show the two at odds |
| `lo17_left_foot_first` | Left Foot First | repaired | frame: its first page does not show the two at odds |
| `lo18_fish_goes_back` | The First Fish Goes Back | repaired | frame: its first page does not show the two at odds |
| `lo20_coin_face_up` | The Coin Face Up | repaired | frame: its first page does not show the two at odds |
| `lo22_ringing_ear` | Ringing in the Ear | repaired | frame: its first page does not show the two at odds |
| `lo23_same_gift` | The Same Gift | repaired | frame: its first page does not show the two at odds |
| `lo25_path_never_takes` | The Path (name1) Never Takes | repaired | frame: its first page does not show the two at odds |
| `lo27_swapping_charms` | Swapping Charms | repaired | frame: its first page does not show the two at odds |
| `lo28_dont_say_until` | Don't Say It Until It's in the Canoe | repaired | frame: its first page does not show the two at odds |
| `lo29_hiccup_cure` | The Hiccup Cure | repaired | frame: its first page does not show the two at odds |
| `lo30_lucky_day` | A Lucky Day | repaired | frame: its first page does not show the two at odds |
| `lo32_lavastone_garden` | The Lavastone in the Garden | repaired | frame: its first page does not show the two at odds |
| `lo36_lost_over_side` | Lost Over the Side | repaired | frame: its first page does not show the two at odds |
| `lo37_stone_chose` | The Stone That Chose | repaired | frame: its first page does not show the two at odds |
| `lo39_child_pretty` | The Child's Pretty Stone | repaired | frame: its first page does not show the two at odds |
| `lo40_tireless_necklace` | The Tireless Necklace | repaired | frame: its first page does not show the two at odds |
| `lo41_stone_points` | The Stone That Points to Water | repaired | frame: its first page does not show the two at odds |
| `lo43_stone_took_years` | The Stone That Took the Years | repaired | frame: its first page does not show the two at odds |
| `lo44_night_stone_kept` | The Night the Stone Kept Them Warm | repaired | frame: its first page does not show the two at odds |
| `lo45_stone_nobody_will` | The Stone Nobody Will Touch | repaired | frame: its first page does not show the two at odds |
| `lo47_shattered_stone` | The Shattered Stone | repaired | frame: its first page does not show the two at odds |
| `lo49_visitor_gift` | The Visitor's Gift | repaired | frame: its first page does not show the two at odds |
| `lo50_where_do` | Where Do Lavastones Come From? | repaired | frame: its first page does not show the two at odds |
| `lvauth02_rookie` | The Rookie and the Collapsing Bridge | repaired | frame: its first page names fewer than two cast villagers |
| `lvauth03_master_never` | The Master Who Never Failed | repaired | frame: its first page does not show the two at odds |
| `lvauth04_chief_sacred` | The Chief's Sacred Dream | repaired | frame: its first page does not show the two at odds |
| `lvauth08_apprentice` | The Apprentice Who Corrected the Elder | repaired | frame: its first page does not show the two at odds |
| `lvauth12_chief_rain` | The Chief and the Rain Dance | repaired | 1 question(s) keep the author's order |
| `lvauth18_guardians` | The Two Communities' Council | repaired | 1 question(s) keep the author's order |
| `lvauth23_rookie_rescue` | The Rookie's First Rescue | repaired | 1 question(s) keep the author's order |
| `lvcir02_crab_wanted` | The Crab That Wanted to Live | repaired | frame: its first page does not show the two at odds |
| `lvcir03_mushroom` | The Mushroom Beneath the Fallen Tree | repaired | frame: its first page does not show the two at odds |
| `lvcir07_octopus_pot` | The Octopus in the Pot | repaired | frame: its first page does not show the two at odds |
| `lvcir08_last_moth` | The Last Moth | repaired | frame: its first page does not show the two at odds |
| `lvcir09_fisher_thanks` | The Fisher's Thanks | repaired | frame: its first page does not show the two at odds |
| `lvcir11_forest_many` | The Forest's Many Mouths | repaired | frame: its first page does not show the two at odds |
| `lvcir17_healer_beetle` | The Healer and the Beetle | repaired | frame: its first page does not show the two at odds |
| `lvcir23_coral_stone` | The Coral That Was Not a Stone | repaired | frame: its first page does not show the two at odds |
| `lvcir30_smallest_life` | The Smallest Life | repaired | frame: its first page does not show the two at odds |
| `lvcir31_whale` | The Whale That Did Not Return | repaired | frame: its first page does not show the two at odds |
| `lvlife02_draught` | The Sleeping Draught | repaired | frame: its first page does not show the two at odds |
| `lvlife08_patient_fears` | The Patient Who Fears the Knife | repaired | frame: its first page does not show the two at odds |
| `lvlife11_empty_granary` | The Empty Granary | repaired | frame: its first page does not show the two at odds |
| `lvlife15_worms_beneath` | The Worms Beneath the Roots | repaired | frame: its first page names fewer than two cast villagers |
| `lvlife17_mangrove` | The Mangrove and the Canoe | repaired | frame: its first page does not show the two at odds |
| `lvlife18_fruit_arrived` | The Fruit That Arrived by Sea | repaired | frame: its first page names fewer than two cast villagers |
| `lvlife21_story_tablet` | The Story or the Tablet | repaired | frame: its first page does not show the two at odds |
| `lvlife22_map_old_path` | The Map of the Old Path | repaired | frame: its first page does not show the two at odds |
| `lvlife23_song_stored` | The Song That Stored the Seasons | repaired | frame: its first page does not show the two at odds |
| `lvlife24_drum` | The Drum of the New Generation | repaired | frame: its first page does not show the two at odds |
| `lvlife26_web_woven` | The Web-woven Shawl | repaired | frame: its first page does not show the two at odds |
| `lvlife27_blanket_rainy` | The Blanket for the Rainy Season | repaired | frame: its first page names fewer than two cast villagers |
| `lvlife31_colors_reef` | The Colors of the Reef | repaired | frame: its first page does not show the two at odds |
| `lvlife35_wedding_cloth` | The Wedding Cloth | repaired | frame: its first page does not show the two at odds |
| `lvlife36_fern_printed` | The Fern-printed Dress | repaired | frame: its first page does not show the two at odds |
| `lvlife39_hive_orchard` | The Hive at the Orchard | repaired | frame: its first page does not show the two at odds |
| `lvlife40_fruit_tree` | The Fruit Tree and the Bat | repaired | frame: its first page does not show the two at odds |
| `lvlife43_library_hands` | The Library of Hands | repaired | frame: its first page does not show the two at odds |
| `lvlife45_design_name` | The Old Design and the New Name | repaired | frame: its first page does not show the two at odds |
| `lvmed04_draught` | The Sleeping Draught | repaired | frame: its first page does not show the two at odds |
| `lvmed10_sight_behind` | The Sight Behind the Cloud | repaired | frame: its first page does not show the two at odds |
| `lvmed23_painful_truth` | The Painful Truth | repaired | frame: its first page does not show the two at odds |
| `lvmed31_choose_healer` | The Village Chooses a Healer | repaired | frame: its first page does not show the two at odds |
| `lvppl02_blue_cloth` | The Blue Cloth | repaired | frame: its first page does not show the two at odds |
| `lvppl03_cloth_changed` | The Cloth That Changed Its Mind | repaired | frame: its first page does not show the two at odds |
| `lvppl08_among_heathens` | A Day Among the Heathens | repaired | 1 question(s) keep the author's order |
| `lvuns04_map_broken` | The Map on the Broken Board | repaired | frame: its first page does not show the two at odds |
| `lvuns05_stranger` | The Stranger in the Stories | repaired | frame: its first page does not show the two at odds |
| `lvuns08_gift_might` | The Gift That Might Be a Warning | repaired | frame: its first page does not show the two at odds |
| `lvuns10_footprint` | The Footprint Larger Than a Bear | repaired | frame: its first page does not show the two at odds |
| `lvuns14_biggles_second` | Biggles and the Second Set of Footsteps | repaired | frame: its first page does not show the two at odds |
| `lvuns18_whale_island` | The Whale with the Island on Its Back | repaired | frame: its first page does not show the two at odds |
| `lvuns22_are_we_spirits` | Are We the Spirits? | repaired | frame: its first page does not show the two at odds |
| `lvuns29_legend_fire` | The Legend of the First Fire | repaired | frame: its first page does not show the two at odds |
| `lvuns30_creature` | The Creature That Needed a Name | repaired | frame: its first page does not show the two at odds |
| `lvuns39_relic_world` | The Relic of a World Unseen | repaired | frame: its first page names fewer than two cast villagers |
| `lvway01_flood_before` | The Flood Before Dawn | repaired | 1 question(s) keep the author's order |
| `lvway02_dry_well` | The Dry Well | repaired | 1 question(s) keep the author's order |
| `lvway03_bridge_roots` | The Bridge of Roots | repaired | 1 question(s) keep the author's order |
| `lvway04_sick_orchard` | The Sick Orchard | repaired | 1 question(s) keep the author's order |
| `lvway06_mystery` | The Mystery of the Spoiled Grain | repaired | 1 question(s) keep the author's order |
| `lvway07_new_plow` | The New Plow | repaired | 1 question(s) keep the author's order |
| `lvway08_wall_ancestors` | The Wall of the Ancestors | repaired | frame: its first page does not show the two at odds |
| `lvway13_magic_failed` | The Magic That Failed | repaired | frame: its first page does not show the two at odds |
| `lvway14_animal_would` | The Animal That Would Not Work | repaired | 1 question(s) keep the author's order |
| `lvway18_forest_path` | The Forest Path or the Stone Road | repaired | 1 question(s) keep the author's order |
| `lvway19_healing_debate` | The Great Healing Debate | repaired | 1 question(s) keep the author's order |
| `lvway24_council_four` | The Council of Four Voices | repaired | 1 question(s) keep the author's order |
| `lvway29_orchard_bees` | The Orchard and the Bees | repaired | frame: its first page does not show the two at odds |
| `lvway30_firewood_tree` | The Last Firewood Tree | repaired | 1 question(s) keep the author's order |
| `lvway31_choice` | The Choice of the Apprentice | repaired | frame: its first page does not show the two at odds |
| `lvway33_four_ways_make` | The Four Ways to Make Light | repaired | 1 question(s) keep the author's order |
| `mie_mysterious_mask` | The Mysterious Mask | repaired | frame: its first page does not show the two at odds |
| `my003_second_footprint` | The Second Footprint | repaired | frame: its first page does not show the two at odds |
| `my011_door_there` | The Door That Was Not There | repaired | frame: its first page does not show the two at odds |
| `my012_mirror_another` | The Mirror of Another Age | repaired | frame: its first page does not show the two at odds |
| `my013_guest_knew` | The Guest Who Knew Tomorrow | repaired | frame: its first page does not show the two at odds |
| `my016_potion_two` | The Potion with Two Labels | repaired | frame: its first page does not show the two at odds |
| `my019_three_gifts` | The Three Gifts of the Wanderer | repaired | frame: its first page does not show the two at odds |
| `my021_song_opens_cave` | The Song That Opens the Cave | repaired | frame: its first page does not show the two at odds |
| `my026_house_dreamed` | The House That Dreamed | repaired | frame: its first page does not show the two at odds |
| `my027_river_returned` | The River's Returned Gift | repaired | frame: its first page does not show the two at odds |
| `my029_name_spoken_well` | The Name Spoken from the Well | repaired | frame: its first page does not show the two at odds |
| `my030_gift_could_given` | The Gift That Could Not Be Given | repaired | frame: its first page does not show the two at odds |
| `my033_stone_remembered` | The Stone That Remembered | repaired | frame: its first page does not show the two at odds |
| `my034_two_identical` | The Two Identical Travelers | repaired | frame: its first page names fewer than two cast villagers |
| `my037_forest_borrowed` | The Forest's Borrowed Voice | repaired | frame: its first page does not show the two at odds |
| `my039_clay_figure` | The Clay Figure in the Garden | repaired | frame: its first page does not show the two at odds |
| `my044_guest_left_name` | The Guest Who Left No Name | repaired | frame: its first page does not show the two at odds |
| `my053_voice_boundary` | The Voice at the Old Boundary | repaired | frame: its first page does not show the two at odds |
| `my054_three_knocks` | The Three Knocks at Midnight | repaired | frame: its first page does not show the two at odds |
| `my063_bargain_hidden` | The Bargain of the Hidden Garden | repaired | frame: its first page does not show the two at odds |
| `my066_night_open_doors` | The Night of the Open Doors | repaired | frame: its first page does not show the two at odds |
| `my067_hidden_companion` | The Hidden Companion | repaired | frame: its first page does not show the two at odds |
| `my071_visitor_final` | The Visitor's Final Footstep | repaired | frame: its first page does not show the two at odds |
| `my072_jar_two_sunrises` | The Jar of Two Sunrises | repaired | frame: its first page does not show the two at odds |
| `my073_dreamer_stranger` | The Dreamer's Stranger | repaired | frame: its first page does not show the two at odds |
| `my078_forest_unclaimed` | The Forest's Unclaimed Box | repaired | frame: its first page does not show the two at odds |
| `my085_box_storms` | The Box of Little Storms | repaired | frame: its first page does not show the two at odds |
| `my093_ancient_bottle` | The Ancient Bottle's Warning | repaired | frame: its first page does not show the two at odds |
| `my094_shore_unseen` | The Shore's Unseen Companion | repaired | frame: its first page does not show the two at odds |
| `my095_basket_unknown` | The Basket of Unknown Fruit | repaired | frame: its first page does not show the two at odds |
| `nat05_seal_canoe` | The Seal on the Canoe Landing | repaired | 1 question(s) keep the author's order |
| `new101_spring` | The Spring That Reflected Tomorrow | repaired | frame: its first page does not show the two at odds |
| `new102_second_shadow` | The Second Shadow | repaired | frame: its first page does not show the two at odds |
| `new104_charm_forgot` | The Charm That Forgot | repaired | frame: its first page does not show the two at odds |
| `new105_night_exchanged` | The Night of Exchanged Voices | repaired | frame: its first page does not show the two at odds |
| `new106_blessing_tree` | The Blessing of the Old Tree | repaired | frame: its first page does not show the two at odds |
| `new107_mirror_other` | The Mirror of Other Years | repaired | frame: its first page does not show the two at odds |
| `new109_blue_flame` | The Blue Flame | repaired | frame: its first page does not show the two at odds |
| `new111_fishing_line` | The Fishing Line Dispute | repaired | frame: an emergency on its first page |
| `new112_watch_night` | The Watch at Night | repaired | frame: its first page does not show the two at odds |
| `new113_lost_public` | The Lost Public Tools | repaired | frame: its first page does not show the two at odds |
| `new118_stranger` | The Stranger's Complaint | repaired | frame: its first page does not show the two at odds |
| `new120_vote_tied` | The Vote That Tied | repaired | frame: an emergency on its first page |
| `new121_scientist` | The Little Scientist | repaired | frame: its first page does not show the two at odds |
| `new122_secret_fort` | The Secret Fort | repaired | frame: its first page does not show the two at odds |
| `new123_first_fish` | The First Fish | repaired | frame: its first page does not show the two at odds |
| `new124_teacher` | The Teacher Who Listened | repaired | frame: its first page does not show the two at odds |
| `new125_broken_toy_boat` | The Broken Toy Boat | repaired | frame: its first page does not show the two at odds |
| `new126_child_feared` | The Child Who Feared Thunder | repaired | frame: an emergency on its first page |
| `new128_lost_shell` | The Lost Shell Collection | repaired | frame: its first page does not show the two at odds |
| `new129_serious_play` | The Very Serious Play | repaired | frame: an emergency on its first page |
| `new130_young_helper` | The Young Helper | repaired | 1 question(s) keep the author's order |
| `new131_elder_garden` | The Elder's Last Garden | repaired | frame: its first page does not show the two at odds |
| `new133_fisher_hands` | The Old Fisher's Hands | repaired | frame: its first page does not show the two at odds |
| `new134_birthday` | The Birthday No One Counted | repaired | frame: an emergency on its first page |
| `new135_teacher_retired` | The Teacher Who Retired | repaired | frame: its first page does not show the two at odds |
| `new137_last_dance` | The Last Dance | repaired | frame: an emergency on its first page |
| `new138_grandparent` | The Grandparent's Story | repaired | frame: its first page does not show the two at odds |
| `new139_old_scar` | The Old Scar | repaired | frame: its first page does not show the two at odds |
| `new140_bench_sun` | The Bench in the Sun | repaired | frame: its first page does not show the two at odds |
| `new162_farmer_shy` | The Farmer's Shy Admirer | repaired | frame: its first page does not show the two at odds |
| `new163_proposal` | The Unexpected Proposal | repaired | frame: its first page does not show the two at odds |
| `new164_love_letter` | The Love Letter Lost | repaired | frame: its first page does not show the two at odds |
| `new166_wedding_without` | The Wedding Without a Feast | repaired | frame: its first page does not show the two at odds |
| `new167_partners_work` | The Partners at Work | repaired | frame: an emergency on its first page |
| `new168_friendship` | The Friendship After No | repaired | frame: its first page does not show the two at odds |
| `new170_newcomer_choice` | The Newcomer's Choice | repaired | frame: its first page does not show the two at odds |
| `new171_record_washed` | The Record Washed Away | repaired | frame: its first page does not show the two at odds |
| `new172_wrong_name` | The Wrong Name | repaired | frame: its first page does not show the two at odds |
| `new173_name_lost_magic` | The Name Lost to Magic | repaired | frame: its first page does not show the two at odds |
| `new177_two_histories` | The Two Histories | repaired | frame: an emergency on its first page |
| `new179_old_songbook` | The Old Songbook | repaired | frame: its first page does not show the two at odds |
| `new181_apprentice` | The Apprentice's First Failure | repaired | frame: an emergency on its first page |
| `new183_unwanted` | The Unwanted Promotion | repaired | frame: its first page does not show the two at odds |
| `new184_fisher_wanted` | The Fisher Who Wanted to Farm | repaired | frame: its first page does not show the two at odds |
| `new185_without_tasks` | The Day Without Tasks | repaired | frame: its first page does not show the two at odds |
| `new186_misunderstood` | The Misunderstood Apprentice | repaired | frame: its first page does not show the two at odds |
| `new187_shared_harvest` | The Shared Harvest | repaired | frame: its first page names fewer than two cast villagers |
| `new188_long_way_home` | The Long Way Home | repaired | frame: its first page names fewer than two cast villagers |
| `new189_night_shift` | The Night Shift | repaired | frame: its first page does not show the two at odds |
| `new190_worker_said` | The Worker Who Said No | repaired | frame: its first page does not show the two at odds |
| `new191_water_tasted` | The Water That Tasted Different | repaired | frame: an emergency on its first page |
| `new193_shells_holes` | The Shells with Holes | repaired | frame: its first page does not show the two at odds |
| `new194_ant_trail` | The Ant Trail Experiment | repaired | frame: its first page does not show the two at odds |
| `new195_two_kinds_ash` | The Two Kinds of Ash | repaired | frame: its first page does not show the two at odds |
| `new196_tide_clock` | The Tide Clock | repaired | frame: its first page does not show the two at odds |
| `new198_stone_floats` | The Stone That Floats | repaired | frame: its first page does not show the two at odds |
| `new199_breadfruit` | The Breadfruit Question | repaired | frame: its first page does not show the two at odds |
| `new200_echo_cave` | The Echo in the Cave | repaired | frame: an emergency on its first page |
| `rm43_last_canoe` | The Last Canoe In | repaired | 1 question(s) keep the author's order |
| `rm77_last_red_dye` | The Last of the Red Dye | repaired | 1 question(s) keep the author's order |
| `s004_two_hammocks` | Two Hammocks, One Storm | repaired | frame: its first page does not show the two at odds |
| `s006_basket_beach` | The Basket on the Beach | repaired | frame: an emergency on its first page |
| `s009_elder_forgot_get` | The Elder Who Forgot to Get Old | repaired | frame: an emergency on its first page |
| `s024_sleepwalkers` | The Sleepwalkers | repaired | frame: its first page does not show the two at odds |
| `s026_chief_bad_idea` | The Chief's Bad Idea | repaired | frame: its first page does not show the two at odds |
| `s027_isolan_fire` | The Isolan at the Fire | repaired | frame: its first page does not show the two at odds |
| `s036_weaver_pattern` | The Weaver's New Pattern | repaired | frame: its first page does not show the two at odds |
| `s039_sacred_pool` | The Sacred Pool | repaired | frame: its first page does not show the two at odds |
| `s045_master_builder` | The Master Builder's Last Lesson | repaired | frame: its first page does not show the two at odds |
| `s047_night_falling` | The Night of Falling Stars | repaired | frame: its first page does not show the two at odds |
| `s048_elder_wet_rocks` | The Elder on the Wet Rocks | repaired | frame: its first page does not show the two at odds |
| `s059_magic_seed` | The Magic Seed | repaired | frame: its first page does not show the two at odds |
| `s075_too_many_cooks` | Too Many Cooks | repaired | frame: its first page does not show the two at odds |
| `s078_second_name_day` | The Second Name Day | repaired | frame: its first page does not show the two at odds |
| `s081_feast_elders` | The Feast for the Elders | repaired | frame: its first page does not show the two at odds |
| `s082_healer_mistake` | The Healer's Mistake | repaired | frame: its first page does not show the two at odds |
| `s087_swapping_mango` | The Swapping Mango | repaired | frame: its first page does not show the two at odds |
| `s090_baby_ferns` | The Baby in the Ferns | repaired | frame: its first page does not show the two at odds |
| `sss001_cartographer` | The Cartographer Who Cannot See | repaired | frame: its first page does not show the two at odds |
| `sss002_drum_heard` | The Drum Heard Through the Floor | repaired | frame: its first page does not show the two at odds |
| `sss003_missing_hand` | The Missing Hand, the Steady Eye | repaired | frame: its first page does not show the two at odds |
| `sss004_healer_forgets` | The Healer Who Forgets Names | repaired | frame: its first page does not show the two at odds |
| `sss005_child_needs` | The Child Who Needs Quiet | repaired | frame: its first page does not show the two at odds |
| `sss007_weaver_her` | The Weaver and Her Sweetheart | repaired | frame: its first page does not show the two at odds |
| `sss008_two_fathers` | Two Fathers at the Cradle | repaired | frame: its first page names fewer than two cast villagers |
| `sss009_friend_stopped` | The Friend Who Stopped Coming | repaired | frame: its first page does not show the two at odds |
| `sss010_reads_slowly` | The Apprentice Who Reads Slowly | repaired | frame: its first page does not show the two at odds |
| `sss012_argument_help` | The Argument About Help | repaired | frame: its first page names fewer than two cast villagers |
| `sss014_elder_loves` | The Elder Who Loves Another Elder | repaired | frame: its first page does not show the two at odds |
| `sss016_living_conch` | The Last Living Conch | repaired | frame: its first page does not show the two at odds |
| `sss020_stone_stains` | The Stone That Stains | repaired | frame: its first page does not show the two at odds |
| `sss023_wedding_rings` | The Wedding Rings of Shell | repaired | frame: its first page does not show the two at odds |
| `sss024_gem_wasnt` | The Gem That Wasn't | repaired | frame: its first page does not show the two at odds |
| `sss032_tracks_biggles` | The Tracks of Biggles | repaired | frame: its first page names fewer than two cast villagers |
| `sss037_horizon_moved` | The Horizon That Moved | repaired | frame: its first page does not show the two at odds |
| `sss046_village_without` | The Village Without Gods | repaired | frame: its first page does not show the two at odds |
| `sss047_price_machine` | The Price of the New Machine | repaired | frame: its first page does not show the two at odds |
| `sss052_festival_hair` | The Festival Hair Catastrophe | repaired | frame: its first page does not show the two at odds |
| `sss054_elder_second` | The Elder's Second Apprenticeship | repaired | frame: its first page does not show the two at odds |
| `sss055_argument_chair` | The Argument Over a Chair | repaired | frame: its first page does not show the two at odds |
| `sss056_unsent_apology` | The Unsent Apology | repaired | frame: its first page does not show the two at odds |
| `sss057_was_wrong` | The Apprentice Who Was Wrong | repaired | frame: its first page does not show the two at odds |
| `sss058_friend_likes` | The Friend Who Likes Silence | repaired | frame: its first page does not show the two at odds |
| `sss059_broken_promise` | The Broken Promise to a Child | repaired | frame: its first page does not show the two at odds |
| `sss063_feast_nobody` | The Feast Nobody Wanted | repaired | frame: its first page does not show the two at odds |
| `sss069_sadness_without` | The Sadness Without a Name | repaired | frame: its first page does not show the two at odds |
| `sss071_child_thinks` | The Child Who Thinks Differently | repaired | frame: its first page does not show the two at odds |
| `sss075_night_sleep` | The Night of Little Sleep | repaired | frame: its first page does not show the two at odds |
| `sss076_heavy_basket` | The Heavy Basket | repaired | frame: its first page does not show the two at odds |
| `sss079_same_path_every` | The Same Path Every Morning | repaired | frame: its first page does not show the two at odds |
| `sss080_many_feelings` | The Day of Too Many Feelings | repaired | frame: its first page does not show the two at odds |
| `sss081_memory_returned` | The Memory That Returned | repaired | frame: its first page does not show the two at odds |
| `sss082_numbers_sand` | The Numbers in the Sand | repaired | frame: its first page does not show the two at odds |
| `sss083_friend_needed` | The Friend Who Needed Distance | repaired | frame: its first page does not show the two at odds |
| `sss086_heard_too_much` | The Apprentice Who Heard Too Much | repaired | frame: its first page does not show the two at odds |
| `sss088_quiet_healer` | The Quiet Healer | repaired | frame: its first page does not show the two at odds |
| `sss089_cheerfulness` | The Mask of Cheerfulness | repaired | frame: its first page does not show the two at odds |
| `sss091_argument_grew` | The Argument That Grew Too Large | repaired | frame: its first page does not show the two at odds |
| `sss093_boy_could_stop` | The Boy Who Could Not Stop Worrying | repaired | frame: its first page does not show the two at odds |
| `sss094_one_instruction` | The Apprentice Who Needed One Instruction | repaired | frame: its first page does not show the two at odds |
| `sup02_soap_smelled` | The Soap That Smelled of Flowers | repaired | frame: its first page does not show the two at odds |
| `sup03_bubbles_stream` | Bubbles in the Stream | repaired | frame: its first page does not show the two at odds |
| `sup04_sack_yellow` | A Sack for the Yellow Fruit | repaired | frame: its first page does not show the two at odds |
| `sup06_pile_fish_bones` | The Pile of Fish Bones | repaired | frame: its first page does not show the two at odds |
| `sup07_keeps_taking` | Who Keeps Taking the Soap? | repaired | frame: an emergency on its first page |
| `sup08_torn_sail` | The Torn Sail | repaired | frame: its first page does not show the two at odds |
| `sup09_first_bolt` | The First Bolt | repaired | frame: its first page does not show the two at odds |
| `sup11_many_cooks_soap` | Too Many Cooks at the Soap Pot | repaired | frame: its first page does not show the two at odds |
| `sup12_tool_basket` | The Tool Basket in the Stream | repaired | frame: its first page does not show the two at odds |
| `sup13_washing_day_pond` | Washing Day at the Pond | repaired | frame: its first page does not show the two at odds |
| `sup14_cloth_blades` | Cloth for Blades | repaired | frame: its first page does not show the two at odds |
| `tt02_climb` | The Climb | repaired | frame: its first page does not show the two at odds |
| `tt03_afraid_anything` | Not Afraid of Anything | repaired | frame: its first page does not show the two at odds |
| `tt04_i_knew` | I Knew That | repaired | frame: its first page does not show the two at odds |
| `tt05_official_taster` | The Official Taster | repaired | frame: its first page does not show the two at odds |
| `tt06_keeping_warm` | Keeping It Warm | repaired | frame: its first page does not show the two at odds |
| `tt08_wave` | The Wave | repaired | frame: its first page does not show the two at odds |
| `tt09_secret_ingredient` | The Secret Ingredient | repaired | frame: its first page does not show the two at odds |
| `tt10_melon_didnt_grow` | The Melon (name1) Didn't Grow | repaired | frame: its first page does not show the two at odds |
| `tt11_made_up_stars` | The Made-Up Stars | repaired | frame: its first page does not show the two at odds |
| `tt12_farther_every` | Farther Every Year | repaired | frame: its first page does not show the two at odds |
| `tt13_grand_entrance` | The Grand Entrance | repaired | frame: its first page does not show the two at odds |
| `tt14_tall_tale_contest` | The Tall Tale Contest | repaired | frame: its first page does not show the two at odds |
| `tt15_mango_both_them` | The Mango Both of Them Were Watching | repaired | frame: its first page does not show the two at odds |
| `tt16_stubbed_toe` | The Stubbed Toe | repaired | frame: its first page does not show the two at odds |
| `tt17_accidental_hero` | The Accidental Hero | repaired | frame: its first page does not show the two at odds |
| `tt18_best_shade` | The Best Shade in the Village | repaired | frame: its first page does not show the two at odds |
| `tt19_crispy_bits` | The Crispy Bits | repaired | frame: its first page does not show the two at odds |
| `tt21_seal_gave_rides` | The Seal Who Gave Rides | repaired | frame: its first page does not show the two at odds |
| `tt23_brand_song` | The Brand-New Old Song | repaired | frame: its first page does not show the two at odds |
| `tt24_when_i_young_i` | When I Was Young I Could Lift That | repaired | frame: its first page does not show the two at odds |
| `tt25_i_saw_first` | I Saw It First | repaired | frame: its first page does not show the two at odds |
| `tt26_rarest_shell` | The Rarest Shell on Isola | repaired | frame: its first page does not show the two at odds |
| `tt27_let_me_show_you` | Let Me Show You | repaired | frame: its first page does not show the two at odds |
| `tt28_race` | The Race | repaired | frame: its first page does not show the two at odds |
| `tt29_heroic_carving` | The Heroic Carving | repaired | frame: its first page does not show the two at odds |
| `tt30_everybody_says_so` | Everybody Says So | repaired | frame: its first page does not show the two at odds |
| `tt31_gift_misses` | The Gift (name1) Misses | repaired | frame: its first page does not show the two at odds |
| `tt32_undefeated` | The Undefeated Champion | repaired | frame: its first page does not show the two at odds |
| `tt33_dibs_first_fruit` | Dibs on the First Fruit | repaired | frame: its first page does not show the two at odds |
| `tt34_rules_change` | Rules That Change | repaired | frame: its first page does not show the two at odds |
| `tt35_bigger_half` | The Bigger Half | repaired | frame: its first page does not show the two at odds |
| `tt36_places_has_never` | Places (name1) Has Never Been | repaired | frame: its first page does not show the two at odds |
| `tt37_good_scary_story` | Too Good a Scary Story | repaired | frame: its first page does not show the two at odds |
| `tt38_applause` | Applause for (name1) | repaired | frame: its first page does not show the two at odds |
| `tt39_awake_all_night` | Awake All Night | repaired | frame: its first page does not show the two at odds |
| `tt40_fishing_spot` | The Secret Fishing Spot | repaired | frame: its first page does not show the two at odds |
| `tt41_speech_about` | The Speech About (name1) | repaired | frame: its first page does not show the two at odds |
| `tt42_other_winning` | The Other Kind of Winning | repaired | frame: its first page does not show the two at odds |
| `tt43_predictions` | The Predictions | repaired | frame: its first page does not show the two at odds |
| `tt45_story_grew_way` | The Story That Grew on the Way | repaired | frame: its first page does not show the two at odds |
| `tt46_sings_beans` | (name1) Sings to the Beans | repaired | frame: its first page does not show the two at odds |
| `tt47_best_three_best` | Best of Three, Best of Five | repaired | frame: its first page does not show the two at odds |
| `tt48_row_baskets` | The Row of Baskets | repaired | frame: its first page does not show the two at odds |
| `tt49_glowing_fish_only` | The Glowing Fish Only (name1) Saw | repaired | frame: its first page does not show the two at odds |
| `tt50_clever_way_avoid` | The Very Clever Way to Avoid a Short Walk | repaired | frame: its first page does not show the two at odds |
| `vfx06_spare_sail` | The Spare Sail | repaired | frame: its first page does not show the two at odds |
| `vv1_elders_favorite` | The Elder's Favorite Stone | repaired | frame: its first page does not show the two at odds |
| `vv1_last_song_before` | The Last Song Before Sunset | repaired | frame: its first page does not show the two at odds |
| `vv1_unexpected` | The Unexpected Question | repaired | frame: its first page does not show the two at odds |
| `vv2_experimental_remedy` | The Experimental Remedy | repaired | frame: its first page does not show the two at odds |
| `vv2_hut_sharing_negotiation` | The Hut-Sharing Negotiation | repaired | frame: its first page does not show the two at odds |
| `vv2_timid_child` | The Timid Child | repaired | frame: its first page does not show the two at odds |
| `vv345_magician_naturalist` | The Magician and the Naturalist | repaired | 1 question(s) keep the author's order |
| `vv3_duel_terrible_inventors` | The Duel of the Terrible Inventors | repaired | frame: its first page does not show the two at odds |
| `vv3_gardening_contest` | The Gardening Contest | repaired | frame: its first page does not show the two at odds |
| `vv3_tale_telling_elder` | The Tale-Telling Elder | repaired | frame: its first page does not show the two at odds |
| `vv4_fruity_masterpiece` | The Fruity Masterpiece | repaired | frame: its first page names fewer than two cast villagers |
| `vv4_quiet_gardener` | The Quiet Gardener | repaired | frame: its first page does not show the two at odds |
| `vv5_meaning_of_faith` | The Meaning of "Faith" | repaired | frame: its first page does not show the two at odds |
| `vv5_multicultural_festival` | The Multicultural Festival | repaired | frame: its first page does not show the two at odds; 1 question(s) keep the author's order |
| `vv5_potluck_dispute` | The Potluck Dispute | repaired | frame: its first page names fewer than two cast villagers |
| `wd01_what_penguin` | What's a Penguin Doing on the Beach? | repaired | frame: its first page does not show the two at odds |
| `wd03_what_crab_doing` | What's a Crab Doing in the Cooking Pot? | repaired | frame: its first page does not show the two at odds |
| `wd04_what_coconut` | What's a Coconut Doing on the Roof? | repaired | frame: its first page does not show the two at odds |
| `wd06_what_starfish` | What's a Starfish Doing on the Doorpost? | repaired | frame: its first page does not show the two at odds |
| `wd08_what_frog_doing` | What's a Frog Doing in the Fruit Bowl? | repaired | frame: its first page does not show the two at odds |
| `wd09_what_sandal_doing` | What's a Sandal Doing Up a Tree? | repaired | frame: its first page does not show the two at odds |
| `wd11_what_crab_wearing` | What's That Crab Wearing? | repaired | frame: its first page does not show the two at odds |
| `wd12_what_bat_doing` | What's a Bat Doing in the Hut? | repaired | frame: its first page does not show the two at odds |
| `wd13_what_owl_doing` | What's an Owl Doing in the Storehouse? | repaired | frame: its first page does not show the two at odds |
| `wd18_what_pig_doing` | What's a Pig Doing in the Hammock? | repaired | frame: its first page does not show the two at odds |
| `wd22_what_seaweed` | What's Seaweed Doing on the Carving? | repaired | frame: its first page does not show the two at odds |
| `wd23_what_leaf_big` | What's a Leaf That Big Doing in My Hut? | repaired | frame: its first page does not show the two at odds |
| `wd25_what_egg_doing` | What's an Egg Doing in the Fruit Basket? | repaired | frame: its first page does not show the two at odds |
| `wd26_wrote_hello_beach` | Who Wrote "HELLO" on the Beach? | repaired | frame: its first page does not show the two at odds |
| `wd27_what_bowl_fruit` | What's a Bowl of Fruit Doing on the Beach? | repaired | frame: its first page does not show the two at odds |
| `wd28_what_fishing_net` | What's a Fishing Net Doing in a Tree? | repaired | frame: its first page does not show the two at odds |
| `wd29_what_crab_doing` | What's a Crab Doing in the Drum? | repaired | frame: its first page does not show the two at odds |
| `wd30_what_are_pebbles` | What Are Pebbles Doing on Every Doorstep? | repaired | frame: its first page does not show the two at odds |
| `wd32_what_ice_doing` | What's Ice Doing Falling from the Sky? | repaired | frame: its first page does not show the two at odds |
| `wd40_what_walking` | What's a Walking Stick Doing on the Beach? | repaired | frame: its first page does not show the two at odds |
| `wd42_what_butterfly` | What's a Butterfly Doing on (name1)'s Nose? | repaired | frame: its first page does not show the two at odds |
| `wd45_what_crab_doing` | What's That Crab Doing with a Leaf? | repaired | frame: its first page does not show the two at odds |
| `wd46_what_bright_fish` | What's a Bright Fish Doing in a Puddle? | repaired | frame: its first page does not show the two at odds |
| `wd47_what_seahorse` | What's a Seahorse Doing in the Net? | repaired | frame: its first page does not show the two at odds |
