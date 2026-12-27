/* VVFP Heathen Life -- New Believers: the Heathens' own camp life (workstream W-B of "Heathen Tribe Expansion and
   Evolution", docs/heathen-tribe-expansion-design.md sections 7, 8 and 10, with the owner's decisions of 2026-11-26
   in docs/heathen-tribe-expansion-decisions.md, which override the design).  It runs only with the row's flag file
   "VVFP Heathen Tribe Evolution.txt" (native/shared/heathen_evo.h HE_FLAG_ROW) beside it; without it nothing is
   installed and the export answers 0 (the stock rule).

   THE STOCK GAME (every address read from the stock executable with capstone).
     The life tick 0x472C90 skips a Heathen at 0x472CB7: it copies the age into the processed age and clears the
     sick byte +0x1C48, so a Heathen never eats, falls sick, loses or regains health or practises.  The believers'
     next-action picker 0x46F070 sends a Heathen (`cmp byte [edx+0x1CEC], bl; je` at 0x46F0BA) to the Heathen AI
     0x46E9E0: camp life by role, never a harvest, a facility, a skill check or a cure.  The believers' healers never
     look at a Heathen (the sick finder 0x470B50: `cmp byte [esi+0x1CEC], 0; jne` at 0x470B7F).

   WHAT THIS DOES.

   1. THE LIFE UNIT (the bridge export VvfpHeathenLifeUnit, called by "VVFP Heathen Aging.dll" from its life-tick
      splice 0x472CB7 once a unit for every aging Heathen, and every pass with HE_LIFE_IDLE to ask about the sick
      byte; heathen_evo.h section 3).  Only with HE_LIFE_ROW in the flags, for a living Heathen, and never for a
      puzzle Heathen (roles 12..17) before their puzzle is solved: their health is the stock game's.  In order, as the
      believers' half of the unit (0x472EA0..0x472FC1), every chance drawn from this companion's own xorshift
      (native/shared/slider_scale.h's rule: the game's rand is never drawn more or less often):
        sickness damage   (0x472EA0..0x472ED1) on a roll of 60 or less in 100, when health is over 20 or a second
                          roll is 30 or less: -1 health.  A protected Heathen (one Heathen Aging holds:
                          held()) never goes below the floor (decision 8: 21, the options file's sick_floor; the
                          game's "low health" line is 20) and never dies of it; an ordinary one can, and starves as
                          believers do (DEATHS AND THE FOOD, at life_unit);
        recovery          (0x472F44..0x472F77) a Heathen who is not sick gains 1 health (an elder, 0x46F790, only on
                          a roll under 20 in 100), at most 100 -- an ordinary Heathen only while the village has
                          food, as believers.  The hospital and Medicine part of that gate is not applied;
        getting sick      the believers' onset 0x465F50, rule for rule: on the easiest difficulty (game +0x17D54 = 0,
                          0x472F81 and 0x465F58) half the units never roll; Medicine 1 rand(1440) <= 3, Medicine 2
                          rand(2460) <= 3, Medicine 3 rand(5400) <= 2; then an elder (age >= 160 x Medicine + 840,
                          0x46F790) rand(1000) <= 14.  Only an ordinary Heathen (role 0..11): the puzzle Heathens
                          (12..17) keep their stock life, so no puzzle is changed.  A new sickness stops what they do
                          (0x473440) and starts the sick look below, as a believer's starts behaviour 0x20;
        being healed      (decision 8) an ordinary adult Heathen with Healing skill (role 0..11, never the puzzle
                          Heathen Doctor, role 12; not sick, not expecting, not held) is the camp's doctor: the one
                          with the best Healing goes to the patient (the believers' healer walk, 0x46CD86..0x46CDA1:
                          the patient's spot +10 down, distance 150) with the believers' healing look (0x45D060: its
                          animation 0x11, waits and gestures) while the patient waits (0x45CFD0's pose; labels in
                          section 4).  At the patient's next unit the doctor's skill check decides, by the believers'
                          own rule (0x46B270, below): pass, the sickness ends (as 0x468CCB / 0x46E1FB end it); fail,
                          another doctor or another try later.  People Cured (0x51D368, which 0x468D4D and 0x46E202
                          bump) is never written: Heathen cures never count.  With no Heathen able to heal they get
                          well on their own, 1 in 240 a unit (about once a day of game time);
        practice          (decision 17's skills; design section 10) the skill of the show action just done (below),
                          or on 1 unit in 20 the skill of the Heathen's role (1, 11 Farming; 2, 10 Research; 6-9
                          Building; 5 Parenting; 4 Healing; 0, 3 their best), for an ordinary adult Heathen who is
                          not sick.  The believers' skill check 0x46B270 rule for rule: it passes on rand(100) <=
                          skill + 33 (66 liking Learning, 16 disliking it; preference 0x27 in +0x1F5C / +0x1F68);
                          the gain (70 - skill) / 18, at least 7 from 0, halved for a disliker and doubled for a
                          liker, and when that is 0, 1 on rand(100) <= 50 and rand(100) >= skill; nothing at 100; a
                          failure at exactly 0 gives 4 (0x469D90 / 0x49893C).  The village's Learning tech adds to the
                          roll as it does for believers (0x46B2BE..0x46B2D9: level 2 +15, level 3 +30; the owner,
                          2026-12-04: "when heathens practice skills they should actually gain skills").  Written
                          straight into the Heathen's own skill float, clamped to 0..100: never the adder 0x475730
                          (mastery trophies) or the check itself (messages, the activity stop), so nothing reaches
                          the village.  Devotion is practised at the statue and at the mud hut (below).
                          In a catch-up the unit also gives the believers' 4 job turns (THE CATCH-UP JOB TURNS, at
                          life_unit), each a practice of the Heathen's job or training skill by the believers'
                          job chooser's own odds.
      It answers HE_LIFE_KEEP_SICK while the Heathen is sick (Heathen Aging then keeps the byte the stock skip would
      clear) and HE_LIFE_HANDLED.

   2. SHOW ACTIONS (the run-time splice at 0x46F0BA).  When an ordinary Heathen (role 0..11) runs out of things to
      do, and it is not raining (0x477040: weather 2, 3 or 5): a sick Heathen always takes the sick look (walk to the
      encampment, walk area 0x39, at the sick pace 40, and the believers' sick pose: gesture rand(40) + 15 of
      animation 9, as 0x45C3A0 does); an adult who is not expecting, on show_percent of the picks (the options file;
      25 when unset), takes one show action from those open to it; everything else goes to the stock Heathen AI as
      before.  A show action is the game's own step adders only -- walk to an area 0x4744C0, walk to a point
      0x4745A0, gesture 0x474450, wait 0x4747E0, carry 0x474D80, drop 0x474DE0, animation 0x475160, then the
      queue's start 0x473590 -- the steps the believers' own scripts use, with their skill-check step (type 0x0A)
      and their payoff step (type 0x14, the work dispatcher 0x46CE60) left out, so no source, store, building,
      tech point or skill of the believers is touched by it:
        harvests (decision 9), each only once the puzzle that opens it to the believers is solved, carried to the
        encampment (area 0x39), never the granary (area 5):
          noni   the Fence (project 2: the noni bush handler 0x47A4B6 refuses before it), area 0x1A, the
                 believers' look (0x457910: gestures of animation 0xF, carry 0);
          crops  the Hydroponic Farm (project 5: the field's handler 0x47A525), the farm plots (area 0x52, the
                 believers' 0x457C80), carry 0 -- this is also the farm plots' visit;
          fish   The Lake (project 10: the dispatcher 0x46C600), area 0x69, the believers' 0x463B20, carry 0x38;
        facilities (decision 10), a walk, two gestures and a wait, then back to the encampment:
          the spa         the pools, area 0x7C (0x45C000's walk; its payoff step 0x16, the soak, left out);
          the statue      the Believer Idol, once carved (project 14), area 0x45 (where the believers show a baby
                          "the statue", 0x462430); Devotion practised; while carved to stage 1 or 2 (+8 of the
                          statue 0x51D950), one visit in two they only look at it (section 5);
          the science lab area 0x0E (0x45A890's walk); Research practised;
          the Love Shack  once built (project 23), its walk area (+0x14, 0x11), waiting at its door: no
                          embrace step (0x474CE0) and no conception; only at the couples' ages (18 to 49: the
                          partner search 0x470A53 / 0x470A8F, the embrace 0x468A00);
          the Clothing Hut once built (project 22), its walk area (+0x14, 0x10), looking at the clothes: no
                          clothes (work event 90 is never queued);
          a building's area is used only while the map has cells for it (read from the live map 0x718EE8, the
          area field the walk picker 0x477B90 reads: cell >> 4 & 0x7FF), so a walk never aims at a spot the game
          has not drawn;
        a meal, at the encampment: the believers' eating look (0x457D30: animation 0x6F, gestures) and its payoff
        0x57's health point by the game's own routine (THE MEAL: never any food: the owner, 2026-12-12, "Heathen
        meals = 0 food"), often shared with one or two Heathens at the camp (SHARED MEALS);
        devotion at the mud hut: the believers' praising pose (gesture 0x1E of animation 0x10, as 0x4598A0's) on the walkable ground
        in front of the hovel (2176..2271 x 1576..1599, the Memorial Actions at the Heathen Hovel row's points);
        Devotion practised.
      AGE RULES (the owner, 2026-11-26: Heathens do only what believers of their age do).  Every action above is an
      adult's (14 or older: the picker's child test 0x46F117 sends a believer child to the children's routine
      0x46E3F0, an adult to the dispatcher, chooser and player's job, which test no age: elders do all of it), the
      Love Shack's the couples' ages.  A Heathen CHILD gets only the nursery play believer children get and Heathen
      children do not (0x46E447 skips them): walk area 0x22 ("Going to play in the nursery"), while someone is
      teaching at the nursery school (0x43A810, as 0x46E433 asks).  No adult visits the nursery.

   3. PEOPLE CURED (decision 8: a Heathen's cure never counts, a believer healer's included).  The drag-a-healer
      cure's +1 (0x468D4D) is skipped when its patient was a Heathen as the cure began (noted at 0x468C3C), the
      Village Statistics row's own guard; when that row is applied its detours are already there and are left alone
      (see SITE_CURE_BEGIN below).
      The record's behaviour id +0x1D10 is the Heathens' own camp wander 0x9C.  The stock Heathens' noni eating
      (behaviour 0x97, role 1) is vanilla and left alone.

   4. THE DETAILS TEXT (the owner, 2026-12-04: "heathens doig jobs should preferably have the same labels as
      villagers doing the jobs.").  A show action's Details text (+0x1D14, the text the Details screen and the hover
      line show) is the believers' own stock text for the same action, by its id in the game's text table (THE LABELS
      below: every id and the address where the believers' script writes it), so the game itself shows it in the
      player's language.  The game's own text step (type 6, 0x474270) right after the walk repeats it; only the walk
      back says "Going back to the camp", and a look at the love shack and at the unfinished statue (and, with
      Guardians of Isola Rewrite, the walk to the mud hut) keep their own words (the believers have none), in the
      player's language through "VVFP Translations.dll"
      (native/shared/vvfp_translate.h; rows "vvfp.heathen_life/...label.*" of data/translations/patcher_strings.json),
      at most 37 characters in English -- the longest Details text the stock game writes itself.  Role practice (1
      unit in 20) has no action of its own, so it shows no text.

   5. THE HEATHENS ACT LIKE BELIEVERS (the owner, 2026-11-27: "talk to each other and do practically almost every
      action believers do. they are humans too!", look-only; 2026-11-28: "the villagers should be able to take
      primary control of the village after puzzles get completed. heathens shouldn't all en-masse do a single
      action or stay in the encampment all the time. just occasional walking and doing stuff per heathen").
        More looks, each the believers' own steps for it (walk, poses 0x4749C0 / 0x474970 / 0x474B00 / 0x474BA0 /
        0x474C40 / 0x474AB0, gestures, sounds 0x475160 and their stop 0x4751D0, effects 0x474F50) with this
        companion's numbers and never a skill-check or payoff step: the science lab with the believers' research
        poses (0x45A890), the Believer Idol with their honoring (0x45CB70); the adult chooser's leisure 0x46A3C0 --
        cooling feet in the stream (0x459110), washing in it (0x455B50), relaxing (0x459790), watching the clouds
        (0x462C00), the lake once The Lake is solved (0x457E00), the waterfall (0x45C960), dancing (0x4575D0),
        bathing (0x455CA0); a chat (0x4598A0's partner pose and talk) with an idle Heathen at the encampment, a
        story to a Heathen child, a look-only embrace -- only ever between Heathens (ONLY HEATHENS TOGETHER; the
        label names the partner, social_label), and neither's Faith or anything else changes; building practice
        (BUILDING PRACTICE); the totems' own actions once a totem is down (THE TOTEMS' OWN ACTIONS GO ON); the hot
        springs (THE HOT SPRINGS); a child's find (0x45BAB0 / 0x45BBF0's pick-up): a mushroom (0x80,
        rare 0x81, golden 0x82) or a collectible (science items 0x50..0x67, relics 0x68..0x7F) carried from where
        the believer children look (areas 0x4C, 0x51) to the encampment and set down there -- only its carry id:
        nothing is taken off the map, counted or made (the drop handler 0x4146B0 counts only at the granary, the
        lab's area 0x0D or area 0x36, never the encampment; a find cut short is taken away by a plain write of
        +0x1D0C, never the drop step).
        THE PACE (the owner, 2026-12-04: "75% of the time is spent at their camp, 25% they are out doing
        things", "even once the totems are torn down and puzzles solved", "they can spend long times at places").
        Each Heathen's own time out is measured on the real clock (THE TIME OUT below): while under out_percent()
        (Quiet 15, Normal 25, Lively 35, or the options file's out_percent) a pick goes out, else stays at the
        camp.  A look out lasts as long as the believers' script for it (THE BELIEVERS' DURATIONS).  away_cap() (the share out plus ten
        points of the tribe) and same_cap() only stop a chance bunching.  A Heathen goes to a place whether or not believers are there (THE SHARED
        SPOTS).  The options file's busyness, out_percent,
        away_max, same_action_max and outing_cooldown (0: none) set these.
        THE WATER (the believers' own scripts, look-only): swimming in the lake (behaviour 1, 0x45BF80: area 0x69
        or 0x6A, the swim step type 8, 0x4746D0, its splash 1 in 10) once The Lake (10) is solved; soaking in the
        hot springs (behaviour 2, 0x45C000 without its payoff 0x474EF0(0x16)) once the Rainbow Totem (12) is down;
        the waterfall's dive (type 0x0D, 0x474890, a frame of 0x4B82EC) and swim (0x45C960); each only for a
        Heathen without the believers' matching dislikes (0x25 water; 0x11 swimming; 0x10 the waterfall).
        GATES (rule "a place is used only once the villagers have restored it"): noni the Fence (2), crops the
        Hydroponic Farm (5), fishing and swimming The Lake (10), the lab the Knowing Totem (4, as the dispatcher
        0x46C75E), the pools the Rainbow Totem (12, as the chooser 0x46AA5C), the Idol carved (14), huts built.
        SOUNDS AND EFFECTS (the owner, 2026-12-04: "heathens can play sounds associated with their actions too",
        "and particles"): the believers' own sound steps (type 0x1B, 0x475160, with the volume their script
        passes) and effect steps (type 0x16, 0x474F50: splashes, sparkles), so the step runner plays them by its
        own distance rule, as loud as a believer's at the same spot.
        HIGHEST SKILL (the owner, 2026-12-04: "heathens prefer to do their highest skill"): best_skill() is the
        game's 0x4755C0 (a tie to the earlier skill); out of camp, 86 picks in 100 (d100 <= 85) choose among the
        open looks that practise it (Farming: the harvests; Research: the lab; Devotion: the Idol, the mud hut;
        Parenting, Healing, Building: the camp practice), the rest any open look.
        TRAINING (the owner, 2026-11-27: "the untrained heathens should be allowed to choose a skill and practice
        it and eventually master them (same rate as believers, always evenly-distributed)").  An ordinary adult
        Heathen with every skill below 20 (the Details screen's "Untrained", 0x41C680) chooses the unmastered skill
        the fewest Heathens are training (ties at random), practises it on half their show actions (Research at
        the lab, Farming at the farm plots, Devotion at the mud hut, else at the encampment with the believers'
        work look) by the believers' own check (section 1), and on mastering it (100) chooses the next.  The
        choices are kept per save slot by identity in "...\Save <S>\Data\Heathen Training\Heathen Training - Save
        <S>.dat" (native/shared/sidecar_io.h; the slot from the game's save manager, game_save_slot.h).
        MASKS.  A chase (orange) or a fright (red) is the game's own encounter 0x46E2E0, started by nearness
        (0x471C50, 0x471F70) whatever a Heathen is doing: nothing here stops it, and a Heathen chasing (behaviour
        0x14) or a believer running (0x15, 0x16) is never stopped for a sick look, a doctor's visit or a chat.
        Once The Last Heathen (25) is solved, every orange or red Heathen behaves as a blue one, its mask still worn
        (MASKS AFTER THE LAST HEATHEN, below): no chase or fright, the blue rain shelter, bath and drop.

   6. THE TRIBE TOGETHER (the owner, 2026-12-12): retired elders tell stories at the camp to children and adults, and
      the Chief now and then gathers the tribe at the camp for a dance, a story (told by the eldest retired elder when
      there is one) or a meal -- look-only, Heathens only, the puzzle Chief never (section 6 below).  Each gathering
      and each elder's story is one compact record in the Births and Conceptions log (THE TRIBE'S LOG, section 6).

   7. FAMILIES (the owner, 2026-12-12): an adult sometimes calls their partner and children together at the camp
      (FAMILY TIME), and a child sometimes goes along with a parent to a job's place, watches and slowly learns that
      skill (CHILDREN LEARN FROM ADULTS) -- look-only but for the child's own skill, Heathens only, logged (section 7
      below).

   8. MOURNING AND RESTING PLACES (the owner, 2026-12-12): a dead Heathen's partner, children and parents (adults)
      each mourn them once at the Shrine to the Ancestors over the next game day; any adult now and then relaxes at
      the camp, alone or with family ("Anyone, now and then") -- look-only, Heathens only, logged (section 8 below).

   LOGGED ELSEWHERE.  Apart from THE TRIBE'S LOG (families', mourning and resting records included), nothing here
   writes a log: a Heathen's skills, health and sickness go in the Cause of Death companion's "Daily changes"
   record, as a believer's do (native/vvfp_cause_of_death/cod_daily.inc).
   Nothing depends on a Heathen's sex.

   SAFETY.  Eight splices (0x46F0BA, 8 bytes; the carry setter's two listener calls 0x466434 and 0x466464, 5 each,
   so a pretend find never reaches a pick-up or release listener; the drop cure's 0x443D1A, 9 (THE DROP CURE, by
   SITE_DROP); the meeting's mask test 0x46E32C, 10, and the rain's 0x46EA31, 8 (MASKS AFTER THE LAST HEATHEN);
   0x468C3C, 8; 0x468D4D, 7 -- the last two only when
   the Statistics row's are not there), stock bytes checked first, all or none (native/shared/install_sites.h).  Every step
   of ours runs under structured exception handling; a fault leaves the stock behaviour.  No debug output; the only
   file written is section 5's training file, and the only text shown is the Details text of section 4. */
#include <windows.h>
#include <shlobj.h>
#include <string.h>
#include "../shared/install_sites.h"
#include "../shared/patcher_files.h"
#include "../shared/sidecar_io.h"
#include "../shared/save_data_path.h"
#include "../shared/game_save_slot.h"
#include "../shared/vv5_villager_table.h"
#include "../shared/custom_titles.h"
#include "../shared/heathen_evo.h"
#include "../shared/vvfp_translate.h"
#include "../shared/reachable_goal.h"
#include "../shared/heathen_word.h"     /* vv5_guardians_of_isola: the rewrite's words in the running game */

#define HL_GAME 5

/* The villager record (vv5). */
#define R_STRIDE 0x2F44u
#define R_AGE 0x1B8Cu
#define R_SEX 0x1B90u            /* 1 a woman (the partner search 0x470A10 tests it) */
#define R_NAME 0x1B9Cu
#define R_NAME_CAP 0x19u
#define R_HEAD 0x1BB8u           /* a parent is known by name, head and body (Heathen Aging's kin()) */
#define R_BODY 0x1BBCu
#define R_FATHER_NAME 0x1BC0u
#define R_MOTHER_NAME 0x1BD9u
#define R_FATHER_HEAD 0x1BF4u
#define R_FATHER_BODY 0x1BF8u
#define R_MOTHER_HEAD 0x1BFCu
#define R_MOTHER_BODY 0x1C00u
#define R_HEALTH 0x1C40u
#define R_SICK 0x1C48u
#define R_PREGNANT 0x1C4Cu
#define R_SKILLS 0x1C5Cu         /* six floats: 0 Farming 1 Parenting 2 Healing 3 Research 4 Building 5 Devotion */
#define R_PRESENT 0x1CD4u
#define R_HELD 0x1CD6u           /* the picker 0x46F070 returns at once while it is set */
#define R_LOOKALIKE 0x1CE1u
#define R_FACTION 0x1CECu
#define R_ROLE 0x1CFCu
#define R_BEHAVIOUR 0x1D10u
#define R_DOING 0x1D14u          /* the Details text, 0x27 bytes (0x47D7C0's count) */
#define R_DOING_CAP 0x27u
#define R_CARRY 0x1D0Cu          /* the carried item, -1 none (0x466420) */
#define R_LIKES 0x1F5Cu
#define R_DISLIKES 0x1F68u
#define R_PREF_SLOTS 3u

#define SKILL_FARMING 0
#define SKILL_PARENTING 1
#define SKILL_HEALING 2
#define SKILL_RESEARCH 3
#define SKILL_BUILDING 4
#define SKILL_DEVOTION 5
#define PREF_LEARNING 0x27
#define ADULT 280                /* 14 years: the Heathen AI's child test 0x46EA5E */
#define ORDINARY_LAST 11         /* roles 12..17 are the puzzle Heathens */
#define ROLE_CHILDREN_TOTEM 18   /* an ordinary Heathen's role while the Children's Totem stands (0x46A0A1) */
#define CURE_UNITS 1             /* the doctor's visit is judged at the patient's next unit */
#define SELF_CURE 240            /* no Heathen able to heal: 1 in 240 a unit */
#define PRACTICE_ROLL 20         /* role practice on 1 unit in 20 */
#define SHOW_PERCENT_OWN 25      /* show_percent unset (0) */

/* The game. */
#define G_GAME 0x425950u               /* cdecl: the village object */
#define G_DIFFICULTY 0x17D54u          /* +: 0 the easiest */
#define G_SPEED 0x17D7Cu               /* +: the game speed, PAUSED_SPEED and up while paused */
#define PAUSED_SPEED 999               /* the pause adds 999 to the speed (0x41B562..0x41B57E), the unpause takes
                                          it off (0x443412..0x44344C); the time routine 0x425E30 freezes the clock
                                          from it (0x425E38) but still calls the life tick 0x472C90 (0x4260EB) */
#define G_MEDICINE 0x51D5D0u           /* the tech levels 0x51D5CC, Medicine [1] */
#define G_FOOD 0x51D34Cu               /* the village's food store (the island's food) */
#define G_FOOD_ADD 0x41EB40u           /* thiscall on G_FOOD, (delta); ret 4: a negative delta only takes it off,
                                          never below 0 (0x41EBA7..0x41EBB5); a positive one would count harvests */
#define G_HEALTH_ADD 0x4758F0u         /* thiscall on the record's +0x1C34, (n, cause); ret 8: health +0x1C40 += n,
                                          at most 100, the cause +0x1C44 set to -1 (0x47591B) */
#define R_HEALTH_OBJ 0x1C34u
#define G_LEARNING 0x51D5D4u           /* Learning [2]: the skill check's +15 at level 2, +30 at 3 (0x46B2BE..0x46B2D9) */
#define G_WEATHER 0x718EA0u            /* 2, 3, 5 rain (0x477040) */
#define G_MAP 0x718EE8u                /* 320 x 320 cells; walk area = cell >> 4 & 0x7FF (0x477C30) */
#define G_MAP_CELLS 102400u
#define G_AREA_BOXES 0x87              /* the walk picker's per-area boxes (0x4775B4: 135 of them) */
#define G_PUZZLE_PROGRESS 0x51E008u    /* +p*8 */
#define G_PUZZLE_NEEDED 0x51DF30u      /* +p*4 */
#define G_SITES 0x4CBDC0u              /* the building sites: object pointers (0x463C41) */
#define SITE_PROJECT 0x08u             /* the building's project (its constructor's 0x43ABB0 id) */
#define SITE_AREA 0x14u                /* its walk area: the vtable's +0x60 answer (0x463C4A) */
#define G_TEXTS 0x450D40u              /* cdecl: the string table */
#define G_TEXT 0x4506D0u               /* thiscall on it: (id) -> char *; ret 4 */
#define G_STOP 0x473440u               /* thiscall on the record */
#define G_START 0x473590u              /* thiscall on the record: start the queue */
#define G_WALK_AREA 0x4744C0u          /* (area, distance, 0); ret 0xC */
#define G_WALK_POINT 0x4745A0u         /* (x, y, distance, 0); ret 0x10 */
#define G_GESTURE 0x474450u            /* (count, animation); ret 8 */
#define G_GESTURE4 0x474370u           /* type 3 with two more fields, (count, animation, a, b); ret 0x10 (0x4598A0's
                                          talk, 0x4572E0's listening) */
#define G_HOP 0x474910u                /* type 0x0E, (n): animation 0xC for n x 6 (-1: the record's +0x1C58);
                                          skipped for a villager with preference 0x30 (0x4737F5 -> 0x465A50) */
#define G_WAIT 0x4747E0u               /* (seconds); ret 4 */
#define G_CARRY 0x474D80u              /* (item); ret 4 */
#define G_DROP 0x474DE0u               /* ret */
#define G_ANIM2D 0x475350u             /* type 0x2D, (count, animation, flag byte, float); ret 0x10 (0x45A98E) */
#define G_ANIM 0x475160u               /* type 0x1B, (sound, float volume, 2); ret 0xC: a sound */
#define G_POSITION 0x466350u           /* (int out[2]) -> out; ret 4 */
/* More of the game's step adders (section 5), each (n) ret 4 unless noted; each step only sets a pose of the
   villager's animator (+0x1C78, 0x4510E0) when the queue's start 0x473590 reaches it, or plays or stops a sound or
   shows an effect from the step runner 0x473B30 -- never a store, a skill or a building. */
