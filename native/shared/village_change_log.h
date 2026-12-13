/* EVERYTHING IS LOGGED (the owner, 2026-12-06: "everything is important and must be logged for everything in
   all vv and vf games"; "retroactively fill old logs when you can too").

   The companions' way to the "VVFP Parentage Export.dll" records that say what a feature changed, one format
   in all five games (native/parentage_export/parentage_export.c, the kinds after MASK).  Every record goes
   to the Births and Conceptions log ("Grave removed": the Deaths log), unnumbered, held until the next save
   so the log never runs ahead of the save, and ends "  Changed by: <the feature, as the player sees it>".

   A villager's record (vv_change_log_villager):

       Title earned                 (VV_KIND_TITLE; also Couple ended, Grave removed, Faith changed)
         Name: Ana
         <title, Mask, Faction lines>
         Age: 2400
         Sex: Female
         <the caller's lines, e.g. "  Title: Esteemed Elder\n  Changed by: Esteemed Elder\n">
         Head: 3
         Body: 4
         Likes: ...
         Dislikes: ...

   What an Origins purchase changed in the villagers (vv_change_log_begin before the change, vv_change_log_end
   after it): the exporter compares the table and writes "Age changed", "Skills changed", "Likes and dislikes
   changed", "Health changed" and "Job changed" records, each "  <What>: <old> -> <new>" line in its own words.

   The whole village (vv_change_log_village): "Village changed" (food, tech, collections, technologies) or
   "Time warp" (how much time, the world clock before -> after), the caller's lines only; New Believers' Heathen
   tribe: "Tribe gathering" (who led, the kind, who joined), "Story told" (the teller, the listeners), "Family
   time" (who, who came, where), "Learned from a parent" (the child, the parent, the skill) and "Mourned" (the
   mourner, for whom).

   Logging needs the Parentage Export: without it (its row off) every call does nothing and returns 0, and the
   feature works as before.  Nothing here changes the game. */
#ifndef VVFP_VILLAGE_CHANGE_LOG_H
#define VVFP_VILLAGE_CHANGE_LOG_H

#include <windows.h>

#include "patcher_files.h"
#include "village_changes_logged.h"   /* VV_KIND_DAILY 26, and what Skills/Health changed told the Daily changes */

/* parentage_export.c's kinds */
#define VV_KIND_COUPLE_ENDED 15
#define VV_KIND_TITLE 16
#define VV_KIND_GRAVE_REMOVED 17
#define VV_KIND_FAITH 18
#define VV_KIND_AGE 19
#define VV_KIND_SKILLS 20
#define VV_KIND_PREFERENCES 21
#define VV_KIND_HEALTH 22
#define VV_KIND_JOB 23
#define VV_KIND_VILLAGE 24
#define VV_KIND_TIME_WARP 25
#define VV_KIND_GATHERING 27
#define VV_KIND_STORY 28
#define VV_KIND_FAMILY 29
#define VV_KIND_LEARNED 30
#define VV_KIND_MOURNED 31

typedef int (__stdcall *vv_change_record_fn)(int, int, const void *, int, const char *, const char *, int);
typedef int (__stdcall *vv_change_wide_fn)(int, int, const char *);
typedef int (__stdcall *vv_change_begin_fn)(int);
typedef int (__stdcall *vv_change_end_fn)(int, const char *);

static HMODULE vv_change_log_module(void) {
    static HMODULE module;
    static int looked;
    if (!looked) {
        looked = 1;
        module = vvfp_load_patcher_dll("VVFP Parentage Export.dll");
    }
    return module;
}

static FARPROC vv_change_log_proc(const char *name) {
    HMODULE module = vv_change_log_module();
    return module != NULL ? GetProcAddress(module, name) : NULL;
}

/* One villager's record: `lines` each "  Label: value\n", ending with "  Changed by: ...\n".  `live` 1 for a
   record of the game's table (checked), 0 for a rebuilt copy. */
static int vv_change_log_villager(int game, int kind, const void *record, int live, const char *lines) {
    static vv_change_record_fn write_record;
    static int looked;
    if (!looked) {
        looked = 1;
        write_record = (vv_change_record_fn)vv_change_log_proc("WriteVillageRecord");
    }
    if (write_record == NULL || record == NULL || lines == NULL || lines[0] == '\0') {
        return 0;
    }
    return write_record(game, kind, record, live ? 1 : 0, lines, NULL, 1);
}

/* The whole village's record (VV_KIND_VILLAGE, VV_KIND_TIME_WARP, VV_KIND_GATHERING .. VV_KIND_MOURNED). */
static int vv_change_log_village(int game, int kind, const char *lines) {
    static vv_change_wide_fn write_wide;
    static int looked;
    if (!looked) {
        looked = 1;
        write_wide = (vv_change_wide_fn)vv_change_log_proc("WriteVillageWideRecord");
    }
    if (write_wide == NULL || lines == NULL || lines[0] == '\0') {
        return 0;
    }
    return write_wide(game, kind, lines);
}

/* Keep the villagers as they are now (just before the change). */
static int vv_change_log_begin(int game) {
    static vv_change_begin_fn begin;
    static int looked;
    if (!looked) {
        looked = 1;
        begin = (vv_change_begin_fn)vv_change_log_proc("VillagerChangesBegin");
    }
    return begin != NULL ? begin(game) : 0;
}

/* Write what changed in each villager since vv_change_log_begin, "Changed by: `changed_by`". */
static int vv_change_log_end(int game, const char *changed_by) {
    static vv_change_end_fn end;
    static int looked;
    if (!looked) {
        looked = 1;
        end = (vv_change_end_fn)vv_change_log_proc("VillagerChangesEnd");
    }
    return end != NULL ? end(game, changed_by) : 0;
}

/* vv_change_log_end for the villager of table slot `slot` only (the one the feature changed): another villager's
   everyday change since the begin is never written as the feature's.  Without that export nothing is written. */
typedef int (__stdcall *vv_change_end_slot_fn)(int, const char *, int);
static int vv_change_log_end_slot(int game, const char *changed_by, int slot) {
    static vv_change_end_slot_fn end;
    static int looked;
    if (!looked) {
        looked = 1;
        end = (vv_change_end_slot_fn)vv_change_log_proc("VillagerChangesEndSlot");
    }
    return end != NULL ? end(game, changed_by, slot) : vv_change_log_end(game, NULL);
}

/* vv_change_log_end_slot for each of the `count` table slots in `slots` (the villagers the feature changed),
   in one pass.  With an older export that lacks it, the first of them alone is written. */
typedef int (__stdcall *vv_change_end_slots_fn)(int, const char *, const int *, int);
static int vv_change_log_end_slots(int game, const char *changed_by, const int *slots, int count) {
    static vv_change_end_slots_fn end;
    static int looked;
    if (!looked) {
        looked = 1;
        end = (vv_change_end_slots_fn)vv_change_log_proc("VillagerChangesEndSlots");
    }
    if (count <= 0) {
        return vv_change_log_end(game, NULL);
    }
    return end != NULL ? end(game, changed_by, slots, count) : vv_change_log_end_slot(game, changed_by, slots[0]);
}

#endif
