/* heathen_evo.h -- the shared interface of "Heathen Tribe Expansion and Evolution" (New Believers, v1.35.101).

   docs/heathen-tribe-expansion-design.md section 13 (W-0) and docs/heathen-tribe-expansion-decisions.md (the
   owner's decisions, 2026-11-26, which override the design where they differ).  Three companions share it:

     "VVFP Heathen Aging.dll"     (W-A, native/vvfp_heathen_aging)     tribe life and population;
     "VVFP Heathen Life.dll"      (W-B, native/vvfp_heathen_life)      sickness, show meals, show harvests and
                                                                         facility visits, skill practice;
     "VVFP Heathen Mausoleum.dll" (W-C, native/vvfp_heathen_mausoleum) Heathen graves at the mud hut.

   Everything here is a name, a number or a file layout; nothing here runs on its own.  Header-only and static.
   Every companion finds another one's export with GetModuleHandleA + GetProcAddress (never LoadLibrary: a companion
   that is not shipped is simply absent), and treats a missing export as "that companion is not there".

   ---------------------------------------------------------------------------------------------------------------
   1. THE FILES IN THE PATCHER'S FOLDER (beside the companions: native/shared/patcher_files.h).  W-D writes them.

     HE_FLAG_ROW         "VVFP Heathen Tribe Evolution.txt"   the row's flag.  It stands for the three rows it folds
                         (Heathen Tribe Ages, Dies and Has Children; All Heathens Leave Skeletons; Heathens can be
                         selected in Island Events/Heathen-Exclusive Events), so with it the old three flags are not
                         needed.  The old flags are still read, so an old patch set works until W-D migrates it.
     HE_FILE_BIRTHS      "VVFP Heathen Tribe Births.txt"      the "0.1-10x Heathen Tribe Births" slider, written as
                         the patcher's multiplier_text ("1", "0.5", "2.5"; native/shared/multiplier_choice.h), read
                         as tenths within HE_BIRTHS_MIN..HE_BIRTHS_MAX; missing or unreadable: HE_BIRTHS_DEFAULT (1x).
     HE_FILE_ARRIVALS    "VVFP Heathen Arrivals.txt"          the "0-10x New Heathen Arrivals" slider, tenths within
                         HE_ARRIVALS_MIN..HE_ARRIVALS_MAX ("0" is off); missing or unreadable: HE_ARRIVALS_DEFAULT
                         (0, off).  Decision 3: 0 in Default Patches, 1x in Owner's Defaults.
     HE_FILE_OPTIONS     "VVFP Heathen Options.txt"           optional key=value lines (ASCII, one a line, '#'
                         comments, unknown keys ignored), read by he_option() below; a missing file or key is the
                         default the reader passes.  The keys:
                           mask_orange_percent  (default 10)  arrivals and newborns 85% blue, 10% orange,
                           mask_red_percent     (default 5)   5% red (the owner, 2026-12-04: "mmm change the
                                                              odds: 10% yellow 5% red"; decision 7 was 90/7/3);
                           group_max            (default 5)   the most Heathens in one arrival, 1..5 (the owner,
                                                 2026-12-05: "new heathens can spawn in groups of 3-5"; a
                                                 group of 3..5, cut to group_max);
                           sick_floor           (default 21)  decision 8 (W-B): a sick Heathen's health floor;
                           show_percent         (default 0 = W-B's own choice)  W-B's show-action mix;
                           tribe_max            (default 0 = off)  the owner, 2026-11-28: "Heathen tribe size", the
                                                 most living Heathens (babies on the way counted) that conceptions
                                                 and arrivals grow the camp to, HE_TRIBE_MIN or more (the
                                                 companion keeps it within the table less room_kept); 0 off: no
                                                 limit but the records kept free;
                           room_kept            (default 20)  "Room kept for believers": the villager records
                                                 conceptions, births and arrivals of Heathens always leave free
                                                 (HE_ROOM_MIN .. HE_ROOM_MAX);
                           change_tenths        (default 10 = 1x)  "How often the tribe changes", 1..100 tenths:
                                                 scales both timers' waits (2x half as long);
                           stop_after_last      (default 1)   "Stop new Heathens arriving after The Last Heathen"
                                                 (the owner, 2026-12-05: "Default Patches: ON. Owner's
                                                 Defaults: OFF."): 1, no arrivals at all once The Last
                                                 Heathen is solved -- the timer's groups, the Repair top-up
                                                 and grown camp children's replacements; births go on;
                           busyness            (default 2)   W-B's pace: 1 Quiet, 2 Normal, 3 Lively --
                                                how many Heathens may be out at once, how often each goes;
                           away_max             (default 0)   W-B: at most this many away (0: from busyness);
                           same_action_max      (default 0)   W-B: at most this many on one action (0: busyness);
                           outing_cooldown      (default 0)   W-B: life units between one Heathen's outings
                                                (0: none; the time out below is the pace);
                           out_percent          (default 0)   W-B: the share of each Heathen's time spent out of
                                                the encampment (0: from busyness -- Quiet 15, Normal 25 (the owner,
                                                2026-12-04: "75% of the time is spent at their camp, 25% they are
                                                out doing things"), Lively 35).
                         W-D need not write the file: every default is the owner's decision.

   2. THE TIMERS (W-A; the owner, 2026-12-05, in place of decision 4's per-unit rolls).  Every number is drawn from
      the companion's own xorshift (slider_scale.h's rule), never the game's rand 0x403660.  b, a, c = the births,
      arrivals and change sliders in tenths.  Time is the village's clock: the age of the first living record, so
      the live age credit, the load-time catch-up and a Time Warp all move it.  A unit is 6 real minutes on Normal:
      HE_UNITS_PER_HOUR = 10 (the age credit 0x46FE90: seconds / 60 at 0x470060..0x470069, times the record's
      +0x1CC8 rate, divided by the game speed [game +0x17D7C] at 0x470071 -- 6 on Normal, 3 Fast, 10 Slow).
        Births: the owner, 2026-12-06: "make it like 4-8 hours. something visibly obvious but not explosive".  A wait of
                  HE_BIRTH_WAIT_MIN..MAX units at 1x (4-8 hours), x 10 / b x 10 / c; when it runs out, 1 or 2 conceptions (50/50) are due, each an
                  eligible pair's (the couple and kinship rules) -- a pair already embracing first -- within the
                  tribe size and the room kept for believers; then the next wait.  A due conception with no
                  eligible pair, no room or the tribe at its size waits (the timer with it) until it can be made.
                  The timer stands still while the village's food is 0 or less (a famine).  It runs with tribe_max
                  off too (the owner, 2026-12-11: "i would like to see actual babies and conceptions made by
                  heathens!!!!! please!!!!! it's independent of the population growth rules", in place of
                  2026-11-28's "heathen tribe growth off = no conceptions"): then only room_kept bounds them.
        Arrivals: "new heathens can spawn in groups of 3-5, every 6-8 hours".  tribe_max on: a wait of
                  HE_ARRIVE_WAIT_MIN..MAX units at 1x (6-8 hours), x 10 / a x 10 / c; when it runs out, a group of
                  HE_GROUP_MIN..HE_GROUP_MAX (cut to group_max, then to the tribe size and the room kept for
                  believers: none when the camp is full), then the next wait.  About half the groups are a couple
                  with their children aged 2-12 (every group while the camp is short of children).  Before The
                  Last Heathen a group comes only while a Heathen is alive; after it, to an empty camp too, unless
                  stop_after_last is 1 (then none after it).  a = 0:
                  no arrivals, the timer stands still.  tribe_max off (no limit but the records): the old rare
                  roll, 1 in HE_ARRIVAL_ROLL / a a unit (one group every 480 units, 48 hours, at 1x).
      A long catch-up runs every due wait in turn (the catch-up conceives at once), so a long time away brings what
      the same time played would, within the caps.  The waits left are kept in the tribe file (section 5).

   3. THE BRIDGE EXPORTS.

     VvfpHeathenLifeUnit (exported by Heathen Life, called by Heathen Aging's life-tick splice 0x472CB7):
         int __stdcall VvfpHeathenLifeUnit(unsigned char *record, int flags);
       `record` a living aging Heathen.  flags HE_LIFE_UNIT: one age unit was just processed for it (its processed
       age already advanced, old age and births done; it did not die).  flags HE_LIFE_IDLE: no unit is due this
       pass -- only the sick-byte question below is asked (called every pass, so keep it cheap).
       HE_LIFE_ROW is or-ed in when the Heathen Tribe Expansion row is on; HE_LIFE_HELD with HE_LIFE_UNIT when the
       Heathen holds the Chief's role (held_role 13) while the Chief's own puzzle (16) is unsolved, so Heathen Life
       protects them and leaves them out of the tribe's even share of jobs.  A Master's (14-16), and the Chief's once
       puzzle 16 is solved, real or for show, is not held (the owner, 2026-12-05: after a solve, "the same rules as
       the normal heathens"; 2026-12-06: "after the solve and the chief's puzzle is done, they can be an ordinary
       heathen too, of any sex").
       Returns HE_LIFE_KEEP_SICK (bit 0): keep the record's sick byte this pass (Heathen Aging then skips the stock
       Heathen skip that clears it), and HE_LIFE_HANDLED (bit 1): Heathen Life did its part.  0: the stock rule.
       With HE_LIFE_UNIT also HE_LIFE_DIES (bit 2): the unit took the last of the health of an ordinary, unprotected
       Heathen (health left as it was, never 0 here), of disease, or of starvation with HE_LIFE_STARVED (bit 3);
       Heathen Aging then lets them die by its own gone() with the game's cause 0 or 1.
     VvfpHeathenAgingCoupleOf (exported by Heathen Aging):
         int __stdcall VvfpHeathenAgingCoupleOf(int index);
       the record index of the living partner of the Heathen in record `index`, or -1 (none, not installed).
     VvfpHeathenAgingEvolution (exported by Heathen Aging):
         int __stdcall VvfpHeathenAgingEvolution(void);
       1 when Heathen Aging is installed with the Heathen Tribe Expansion row's flag, else 0.
     VvfpHeathenAgingMayEmbrace (exported by Heathen Aging):
         int __stdcall VvfpHeathenAgingMayEmbrace(int a, int b);
       1 when the Heathens in records `a` and `b` may embrace by its conception rule, else 0.
     VvfpHeathenLifeEmbracing (exported by Heathen Life, optional):
         int __stdcall VvfpHeathenLifeEmbracing(int index);
       the record index of the Heathen that `index` is embracing now (a look-only embrace), or -1.
     VvfpHeathenMausoleumIsHeathenGrave (exported by Heathen Mausoleum):
         int __stdcall VvfpHeathenMausoleumIsHeathenGrave(int entry);
     VvfpHeathenMausoleumVillageReset (exported by Heathen Mausoleum, called by "VVFP Save Reset.dll"):
         void __stdcall VvfpHeathenMausoleumVillageReset(int game, int slot);

   4. THE LOG EXPORTS Heathen Aging calls (each optional: a missing export writes nothing).
     WriteParentageRecordWithFather ("VVFP Parentage Export.dll", existing): a forced Heathen conception's
       Conception record (the game's own hook at 0x465F34 skips forced conceptions: `test bl,bl; jnz done`).
     WriteParentageHeathenCouple ("VVFP Parentage Export.dll", NEW -- W-D adds it; decision 16):
         int __stdcall WriteParentageHeathenCouple(int game, const void *records, const void *woman,
                                                   const void *man);
       a "Couple formed" record in the Births and Conceptions log: both names and ages, "Faction: Heathen"
       ("Isolan" with the Guardians of Isola Rewrite).  `records` is the villager manager, as for the Conception.
     VvfpCauseHeathenArrived ("VVFP Cause of Death.dll", existing): an Arrived record, "How:" the words below.
     VvfpCauseHeathenRole ("VVFP Cause of Death.dll", NEW -- decision 16):
         void __stdcall VvfpCauseHeathenRole(int game, int index, int role);
       a "Took the role" record in the Births log for the Heathen in record `index` who has just become the camp's
       `role` (13 Chief, 14 Master Scientist, 15 Master Builder, 16 Master Farmer), marked a Heathen.
     VvfpStorySetCustomTitle ("VVFP Story Upgrades.dll", NEW -- not built yet; Story Upgrades owns the Custom
       Titles file and is its only writer):
         int __stdcall VvfpStorySetCustomTitle(int game, int index, const char *title);
       sets the for-show Chief's or Master's custom title (decision 6): the original's own title text; `title`
       NULL takes the custom title off (a show Chief who converts becomes a real Retired Chief and shows the
       game's own title).  Until it exists no title is set (the skills, the mask and the Took the role record
       still are).

   5. THE DATA FILES (per save slot, beside the saves: Documents\LDW\<exe>\Virtual Villagers Fun Patcher\Save <S>\
      Data\...), each written through native/shared/sidecar_io.h (atomic; an unreadable file is never replaced, an
      invalid one is set aside).  Little-endian u32s throughout.

     Couples (W-A): Data\Heathen Couples\Heathen Couples - Save <S>.dat
         header  HE_COUPLES_MAGIC 'VHC1', HE_COUPLES_VERSION 1, game 5, count, slot   (20 bytes; slot at +16,
                 retagged by Copy / Move Player Slot: src/vv_copy_slot.py)
         count x he_couple (16 bytes): the two partners' identities (either sex: the owner, 2026-11-26), formed
                 (the first one's processed age then),
                 state (HE_COUPLE_ACTIVE; an ended couple is dropped from the file)
       Identities are native/shared/custom_titles.h vv_title_identity (name, likes, dislikes), as the Heathen Aging
       file's; src/vv_last_names.py's offline rename rekeys both identity fields.

     Parents (W-A): Data\Heathen Parents\Heathen Parents - Save <S>.dat ('VHP1', below): each delivered Heathen
                 baby's two parents by identity, for kin.

     Mausoleum (W-C): Data\Heathen Mausoleum\Heathen Mausoleum - Save <S>.dat
         header  HE_MAUSOLEUM_MAGIC 'VHM1', HE_MAUSOLEUM_VERSION 1, game 5, count, slot   (20 bytes)
         count entries of HE_ROSTER_ENTRY (0x5C) bytes, the stock Roster of the Dead layout (name +0, age +0x1C,
         head +0x20, body +0x24, profession +0x28, skill value +0x2C, flags +0x31..+0x33, cause +0x34, epitaph
         +0x38 char[0x20]), packed with no holes, at most HE_ROSTER_MAX. */
