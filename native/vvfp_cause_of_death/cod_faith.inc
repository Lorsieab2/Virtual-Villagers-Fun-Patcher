/* DEVOTION FAITH IS LOGGED (the owner, 2026-12-06: "everything is important and must be logged for everything in
   all vv and vf games").  New Believers only.  Included by vvfp_cause_of_death.c after cod_titles.inc; called by
   the save-time roster (cod_roster.inc) with the villagers in the village now.

   "Practicing Devotion Builds Faith and Divine Energy" (native/vvfp_devotion_faith) gives a believer Faith +1 on 1
   practice in 10, which can be several times an hour for each villager who honors the statue: one record a +1
   would flood the log.  So that companion keeps, in memory and by who the villager is (their name, sex, head and
   body, never their record's place), each villager's Faith before the first +1 since the last save and how many
   +1s; here, at the save, each believer who had any gets ONE record, written at once (VillageRecordAtSave):
       Faith changed
         Name / Faction / Age / Sex
         Faith: 40 -> 43
         Changed by: Practicing Devotion Builds Faith and Divine Energy (3 Devotion practices)
         Head / Body / Likes / Dislikes
   "Faith: a -> b" is the Faith before the first +1 and that plus every +1 Devotion gave: exactly what Devotion
   added, never the game's own Faith drift in between.  One who died or left before the save has no record
   (VvfpDevotionFaithForget).  Divine Energy is the village's, not a villager's: it is not logged here.  Without
   the companion loaded (its row off) nothing is done. */

typedef int (__stdcall *faith_take_fn)(const void *record, int *before, int *after);
typedef void (__stdcall *faith_forget_fn)(void);

static void faith_at_save(const unsigned char *records, const int *live, int live_count) {
    const struct game_records *r = &REC[g_game];
    HMODULE module;
    faith_take_fn take;
    faith_forget_fn forget;
    int j;
    if (g_game != 5 || records == NULL) {
        return;
    }
    module = GetModuleHandleA("VVFP Devotion Faith.dll");
    if (module == NULL) {
        return;
    }
    take = (faith_take_fn)GetProcAddress(module, "VvfpDevotionFaithTake");
    forget = (faith_forget_fn)GetProcAddress(module, "VvfpDevotionFaithForget");
    if (take == NULL || forget == NULL) {
        return;
    }
    for (j = 0; j < live_count; ++j) {
        const unsigned char *now = records + (size_t)live[j] * r->stride;
        int before = 0, after = 0, times = take(now, &before, &after);
        if (times > 0 && cod_log_ready() && record_at_save != NULL) {
            char lines[200];
            wsprintfA(lines, "  Faith: %d -> %d\n  Changed by: Practicing Devotion Builds Faith and Divine Energy"
                             " (%d Devotion practice%s)\n",
                      before, after, times, times == 1 ? "" : "s");
            COD_COUNT(logged);
            (void)record_at_save(g_game, VV_KIND_FAITH, now, lines);
        }
    }
    forget();
}
