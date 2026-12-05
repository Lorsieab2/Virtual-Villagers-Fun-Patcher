# Heathen Tribe Expansion and Evolution: audit against the owner's rules of 2026-12-04

Row `vv5_heathen_tribe_evolution` (New Believers). It is one optional patch, used only when ticked, and Owner's
Defaults keeps it on. Every rule below is in this one row. New behavior lives in the companion DLLs
(`VVFP Heathen Life.dll`, `VVFP Heathen Aging.dll`, `VVFP Heathen Mausoleum.dll`), and new data lives in the
patcher's own files beside the game. Nothing here patches the exe in place or writes to a save.

## The owner's words (verbatim)

> upcoming features for VV5 (optional unless selected in patcher)
> Heathen tribe can expand and grow. they act more like our own villagers, talking, practicing skills, using the
> various facilities, etc. Yes, even once the totems are torn down and puzzles solved. They can have babies and be a
> real tribe instead of being stuck in their camp all day, even twins and triplets depending on your village's
> Medicine level.
> the heathen tribe can be bigger. you can set their max population in the patch settings.
> oh and they can age and die and be replaced by new people. there's even a separate Shrine to the Ancestors
> (Mausoleum) just for dead heathens.

> i want the heathens to venture more outside of their base camp even if all the totems are torn down and puzzles
> solved. just slightly more

> oh and for mid-save games, repair saves should offer to add more heathens to the heathen tribe if like 20 below
> the heathen tribe cap. (in chunks of 5-10?)

> when i mean heathens should use the same facilities as our villagers: they can go "use" (cosmetic-only) the hot
> springs research lab noni bush crops lake statue anything else villagers natively do BUT NOT: the granary/food bin
> (instead heathens take their food and eat at ttheir camp) or the mausoleum (they have their own equivalent in the
> Shrine to the Ancestors)

> yes, they can "do jobs" at the same places villagers do. so they ca "fish" or "swim" in the lake, "honor" at the
> statue, etc. like our villagers. any color heathen. got it? 75% of the time is spent at their camp, 25% they are
> out doing things. got it?

> not just look. I want them to do things there, like their jobs or chatting etc (all for looks only, not depleting
> anything)

> like heathens assigned to farming will preferentially "harvest" in the noni bush, crops or lake. devotees honor at
> the shrine or the statue. you see what I mean?

> oh and of course, they only can do actions at places that the villagers have restored (puzzle-dependent) so no
> one can gather crops if the Hydroponic Farm puzzle is not complete yet.

> all those go in the heathen expansion patch

> when heathens do their jobs they should use the same animations as our villagers when doing them

> oh and if the heathen tribe is low, they should make more babies!

> and heathens that wait at places should probably say (looking at X) unless they are actually waiting for
> something or someone

> and yes, heathens can swim in bodies of water (lake waterfall springs etc)

> they can spend long times at places.

> heathens should age at the same rate as believers

> heathens prefer to do their highest skill. they should practice skills just like our villagers d[o]

> for the heathen mausoleum only, I'm wondering if I should add masks to their portraits. would make for a nice
> difference. / actually yes do that include it in heathen tribe expansion.

> oh and heathens can play sounds associated with their actions too / and particles

Added later the same day:

> for the heathen trive, besides the masters and chief there should be a roughly equal amount of all jobs

> when heathens practice skills they should actually gain skills

> Hey. Puzzle heathens = vanilla game. Don't alter their puzzles or curing behavior

## Rule by rule

Status key:
- **was there**: already built before this branch.
- **built**: done on this branch.
- **partly**: part of the rule is built; the rest is explained.
- **not built**: not done, with the reason.

File references point to this branch.