#ifndef VV_HEATHEN_EVO_H
#define VV_HEATHEN_EVO_H

#include <windows.h>
#include "patcher_files.h"

/* ---- 1. files ---------------------------------------------------------------------------------------------- */
#define HE_FLAG_ROW "VVFP Heathen Tribe Evolution.txt"
#define HE_FILE_BIRTHS "VVFP Heathen Tribe Births.txt"
#define HE_FILE_ARRIVALS "VVFP Heathen Arrivals.txt"
#define HE_FILE_OPTIONS "VVFP Heathen Options.txt"

#define HE_BIRTHS_MIN 1u                 /* 0.1x */
#define HE_BIRTHS_MAX 100u               /* 10x */
#define HE_BIRTHS_DEFAULT 10u            /* 1x */
#define HE_ARRIVALS_MIN 0u               /* off */
#define HE_ARRIVALS_MAX 100u             /* 10x */
#define HE_ARRIVALS_DEFAULT 0u           /* off */

#define HE_OPT_MASK_ORANGE "mask_orange_percent"
#define HE_OPT_MASK_RED "mask_red_percent"
#define HE_OPT_GROUP_MAX "group_max"
#define HE_OPT_SICK_FLOOR "sick_floor"
#define HE_OPT_SHOW_PERCENT "show_percent"
#define HE_OPT_BUSYNESS "busyness"
#define HE_OPT_AWAY_MAX "away_max"
#define HE_OPT_SAME_MAX "same_action_max"
#define HE_OPT_OUTING_COOLDOWN "outing_cooldown"
#define HE_OPT_OUT_PERCENT "out_percent"
#define HE_MASK_ORANGE_DEFAULT 10
#define HE_MASK_RED_DEFAULT 5
#define HE_GROUP_MAX_DEFAULT 5
#define HE_SICK_FLOOR_DEFAULT 21