#define G_POSE_TALK 0x4749C0u          /* type 0x23: pose 5 (0x4656C0), the believers' talking pose */
#define G_POSE_4 0x474970u             /* type 0x0F: pose 4 (0x465690) */
#define G_POSE_10 0x474B00u            /* type 0x27: pose 0x10 (0x465780) */
#define G_POSE_11 0x474B50u            /* type 0x28: pose 0x11 (0x4657B0), bathing's last pose (0x455E2E) */
#define G_POSE_29 0x474BA0u           /* type 0x29 (watching the clouds, 0x462C45) */
#define G_POSE_2E 0x474C40u            /* type 0x2C (0x465B40) */
#define G_POSE_26 0x474AB0u            /* type 0x26 */
#define G_POSE_EXERCISE 0x474C90u      /* type 0x2E, (n): Doing exercise's stretch between laps (0x456EAF) */
#define G_POSE_24 0x474A10u            /* type 0x24, (n): Doing exercise's last pose (0x45702A) */
#define G_SOUND_END 0x4751D0u          /* type 0x1C, (): stops the sound a 0x475160 step played (0x44C0A0) */
#define G_EFFECT 0x474F50u             /* type 0x16, (a, b, c); ret 0xC: an effect at the villager (0x41D460) */
#define G_STATUE 0x51D950u             /* the statue object: its stage at +8 (0x4271C0); 1 or 2 carved, waiting for
                                          technology (0x46CDC6, the believers' Honoring offer) */
#define STATUE_STAGE 0x08u
#define G_TEXT_STEP 0x474270u          /* (const char *text); ret 4: a step of type 6 holding the text (copied, 0x27
                                          bytes, into the step's +0x28); when the queue reaches it the queue's start
                                          0x473590 copies it into the Details text +0x1D14 (0x473743) -- the game's
                                          own mid-script text change (0x4742E0 wraps it for a string id) */

#define CAMP_WANDER 0x9C               /* the Heathens' own behaviour id (0x46F00C) */

/* Walk areas (each the first area the believers' own script walks to). */
#define A_CAMP 0x39
#define A_NONI 0x1A
#define A_CROPS 0x52
#define A_LAKE 0x69
#define A_POOLS 0x7C
#define A_STATUE 0x45
#define A_LAB 0x0E
#define A_SWIM_2 0x6A                  /* the believers' swim walks to 0x69 or 0x6A, half and half (0x45BFAF) */
#define A_FALLS 0x7E                   /* the waterfall (0x45C98C) */
#define A_STORY_TELL 0x26              /* the storyteller's spot (0x457190), px 888..919 x 1664..1687 */
#define A_STORY_LISTEN 0x27            /* the listeners' spot beside it (0x4572E0), px 800..887 x 1664..1767 */
#define A_TABLE 0x0D                   /* the research table, where every research script ends (0x45A610) */
#define A_PROOF_1 0x58                 /* the drawing board, "Attempting the proof" (0x437F00): first spot */
#define A_PROOF_2 0x59                 /* its second spot */
#define A_MUD_HUT 0x86                 /* "Fixing up the mud hut" (0x459ED0), px 2144..2279 x 1504..1599 */
#define A_BATH 0x37                    /* the pools' bathing cells (0x455CA0, 0x455960) */
#define A_BATH_RED 0x7D                /* the Heathens' own bath with a red mask (0x455960: 0x37 + 0x46) */

/* Projects (0x51E008; the constructors' 0x43ABB0 ids). */
#define P_FENCE 2
#define P_FARM 5
#define P_LAKE 10
#define P_IDOL 14
#define P_KNOWING 4                    /* The Knowing Totem: it opens the lab (the work dispatcher 0x46C75E) */
#define P_RAINBOW 12                   /* The Rainbow Totem: the warm springs, the pools (the chooser 0x46AA5C) */
#define P_LAST_HEATHEN 25              /* The Last Heathen (CConvertLastHeathenPuzzle): MASKS AFTER THE LAST HEATHEN */

/* The believers' own water steps (the owner, 2026-12-04: "heathens can swim in bodies of water (lake waterfall springs
   etc)" and "when heathens do their jobs they should use the same animations as our villagers when doing them").
   0x4746D0 (seconds, splash) adds a step of type 8: the runner (0x473766) calls 0x4675B0, which swims the villager
   about in the water it stands in (the terrain 0x477820 must be 5, water, else the step simply ends, 0x4733F0) --
   only its heading, pace and sprite (+0x1CA0, +0x1CA4, 0x465D40(40), animation 0x15 with the splash): nothing else.
   0x474890 (frame, 0x1E, 1 or 2, angle) adds a step of type 0xD, the dive (0x4737F5 -> 0x465A50: the heading reset
   and the sprite's animation 0xC; skipped for a villager disliking 0x30).  The believers' scripts:
     Swimming (behaviour 1, 0x45BF80)            walk to area 0x69 or 0x6A, swim rand(10) + 15 s, a splash 1 in 10;
     Soaking in the pools (behaviour 2, 0x45C000) four times: walk in area 0x7C, its payoff step (0x474EF0(0x16),
                                                 left out here), swim rand(10) + 10 s;
     Enjoying the waterfall (0x22, 0x45C960)     walk to area 0x7E, dive (a frame of 0x4B82EC, 0x1E, 1,
                                                 -180 - rand(20)), swim rand(10) + 15 s, a splash 1 in 10.
   The adult chooser's own gates (0x46A8A0): Swimming needs The Lake begun (0x43C5D0; here The Lake SOLVED, the
   believers' own fishing gate, so the lake has water) and no dislike 0x25 or 0x11; Soaking needs The Rainbow Totem
   (0x46AA5C) and no dislike 0x25 or 0x11; the waterfall no dislike 0x25 or 0x10; the lake stroll no dislike 0x25.
   Children never swim ("Children can't swim!", string 0x9D): every look here is an adult's. */
#define G_SWIM 0x4746D0u               /* (seconds, splash); ret 8 */
#define G_DIVE 0x474890u               /* (frame, 0x1E, kind, angle); ret 0x10 */
#define G_DIVE_FRAMES_FALLS 0x4B82ECu  /* three frames (0x45C9B2) */
#define DISLIKE_WATER 0x25
#define DISLIKE_SWIM 0x11
#define DISLIKE_FALLS 0x10

/* WATER LIKES (the owner, 2026-12-06: "if they dislike water they dont have to bathe. Keep in mind likes and
   dislikes").  Likes and dislikes are one id space, read as the game reads a believer's (0x464F90 on the record's
   +0x1F5C likes and +0x1F68 dislikes; 0x46B27F asks both lists for the same id 0x27), so 0x25 is water in either.
   A Heathen who dislikes water never bathes (the leisure bath and the Heathens' own totem bath), soaks or joins a
   pool party; washing in the stream stays as it is.  The stock game never asks the likes list for 0x25, so a
   Heathen who likes water gets this companion's own modest boost: each of those water options counts twice in
   the pick (the pools one more entry, the leisure bath one more entry of its own). */
#define LIKE_WATER 0x25

/* SHOW DISLIKES (the owner, 2026-12-06: Heathens skip dancing, chatting and relaxing when they dislike them, like
   stock believers).  The adult chooser's own gates (0x46A8BC), on the chooser's own dislikes only: Dancing
   (0x4575D0, behaviour 0x0F) never on dislike 0x28 (0x46A93E), the talk (0x4598A0, behaviour 0x2A) never on
   dislike 0x38 (0x46A976, the exe's only check of 0x38: the talk's partner is never asked), Relaxing (0x459790,
   behaviour 0x13) never on dislike 2 (0x46A9DE).  No like-boost: the stock game asks no likes list for these. */
#define DISLIKE_DANCE 0x28
#define DISLIKE_TALK 0x38
#define DISLIKE_RELAX 2

/* Building sites in 0x4CBDC0 (CHouse1..3 0..2, CClothingHut 3, CLoveShack 4, CNurseryHut 5). */
#define SITE_CLOTHING 3
#define SITE_LOVE 4

/* A Heathen child's walk to the nursery: the believer children's own line (0x460F00, "Going to play in the
   nursery"), the game's text id. */
#define T_NURSERY_PLAY 0x35
/* Every other Details text is the patcher's own (labels(), below): where the Heathen is going, then what they do
   there, each changed by the game's own text step when the walk ends. */
#define LABEL_LONGEST 37               /* the longest Details text the stock game itself writes (0x268, 0x181) */

#define A_NURSERY_PLAY 0x22            /* the believer children's nursery play walks here (0x460F29) */
#define G_TEACHER 0x43A810u            /* al: someone is "Teaching at the nursery school" (0x4717A0(0x6F, 0)) */

/* Age rules (the believers'): the picker 0x46F070 sends a child (age < 280, 0x46F117) to the children's routine
   0x46E3F0 and every adult to the job dispatcher 0x46C540 / the chooser 0x46A3C0 / the player's job 0x46BCF0, which
   hold no age test of their own (no compare of +0x1B8C anywhere in 0x469D00..0x46E8FA): every adult, elders
   included, works, eats, honors and visits.  The Love Shack is the couples' (the partner search 0x470A10: both 18
   or older, 0x470A53 / 0x468A00; the partner under 50, 0x470A8F). */
#define LOVE_FIRST 360
#define LOVE_LAST 1000

#define SITE_PICKER 0x46F0BAu
#define PICK_BELIEVER 0x46F0CFu
#define PICK_HEATHEN 0x46F0C2u
#define PICK_DONE 0x46F0C9u

/* People Cured (decision 8: a Heathen's cure never counts).  The drag-a-healer cure 0x468C10 finds its patient
   with 0x4706F0, which has no faction test, and adds 1 at 0x468D4D; the purple Heathen Doctor is converted
   (0x468D0D) before the +1, so the faction is noted when the cure BEGINS, at the sickness test 0x468C3C, into the
   routine's free local dword [esp+0x18], exactly as the Village Statistics row does it
   (scripts/build_statistics_features.py).  With that row applied, the two sites already hold its detours (a jmp
   to caves that start `push dword [esi+0x1CEC]; pop dword [esp+0x18]` and `cmp byte [esp+0x18], 0`): they are
   left alone.  Any other bytes there: nothing at all is installed.  The catch-up cure 0x46E1A2 picks its patient
   through 0x470B40, which takes believers only (0x470B7F), so its +1 at 0x46E202 never sees a Heathen. */
#define SITE_CURE_BEGIN 0x468C3Cu
#define CURE_SICK 0x468C61u
#define CURE_NOT_SICK 0x468C44u
#define SITE_CURE_COUNT 0x468D4Du
#define CURE_COUNTED 0x468D54u
#define G_PEOPLE_CURED 0x51D368u

/* THE DROP CURE (the owner, 2026-12-04: "oh and believers cure sickness from heathens before speaking to them", then
   "manual drop only for curing sick heathens"; the coordinator: "the drop cure matches stock. A drop cures only the
   sick colors that stock cures for believers; nothing extra").  The drop handler 0x443BF0, an adult dropped on a
   Heathen (edi the dropped villager, esi the Heathen, ebx 0), tests the role at 0x443D1A: the Heathen Doctor (12)
   gets the cure pair at 0x443D23 (the Heathen waits, behaviour 6; the dropped villager cures, 0x26), everyone else
   the mask test 0x443D4D (orange or red: nothing, or Fog Listening's; blue: the talk pair, 6 and 0x27).  The
   believers' own drop cure is 0x443DB6 (after 0x443DA2's health and 0x443DAE's sickness tests): the same pair as
   the Doctor's.  In place of 0x443D1A: the Doctor as stock; an ordinary Heathen (role 0..11) who is alive, sick and
   blue -- one stock would talk to -- goes to 0x443DB6, so the drop cures first and the next drop talks; everyone
   else to 0x443D4D as before (the puzzle Heathens 13..17 included: "Puzzle heathens = vanilla game").  The cure
   itself is the game's 0x468C10 (its +1 to People Cured skipped by section 3); no believer cures a Heathen
   unasked: the healer's patient finder 0x470B40 takes believers only (0x470B7F). */
#define SITE_DROP 0x443D1Au
#define DROP_DOCTOR 0x443D23u
#define DROP_MASKS 0x443D4Du
#define DROP_CURE 0x443DB6u
#define DROP_TALK 0x443D65u            /* past the mask test: the blue talk pair (6 and 0x27) */
#define R_ORANGE 0x1CEDu
#define R_RED 0x1CEEu

typedef void (__fastcall *tc0_fn)(void *self, void *unused_edx);
typedef void (__fastcall *tc1_fn)(void *self, void *unused_edx, int a);
typedef void (__fastcall *tc2_fn)(void *self, void *unused_edx, int a, int b);
typedef void (__fastcall *tc3_fn)(void *self, void *unused_edx, int a, int b, int c);
typedef void (__fastcall *tc4_fn)(void *self, void *unused_edx, int a, int b, int c, int d);
typedef void (__fastcall *text_step_fn)(void *self, void *unused_edx, const char *text);
typedef void (__fastcall *anim_fn)(void *self, void *unused_edx, int animation, float speed, int count);
typedef void (__fastcall *anim2d_fn)(void *self, void *unused_edx, int count, int animation, int flag, float speed);
typedef int *(__fastcall *position_fn)(void *self, void *unused_edx, int *out);
typedef void *(__cdecl *texts_fn)(void);
typedef const char *(__fastcall *text_fn)(void *self, void *unused_edx, int id);
typedef unsigned char *(__cdecl *game_fn)(void);
typedef unsigned char (__cdecl *teacher_fn)(void);

static int g_installed;
static unsigned char *g_records;
static unsigned int g_slots;
static int g_floor = HE_SICK_FLOOR_DEFAULT;
static int g_show_percent = SHOW_PERCENT_OWN;
static unsigned int g_seed = 0x9E3779B9u;
static int g_pick_result;

/* The doctors' visits, by the patient's record (index + 1; 0 none). */
static int g_doctor[256];
static unsigned int g_doctor_who[256], g_patient_who[256];
static int g_waited[256];
static int g_visiting[256];            /* by the doctor's record: the patient's index + 1 */
/* A show action's skill, practised at the record's next unit (skill + 1; 0 none). */
static int g_practice[256];
static unsigned int g_practice_who[256];

/* The walk areas the live map has cells for (looked at most every 2 s). */
static unsigned char g_area_seen[2048 / 8];
static DWORD g_areas_at;
static int g_areas_known;

/* Section 5: the outings.  By the record: the action it is out on (+1; 0 none) and whose; the life units it has
   lived (a counter of ours) and the unit its last outing began. */
static int g_out[256];
static unsigned int g_out_who[256];
static int g_away[256];                /* 1 while that outing leaves the encampment */
static int g_units[256];
static int g_last_out[256];
static unsigned int g_paced_who[256];  /* whose counters these are (a reused record starts afresh) */
static int g_busyness = 2;             /* 1 Quiet, 2 Normal, 3 Lively (the options file's busyness) */

static int visiting(int index);

/* ---- numbers and records ---------------------------------------------------------------------------------- */

static unsigned int next_number(void) {
    unsigned int x = g_seed;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    g_seed = x;
    return x;
}

static int rnd(int n) {                /* 0..n-1, as the game's rand(n) */
    return n <= 1 ? 0 : (int)(next_number() % (unsigned int)n);
}

static unsigned char *rec_at(int index) {
    return g_records + (size_t)index * R_STRIDE;
}

static int rec_index(const unsigned char *record) {
    UINT_PTR at = (UINT_PTR)record, base = (UINT_PTR)g_records;
    if (g_records == NULL || at < base || (at - base) % R_STRIDE != 0 || (at - base) / R_STRIDE >= g_slots) {
        return -1;
    }
    return (int)((at - base) / R_STRIDE);
}

static int i32(const unsigned char *record, unsigned int at) {
    return *(const int *)(record + at);
}

static int living(const unsigned char *record) {
    return record[R_PRESENT] != 0 && record[R_LOOKALIKE] == 0 && i32(record, R_HEALTH) > 0;
}

/* A current member of the Heathen tribe: the record's faction byte now (+0x1CEC, the picker's own test at 0x46F0BA),
   never a role, mask or name kept from before (the owner, 2026-12-06: "'heathens' means people in the heathen tribe
   and NOT converted ones").  A converted villager is a believer in every way here: never given a look, never a
   partner.  Every selection in this companion goes through it. */
static int heathen(const unsigned char *record) {
    return record[R_FACTION] != 0 && living(record);
}

static int puzzle_done(int puzzle);

/* A puzzle Heathen's puzzle (as "VVFP Heathen Aging.dll"'s puzzle_of_role): 12 the Doctor (1), 16 the Farmer (5),
   15 the Builder (9), 14 the Scientist (13), 13 the Chief (16), 17 the Mommy (17); 0 for any other role. */
static int puzzle_of_role(int role) {
    switch (role) {
    case 12: return 1;
    case 16: return 5;
    case 15: return 9;
    case 14: return 13;
    case 13: return 16;
    case 17: return 17;
    default: return 0;
    }
}

/* An ordinary Heathen: the camp's roles 0..11; role 18, which the stock reassign 0x469F20 gives ordinary Heathens
   while the Children's Totem (8) stands (0x46A0A1); and a Heathen in a puzzle role whose puzzle is solved -- a
   replacement left in that role, or the Farmer (16), who is never converted (the owner, 2026-12-05: "after a puzzle
   is solved, its replacement Heathens get the normal Heathen Life behavior").  Until its puzzle is solved a puzzle
   Heathen keeps the stock life ("Puzzle heathens = vanilla game"). */
static int ordinary(const unsigned char *record) {
    int role = i32(record, R_ROLE), puzzle;
    if ((role >= 0 && role <= ORDINARY_LAST) || role == ROLE_CHILDREN_TOTEM) {
        return 1;
    }
    puzzle = puzzle_of_role(role);
    return puzzle != 0 && puzzle_done(puzzle);
}

static unsigned int identity(const unsigned char *record) {
    return vv_title_identity(record, R_NAME, R_NAME_CAP, R_LIKES, R_DISLIKES, R_PREF_SLOTS);
}

static int medicine(void) {
    return *(const volatile int *)(UINT_PTR)G_MEDICINE;
}

static int elder(const unsigned char *record) {   /* 0x46F790 */
    return i32(record, R_AGE) >= 160 * medicine() + 840;
}

static int puzzle_done(int puzzle) {
    return *(const volatile int *)(UINT_PTR)(G_PUZZLE_PROGRESS + (unsigned int)puzzle * 8u)
        >= *(const volatile int *)(UINT_PTR)(G_PUZZLE_NEEDED + (unsigned int)puzzle * 4u);
}

/* MASKS AFTER THE LAST HEATHEN (the owner, 2026-12-07: the replacements behave "like blue heathens", then "same for
   any red and orange heathens. both these rules only take effect after The Last Heathen is complete").  Once puzzle
   25 is solved every Heathen behaves as a blue one: an orange or red mask is still WORN (the bytes +0x1CED / +0x1CEE
   are never written, so the tribe's mask floor still counts it) but read as blue -- no chase or scare at the
   meeting 0x46E2E0 (the splice at 0x46E32C), the rain's shelter as blue (0x46EA31), the pools' blue bathing cells,
   and a drop cures or talks as on a blue one (0x443D1A).  Before it, everything is as stock. */
static int masks_blue(void) {
    return puzzle_done(P_LAST_HEATHEN);
}

static int raining(void) {
    int weather = *(const volatile int *)(UINT_PTR)G_WEATHER;
    return weather == 2 || weather == 3 || weather == 5;
}

static int easiest(void) {
    const unsigned char *game = ((game_fn)(UINT_PTR)G_GAME)();
    return game != NULL && *(const int *)(game + G_DIFFICULTY) == 0;
}

/* The game is paused: its speed carries the pause's 999 (see G_SPEED). */
static int paused(void) {
    const unsigned char *game = ((game_fn)(UINT_PTR)G_GAME)();
    return game != NULL && *(const int *)(game + G_SPEED) >= PAUSED_SPEED;
}

static float skill(const unsigned char *record, int which) {
    return *(const float *)(record + R_SKILLS + 4u * (unsigned int)which);
}

static int prefers(const unsigned char *record, unsigned int list, int what) {   /* 0x464F90 */
    unsigned int i;
    for (i = 0; i < R_PREF_SLOTS; ++i) {
        if (i32(record, list + 4u * i) == what) {
            return 1;
        }
    }
    return 0;
}

/* ---- the believers' skill check, for a Heathen (0x46B270, with its Learning tech, no trophies) -------------- */

static int practise(unsigned char *record, int which) {
    float *at = (float *)(record + R_SKILLS + 4u * (unsigned int)which);
    int likes = prefers(record, R_LIKES, PREF_LEARNING);
    int dislikes = prefers(record, R_DISLIKES, PREF_LEARNING);
    int base = likes ? 66 : dislikes ? 16 : 33;
    int s = (int)*at;                       /* 0x47C9B0 truncates */
    int learning = *(const volatile int *)(UINT_PTR)G_LEARNING;
    int gain;
    float now;
    /* The owner, 2026-12-04: "when heathens practice skills they should actually gain skills" -- at the believers'
       rate, so the village's Learning tech counts as it does for them (0x46B2BE: level 2 +15, level 3 +30); only
       read, never spent. */
    base += learning == 2 ? 15 : learning == 3 ? 30 : 0;
    if (rnd(100) > s + base) {
        if (*at == 0.0f) {                  /* 0x469D90: exactly 0 */
            *at = 4.0f;                     /* 0x49893C */
        }
        return 0;
    }
    if (s >= 100) {
        return 1;
    }
    gain = (70 - s) / 18;
    if (s == 0 && gain < 7) {
        gain = 7;
    }
    if (dislikes) {
        gain /= 2;
    } else if (likes) {
        gain *= 2;
    }
    if (gain <= 0) {
        gain = 0;
        if (rnd(100) <= 50 && rnd(100) >= s) {
            gain = 1;
        }
    }
    now = *at + (float)gain;
    *at = now < 0.0f ? 0.0f : now > 100.0f ? 100.0f : now;
    return 1;
}

static int role_skill(const unsigned char *record) {
    int best = 0, k;
    switch (i32(record, R_ROLE)) {
    case 1: case 11: return SKILL_FARMING;
    case 2: case 10: return SKILL_RESEARCH;
    case 6: case 7: case 8: case 9: return SKILL_BUILDING;
    case 5: return SKILL_PARENTING;
    case 4: return SKILL_HEALING;
    default:
        for (k = 1; k < 6; ++k) {
            if (skill(record, k) > skill(record, best)) {
                best = k;
            }
        }
        return best;
    }
}

/* ---- the Details texts (the owner, 2026-11-27: "describe where they are going and what they are doing") ------ */

enum {
    L_SICK_GO, L_SICK_AT, L_WAIT_HEALER, L_HEAL_GO_ANY, L_HEAL_AT_ANY, L_BACK,
    L_NONI_GO, L_NONI_AT, L_NONI_CARRY, L_NONI_DROP, L_CROPS_GO, L_CROPS_AT, L_CROPS_CARRY, L_CROPS_DROP,
    L_FISH_GO, L_FISH_AT, L_FISH_CARRY, L_FISH_DROP,
    L_POOLS_GO, L_POOLS_AT, L_STATUE_GO, L_STATUE_AT, L_LAB_GO, L_LAB_AT, L_LOVE_GO, L_LOVE_AT,
    L_CLOTHING_GO, L_CLOTHING_AT, L_MEAL_GO, L_MEAL_AT, L_MUD_HUT_GO, L_MUD_HUT_AT, L_NURSERY_AT,
    /* section 5: the believers' own leisure, the chats, practice at the encampment, the children's finds */
    L_CHAT_GO_ANY, L_CHAT_AT_ANY, L_FEET_GO, L_FEET_AT, L_WASH_GO, L_WASH_AT, L_RELAX_GO, L_RELAX_AT,
    L_CLOUDS_GO, L_CLOUDS_AT, L_LAKE_GO, L_LAKE_AT, L_FALLS_GO, L_FALLS_AT, L_DANCE_GO, L_DANCE_AT,
    L_BATH_GO, L_BATH_AT,
    L_TRAIN_GO_FARMING, L_TRAIN_AT_FARMING, L_TRAIN_GO_PARENTING, L_TRAIN_AT_PARENTING,
    L_TRAIN_GO_HEALING, L_TRAIN_AT_HEALING, L_TRAIN_GO_RESEARCH, L_TRAIN_AT_RESEARCH,
    L_TRAIN_GO_BUILDING, L_TRAIN_AT_BUILDING,
    L_FIND_GO_MUSHROOMS, L_FIND_GO_COLLECTIBLES,
    L_FIND_MUSHROOM, L_FIND_MUSHROOM_CARRY, L_FIND_MUSHROOM_DROP,
    L_FIND_RARE, L_FIND_RARE_CARRY, L_FIND_RARE_DROP,
    L_FIND_GOLDEN, L_FIND_GOLDEN_CARRY, L_FIND_GOLDEN_DROP,
    L_FIND_LAB, L_FIND_LAB_CARRY, L_FIND_LAB_DROP,
    L_FIND_RELIC, L_FIND_RELIC_CARRY, L_FIND_RELIC_DROP,
    /* the owner's rules of 2026-12-04: swimming, soaking, "Looking at" rather than "Waiting" */
    L_SWIM_GO, L_SWIM_AT, L_SOAK_AT, L_FALLS_SWIM_AT, L_LOVE_LOOK_AT, L_STATUE_LOOK,
    /* the owner, 2026-12-04: "sick heathens can go to the hospital to rest or the camp." */
    L_HOSPITAL_GO, L_HOSPITAL_AT,
    /* the owner, 2026-12-04: "heathens can go to typical spots to practice their skills." */
    L_MEDICINE_GO, L_MEDICINE_AT, L_EXERCISE_GO, L_EXERCISE_AT,
    /* the owner's rules of 2026-12-05 (Part 2 of the follow-up to PR #926) */
    L_HUT, L_MUD_HUT_FIX, L_TOTEM_FIX, L_CHALKBOARD, L_EMBRACE, L_WAIT_EMBRACE, L_STORY, L_LISTEN, L_CHANT,
    L_DEVOUR, L_HEATHEN_BATH, L_POOL_PARTY,
    /* the owner, 2026-12-12: the Chief's gatherings (THE TRIBE GATHERS), family time and learning (section 7) */
    L_GATHER, L_FAMILY, L_LEARN, L_MOURN, L_REST
};

/* THE LABELS (the owner, 2026-12-04: "heathens doig jobs should preferably have the same labels as villagers doing
   the jobs."; 2026-12-05: "meh. they can say Practicing X instead of X (heathens)" for the camp practice only).
   Every label is the believers' own Details text for the
   same action, word for word from the game's text table (id -> text through 0x450D40 / 0x4506D0, so in the
   player's language by the game itself), the id where the believers' script writes it:
     0x157 Not feeling well             the sick rest 0x45C3A0 (behaviour 0x20)
     0x0DE Recovering at the hospital   the hospital rest 0x45C140 (behaviour 0x3D)
     0x4B7 Studying medicine            0x4552A9 (behaviour 0x65)
     0x214 Doing exercise               0x456E60 (behaviour 0x4E)
     0x192 Waiting for someone          0x45CFD0 (behaviour 6): a patient waiting for the doctor
     0x194 Healing someone              0x45D068 (behaviour 0x26)
     0x232 Harvesting noni              0x457918 (behaviour 0x6C), the whole harvest, carrying included
     0x233 Harvesting crops             0x457C88 (behaviour 0x6D)
     0x106 Retrieving a fish            the fishing job 0x463B21
     0x18A Soaking in the pools         0x45C000 (behaviour 2)
     0x189 Going swimming               0x45BF80 (behaviour 1)
     0x16E Honoring                     0x45CB79 (behaviour 0x3A): at the statue and the mud hut
     0x163 Researching                  0x45A621 / 0x45A8A1 (behaviour 4)
     0x145 Getting new clothes!         0x45CF10 (behaviour 0x3E): the walk to the Clothing Hut (no clothes given)
     0x4C4 Eating                       0x457D33 (behaviour 0x33)
     0x035 Going to play in the nursery 0x460EF0 (behaviour 0x81): a child's nursery play throughout
     0x151..0x156, 0x18E                the talk 0x4598A0 (behaviour 0x2A): Chatting, Telling a joke, Arguing,
                                        Complaining, Praising, Teaching, Telling a story, 1 in 7 each (rand(7) at
                                        0x4598A1); the partner's own text is left as it is, as the game leaves it
     0x1B9 Cooling feet in the stream   0x459110 (behaviour 0x1A)
     0x34D Washing up in the stream     0x455B50 (behaviour 0xD3)
     0x4DF Relaxing                     0x459790 (behaviour 0x13)
     0x4C1 Watching the clouds          0x462C00 (behaviour 0x86)
     0x4CE Enjoying the lake            0x457E00 (behaviour 0x1E)
     0x4CF Enjoying the waterfall       0x45C960 (behaviour 0x22)
     0x4BB Dancing                      0x4575D0 (behaviour 0x0F)
     0x20F Bathing                      0x455CA0 (behaviour 0x99), in the pools' bathing cells
     0x211 Looking for mushrooms        0x456C10 (behaviour 0x4C), a child's find throughout
     0x212 Looking for collectibles     0x456C10 (behaviour 0x4C)
     0x160 Examining the hut            0x463E80 (behaviour 0x35)
     0x4BD Fixing up the mud hut        0x459ED0 (behaviour 0xD8)
     0x341 Repairing a totem            the Heathens' own 0x433020 (behaviour 0x91)
     0x193 Embracing, 0x192 Waiting     0x45D010 (behaviour 5) and 0x45CFD0 (behaviour 6)
     0x18E Telling a story              0x457190 (behaviour 0x3B); 0x18F Listening to a story, 0x4572E0 (0x3C)
     0x324 Health chanting              the Heathens' own 0x455580 (behaviour 0x67)
     0x327 Devouring noni               the Heathens' own 0x4579C0 (behaviour 0x97)
     0x18B Enjoying a pool party        0x45C070 (behaviour 3)
   (Every id above checked in the executable's own text table at 0x4D31F0, 16-byte records {id, name, English, 0}:
   the position in sm.xml is not the id past about 0x340.)  Practice with no believer script of its own (the
   camp practice) says "Practicing <skill>" (the owner, 2026-12-05).
   Only where the believers have no text of their own is the label this companion's (American spelling, through
   "VVFP Translations.dll": native/shared/vvfp_translate.h, rows "vvfp.heathen_life/...label.*"): the walk back to
   the camp, looking at the love shack (the believers only go there as a couple) and looking at the unfinished
   statue; with Guardians of Isola Rewrite, the walk to the mud hut ("Going to the heart of their village"); the
   camp practice ("Practicing Farming" and so on); and the words that put a partner's name on a two-person action
   (social_label). */
static const char *stock_text(int id) {
    void *table = ((texts_fn)(UINT_PTR)G_TEXTS)();
    return ((text_fn)(UINT_PTR)G_TEXT)(table, NULL, id);
}

static int stock_id(int which) {
    switch (which) {
    case L_SICK_GO: case L_SICK_AT: return 0x157;
    case L_HOSPITAL_GO: case L_HOSPITAL_AT: return 0xDE;
    case L_MEDICINE_GO: case L_MEDICINE_AT: return 0x4B7;
    case L_EXERCISE_GO: case L_EXERCISE_AT: return 0x214;
    case L_WAIT_HEALER: return 0x192;
    case L_HEAL_GO_ANY: case L_HEAL_AT_ANY: return 0x194;
    case L_NONI_GO: case L_NONI_AT: case L_NONI_CARRY: case L_NONI_DROP: return 0x232;
    case L_CROPS_GO: case L_CROPS_AT: case L_CROPS_CARRY: case L_CROPS_DROP: return 0x233;
    case L_FISH_GO: case L_FISH_AT: case L_FISH_CARRY: case L_FISH_DROP: return 0x106;
    case L_POOLS_GO: case L_POOLS_AT: case L_SOAK_AT: return 0x18A;
    case L_SWIM_GO: case L_SWIM_AT: return 0x189;
    case L_STATUE_GO: case L_STATUE_AT: case L_MUD_HUT_GO: case L_MUD_HUT_AT: return 0x16E;   /* (see label()) */
    case L_LAB_GO: case L_LAB_AT: case L_TRAIN_GO_RESEARCH: case L_TRAIN_AT_RESEARCH: return 0x163;
    case L_CLOTHING_GO: case L_CLOTHING_AT: return 0x145;
    case L_MEAL_GO: case L_MEAL_AT: return 0x4C4;
    case L_NURSERY_AT: return 0x35;
    case L_FEET_GO: case L_FEET_AT: return 0x1B9;
    case L_WASH_GO: case L_WASH_AT: return 0x34D;
    case L_RELAX_GO: case L_RELAX_AT: return 0x4DF;
    case L_CLOUDS_GO: case L_CLOUDS_AT: return 0x4C1;
    case L_LAKE_GO: case L_LAKE_AT: return 0x4CE;
    case L_FALLS_GO: case L_FALLS_AT: case L_FALLS_SWIM_AT: return 0x4CF;
    case L_DANCE_GO: case L_DANCE_AT: return 0x4BB;
    case L_BATH_GO: case L_BATH_AT: return 0x20F;
    case L_HUT: return 0x160;                         /* "Examining the hut", 0x463E80 (behaviour 0x35) */
    case L_MUD_HUT_FIX: return 0x4BD;                 /* "Fixing up the mud hut", 0x459ED0 (behaviour 0xD8) */
    case L_TOTEM_FIX: return 0x341;                   /* "Repairing a totem", 0x433020 (behaviour 0x91) */
    case L_CHALKBOARD: return 0x163;                  /* "Researching": the proof spots 0x58 / 0x59 (0x437F00) */
    case L_EMBRACE: return 0x193;                     /* "Embracing", 0x45D010 (behaviour 5) */
    case L_WAIT_EMBRACE: return 0x192;                /* "Waiting for someone", 0x45CFD0 (behaviour 6) */
    case L_STORY: return 0x18E;                       /* "Telling a story", 0x457190 (behaviour 0x3B) */
    case L_LISTEN: return 0x18F;                      /* "Listening to a story", 0x4572E0 (behaviour 0x3C) */
    case L_CHANT: return 0x324;                       /* "Health chanting", 0x455580 (behaviour 0x67) */
    case L_DEVOUR: return 0x327;                      /* "Devouring noni", 0x4579C0 (behaviour 0x97) */
    case L_HEATHEN_BATH: return 0x20F;                /* "Bathing", the Heathens' 0x455960 (behaviour 0x98) */
    case L_POOL_PARTY: return 0x18B;                  /* "Enjoying a pool party", 0x45C070 (behaviour 3) */
    case L_FIND_GO_MUSHROOMS: case L_FIND_MUSHROOM: case L_FIND_MUSHROOM_CARRY: case L_FIND_MUSHROOM_DROP:
    case L_FIND_RARE: case L_FIND_RARE_CARRY: case L_FIND_RARE_DROP:
    case L_FIND_GOLDEN: case L_FIND_GOLDEN_CARRY: case L_FIND_GOLDEN_DROP: return 0x211;
    case L_FIND_GO_COLLECTIBLES: case L_FIND_LAB: case L_FIND_LAB_CARRY: case L_FIND_LAB_DROP:
    case L_FIND_RELIC: case L_FIND_RELIC_CARRY: case L_FIND_RELIC_DROP: return 0x212;
    default: return 0;
    }
}

static const char *label(int which) {
    int id;
    /* With Guardians of Isola Rewrite the walk to the mud hut keeps its own words (PR #925; the owner, 2026-12-04: "i
       prefer "village" or "village camp" rather than encampment in guardians of isola"); "the village camp" does not
       fit LABEL_LONGEST.  At the hut it is the believers' "Honoring", as without the rewrite (the owner, 2026-12-05:
       not "Practicing <skill>": a real action keeps the believers' label). */
    if (which == L_MUD_HUT_GO && vv5_guardians_of_isola()) {
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.camp_heart_go", "Going to the heart of their village", R_DOING_CAP);
    }
    id = stock_id(which);
    if (id != 0) {
        return stock_text(id);
    }
    switch (which) {
    /* The owner, 2026-12-05: "meh. they can say Practicing X instead of X (heathens)": practice with no believer
       script of its own (the camp practice) says so; a real action keeps the believers' own label. */
    case L_TRAIN_GO_FARMING: case L_TRAIN_AT_FARMING:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.practice_farming", "Practicing Farming", R_DOING_CAP);
    case L_TRAIN_GO_PARENTING: case L_TRAIN_AT_PARENTING:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.practice_parenting", "Practicing Parenting", R_DOING_CAP);
    case L_TRAIN_GO_HEALING: case L_TRAIN_AT_HEALING:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.practice_healing", "Practicing Healing", R_DOING_CAP);
    case L_TRAIN_GO_BUILDING: case L_TRAIN_AT_BUILDING:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.practice_building", "Practicing Building", R_DOING_CAP);
    case L_BACK: return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.back", "Going back to the camp", R_DOING_CAP);
    case L_LOVE_GO: case L_LOVE_AT: case L_LOVE_LOOK_AT:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.love_look_at", "Looking at the love shack", R_DOING_CAP);
    case L_GATHER:                                        /* the believers have no gathering of their own */
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.gather", "Gathering the tribe", R_DOING_CAP);
    case L_FAMILY:                                        /* nor a family time, nor a child learning (section 7) */
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.family", "Time with the family", R_DOING_CAP);
    case L_LEARN:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.learn", "Learning", R_DOING_CAP);
    case L_MOURN:                                         /* section 8 */
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.mourn", "Mourning", R_DOING_CAP);
    case L_REST:
        return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.rest", "Resting at their family's place", R_DOING_CAP);
    default: return vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.statue_look", "Looking at the unfinished statue", R_DOING_CAP);
    }
}

/* A TWO-PERSON ACTION NAMES THE PARTNER (the owner, 2026-12-05: "for heathens I like the labels "chatting with name"
   etc").  The game has no "<action> with %s" text of its own for these (its text table at 0x4D31F0 holds the bare
   "Chatting", "Telling a joke" ...), so the label is the believers' own text, in the player's language, then this
   companion's joining word ("with", "to", through "VVFP Translations.dll"), then the partner's name: "Chatting with
   Kalani", "Telling a story to Mele", "Praising Kalani".  The action words always come whole; a long name is cut to
   what fits LABEL_LONGEST (the longest Details text the game writes itself), and with no room left for a letter of
   the name the label is the action words alone. */
enum { JOIN_WITH, JOIN_TO, JOIN_NONE, JOIN_FROM };

/* `words`, the joiner and the partner's name, cut to LABEL_LONGEST (the name left out when it does not fit). */
static const char *join_label(const char *words, int join, const unsigned char *partner) {
    static char out[R_DOING_CAP];
    const char *joiner = "";
    unsigned int n = 0, mark, k;
    if (join == JOIN_WITH) {
        joiner = vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.with", "with", R_DOING_CAP);
    } else if (join == JOIN_TO) {
        joiner = vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.to", "to", R_DOING_CAP);
    } else if (join == JOIN_FROM) {
        joiner = vvfp_tr("vvfp.heathen_life/vvfp_heathen_life.label.from", "from", R_DOING_CAP);
    }
    for (k = 0; words != NULL && words[k] != '\0' && n < LABEL_LONGEST; ++k) {
        out[n++] = words[k];
    }
    mark = n;                                             /* the action words alone */
    if (n < LABEL_LONGEST && joiner != NULL && joiner[0] != '\0') {
        out[n++] = ' ';
        for (k = 0; joiner[k] != '\0' && n < LABEL_LONGEST; ++k) {
            out[n++] = joiner[k];
        }
    }
    if (n + 1u < LABEL_LONGEST && partner != NULL && partner[R_NAME] != 0) {
        out[n++] = ' ';
        for (k = 0; k < R_NAME_CAP && partner[R_NAME + k] != 0 && n < LABEL_LONGEST; ++k) {
            out[n++] = (char)partner[R_NAME + k];
        }
    } else {
        n = mark;
    }
    out[n] = '\0';
    return out;
}

static const char *social_label(int id, int join, const unsigned char *partner) {
    return join_label(stock_text(id), join, partner);
}

/* The talk's seven texts (0x4598A0: rand(7) picks one; the eighth case, never drawn, is "Praising") and the word
   that joins each to the partner's name. */
static const int TALK_TEXTS[7] = { 0x151, 0x152, 0x153, 0x154, 0x155, 0x156, 0x18E };
static const int TALK_JOIN[7] = { JOIN_WITH, JOIN_TO, JOIN_WITH, JOIN_TO, JOIN_NONE, JOIN_NONE, JOIN_TO };

/* ---- the game's step adders ------------------------------------------------------------------------------- */

static void put_doing(unsigned char *record, const char *words) {
    unsigned int i = 0;
    if (words != NULL) {
        for (; i + 1u < R_DOING_CAP && words[i] != '\0'; ++i) {
            record[R_DOING + i] = (unsigned char)words[i];
        }
    }
    record[R_DOING + i] = 0;
}

/* A child's find (look_find) is a picture: the item it carries is in g_flavour_item[index] from the moment the look
   is queued until it ends.  A carried sprite of ours still shown when the look was cut short is taken away by a plain
   write: no drop step, so the game's release listeners (0x4137C0 -> 0x4146B0, which credits a collectible -- anywhere
   with "Collectibles Stay Collected") never see it.  The carry setter's two listener calls are guarded too (the
   splices at 0x466434 and 0x466464, below), so neither the game's own stop (0x473440 -> 0x466420(-1)) nor the carry
   step itself (0x466420(item) -> 0x413750 -> vf0 0x413DC0, which takes the nearest real item of that kind off the
   map) ever reaches a listener with a pretend find. */
static int g_flavour_item[256];

static void clear_flavour(unsigned char *record, int index) {
    if (g_flavour_item[index] != 0 && i32(record, R_CARRY) == g_flavour_item[index]) {
        *(int *)(record + R_CARRY) = -1;
    }
    g_flavour_item[index] = 0;
}

static void begin_with(unsigned char *record, const char *words) {
    int index = rec_index(record);
    if (index >= 0) {
        clear_flavour(record, index);                     /* before the stop: a pretend find is never released */
    }
    ((tc0_fn)(UINT_PTR)G_STOP)(record, NULL);
    *(int *)(record + R_BEHAVIOUR) = CAMP_WANDER;
    put_doing(record, words);
}

static void begin(unsigned char *record, int which) {
    begin_with(record, label(which));
}

/* The game's text step: the Details text changes to `words` when the queue reaches it. */
static void then_say(unsigned char *record, const char *words) {
    char copy[R_DOING_CAP];
    unsigned int i = 0;
    if (words != NULL) {
        for (; i + 1u < R_DOING_CAP && words[i] != '\0'; ++i) {
            copy[i] = words[i];
        }
    }
    copy[i] = '\0';
    ((text_step_fn)(UINT_PTR)G_TEXT_STEP)(record, NULL, copy);
}

static void then(unsigned char *record, int which) {
    then_say(record, label(which));
}

static void walk_area(unsigned char *record, int area, int distance) {
    ((tc3_fn)(UINT_PTR)G_WALK_AREA)(record, NULL, area, distance, 0);
}

static void walk_point(unsigned char *record, int x, int y, int distance) {
    ((tc4_fn)(UINT_PTR)G_WALK_POINT)(record, NULL, x, y, distance, 0);
}

static void gesture(unsigned char *record, int count, int animation) {
    ((tc2_fn)(UINT_PTR)G_GESTURE)(record, NULL, count, animation);
}

static void gesture4(unsigned char *record, int count, int animation, int a, int b) {
    ((tc4_fn)(UINT_PTR)G_GESTURE4)(record, NULL, count, animation, a, b);
}

static void wait_for(unsigned char *record, int seconds) {
    ((tc1_fn)(UINT_PTR)G_WAIT)(record, NULL, seconds);
}

static void carry(unsigned char *record, int item) {
    ((tc1_fn)(UINT_PTR)G_CARRY)(record, NULL, item);
}

static void drop(unsigned char *record) {
    ((tc0_fn)(UINT_PTR)G_DROP)(record, NULL);
}

static void pose(unsigned char *record, unsigned int adder, int n);
static void sound_end(unsigned char *record);

/* A sound step (type 0x1B): the game's own sound, played by the step runner for this villager exactly as for a
   believer -- the same sound id, the volume the believers' script passes and the runner's own distance rule. */
static void sound(unsigned char *record, int id, float volume) {
    ((anim_fn)(UINT_PTR)G_ANIM)(record, NULL, id, volume, 2);
}

static void animate(unsigned char *record, int animation) {
    sound(record, animation, 1.0f);
}

static void animate2d(unsigned char *record, int count, int animation) {
    ((anim2d_fn)(UINT_PTR)G_ANIM2D)(record, NULL, count, animation, 0, 0.0f);
}

static void start(unsigned char *record) {
    ((tc0_fn)(UINT_PTR)G_START)(record, NULL);
}

/* THE BELIEVERS' DURATIONS (the owner, 2026-12-05: Heathens use the believers' durations at facilities, read from
   each believers' script, instead of 1 to 3 rounds): every look does its script's own rounds, with the script's own
   counts and seconds (each cited at its look).  Each stays well inside the record's 0x50 steps (the adder 0x473380
   drops a step past them in any case). */

static void swim(unsigned char *record, int seconds, int splash) {
    ((tc2_fn)(UINT_PTR)G_SWIM)(record, NULL, seconds, splash);
}

static void dive(unsigned char *record, int frame, int kind, int angle) {
    ((tc4_fn)(UINT_PTR)G_DIVE)(record, NULL, frame, 0x1E, kind, angle);
}

/* ---- the looks -------------------------------------------------------------------------------------------- */

static int in_use(int area);
static int area_drawn(int area);

/* THE HOSPITAL (the owner, 2026-12-04: "sick heathens can go to the hospital to rest or the camp.").  The believers'
   sick rest 0x45C3A0 (behaviour 0x20) goes to the hospital, walk area 0x25 at the sick pace 0x28 (0x45C700), once
   the Pain Totem (puzzle 11) is solved (0x45C3CE: 0x43AE80(0x0B) on 0x51E008), and rests there with the same pose as
   in the open.  A sick ordinary Heathen rests there on half of the sick looks while it is open, drawn on the map,
   believers there or not (THE SHARED SPOTS); otherwise at the encampment, as before.  Only a walk and a
   pose: no hospital step, nothing of the believers' changes, and getting well stays this companion's rule. */
#define P_PAIN 11
#define A_HOSPITAL 0x25

static void look_sick(unsigned char *record) {           /* 0x45C3A0's pose, at the hospital or the encampment */
    int hospital = puzzle_done(P_PAIN) && area_drawn(A_HOSPITAL) && rnd(2) == 0 && !in_use(A_HOSPITAL);
    begin(record, hospital ? L_HOSPITAL_GO : L_SICK_GO);
    walk_area(record, hospital ? A_HOSPITAL : A_CAMP, 0x28);
    then(record, hospital ? L_HOSPITAL_AT : L_SICK_AT);
    gesture(record, rnd(40) + 15, 9);
    wait_for(record, rnd(3) + 2);
    start(record);
}

static void look_waiting(unsigned char *record) {        /* 0x45CFD0's pose */
    begin(record, L_WAIT_HEALER);
    gesture(record, 0x3C, 0);
    start(record);
}

/* The doctor walks to the patient's spot +10 down, as the believers' healer does -- or, when the game's router cannot
   reach that point (the patient just above a rock, a hut or the island's edge), to the nearest point beside it the
   router can reach (native/shared/reachable_goal.h, as Fix Vanilla Bugs' "VVFP Healer Walks.dll" does for the
   believers), so the walk is never given up while there is a way. */
static void look_healing(unsigned char *doctor, const unsigned char *patient) {   /* 0x46CD86 + 0x45D060 */
    int spot[2];
    int *at = ((position_fn)(UINT_PTR)G_POSITION)((void *)patient, NULL, spot);
    int x = at[0], y = at[1] + 10;
    begin(doctor, L_HEAL_GO_ANY);
    rg_reachable_goal(&RG_VV5, doctor, &x, &y);
    walk_point(doctor, x, y, 0x96);
    animate(doctor, 0x11);
    wait_for(doctor, 3);
    gesture(doctor, 1, 1);
    wait_for(doctor, 3);
    gesture(doctor, 1, 1);
    sound_end(doctor);
    then(doctor, L_BACK);
    walk_area(doctor, A_CAMP, 0x64);
    start(doctor);
}

/* A harvest's labels: going, there (practising Farming), bringing it home, dropping it off at the
   encampment. */
static void look_harvest(unsigned char *record, int going, int area, int item, int fish) {
    begin(record, going);
    walk_area(record, area, 0x64);
    then(record, going + 1);
    if (fish) {                                           /* 0x463B20: one wait */
        wait_for(record, 3);
    } else if (going == L_CROPS_GO) {                     /* 0x457C80: pose 4, a wait, pose 4 */
        pose(record, G_POSE_4, 3);
        wait_for(record, 3);
        pose(record, G_POSE_4, 3);
    } else {                                              /* 0x457910: a gesture, a wait, a gesture */
        gesture(record, 1, 0xF);
        wait_for(record, 3);
        gesture(record, 1, 0xF);
    }
    carry(record, item);
    wait_for(record, 3);
    then(record, going + 2);
    walk_area(record, A_CAMP, 0x64);                      /* the encampment, never the granary (area 5) */
    then(record, going + 3);
    wait_for(record, 3);
    drop(record);
    start(record);
}

/* A visit's labels: going (or the game's own line for `going_text` > 0), there, then back to the encampment. */
static void look_visit(unsigned char *record, int going, int going_text, int area) {
    if (going_text > 0) {
        void *table = ((texts_fn)(UINT_PTR)G_TEXTS)();
        begin_with(record, ((text_fn)(UINT_PTR)G_TEXT)(table, NULL, going_text));
    } else {
        begin(record, going);
    }
    walk_area(record, area, 0x64);
    then(record, going_text > 0 ? L_NURSERY_AT : going + 1);
    if (going == L_CLOTHING_GO) {                         /* 0x45CF10's looks at the clothes, without its payoff */
        gesture4(record, 2, 0, 2, 2);
        gesture4(record, 2, 0, 1, 1);
        gesture(record, 2, 0x10);
        gesture(record, 2, 0xE);
    } else if (going == L_LOVE_GO) {                      /* 0x458060's stay, rand(100) % 3 + 5, at the door */
        gesture(record, rnd(4) + 2, 0);
        wait_for(record, rnd(3) + 5);
    } else {                                              /* the nursery play: one round */
        gesture(record, rnd(4) + 2, 0);
        wait_for(record, rnd(3) + 2);
        gesture(record, rnd(4) + 2, 0);
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* THE MEAL (the owner, 2026-12-12: shared meals "the game's way", not a camp store of their own; and "Heathen
   meals = 0 food", "Everything heathens do never takes any resource").  The believers' meal 0x457D30 ends with its payoff step 0x57, which the work
   dispatcher 0x46CE60 runs (its jump table 0x46DEB0, case 0x57 at 0x46CEF6): nothing at all at 100 health or with
   the food store at 0 or below (0x46CEFC, 0x46CF09); else on rand(100) < 50 one point of health (0x4758F0(1, -1)
   on the record's +0x1C34) and the Meals statistic (0x44EF60(0x59) on 0x520F68), then one food off the store
   (0x41EB40(-1) on 0x51D34C).  A Heathen's meal gives the same health point, by the game's own routine, as the
   meal is queued -- never the food (no Heathen action takes any of the village's resources), never the statistic
   (Heathens never count in statistics), and the roll drawn from this companion's own generator (the game's rand is
   never drawn more often).  Never for a puzzle Heathen (they never reach here).
   MEAL_FOOD is the food one Heathen meal takes -- 0: the owner, 2026-12-12: "Heathen meals = 0 food". */
#define MEAL_FOOD 0
static void eat(unsigned char *record) {
    if (i32(record, R_HEALTH) >= 100 || *(const volatile int *)(UINT_PTR)G_FOOD <= 0) {
        return;
    }
    if (rnd(100) < 50) {
        ((tc2_fn)(UINT_PTR)G_HEALTH_ADD)(record + R_HEALTH_OBJ, NULL, 1, -1);
    }
#if MEAL_FOOD > 0
    ((tc1_fn)(UINT_PTR)G_FOOD_ADD)((void *)(UINT_PTR)G_FOOD, NULL, -MEAL_FOOD);
#endif
}

static void look_meal(unsigned char *record) {            /* 0x457D30, its payoff 0x57 by eat() */
    eat(record);
    begin(record, L_MEAL_GO);
    walk_area(record, A_CAMP, 0x64);
    then(record, L_MEAL_AT);
    animate(record, 0x6F);
    wait_for(record, rnd(2) + 2);
    sound_end(record);
    gesture(record, 1, 5);
    animate(record, 0x6F);
    wait_for(record, rnd(2) + 2);
    sound_end(record);
    gesture(record, 1, 5);
    start(record);
}

static void look_devotion(unsigned char *record) {        /* 0x4598A0's praising pose in front of the mud hut */
    begin(record, L_MUD_HUT_GO);
    walk_point(record, 2176 + rnd(96), 1576 + rnd(24), 0x64);
    then(record, L_MUD_HUT_AT);
    gesture(record, 0x1E, 0x10);
    wait_for(record, rnd(3) + 2);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* ---- what is open to a Heathen ---------------------------------------------------------------------------- */

static void look_at_map(void) {
    DWORD now = GetTickCount();
    const unsigned int *cells = (const unsigned int *)(UINT_PTR)G_MAP;
    unsigned int i;
    if (g_areas_known && now - g_areas_at < 2000u) {
        return;
    }
    memset(g_area_seen, 0, sizeof g_area_seen);
    for (i = 0; i < G_MAP_CELLS; ++i) {
        unsigned int area = (cells[i] >> 4) & 0x7FFu;
        g_area_seen[area >> 3] |= (unsigned char)(1u << (area & 7u));
    }
    g_areas_at = now;
    g_areas_known = 1;
}

static int area_drawn(int area) {
    if (area <= 0 || area >= G_AREA_BOXES) {
        return 0;
    }
    look_at_map();
    return (g_area_seen[area >> 3] >> (area & 7)) & 1;
}

/* A built building's walk area with cells on the map, else 0. */
static int building_area(int site) {
    const unsigned char *object = *(unsigned char *const *)(UINT_PTR)(G_SITES + 4u * (unsigned int)site);
    int project, area;
    if (object == NULL) {
        return 0;
    }
    project = i32(object, SITE_PROJECT);
    area = i32(object, SITE_AREA);
    if (project <= 0 || project >= 32 || !puzzle_done(project) || !area_drawn(area)) {
        return 0;
    }
    return area;
}

/* The record the action being started now planned a practice for, else NULL: a child learns only from the outing
   that practices a skill, never from a later unrelated one before the next life unit (Codex, PR #1011). */
static unsigned char *g_planned_now;

static void plan_practice(unsigned char *record, int which) {
    int index = rec_index(record);
    if (index >= 0) {
        g_practice[index] = which + 1;
        g_practice_who[index] = identity(record);
        g_planned_now = record;
    }
}

/* ---- section 5: more of the believers' looks ------------------------------------------------------------- */

static void pose(unsigned char *record, unsigned int adder, int n) {
    ((tc1_fn)(UINT_PTR)adder)(record, NULL, n);
}

static void sound_end(unsigned char *record) {
    ((tc0_fn)(UINT_PTR)G_SOUND_END)(record, NULL);
}

static void effect(unsigned char *record, int a, int b, int c) {
    ((tc3_fn)(UINT_PTR)G_EFFECT)(record, NULL, a, b, c);
}

/* The science lab (the owner, 2026-12-05: researchers at "the research table, the lab and the lab chalkboard"): the
   lab's research look, the Heathens' own stock lab script 0x45A890 (behaviour 0x96, "Researching"; the believers'
   own 0x45A610, behaviour 4, ends at the same table), its first branch with its own odds and durations: the walk to
   the research table (area 0x0D, distance 150) two times in three, else to the equipment spot (0x0E, distance 300);
   hops of 15, 20 and 25; the talking pose 30%; the animation 0x13 60%; pose 0x2C with the animation 0x11 30%; the
   sound 1 with its sparkle (7, -10, -20) or the sound 0x69 at half volume; a hop of 20; the effect (5, -40, -20) with
   pose 0x26 and the animation 0x11, or the effect (7, -30, -30) with pose 0x10; the sound 1 twice or 0x69 twice; then
   its tail: a gesture rand(3) + 1 of animation 0xE, a hop of 10 and a wait of rand(10) + 10 -- without its payoff
   step 0x14 (0x46D972 sends every villager in 0x96 running out of the lab) and its item carry.  Research
   practised. */
static int lab_area(void) {
    int table = area_drawn(A_TABLE), lab = area_drawn(A_LAB);
    if (table && (!lab || rnd(3) < 2)) {
        return A_TABLE;
    }
    return lab ? A_LAB : 0;
}

static void look_lab(unsigned char *record, int area) {
    begin(record, L_LAB_GO);
    walk_area(record, area, area == A_TABLE ? 150 : 300);
    then(record, L_LAB_AT);
    pose(record, G_HOP, 15);
    pose(record, G_HOP, 20);
    pose(record, G_HOP, 25);
    if (rnd(100) < 30) {
        pose(record, G_POSE_TALK, 3);
    }
    if (rnd(100) < 60) {
        animate2d(record, rnd(4) + 5, 0x13);
    }
    if (rnd(100) < 30) {
        pose(record, G_POSE_2E, rnd(4) + 3);
        animate2d(record, rnd(4) + 5, 0x11);
    }
    if (rnd(100) < 50) {
        sound(record, 1, 1.0f);
        effect(record, 7, -10, -20);
    } else {
        sound(record, 0x69, 0.5f);
    }
    pose(record, G_HOP, 20);
    if (rnd(100) < 50) {
        effect(record, 5, -40, -20);
        pose(record, G_POSE_26, rnd(4) + 3);
        animate2d(record, rnd(4) + 5, 0x11);
    } else {
        effect(record, 7, -30, -30);
        pose(record, G_POSE_10, rnd(4) + 3);
    }
    if (rnd(100) < 50) {
        sound(record, 1, 1.0f);
        sound(record, 1, 1.0f);
    } else {
        sound(record, 0x69, 0.5f);
        sound(record, 0x69, 0.5f);
    }
    gesture(record, rnd(3) + 1, 0xE);
    pose(record, G_HOP, 10);
    wait_for(record, rnd(10) + 10);
    sound_end(record);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* The drawing board (the lab chalkboard, where the science proof is): the believers' "Attempting the proof" (0x437F00,
   behaviour 0xAC) look-only, labelled "Researching": its walk to the board's first spot (area 0x58) and three rounds
   of a wait of rand(4) + 3, the chalk sound 0xA5 and a gesture rand(2) + 1 of animation 0xD; its walk to the second
   spot (0x59) and two more rounds (gestures rand(3) + 1) -- without its proof steps (0x4753C0, the payoffs 0x30..0x33):
   the proof, its slots and its puzzle are never touched.  Open with the lab (the Knowing Totem) while both spots are
   drawn.  Research practised. */
static void look_chalkboard(unsigned char *record) {
    int k;
    begin(record, L_CHALKBOARD);
    walk_area(record, A_PROOF_1, 0x64);
    then(record, L_CHALKBOARD);
    for (k = 0; k < 5; ++k) {
        if (k == 3) {
            walk_area(record, A_PROOF_2, 0x64);
        }
        wait_for(record, rnd(4) + 3);
        sound(record, 0xA5, 1.0f);
        gesture(record, rnd(k < 3 ? 2 : 3) + 1, 0xD);
        sound_end(record);
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

static int chalkboard_open(void) {
    return puzzle_done(P_KNOWING) && area_drawn(A_PROOF_1) && area_drawn(A_PROOF_2);
}

static int statue_stage(void) {
    return *(const volatile int *)(UINT_PTR)(G_STATUE + STATUE_STAGE);
}

/* 1 while the statue is carved to its first or second stage, its next one waiting for technology. */
static int statue_unfinished(void) {
    int stage = statue_stage();
    return !puzzle_done(P_IDOL) && (stage == 1 || stage == 2);
}

/* The Believer Idol: the believers' honoring (0x45CB70, behaviour 0xA0), its statue branch with its own counts:
   pose 4 for rand(4) + 5, gestures rand(2) + 4 of animation 2, again, pose 0x2C on 10%, three gestures of
   animation 0xD on 30%, the talking pose -- without its skill check and payoff; Devotion practised (the caller plans
   it).  While the statue is unfinished (stage 1 or 2), as for a believer dropped there with "Villagers Dropped on an
   Unfinished Statue May Honor" (the owner, 2026-11-27: "same skill practice rules apply to heathens with the heathen
   expansion patch too"): one visit in two, of this companion's numbers, they only look at it (the owner, 2026-12-05:
   "Instead of heathens being confused at the unfinished statue they should just look at it": no Confused head
   shakes, no tip, voice or message) -- 0 returned, nothing practised. */
static int look_statue(unsigned char *record, int area) {
    begin(record, L_STATUE_GO);
    walk_area(record, area, 0x64);
    if (statue_unfinished() && rnd(2) == 0) {
        then(record, L_STATUE_LOOK);
        wait_for(record, rnd(5) + 6);
        then(record, L_BACK);
        walk_area(record, A_CAMP, 0x64);
        start(record);
        return 0;
    }
    then(record, L_STATUE_AT);
    pose(record, G_POSE_4, rnd(4) + 5);
    gesture(record, rnd(2) + 4, 2);
    pose(record, G_POSE_4, rnd(4) + 5);
    gesture(record, rnd(2) + 4, 2);
    if (rnd(100) < 10) {
        pose(record, G_POSE_2E, 2);
    }
    if (rnd(100) < 30) {
        gesture(record, 3, 0xD);
    }
    pose(record, G_POSE_TALK, 3);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
    return 1;
}

/* The believers' own leisure (the adult chooser 0x46A3C0's and the leisure chooser 0x46A610's), each the script's
   walks, poses and durations; `kind` the first of its two labels. */
enum { LEISURE_FEET, LEISURE_WASH, LEISURE_RELAX, LEISURE_CLOUDS, LEISURE_LAKE, LEISURE_FALLS, LEISURE_DANCE,
       LEISURE_BATH, LEISURE_COUNT };
static const struct { int going, area; } LEISURE[LEISURE_COUNT] = {
    { L_FEET_GO, 0x73 },               /* 0x459110 Cooling feet in the stream */
    { L_WASH_GO, 0x73 },               /* 0x455B50 Washing up in the stream */
    { L_RELAX_GO, 0x75 },              /* 0x459790 Relaxing */
    { L_CLOUDS_GO, 0x75 },             /* 0x462C00 Watching the clouds */
    { L_LAKE_GO, 0x74 },               /* 0x457E00 Enjoying the lake (The Lake solved, as 0x46AAAE asks) */
    { L_FALLS_GO, 0x7E },              /* 0x45C960 Enjoying the waterfall */
    { L_DANCE_GO, 0x76 },              /* 0x4575D0 Dancing */
    { L_BATH_GO, A_BATH },             /* 0x455CA0 Bathing (behaviour 0x99), in the pools' bathing cells */
};

/* 0x459110's splash block: the splash 0x59, its stop, a gesture, the splash, pose 4, the stop, the splash, a
   gesture, the stop. */
static void feet_block(unsigned char *record) {
    animate(record, 0x59);
    sound_end(record);
    gesture(record, 1, 0);
    animate(record, 0x59);
    pose(record, G_POSE_4, 3);
    sound_end(record);
    animate(record, 0x59);
    gesture(record, 1, 0);
    sound_end(record);
}

static void hops(unsigned char *record, int a, int b, int c) {
    pose(record, G_HOP, a);
    pose(record, G_HOP, b);
    pose(record, G_HOP, c);
}

/* Bathing (0x455CA0; the Heathens' own 0x455960 is the same script, in area 0x7D for a red mask, 0x45598F): its
   walks in the bathing cells `area`, poses, hops and splash effects (0x474F50 only shows particles: 0x473D63 ->
   0x41D460). */
static void bath_steps(unsigned char *record, int area) {
    if (rnd(2) == 0) {
        pose(record, G_POSE_2E, rnd(4) + 2);
    } else {
        hops(record, 10, 20, 30);
    }
    walk_area(record, area, 0x64);
    walk_area(record, area, 0x64);
    if (rnd(2) == 0) {
        pose(record, G_POSE_10, rnd(4) + 2);
        effect(record, 7, -10, 10);
    } else {
        pose(record, G_POSE_TALK, rnd(4) + 2);
    }
    gesture(record, rnd(4) + 2, 0);
    effect(record, 7, -10, 10);
    if (rnd(2) == 0) {
        hops(record, 10, 20, 30);
    } else {
        walk_area(record, area, 0x64);
        gesture(record, rnd(4) + 2, 0);
    }
    walk_area(record, area, 0x64);
    walk_area(record, area, 0x64);
    walk_area(record, area, 0x64);
    if (rnd(2) == 0) {
        pose(record, G_POSE_11, rnd(4) + 2);             /* 0x455E2E / 0x455AFA: pose 0x11, not 0x10 */
        effect(record, 7, -10, 10);
    } else {
        pose(record, G_POSE_26, rnd(4) + 2);
        effect(record, 7, -10, 10);
        effect(record, 5, -30, 10);
    }
}

static void look_leisure(unsigned char *record, int kind) {
    begin(record, LEISURE[kind].going);
    walk_area(record, LEISURE[kind].area, kind == LEISURE_DANCE ? 150 : 0x64);
    then(record, LEISURE[kind].going + 1);
    switch (kind) {
    case LEISURE_FEET:                                    /* 0x459110: two splash blocks, pose 4, gestures */
        feet_block(record);
        walk_area(record, LEISURE[kind].area, 0x64);
        feet_block(record);
        walk_area(record, LEISURE[kind].area, 0x64);
        pose(record, G_POSE_4, 1);
        gesture(record, rnd(7) + 2, 2);
        break;
    case LEISURE_WASH:                                    /* 0x455B50 */
        pose(record, G_POSE_4, 1);
        animate(record, 0x59);
        pose(record, G_POSE_2E, rnd(3) + 1);
        pose(record, G_POSE_4, 1);
        animate(record, 0x59);
        gesture(record, rnd(3) + 1, 0xD);
        animate(record, 0x72);
        gesture(record, 1, 0);
        animate(record, 0x59);
        pose(record, G_POSE_4, rnd(3) + 1);
        if (rnd(2) == 0) {
            animate(record, 0x72);
            pose(record, G_POSE_10, 3);
        } else {
            pose(record, G_POSE_4, 1);
            animate(record, 0x59);
            gesture(record, rnd(2) + 1, 0xD);
        }
        sound_end(record);
        break;
    case LEISURE_RELAX:                                   /* 0x459790 */
        gesture(record, rnd(20) + 20, 2);
        if (rnd(2) == 0) {
            gesture(record, rnd(20) + 20, 9);
        }
        break;
    case LEISURE_CLOUDS:                                  /* 0x462C00 */
        pose(record, G_POSE_29, rnd(30) + 10);
        break;
    case LEISURE_LAKE: {                                  /* 0x457E00: one of six */
        int way = rnd(6);
        if (way == 1 || way == 5) {
            pose(record, G_POSE_4, 1);
        }
        gesture(record, rnd(30) + 10, way <= 1 || way == 5 ? 9 : 2);
        break;
    }
    case LEISURE_FALLS:                                   /* 0x45C960: the dive, then a swim under the falls */
        dive(record, *(const volatile int *)(UINT_PTR)(G_DIVE_FRAMES_FALLS + 4u * (unsigned int)rnd(3)), 1,
             -180 - rnd(20));
        swim(record, rnd(10) + 15, rnd(100) < 10);
        break;
    case LEISURE_DANCE:                                   /* 0x4575D0: the talking pose or pose 0x24, its sound stopped */
        pose(record, rnd(2) == 0 ? G_POSE_TALK : G_POSE_24, rnd(10) + 5);
        sound_end(record);
        break;
    default:
        bath_steps(record, A_BATH);
        break;
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* Swimming in the lake (the believers' behaviour 1, 0x45BF80): area 0x69 or 0x6A (each only while drawn), then one
   swim of rand(10) + 15, a splash 1 in 10. */
static void look_swim(unsigned char *record, int area) {
    begin(record, L_SWIM_GO);
    walk_area(record, area, 0x64);
    then(record, L_SWIM_AT);
    swim(record, rnd(10) + 15, rnd(100) < 10);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* THE HOT SPRINGS (the owner, 2026-12-05: "i want heathens to do soaking in the pools too! and other hot spring
   related actions").  Every believers' action there, read from the stock executable (the pools are drop zone 0x30,
   px 344..895 x 120..311: walk areas 0x7C, the soak cells, and 0x37, the bathing cells), soaking and the pool party
   once the Rainbow Totem (12) is solved, bathing before and after it, each for adults (elders too: the stock game has no elder branch; children never soak or bathe on
   their own, 0x46E3F0):
     Soaking in the pools   behaviour 2, 0x45C000: four times a walk in area 0x7C and a soak (the swim step) of
                            rand(10) + 10 -- its payoff 0x474EF0(0x16) left out: it only counts the villagers in
                            behaviours 2 and 3 for the "Pool Party" achievement (0x46D80A: 25 or more,
                            0x413450(0x3D, +1)), a global award that never counts a Heathen (whose behaviour is the
                            camp's 0x9C), and it gives the soaker nothing (no health, sickness, Faith, skill or
                            store);
     Enjoying a pool party  behaviour 3, 0x45C070: in stock only from a drop once five villagers soak (0x479A7F),
                            then every believer joins; here, a Heathen going to soak while four other Heathens are
                            soaking or partying joins them in the party instead: a walk to area 0x7C at distance 300,
                            then five times a walk in it, a soak of rand(8) + 8, on 70% hops of 10, 20 and 24 and on
                            70% the sound 0x73 (its payoff likewise left out);
     Bathing                behaviour 0x99, 0x455CA0, in the bathing cells (area 0x37): the leisure look above.  The
                            believers' leisure chooser 0x46A610 (its case 4, 0x46A740) tests no like, dislike or
                            weather for it, but the owner's rule does (WATER LIKES): a Heathen who dislikes water
                            (0x25) never bathes, soaks or joins a party, and one who likes it does each about twice
                            as often.  With the totem solved it is 75% bathing to 25%
                            washing in the stream; before, 25% to 75% -- and so for a Heathen, before and after the
                            totem (the owner, 2026-12-06: "Heathens can bathe both before and after the totem"):
                            washing and bathing are one option at the normal weight, the two drawn after it
                            (show()), as the leisure chooser's one case.  With a red mask the Heathens' own bath
                            (a totem action) is in area 0x7D, the leisure bath always in 0x37.
   The soak's payoff, checked in the stock executable: the work dispatcher 0x46CE60's case 0x16 (its jump table
   0x46DEB0) is 0x46D80A..0x46D85B and nothing more -- two counts of the villagers in behaviour 2 and 3 (0x4717A0, on
   the villager table 0x554148) and, at 25 or more, 0x413450(0x3D, 1) on the achievement table 0x4DB358 (string
   0x56E "Pool Party").  No other code tests behaviour 2 or 3, so soaking gives a believer no health, Faith, skill or
   store, and the payoff is left out: a Heathen never earns the player's achievement.
   Not offered: the dye drops (0x434020, "Putting dye in the pools", the Rainbow Totem's puzzle steps), "Curious about
   the pools" (0xC8, only while the totem stands), "Hiding in the water" (0xAA, the Bee Swarm spell's), "Playing a
   joke on the adults" in area 0x4B by the pools (0x15 / 0xA7, a child's) and The Spa (an island event, not an
   action). */
static void look_soak(unsigned char *record, int area) {
    int rounds;
    begin(record, L_POOLS_GO);
    walk_area(record, area, 0x64);
    then(record, L_SOAK_AT);
    for (rounds = 4; rounds > 0; --rounds) {
        swim(record, rnd(10) + 10, 0);
        if (rounds > 1) {
            walk_area(record, area, 0x64);            /* on to another spot in the pools, as the script does */
        }
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

static void look_pool_party(unsigned char *record, int area) {
    int rounds;
    begin(record, L_POOL_PARTY);
    walk_area(record, area, 300);
    then(record, L_POOL_PARTY);
    for (rounds = 5; rounds > 0; --rounds) {
        walk_area(record, area, 0x64);
        swim(record, rnd(8) + 8, 0);
        if (rnd(100) < 70) {
            hops(record, 10, 20, 24);
        }
        if (rnd(100) < 70) {
            sound(record, 0x73, 1.0f);
        }
    }
    sound_end(record);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* Practice at the encampment (section 5's training): each skill's believers' work look, without its payoff. */
static void look_training(unsigned char *record, int which) {
    static const int going[6] = { L_TRAIN_GO_FARMING, L_TRAIN_GO_PARENTING, L_TRAIN_GO_HEALING, L_TRAIN_GO_RESEARCH,
                                  L_TRAIN_GO_BUILDING, L_TRAIN_GO_FARMING };
    begin(record, going[which]);
    walk_area(record, A_CAMP, 0x64);
    then(record, going[which] + 1);
    switch (which) {
    case SKILL_FARMING:                                   /* 0x457C80's tending gestures (animation 0xF) */
        gesture(record, 1, 0xF);
        wait_for(record, 3);
        gesture(record, 1, 0xF);
        break;
    case SKILL_PARENTING:                                 /* 0x456190: the sound 0, gestures of animation 2 */
        animate(record, 0);
        gesture(record, rnd(5) + 2, 2);
        gesture(record, rnd(7) + 2, 2);
        sound_end(record);
        break;
    case SKILL_HEALING:                                   /* 0x45D060: the sound 0x11, waits and gestures */
        animate(record, 0x11);
        wait_for(record, 3);
        gesture(record, 1, 1);
        wait_for(record, 3);
        gesture(record, 1, 1);
        break;
    case SKILL_RESEARCH:                                  /* 0x45A890's poses and sound */
        pose(record, G_POSE_TALK, 3);
        pose(record, G_POSE_2E, rnd(4) + 1);
        animate(record, 1);
        effect(record, 7, -10, -20);
        sound_end(record);
        break;
    default:                                              /* building: 0x463C00's hammering 0x86 and swing; its lumber
                                                             (carry 4) left out: its drop handler is not proven harmless */
        animate(record, 0x86);
        wait_for(record, rnd(3) + 2);
        gesture(record, 1, 1);
        animate(record, 0x1C);
        wait_for(record, rnd(3) + 2);
        gesture(record, 1, 1);
        sound_end(record);
        break;
    }
    start(record);
}

/* THE BELIEVERS' SPOTS (the owner, 2026-12-04: "heathens can go to typical spots to practice their skills.").  Where
   believers practise a skill on their own, in the game's own scripts, look-only (no skill-check or payoff step: the
   skill is this companion's practice, section 1):
     Healing   "Studying medicine" (behaviour 0x65, 0x4552A0), the healer's job when nobody is sick once the Pain
               Totem (11) is solved (0x46CD24..0x46CD42): the walk to area 0x24, then between 0x24 and 0x25 (the
               hospital) with pose 4 and gestures of animation 0x10; the herbs it carries and drops (0x474D80 /
               0x474DE0) are left out;
     Building  "Doing exercise" (behaviour 0x4E, 0x456E50, from the adult chooser 0x46A839 / 0x46AA13): its laps
               through areas 0x82, 0x27, 0x73, 0x83, 0x45 and 0x73 at distance 0x12C with its stretch (type 0x2E)
               between them and its closing poses; the other half of that script, which carries a rock (item 1) and
               puts it down, is left out.
   Parenting is practised at the Love Shack, by a story to a Heathen child (the believers' story, 0x443F18:
   behaviours 0x3B / 0x3C; look_story) and by an embrace (look_embrace), never at the nursery (adults never go
   there: the owner, 2026-11-26).  Neither route goes near the granary or food bin (area 5) or the Mausoleum (0x38,
   0x7B). */
#define A_MEDICINE 0x24

static void look_medicine(unsigned char *record) {
    int rounds;
    begin(record, L_MEDICINE_GO);
    walk_area(record, A_MEDICINE, 0x64);
    then(record, L_MEDICINE_AT);
    for (rounds = 3; rounds > 0; --rounds) {             /* 0x4552A0: three rounds, a wait of rand(8) + 3 each */
        pose(record, G_POSE_4, 1);
        walk_area(record, rnd(100) < 50 ? A_MEDICINE : A_HOSPITAL, 0x64);
        wait_for(record, rnd(8) + 3);
        if (rnd(100) < 25) {
            gesture(record, rnd(4) + 2, 0x10);
        }
        if (rnd(100) < 15) {
            pose(record, G_POSE_4, 2);
        }
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

static int medicine_open(void) {
    /* every area the route goes to is drawn on the map */
    return puzzle_done(P_PAIN) && area_drawn(A_MEDICINE) && area_drawn(A_HOSPITAL) && !in_use(A_MEDICINE)
        && !in_use(A_HOSPITAL);
}

static const int EXERCISE_LAPS[6] = { 0x82, 0x27, 0x73, 0x83, 0x45, 0x73 };

static int exercise_open(void) {
    int k;
    for (k = 0; k < 6; ++k) {
        if (!area_drawn(EXERCISE_LAPS[k]) || in_use(EXERCISE_LAPS[k])) {
            return 0;                                     /* every lap's area, free of believers */
        }
    }
    return 1;
}

static void look_exercise(unsigned char *record) {
    int k;
    begin(record, L_EXERCISE_GO);
    walk_area(record, EXERCISE_LAPS[0], 0x12C);
    then(record, L_EXERCISE_AT);
    pose(record, G_POSE_EXERCISE, 3);
    for (k = 1; k < 6; ++k) {
        walk_area(record, EXERCISE_LAPS[k], 0x12C);
        pose(record, G_POSE_EXERCISE, 3);
    }
    walk_area(record, 0x73, 0x12C);                      /* 0x456E50's end: back to 0x73, its stretch, pose 0x24, */
    pose(record, G_POSE_EXERCISE, 3);                     /* two hops of 15 and the talking pose (no skill check) */
    pose(record, G_POSE_24, 1);
    pose(record, G_HOP, 15);
    pose(record, G_HOP, 15);
    pose(record, G_POSE_TALK, 3);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* BUILDING PRACTICE (the owner, 2026-12-05: "Builders practice at huts, the mud hut and totems"), each the believers'
   or the Heathens' own look there, never its build, payoff, lumber or skill-check step (building huts and building
   projects stay the believers'), Building practised:
     a hut         "Examining the hut" (behaviour 0x35, 0x463E80): the walk to a built hut's area (the sites of
                   0x4CBDC0: CHouse1..3, the Clothing Hut, the Love Shack, the Nursery Hut, each only once built and
                   drawn), then twice gestures (2, 1), (2, 0), (2, 1), (2, 0);
     the mud hut   "Fixing up the mud hut" (behaviour 0xD8, 0x459ED0; Guardians of Isola Rewrite shows its own words
                   for it): the walk to area 0x86 at distance 300, gesture (3, 0xE), then its adult half A -- a wait
                   of rand(4) + 3, pose 4, hops of 10, 20 and 20, pose 0x26 for rand(4) + 3, a wait of rand(3) + 3,
                   the talking pose for rand(3) + 3 -- without its payoff 0x50 (The Last Heathen's puzzle step);
     a totem       "Repairing a totem" (the Heathens' own 0x433020, behaviour 0x91): while the totem stands (its
                   puzzle unsolved: the Hungry Totem 3, area 0x31; the Knowing Totem 4, 0x32; the Blocking Totem 7,
                   0x35; the Pain Totem 11, 0x34; the Rainbow Totem 12, 0x49), the walk there and waits of 3 between
                   walks about it -- without its lumber (carry 4) and its payoff 0x24, which would undo the believers'
                   work on the Blocking Totem (0x433340).  Tearing a totem down is the believers' alone. */
static const struct { int puzzle, area; } TOTEMS[5] = {
    { 3, 0x31 }, { P_KNOWING, 0x32 }, { 7, 0x35 }, { P_PAIN, 0x34 }, { P_RAINBOW, 0x49 }
};

static void look_hut(unsigned char *record, int area) {
    int k;
    begin(record, L_HUT);
    walk_area(record, area, 0x64);
    then(record, L_HUT);
    for (k = 0; k < 2; ++k) {
        gesture(record, 2, 1);
        gesture(record, 2, 0);
        gesture(record, 2, 1);
        gesture(record, 2, 0);
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

static void look_fix_mud_hut(unsigned char *record) {
    begin(record, L_MUD_HUT_FIX);
    walk_area(record, A_MUD_HUT, 300);
    then(record, L_MUD_HUT_FIX);
    gesture(record, 3, 0xE);
    wait_for(record, rnd(4) + 3);
    walk_area(record, A_MUD_HUT, 0x64);
    pose(record, G_POSE_4, rnd(3) + 1);
    walk_area(record, A_MUD_HUT, 0x64);
    hops(record, 10, 20, 20);
    walk_area(record, A_MUD_HUT, 0x64);
    pose(record, G_POSE_26, rnd(4) + 3);
    wait_for(record, rnd(3) + 3);
    walk_area(record, A_MUD_HUT, 0x64);
    pose(record, G_POSE_TALK, rnd(3) + 3);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

static void look_fix_totem(unsigned char *record, int area) {
    begin(record, L_TOTEM_FIX);
    walk_area(record, area, 0x64);
    then(record, L_TOTEM_FIX);
    wait_for(record, 3);
    walk_area(record, area, 0x64);
    wait_for(record, 3);
    walk_area(record, area, 0x64);
    wait_for(record, 3);
    gesture(record, 1, 1);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* POLISH THE TRIBUTE STATUE (the owner, 2026-12-07: "once the tribute statue is finished people with building skill
   can polish the statue for practice"; with this row, Heathens get it too as a look-only show action).  Only while
   "VVFP Statue Polishing.dll" (the "Polish the Tribute Statue" row) is installed, asked through its export.  The
   believers' "Polishing the statue" (0x455020, behaviour 0x9D): three rounds of the walk to the statue (area 0x36,
   distance 100), pose 0x2A (0x474BF0) for rand(3) + 3 and "Wiping" (0x4753C0, the animation the game finds by that
   name, the string at 0x4996F0) rand(3) + 3 times; then two more walks with pose 0x2A, a walk and a wait of
   rand(3) + 3 -- without its Building practice step 0x474780(4): the caller plans Building practice as for every
   Heathen building visit.  Labeled "Practicing Building".  A Heathen who dislikes Rocks (0x0F) goes on a draw of 16
   in 100, the believers' own rule. */
#define A_POLISH 0x36
#define G_POSE_2A 0x474BF0u            /* type 0x2A, (n): polishing's pose (0x455092) */
#define G_ANIM_NAMED 0x4753C0u         /* (count, const char *name, flag byte, float); ret 0x10: 0x475350 by name */
#define G_WIPING_NAME 0x4996F0u        /* "Wiping" */
#define DISLIKE_ROCKS 0x0F

typedef int (__stdcall *polishing_installed_fn)(void);
typedef void (__fastcall *named_anim_fn)(void *self, void *unused_edx, int count, const char *name, int flag,
                                         float speed);

static int polishing_on(void) {
    static polishing_installed_fn installed;
    static int looked;
    if (!looked) {
        HMODULE polishing = GetModuleHandleA("VVFP Statue Polishing.dll");
        if (polishing == NULL) {
            return 0;                   /* not loaded (yet): asked again next time */
        }
        looked = 1;
        installed = (polishing_installed_fn)(void *)GetProcAddress(polishing, "VvfpStatuePolishingInstalled");
    }
    return installed != NULL && installed() != 0;
}

static int polish_open(const unsigned char *record) {
    if (!puzzle_done(P_IDOL) || !area_drawn(A_POLISH) || in_use(A_POLISH) || !polishing_on()) {
        return 0;
    }
    return !prefers(record, R_DISLIKES, DISLIKE_ROCKS) || rnd(100) <= 15;
}

static void look_polish(unsigned char *record) {
    int k;
    begin(record, L_TRAIN_GO_BUILDING);
    walk_area(record, A_POLISH, 0x64);
    then(record, L_TRAIN_AT_BUILDING);
    for (k = 0; k < 3; ++k) {
        walk_area(record, A_POLISH, 0x64);
        pose(record, G_POSE_2A, rnd(3) + 3);
        ((named_anim_fn)(UINT_PTR)G_ANIM_NAMED)(record, NULL, rnd(3) + 3, (const char *)(UINT_PTR)G_WIPING_NAME, 0,
                                                0.0f);
    }
    walk_area(record, A_POLISH, 0x64);
    pose(record, G_POSE_2A, rnd(3) + 3);
    walk_area(record, A_POLISH, 0x64);
    pose(record, G_POSE_2A, rnd(3) + 3);
    walk_area(record, A_POLISH, 0x64);
    wait_for(record, rnd(3) + 3);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* A building place open to a builder now: a built hut, the mud hut, a standing totem or (above) the finished statue to
   polish, at random among those drawn on the map.  0 none; else *kind 0 a hut, 1 the mud hut, 2 a totem, 3 the
   statue. */
static int build_place(const unsigned char *record, int *kind) {
    int areas[6 + 1 + 5 + 1], kinds[6 + 1 + 5 + 1], n = 0, site, k, a;
    for (site = 0; site < 6; ++site) {
        if ((a = building_area(site)) != 0) {
            areas[n] = a;
            kinds[n++] = 0;
        }
    }
    if (area_drawn(A_MUD_HUT)) {
        areas[n] = A_MUD_HUT;
        kinds[n++] = 1;
    }
    for (k = 0; k < 5; ++k) {
        if (!puzzle_done(TOTEMS[k].puzzle) && area_drawn(TOTEMS[k].area)) {
            areas[n] = TOTEMS[k].area;
            kinds[n++] = 2;
        }
    }
    if (polish_open(record)) {
        areas[n] = A_POLISH;
        kinds[n++] = 3;
    }
    if (n == 0) {
        return 0;
    }
    k = rnd(n);
    *kind = kinds[k];
    return areas[k];
}

static void look_build(unsigned char *record, int area, int kind) {
    if (kind == 0) {
        look_hut(record, area);
    } else if (kind == 1) {
        look_fix_mud_hut(record);
    } else if (kind == 3) {
        look_polish(record);
    } else {
        look_fix_totem(record, area);
    }
}

/* THE TOTEMS' OWN ACTIONS GO ON (the owner, 2026-12-05: "Totem actions (e.g. health chanting at the hospital)
   continue after the totems are destroyed, at 25-30% of their earlier rate, even if believers are there").  In the
   stock game the Heathen AI 0x46E9E0 gives each totem's Heathens its action only while the totem stands, then
   reassigns them (0x469F20; the role chain 0x46EB03..0x46EEA2).  Once a totem is down, any ordinary adult Heathen
   (not retired) takes one of its actions on TOTEM_RATE percent (27) of the share of the tribe that did it in the
   stock camp (the new game's 28 camp Heathens, 0x4249B0: role 4 x2, 5 x2, 1 x3), each look-only, the Heathens' own
   script without its payoff -- the totems' activities only:
     the Pain Totem (11)     "Health chanting" (0x455580, behaviour 0x67, role 4): a walk to area 0x1F, 0x24 or
                             0x25 (the hospital's), hops, pose 4, gestures of animations 0xD, 0xA, 0xC and 0xB,
                             twice, hops;
     the Rainbow Totem (12)  "Bathing" (0x455960, behaviour 0x98, role 5): the bath above;
     the Hungry Totem (3)    "Devouring noni" (0x4579C0, behaviour 0x97, role 1) at the noni (area 0x1A): gestures of
                             animation 0xF, a wait of 3 and the eating sound 0x6F -- without its payoff 0x53, which
                             takes noni from the village (0x46DA2D).
   NO DUTIES (the owner, 2026-12-06: "after a totem's puzzle is solved, heathens no longer need to guard the place
   associated with them or repair the totem or things like that"): never "Guarding a totem" (0x462F40 / 0x463010,
   behaviours 0x92 / 0x93), "Guarding the noni" (0x4630E0, 0x8A) or "Guarding the lab" (0x463140, 0x8B) once the
   Hungry (3) or Knowing (4) Totem is solved -- before it, the stock Heathen AI's guards are untouched -- and never
   the Heathens' "Repairing a totem" job (0x91; BUILDING PRACTICE's look at a totem only while it stands) or
   "Burying the mausoleum" (0x9A): their payoffs undo the believers' puzzles. */
#define TOTEM_RATE 27
#define TOTEM_TRIBE 28
enum { TA_CHANT, TA_BATH, TA_DEVOUR, TA_COUNT };
static const struct { int puzzle, share; } TOTEM_ACTS[TA_COUNT] = {
    { P_PAIN, 2 }, { P_RAINBOW, 2 }, { 3, 3 }
};

static void look_totem_act(unsigned char *record, int act) {
    static const int chant_areas[3] = { 0x1F, 0x24, A_HOSPITAL };
    int k, area;
    switch (act) {
    case TA_CHANT:
        begin(record, L_CHANT);
        walk_area(record, chant_areas[rnd(3)], 0x64);
        then(record, L_CHANT);
        hops(record, -1, 0xF, 0x19);
        for (k = 0; k < 2; ++k) {
            pose(record, G_POSE_4, k == 0 ? 2 : 1);
            gesture(record, 1, 0xD);
            pose(record, G_HOP, -1);
            gesture(record, 1, 0xA);
            pose(record, G_HOP, -1);
            gesture(record, 1, 0xC);
            pose(record, G_POSE_4, 1);
            gesture(record, 1, 0xB);
        }
        hops(record, -1, 0xF, 0x19);
        break;
    case TA_BATH:
        begin(record, L_HEATHEN_BATH);
        area = record[R_RED] && !masks_blue() ? A_BATH_RED : A_BATH;   /* 0x455986..0x45599D; MASKS AFTER... */
        walk_area(record, area, 0x64);
        then(record, L_HEATHEN_BATH);
        bath_steps(record, area);
        break;
    default:                                              /* TA_DEVOUR */
        begin(record, L_DEVOUR);
        walk_area(record, A_NONI, 0x64);
        then(record, L_DEVOUR);
        gesture(record, 1, 0xF);
        wait_for(record, 3);
        sound(record, 0x6F, 1.0f);
        gesture(record, 1, 0xF);
        sound_end(record);
        break;
    }
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
}

/* One pick's roll for the totems' actions: the action, or -1. */
static int totem_act(void) {
    int draw = rnd(100 * TOTEM_TRIBE), k;
    for (k = 0; k < TA_COUNT; ++k) {
        int chance = TOTEM_RATE * TOTEM_ACTS[k].share;    /* in hundredths of a percent of the tribe's picks */
        if (draw < chance) {
            return puzzle_done(TOTEM_ACTS[k].puzzle) ? k : -1;
        }
        draw -= chance;
    }
    return -1;
}

/* A chat (0x4598A0): the partner -- always another Heathen (the owner, 2026-12-05: "unconverted heathens should
   only interact with other heathens, like chatting telling jokes or stories") -- stops and takes the listening pose
   (gesture 0x1E of animation 0x10); the Heathen walks up to them (+0x14, +0x4B, distance 150), waits rand(5) + 4,
   then on 20% gestures 4 of animation 0xF, else the four-field gesture (4, 0, 3, 0) of 0x474370, and waits
   rand(5) + 4 twice, as the believers' script does.  The label names the partner (social_label).  Neither's Faith,
   skills or anything else changes. */
static void look_chat(unsigned char *record, unsigned char *partner) {
    int spot[2], talk = rnd(7);
    int *at = ((position_fn)(UINT_PTR)G_POSITION)(partner, NULL, spot);
    int x = at[0], y = at[1];
    ((tc0_fn)(UINT_PTR)G_STOP)(partner, NULL);
    *(int *)(partner + R_BEHAVIOUR) = CAMP_WANDER;
    gesture(partner, 0x1E, 0x10);
    start(partner);
    begin_with(record, social_label(TALK_TEXTS[talk], TALK_JOIN[talk], partner));
    walk_point(record, x + 0x14, y + 0x4B, 0x96);
    wait_for(record, rnd(5) + 4);
    if (rnd(100) < 20) {
        gesture(record, 4, 0xF);
    } else {
        gesture4(record, 4, 0, 3, 0);
    }
    wait_for(record, rnd(5) + 4);
    wait_for(record, rnd(5) + 4);
    start(record);
}

/* STORIES TO THE CHILDREN (the owner, 2026-12-05: "Parents tell stories to children", "Stories to adults and
   children"; an adult's story is the talk's "Telling a story", above).  The believers' story (the drop handler
   0x443EC4..0x443F79: an adult given behaviour 0x3B, the child 0x3C), each its own script, look-only: the teller
   (0x457190, "Telling a story") walks to area 0x26 at distance 150, gestures (3, 2) and (3, 0xE), waits rand(8) + 3,
   gestures rand(3) + 1 of animations 0xC, 0xB, 0xE and 0xB, walks in area 0x26 again, waits rand(8) + 3 and
   gestures rand(5) + 3 of animation 0 -- its three skill checks left out (the teller's Parenting is this
   companion's practice); the child (0x4572E0, "Listening to a story") walks to area 0x27 beside them at distance 300
   and listens: ten of the script's five poses at random.  Only another Heathen, a child. */
static void look_story(unsigned char *teller, unsigned char *child) {
    int k;
    begin_with(child, label(L_LISTEN));
    walk_area(child, A_STORY_LISTEN, 300);
    for (k = 0; k < 10; ++k) {
        switch (rnd(5)) {
        case 0: gesture4(child, rnd(10) + 8, 0, 0, -2); break;
        case 1: pose(child, G_HOP, -1); pose(child, G_HOP, -1); gesture4(child, rnd(5) + 5, 0, 0, -2); break;
        case 2: gesture(child, rnd(5) + 5, 0xA); break;
        case 3: gesture(child, rnd(3) + 2, 2); break;
        default: gesture(child, rnd(5) + 5, 0xF); break;
        }
    }
    start(child);
    begin_with(teller, social_label(0x18E, JOIN_TO, child));
    walk_area(teller, A_STORY_TELL, 150);
    gesture(teller, 3, 2);
    gesture(teller, 3, 0xE);
    wait_for(teller, rnd(8) + 3);
    gesture(teller, rnd(3) + 1, 0xC);
    gesture(teller, rnd(3) + 1, 0xB);
    gesture(teller, rnd(3) + 1, 0xE);
    gesture(teller, rnd(3) + 1, 0xB);
    walk_area(teller, A_STORY_TELL, 100);
    wait_for(teller, rnd(8) + 3);
    gesture(teller, rnd(5) + 3, 0);
    then(teller, L_BACK);
    walk_area(teller, A_CAMP, 0x64);
    start(teller);
}

/* THE EMBRACE (the owner, 2026-12-05: Parenting "with any Heathen of the opposite sex aged 18-49, about 20% of
   parenting picks being an embrace that follows the Heathen conception rule").  Look-only, the believers' own: the
   partner waits (behaviour 6's look, 0x45CFD0: gesture 0x3C of animation 0), the seeker walks to the partner's spot
   +10 down at distance 300 (as heathen_tribe.inc's look_embrace_walk) and gestures (1, 0) -- never the embrace step
   0x474CE0, whose runner 0x4689A0 makes the believers' checks and conception.  Who may embrace whom is "VVFP Heathen
   Aging.dll"'s own rule (VvfpHeathenAgingMayEmbrace: the couple and kinship rules, a woman who could conceive), and
   the conception is only ever its births' timer's: while this embrace lasts, VvfpHeathenLifeEmbracing tells it who
   embraces whom, so a due conception prefers this pair (heathen_evo.h section 3).  An embrace never adds one. */
static void look_embrace(unsigned char *seeker, unsigned char *partner) {
    int spot[2];
    int *at = ((position_fn)(UINT_PTR)G_POSITION)(partner, NULL, spot);
    int x = at[0], y = at[1];
    ((tc0_fn)(UINT_PTR)G_STOP)(partner, NULL);
    *(int *)(partner + R_BEHAVIOUR) = CAMP_WANDER;
    put_doing(partner, label(L_WAIT_EMBRACE));
    gesture(partner, 0x3C, 0);
    start(partner);
    begin_with(seeker, social_label(0x193, JOIN_NONE, partner));
    y += 10;
    rg_reachable_goal(&RG_VV5, seeker, &x, &y);         /* a blocked spot: the nearest reachable one beside it */
    walk_point(seeker, x, y, 300);
    gesture(seeker, 1, 0);
    wait_for(seeker, 3);
    gesture(seeker, 1, 0);
    start(seeker);
}

/* A child's find (the believer children's pick-up, 0x45BAB0 / 0x45BBF0: pose 4, the pick-up sound 0x18, carry the
   item): a mushroom or a collectible of any kind, carried to the encampment and set down there.
   FLAVOUR ONLY: nothing is taken off the map, nothing is counted or collected, nothing is made.  The carry step
   (0x474D80 -> 0x466420) would ask the pick-up listeners (0x413750 -> vf0 0x413DC0, which removes the nearest item of
   that kind within 1,000 pixels); the guard at 0x466434 (pretend_pickup) answers "yes" for it without asking.
   SOMETIMES NOTHING (the owner, 2026-12-06: "sometimes heathen children find mushrooms/collectibles, sometimes not
   when they do their action. (cosmetic only)"): FIND_PERCENT of the trips find something; the rest walk there, search
   (the search pose only: no pick-up animation, carry or sound) and walk back empty-handed, and return 0, so no
   pretend find is queued (g_flavour_item stays 0: clear_flavour() and pretend_pickup() leave a 0 alone).  The
   stock odds cannot be read from the game: the believer children's search (0x456C10, behaviour 0x4C) rolls nothing
   for a find -- it only walks areas 0x4C / 0x51 with poses (0x474970) -- and a pick-up is a separate behaviour
   (0x23 / 0x24: 0x45BAB0 / 0x45BBF0, registered at 0x4640E9 / 0x4640F5) started only when a real item lies there.
   A pretend find has no real item, so it is 50%. */
#define FIND_PERCENT 50
#define ITEM_LAB_FIRST 0x50            /* 0x50..0x67 science items (0x45BC5D), 0x68..0x7F relics (0x45BC44) */
#define ITEM_RELIC_FIRST 0x68
#define ITEM_MUSHROOM 0x80             /* 0x80 a mushroom, 0x81 a rare one, 0x82 the golden mushroom (0x4136E6) */
static int look_find(unsigned char *record, int area) {
    int kind = rnd(5), item, going, first;
    switch (kind) {
    case 0: item = ITEM_MUSHROOM; first = L_FIND_MUSHROOM; break;
    case 1: item = ITEM_MUSHROOM + 1; first = L_FIND_RARE; break;
    case 2: item = ITEM_MUSHROOM + 2; first = L_FIND_GOLDEN; break;
    case 3: item = ITEM_LAB_FIRST + rnd(ITEM_RELIC_FIRST - ITEM_LAB_FIRST); first = L_FIND_LAB; break;
    default: item = ITEM_RELIC_FIRST + rnd(ITEM_MUSHROOM - ITEM_RELIC_FIRST); first = L_FIND_RELIC; break;
    }
    going = kind <= 2 ? L_FIND_GO_MUSHROOMS : L_FIND_GO_COLLECTIBLES;
    begin(record, going);
    walk_area(record, area, 0x64);
    if (rnd(100) >= FIND_PERCENT) {                       /* nothing found: the search, then back */
        pose(record, G_POSE_4, rnd(3) + 1);
        then(record, L_BACK);
        walk_area(record, A_CAMP, 0x64);
        start(record);
        return 0;
    }
    then(record, first);
    pose(record, G_POSE_4, rnd(3) + 1);                  /* (the believers' carry(-1) first is left out: it would
                                                             hand a real carried item to its drop handler) */
    pose(record, G_POSE_4, 1);
    animate(record, 0x18);
    carry(record, item);
    sound_end(record);
    then(record, first + 1);
    walk_area(record, A_CAMP, 0x64);
    then(record, first + 2);
    animate(record, 0x0B);
    pose(record, G_POSE_4, 2);
    sound_end(record);
    /* NO drop step: the game's drop (0x474DE0) hands the carried item to its release listener, and with "Collectibles
       Stay Collected" that listener credits an item anywhere, not only in its delivery areas -- a pretend find would
       become a real one (Codex, PR #899).  The set-down pose above is the look; the carry is cleared without any
       dispatch (R_CARRY = -1) by clear_flavour() when the queue ends and the picker is next called. */
    start(record);
    return item;
}

/* ---- section 5: training (the owner, 2026-11-27: "the untrained heathens should be allowed to choose a skill
   and practice it and eventually master them (same rate as believers, always evenly-distributed)") ---------- */

#define TRAINED 20                     /* the Details screen's first level above "Untrained" (0x41C680: 20) */
#define TR_MAGIC 0x31534856u           /* 'VHS1' ('VHT1' is the Heathen Tribe file's, PR #896) */
#define TR_VERSION 1u
#define TR_HEADER 20u
#define TR_MAX 256
#define TR_WRITE_MS 1000u
#define TR_RESERVE ((int)sizeof(".unreadable-4294967295-999"))
static struct { unsigned int identity, skill; } g_train[TR_MAX];
static int g_train_count;
static int g_train_slot;
static int g_train_blocked;
static int g_train_dirty;
static DWORD g_train_synced_at;
static vv_sidecar_gate g_train_gate;
static unsigned int g_train_buffer[(TR_HEADER + TR_MAX * 8u) / 4u + 1u];

/* <Documents>\LDW\<exe>\Virtual Villagers Fun Patcher\Save <S>\Data\Heathen Training\Heathen Training - Save <S>.dat
   (the layout "VVFP Heathen Aging.dll" uses for its files). */
/* Its real length measured (save_data_path.h: a fixed-slack guess refused long save folders, e.g. the 256 build's under
   OneDrive Documents -- the owner, 2026-12-07). */
static int train_path(int slot, char *out, int make) {
    return vv_save_data_path(slot, "Heathen Training", "Heathen Training - Save %d.dat", TR_RESERVE, make, out);
}

static int valid_training(const unsigned char *data, DWORD len, void *ctx) {
    const unsigned int *u = (const unsigned int *)data;
    unsigned int count, i;
    if (len < TR_HEADER || u[0] != TR_MAGIC || u[1] != TR_VERSION || u[2] != (unsigned int)HL_GAME
        || u[4] != (unsigned int)*(const int *)ctx) {
        return 0;
    }
    count = u[3];
    if (count > TR_MAX || len != TR_HEADER + count * 8u) {
        return 0;
    }
    for (i = 0; i < count; ++i) {
        if (u[5 + i * 2] == 0u || u[6 + i * 2] > (unsigned int)SKILL_DEVOTION) {
            return 0;
        }
    }
    return 1;
}

static void train_read(int slot) {
    char path[MAX_PATH];
    DWORD got = 0;
    int status;
    g_train_count = 0;
    g_train_dirty = 0;
    vv_sidecar_gate_bind(&g_train_gate, slot);
    g_train_blocked = 0;
    if (!train_path(slot, path, 0)) {
        vv_sidecar_gate_block(&g_train_gate);
        g_train_blocked = 1;
        return;
    }
    status = vv_sidecar_load(&g_train_gate, path, (unsigned char *)g_train_buffer, sizeof g_train_buffer, &got,
                             valid_training, &slot);
    g_train_blocked = status == VV_SIDECAR_LOAD_BLOCKED;
    if (status == VV_SIDECAR_LOAD_VALID) {
        g_train_count = (int)g_train_buffer[3];
        memcpy(g_train, g_train_buffer + 5, 8u * (size_t)g_train_count);
    }
    g_train_synced_at = GetTickCount() - TR_WRITE_MS;
}

static int train_find(unsigned int who) {
    int i;
    for (i = 0; i < g_train_count; ++i) {
        if (g_train[i].identity == who) {
            return i;
        }
    }
    return -1;
}

static void train_drop_at(int at) {
    memmove(&g_train[at], &g_train[at + 1], sizeof g_train[0] * (size_t)(g_train_count - at - 1));
    --g_train_count;
    g_train_dirty = 1;
}

/* Entries of identities no living Heathen holds now (dead, gone, joined the tribe) are dropped before a write. */
static void train_prune(void) {
    int k;
    for (k = g_train_count; k-- > 0;) {
        unsigned int i;
        int alive = 0;
        for (i = 0; i < g_slots && !alive; ++i) {
            const unsigned char *r = rec_at((int)i);
            alive = heathen(r) && identity(r) == g_train[k].identity;
        }
        if (!alive) {
            train_drop_at(k);
        }
    }
}

/* `pruned`: drop the entries no living Heathen holds -- only while the villager table is this slot's own village.
   On a switch of save slot the table already holds the NEW village, so the last slot's table is written as it is,
   unpruned and without waiting for the write throttle, or its choices would be lost (Codex, PR #899). */
static void train_write_as(int pruned, int now) {
    unsigned int header[5];
    const void *parts[2];
    DWORD sizes[2];
    char path[MAX_PATH];
    if (!g_train_dirty || g_train_slot == 0 || g_train_blocked || !vv_sidecar_gate_ready(&g_train_gate, g_train_slot)
        || (!now && GetTickCount() - g_train_synced_at < TR_WRITE_MS) || !train_path(g_train_slot, path, 1)) {
        return;
    }
    if (pruned) {
        train_prune();
    }
    g_train_synced_at = GetTickCount();
    header[0] = TR_MAGIC;
    header[1] = TR_VERSION;
    header[2] = (unsigned int)HL_GAME;
    header[3] = (unsigned int)g_train_count;
    header[4] = (unsigned int)g_train_slot;
    parts[0] = header;
    sizes[0] = sizeof header;
    parts[1] = g_train;
    sizes[1] = (DWORD)(8u * (size_t)g_train_count);
    if (vv_sidecar_publish(&g_train_gate, path, parts, sizes, g_train_count > 0 ? 2 : 1)) {
        g_train_dirty = 0;
    }
}

static void train_write(void) {
    train_write_as(1, 0);
}

/* The game's save slot now (its save manager's field): a new slot writes the last one's file first (unpruned: the
   table is the new village's) and reads its own; a read that found the file locked is tried again once the gate's
   throttle lets it (Codex, PR #899), as the other sidecar readers do; then the file is kept up to date. */
static void train_sync(void) {
    int slot = vv_game_save_slot(HL_GAME);
    if (slot != g_train_slot) {
        train_write_as(0, 1);
        g_train_slot = slot;
        g_train_count = 0;
        if (slot != 0) {
            train_read(slot);
        }
    } else if (slot != 0 && g_train_blocked && !vv_sidecar_gate_throttled(&g_train_gate)) {
        train_read(slot);
    }
    train_write();
}

/* "Always evenly-distributed": the unmastered skill of the record's that the fewest living Heathens are training,
   ties at random; -1 when every skill is mastered. */
static int train_choose(const unsigned char *record) {
    int counts[6] = { 0, 0, 0, 0, 0, 0 }, best = -1, ties = 0, k, i;
    for (i = 0; i < g_train_count; ++i) {
        counts[g_train[i].skill] += 1;
    }
    for (k = 0; k < 6; ++k) {
        if (skill(record, k) >= 100.0f) {
            continue;
        }
        if (best < 0 || counts[k] < counts[best]) {
            best = k;
            ties = 1;
        } else if (counts[k] == counts[best] && rnd(++ties) == 0) {
            best = k;
        }
    }
    return best;
}

static int untrained(const unsigned char *record) {
    int k;
    for (k = 0; k < 6; ++k) {
        if (skill(record, k) >= (float)TRAINED) {
            return 0;
        }
    }
    return 1;
}

/* At each unit of an ordinary adult Heathen who is not sick: an untrained one chooses a skill; one who has mastered
   theirs chooses the next; one with every skill mastered is done. */
static void train_update(const unsigned char *record) {
    unsigned int who = identity(record);
    int at = train_find(who), next;
    if (g_train_slot == 0 || g_train_blocked) {
        return;                                           /* no file to keep it in: nobody chooses */
    }
    if (at >= 0 && skill(record, (int)g_train[at].skill) < 100.0f) {
        return;
    }
    if (at < 0 && !untrained(record)) {
        return;
    }
    if (at >= 0) {
        train_drop_at(at);
    }
    next = train_choose(record);
    if (next >= 0 && g_train_count < TR_MAX) {
        g_train[g_train_count].identity = who;
        g_train[g_train_count].skill = (unsigned int)next;
        ++g_train_count;
        g_train_dirty = 1;
    }
}

/* The skill the record is training, or -1. */
static int training(const unsigned char *record) {
    int at = train_find(identity(record));
    return at >= 0 ? (int)g_train[at].skill : -1;
}

/* ---- section 5: the pace (the owner, 2026-11-28: "heathens shouldn't all en-masse do a single action or stay in
   the encampment all the time. just occasional walking and doing stuff per heathen") ------------------------- */

enum { ACT_NONE, ACT_NONI, ACT_CROPS, ACT_FISH, ACT_POOLS, ACT_STATUE, ACT_LAB, ACT_LOVE, ACT_CLOTHING, ACT_MEAL,
       ACT_MUD_HUT, ACT_CHAT, ACT_BUILD, ACT_LEISURE, ACT_TRAINING = ACT_LEISURE + LEISURE_COUNT,
       ACT_FIND, ACT_NURSERY, ACT_SWIM, ACT_MEDICINE, ACT_EXERCISE, ACT_CHALKBOARD, ACT_EMBRACE, ACT_STORY,
       ACT_LISTEN, ACT_TOTEM, ACT_PARTY, ACT_ELDER_STORY, ACT_GATHERING, ACT_FAMILY, ACT_LEARN, ACT_MOURN, ACT_REST,
       ACT_COUNT };

static int g_option_away_max, g_option_same_max, g_option_cooldown, g_option_out_percent;

/* THE TIME OUT (the owner, 2026-12-04: "75% of the time is spent at their camp, 25% they are out doing things",
   "even once the totems are torn down and puzzles solved").  Each Heathen's own time is measured on the real clock
   (GetTickCount) at every pick and at every pass of Heathen Aging's life tick (VvfpHeathenLifeUnit, idle passes
   included), so an outing longer than SHARE_STEP_MS is still counted in full; one gap counts at most SHARE_STEP_MS,
   so a load or the menu is not counted, and nothing is counted while the game is paused (paused()).  It counts as
   away while their last look left the encampment, else at the camp, over about the last SHARE_WINDOW_MS of play (both halved when the sum passes it).  At a pick a Heathen goes out while their share
   away is under out_percent() -- Normal 25, Quiet 15, Lively 35, or the options file's out_percent -- else stays at
   the camp: the camp's own life (the stock Heathen AI) or, on show_percent of those picks, one of the show actions
   done at the camp.  No puzzle, totem or building state enters it. */
#define SHARE_STEP_MS 60000u
#define SHARE_WINDOW_MS 3600000u
static DWORD g_seen_at[256];
static unsigned int g_away_ms[256], g_camp_ms[256];

static int out_percent(void) {
    static const int percent[4] = { 0, 15, 25, 35 };
    return g_option_out_percent > 0 ? g_option_out_percent : percent[g_busyness];
}

/* How many Heathens may be away from the encampment at once: the share out plus ten points of the tribe's ordinary
   Heathens, rounded up, at least 1 -- 50 Heathens at Normal: 18 (about 12 or 13 are out at a time); 10: 4.  It only
   keeps a chance bunching of outings from emptying the camp. */
static int away_cap(int tribe) {
    int cap;
    if (g_option_away_max > 0) {
        return g_option_away_max;
    }
    cap = (tribe * (out_percent() + 10) + 99) / 100;
    return cap < 1 ? 1 : cap;
}

/* At most this many on one action: a quarter of those who may be away, at least the busyness (1, 2, 3). */
static int same_cap(int tribe) {
    int cap = (away_cap(tribe) + 3) / 4;
    if (g_option_same_max > 0) {
        return g_option_same_max;
    }
    return cap < g_busyness ? g_busyness : cap;
}

/* Life units between one Heathen's outings: none unless the options file's outing_cooldown sets one (the time out
   above is the pace now). */
static int cooldown(void) {
    return g_option_cooldown > 0 ? g_option_cooldown : 0;
}

/* The time since this Heathen's last count, as away or at the camp by what their last look was.  Paused time is
   never counted: the life tick still runs while the game is paused (see G_SPEED), so a pass then only moves the
   mark on. */
static void account(int index) {
    DWORD now = GetTickCount(), gap = now - g_seen_at[index];
    if (paused()) {
        g_seen_at[index] = now;
        return;
    }
    if (gap > SHARE_STEP_MS) {
        gap = SHARE_STEP_MS;
    }
    if (g_out[index] != ACT_NONE && g_away[index]) {
        g_away_ms[index] += gap;
    } else {
        g_camp_ms[index] += gap;
    }
    g_seen_at[index] = now;
    if (g_away_ms[index] + g_camp_ms[index] > SHARE_WINDOW_MS) {
        g_away_ms[index] /= 2u;
        g_camp_ms[index] /= 2u;
    }
}

/* 1 while this Heathen's share of time away is under out_percent(). */
static int wants_out(int index) {
    unsigned int total = g_away_ms[index] + g_camp_ms[index];
    return out_percent() >= 100 || (unsigned long long)g_away_ms[index] * 100u < (unsigned long long)out_percent() * total || total == 0u;
}

/* A Heathen first seen (or a record reused) starts its own count, as if its last outing were a random part of a
   cool-down ago: the tribe's first outings are staggered, never all at once. */
static void paced(const unsigned char *record, int index) {
    unsigned int who = identity(record);
    if (g_paced_who[index] != who) {
        unsigned int span = 300000u + (unsigned int)rnd(600000);   /* 5 to 15 minutes of history, made up */
        g_paced_who[index] = who;
        g_units[index] = 0;
        g_last_out[index] = cooldown() > 0 ? -rnd(cooldown()) : 0;
        g_out[index] = 0;
        g_away[index] = 0;
        /* Its share starts just under the share out for out_percent() in 100 of them, just over it for the rest
           (by up to 5% of the made-up history), so about that share of a tribe goes out first and the rest follow
           as their own time passes: staggered, never all at once. */
        {
            unsigned int base = span / 100u * (unsigned int)out_percent();
            unsigned int jitter = 1u + (unsigned int)rnd((int)(span / 20u));
            if (rnd(100) < out_percent()) {
                g_away_ms[index] = base > jitter ? base - jitter : 0u;
            } else {
                g_away_ms[index] = base + jitter < span ? base + jitter : span;
            }
        }
        g_camp_ms[index] = span > g_away_ms[index] ? span - g_away_ms[index] : 0u;
        g_seen_at[index] = GetTickCount();
    }
}

static int out_on(int index) {
    const unsigned char *r = rec_at(index);
    if (g_out[index] == 0 || !living(r) || identity(r) != g_out_who[index]) {
        return ACT_NONE;
    }
    return g_out[index];
}

static void tally(int *tribe, int *away, int *same, int action) {
    unsigned int i;
    *tribe = *away = *same = 0;
    for (i = 0; i < g_slots; ++i) {
        const unsigned char *r = rec_at((int)i);
        int doing;
        if (!heathen(r) || !ordinary(r)) {
            continue;
        }
        ++*tribe;
        doing = out_on((int)i);
        if (doing != ACT_NONE) {
            *away += g_away[i];
            *same += doing == action;
        }
    }
}

/* 1 when same_cap() Heathens are already on `action`. */
static int full(int action) {
    int tribe, away, same;
    tally(&tribe, &away, &same, action);
    return same >= same_cap(tribe);
}

/* The Heathen's highest skill by the game's own rule (0x4755C0, the Details panel's and the baby skill's): the
   first of Farming, Parenting, Healing, Research, Building, Devotion whose value is above the best whole value so
   far, so a tie goes to the earlier one; -1 when every skill is 0. */
static int best_skill(const unsigned char *record) {
    int best = -1, value = 0, k;
    for (k = 0; k < 6; ++k) {
        float v = skill(record, k);
        if ((float)value < v) {
            value = (int)v;                               /* 0x47C9B0 truncates */
            best = k;
        }
    }
    return best;
}

/* The skill each show action practises (the believers' practice places), -1 none. */
static int action_skill(int action) {
    switch (action) {
    case ACT_NONI: case ACT_CROPS: case ACT_FISH: return SKILL_FARMING;
    case ACT_STATUE: case ACT_MUD_HUT: return SKILL_DEVOTION;
    case ACT_LAB: case ACT_CHALKBOARD: return SKILL_RESEARCH;
    case ACT_MEDICINE: return SKILL_HEALING;
    case ACT_EXERCISE: case ACT_BUILD: return SKILL_BUILDING;
    case ACT_LOVE: case ACT_EMBRACE: case ACT_STORY: return SKILL_PARENTING;
    default: return -1;
    }
}

static void went_out(unsigned char *record, int action, int away) {
    int index = rec_index(record);
    if (index >= 0) {
        g_out[index] = action;
        g_out_who[index] = identity(record);
        g_away[index] = away;
        if (away) {
            g_last_out[index] = g_units[index];
        }
    }
}

/* THE SHARED SPOTS (the owner, 2026-12-05: Heathens use a spot even when believers are there, "same for jobs and
   any other action"): a place is closed only while its ground is not drawn.  A Heathen's look never takes or blocks
   a game reservation (it is only walks, poses and texts), and the stock red and yellow masks still disrupt the
   believers nearby as before. */
static int in_use(int area) {
    return !area_drawn(area);
}

/* A chase or a fright in progress, or the Heathens' own mask encounter (0x46E2E0: behaviour 0x14 chasing, 0xE5 its
   own exclusion; a believer runs with 0x15 / 0x16): never stopped by anything of ours. */
static int in_encounter(const unsigned char *record) {
    int b = i32(record, R_BEHAVIOUR);
    return b == 0x14 || b == 0x15 || b == 0x16 || b == 0xE5;
}

/* ONLY HEATHENS TOGETHER (the owner, 2026-12-05: "unconverted heathens should only interact with other heathens, like
   chatting telling jokes or stories. (just those types of actions)").  Every two-person action of a Heathen --
   the talk, a story, an embrace -- takes another living Heathen as the partner, never a believer, and a believer is
   never stopped or posed by one.  What is not between two people (jobs, practice, facilities, the shared spots, the
   stock masks' chases and frights) is as before. */
static int free_heathen(int i, const unsigned char *r) {
    return heathen(r) && r[R_SICK] == 0 && r[R_HELD] == 0 && i32(r, R_PREGNANT) == 0 && !in_encounter(r)
        && out_on(i) == ACT_NONE && !visiting(i);
}

/* A chat's partner: an ordinary adult Heathen at the camp (in its camp wander), at random; NULL none. */
static unsigned char *chat_partner(const unsigned char *record) {
    int count = 0, i;
    unsigned char *chosen = NULL;
    for (i = 0; i < (int)g_slots; ++i) {
        unsigned char *r = rec_at(i);
        if (r == record || !free_heathen(i, r) || !ordinary(r) || i32(r, R_AGE) < ADULT
            || i32(r, R_BEHAVIOUR) != CAMP_WANDER) {
            continue;
        }
        if (rnd(++count) == 0) {
            chosen = r;
        }
    }
    return chosen;
}

/* A story's listener: a Heathen child (under 14, not a baby still carried), free, at random; NULL none. */
static unsigned char *story_child(const unsigned char *record) {
    int count = 0, i;
    unsigned char *chosen = NULL;
    for (i = 0; i < (int)g_slots; ++i) {
        unsigned char *r = rec_at(i);
        if (r == record || !free_heathen(i, r) || i32(r, R_AGE) >= ADULT || g_flavour_item[i] != 0) {
            continue;
        }
        if (rnd(++count) == 0) {
            chosen = r;
        }
    }
    return chosen;
}

/* The embraces this companion shows (look_embrace), by both records: the other's index + 1 and whose, and when it
   began; one counts for EMBRACE_MS of real time (the walk and the embrace), as heathen_tribe.inc's own embraces
   give up after EMBRACE_UNITS. */
#define EMBRACE_MS 60000u
static int g_embrace_with[256];
static unsigned int g_embrace_who[256];
static DWORD g_embrace_at[256];

static void note_embrace(int a, int b) {
    DWORD now = GetTickCount();
    g_embrace_with[a] = b + 1;
    g_embrace_with[b] = a + 1;
    g_embrace_who[a] = identity(rec_at(b));
    g_embrace_who[b] = identity(rec_at(a));
    g_embrace_at[a] = g_embrace_at[b] = now;
}

static int embracing_now(int index) {
    int other;
    if (index < 0 || index >= (int)g_slots || g_embrace_with[index] == 0) {
        return -1;
    }
    other = g_embrace_with[index] - 1;
    if (GetTickCount() - g_embrace_at[index] >= EMBRACE_MS || !heathen(rec_at(index)) || !heathen(rec_at(other))
        || identity(rec_at(other)) != g_embrace_who[index]) {
        g_embrace_with[index] = 0;
        return -1;
    }
    return other;
}

/* "VVFP Heathen Aging.dll"'s own rule for who may embrace whom (heathen_evo.h HE_AGING_MAY_EMBRACE_EXPORT): NULL
   while it is not loaded or older, and then nobody embraces. */
static he_may_embrace_fn may_embrace_rule(void) {
    HMODULE aging = GetModuleHandleA(HE_AGING_DLL);
    return aging != NULL ? (he_may_embrace_fn)(void *)GetProcAddress(aging, HE_AGING_MAY_EMBRACE_EXPORT) : NULL;
}

/* An embrace's partner for the seeker in record `index`: a Heathen of the other sex, both at the couples' ages (18 to
   49: the partner search 0x470A53 / 0x470A8F), free, whom Heathen Aging's rule lets them embrace; at random.  None
   while the seeker's own embrace still lasts: a second would overwrite the pairing while the old partner still
   points back (Codex, PR #937). */
static unsigned char *embrace_partner(int index, const unsigned char *record) {
    he_may_embrace_fn may = may_embrace_rule();
    int count = 0, i, age = i32(record, R_AGE);
    unsigned char *chosen = NULL;
    if (may == NULL || age < LOVE_FIRST || age >= LOVE_LAST || embracing_now(index) >= 0) {
        return NULL;
    }
    for (i = 0; i < (int)g_slots; ++i) {
        unsigned char *r = rec_at(i);
        if (i == index || !free_heathen(i, r) || i32(r, R_SEX) == i32(record, R_SEX) || i32(r, R_AGE) < LOVE_FIRST
            || i32(r, R_AGE) >= LOVE_LAST || embracing_now(i) >= 0 || !may(index, i)) {
            continue;
        }
        if (rnd(++count) == 0) {
            chosen = r;
        }
    }
    return chosen;
}

/* THE EVEN SHARE OF JOBS (the owner, 2026-12-04: "for the heathen trive, besides the masters and chief there should
   be a roughly equal amount of all jobs").  A job is a skill whose places are open (THE JOB FOLLOWS THE SKILL below):
   Farming once the noni bushes, the farm plots or the lake are restored, Research once the lab is, Devotion (the mud
   hut) and Parenting, Healing and Building (their practice at the camp) always.  Each ordinary adult Heathen below
   the elder age holds one; the Chief and the Masters -- the real ones are not ordinary, a Master or Chief for show
   arrives as HE_LIFE_HELD from Heathen Aging -- hold none and are not counted.  At each show action the Heathen picks
   or keeps a job by weight: 3x for their highest skill (still counted), 2x for the job they hold, up to 4x for a
   job held by fewer than its even share of the others and a quarter for one at or over its share.  A likelihood,
   never an assignment: any job can be drawn.  A tribe with fewer job holders than open jobs cannot share them
   evenly, so there each keeps the job of their highest skill (THE JOB FOLLOWS THE SKILL). */
static int g_job[256], g_held[256];
static unsigned int g_job_who[256], g_held_who[256];

static int job_open(int job) {
    switch (job) {
    case SKILL_FARMING: return puzzle_done(P_FENCE) || puzzle_done(P_FARM) || puzzle_done(P_LAKE);
    case SKILL_RESEARCH: return puzzle_done(P_KNOWING) && area_drawn(A_LAB);
    default: return job >= 0 && job < 6;
    }
}

/* Protected: only a Heathen Aging sends HE_LIFE_HELD for -- the Chief while his own puzzle (16) is unsolved, who is
   the stock game's and never reaches here (ordinary(); puzzle_guard.inc).  Each puzzle Heathen's own puzzle decides
   (the owner, 2026-12-05: once solved, "new replacements without the puzzles can take their place with the same
   rules as the normal heathens"; 2026-12-06: "after the solve and the chief's puzzle is done, they can be an
   ordinary heathen too, of any sex"): a solved role 12-17, the Chief included, real or for show, lives, retires
   and dies by the ordinary rules. */
static int held(int index, const unsigned char *record) {
    int role = i32(record, R_ROLE);
    return !(role >= 13 && role <= 16) && g_held_who[index] == identity(record) && g_held[index];
}

/* An elder who has retired to the encampment: every elder but one who is held (above). */
static int retired_elder(int index, const unsigned char *record) {
    return elder(record) && (index < 0 || !held(index, record));
}

/* An ordinary adult Heathen below the elder age who holds no Chief's or Master's role: one who has a job. */
static int job_holder(int index, const unsigned char *r) {
    return heathen(r) && living(r) && ordinary(r) && i32(r, R_AGE) >= ADULT && !elder(r) && !held(index, r);
}

static int choose_job(unsigned char *record, int index, int best) {
    int counts[6] = { 0 }, open[6], weight[6], members = 1, jobs = 0, current = -1, total = 0, j, i, fair, draw;
    unsigned int who = identity(record);
    for (j = 0; j < 6; ++j) {
        open[j] = job_open(j);
        jobs += open[j];
    }
    if (jobs == 0) {
        return best;
    }
    for (i = 0; i < (int)g_slots; ++i) {
        const unsigned char *r = rec_at(i);
        if (i == index || !job_holder(i, r)) {
            continue;
        }
        ++members;
        if (g_job_who[i] == identity(r) && g_job[i] >= 0 && g_job[i] < 6 && open[g_job[i]]) {
            ++counts[g_job[i]];
        }
    }
    if (members < jobs) {                                 /* too few to share: the highest skill alone */
        g_job[index] = best;
        g_job_who[index] = who;
        return best;
    }
    if (g_job_who[index] == who && g_job[index] >= 0 && g_job[index] < 6) {
        current = g_job[index];
    }
    fair =100 * members / jobs;                          /* the even share, in hundredths of a Heathen */
    for (j = 0; j < 6; ++j) {
        int w = 0;
        if (open[j]) {
            int held_now = 100 * counts[j];
            w = 100;
            if (j == best) {
                w *= 3;
            }
            if (j == current) {
                w *= 2;
            }
            if (held_now < fair) {
                w = w * (100 + 300 * (fair - held_now) / fair) / 100;
            } else {
                w /= 4;
            }
            if (w < 1) {
                w = 1;
            }
        }
        weight[j] = w;
        total += w;
    }
    draw = rnd(total);
    for (j = 0; j < 6; ++j) {
        if (draw < weight[j]) {
            break;
        }
        draw -= weight[j];
    }
    g_job[index] = j < 6 ? j : best;
    g_job_who[index] = who;
    return g_job[index];
}

/* 1 while two more Heathens may be out under away_cap(): an embrace out of camp and a story send two (Codex, PR
   #937). */
static int room_for_two(void) {
    int tribe, away, same;
    tally(&tribe, &away, &same, ACT_NONE);
    return away + 2 <= away_cap(tribe);
}

/* Parenting's embrace (THE EMBRACE): on EMBRACE_SHARE picks in 100 of those that practise Parenting, an embrace
   with a partner Heathen Aging's rule allows, when there is one (out of camp, only while both may be out); 1 when
   it was queued. */
#define EMBRACE_SHARE 20
static int try_embrace(unsigned char *record, int index, int out) {
    unsigned char *partner;
    if (index < 0 || rnd(100) >= EMBRACE_SHARE || (out && !room_for_two())
        || (partner = embrace_partner(index, record)) == NULL) {
        return 0;
    }
    look_embrace(record, partner);
    note_embrace(index, rec_index(partner));
    went_out(partner, ACT_EMBRACE, out);
    went_out(record, ACT_EMBRACE, out);
    plan_practice(record, SKILL_PARENTING);
    return 1;
}

/* 1 when a Heathen going to the pools now joins a pool party instead of soaking (THE HOT SPRINGS): POOL_PARTY_CROWD
   Heathens soaking or partying there, or the soakers at the same-action cap with at least two there (the pools full
   of soakers: the next one makes it a party -- with Normal's cap of 3 a party of 4 could never start otherwise;
   Codex, PR #937).  This is decided BEFORE the cap: *room is 1 while the action it would be, a soak or a party, has
   room under its own same_cap(). */
#define POOL_PARTY_CROWD 4
static int pool_party(int *room) {
    int tribe, away, soaking, partying, cap, party;
    tally(&tribe, &away, &soaking, ACT_POOLS);
    tally(&tribe, &away, &partying, ACT_PARTY);
    cap = same_cap(tribe);
    party = soaking + partying >= POOL_PARTY_CROWD || (soaking >= cap && soaking + partying >= 2);
    *room = (party ? partying : soaking) < cap;
    return party;
}

/* ---- section 6: the tribe together (the owner, 2026-12-12, from docs/wip/heathen-tribe-plan.md gaps 5 and 9) ----

   STORYTELLING ELDERS.  A retired elder (who does no job: retired_elder) may tell a story at the camp to one to
   GROUP_STORY_MAX free Heathens there -- children first, then adults -- one of the camp's show actions (same_cap()
   holds).  The elder takes the believers' storyteller look (0x457190's gestures and waits, as look_story) where they
   stand, labeled "Telling a story to <the first listener>"; each listener walks up beside them (their spot +-0x30 x,
   +0x30 y, at distance 150, the nearest reachable spot) and listens: a child with the believers' listening poses
   (0x4572E0, as look_story), an adult with the chat partner's listening pose (gesture 0x1E of animation 0x10), each
   labeled "Listening to a story" (0x18F).  A story at the camp is what any adult may do (the talk's "Telling a story",
   0x4598A0); the elder practises nothing (no job), and nobody else's anything changes.
   THE TRIBE GATHERS.  The Chief calls the tribe together now and then: the Chief for show while the Chief's own
   puzzle (16) is unsolved (HE_LIFE_HELD from Heathen Aging), or one in the Chief's role (13) once it is solved -- the
   puzzle Chief before the solve keeps the stock life and never reaches here (ordinary()).  Once every GATHER_MIN to
   GATHER_MIN + GATHER_SPAN life units of the Chief's (6 to 12 hours of village time at 1x), at the Chief's next pick
   at the camp, with at least two free adult Heathens at the camp: one of
     a dance  (not for a Chief or a guest who dislikes dancing, 0x28: 0x46A93E), each with the believers' dancing
              poses (0x4575D0: the talking pose or pose 0x24), labeled "Dancing with <the Chief>";
     a story  told by the eldest free retired elder at the camp if there is one, else by the Chief (STORYTELLING
              ELDERS' looks), children listening too;
     a meal   each with the believers' eating look (0x457D30, its health point by eat(), never any food),
              labeled "Eating with <the Chief>".
   The guests are free Heathens in their camp wander (adults; for a story children too), at random, at most
   GATHER_MAX and a quarter of the tribe's ordinary Heathens (at least 2) -- an elder telling the story is one of
   them (Codex, #1005).  The Chief first stands and calls (the
   talk's four-field gesture, "Gathering the tribe"), then each guest walks to a spot in a ring around the Chief (the
   nearest reachable one) and joins in.  Everything happens at the camp, so nobody counts as out (THE TIME OUT); every
   step is a walk, pose, gesture, sound stop or text, never a skill check, payoff, carry or drop (a meal's health
   point is eat()'s, as the meal is queued).  A story's teller who
   is not retired practises Parenting, as any story; nothing else is practised.  Never a believer (ONLY HEATHENS
   TOGETHER); never while it rains (the picker gives the stock AI then).
   THE TRIBE'S LOG (the owner, 2026-12-06: "everything is important and must be logged", even what the believers'
   own logs leave out).  Each gathering and each elder's story is one village record in the Births and Conceptions
   log ("VVFP Parentage Export.dll" WriteVillageWideRecord, held until the next save like every change record),
   kept short because they are frequent:
       Tribe gathering                                Story told
         Faction: Heathen                               Faction: Heathen
         Led by: Mele                                   Told by: Pua
         Kind: Story                                    Listened: Ana, Kai
         Told by: Pua        (an elder's story only)    Changed by: Heathen Tribe Expansion and Evolution
         Joined: Ana, Kai, Lono
         Changed by: Heathen Tribe Expansion and Evolution
   ("Isolan" with Guardians of Isola.)  Without the Parentage Export (its row off) nothing is written and the tribe
   lives as before. */
#define GROUP_STORY_MAX 3
#define GATHER_MAX 6
#define GATHER_MIN 60                                  /* the pace (6 to 12 hours): the owner, 2026-12-12: OK */
#define GATHER_SPAN 61
#define HL_KIND_GATHERING 27                          /* village_change_log.h VV_KIND_GATHERING: "Tribe gathering" */
#define HL_KIND_STORY 28                              /* VV_KIND_STORY: "Story told" */
#define LOG_CAP 400
static int g_gather_due[256];
static unsigned int g_gather_who[256];

typedef int (__stdcall *wide_record_fn)(int, int, const char *);

static void log_add(char *out, const char *text) {
    size_t n = strlen(out);
    while (*text != '\0' && n + 1 < LOG_CAP) {
        out[n++] = *text++;
    }
    out[n] = '\0';
}

/* "<label><name>, <name>...\n" */
static void log_who(char *out, const char *label, unsigned char *const *who, int n) {
    char name[R_NAME_CAP + 1];
    int k;
    log_add(out, label);
    for (k = 0; k < n; ++k) {
        memcpy(name, who[k] + R_NAME, R_NAME_CAP);
        name[R_NAME_CAP] = '\0';
        if (k > 0) {
            log_add(out, ", ");
        }
        log_add(out, name);
    }
    log_add(out, "\n");
}

/* The record's first line, "  Faction: Heathen" ("Isolan" with Guardians of Isola). */
static void log_begin(char *out) {
    out[0] = '\0';
    log_add(out, "  Faction: ");
    log_add(out, vv5_heathen_word());
    log_add(out, "\n");
}

static void log_tribe(int kind, char *lines) {
    static wide_record_fn write;
    static int looked;
    if (!looked) {
        HMODULE module = vvfp_load_patcher_dll("VVFP Parentage Export.dll");
        looked = 1;
        write = module != NULL ? (wide_record_fn)(void *)GetProcAddress(module, "WriteVillageWideRecord") : NULL;
    }
    log_add(lines, "  Changed by: Heathen Tribe Expansion and Evolution\n");
    if (write != NULL) {
        (void)write(HL_GAME, kind, lines);
    }
}

/* Free Heathens at the camp for a group: in their camp wander, not `skip`, at random; children only with `children`
   (first when `children_first`), never a dancer who dislikes dancing for a dance.  Up to `max` into `out`. */
static int camp_group(unsigned char **out, int max, const unsigned char *skip, const unsigned char *skip2,
                      int children, int children_first, int dance) {
    int n = 0, pass, i, start = rnd((int)g_slots > 0 ? (int)g_slots : 1);
    for (pass = 0; pass < 2 && n < max; ++pass) {
        for (i = 0; i < (int)g_slots && n < max; ++i) {
            int k = (start + i) % (int)g_slots, child;
            unsigned char *r = rec_at(k);
            if (r == skip || r == skip2 || !free_heathen(k, r) || !ordinary(r) || i32(r, R_BEHAVIOUR) != CAMP_WANDER
                || g_flavour_item[k] != 0) {
                continue;
            }
            child = i32(r, R_AGE) < ADULT;
            if ((child && !children) || (dance && prefers(r, R_DISLIKES, DISLIKE_DANCE))) {
                continue;
            }
            if (children_first ? (pass == 0) != child : pass != 0) {
                continue;                                 /* children on the first pass, adults on the second */
            }
            out[n++] = r;
        }
    }
    return n;
}

/* A guest's spot: `k` of `n` in a ring of radius about 60 around (x, y), the nearest reachable spot. */
static void ring_spot(unsigned char *guest, int x, int y, int k, int n, int *gx, int *gy) {
    static const int DX[8] = { 60, 42, 0, -42, -60, -42, 0, 42 }, DY[8] = { 0, 30, 42, 30, 0, -30, -42, -30 };
    int at = n > 0 ? (k * 8) / n : k;
    *gx = x + DX[at & 7];
    *gy = y + DY[at & 7];
    rg_reachable_goal(&RG_VV5, guest, gx, gy);
}

static void listen_steps(unsigned char *listener) {
    int k;
    if (i32(listener, R_AGE) < ADULT) {
        for (k = 0; k < 10; ++k) {                        /* the believers' listening (0x4572E0), as look_story */
            switch (rnd(5)) {
            case 0: gesture4(listener, rnd(10) + 8, 0, 0, -2); break;
            case 1: pose(listener, G_HOP, -1); pose(listener, G_HOP, -1); gesture4(listener, rnd(5) + 5, 0, 0, -2);
                    break;
            case 2: gesture(listener, rnd(5) + 5, 0xA); break;
            case 3: gesture(listener, rnd(3) + 2, 2); break;
            default: gesture(listener, rnd(5) + 5, 0xF); break;
            }
        }
    } else {
        gesture(listener, 0x1E, 0x10);                    /* the chat partner's listening pose */
        wait_for(listener, rnd(8) + 6);
        gesture(listener, 0x1E, 0x10);
    }
}

static void teller_steps(unsigned char *teller) {         /* 0x457190's gestures and waits, as look_story */
    gesture(teller, 3, 2);
    gesture(teller, 3, 0xE);
    wait_for(teller, rnd(8) + 3);
    gesture(teller, rnd(3) + 1, 0xC);
    gesture(teller, rnd(3) + 1, 0xB);
    gesture(teller, rnd(3) + 1, 0xE);
    gesture(teller, rnd(3) + 1, 0xB);
    wait_for(teller, rnd(8) + 3);
    gesture(teller, rnd(5) + 3, 0);
}

static void dance_steps(unsigned char *dancer) {          /* 0x4575D0, as look_leisure's dance */
    pose(dancer, rnd(2) == 0 ? G_POSE_TALK : G_POSE_24, rnd(10) + 5);
    sound_end(dancer);
}

static void meal_steps(unsigned char *eater) {            /* 0x457D30, its payoff by eat(), as look_meal */
    eat(eater);
    animate(eater, 0x6F);
    wait_for(eater, rnd(2) + 2);
    sound_end(eater);
    gesture(eater, 1, 5);
    animate(eater, 0x6F);
    wait_for(eater, rnd(2) + 2);
    sound_end(eater);
    gesture(eater, 1, 5);
}

/* Each guest walks to the ring around (x, y) with `words` and listens to the story. */
static void guests_listen(unsigned char **guests, int n, int x, int y) {
    int k, gx, gy;
    for (k = 0; k < n; ++k) {
        begin(guests[k], L_LISTEN);
        ring_spot(guests[k], x, y, k, n, &gx, &gy);
        walk_point(guests[k], gx, gy, 150);
        listen_steps(guests[k]);
        start(guests[k]);
        went_out(guests[k], ACT_LISTEN, 0);
    }
}

/* STORYTELLING ELDERS: the elder tells a story where they stand; 1 when queued. */
static int elder_story(unsigned char *elder) {
    unsigned char *guests[GROUP_STORY_MAX];
    char lines[LOG_CAP];
    int spot[2], x, y, n = camp_group(guests, 1 + rnd(GROUP_STORY_MAX), elder, NULL, 1, 1, 0);
    int *at;
    if (n == 0) {
        return 0;
    }
    at = ((position_fn)(UINT_PTR)G_POSITION)(elder, NULL, spot);
    x = at[0];
    y = at[1];
    guests_listen(guests, n, x, y);
    begin_with(elder, social_label(0x18E, JOIN_TO, guests[0]));
    wait_for(elder, 4);                                   /* the listeners walk up */
    teller_steps(elder);
    start(elder);
    log_begin(lines);
    log_who(lines, "  Told by: ", &elder, 1);
    log_who(lines, "  Listened: ", guests, n);
    log_tribe(HL_KIND_STORY, lines);
    return 1;
}

/* The Chief: the for-show Chief while puzzle 16 is unsolved (held), or the Chief's role once it is solved. */
static int chief(int index, const unsigned char *record) {
    return held(index, record) || (i32(record, R_ROLE) == 13 && ordinary(record));
}

/* 1 when this Chief's gathering is due (a new Chief's first is GATHER_MIN to GATHER_MIN + GATHER_SPAN units off). */
static int gathering_due(int index, const unsigned char *record) {
    if (g_gather_who[index] != identity(record)) {
        g_gather_who[index] = identity(record);
        g_gather_due[index] = g_units[index] + GATHER_MIN + rnd(GATHER_SPAN);
        return 0;
    }
    return g_units[index] >= g_gather_due[index];
}

/* SHARED MEALS (the owner, 2026-12-12, gap 3A): a Heathen's meal at the camp is shared on SHARE_MEAL picks in 100,
   when one or two free adult Heathens are at the camp: the Heathen eats where they stand ("Eating with <the first
   guest>") and each guest walks up beside them (the ring, as a gathering) and eats ("Eating with <the Heathen>"),
   each meal the believers' own with its health point by eat() and never any food.  With nobody free, or on the other picks, the meal is eaten alone (look_meal).  1 when shared. */
#define SHARE_MEAL 50
#define SHARE_MEAL_GUESTS 2
static int shared_meal(unsigned char *record) {
    unsigned char *guests[SHARE_MEAL_GUESTS];
    int spot[2], x, y, gx, gy, k, n;
    int *at;
    if (rnd(100) >= SHARE_MEAL
        || (n = camp_group(guests, 1 + rnd(SHARE_MEAL_GUESTS), record, NULL, 0, 0, 0)) == 0) {
        return 0;
    }
    at = ((position_fn)(UINT_PTR)G_POSITION)(record, NULL, spot);
    x = at[0];
    y = at[1];
    for (k = 0; k < n; ++k) {
        begin_with(guests[k], social_label(0x4C4, JOIN_WITH, record));
        ring_spot(guests[k], x, y, k, n, &gx, &gy);
        walk_point(guests[k], gx, gy, 150);
        meal_steps(guests[k]);
        start(guests[k]);
        went_out(guests[k], ACT_MEAL, 0);
    }
    begin_with(record, social_label(0x4C4, JOIN_WITH, guests[0]));
    wait_for(record, 4);                                  /* the guests walk up */
    meal_steps(record);
    start(record);
    return 1;
}

/* THE TRIBE GATHERS: 1 when a gathering was queued around the Chief. */
static int gather(unsigned char *leader, int index) {
    static const char *const KIND_WORD[3] = { "Dance", "Story", "Meal" };
    unsigned char *guests[GATHER_MAX], *teller = leader, *elder = NULL;
    char lines[LOG_CAP];
    int tribe, away, same, cap, n, k, kind = rnd(3), spot[2], x, y, gx, gy, eldest = -1, i;
    int *at;
    if (kind == 0 && prefers(leader, R_DISLIKES, DISLIKE_DANCE)) {
        kind = 1 + rnd(2);                                /* SHOW DISLIKES: not a dance for this Chief */
    }
    if (kind == 1) {                                      /* a story: the eldest free retired elder tells it */
        for (i = 0; i < (int)g_slots; ++i) {
            unsigned char *r = rec_at(i);
            if (r != leader && free_heathen(i, r) && ordinary(r) && retired_elder(i, r)
                && i32(r, R_BEHAVIOUR) == CAMP_WANDER && i32(r, R_AGE) > eldest) {
                eldest = i32(r, R_AGE);
                elder = r;
            }
        }
        if (elder != NULL) {
            teller = elder;
        }
    }
    tally(&tribe, &away, &same, ACT_NONE);
    cap = tribe / 4 < 2 ? 2 : tribe / 4;
    if (cap > GATHER_MAX) {
        cap = GATHER_MAX;
    }
    if (elder != NULL) {
        --cap;                                            /* the elder telling it is one of the gathered */
    }
    n = camp_group(guests, cap, leader, elder, kind == 1, 0, kind == 0);
    if (n < 2 && !(kind == 1 && elder != NULL && n >= 1)) {
        return 0;                                         /* too few at the camp: another time */
    }
    at = ((position_fn)(UINT_PTR)G_POSITION)(leader, NULL, spot);
    x = at[0];
    y = at[1];
    begin(leader, L_GATHER);
    gesture4(leader, 4, 0, 3, 0);                         /* the call: the talk's four-field gesture */
    wait_for(leader, 4);
    if (kind == 1) {
        guests_listen(guests, n, x, y);
        if (teller == leader) {
            then_say(leader, label(L_STORY));
            teller_steps(leader);
            plan_practice(leader, SKILL_PARENTING);
        } else {
            begin_with(elder, label(L_STORY));
            ring_spot(elder, x, y, 0, 1, &gx, &gy);
            walk_point(elder, gx, gy, 150);
            teller_steps(elder);
            start(elder);
            went_out(elder, ACT_GATHERING, 0);
            then(leader, L_LISTEN);
            listen_steps(leader);
        }
    } else {
        for (k = 0; k < n; ++k) {
            begin_with(guests[k], social_label(kind == 0 ? 0x4BB : 0x4C4, JOIN_WITH, leader));
            ring_spot(guests[k], x, y, k, n, &gx, &gy);
            walk_point(guests[k], gx, gy, 150);
            if (kind == 0) {
                dance_steps(guests[k]);
            } else {
                meal_steps(guests[k]);
            }
            start(guests[k]);
            went_out(guests[k], ACT_GATHERING, 0);
        }
        then(leader, kind == 0 ? L_DANCE_AT : L_MEAL_AT);
        if (kind == 0) {
            dance_steps(leader);
        } else {
            meal_steps(leader);
        }
    }
    start(leader);
    went_out(leader, ACT_GATHERING, 0);
    g_gather_due[index] = g_units[index] + GATHER_MIN + rnd(GATHER_SPAN);
    log_begin(lines);
    log_who(lines, "  Led by: ", &leader, 1);
    log_add(lines, "  Kind: ");
    log_add(lines, KIND_WORD[kind]);
    log_add(lines, "\n");
    if (elder != NULL) {
        log_who(lines, "  Told by: ", &elder, 1);
    }
    log_who(lines, "  Joined: ", guests, n);
    log_tribe(HL_KIND_GATHERING, lines);
    return 1;
}

/* ---- section 7: family time, and children learning from adults ------------------------------------------

   FAMILY TIME (the owner, 2026-12-12; docs/wip/heathen-tribe-plan.md gap 1).  An adult Heathen at the camp
   sometimes calls their family together, as one of their show actions at the camp: their partner (Heathen Aging's
   couples, VvfpHeathenAgingCoupleOf) and their children from FAMILY_CHILD_MIN (2 years: Heathen Aging nurses the
   babies until then) until grown -- this Heathen's own or the partner's, by the child's parent fields (name, head
   and body, as Heathen Aging's kin() reads them) -- each a free ordinary Heathen in their camp wander; at most
   FAMILY_MAX come, and at least one must.  The parent stays where they stand and talks (the storyteller's
   gestures); each one comes to a spot in a ring around them and listens and answers (a child with the believer
   children's listening poses, an adult with the chat partner's), all labeled "Time with the family".  At the camp,
   so nobody counts as out.
   CHILDREN LEARN FROM ADULTS (gap 2).  When an ordinary adult Heathen goes out to a job's place (a show action that
   practises a skill, away from the camp), one of their own children at the camp (as above) comes along on
   LEARN_PERCENT of those picks, while the time out allows two more away: the child walks to the same place
   ("Learning from <parent>"), watches with the believer children's listening poses, and walks back to the camp.
   At the child's next unit, on 1 in LEARN_ODDS, the child practises that skill by the believers' own rule
   (practise(), as an adult's practice, section 1): a slow start that the Daily changes record shows like any
   skill change.  A child never goes to a job's place on their own.
   Both are look-only (walks, poses, gestures, texts; the only change is the child's own skill float), Heathens only,
   never a puzzle Heathen.
   THE FAMILY'S LOG (the owner, 2026-12-06: everything is logged), as THE TRIBE'S LOG:
       Family time                             Learned from a parent
         Faction: Heathen                        Faction: Heathen
         With: Mele                              Child: Kai
         Joined: Ana, Kai                        Parent: Mele
         Changed by: Heathen Tribe ...           Skill: Farming
                                                 Changed by: Heathen Tribe Expansion and Evolution */
#define FAMILY_MAX 6
#define FAMILY_CHILD_MIN 40                               /* 2 years (ADULT 280 is 14) */
#define LEARN_PERCENT 25
#define LEARN_ODDS 3
#define HL_KIND_FAMILY 29                                 /* village_change_log.h VV_KIND_FAMILY: "Family time" */
#define HL_KIND_LEARNED 30                                /* VV_KIND_LEARNED: "Learned from a parent" */

static const char *const SKILL_WORD[6] = { "Farming", "Parenting", "Healing", "Research", "Building", "Devotion" };

static int named_parent(const unsigned char *child, unsigned int name, unsigned int head, unsigned int body,
                        const unsigned char *parent) {
    return parent[R_NAME] != 0 && strncmp((const char *)(child + name), (const char *)(parent + R_NAME), R_NAME_CAP) == 0
        && i32(child, head) == i32(parent, R_HEAD) && i32(child, body) == i32(parent, R_BODY);
}

/* `parent` is one of `child`'s recorded parents (a same-sex couple's child may hold either in either field). */
static int parent_of(const unsigned char *parent, const unsigned char *child) {
    return named_parent(child, R_FATHER_NAME, R_FATHER_HEAD, R_FATHER_BODY, parent)
        || named_parent(child, R_MOTHER_NAME, R_MOTHER_HEAD, R_MOTHER_BODY, parent);
}

/* The living partner of the Heathen in record `index` (Heathen Aging's couples), or NULL. */
static unsigned char *partner_of(int index) {
    HMODULE aging = GetModuleHandleA(HE_AGING_DLL);
    he_couple_of_fn couple = aging != NULL ? (he_couple_of_fn)(void *)GetProcAddress(aging, HE_AGING_COUPLE_EXPORT) : NULL;
    int at = couple != NULL ? couple(index) : -1;
    return at >= 0 && at < (int)g_slots ? rec_at(at) : NULL;
}

/* A free ordinary Heathen in their camp wander. */
static int at_camp_free(int i, const unsigned char *r) {
    return i >= 0 && free_heathen(i, r) && ordinary(r) && i32(r, R_BEHAVIOUR) == CAMP_WANDER && g_flavour_item[i] == 0;
}

static int family_child(const unsigned char *r) {
    int age = i32(r, R_AGE);
    return age >= FAMILY_CHILD_MIN && age < ADULT;
}

/* The family at the camp: the partner first (an adult), then the children of either. */
static int family_at_camp(const unsigned char *parent, int index, unsigned char **out, int max) {
    unsigned char *partner = partner_of(index);
    int n = 0, i;
    if (partner != NULL && i32(partner, R_AGE) >= ADULT && at_camp_free(rec_index(partner), partner)) {
        out[n++] = partner;
    }
    for (i = 0; i < (int)g_slots && n < max; ++i) {
        unsigned char *r = rec_at(i);
        if (r != parent && r != partner && family_child(r) && at_camp_free(i, r)
            && (parent_of(parent, r) || (partner != NULL && parent_of(partner, r)))) {
            out[n++] = r;
        }
    }
    return n;
}

/* FAMILY TIME: 1 when queued. */
static int family_time(unsigned char *parent) {
    unsigned char *family[FAMILY_MAX];
    char lines[LOG_CAP];
    int index = rec_index(parent), n, k, spot[2], x, y, gx, gy;
    int *at;
    if (index < 0 || (n = family_at_camp(parent, index, family, FAMILY_MAX)) == 0) {
        return 0;
    }
    at = ((position_fn)(UINT_PTR)G_POSITION)(parent, NULL, spot);
    x = at[0];
    y = at[1];
    for (k = 0; k < n; ++k) {
        begin(family[k], L_FAMILY);
        ring_spot(family[k], x, y, k, n, &gx, &gy);
        walk_point(family[k], gx, gy, 150);
        listen_steps(family[k]);
        start(family[k]);
        went_out(family[k], ACT_FAMILY, 0);
    }
    begin(parent, L_FAMILY);
    wait_for(parent, 4);                                  /* the family walks up */
    teller_steps(parent);
    start(parent);
    log_begin(lines);
    log_who(lines, "  With: ", &parent, 1);
    log_who(lines, "  Joined: ", family, n);
    log_tribe(HL_KIND_FAMILY, lines);
    return 1;
}

/* CHILDREN LEARN FROM ADULTS: one of the parent's own children at the camp comes along to `area`, where the parent
   practises `skill`. */
static void take_child(unsigned char *parent, int area, int skill) {
    unsigned char *child = NULL;
    char lines[LOG_CAP];
    int i, count = 0, tribe, away, same;
    if (skill < 0 || skill > 5) {
        return;
    }
    for (i = 0; i < (int)g_slots; ++i) {                 /* no roll at all without a child at the camp */
        unsigned char *r = rec_at(i);
        if (family_child(r) && at_camp_free(i, r) && parent_of(parent, r) && rnd(++count) == 0) {
            child = r;
        }
    }
    if (child == NULL || rnd(100) >= LEARN_PERCENT) {
        return;
    }
    tally(&tribe, &away, &same, ACT_LEARN);
    if (away + 2 > away_cap(tribe)) {
        return;                                           /* the parent and the child would be too many out */
    }
    begin_with(child, join_label(label(L_LEARN), JOIN_FROM, parent));
    walk_area(child, area, 150);
    listen_steps(child);
    then(child, L_BACK);
    walk_area(child, A_CAMP, 0x64);
    start(child);
    went_out(child, ACT_LEARN, 1);
    plan_practice(child, skill);
    log_begin(lines);
    log_who(lines, "  Child: ", &child, 1);
    log_who(lines, "  Parent: ", &parent, 1);
    log_add(lines, "  Skill: ");
    log_add(lines, SKILL_WORD[skill]);
    log_add(lines, "\n");
    log_tribe(HL_KIND_LEARNED, lines);
}

/* ---- section 8: mourning at the Shrine, and the families' resting places ----------------------------------

   MOURNING (the owner, 2026-12-12; docs/wip/heathen-tribe-plan.md gap 6).  When a Heathen dies, Heathen Aging tells
   this companion as it makes the death (VvfpHeathenLifeDied, heathen_evo.h, before the partner is forgotten): their
   partner, their children and their parents -- each a living ordinary ADULT Heathen (the age rules: honoring the
   dead is an adult's, as the believers' chooser 0x46B0F0) -- will mourn them once over the next game day
   (MOURN_UNITS of the mourner's own units).  At each of a mourner's picks then, on MOURN_PERCENT, while the time out
   allows one more away, they walk to the Shrine to the Ancestors -- the ground in front of the mud hut, where the
   Heathens' graves are kept ("VVFP Heathen Mausoleum.dll") -- and stand in the believers' praising pose (as
   look_devotion), labeled "Mourning <name>", then walk back to the camp.  Once each, so its log record is never
   written twice.  Nothing is practised.
   FAMILY RESTING PLACES (gap 4A; no new art: New Believers has no night or sleeping to follow, so the family's place
   is used when they relax at the camp).  Each family -- a couple, or one adult -- has its own place, one of the
   REST_SPOTS camp cells (the camp's own walk area 0x39 cells on the walk map, spread around the fire), the same for
   both partners (by the lower identity of the two).  Any adult who does not dislike relaxing, alone or with family
   (the owner, 2026-12-12: "Anyone, now and then"), now and then rests there -- offered on one camp pick in
   REST_EVERY of each Heathen's, by a count, not a roll, so it is well under the other leisure choices and the
   picks' random draws stay as they were
   (the believers' relaxing gestures, 0x459790: "Resting at their family's place"), and each of their family at the
   camp (FAMILY TIME's) comes to rest beside them on REST_JOIN_PERCENT.
   THE LOG: each mourning is one "Mourned" record (Faction, Mourner, For); a rest that family joined, a "Family time"
   record with "Where: their family's resting place" (a rest alone is everyday leisure, as the believers'). */
#define MOURN_MAX 32
#define MOURN_UNITS 240                                   /* a game day: 24 hours of HE_UNITS_PER_HOUR */
#define MOURN_PERCENT 34
#define REST_SPOTS 8
#define REST_JOIN_PERCENT 50
#define REST_EVERY 6                                      /* the rest is offered on 1 camp pick in 6 */

static unsigned char g_rest_turn[256];

static int rest_turn(int index) {                         /* 1 on every REST_EVERY-th camp pick of this Heathen */
    if (index < 0 || index >= 256) {
        return 0;
    }
    g_rest_turn[index] = (unsigned char)((g_rest_turn[index] + 1u) % REST_EVERY);
    return g_rest_turn[index] == 0;
}
#define HL_KIND_MOURNED 31                                /* village_change_log.h VV_KIND_MOURNED: "Mourned" */

static struct { unsigned int who; int index, until; char dead[R_NAME_CAP + 1]; } g_mourn[MOURN_MAX];
static const short REST_SPOT[REST_SPOTS][2] = {
    { 1884, 1604 }, { 1900, 1620 }, { 1924, 1644 }, { 1956, 1644 },
    { 1988, 1636 }, { 2028, 1628 }, { 2084, 1604 }, { 2076, 1580 }
};

/* `words` and a name, cut to LABEL_LONGEST. */
static const char *name_label(const char *words, const char *name) {
    static char out[R_DOING_CAP];
    unsigned int n = 0, k;
    for (k = 0; words[k] != '\0' && n < LABEL_LONGEST; ++k) {
        out[n++] = words[k];
    }
    if (name[0] != '\0' && n + 1u < LABEL_LONGEST) {
        out[n++] = ' ';
        for (k = 0; name[k] != '\0' && n < LABEL_LONGEST; ++k) {
            out[n++] = name[k];
        }
    }
    out[n] = '\0';
    return out;
}

static int mourning_open(int k) {
    int i = g_mourn[k].index;
    return g_mourn[k].who != 0u && i >= 0 && i < (int)g_slots && i < 256 && identity(rec_at(i)) == g_mourn[k].who
        && g_units[i] < g_mourn[k].until;
}

static void mourner_add(int i, const char *dead) {
    unsigned char *r;
    int k, at = -1;
    if (i < 0 || i >= (int)g_slots || i >= 256) {
        return;
    }
    r = rec_at(i);
    if (!living(r) || !heathen(r) || !ordinary(r) || i32(r, R_AGE) < ADULT) {
        return;
    }
    for (k = 0; k < MOURN_MAX && at < 0; ++k) {
        if (!mourning_open(k)) {
            at = k;
        }
    }
    if (at < 0) {
        at = rnd(MOURN_MAX);                              /* thirty-two griefs at once: one gives way */
    }
    g_mourn[at].who = identity(r);
    g_mourn[at].index = i;
    g_mourn[at].until = g_units[i] + MOURN_UNITS;
    memcpy(g_mourn[at].dead, dead, sizeof g_mourn[at].dead);
}

/* MOURNING: 1 when this Heathen went to mourn. */
static int mourn(unsigned char *record, int index) {
    char lines[LOG_CAP];
    int k, tribe, away, same;
    for (k = 0; k < MOURN_MAX; ++k) {
        if (g_mourn[k].index == index && mourning_open(k)) {
            break;
        }
    }
    if (k == MOURN_MAX || rnd(100) >= MOURN_PERCENT) {
        return 0;
    }
    tally(&tribe, &away, &same, ACT_MOURN);
    if (away >= away_cap(tribe)) {
        return 0;
    }
    begin_with(record, name_label(label(L_MOURN), g_mourn[k].dead));
    walk_point(record, 2176 + rnd(96), 1576 + rnd(24), 0x64);
    gesture(record, 0x1E, 0x10);                          /* the believers' praising pose, as look_devotion */
    wait_for(record, rnd(4) + 4);
    gesture(record, 0x1E, 0x10);
    then(record, L_BACK);
    walk_area(record, A_CAMP, 0x64);
    start(record);
    went_out(record, ACT_MOURN, 1);
    log_begin(lines);
    log_who(lines, "  Mourner: ", &record, 1);
    log_add(lines, "  For: ");
    log_add(lines, g_mourn[k].dead);
    log_add(lines, "\n");
    log_tribe(HL_KIND_MOURNED, lines);
    g_mourn[k].who = 0u;                                  /* once */
    return 1;
}

static void rest_steps(unsigned char *r) {               /* 0x459790's gestures, as look_leisure's relaxing */
    gesture(r, rnd(20) + 20, 2);
    if (rnd(2) == 0) {
        gesture(r, rnd(20) + 20, 9);
    }
}

/* FAMILY RESTING PLACES: 1 when queued. */
static int family_rest(unsigned char *record) {
    unsigned char *family[FAMILY_MAX], *joined[FAMILY_MAX], *partner;
    char lines[LOG_CAP];
    unsigned int key = identity(record);
    int index = rec_index(record), n, m = 0, k, x, y, gx, gy;
    if (index < 0) {
        return 0;
    }
    partner = partner_of(index);
    if (partner != NULL && identity(partner) < key) {
        key = identity(partner);
    }
    x = REST_SPOT[key % REST_SPOTS][0];
    y = REST_SPOT[key % REST_SPOTS][1];
    n = family_at_camp(record, index, family, FAMILY_MAX);
    for (k = 0; k < n; ++k) {
        if (rnd(100) < REST_JOIN_PERCENT && !prefers(family[k], R_DISLIKES, DISLIKE_RELAX)) {
            joined[m++] = family[k];
        }
    }
    gx = x;
    gy = y;
    rg_reachable_goal(&RG_VV5, record, &gx, &gy);
    begin(record, L_REST);
    walk_point(record, gx, gy, 0x64);
    then(record, L_REST);                                 /* the "there" text, as every look's */
    rest_steps(record);
    start(record);
    for (k = 0; k < m; ++k) {
        gx = x + 16 * ((k % 3) - 1) + (k < 3 ? 0 : 8);
        gy = y + (k < 3 ? 16 : -16);
        rg_reachable_goal(&RG_VV5, joined[k], &gx, &gy);
        begin(joined[k], L_REST);
        walk_point(joined[k], gx, gy, 0x64);
        then(joined[k], L_REST);
        rest_steps(joined[k]);
        start(joined[k]);
        went_out(joined[k], ACT_REST, 0);
    }
    if (m > 0) {
        log_begin(lines);
        log_who(lines, "  With: ", &record, 1);
        log_who(lines, "  Joined: ", joined, m);
        log_add(lines, "  Where: their family's resting place\n");
        log_tribe(HL_KIND_FAMILY, lines);
    }
    return 1;
}

/* An adult's show action (the age rules: see the header's AGE RULES; the caller has checked the adult test).
   `out` 1: the Heathen is going out (THE TIME OUT): only what leaves the encampment is offered, while fewer than
   away_cap() are out; 0: staying at the camp, only what is done there.  Every place is open only once the believers
   have it (its puzzle, its building, its drawn ground: the owner, 2026-12-04, "they only can do actions at places
   that the villagers have restored"), believers there or not (THE SHARED SPOTS), no more than same_cap() on one
   action.
   THE JOB FOLLOWS THE SKILL (the owner, 2026-12-04: "heathens assigned to farming will preferentially 'harvest' in
   the noni bush, crops or lake. devotees honor at the shrine or the statue" and "heathens prefer to do their highest
   skill"): with a highest skill (best_skill, the game's own rule and tie-break), on 86 picks in 100 -- the game's
   own share for keeping a villager's preference, d100 <= 85 at 0x46A56B -- the choice is made among the open places
   that practise that skill, else among every open place, so it is never forced:
     Farming    the noni bushes, the farm plots, the lake;
     Devotion   the Shrine to the Ancestors at the mud hut, the statue;
     Research   the research table and the lab, the lab chalkboard (the owner, 2026-12-05);
     Healing    the medicine spot, its practice at the camp;
     Building   the huts, the mud hut and the standing totems (BUILDING PRACTICE), the exercise, its practice at
                the camp;
     Parenting  the Love Shack, a story to a Heathen child, its practice at the camp -- and on EMBRACE_SHARE of these
                an embrace (THE EMBRACE).
   Social actions (the talk, a story, an embrace) only ever take a Heathen partner (ONLY HEATHENS TOGETHER). */
static int show(unsigned char *record, int out) {
    int open[ACT_COUNT], areas[ACT_COUNT], count = 0, choice, area, age = i32(record, R_AGE), k, act;
    int tribe, away, same, trains = training(record), best = best_skill(record), may_go_out = out, build_kind = 0;
    int index = rec_index(record), retired = retired_elder(index, record), party = 0, wash_ok = 0, bath_ok = 0;
    int likes_water = prefers(record, R_LIKES, LIKE_WATER);
    int dislikes_water = prefers(record, R_DISLIKES, DISLIKE_WATER);
    unsigned char *partner, *child = NULL;
    if (index >= 0 && job_holder(index, record)) {
        best = choose_job(record, index, best);           /* the job held (THE EVEN SHARE OF JOBS) */
    }
    tally(&tribe, &away, &same, ACT_NONE);
    if (away >= away_cap(tribe)) {
        may_go_out = 0;
    }
    if (retired) {
        /* An elder has retired ("VVFP Heathen Aging.dll"; the owner, 2026-11-26: they "go to the encampment where
           younger ones will take their place"; 2026-12-05: retired Heathens do leisure like retired believers, but
           no jobs): leisure, chats, meals and the Clothing Hut door, never a job's place, practice or training. */
        trains = -1;
        best = -1;
    }
    if (out && !may_go_out) {
        return 0;                                         /* nobody more may be out: the camp's own life */
    }
#define OFFER(action, where) do { int s_, a_, t_; tally(&t_, &a_, &s_, (action)); \
        if (s_ < same_cap(t_)) { open[count] = (action); areas[count++] = (where); } } while (0)
    if (trains >= 0 && rnd(2) == 0) {
        /* A Heathen training a skill practises it on half their show actions, where believers practise it (each
           place under the same caps as any other show action). */
        int done = 1;
        if (trains == SKILL_PARENTING && try_embrace(record, index, out)) {
            return 1;
        }
        if (trains == SKILL_RESEARCH && may_go_out && chalkboard_open() && rnd(3) == 0 && !full(ACT_CHALKBOARD)) {
            look_chalkboard(record);
            went_out(record, ACT_CHALKBOARD, 1);
        } else if (trains == SKILL_RESEARCH && may_go_out && puzzle_done(P_KNOWING) && (area = lab_area()) != 0
                   && !full(ACT_LAB)) {
            look_lab(record, area);
            went_out(record, ACT_LAB, 1);
        } else if (trains == SKILL_FARMING && may_go_out && puzzle_done(P_FARM) && !in_use(A_CROPS)
                   && !full(ACT_CROPS)) {
            look_harvest(record, L_CROPS_GO, A_CROPS, 0, 0);
            went_out(record, ACT_CROPS, 1);
        } else if (trains == SKILL_HEALING && may_go_out && medicine_open() && rnd(2) == 0 && !full(ACT_MEDICINE)) {
            look_medicine(record);                        /* the believers' spot, or (below) the camp, half each */
            went_out(record, ACT_MEDICINE, 1);
        } else if (trains == SKILL_BUILDING && may_go_out && rnd(2) == 0 && (area = build_place(record, &build_kind)) != 0
                   && !full(ACT_BUILD)) {
            look_build(record, area, build_kind);
            went_out(record, ACT_BUILD, 1);
        } else if (trains == SKILL_BUILDING && may_go_out && exercise_open() && rnd(2) == 0
                   && !full(ACT_EXERCISE)) {
            look_exercise(record);
            went_out(record, ACT_EXERCISE, 1);
        } else if (!out && trains == SKILL_DEVOTION && !full(ACT_MUD_HUT)) {
            look_devotion(record);
            went_out(record, ACT_MUD_HUT, 0);
        } else if (!out && trains != SKILL_DEVOTION && !full(ACT_TRAINING)) {
            look_training(record, trains);
            went_out(record, ACT_TRAINING, 0);
        } else {
            done = 0;                                     /* every place full: an ordinary show action */
        }
        if (done) {
            plan_practice(record, trains);
            return 1;
        }
    }
    if (may_go_out && !retired) {
        if (puzzle_done(P_FENCE) && !in_use(A_NONI)) OFFER(ACT_NONI, A_NONI);
        if (puzzle_done(P_FARM) && !in_use(A_CROPS)) OFFER(ACT_CROPS, A_CROPS);
        if (puzzle_done(P_LAKE) && !in_use(A_LAKE)) OFFER(ACT_FISH, A_LAKE);
        if ((puzzle_done(P_IDOL) || statue_unfinished()) && area_drawn(A_STATUE) && !in_use(A_STATUE)) {
            OFFER(ACT_STATUE, A_STATUE);
        }
        if (puzzle_done(P_KNOWING) && (area = lab_area()) != 0) OFFER(ACT_LAB, area);
        if (chalkboard_open()) OFFER(ACT_CHALKBOARD, A_PROOF_1);
        if (medicine_open()) OFFER(ACT_MEDICINE, A_MEDICINE);
        if (exercise_open()) OFFER(ACT_EXERCISE, 0x73);
        if ((area = build_place(record, &build_kind)) != 0) OFFER(ACT_BUILD, area);
        if (age >= LOVE_FIRST && age < LOVE_LAST && (area = building_area(SITE_LOVE)) != 0 && !in_use(area)) {
            OFFER(ACT_LOVE, area);                        /* Parenting practised (the owner, 2026-12-05) */
        }
        if (area_drawn(A_STORY_TELL) && area_drawn(A_STORY_LISTEN) && room_for_two()
            && (child = story_child(record)) != NULL) {   /* the teller and the child both go out */
            OFFER(ACT_STORY, A_STORY_TELL);
        }
    }
    if (may_go_out) {
        if (puzzle_done(P_RAINBOW) && !prefers(record, R_DISLIKES, DISLIKE_WATER)
            && !prefers(record, R_DISLIKES, DISLIKE_SWIM) && area_drawn(A_POOLS) && !in_use(A_POOLS)) {
            int room_;
            party = pool_party(&room_);                   /* a party or a soak, each under its own cap */
            if (room_) {
                open[count] = ACT_POOLS;
                areas[count++] = A_POOLS;
                if (likes_water) {                        /* WATER LIKES: twice the weight */
                    open[count] = ACT_POOLS;
                    areas[count++] = A_POOLS;
                }
            }
        }
        if (puzzle_done(P_LAKE) && !prefers(record, R_DISLIKES, DISLIKE_WATER)
            && !prefers(record, R_DISLIKES, DISLIKE_SWIM)) {
            area = rnd(2) == 0 ? A_LAKE : A_SWIM_2;       /* 0x45BFAF: half and half */
            if (!area_drawn(area) || in_use(area)) {
                area = area == A_LAKE ? A_SWIM_2 : A_LAKE;
            }
            if (area_drawn(area) && !in_use(area)) {
                OFFER(ACT_SWIM, area);
            }
        }
        if ((area = building_area(SITE_CLOTHING)) != 0 && !in_use(area)) OFFER(ACT_CLOTHING, area);
        for (k = 0; k < LEISURE_COUNT; ++k) {
            if (k == LEISURE_LAKE && (!puzzle_done(P_LAKE) || prefers(record, R_DISLIKES, DISLIKE_WATER))) {
                continue;
            }
            if (k == LEISURE_FALLS && (prefers(record, R_DISLIKES, DISLIKE_WATER)
                                       || prefers(record, R_DISLIKES, DISLIKE_FALLS))) {
                continue;
            }
            if ((k == LEISURE_DANCE && prefers(record, R_DISLIKES, DISLIKE_DANCE))
                || (k == LEISURE_RELAX && prefers(record, R_DISLIKES, DISLIKE_RELAX))) {
                continue;                                 /* SHOW DISLIKES (0x46A93E, 0x46A9DE) */
            }
            if (k == LEISURE_BATH) {
                continue;                                 /* one choice with washing, just below */
            }
            if (k == LEISURE_WASH) {
                /* Washing in the stream and bathing are the believers' ONE leisure choice (0x46A610's case 4,
                   0x46A740), so one option here at the normal weight; which of the two is drawn after the pick.
                   Bathing before and after the Rainbow Totem (the owner, 2026-12-06: "Heathens can bathe both
                   before and after the totem"), never for a Heathen who dislikes water (the owner, 2026-12-06:
                   "if they dislike water they dont have to bathe"; WATER LIKES).  Each of the two only while its
                   place is open and under its own same-action cap. */
                int s_, a_, t_;
                tally(&t_, &a_, &s_, ACT_LEISURE + LEISURE_WASH);
                wash_ok = !in_use(LEISURE[LEISURE_WASH].area) && s_ < same_cap(t_);
                tally(&t_, &a_, &s_, ACT_LEISURE + LEISURE_BATH);
                bath_ok = !dislikes_water && !in_use(LEISURE[LEISURE_BATH].area) && s_ < same_cap(t_);
                if (wash_ok || bath_ok) {
                    open[count] = ACT_LEISURE + LEISURE_WASH;
                    areas[count++] = LEISURE[LEISURE_WASH].area;
                }
                if (bath_ok && likes_water) {             /* WATER LIKES: a second chance, bathing alone */
                    open[count] = ACT_LEISURE + LEISURE_BATH;
                    areas[count++] = LEISURE[LEISURE_BATH].area;
                }
                continue;
            }
            if (!in_use(LEISURE[k].area)) {
                OFFER(ACT_LEISURE + k, LEISURE[k].area);
            }
        }
    }
    if (!out) {
        OFFER(ACT_MEAL, A_CAMP);
        if (retired) {
            OFFER(ACT_ELDER_STORY, A_CAMP);               /* STORYTELLING ELDERS */
        }
        {
            unsigned char *family[1];
            if (family_at_camp(record, index, family, 1) > 0) {
                OFFER(ACT_FAMILY, A_CAMP);                /* FAMILY TIME */
            }
        }
        if (rest_turn(index) && !prefers(record, R_DISLIKES, DISLIKE_RELAX)) {
            OFFER(ACT_REST, A_CAMP);                      /* FAMILY RESTING PLACES: anyone, now and then */
        }
        if (!retired) {
            OFFER(ACT_MUD_HUT, A_CAMP);                   /* Devotion practiced: a job's */
        }
        if (best == SKILL_PARENTING || best == SKILL_HEALING || best == SKILL_BUILDING) {
            OFFER(ACT_TRAINING, A_CAMP);                  /* that skill's practice at the camp */
        }
        {
            /* A Heathen-to-Heathen chat counts as one PAIR against the same-action cap (the partner and this
               Heathen both go out on it): a new pair only while fewer pairs than the cap are chatting, so Quiet
               allows one pair, never three Heathens (Codex, PR #899). */
            int s_, a_, t_;
            tally(&t_, &a_, &s_, ACT_CHAT);
            if ((s_ + 1) / 2 < same_cap(t_) && !prefers(record, R_DISLIKES, DISLIKE_TALK)) {   /* 0x46A976 */
                open[count] = ACT_CHAT;
                areas[count++] = A_CAMP;
            }
        }
    }
#undef OFFER
    if (count == 0) {
        return 0;
    }
    choice = -1;
    if (best >= 0 && rnd(100) <= 85) {
        /* The highest skill's places among those open, each equally likely. */
        int preferred[ACT_COUNT], n = 0;
        for (k = 0; k < count; ++k) {
            if (action_skill(open[k]) == best || (open[k] == ACT_TRAINING && best != SKILL_DEVOTION)) {
                preferred[n++] = k;
            }
        }
        if (n > 0) {
            choice = preferred[rnd(n)];
        }
    }
    if (choice < 0) {
        choice = rnd(count);
    }
    area = areas[choice];
    act = open[choice];
    if (act == ACT_LEISURE + LEISURE_WASH) {
        /* The believers' one choice (0x46A740): bathing on 75 in 100 with the Rainbow Totem down, 25 before it,
           washing in the stream otherwise -- the other one when the drawn one is not open here. */
        int bath = rnd(100) < (puzzle_done(P_RAINBOW) ? 75 : 25);
        if (bath ? !bath_ok : !wash_ok) {
            bath = !bath;
        }
        act = ACT_LEISURE + (bath ? LEISURE_BATH : LEISURE_WASH);
        area = LEISURE[act - ACT_LEISURE].area;
    }
    if (!retired && (action_skill(act) == SKILL_PARENTING || (act == ACT_TRAINING && best == SKILL_PARENTING))
        && try_embrace(record, index, out)) {
        return 1;                                         /* a Parenting pick, made an embrace (THE EMBRACE) */
    }
    g_planned_now = NULL;
    switch (act) {
    case ACT_NONI: look_harvest(record, L_NONI_GO, area, 0, 0); plan_practice(record, SKILL_FARMING); break;
    case ACT_CROPS: look_harvest(record, L_CROPS_GO, area, 0, 0); plan_practice(record, SKILL_FARMING); break;
    case ACT_FISH: look_harvest(record, L_FISH_GO, area, 0x38, 1); plan_practice(record, SKILL_FARMING); break;
    case ACT_POOLS:
        if (party) {
            look_pool_party(record, area);
            act = ACT_PARTY;
        } else {
            look_soak(record, area);
        }
        break;
    case ACT_SWIM: look_swim(record, area); break;
    case ACT_STATUE:
        if (look_statue(record, area)) {
            plan_practice(record, SKILL_DEVOTION);
        }
        break;
    case ACT_LAB: look_lab(record, area); plan_practice(record, SKILL_RESEARCH); break;
    case ACT_CHALKBOARD: look_chalkboard(record); plan_practice(record, SKILL_RESEARCH); break;
    case ACT_MEDICINE: look_medicine(record); plan_practice(record, SKILL_HEALING); break;
    case ACT_EXERCISE: look_exercise(record); plan_practice(record, SKILL_BUILDING); break;
    case ACT_BUILD: look_build(record, area, build_kind); plan_practice(record, SKILL_BUILDING); break;
    case ACT_LOVE: look_visit(record, L_LOVE_GO, 0, area); plan_practice(record, SKILL_PARENTING); break;
    case ACT_STORY:
        look_story(record, child);
        went_out(child, ACT_LISTEN, 1);
        plan_practice(record, SKILL_PARENTING);
        break;
    case ACT_CLOTHING: look_visit(record, L_CLOTHING_GO, 0, area); break;
    case ACT_MEAL:
        if (!shared_meal(record)) {
            look_meal(record);
        }
        break;
    case ACT_ELDER_STORY:
        if (!elder_story(record)) {
            return 0;                                     /* nobody at the camp to listen: the stock Heathen AI */
        }
        break;
    case ACT_FAMILY:
        if (!family_time(record)) {
            return 0;
        }
        break;
    case ACT_REST: (void)family_rest(record); break;
    case ACT_MUD_HUT: look_devotion(record); plan_practice(record, SKILL_DEVOTION); break;
    case ACT_TRAINING: look_training(record, best); plan_practice(record, best); break;
    case ACT_CHAT:
        partner = chat_partner(record);
        if (partner == NULL) {
            return 0;                                     /* nobody free to talk: the stock Heathen AI */
        }
        look_chat(record, partner);
        went_out(partner, ACT_CHAT, 0);
        break;
    default: look_leisure(record, act - ACT_LEISURE); break;
    }
    if (index >= 0 && area != A_CAMP && g_planned_now == record && g_practice[index] > 0
        && g_practice_who[index] == identity(record)) {
        take_child(record, area, g_practice[index] - 1);  /* CHILDREN LEARN FROM ADULTS */
    }
    went_out(record, act, area != A_CAMP);
    return 1;
}

/* The picker's Heathen branch: 1 when a look was queued here, 0 for the stock Heathen AI. */
static int __cdecl pick(unsigned char *record) {
    __try {
        int index = rec_index(record), out, rested, tribe, away, same, act;
        if (index < 0 || !heathen(record) || !ordinary(record)) {
            return 0;
        }
        /* A pretend find ends here, before anything else (rain included) can hand the record to the stock AI with
           the carried sprite still set. */
        clear_flavour(record, index);
        paced(record, index);
        account(index);                                   /* the time since the last pick, by what it was */
        g_out[index] = 0;                                 /* whatever it was out on has ended */
        if (raining()) {
            return 0;
        }
        if (record[R_SICK] != 0) {
            look_sick(record);
            return 1;
        }
        if (visiting(index)) {                            /* a doctor between visits: the stock AI */
            return 0;
        }
        if (i32(record, R_PREGNANT) != 0) {
            return 0;
        }
        rested = cooldown() <= 0 || g_units[index] - g_last_out[index] >= cooldown();
        out = wants_out(index) && rested;
        if (i32(record, R_AGE) < ADULT) {
            /* A child: only what a believer child does that a Heathen child does not in stock -- play in the
               nursery while an adult teaches at the nursery school (0x46E433..0x46E472; 0x43A810), and bring a
               find home (the believer children's pick-up, flavour only) -- on the child's time out. */
            int in_nursery, nursery = ((teacher_fn)(UINT_PTR)G_TEACHER)() && area_drawn(A_NURSERY_PLAY);
            int spot = rnd(2) == 0 ? 0x4C : 0x51;         /* where the believer children look (0x456C10) */
            tally(&tribe, &away, &in_nursery, ACT_NURSERY);
            tally(&tribe, &away, &same, ACT_FIND);
            if (!out || away >= away_cap(tribe)) {
                return 0;
            }
            /* The same-action cap holds for nursery play too (Codex, PR #899): a full nursery falls back to a find. */
            nursery = nursery && in_nursery < same_cap(tribe);
            if (nursery && (rnd(2) == 0 || in_use(spot))) {
                look_visit(record, 0, T_NURSERY_PLAY, A_NURSERY_PLAY);
                went_out(record, ACT_NURSERY, 1);
                return 1;
            }
            if (same < same_cap(tribe) && !in_use(spot)) {
                g_flavour_item[index] = look_find(record, spot);
                went_out(record, ACT_FIND, 1);
                return 1;
            }
            return 0;
        }
        /* THE TOTEMS' OWN ACTIONS GO ON: rolled on every adult pick (not a retired elder's), at the totem's own
           share of the tribe's picks, whatever the time out says, while fewer than away_cap() are out and the
           options file's outing_cooldown (if any) has passed. */
        if (rested && !retired_elder(index, record) && (act = totem_act()) >= 0
            && !(act == TA_BATH && prefers(record, R_DISLIKES, DISLIKE_WATER))) {   /* WATER LIKES */
            tally(&tribe, &away, &same, ACT_TOTEM);
            if (away < away_cap(tribe)) {
                look_totem_act(record, act);
                went_out(record, ACT_TOTEM, 1);
                return 1;
            }
        }
        /* THE TRIBE GATHERS: the Chief's gathering, when due, before anything else of the Chief's. */
        if (chief(index, record) && !retired_elder(index, record) && gathering_due(index, record)
            && gather(record, index)) {
            return 1;
        }
        if (mourn(record, index)) {                       /* MOURNING, over the day after a death */
            return 1;
        }
        if (out && show(record, 1)) {
            return 1;
        }
        if (rnd(100) >= g_show_percent) {
            return 0;                                     /* the camp's own life */
        }
        return show(record, 0);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

/* ---- sickness and the doctors ----------------------------------------------------------------------------- */

static int onset(const unsigned char *record) {           /* 0x472F7C..0x472F9B with 0x465F50 */
    int level;
    if (easiest() && rnd(100) < 50) {                     /* 0x472F97 */
        return 0;
    }
    if (easiest() && rnd(100) < 50) {                     /* 0x465F6E */
        return 0;
    }
    level = medicine();
    if ((level == 1 && rnd(1440) <= 3) || (level == 2 && rnd(2460) <= 3) || (level == 3 && rnd(5400) <= 2)) {
        return 1;
    }
    return elder(record) && rnd(1000) <= 14;
}

static int can_heal(const unsigned char *record) {
    return heathen(record) && ordinary(record) && i32(record, R_AGE) >= ADULT && record[R_SICK] == 0
        && i32(record, R_PREGNANT) == 0 && record[R_HELD] == 0 && (int)skill(record, SKILL_HEALING) >= 1
        && !in_encounter(record);
}

static void end_visit(int patient) {
    int doctor = g_doctor[patient] - 1;
    if (doctor >= 0 && g_visiting[doctor] == patient + 1) {
        g_visiting[doctor] = 0;
    }
    g_doctor[patient] = 0;
    g_waited[patient] = 0;
}

/* A record that is no longer a doctor's visit forgets it. */
static void forget_visits_of(int index) {
    int patient = g_visiting[index] - 1;
    if (patient >= 0 && g_doctor[patient] == index + 1) {
        end_visit(patient);
    }
    g_visiting[index] = 0;
}

/* 1 while the doctor in record `index` is on a visit to a patient who still needs it (a patient who died,
   converted, got well or left is forgotten here, so the doctor is free again). */
static int visiting(int index) {
    int patient = g_visiting[index] - 1;
    const unsigned char *who;
    if (patient < 0) {
        return 0;
    }
    who = rec_at(patient);
    if (g_doctor[patient] == index + 1 && heathen(who) && who[R_SICK] != 0
        && identity(who) == g_patient_who[patient]) {
        return 1;
    }
    forget_visits_of(index);
    return 0;
}

static void heal(int index, unsigned char *patient) {
    int doctor = g_doctor[index] - 1, best = -1, any = 0, i;
    float best_skill = 0.0f;
    if (doctor >= 0) {
        unsigned char *who = rec_at(doctor);
        if (can_heal(who) && identity(who) == g_doctor_who[index] && identity(patient) == g_patient_who[index]) {
            if (++g_waited[index] >= CURE_UNITS) {
                end_visit(index);
                if (practise(who, SKILL_HEALING)) {
                    patient[R_SICK] = 0;                  /* 0x468CCB; People Cured never counted */
                }
            }
            return;
        }
        end_visit(index);
    }
    for (i = 0; i < (int)g_slots; ++i) {
        unsigned char *candidate = rec_at(i);
        if (i == index || !can_heal(candidate)) {
            continue;
        }
        any = 1;
        if (!visiting(i) && (best < 0 || skill(candidate, SKILL_HEALING) > best_skill)) {
            best = i;
            best_skill = skill(candidate, SKILL_HEALING);
        }
    }
    if (best >= 0) {
        unsigned char *who = rec_at(best);
        g_doctor[index] = best + 1;
        g_doctor_who[index] = identity(who);
        g_patient_who[index] = identity(patient);
        g_waited[index] = 0;
        g_visiting[best] = index + 1;
        if (patient[R_HELD] == 0 && !in_encounter(patient)) {
            look_waiting(patient);
        }
        look_healing(who, patient);
        return;
    }
    if (!any && rnd(SELF_CURE) == 0) {
        patient[R_SICK] = 0;                              /* well on their own */
    }
}

/* DEATHS AND THE FOOD (the owner, 2026-12-04: "nonprotected heathens can die from events, starvation, disease like
   normal villagers.", "let's say that the heathens "have" the same amount of food in their village as the believers.
   so if the believers starve so do the heathens.", "Chief anf protected heathens can only die of Old age.", "Puzzle
   heathens can't get disease besides the sick heathen puzzle. And they cant starve"; show roles: "Protected").
   A MORTAL Heathen is an ordinary one (role 0..11) who holds no Chief's or Master's role, real or for show
   (HE_LIFE_HELD); every other Heathen is protected and keeps the life below as before (no starvation, a sick one
   never below the floor, no new sickness for a show role).  A mortal Heathen's unit is the believers' own
   (0x472C90), reading the village's food store [0x51D34C] and never changing it (nothing a Heathen does takes any
   of it: THE MEAL):
     low food     0x472D66..0x472D97: at 500 or less, on rand(100) >= 50 (no meal) then rand(100) < 30, one point
                  (cause 1, Starvation);
     no food      0x472DFB..0x472E4B: at 0 or less, on rand(100) <= 75, on the hardest difficulty (+0x17D54 = 2),
                  or when the record's counter +0x1B94 is a multiple of 6, one point (cause 1); then
                  0x472E50..0x472E9B: at 20 or less with that counter odd and no multiple of 6, rand(100) <= 30, one
                  back;
     sickness     0x472EA0..0x472ED1: sick, rand(100) <= 60 and (above 20 or rand(100) <= 30), one point (cause 0,
                  Disease) -- no floor;
     getting well 0x472EE2: only while there is food (above 0) and not sick.
   The last point is never written: the unit answers HE_LIFE_DIES (with HE_LIFE_STARVED for cause 1) and Heathen
   Aging's gone() makes the death, so the grave, the Death record and its cause, the skin tone line and the
   statistics (Heathens never count) follow its one path. */
#define LOW_FOOD 500
#define R_COUNTER 0x1B94u
#define HARDEST 2

static int hardest(void) {
    const unsigned char *game = ((game_fn)(UINT_PTR)G_GAME)();
    return game != NULL && *(const int *)(game + G_DIFFICULTY) == HARDEST;
}

/* THE CATCH-UP JOB TURNS (the owner, 2026-12-11: "heathens should be able to practice skills etc during catch up
   too!! (like believers)").  A catch-up (the load-time catch-up, a Time Warp) never runs the picker, so no show
   action is planned there.  The believers' unit gives job turns instead (0x4732E1..0x473326): while the record is
   still more than 2 units behind (age - processed age > 2, 0x4732EB; Heathen Aging has already advanced the processed
   age, as the stock unit has by then), an adult (280, 0x4732FC) who is not sick (0x4732F0) and not pregnant or
   nursing (0x4732F6) gets 4 turns of 0x46E8E0, each only with 20 health or more (0x46E90B).  A turn is the job
   chooser 0x46A3C0 and its job run at once (0x46E020), whose skill-check step is the practice.  A Heathen's turn is
   the same chooser's rule with the Heathen's own job in place of the believers' highest skill and checkmark:
     rest     rand(100) < 15 unless the Heathen likes work (preference 0x2B, 0x46A3D4..0x46A3EE), then 70 in 100 for
              one who dislikes it (0x46A3F4..0x46A418): no practice;
     training an untrained Heathen (TRAINING) practises the skill they train on half the turns, as on half their show
              actions live;
     the job  the job held (THE EVEN SHARE OF JOBS) or, for one who holds none, the highest skill; only while its
              places are open (job_open) and above 5 (0x46A594), and then on rand(100) < skill + 40 (0x46A599..0x46A5A8);
              the practice is this companion's practise() (the believers' skill check with the Learning tech).
   A retired elder does leisure, never a job (the owner, 2026-12-05), and a doctor on a visit is busy, as live.  Only
   skills change: nothing of the believers' (food, tech points, Divine Energy, buildings, People Cured) is touched,
   no step is queued, and the game's rand is never drawn.  The skills these turns raise are logged as a believer's
   are: the Cause of Death companion's "Daily changes" record (cod_daily.inc) covers every Heathen, one record for
   the whole catch-up ("Changed by: Everyday life"). */
#define R_PROCESSED 0x1C3Cu
#define CATCH_UP_BEHIND 2
#define CATCH_UP_TURNS 4
#define TURN_HEALTH 20
#define PREF_WORK 0x2B
#define TURN_REST 15
#define TURN_REST_DISLIKE 70
#define TURN_SKILL_MIN 5
#define TURN_SKILL_ODDS 40

static void catch_up_turns(int index, unsigned char *record) {
    int turn, trains, job;
    if (i32(record, R_AGE) - i32(record, R_PROCESSED) <= CATCH_UP_BEHIND || i32(record, R_PREGNANT) != 0
        || retired_elder(index, record) || visiting(index)) {
        return;
    }
    for (turn = 0; turn < CATCH_UP_TURNS; ++turn) {
        if (i32(record, R_HEALTH) < TURN_HEALTH || record[R_SICK] != 0) {
            return;
        }
        if (rnd(100) < TURN_REST && !prefers(record, R_LIKES, PREF_WORK)) {
            continue;
        }
        if (prefers(record, R_DISLIKES, PREF_WORK) && rnd(100) < TURN_REST_DISLIKE) {
            continue;
        }
        trains = training(record);
        if (trains >= 0 && rnd(2) == 0) {
            practise(record, trains);
            continue;
        }
        job = best_skill(record);
        if (job_holder(index, record)) {
            job = choose_job(record, index, job);
        }
        if (job >= 0 && job_open(job) && (int)skill(record, job) > TURN_SKILL_MIN
            && rnd(100) < (int)skill(record, job) + TURN_SKILL_ODDS) {
            practise(record, job);
        }
    }
}

static int life_unit(int index, unsigned char *record) {
    int health = i32(record, R_HEALTH), was = health, sick = record[R_SICK] != 0 && ordinary(record);
    int mortal = ordinary(record) && !held(index, record), cause = -1;
    int food = *(const volatile int *)(UINT_PTR)G_FOOD;
    paced(record, index);
    ++g_units[index];
    train_sync();
    if (!ordinary(record)) {
        g_practice[index] = 0;
        return 0;                                         /* a puzzle Heathen before the solve: the stock life */
    }
    if (mortal) {
        int counter = i32(record, R_COUNTER);
        if (food <= LOW_FOOD && rnd(100) >= 50 && rnd(100) < 30 && --health <= 0) {
            cause = 1;
        }
        if (cause < 0 && food <= 0 && (rnd(100) <= 75 || hardest() || counter % 6 == 0)) {
            if (--health <= 0) {
                cause = 1;
            } else if (health <= 20 && counter % 2 == 1 && counter % 6 != 0 && rnd(100) <= 30) {
                health += 1;
            }
        }
        if (cause < 0 && sick && rnd(100) <= 60 && (health > 20 || rnd(100) <= 30) && --health <= 0) {
            cause = 0;
        }
        if (cause >= 0) {
            g_practice[index] = 0;
            return HE_LIFE_DIES | (cause == 1 ? HE_LIFE_STARVED : 0);    /* health left as it was: gone() */
        }
    } else if (sick && rnd(100) <= 60 && (health > 20 || rnd(100) <= 30) && health > g_floor) {
        health -= 1;                                      /* 0x472ED1, never below the floor */
    }
    if (!sick && (!mortal || food > 0) && (!elder(record) || rnd(100) < 20)) {
        health = health + 1 > 100 ? 100 : health + 1;     /* 0x472F65..0x472F77 */
    }
    if (health != was && health > 0) {
        *(int *)(record + R_HEALTH) = health;
    }
    if (!sick) {
        if (mortal && onset(record)) {
            record[R_SICK] = 1;
            forget_visits_of(index);
            if (record[R_HELD] == 0 && !in_encounter(record)) {
                look_sick(record);                        /* as 0x472FAC..0x472FC1 start behaviour 0x20 */
            }
        }
    } else if (ordinary(record)) {
        heal(index, record);                              /* a puzzle Heathen: the stock skip clears it */
    }
    if (record[R_SICK] == 0 && ordinary(record) && i32(record, R_AGE) >= ADULT) {
        int planned = g_practice[index] - 1;
        train_update(record);
        if (planned >= 0 && g_practice_who[index] == identity(record)) {
            practise(record, planned);
        } else if (rnd(PRACTICE_ROLL) == 0) {
            practise(record, role_skill(record));
        }
        catch_up_turns(index, record);
    } else if (record[R_SICK] == 0 && ordinary(record) && g_practice[index] > 0
               && g_practice_who[index] == identity(record) && rnd(LEARN_ODDS) == 0) {
        practise(record, g_practice[index] - 1);          /* a child who watched a parent (section 7) */
    }
    g_practice[index] = 0;
    return 0;
}

/* ---- the exports ------------------------------------------------------------------------------------------ */

/* "VVFP Heathen Aging.dll" (heathen_evo.h section 3): one unit (HE_LIFE_UNIT) or the sick-byte question
   (HE_LIFE_IDLE) for a living aging Heathen; HE_LIFE_ROW must be set.  HE_LIFE_KEEP_SICK | HE_LIFE_HANDLED, or 0
   for the stock rule. */
int __stdcall VvfpHeathenLifeUnit(unsigned char *record, int flags) {
    int answer = 0, index, dies = 0;
    if (!g_installed || (flags & HE_LIFE_ROW) == 0 || record == NULL) {
        return 0;
    }
    __try {
        index = rec_index(record);
        if (index < 0 || !heathen(record)) {
            if (index >= 0) {
                forget_visits_of(index);
            }
            return 0;
        }
        if (g_paced_who[index] == identity(record)) {
            account(index);                               /* every pass: a long outing is counted in full */
        }
        if ((flags & 0xFF) == HE_LIFE_UNIT) {
            g_held[index] = (flags & HE_LIFE_HELD) != 0;  /* a Chief or Master for show: no job */
            g_held_who[index] = identity(record);
            dies = life_unit(index, record);
        }
        /* (the owner, 2026-12-04: "Puzzle heathens = vanilla game. Don't alter their puzzles or curing behavior":
           a puzzle Heathen's sick byte is never kept, so the stock skip 0x472CC0..0x472CD2 clears it as ever) */
        answer = (record[R_SICK] != 0 && ordinary(record) ? HE_LIFE_KEEP_SICK : 0) | HE_LIFE_HANDLED | dies;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        answer = 0;
    }
    return answer;
}

/* 1 when the splice is installed, else 0. */
int __stdcall VvfpHeathenLifeInstalled(void) {
    return g_installed;
}

/* The record index of the Heathen that the Heathen in record `index` embraces now (THE EMBRACE), or -1
   (heathen_evo.h HE_LIFE_EMBRACING_EXPORT: Heathen Aging's births prefer such a pair when one is due). */
/* heathen_evo.h HE_LIFE_DIED_EXPORT: a Heathen died (Heathen Aging's gone()); `partner` their living partner's record
   index or -1.  Their partner, children and parents will mourn them (MOURNING, section 8). */
void __stdcall VvfpHeathenLifeDied(const unsigned char *record, int partner) {
    char dead[R_NAME_CAP + 1];
    int i;
    __try {
        if (!g_installed || record == NULL) {
            return;
        }
        memcpy(dead, record + R_NAME, R_NAME_CAP);
        dead[R_NAME_CAP] = '\0';
        mourner_add(partner, dead);
        for (i = 0; i < (int)g_slots && i < 256; ++i) {
            const unsigned char *r = rec_at(i);
            if (r != record && i != partner && (parent_of(record, r) || parent_of(r, record))) {
                mourner_add(i, dead);
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return;
    }
}

int __stdcall VvfpHeathenLifeEmbracing(int index) {
    int other = -1;
    __try {
        if (g_installed) {
            other = embracing_now(index);
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        other = -1;
    }
    return other;
}

/* ---- the splice ------------------------------------------------------------------------------------------- */

static const unsigned int g_pick_believer = PICK_BELIEVER;
static const unsigned int g_pick_heathen = PICK_HEATHEN;
static const unsigned int g_pick_done = PICK_DONE;

/* In place of 0x46F0BA's `cmp byte [edx+0x1CEC], bl; je 0x46F0CF` (esi = edx = the record, ebx = 0). */
__declspec(naked) static void pick_stub(void) {
    __asm {
        cmp byte ptr [edx + 0x1CEC], 0
        jne heathen_branch
        jmp dword ptr [g_pick_believer]
    heathen_branch:
        pushad
        push esi
        call pick
        add esp, 4
        mov dword ptr [g_pick_result], eax
        popad
        cmp dword ptr [g_pick_result], 0
        jne queued
        jmp dword ptr [g_pick_heathen]
    queued:
        jmp dword ptr [g_pick_done]
    }
}

static const unsigned char PICK_STOCK[8] = { 0x38, 0x9A, 0xEC, 0x1C, 0x00, 0x00, 0x74, 0x0D };

/* ---- the carry setter's listener calls (0x466420: thiscall on the record, (item, -1 none)) -----------------
   0x466434 `call 0x413750` (the pick-up listeners: may the record take `item`? vf0 0x413DC0 takes the nearest item
   of that kind off the map) and 0x466464 `call 0x4137C0` (the release listeners: vf1 0x4146B0 credits a mushroom or
   a collectible put down).  Both thiscall, ecx = 0x4DB790, (record, item), ret 8.  For a Heathen's pretend find
   neither is called: the pick-up answers 1 (the carry is stored, the sprite shows), the release does nothing (the
   carry is already -1, 0x46645A).  Anything else goes to the stock routine with its arguments untouched. */

/* 1 when `record` setting `item` is a pretend find's carry step: a Heathen, its find queued (look_find), and still
   in that look (behaviour CAMP_WANDER; a player's drop on an item gives the pick behaviour 0x23 / 0x24, 0x4136FC). */
static int __cdecl pretend_pickup(unsigned char *record, int item) {
    __try {
        int index = rec_index(record);
        if (index < 0 || item <= 0 || !heathen(record)) {
            return 0;
        }
        if (g_flavour_item[index] == item && i32(record, R_BEHAVIOUR) == CAMP_WANDER) {
            return 1;
        }
        g_flavour_item[index] = 0;                         /* a real carry: whatever find was queued is over */
        return 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

/* 1 when `record` putting `item` down is a pretend find being released (by any stop): it is then forgotten. */
static int __cdecl pretend_release(unsigned char *record, int item) {
    __try {
        int index = rec_index(record);
        if (index < 0 || item <= 0 || !heathen(record) || g_flavour_item[index] != item) {
            return 0;
        }
        g_flavour_item[index] = 0;
        return 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

#define SITE_PICKUP 0x466434u
#define SITE_RELEASE 0x466464u
static const unsigned int g_listeners_pickup = 0x413750u;
static const unsigned int g_listeners_release = 0x4137C0u;
static int g_carry_result;
/* `call 0x413750` / `call 0x4137C0` at those sites (rel32 from the next instruction). */
static const unsigned char PICKUP_STOCK[5] = { 0xE8, 0x17, 0xD3, 0xFA, 0xFF };
static const unsigned char RELEASE_STOCK[5] = { 0xE8, 0x57, 0xD3, 0xFA, 0xFF };

/* Called in place of 0x413750: [esp] the return (0x466439), [esp+4] the record, [esp+8] the item, ecx 0x4DB790. */
__declspec(naked) static void pickup_stub(void) {
    __asm {
        pushad
        push dword ptr [esp + 0x28]
        push dword ptr [esp + 0x28]
        call pretend_pickup
        add esp, 8
        mov dword ptr [g_carry_result], eax
        popad
        cmp dword ptr [g_carry_result], 0
        jne pretend
        jmp dword ptr [g_listeners_pickup]
    pretend:
        mov al, 1
        ret 8
    }
}

/* Called in place of 0x4137C0: [esp] the return (0x466469), [esp+4] the record, [esp+8] the item, ecx 0x4DB790. */
__declspec(naked) static void release_stub(void) {
    __asm {
        pushad
        push dword ptr [esp + 0x28]
        push dword ptr [esp + 0x28]
        call pretend_release
        add esp, 8
        mov dword ptr [g_carry_result], eax
        popad
        cmp dword ptr [g_carry_result], 0
        jne pretend
        jmp dword ptr [g_listeners_release]
    pretend:
        ret 8
    }
}

static const unsigned int g_cure_sick = CURE_SICK;
static const unsigned int g_cure_not_sick = CURE_NOT_SICK;
static const unsigned int g_cure_counted = CURE_COUNTED;

/* In place of 0x468C3C's `cmp byte [esi+0x1C48], bl; jne 0x468C61` (esi the patient): the patient's faction, as
   the cure begins, into the local [esp+0x18]; then the stock test. */
__declspec(naked) static void cure_begin_stub(void) {
    __asm {
        push dword ptr [esi + 0x1CEC]
        pop dword ptr [esp + 0x18]
        cmp byte ptr [esi + 0x1C48], bl
        jne patient_sick
        jmp dword ptr [g_cure_not_sick]
    patient_sick:
        jmp dword ptr [g_cure_sick]
    }
}

/* In place of 0x468D4D's `add dword [0x51D368], 1`: only a patient who was a believer when the cure began counts. */
__declspec(naked) static void cure_count_stub(void) {
    __asm {
        cmp byte ptr [esp + 0x18], 0
        jne not_counted
        add dword ptr ds:[0x51D368], 1          ; G_PEOPLE_CURED
    not_counted:
        jmp dword ptr [g_cure_counted]
    }
}

/* A drop on `record` (a Heathen not the Doctor): 1 to cure it (ordinary, alive, sick, blue), 2 the blue talk pair
   (0x443D65: an orange or red mask read as blue once The Last Heathen is solved), 0 the stock mask test. */
static int __cdecl drop_cures(const unsigned char *record) {
    __try {
        int blue = (record[R_ORANGE] == 0 && record[R_RED] == 0) || (heathen(record) && masks_blue());
        if (heathen(record) && ordinary(record) && record[R_SICK] != 0 && blue) {
            return 1;
        }
        return blue && heathen(record) && masks_blue() ? 2 : 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

static const unsigned int g_drop_doctor = DROP_DOCTOR;
static const unsigned int g_drop_masks = DROP_MASKS;
static const unsigned int g_drop_cure = DROP_CURE;
static const unsigned int g_drop_talk = DROP_TALK;
static int g_drop_result;

/* In place of 0x443D1A's `cmp dword [esi+0x1CFC], 0Ch; jne 0x443D4D` (esi the Heathen). */
__declspec(naked) static void drop_stub(void) {
    __asm {
        cmp dword ptr [esi + 0x1CFC], 0x0C
        jne not_doctor
        jmp dword ptr [g_drop_doctor]
    not_doctor:
        pushad
        push esi
        call drop_cures
        add esp, 4
        mov dword ptr [g_drop_result], eax
        popad
        cmp dword ptr [g_drop_result], 1
        je cure
        cmp dword ptr [g_drop_result], 2
        je talk
        jmp dword ptr [g_drop_masks]
    cure:
        jmp dword ptr [g_drop_cure]
    talk:
        jmp dword ptr [g_drop_talk]
    }
}

/* ---- MASKS AFTER THE LAST HEATHEN: the meeting and the rain ------------------------------------------------------
   The meeting 0x46E2E0 (ecx the Heathen's record, esi the believer; reached through a pointer, no direct call): at
   0x46E32C `mov al, [ecx+0x1CED]; test al, al; jne 0x46E346` -- orange chases (behaviour 0x14, the believer 0x15),
   then 0x46E336 tests red (it scares, 0x16); both 0 go to 0x46E3E0, "no meeting".  The rain's shelter (ecx a
   record, ebx 0) at 0x46EA31 `cmp [ecx+0x1CED], bl; je 0x46EA42`: blue shelters (0x46EA42), orange only in weather
   5 (0x46EA39).  Once masks_blue(), both go the blue way; before it, the stock instructions run unchanged. */
#define SITE_MEET 0x46E32Cu
#define MEET_ORANGE 0x46E346u
#define MEET_RED_TEST 0x46E336u
#define MEET_NONE 0x46E3E0u
#define SITE_RAIN 0x46EA31u
#define RAIN_SHELTER 0x46EA42u
#define RAIN_ORANGE 0x46EA39u
static const unsigned int g_meet_orange = MEET_ORANGE;
static const unsigned int g_meet_red_test = MEET_RED_TEST;
static const unsigned int g_meet_none = MEET_NONE;
static const unsigned int g_rain_shelter = RAIN_SHELTER;
static const unsigned int g_rain_orange = RAIN_ORANGE;
static int g_masks_result;

static int __cdecl masks_read_blue(const unsigned char *record) {
    __try {
        return heathen(record) && masks_blue();
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

/* In place of 0x46E32C's 10 bytes. */
__declspec(naked) static void meet_stub(void) {
    __asm {
        pushad
        push ecx
        call masks_read_blue
        add esp, 4
        mov dword ptr [g_masks_result], eax
        popad
        cmp dword ptr [g_masks_result], 0
        jne blue
        mov al, byte ptr [ecx + 0x1CED]
        test al, al
        jne orange
        jmp dword ptr [g_meet_red_test]
    orange:
        jmp dword ptr [g_meet_orange]
    blue:
        jmp dword ptr [g_meet_none]
    }
}

/* In place of 0x46EA31's 8 bytes. */
__declspec(naked) static void rain_stub(void) {
    __asm {
        cmp byte ptr [ecx + 0x1CED], bl
        je shelter
        pushad
        push ecx
        call masks_read_blue
        add esp, 4
        mov dword ptr [g_masks_result], eax
        popad
        cmp dword ptr [g_masks_result], 0
        jne shelter
        jmp dword ptr [g_rain_orange]
    shelter:
        jmp dword ptr [g_rain_shelter]
    }
}

static const unsigned char MEET_STOCK[10] = { 0x8A, 0x81, 0xED, 0x1C, 0x00, 0x00, 0x84, 0xC0, 0x75, 0x10 };
static const unsigned char RAIN_STOCK[8] = { 0x38, 0x99, 0xED, 0x1C, 0x00, 0x00, 0x74, 0x09 };

static const unsigned char DROP_STOCK[9] = { 0x83, 0xBE, 0xFC, 0x1C, 0x00, 0x00, 0x0C, 0x75, 0x2A };

static const unsigned char CURE_BEGIN_STOCK[8] ={ 0x38, 0x9E, 0x48, 0x1C, 0x00, 0x00, 0x75, 0x1D };
static const unsigned char CURE_COUNT_STOCK[7] = { 0x83, 0x05, 0x68, 0xD3, 0x51, 0x00, 0x01 };
/* The Village Statistics row's caves begin with these (scripts/build_statistics_features.py). */
static const unsigned char STATS_BEGIN_CAVE[10] = { 0xFF, 0xB6, 0xEC, 0x1C, 0x00, 0x00, 0x8F, 0x44, 0x24, 0x18 };
static const unsigned char STATS_COUNT_CAVE[5] = { 0x80, 0x7C, 0x24, 0x18, 0x00 };

/* 1 when `va` holds a jmp (then nops to `length`) to a cave that begins with `cave`. */
static int detoured_to(unsigned int va, int length, const unsigned char *cave, int cave_length) {
    static const unsigned char nops[3] = { 0x90, 0x90, 0x90 };
    const unsigned char *at = (const unsigned char *)(UINT_PTR)va;
    unsigned char opcode = 0xE9;
    if (!vvfp_site_holds(va, &opcode, 1) || length - 5 > 3 || !vvfp_site_holds(va + 5u, nops, length - 5)) {
        return 0;
    }
    return vvfp_site_holds(va + 5u + *(const unsigned int *)(at + 1), cave, cave_length);
}

/* The People Cured guard: 2 sites of ours (stock bytes), 0 (the Statistics row's guard is there), -1 neither. */
static int cure_guard(vvfp_site_write *sites) {
    if (vvfp_site_holds(SITE_CURE_BEGIN, CURE_BEGIN_STOCK, 8) && vvfp_site_holds(SITE_CURE_COUNT, CURE_COUNT_STOCK, 7)) {
        vvfp_site_branch(&sites[0], SITE_CURE_BEGIN, 8, CURE_BEGIN_STOCK, 0xE9, (const void *)cure_begin_stub);
        vvfp_site_branch(&sites[1], SITE_CURE_COUNT, 7, CURE_COUNT_STOCK, 0xE9, (const void *)cure_count_stub);
        return 2;
    }
    if (detoured_to(SITE_CURE_BEGIN, 8, STATS_BEGIN_CAVE, 10) && detoured_to(SITE_CURE_COUNT, 7, STATS_COUNT_CAVE, 5)) {
        return 0;
    }
    return -1;
}

/* Called once by the patcher's start-up chain before WinMain. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write sites[8];
    unsigned int manager_rva;
    int guard;
    (void)shipped;
    if (g_installed || game != HL_GAME || !vvfp_patcher_file_exists(HE_FLAG_ROW)) {
        return;
    }
    vv5_villager_table((const unsigned char *)GetModuleHandleA(NULL), &manager_rva, &g_slots);
    if (g_slots == 0 || g_slots > 256u) {
        return;
    }
    g_records = (unsigned char *)GetModuleHandleA(NULL) + manager_rva + 0x48u;
    g_floor = he_option(HE_OPT_SICK_FLOOR, HE_SICK_FLOOR_DEFAULT, 1, 100);
    g_show_percent = he_option(HE_OPT_SHOW_PERCENT, 0, 0, 100);
    g_busyness = he_option(HE_OPT_BUSYNESS, 2, 1, 3);
    g_option_away_max = he_option(HE_OPT_AWAY_MAX, 0, 0, 64);
    g_option_same_max = he_option(HE_OPT_SAME_MAX, 0, 0, 64);
    g_option_cooldown = he_option(HE_OPT_OUTING_COOLDOWN, 0, 0, 10000);
    g_option_out_percent = he_option(HE_OPT_OUT_PERCENT, 0, 0, 100);
    if (g_show_percent == 0) {
        g_show_percent = SHOW_PERCENT_OWN;
    }
    g_seed ^= GetTickCount() ^ (GetCurrentProcessId() << 16);
    if (g_seed == 0u) {
        g_seed = 0x9E3779B9u;
    }
    guard = cure_guard(&sites[6]);
    if (guard < 0) {
        return;                                           /* all or none: People Cured could not be guarded */
    }
    vvfp_site_branch(&sites[0], SITE_PICKER, 8, PICK_STOCK, 0xE9, (const void *)pick_stub);
    vvfp_site_branch(&sites[1], SITE_PICKUP, 5, PICKUP_STOCK, 0xE8, (const void *)pickup_stub);
    vvfp_site_branch(&sites[2], SITE_RELEASE, 5, RELEASE_STOCK, 0xE8, (const void *)release_stub);
    vvfp_site_branch(&sites[3], SITE_DROP, 9, DROP_STOCK, 0xE9, (const void *)drop_stub);
    vvfp_site_branch(&sites[4], SITE_MEET, 10, MEET_STOCK, 0xE9, (const void *)meet_stub);
    vvfp_site_branch(&sites[5], SITE_RAIN, 8, RAIN_STOCK, 0xE9, (const void *)rain_stub);
    if (vvfp_install_sites(sites, 6 + guard)) {
        g_installed = 1;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