| # | Rule | Status | Evidence |
|---|------|--------|----------|
| 1 | 75% at camp, 25% out, even after every totem and puzzle; long stays | **built** (was: a square-root cap, a 15-unit cool-down and 25% of picks) | Each Heathen's own time out is measured on the real clock: `native/vvfp_heathen_life/vvfp_heathen_life.c` `account()`, `wants_out()` :1696, `paced()` :1703. The shares are Quiet 15, Normal 25 and Lively 35 (`out_percent()`), and no puzzle state is read. Stays of 1 to 3 rounds come from `stay()` :852. Tests: `Pace.test_about_a_quarter_of_each_heathens_time_is_spent_out` and `OwnerRules1204.test_a_stay_lasts_one_to_three_rounds`. |
| 2 | Do the villagers' native jobs with the same animations at the places, look-only, any color | **built** (was: harvests, the lab, the Idol, leisure and chats; the waterfall was gestures only; no swimming and no soaking) | Swimming is the believers' behavior 1 (0x45BF80): `look_swim` :1225, swim step type 8. Soaking is behavior 2 (0x45C000) without its payoff 0x16: `look_soak` :1240. The waterfall is the believers' dive and swim (0x45C960): `case LEISURE_FALLS` :1199. Crops use the farm plots' own pose 4 (0x457C80). No payoff step (type 0x14) and no skill-check step (type 0x0A) is ever queued. Mask color is never tested. Test: `OwnerRules1204.test_swimming_soaking_and_the_waterfall_are_the_believers_water_steps`. |
| 3 | The job follows the skill or assignment, preferentially, never forced | **built** | `best_skill()` :1765 is the game's own 0x4755C0, so a tie goes to the earlier skill. `action_skill()` :1778 maps Farming to the harvests, Research to the lab, Devotion to the Idol and the mud hut, and Parenting, Healing and Building to camp practice. The preference applies when d100 <= 85, at :1997 (the 14% off-preference rule). Test: `OwnerRules1204.test_the_highest_skill_is_preferred_and_a_tie_goes_to_the_earlier_skill`. |
| 4 | A place only once the villagers restored it | **built** (was: noni, crops, fish, the Idol and the huts gated; the lab and the pools were not) | The lab needs the Knowing Totem (4, as the dispatcher's 0x46C75E): :1955. The pools need the Rainbow Totem (12, as the chooser's 0x46AA5C): :1938. Swimming and fishing need The Lake (10): :1942. The believers' dislikes (0x25 water, 0x11 swimming, 0x10 the waterfall) are honored. Tests: `OwnerRules1204.test_each_place_waits_for_its_puzzle` and `test_a_heathen_who_dislikes_water_never_swims`. |
| 5 | Never the food bin or granary, never the Mausoleum | **was there** | Harvests are carried to the camp, never to area 5: :922. The meal has no payoff 0x57: `look_meal` :950. Heathens bury at the mud hut (`native/vvfp_heathen_mausoleum`). No look walks to the Mausoleum. |
| 6 | "Looking at X"; "Waiting" only when truly waiting | **built** | "Waiting at the love shack" is now "Looking at the love shack": :667. The only "Waiting" label left is "Waiting for the healer", where the patient really waits. Test: `OwnerRules1204.test_no_look_says_waiting_but_the_real_waits`. |
| 7 | Babies (twins and triplets by Medicine); max population; aging, death and replacement; the Shrine | **was there** | The game's litter by Medicine is kept: `heathen_tribe.inc` :411. The tribe size is `tribe_max`, set in the Settings window. Aging, death and replacement, and the Shrine (`vvfp_heathen_mausoleum.c`), were built in v1.35.101. |
| 7b | More babies when the tribe is low | **built** | `low_tribe_halves()` `heathen_tribe.inc` :532 raises the chance x2 at half the size or less, and x1.5 at three quarters or less: :572. It raises the chance only and never forces a birth. Tests: `TopUpAndSmallTribes`, and `Embraces.test_the_roll_boundaries...` (4,000 x t). |
| 8 | Repair Saves OFFERS 5-10 Heathens when the tribe is 20 or more below its size | **built** | `src/vv5_heathen_top_up.py`. The row in Repair Saves & Logs starts unticked, with a 5-10 spinbox (`src/vv_fun_patcher_gui.py`). It writes the outside file "Heathen Top-up - Save S.dat", never the save. The DLL reads the file once, deletes it, and adds the Heathens as arrivals: `keep_topup()` `heathen_tribe.inc` :598, `arrive_group()` `vvfp_heathen_aging.c` :1456. Tests: `tests/test_vv5_heathen_expansion_1204.py` `TopUp`, and `test_vv5_heathen_evolution.py` `TopUpAndSmallTribes`. |
| 9 | Age at the same rate as believers | **was there** (now stated and tested) | The age credit 0x46FE90 computes one amount before its faction test at 0x470077. Heathen Aging credits that same amount to aging Heathens (`vvfp_heathen_aging.c` :27). Age and Nursing Timer Speed's splice at 0x46FFA3 is before the test (`vvfp_age_speed.c` :20). Time Warp asks `VvfpHeathenAgingAges` (`vv5_task9_origins.c` :2643). The description now says so. Tests: `SameAgingRate`, plus `test_vv5_time_warp_ages_heathens.py`. |
| 10 | Prefer the highest skill; practice like villagers | **built** | See rule 3. Practice raises the skill by the believers' rule (`plan_practice`, the believers' 0x46B270 check). |
| 11 | Masks on the Shrine portraits | **not built** (see below) | |
| 12 | Sounds and particles | **built** (was: some, such as the stream's splash) | The lab now has the believers' full research branch: sound 1 at full volume or 0x69 at half, and the sparkle effects (7,-10,-20), (5,-40,-20) and (7,-30,-30), from 0x45A890. The meal and the healing stop their sounds as the believers' scripts do. The swim step's own splash runs 1 time in 10. Everything goes through the game's own sound step (type 0x1B) and effect step (type 0x16), so the runner's distance rule applies. Tests: `OwnerRules1204.test_the_lab_plays_the_believers_sounds_and_effects` and `SoundsAndParticles`. |
| 13 | Roughly equal jobs, the Chief and the Masters aside | **built** | `choose_job()` in `vvfp_heathen_life.c` weighs each open job by how far it is under its fair share of the tribe's ordinary adults (`job_holder()`: living, adult, not an elder, no puzzle role, not a Chief or Master for show). The highest skill still counts (x3), as does the current job (x2). Over-share jobs are weighted down, never closed, so it is a likelihood. A job is open only where its place is restored (`job_open()`: Farming needs the Fence, the Hydroponic Farm or The Lake; Research needs the Knowing Totem and a drawn lab). The Chief and the Masters (roles 13-16, and the show roles that `held_role()` in `vvfp_heathen_aging.c` reports with the new `HE_LIFE_HELD` flag) are never counted or moved. Tests: `EvenJobs.test_a_tribe_of_farmers_spreads_over_every_job_and_a_master_keeps_his_skill` and `EvenJobs.test_without_the_lab_research_is_no_job`. |
| 14 | Practice really gains skill | **built** | Practice already raised the skill by the believers' rule (pass on rand(100) <= skill + 33, 66 for a Learning liker, 16 for a disliker; gain (70 - s) / 18, at least 7 from 0, halved or doubled). Missing was the village's Learning tech (tech 2, 0x51D5D4), which the believers' check 0x46B270 adds at 0x46B2BE..0x46B2D9: +15 at level 2, +30 at level 3. `practise()` now adds it the same way. No other tech is used by any skill's case (jump table 0x46BCD8). Only the Heathen's own skill float changes: no trophies (the adder 0x475730 is never called), food or tech points. Tests: `Skills.test_the_villages_learning_tech_raises_a_heathens_practice_as_a_believers` and `Skills.test_practice_changes_only_the_heathens_own_skill`. |
| 15 | Puzzle Heathens stay vanilla: their puzzles and their curing | **built** | The stock life tick's Heathen skip clears every Heathen's sick byte on every pass (0x472CC0..0x472CD2). Heathen Life now keeps the byte, sends a Heathen healer or allows the self-cure only for an ordinary Heathen (roles 0..11): `life_unit()` and `VvfpHeathenLifeUnit` in `vvfp_heathen_life.c`. A puzzle Heathen (roles 12..17, including the Heathen Doctor of The Sick Heathen, project 1) gets the stock skip. Practice and the even share of jobs were already limited to ordinary Heathens (`ordinary()`). Tests: `PuzzleHeathensVanilla.test_a_puzzle_heathens_sickness_is_left_to_the_stock_skip_and_no_healer_comes` and `PuzzleHeathensVanilla.test_puzzle_heathens_never_practise_hold_a_job_or_move_a_puzzle`. |

### Rule 11: why the Shrine masks are not built here

The Mausoleum screen draws each portrait at 0x43F735..0x43F93B, in three steps:
1. The body is drawn with 0x451D00 / 0x451CA0 on sprite manager 0x5258B8, set 0x30.
2. The head is drawn with `0x451DA0(out, 5, flag, head row [entry+0x20], scale, &offsets, 0)` and then
   `0x409CA0(...)` at 0x43F910, frame `flag + 5`.
3. The name is drawn last (0x409BA0).

The world draws a Heathen's mask with a different routine: 0x44F4E0 / 0x44F5E0 on a different manager, 0x521078.
Its head-sheet row is 0x1E + kind, and its frame counter advances at record +0x1CF8 (0x4729D1..0x472A4B).

So a portrait mask would be a new draw that the game never makes. Its art row, frame and offsets on the portrait
can only be confirmed by looking at the screen. This repo has been here before:
`tests/test_vv5_heathen_mask_render.py` records an overlay that "shipped in three releases and rendered no village
mask in any of them".

The roster entry has no free byte that is known to be safe:
- +0x38..0x57 is the epitaph text.
- +0x58 is its terminator.

The mask kind would therefore go in an outside file kept by `VVFP Heathen Mausoleum.dll`, written at the burial
(0x473FA9).

Per the brief ("if a rule can't be built safely, don't guess"), this is left for a follow-up that can check the
screen. The same goes for the owner's later answers on masks, which all depend on that draw:
- the separate villagers' Mausoleum mask row, off by default;
- the Repair Saves & Logs add/remove mask checkboxes;
- the mask settings in the logs.

## Found along the way

The row's setting files were not owned by the patcher, so a re-patch without the row left them in the game folder.
The files are:
- `VVFP Heathen Tribe Births.txt`
- `VVFP Heathen Arrivals.txt`
- `VVFP Heathen Options.txt`

They are now in `_patcher_owned_companion_keys` (`src/vv_fun_patcher.py`). Test:
`BuildAndUnpatch.test_a_re_patch_without_the_row_is_a_build_that_never_had_it`.

## Questions for the owner

1. Elders with a role still retire to the camp (the 11-26 rule). Should they also follow 75/25?
2. Quiet and Lively are set to 15% and 35% time out. Normal is 25%.
3. Swimming and fishing need The Lake solved. The believers' own chooser only needs The Lake started
   (progress > 0).
4. The lab now needs the Knowing Totem down, as it does for the believers' work.
5. Top-up arrivals use the usual "Arrived at the Heathen camp" records.
6. Shrine masks: a follow-up with a live look at the screen (see rule 11).

## Follow-up: deaths, food, cures, the hospital, the believers' spots (branch feat/heathen-followup-1204)

### The owner's words (verbatim)

> sick heathens can go to the hospital to rest or the camp.

> heathens can go to typical spots to practice their skills.

> nonprotected heathens can die from events, starvation, disease like normal villagers.

> let's say that the heathens "have" the same amount of food in their village as the believers. so if the
> believers starve so do the heathens.

(confirmed: "yes")

> and the heathen population can recover from just the masters and the chief.

> oh and believers cure sickness from heathens before speaking to them

> manual drop only for curing sick heathens

> oh and heathen parents can embrace heathens and conceive children

> including the heathen mommy

> Chief anf protected heathens can only die of Old age.

> That includes the puzzle sick heathen

> Puzzle heathens can't get disease besides the sick heathen puzzle. And they cant starve

The owner's answers to the questions: the Mommy "After her puzzle"; replacements of starved or diseased Heathens
"Only after food is back"; Heathen doctors and the self-cure "Keep them"; show roles "Protected". Decided by the
coordinator: low food hurts ordinary Heathens exactly as believers; "the drop cure matches stock. A drop cures
only the sick colors that stock cures for believers; nothing extra"; the catch-all below is a real bug fix.

### Rule by rule

| # | Rule | Status | Evidence |
|---|------|--------|----------|
| F1 | The tribe recovers from only the Chief and the Masters | **built** | Arrivals refill such a tribe; once their puzzles are solved the Chief and a Master pair and conceive (`RecoveryFromTheChiefAndMasters` in `tests/test_vv5_heathen_evolution.py`). |
| F2 | Heathen parents embrace and conceive, the Mommy included | **built** | `mommy_waits()` in `vvfp_heathen_aging.c`: the Mommy stays vanilla until her puzzle (17) is solved, then pairs, embraces and conceives; her puzzle infant is never replaced. |
| F3 | Unprotected Heathens die of disease and starvation; the camp has the village's food | **built** | `life_unit()` in `vvfp_heathen_life.c` runs the believers' low-food (0x472D66), no-food (0x472DFB) and disease (0x472EA0) rules for an ordinary Heathen, reading the store 0x51D34C and never changing it; recovery needs food (0x472EE2). At 0 health the bridge answers `HE_LIFE_DIES` (+ `HE_LIFE_STARVED`); Heathen Aging's `gone()` makes the death, grave and records. Replacements wait while food is 0 (`OWED_DISEASE`, `OWED_STARVED`); the Arrived record says "Replaced a Heathen who died of disease" / "... of starvation". |
| F4 | The Chief, the Masters (real or for show) and puzzle Heathens die only of old age | **built** | Protected Heathens never starve, never die of disease, and keep the 21-health floor; puzzle Heathens (12..17) keep the stock skip, so no new sickness reaches them and the Sick Heathen puzzle is the game's own. Tests: `Deaths`, `PuzzleHeathensVanilla`. |
| F5 | Believers cure a sick Heathen before talking, on a manual drop only | **built** | New splice at the drop handler's role test 0x443D1A: an ordinary, living, sick, blue Heathen goes to the believers' own drop cure 0x443DB6; the Heathen Doctor (12) and everyone else as stock (Fog Listening's 0x443D4D untouched). The healer's patient finder 0x470B40 still takes believers only. Test: `DropCure`. |
| F6 | Sick Heathens rest at the hospital or the camp | **built** | The believers' sick rest 0x45C3A0 goes to the hospital (area 0x25) once the Pain Totem (11) is solved (0x45C3CE). A sick ordinary Heathen rests there on half of the sick looks while it is open and no believer is in it; else at the camp. Labels "Going to the hospital, sick", "Recovering at the hospital". Test: `HospitalRest`. |
| F7 | Practice at the believers' usual spots | **built** (Healing, Building) / **camp** (Parenting) | Healing: "Studying medicine" (behaviour 0x65, 0x4552A0), started by the healer job when nobody is sick once the Pain Totem is solved (0x46CD24); walks between areas 0x24 and 0x25 without its herbs. Building: "Doing exercise" (behaviour 0x4E, 0x456E50, the adult chooser 0x46A839), its laps 0x82, 0x27, 0x73, 0x83, 0x45, 0x73 without the rock. Parenting stays at the camp: the believers practice it at the nursery (adults never go there) and by a story told to a child the player drops (0x443F18, behaviour 0x3B), never on their own. No route touches area 5 (the food bin / granary) or the Mausoleum (0x38, 0x7B). Test: `BelieversSpots`. |
| F8 | A Heathen at 0 health by any other path is a death | **built** (bug fix) | `catch_dead()` in `vvfp_heathen_aging.c`: an ordinary Heathen seen alive and now at 0 health is recorded and replaced as a death once. Test: `DeathByAnotherPath`. |