/* ---- 2. timers --------------------------------------------------------------------------------------------- */
#define HE_UNITS_PER_HOUR 10u            /* a unit is 6 real minutes on Normal (0x46FE90) */
#define HE_BIRTH_WAIT_MIN 40u            /* 4 hours: "make it like 4-8 hours" (2026-12-06) */
#define HE_BIRTH_WAIT_MAX 80u            /* 8 hours */
#define HE_BIRTHS_DUE_MAX 2u             /* 1 or 2 conceptions when the wait runs out */
#define HE_ARRIVE_WAIT_MIN 60u           /* 6 hours: "groups of 3-5, every 6-8 hours" */
#define HE_ARRIVE_WAIT_MAX 80u           /* 8 hours */
#define HE_GROUP_MIN 3                   /* a group of 3..5 */
#define HE_GROUP_MAX 5
#define HE_ARRIVAL_ROLL 4800u            /* 480 units x 10 tenths (tribe_max off) */
#define HE_ROOM_KEPT 10                  /* the fewest records ever left free (the game's own creator never runs out) */
#define HE_ROOM_MIN 10
#define HE_ROOM_MAX 100
#define HE_ROOM_DEFAULT 20               /* the owner, 2026-11-28: "Room kept for believers", 20 */
#define HE_TRIBE_MIN 10
#define HE_TRIBE_OWNERS 100              /* Owner's Defaults: on at 100 (the owner, 2026-12-06) */
#define HE_CHANGE_DEFAULT 10             /* 1x */
#define HE_OPT_TRIBE_MAX "tribe_max"
#define HE_OPT_ROOM "room_kept"
#define HE_OPT_CHANGE "change_tenths"
#define HE_OPT_STOP_AFTER_LAST "stop_after_last"   /* 1: no arrivals after The Last Heathen (births go on) */
#define HE_STOP_AFTER_LAST_DEFAULT 1               /* the owner, 2026-12-05: ON unless Owner's Defaults */
/* The litter: the believers' own conception 0x465E00 sets it (0x465ECD..0x465F2D): one, unless Medicine is 3, then
   rand(100) < 7 a multiple birth, of which rand(100) < 25 triplets (1.75%), else twins (5.25%). */
