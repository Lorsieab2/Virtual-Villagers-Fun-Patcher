/* What a "Skills changed" or "Health changed" record told (the owner, 2026-12-06: "everything is important and must
   be logged for everything in all vv and vf games").

   "VVFP Parentage Export.dll" keeps, for each villager VillagerChangesEnd wrote a Skills changed or Health changed
   record of, the values before and after the feature's change, and hands them out (VillagerChangesLogged).  "VVFP
   Cause of Death.dll" reads them every frame and moves that villager's start of the day by the same amount, so its
   "Daily changes" record (cod_daily.inc) holds only the day's own drift: the same change is never logged twice.

   The fields as the game holds them (The Tree of Life's and New Believers' skills: the float's bits). */
#ifndef VVFP_VILLAGE_CHANGES_LOGGED_H
#define VVFP_VILLAGE_CHANGES_LOGGED_H

/* "Daily changes" ("VVFP Cause of Death.dll" cod_daily.inc): the day's everyday drift, never a feature's change. */
#define VV_KIND_DAILY 26

#define VV_LOGGED_SKILLS 1u
#define VV_LOGGED_HEALTH 2u
#define VV_LOGGED_SKILL_FIELDS 6

struct vv_logged_change {
    unsigned int serial;                         /* 1, 2, ... in the order written */
    unsigned int what;                           /* VV_LOGGED_SKILLS | VV_LOGGED_HEALTH */
    unsigned int slot;                           /* the record's place in the villager table */
    unsigned int skills_was[VV_LOGGED_SKILL_FIELDS];
    unsigned int skills_now[VV_LOGGED_SKILL_FIELDS];
    int health_was, health_now;
    int sick_was, sick_now;                      /* 0 or 1 */
};

/* VillagerChangesLogged(game, after, out, max): the changes with a serial after `after`, oldest first, at most
   `max`; how many were copied. */
typedef int (__stdcall *vv_changes_logged_fn)(int, unsigned int, struct vv_logged_change *, int);

#endif