/* Masks (the owner, 2026-11-28; fixed rules): at most HE_MASK_CAP orange and HE_MASK_CAP red Heathens (or the stock
   camp's own count when it has more), of whom 1 or 2 children each (the village's own cap, kept in the tribe file),
   every orange or red child labelled "Rascal"; at most one purple-masked master of each of the six skills besides
   the puzzle Heathens, and only a blue Heathen ever turns purple (the owner, 2026-12-06: "only blue mastered
   heathens can change masks into purple, not orange or red ones").
   The stock ratio (the owner, 2026-12-06: "there must always be some red and orange heathens"; "stick to the ratio
   of heathens for big heathen tribes"): the stock camp (0x4249B0) has HE_STOCK_ORANGE orange and HE_STOCK_RED red of
   its HE_STOCK_CAMP Heathens.  For a tribe of N each color's floor is round(stock x N / 28), at least 1, and its cap
   max(HE_MASK_CAP, floor); a color under its floor is the next new arrival's or newborn's (no mask is changed). */
#define HE_MASK_CAP 10
#define HE_RASCAL_CAP_MIN 1
#define HE_RASCAL_CAP_MAX 2
#define HE_STOCK_CAMP 28
#define HE_STOCK_ORANGE 7
#define HE_STOCK_RED 3

/* ---- 3. bridge exports ------------------------------------------------------------------------------------- */
#define HE_LIFE_DLL "VVFP Heathen Life.dll"
#define HE_LIFE_EXPORT "VvfpHeathenLifeUnit"
#define HE_LIFE_IDLE 0
#define HE_LIFE_UNIT 1
#define HE_LIFE_ROW 0x100
#define HE_LIFE_HELD 0x200
#define HE_LIFE_KEEP_SICK 1
#define HE_LIFE_HANDLED 2
#define HE_LIFE_DIES 4
#define HE_LIFE_STARVED 8
typedef int (__stdcall *he_life_unit_fn)(unsigned char *record, int flags);
/* VvfpHeathenLifeEmbracing (OPTIONAL, exported by Heathen Life when it shows the parents' look-only embraces): the
   record index of the Heathen that the Heathen in record `index` is embracing now, or -1.  Heathen Aging asks it
   only when the births' timer is due, to prefer a pair already embracing; it never makes a conception of its own
   (the owner, 2026-12-05: embraces never raise the birth rate).  Missing: no pair is preferred. */
#define HE_LIFE_EMBRACING_EXPORT "VvfpHeathenLifeEmbracing"
typedef int (__stdcall *he_embracing_fn)(int index);
/* VvfpHeathenLifeDied(record, partner): Heathen Aging tells Heathen Life of a Heathen's death as it makes it (gone(),
   before anything of the record is cleared), with the record index of their living partner or -1, so the family
   mourns at the Shrine (MOURNING, vvfp_heathen_life.c section 8).  Missing: nobody mourns. */
#define HE_LIFE_DIED_EXPORT "VvfpHeathenLifeDied"
typedef void (__stdcall *he_life_died_fn)(const unsigned char *record, int partner);

#define HE_AGING_DLL "VVFP Heathen Aging.dll"
#define HE_AGING_COUPLE_EXPORT "VvfpHeathenAgingCoupleOf"
#define HE_AGING_EVOLUTION_EXPORT "VvfpHeathenAgingEvolution"
typedef int (__stdcall *he_couple_of_fn)(int index);
typedef int (__stdcall *he_evolution_fn)(void);
/* VvfpHeathenAgingMayEmbrace (exported by Heathen Aging): 1 when the Heathens in records `a` and `b` may embrace by
   its own conception rule (pick_pair's: both free to embrace, a woman who could conceive and a man, not kin, and a
   couple or one of them titled Parent), else 0
   (not installed, an index out of range, the same record).  Heathen Life asks it before showing an embrace; it
   changes nothing. */
#define HE_AGING_MAY_EMBRACE_EXPORT "VvfpHeathenAgingMayEmbrace"
typedef int (__stdcall *he_may_embrace_fn)(int a, int b);

#define HE_MAUSOLEUM_DLL "VVFP Heathen Mausoleum.dll"
#define HE_MAUSOLEUM_GRAVE_EXPORT "VvfpHeathenMausoleumIsHeathenGrave"
#define HE_MAUSOLEUM_RESET_EXPORT "VvfpHeathenMausoleumVillageReset"
typedef int (__stdcall *he_is_heathen_grave_fn)(int entry);
typedef void (__stdcall *he_village_reset_fn)(int game, int slot);

/* ---- 4. log exports ---------------------------------------------------------------------------------------- */
#define HE_PARENTAGE_DLL "VVFP Parentage Export.dll"
#define HE_CONCEPTION_EXPORT "WriteParentageRecordWithFather"
#define HE_COUPLE_LOG_EXPORT "WriteParentageHeathenCouple"
typedef int (__stdcall *he_conception_fn)(int game, const void *records, const void *mother, const void *father);
typedef int (__stdcall *he_couple_log_fn)(int game, const void *records, const void *woman, const void *man);

#define HE_CAUSE_DLL "VVFP Cause of Death.dll"
#define HE_ARRIVED_EXPORT "VvfpCauseHeathenArrived"
#define HE_ROLE_EXPORT "VvfpCauseHeathenRole"
/* VvfpCauseHeathenRetired ("VVFP Cause of Death.dll", the owner 2026-11-26): void __stdcall (int game, int index,
   int role) -- a "Retired to the encampment" record for the elder Heathen in record `index` who has just given up
   `role` (1-17; 13 only once the Chief's own puzzle, 16, is solved) to a younger one, marked a Heathen.  VvfpCauseHeathenRole also takes roles 1-12 and 14-17
   for the successor of a retirement. */
#define HE_RETIRED_EXPORT "VvfpCauseHeathenRetired"
/* VvfpCauseHeathenMask ("VVFP Cause of Death.dll", the owner 2026-11-28: mask changes are logged): void __stdcall
   (int game, int index, int skill, int worn) -- a "Mask changed" record in the Births log for the Heathen in record
   `index` who has just taken (worn 1) or given up (worn 0) the purple mask of the camp's master of `skill` (0
   Farming .. 5 Devotion), marked a Heathen. */
#define HE_MASK_EXPORT "VvfpCauseHeathenMask"
typedef void (__stdcall *he_mask_log_fn)(int game, int index, int skill, int worn);
/* VvfpCauseHeathenBabyLost ("VVFP Cause of Death.dll", the owner 2026-12-06): void __stdcall (int game, int index,
   int babies, const char *what) -- the "Lost before birth" record that closes the open Conception of the Heathen
   in record `index` (still in the table: alive, or the body of a death) whose `babies` (1-3) will now never be
   born; called BEFORE the pregnancy or the record is cleared (a puzzle Heathen put back; a mother lost). */
#define HE_BABY_LOST_EXPORT "VvfpCauseHeathenBabyLost"
typedef void (__stdcall *he_baby_lost_fn)(int game, int index, int babies, const char *what);
typedef void (__stdcall *he_arrived_fn)(int game, int index, const char *how);
typedef void (__stdcall *he_role_fn)(int game, int index, int role);

#define HE_STORY_DLL "VVFP Story Upgrades.dll"
#define HE_TITLE_EXPORT "VvfpStorySetCustomTitle"
typedef int (__stdcall *he_set_title_fn)(int game, int index, const char *title);

/* The Arrived record's "How:" of a new arrival (decision 5), in both wordings (the Guardians of Isola Rewrite:
   native/shared/isolan_log_words.h; every reader takes both).  "%d" is the number of the others (1..4). */
#define HE_ARRIVED_ALONE_HEATHEN "Arrived at the Heathen camp"
#define HE_ARRIVED_ALONE_ISOLAN "Arrived at the Isolan camp"
#define HE_ARRIVED_GROUP_HEATHEN "Arrived at the Heathen camp with %d other%s"
#define HE_ARRIVED_GROUP_ISOLAN "Arrived at the Isolan camp with %d other%s"

/* ---- 5. data files ----------------------------------------------------------------------------------------- */
#define HE_COUPLES_MAGIC 0x31434856u     /* 'VHC1' */
#define HE_COUPLES_VERSION 1u
#define HE_COUPLES_HEADER 20u
#define HE_COUPLES_MAX 128               /* 256 records: at most 128 couples */
#define HE_COUPLE_ACTIVE 0u
#define HE_COUPLES_FOLDER "Heathen Couples"
#define HE_COUPLES_FILE "Heathen Couples - Save %d.dat"
typedef struct {
    unsigned int first;                  /* identities (vv_title_identity); a couple is two adults of either sex */
    unsigned int second;
    unsigned int formed;                 /* the first one's processed age when they paired */
    unsigned int state;                  /* HE_COUPLE_ACTIVE */
} he_couple;

/* The parents (W-A; the owner, 2026-12-06: Heathen kin from the logs too, "hell yes"): Data\Heathen Parents\
   Heathen Parents - Save <S>.dat
       header  HE_PARENTS_MAGIC 'VHP1', HE_PARENTS_VERSION 1, game 5, count, slot   (20 bytes; slot at +16)
       count x he_parents (16 bytes): a Heathen baby this companion delivered, its carrier and its other parent, by
               identity (0: not known), and 0.  Written at each birth, from the live records; kin only (it can only
               block a pair, never change a record).  An entry is dropped only when the list is full and its child is
               no longer in the village.  src/vv_last_names.py's offline rename rekeys the three identity fields. */
#define HE_PARENTS_MAGIC 0x31504856u     /* 'VHP1' */
#define HE_PARENTS_VERSION 1u
#define HE_PARENTS_HEADER 20u
#define HE_PARENTS_MAX 1024
#define HE_PARENTS_FOLDER "Heathen Parents"
#define HE_PARENTS_FILE "Heathen Parents - Save %d.dat"
typedef struct {
    unsigned int child;                  /* identities (vv_title_identity) */
    unsigned int carrier;
    unsigned int other;
    unsigned int zero;                   /* 0 */
} he_parents;

/* The tribe (W-A; the owner, 2026-11-28): Data\Heathen Tribe\Heathen Tribe - Save <S>.dat
       header  HE_TRIBE_MAGIC 'VHT1', HE_TRIBE_VERSION 2, game 5, count (HE_TRIBE_WORDS), slot   (20 bytes; slot at +16)
       the words: the orange Rascals' cap (1 or 2), the red Rascals' cap (1 or 2), then the identity of the purple
                  master of each skill (Farming, Parenting, Healing, Research, Building, Devotion; 0 none); then
                  (version 2, the owner, 2026-12-05: the timers survive a reload) the units left of the births'
                  wait (0: none drawn yet), the units left of the arrivals' wait (0: none drawn yet), and the
                  conceptions due and not yet made (0..HE_BIRTHS_DUE_MAX); then (version 3, the owner, 2026-12-05:
                  the Devotee titles) the identity of the first purple Devotion master the camp ever had (0 none
                  yet), the one titled "Esteemed Isolan Devotee".
       A version 1 file (8 words) or 2 (11 words) is read as it is, the words it lacks 0, and written back as
       version 3. */
#define HE_TRIBE_MAGIC 0x31544856u       /* 'VHT1' */
#define HE_TRIBE_VERSION 3u
#define HE_TRIBE_VERSION_2 2u
#define HE_TRIBE_VERSION_1 1u
#define HE_TRIBE_HEADER 20u
#define HE_TRIBE_WORDS 12u
#define HE_TRIBE_WORDS_2 11u
#define HE_TRIBE_WORDS_1 8u
#define HE_TRIBE_BIRTH_WAIT 8u           /* the word of each timer */
#define HE_TRIBE_ARRIVE_WAIT 9u
#define HE_TRIBE_BIRTHS_DUE 10u
#define HE_TRIBE_FIRST_DEVOTEE 11u       /* the first purple Devotion master's identity */

/* The purple Devotion master's title (the owner, 2026-12-05), through Story Upgrades' Custom Titles: with the
   Guardians of Isola Rewrite the first one ever "Esteemed Isolan Devotee", anyone later in that place "Isolan
   Master Devotee"; without it "Esteemed Heathen Devotee" and "Heathen Master Devotee" (the owner, 2026-12-05:
   "yes use Esteemed Heathen Devotee for the first one"). */
#define HE_DEVOTEE_FIRST_ISOLAN "Esteemed Isolan Devotee"
#define HE_DEVOTEE_LATER_ISOLAN "Isolan Master Devotee"
#define HE_DEVOTEE_FIRST_HEATHEN "Esteemed Heathen Devotee"
#define HE_DEVOTEE_LATER_HEATHEN "Heathen Master Devotee"
#define HE_TRIBE_FOLDER "Heathen Tribe"
#define HE_TRIBE_FILE "Heathen Tribe - Save %d.dat"

/* The top-up (the owner, 2026-12-04: "for mid-save games, repair saves should offer to add more heathens to the
   heathen tribe if like 20 below the heathen tribe cap. (in chunks of 5-10?)"): Data\Heathen Tribe\Heathen Top-up -
   Save <S>.dat, written only by Repair Saves & Logs when the player ticks its offer (src/vv5_heathen_top_up.py) while
   the game is closed, and read once by Heathen Aging when that village is next played:
       header  HE_TOPUP_MAGIC 'VHU1', HE_TOPUP_VERSION 1, game 5, count 1, slot   (20 bytes; slot at +16)
       one word: how many Heathens to add, HE_TOPUP_MIN..HE_TOPUP_MAX.
   Heathen Aging adds them as arrivals (each with its Arrived record) as far as the tribe size and the room kept for
   believers let in, then deletes the file, so the offer is used once. */
#define HE_TOPUP_MAGIC 0x31554856u       /* 'VHU1' */
#define HE_TOPUP_VERSION 1u
#define HE_TOPUP_HEADER 20u
#define HE_TOPUP_FILE "Heathen Top-up - Save %d.dat"
#define HE_TOPUP_MIN 5
#define HE_TOPUP_MAX 10
#define HE_TOPUP_BELOW 20                /* offered only while the tribe is this many or more below its size */
#define HE_MAUSOLEUM_MAGIC 0x314D4856u   /* 'VHM1' */
#define HE_MAUSOLEUM_VERSION 1u
#define HE_MAUSOLEUM_HEADER 20u
#define HE_ROSTER_ENTRY 0x5Cu
#define HE_ROSTER_MAX 500
#define HE_MAUSOLEUM_FOLDER "Heathen Mausoleum"
#define HE_MAUSOLEUM_FILE "Heathen Mausoleum - Save %d.dat"

/* ---- the options reader ------------------------------------------------------------------------------------ */

/* The value of `key` in HE_FILE_OPTIONS ("key=value", spaces around either ignored, a decimal integer, '-'
   allowed), kept within [minimum, maximum]; `fallback` when the file, the key or a number is missing.  Only the
   first 4 KB are read; nothing is written. */
static int he_option(const char *key, int fallback, int minimum, int maximum) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    char text[4096];
    DWORD got = 0, i = 0;
    HANDLE file;
    int key_length = lstrlenA(key);
    if (key_length <= 0 || vvfp_patcher_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, HE_FILE_OPTIONS) == 0) {
        return fallback;
    }
    file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return fallback;
    }
    if (!ReadFile(file, text, (DWORD)(sizeof text - 1), &got, NULL)) {
        got = 0;
    }
    CloseHandle(file);
    text[got] = '\0';
    while (i < got) {
        DWORD start, k;
        while (i < got && (text[i] == ' ' || text[i] == '\t' || text[i] == '\r' || text[i] == '\n')) {
            ++i;
        }
        start = i;
        while (i < got && text[i] != '\n') {
            ++i;
        }
        if (text[start] == '#' || i - start <= (DWORD)key_length) {
            continue;
        }
        for (k = 0; k < (DWORD)key_length && text[start + k] == key[k]; ++k) {
        }
        if (k == (DWORD)key_length) {
            DWORD p = start + k;
            int negative = 0, digits = 0, value = 0;
            while (p < i && (text[p] == ' ' || text[p] == '\t')) {
                ++p;
            }
            if (p >= i || text[p] != '=') {
                continue;
            }
            ++p;
            while (p < i && (text[p] == ' ' || text[p] == '\t')) {
                ++p;
            }
            if (p < i && text[p] == '-') {
                negative = 1;
                ++p;
            }
            for (; p < i && text[p] >= '0' && text[p] <= '9'; ++p) {
                if (value < 100000) {
                    value = value * 10 + (text[p] - '0');
                }
                ++digits;
            }
            if (digits == 0) {
                return fallback;
            }
            value = negative ? -value : value;
            return value < minimum ? minimum : value > maximum ? maximum : value;
        }
    }
    return fallback;
}

#endif /* VV_HEATHEN_EVO_H */
