/* Change Appearance's Undo changes, Reset to original and Random buttons, in all five games
   (native/shared/appearance_extras.h; the owner, 2026-10-28).

   Compiled once per game with /DHARNESS_GAME=<1..5>: this file includes that game's Origins companion
   source UNCHANGED and drives its real dialog procedures (and, where the export needs no game memory, the
   export itself) with the buttons' own WM_COMMANDs.  Stand-ins, as in change_appearance_harness.c: the
   Win32 calls a dialog needs a screen for (DialogBoxParamA runs the scripted presses, EndDialog records the
   result, MessageBoxA answers OK and remembers the text, InvalidateRect does nothing), and the two
   companions the windows ask by name -- "VVFP Original Look.dll" (each villager's original look, or not
   known) and "VVFP Head Look.dll" (the looks, kept in memory here) -- found through GetModuleHandleA /
   GetProcAddress.  Nothing is shown and no file is written (The Lost Children's mask table is switched off
   as in change_appearance_harness.c).

   Checked: Undo changes puts every control back and writes and charges nothing; Reset to original sets
   the known original (and only that villager's), says "Original look not known" and changes nothing
   otherwise; Random head, the hair colours, Random body, Random mask and Random look stay in the villager's
   sex, the game's colour groups and the window's pools; Cancel writes nothing; a look-only OK is charged
   (The Lost Children) or handed on as a change; and the Change Appearance for All look rows -- per sex, the
   covered villagers only, Leave as is changes nothing, Random only Young or Old.  And Change Appearance for
   All in A New Home and New Believers (Codex, PR #653): what is charged and logged is each villager's final
   look against the one the window opened on -- Reset to original plus an override back to the current look
   is no change. */
#include <windows.h>
#include <stdio.h>
#include <string.h>

/* Change Appearance for All's log writer and the companions' save-folder lookups resolve Documents: the whole
   process is pointed at a throwaway %TEMP% Documents first, so no run ever touches the real Documents\LDW. */
#include "harness_redirect_documents.h"

#ifndef HARNESS_GAME
#error "build with /DHARNESS_GAME=1..5"
#endif

static int h_failures;
static int h_checks;
static INT_PTR h_end_result;
static int h_unknown_said;          /* "Original look not known" was shown */
static const UINT *h_script;
static int h_script_len;

static BOOL WINAPI h_EndDialog(HWND window, INT_PTR result) {
    (void)window;
    h_end_result = result;
    return TRUE;
}

static int WINAPI h_MessageBoxA(HWND window, LPCSTR text, LPCSTR caption, UINT flags) {
    (void)window; (void)caption; (void)flags;
    if (text != NULL && strstr(text, "Original look not known") != NULL) {
        h_unknown_said++;
    }
    return IDOK;
}

static BOOL WINAPI h_InvalidateRect(HWND window, const RECT *rect, BOOL erase) {
    (void)window; (void)rect; (void)erase;
    return TRUE;
}

/* Press each scripted button against the real dialog procedure (the script ends in IDOK or IDCANCEL). */
static INT_PTR h_press(DLGPROC proc, const UINT *script, int len) {
    int i;
    h_end_result = -1;
    for (i = 0; i < len; ++i) {
        proc(NULL, WM_COMMAND, MAKEWPARAM(script[i], BN_CLICKED), 0);
    }
    return h_end_result;
}

static INT_PTR WINAPI h_DialogBoxParamA(HINSTANCE instance, LPCSTR name, HWND owner, DLGPROC proc,
                                        LPARAM param) {
    (void)instance; (void)name; (void)owner; (void)param;
    return h_press(proc, h_script, h_script_len);
}

/* ---- the two companions the windows ask for -------------------------------------------------------- */

#define H_ORIGINAL ((HMODULE)(UINT_PTR)0x10000)
#define H_HEAD_LOOK ((HMODULE)(UINT_PTR)0x20000)
static int h_original_there;        /* "VVFP Original Look.dll" is in the game */
static const void *h_original_record; /* the one villager whose original is known */
static int h_original_head, h_original_body, h_original_mask;
static int h_head_look_there;       /* "VVFP Head Look.dll" is in the game and the draws follow it */

#define H_LOOKS 300
static const void *h_look_record[H_LOOKS];
static int h_look_value[H_LOOKS];
static int h_look_count;
static int h_look_writes;           /* how many times the looks were written */

static int __stdcall h_original_get(int game, const void *record, int *head, int *body, int *mask) {
    (void)game;
    if (record == NULL || record != h_original_record) {
        return 0;
    }
    *head = h_original_head;
    *body = h_original_body;
    *mask = h_original_mask;
    return 1;
}

static int __stdcall h_look_installed(int game) {
    return game == HARNESS_GAME && h_head_look_there;
}

static int __stdcall h_look_get(int game, const void *record) {
    int i;
    (void)game;
    for (i = 0; i < h_look_count; ++i) {
        if (h_look_record[i] == record) {
            return h_look_value[i];
        }
    }
    return 0;
}

static void h_look_put(const void *record, int look) {
    int i;
    for (i = 0; i < h_look_count; ++i) {
        if (h_look_record[i] == record) {
            h_look_value[i] = look;
            return;
        }
    }
    h_look_record[h_look_count] = record;
    h_look_value[h_look_count++] = look;
}

static int __stdcall h_look_set(int game, const void *record, int look) {
    (void)game;
    h_look_writes++;
    h_look_put(record, look);
    return 1;
}

static int __stdcall h_look_set_many(int game, const void *const *records, const int *looks, int count) {
    int k;
    (void)game;
    h_look_writes++;
    for (k = 0; k < count; ++k) {
        h_look_put(records[k], looks[k]);
    }
    return 1;
}

/* "VVFP Parentage Export.dll"'s WriteVillageRecord: the "Appearance changed" records, counted here. */
#define H_PARENTAGE ((HMODULE)(UINT_PTR)0x30000)
static int h_log_lines;             /* "Appearance changed" records written */
static char h_log_last[256];

static int __stdcall h_write_record(int game, int kind, const void *record, int a, const char *before,
                                    const char *b, int c) {
    (void)game; (void)kind; (void)record; (void)a; (void)b; (void)c;
    h_log_lines++;
    lstrcpynA(h_log_last, before != NULL ? before : "", sizeof h_log_last);
    return 1;
}

/* "VVFP Skin Tones.dll": the tones kept in memory here (low byte: 0 none, 1..10, 15 the game's own), a birth
   tone each, and how many times the tones were written in one go. */
#define H_SKIN ((HMODULE)(UINT_PTR)0x40000)
#define H_SKINS 300
static int h_skin_there;
static int h_skin_fail;              /* the next SetMany cannot be written */
static const void *h_skin_record[H_SKINS];
static int h_skin_value[H_SKINS], h_skin_birth_of[H_SKINS];
static int h_skin_count;
static int h_skin_writes;

static int h_skin_at(const void *record, int add) {
    int i;
    for (i = 0; i < h_skin_count; ++i) {
        if (h_skin_record[i] == record) return i;
    }
    if (!add || h_skin_count >= H_SKINS) return -1;
    h_skin_record[h_skin_count] = record;
    h_skin_value[h_skin_count] = 0;
    h_skin_birth_of[h_skin_count] = 0;
    return h_skin_count++;
}

static void h_skin_put(const void *record, int tone, int birth) {
    int i = h_skin_at(record, 1);
    if (i >= 0) {
        h_skin_value[i] = tone;
        h_skin_birth_of[i] = birth;
    }
}

static int __stdcall h_skin_drawn(int game) {
    (void)game;
    return 1;
}

static int __stdcall h_skin_of(int game, const void *record) {
    int i = h_skin_at(record, 0);
    (void)game;
    return i < 0 ? 0 : h_skin_value[i] | (h_skin_birth_of[i] << 8);
}

static int __stdcall h_skin_birth(int game, const void *record) {
    int i = h_skin_at(record, 0);
    (void)game;
    return i < 0 ? 0 : h_skin_birth_of[i];
}

static int h_skin_ok(int tone) {
    return (tone >= 1 && tone <= 10) || tone == 15;
}

static int __stdcall h_skin_set(int game, const void *record, int tone) {
    int i = h_skin_at(record, 1);
    (void)game;
    if (i < 0 || !h_skin_ok(tone)) return 0;
    h_skin_value[i] = tone;
    return 1;
}

static int __stdcall h_skin_set_many(int game, const void *const *records, const int *tones, int count) {
    int k;
    (void)game;
    if (h_skin_fail) {
        h_skin_fail = 0;
        return 0;
    }
    for (k = 0; k < count; ++k) {
        if (!h_skin_ok(tones[k])) return 0;
    }
    for (k = 0; k < count; ++k) {
        int i = h_skin_at(records[k], 1);
        if (i >= 0) h_skin_value[i] = tones[k];
    }
    ++h_skin_writes;
    return 1;
}

static HMODULE WINAPI h_LoadLibraryExW(LPCWSTR path, HANDLE file, DWORD flags) {
    size_t n = path != NULL ? wcslen(path) : 0;
    static const wchar_t leaf[] = L"VVFP Parentage Export.dll";
    size_t k = sizeof leaf / sizeof leaf[0] - 1;
    if (n >= k && lstrcmpiW(path + n - k, leaf) == 0) {
        return H_PARENTAGE;
    }
    return LoadLibraryExW(path, file, flags);
}

static HMODULE WINAPI h_GetModuleHandleA(LPCSTR name) {
    if (name != NULL && lstrcmpiA(name, "VVFP Original Look.dll") == 0) {
        return h_original_there ? H_ORIGINAL : NULL;
    }
    if (name != NULL && lstrcmpiA(name, "VVFP Head Look.dll") == 0) {
        return h_head_look_there ? H_HEAD_LOOK : NULL;
    }
    if (name != NULL && lstrcmpiA(name, "VVFP Skin Tones.dll") == 0) {
        return h_skin_there ? H_SKIN : NULL;
    }
    return name == NULL ? GetModuleHandleA(NULL) : NULL;   /* no other companion is in this test */
}

static FARPROC WINAPI h_GetProcAddress(HMODULE module, LPCSTR name) {
    if (module == H_ORIGINAL) {
        return lstrcmpA(name, "VvfpOriginalLookGet") == 0 ? (FARPROC)h_original_get : NULL;
    }
    if (module == H_HEAD_LOOK) {
        if (lstrcmpA(name, "VvfpHeadLookInstalled") == 0) return (FARPROC)h_look_installed;
        if (lstrcmpA(name, "VvfpHeadLookGet") == 0) return (FARPROC)h_look_get;
        if (lstrcmpA(name, "VvfpHeadLookSet") == 0) return (FARPROC)h_look_set;
        if (lstrcmpA(name, "VvfpHeadLookSetMany") == 0) return (FARPROC)h_look_set_many;
        return NULL;
    }
    if (module == H_SKIN) {
        if (lstrcmpA(name, "VvfpSkinToneDrawn") == 0) return (FARPROC)h_skin_drawn;
        if (lstrcmpA(name, "VvfpSkinToneOf") == 0) return (FARPROC)h_skin_of;
        if (lstrcmpA(name, "VvfpSkinToneSet") == 0) return (FARPROC)h_skin_set;
        if (lstrcmpA(name, "VvfpSkinToneBirth") == 0) return (FARPROC)h_skin_birth;
        if (lstrcmpA(name, "VvfpSkinToneSetMany") == 0) return (FARPROC)h_skin_set_many;
        return NULL;
    }
    if (module == H_PARENTAGE) {
        return lstrcmpA(name, "WriteVillageRecord") == 0 ? (FARPROC)h_write_record : NULL;
    }
    return GetProcAddress(module, name);
}

#define EndDialog h_EndDialog
#define LoadLibraryExW h_LoadLibraryExW
#define MessageBoxA h_MessageBoxA
#define InvalidateRect h_InvalidateRect
#define DialogBoxParamA h_DialogBoxParamA
#define GetModuleHandleA h_GetModuleHandleA
#define GetProcAddress h_GetProcAddress

#if HARNESS_GAME == 1
#include "../vv1_origins_icons/vv1_origins_icons.c"
#elif HARNESS_GAME == 2
#include "../vv2_origins_icons/vv2_origins_icons.c"
#elif HARNESS_GAME == 3
#include "../vv3_full_mastery_candidate/vv3_full_mastery_candidate.c"
#elif HARNESS_GAME == 4
#include "../vv4_origins_icons/vv4_origins_icons.c"
#elif HARNESS_GAME == 5
#include "../vv5_task9_origins/vv5_task9_origins.c"
#else
#error "HARNESS_GAME must be 1..5"
#endif

#undef EndDialog
#undef LoadLibraryExW
#undef MessageBoxA
#undef InvalidateRect
#undef DialogBoxParamA
#undef GetModuleHandleA
#undef GetProcAddress

static void h_check(int ok, const char *what) {
    h_checks++;
    if (!ok) {
        h_failures++;
        printf("FAIL game %d: %s\n", HARNESS_GAME, what);
    }
}

/* The game's own fixed addresses Change Appearance for All reads: the harness is linked fixed at 0x400000
   and this zeroed block lies past its code, over them (vv5_mask_identity_harness.c's way). */
static unsigned char h_backing[0x500000];

static int h_game_memory(unsigned int lo, unsigned int size) {
    unsigned int b = (unsigned int)(UINT_PTR)h_backing;
    return lo >= b && lo + size <= b + sizeof h_backing;
}

static void h_fresh(void) {
    h_original_there = 0;
    h_original_record = NULL;
    h_head_look_there = 0;
    h_look_count = 0;
    h_look_writes = 0;
    h_skin_there = 0;
    h_skin_fail = 0;
    h_skin_count = 0;
    h_skin_writes = 0;
    h_unknown_said = 0;
    h_log_lines = 0;
    h_log_last[0] = '\0';
}

static int h_in(const unsigned char *rows, int n, int v) {
    int i;
    for (i = 0; i < n; ++i) {
        if (rows[i] == v) {
            return 1;
        }
    }
    return 0;
}

/* ---- the shared Change Appearance for All look rows -------------------------------------------------- */

/* Six villagers, 0..2 men and 3..5 women; 2 and 5 are not covered (the window's game skips them). */
static void h_look_rows(void) {
    static unsigned char villagers[6][16];
    static vvfp_ax_look_plan plan;
    vvfp_head_look_api api;
    int choice[2], i, k, covered;
    unsigned int rng = 12345u;
    h_fresh();
    h_head_look_there = 1;
    h_check(vvfp_head_look_find(HARNESS_GAME, &api) && api.set_many != NULL, "the head-look exports are found");
    choice[0] = choice[1] = 99;
    vvfp_ax_look_rows_init(NULL, 1, choice);
    h_check(choice[0] == VVFP_AX_LEAVE && choice[1] == VVFP_AX_LEAVE, "both rows open on Leave as is");
    plan.count = 0;
    for (i = 0; i < 6; ++i) {
        covered = i != 2 && i != 5;
        if (covered) {
            vvfp_ax_look_plan_add(&plan, &api, HARNESS_GAME, villagers[i], choice[i < 3 ? 0 : 1], 0, &rng);
        }
    }
    h_check(plan.count == 0 && vvfp_ax_look_plan_commit(&plan, &api, HARNESS_GAME) && h_look_writes == 0,
            "Leave as is changes nobody and writes nothing");
    h_check(vvfp_ax_look_rows_command(VVFP_AX_LOOK_ROW(0) + 3, choice) && choice[0] == VVFP_HEAD_LOOK_OLD
            && choice[1] == VVFP_AX_LEAVE, "the men's Old changes the men's row only");
    h_check(vvfp_ax_look_rows_command(VVFP_AX_LOOK_ROW(1) + 4, choice) && choice[1] == VVFP_AX_RANDOM,
            "the women's Random");
    h_check(!vvfp_ax_look_rows_command(VVFP_AX_LOOK_ROW(1) + 5, choice), "the row's label is not a choice");
    for (k = 0; k < 40; ++k) {
        h_look_count = 0;
        h_look_writes = 0;
        plan.count = 0;
        for (i = 0; i < 6; ++i) {
            covered = i != 2 && i != 5;
            if (covered) {
                vvfp_ax_look_plan_add(&plan, &api, HARNESS_GAME, villagers[i], choice[i < 3 ? 0 : 1], 0, &rng);
            }
        }
        h_check(vvfp_ax_look_plan_commit(&plan, &api, HARNESS_GAME) && h_look_writes == 1,
                "the planned looks are kept in one write");
        h_check(h_look_get(HARNESS_GAME, villagers[0]) == VVFP_HEAD_LOOK_OLD
                && h_look_get(HARNESS_GAME, villagers[1]) == VVFP_HEAD_LOOK_OLD, "every covered man is Old");
        h_check(h_look_get(HARNESS_GAME, villagers[3]) == VVFP_HEAD_LOOK_YOUNG
                || h_look_get(HARNESS_GAME, villagers[3]) == VVFP_HEAD_LOOK_OLD, "Random is only Young or Old");
        h_check(h_look_get(HARNESS_GAME, villagers[4]) != VVFP_HEAD_LOOK_AUTO, "Random is never Auto");
        h_check(h_look_get(HARNESS_GAME, villagers[2]) == VVFP_HEAD_LOOK_AUTO
                && h_look_get(HARNESS_GAME, villagers[5]) == VVFP_HEAD_LOOK_AUTO, "nobody who is not covered");
        vvfp_ax_look_plan_undo(&plan, &api, HARNESS_GAME);
        h_check(h_look_get(HARNESS_GAME, villagers[0]) == VVFP_HEAD_LOOK_AUTO, "undone when the OK fails later");
    }
    /* Reset to original: Auto for a villager whose original is known, under a row left as is. */
    choice[0] = choice[1] = VVFP_AX_LEAVE;
    h_look_count = 0;
    h_look_put(villagers[0], VVFP_HEAD_LOOK_OLD);
    h_look_put(villagers[1], VVFP_HEAD_LOOK_OLD);
    plan.count = 0;
    vvfp_ax_look_plan_add(&plan, &api, HARNESS_GAME, villagers[0], choice[0], 1, &rng);
    vvfp_ax_look_plan_add(&plan, &api, HARNESS_GAME, villagers[1], choice[0], 0, &rng);
    vvfp_ax_look_plan_commit(&plan, &api, HARNESS_GAME);
    h_check(h_look_get(HARNESS_GAME, villagers[0]) == VVFP_HEAD_LOOK_AUTO
            && h_look_get(HARNESS_GAME, villagers[1]) == VVFP_HEAD_LOOK_OLD,
            "Reset to original makes the known villager Auto and leaves the unknown one");
}

/* ---- the shared Change Appearance for All Skin tone list ---------------------------------------------- */

/* Five villagers: 0 tone 4 (born 4), 1 tone 7 (born 2), 2 no tone kept, 3 the game's own (born 9), 4 tone 2
   (no birth tone kept). */
static void h_skin_village(unsigned char villagers[5][16]) {
    h_skin_count = 0;
    h_skin_writes = 0;
    h_skin_put(villagers[0], 4, 4);
    h_skin_put(villagers[1], 7, 2);
    h_skin_put(villagers[3], 15, 9);
    h_skin_put(villagers[4], 2, 0);
}

static void h_skin_rows(void) {
    static unsigned char villagers[5][16];
    static vvfp_skin_all all;
    unsigned int rng = 777u;
    int i, k, seen[16];
    h_fresh();
    vvfp_skin_all_open(&all, HARNESS_GAME);
    h_check(!all.offered && !vvfp_skin_all_chosen(&all), "no Skin Tones DLL: the list is not offered");
    all.choice = VVFP_SKIN_ALL_FIRST_TONE;
    h_check(!vvfp_skin_all_chosen(&all), "a list not offered is never chosen");
    h_skin_there = 1;
    vvfp_skin_all_open(&all, HARNESS_GAME);
    h_check(all.offered && all.choice == VVFP_SKIN_ALL_LEAVE && all.count == 0, "the list opens on Leave as is");
    h_check(VVFP_SKIN_ALL_FIRST_TONE + VVFP_SKIN_TONE_SCALE == 14,
            "Leave, Random, Reset, then the eleven tones (Default/Base Game among them)");
    h_check(vvfp_skin_tone_of_entry(HARNESS_GAME, vvfp_skin_tone_base_rank(HARNESS_GAME) - 1) == VVFP_SKIN_TONE_GAMES_OWN
            && vvfp_skin_entry_of(HARNESS_GAME, 0) == vvfp_skin_tone_base_rank(HARNESS_GAME) - 1,
            "the list is the game's scale: Default/Base Game at its color's place, none kept shown there");
    all.choice = VVFP_SKIN_ALL_FIRST_TONE + 3;
    vvfp_skin_all_start(NULL, &all);
    h_check(all.choice == VVFP_SKIN_ALL_LEAVE, "Undo changes puts the list back on Leave as is");
    h_check(vvfp_skin_all_command(NULL, &all, VVFP_AX_SKIN_LIST, CBN_SELCHANGE) && !vvfp_skin_all_command(NULL, &all,
            VVFP_AX_SKIN_LIST + 1, CBN_SELCHANGE), "the list's own id only");
    /* Leave as is: nobody. */
    h_skin_village(villagers);
    all.choice = VVFP_SKIN_ALL_LEAVE;
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
    h_check(all.count == 0 && vvfp_skin_all_commit(&all, HARNESS_GAME) && h_skin_writes == 0,
            "Leave as is changes nobody and writes nothing");
    /* One tone for everyone: only a change is planned; a villager with none kept counts as the game's own. */
    all.choice = VVFP_SKIN_ALL_FIRST_TONE + vvfp_skin_tone_rank(HARNESS_GAME, 7) - 1;     /* tone 7 */
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
    h_check(all.count == 4, "tone 7: everyone but the one who has it");
    h_check(vvfp_skin_all_commit(&all, HARNESS_GAME) && h_skin_writes == 1, "the tones are kept in one write");
    for (i = 0; i < 5; ++i) h_check((h_skin_of(HARNESS_GAME, villagers[i]) & 0xFF) == 7, "everyone is tone 7");
    vvfp_skin_all_undo(&all, HARNESS_GAME);
    h_check((h_skin_of(HARNESS_GAME, villagers[0]) & 0xFF) == 4 && (h_skin_of(HARNESS_GAME, villagers[2]) & 0xFF) == 15
            && (h_skin_of(HARNESS_GAME, villagers[1]) & 0xFF) == 7,
            "undone when the OK fails later (none kept goes back as the game's own, as it was drawn)");
    /* Default/Base Game. */
    h_skin_village(villagers);
    all.choice = VVFP_SKIN_ALL_FIRST_TONE + vvfp_skin_tone_base_rank(HARNESS_GAME) - 1;
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
    h_check(all.count == 3 && all.tone[0] == 15, "Game's own: the three with a tone of their own");
    /* Reset to birth tone: only a villager with a birth tone kept, and only a change. */
    all.choice = VVFP_SKIN_ALL_BIRTH;
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
    h_check(all.count == 2 && all.record[0] == villagers[1] && all.tone[0] == 2 && all.record[1] == villagers[3]
            && all.tone[1] == 9, "Reset to birth tone: each to their own birth tone, none for the unknown");
    /* Random: any of the eleven, each villager alone, Default/Base Game included (the owner, 2026-12-04). */
    for (k = 0; k < 16; ++k) seen[k] = 0;
    all.choice = VVFP_SKIN_ALL_RANDOM;
    for (k = 0; k < 200; ++k) {
        h_skin_village(villagers);
        all.count = 0;
        for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
        for (i = 0; i < all.count; ++i) {
            h_check(vvfp_skin_tone_is(all.tone[i]), "Random is one of the eleven");
            if (vvfp_skin_tone_is(all.tone[i])) seen[all.tone[i]] = 1;
        }
    }
    for (k = 1; k <= 10; ++k) h_check(seen[k], "Random reaches every tone");
    h_check(seen[15], "Random reaches Default/Base Game");
    /* A write that fails keeps nothing. */
    h_skin_village(villagers);
    all.choice = VVFP_SKIN_ALL_FIRST_TONE;               /* tone 1 */
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
    h_skin_fail = 1;
    h_check(!vvfp_skin_all_commit(&all, HARNESS_GAME) && (h_skin_of(HARNESS_GAME, villagers[0]) & 0xFF) == 4,
            "a tone write that fails is told and keeps nothing");
    /* Reset to original also puts the tone back to the birth tone (the owner, 2026-12-04): under Leave as is,
       each villager the reset reaches goes to the tone Reset to birth tone gives; one with no birth tone kept,
       or the reset not reaching them, is left as is. */
    h_skin_village(villagers);
    all.choice = VVFP_SKIN_ALL_LEAVE;
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_reset(&all, HARNESS_GAME, villagers[i], &rng, i != 3);
    h_check(all.count == 1 && all.record[0] == villagers[1] && all.tone[0] == 2 && all.choice == VVFP_SKIN_ALL_LEAVE,
            "Reset to original: the birth tone for each villager it reaches that has one kept, the list left as is");
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_reset(&all, HARNESS_GAME, villagers[i], &rng, 1);
    h_check(all.count == 2 && all.tone[0] == 2 && all.record[1] == villagers[3] && all.tone[1] == 9,
            "Reset to original: the same villagers and tones as the list's Reset to birth tone");
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_reset(&all, HARNESS_GAME, villagers[i], &rng, 0);
    h_check(all.count == 0, "no Reset to original: Leave as is changes nobody");
    all.choice = VVFP_SKIN_ALL_FIRST_TONE + vvfp_skin_tone_rank(HARNESS_GAME, 7) - 1;     /* tone 7 */
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_reset(&all, HARNESS_GAME, villagers[i], &rng, 1);
    h_check(all.count == 4 && all.tone[0] == 7, "a tone chosen in the list is applied over the reset");
    all.choice = VVFP_SKIN_ALL_LEAVE;
    all.offered = 0;
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_reset(&all, HARNESS_GAME, villagers[i], &rng, 1);
    h_check(all.count == 0, "the Skin Tones row off: Reset to original leaves every tone");
    all.offered = 1;
    /* The per-villager window: Reset to original's tone is Reset to birth tone's. */
    {
        vvfp_skin_window w;
        h_skin_village(villagers);
        vvfp_skin_window_open(&w, HARNESS_GAME, villagers[1]);
        h_check(vvfp_skin_window_reset(NULL, &w, HARNESS_GAME, villagers[1]) && w.tone == 2
                && vvfp_skin_window_changed(&w), "the window: Reset to original shows the birth tone");
        h_check(vvfp_skin_window_keep(NULL, &w, HARNESS_GAME, villagers[1])
                && (h_skin_of(HARNESS_GAME, villagers[1]) & 0xFF) == 2, "and OK keeps it");
        vvfp_skin_window_open(&w, HARNESS_GAME, villagers[4]);
        h_check(!vvfp_skin_window_reset(NULL, &w, HARNESS_GAME, villagers[4]) && w.tone == 2
                && !vvfp_skin_window_changed(&w), "the window: no birth tone kept, the tone is left");
        vvfp_skin_window_open(&w, HARNESS_GAME, villagers[0]);
        h_check(!vvfp_skin_window_reset(NULL, &w, HARNESS_GAME, villagers[0]) && !vvfp_skin_window_changed(&w),
                "the window: already the birth tone, nothing to keep");
        h_skin_there = 0;
        vvfp_skin_window_open(&w, HARNESS_GAME, villagers[1]);
        h_check(!w.offered && !vvfp_skin_window_reset(NULL, &w, HARNESS_GAME, villagers[1])
                && !vvfp_skin_window_changed(&w), "the window: the Skin Tones row off, nothing");
        h_skin_there = 1;
    }
    h_skin_village(villagers);                          /* the price checks below: tone 1 planned for some */
    all.choice = VVFP_SKIN_ALL_FIRST_TONE;
    all.count = 0;
    for (i = 0; i < 5; ++i) vvfp_skin_all_plan_add(&all, HARNESS_GAME, villagers[i], &rng);
    /* The price:a tone alone is free while SKIN_TONE_FOR_ALL_FREE is 1; anything else charged keeps the price. */
    h_check(SKIN_TONE_FOR_ALL_FREE == 1, "a skin tone change alone is free for now (the owner has not decided)");
    h_check(!vvfp_skin_all_charges(0, &all, 1), "tones alone, free: no charge");
    h_check(vvfp_skin_all_charges(0, &all, 0), "tones alone, not free: the window's price");
    h_check(vvfp_skin_all_charges(2, &all, 1) && vvfp_skin_all_charges(2, &all, 0),
            "tones with another change: the window's full price either way");
    all.count = 0;
    h_check(!vvfp_skin_all_charges(0, &all, 0), "no tone changed and nothing else: no charge");
}

/* ---- each game's per-villager window ---------------------------------------------------------------- */

#if HARNESS_GAME == 2
static unsigned char *h_record, *h_other, *h_player;

static int h_run(int sex, const UINT *script, int len) {
    memset(h_record, 0, 0x10000);
    *(int *)(h_record + VV2_SEX_OFFSET) = sex;
    *(int *)(h_record + VV_AGE_OFFSET) = 600;
    *(int *)(h_record + VV2_HEAD_OFFSET) = 3;
    *(int *)(h_record + VV2_BODY_OFFSET) = 4;
    *(int *)(h_other + VV2_HEAD_OFFSET) = 3;
    *(int *)(h_other + VV2_BODY_OFFSET) = 4;
    *(int *)(h_player + VV2_TECH_BALANCE_OFFSET) = 10000;
    vv2_mask_table_state = -1;
    h_script = script;
    h_script_len = len;
    return ShowVV2AppearanceChooser(h_player, h_record, 0);
}

#define H_HEAD() (*(int *)(h_record + VV2_HEAD_OFFSET))
#define H_BODY() (*(int *)(h_record + VV2_BODY_OFFSET))
#define H_TECH() (*(int *)(h_player + VV2_TECH_BALANCE_OFFSET))

static void h_game(void) {
    int s, c, k, result;
    {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, VVFP_AX_RANDOM_MASK, VVFP_AX_UNDO, IDOK };
        h_fresh();
        result = h_run(1, script, 5);
        h_check(result == 0 && H_HEAD() == 3 && H_BODY() == 4 && H_TECH() == 10000,
                "Undo changes: nothing written, nothing charged");
    }
    {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, IDCANCEL };
        h_fresh();
        result = h_run(1, script, 3);
        h_check(result == 0 && H_HEAD() == 3 && H_BODY() == 4 && H_TECH() == 10000, "Cancel writes nothing");
    }
    {
        UINT script[] = { VVFP_AX_RESET, IDOK };
        h_fresh();
        result = h_run(1, script, 2);
        h_check(h_unknown_said == 1 && result == 0 && H_HEAD() == 3 && H_TECH() == 10000,
                "no Original Look DLL: \"Original look not known\", nothing changed");
        h_fresh();
        h_original_there = 1;
        h_original_record = h_other;      /* someone else's original is known, not this villager's */
        result = h_run(1, script, 2);
        h_check(h_unknown_said == 1 && result == 0 && H_HEAD() == 3, "an unknown villager: nothing changed");
        h_fresh();
        h_original_there = 1;
        h_original_record = h_record;
        h_original_head = 9;
        h_original_body = 11;
        h_original_mask = 0;
        result = h_run(1, script, 2);
        h_check(result == 1 && H_HEAD() == 9 && H_BODY() == 11 && H_TECH() == 5000,
                "Reset to original: the known original, charged like any change");
        h_check(*(int *)(h_other + VV2_HEAD_OFFSET) == 3 && *(int *)(h_other + VV2_BODY_OFFSET) == 4,
                "and nobody else");
        /* The owner, 2026-12-04: and the skin tone back to the birth tone, at the same price. */
        h_fresh();
        h_original_there = 1;
        h_original_record = h_record;
        h_original_head = 9;
        h_original_body = 11;
        h_original_mask = 0;
        h_skin_there = 1;
        h_skin_put(h_record, 7, 2);
        result = h_run(1, script, 2);
        h_check(result == 1 && H_HEAD() == 9 && H_TECH() == 5000 && (h_skin_of(2, h_record) & 0xFF) == 2,
                "Reset to original: the birth tone too, at the same price");
        h_fresh();
        h_original_there = 1;
        h_original_record = h_record;
        h_original_head = 9;
        h_original_body = 11;
        h_original_mask = 0;
        h_skin_there = 1;
        h_skin_put(h_record, 7, 0);
        result = h_run(1, script, 2);
        h_check(result == 1 && H_HEAD() == 9 && (h_skin_of(2, h_record) & 0xFF) == 7,
                "Reset to original: no birth tone kept, the tone is left");
        h_fresh();
        h_skin_there = 1;
        h_skin_put(h_record, 7, 2);
        result = h_run(1, script, 2);
        h_check(h_unknown_said == 1 && result == 0 && (h_skin_of(2, h_record) & 0xFF) == 7,
                "original look not known: nothing changed, the tone neither");
    }
    for (s = 0; s < 2; ++s) {
        for (c = 0; c < 5; ++c) {
            for (k = 0; k < 12; ++k) {
                UINT script[] = { (UINT)(VVFP_AX_HAIR_FIRST + c), IDOK };
                h_fresh();
                h_run(s ? 2 : 1, script, 2);
                h_check(h_in(caf_hair[s][c], caf_hair_n[s][c], H_HEAD()),
                        "a hair colour gives a head of that colour group and the villager's sex");
            }
        }
    }
    for (k = 0; k < 20; ++k) {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, VVFP_AX_RANDOM_MASK, IDOK };
        h_fresh();
        h_run(1, script, 4);
        h_check(H_HEAD() >= 0 && H_HEAD() < VV2_APPEARANCE_COUNT && H_BODY() >= 0 && H_BODY() < VV2_APPEARANCE_COUNT
                && vv2_appearance_mask >= 0 && vv2_appearance_mask < VV2_MASK_COUNT, "the randoms stay in range");
    }
    {
        UINT script[] = { VVFP_AX_RANDOM_LOOK, IDOK };
        h_fresh();
        h_head_look_there = 1;
        result = h_run(1, script, 2);
        h_check(result == 1 && H_TECH() == 5000 && H_HEAD() == 3 && H_BODY() == 4
                && (h_look_get(2, h_record) == VVFP_HEAD_LOOK_YOUNG || h_look_get(2, h_record) == VVFP_HEAD_LOOK_OLD),
                "a look-only OK keeps the look (Young or Old) and is charged 5,000");
    }
    {
        UINT script[] = { VVFP_AX_RANDOM_LOOK, VVFP_AX_UNDO, IDOK };
        h_fresh();
        h_head_look_there = 1;
        result = h_run(1, script, 3);
        h_check(result == 0 && H_TECH() == 10000 && h_look_writes == 0, "Undo puts the look back: nothing kept");
    }
    {
        UINT script[] = { VVFP_AX_RANDOM_LOOK, IDCANCEL };
        h_fresh();
        h_head_look_there = 1;
        result = h_run(1, script, 2);
        h_check(result == 0 && H_TECH() == 10000 && h_look_writes == 0, "Cancel keeps no look");
    }
    /* Change Appearance for All's own plan, by sex, over the covered (active) records only. */
    {
        static vvfp_ax_look_plan plan;
        unsigned char *base = (unsigned char *)VirtualAlloc(NULL, (SIZE_T)VV2_RECORD_COUNT * VV2_RECORD_STRIDE,
                                                            MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
        int i;
        h_fresh();
        h_head_look_there = 1;
        caf_look_offered = vvfp_head_look_find(2, &caf_look_api);
        for (i = 0; i < 4; ++i) {
            base[(size_t)i * VV2_RECORD_STRIDE + VV2_ACTIVE_OFFSET] = i != 3;   /* record 3 is not covered */
            *(int *)(base + (size_t)i * VV2_RECORD_STRIDE + VV2_SEX_OFFSET) = i < 2 ? 1 : 2;
        }
        caf_look[0] = VVFP_HEAD_LOOK_YOUNG;
        caf_look[1] = VVFP_AX_LEAVE;
        caf_reset = 0;
        caf_plan_looks(base, &plan);
        h_check(plan.count == 2 && plan.record[0] == base && plan.record[1] == base + VV2_RECORD_STRIDE,
                "For All: the men's row reaches the covered men only");
        caf_look[0] = VVFP_AX_LEAVE;
        caf_look[1] = VVFP_HEAD_LOOK_OLD;
        caf_plan_looks(base, &plan);
        h_check(plan.count == 1 && plan.record[0] == base + 2 * VV2_RECORD_STRIDE,
                "For All: the women's row reaches the covered women only");
        h_skin_there = 1;
        h_skin_count = 0;
        vvfp_skin_all_open(&caf_skin, 2);
        caf_skin.choice = VVFP_SKIN_ALL_FIRST_TONE + vvfp_skin_tone_rank(2, 5) - 1;   /* tone 5 */
        caf_plan_skins(base, &caf_skin);
        h_check(caf_skin.count == 3 && caf_skin.record[2] == base + 2 * VV2_RECORD_STRIDE && caf_skin.tone[0] == 5,
                "For All: the Skin tone list reaches every covered villager, men and women");
        /* Reset to original (the owner, 2026-12-04): the birth tone of each villager whose original look is
           known, the same villagers the look reset reaches. */
        h_skin_count = 0;
        h_skin_put(base, 7, 2);
        h_skin_put(base + VV2_RECORD_STRIDE, 7, 2);
        h_original_there = 1;
        h_original_record = base;
        h_original_head = h_original_body = h_original_mask = 0;
        caf_skin.choice = VVFP_SKIN_ALL_LEAVE;
        caf_reset = 1;
        caf_plan_skins(base, &caf_skin);
        h_check(caf_skin.count == 1 && caf_skin.record[0] == base && caf_skin.tone[0] == 2,
                "For All: Reset to original puts the birth tone back where the original look is known");
        caf_reset = 0;
        caf_plan_skins(base, &caf_skin);
        h_check(caf_skin.count == 0, "For All: without Reset to original, Leave as is changes no tone");
        VirtualFree(base, 0, MEM_RELEASE);
    }
}

#elif HARNESS_GAME == 5
/* Change Appearance for All's own apply (caf_apply): the records in the harness's memory, the mask table
   at the 150-villager build's own address (in h_backing).  One man:
   head 3, body 4, mask none; his original head `original_head`, body 4, mask none. */
static void h_forall_village(unsigned char *records, int original_head) {
    memset(records, 0, (size_t)150 * VV5_REC_STRIDE);
    memset((void *)(UINT_PTR)VV5_STOCK_MASK_TABLE, 0, 75);
    g_vv5_rec_base = (unsigned int)(UINT_PTR)records;
    g_vv5_slots = 150;
    records[VV5_OFF_ACTIVE] = 1;
    *(int *)(records + VV5_OFF_SEX) = 0;
    *(int *)(records + VV5_OFF_HEAD) = 3;
    *(int *)(records + VV5_OFF_BODY) = 4;
    h_original_there = 1;
    h_original_record = records;
    h_original_head = original_head;
    h_original_body = 4;
    h_original_mask = 0;
    caf_head[0] = caf_head[1] = caf_body[0] = caf_body[1] = caf_mask[0] = caf_mask[1] = -1;
    caf_heads_mode = caf_bodies_mode = caf_mask_dist = 0;
    caf_single_mask = -1;
    caf_look[0] = caf_look[1] = VVFP_AX_LEAVE;
    caf_reset = 1;
}

static void h_forall(void) {
    unsigned char *records = (unsigned char *)VirtualAlloc(NULL, (SIZE_T)150 * VV5_REC_STRIDE,
                                                           MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    if (!h_game_memory(VV5_STOCK_MASK_TABLE, 75) || records == NULL) {
        h_check(0, "the game's mask table address for Change Appearance for All");
        return;
    }
    /* Codex, PR #653: Reset to original (head 2) and the men's head 3 -- the look he has now. */
    h_fresh();
    h_forall_village(records, 2);
    caf_head[0] = 3;
    h_check(caf_apply() == 0 && *(int *)(records + VV5_OFF_HEAD) == 3 && h_log_lines == 0,
            "For All: Reset to original plus an override back to the current look: no change to charge, no record");
    /* Reset to original alone, to a different original: one change and one record. */
    h_fresh();
    h_forall_village(records, 2);
    h_check(caf_apply() == 1 && *(int *)(records + VV5_OFF_HEAD) == 2 && h_log_lines == 1
            && strstr(h_log_last, "Old head: 3") != NULL && strstr(h_log_last, "New head: 2") != NULL,
            "For All: Reset to a different original is one change and one record, old look to new");
    /* Reset to original also puts the birth tone back (the owner, 2026-12-04), where the original is known. */
    h_fresh();
    h_forall_village(records, 2);
    records[VV5_REC_STRIDE + VV5_OFF_ACTIVE] = 1;        /* a second villager, whose original is not known */
    h_skin_there = 1;
    h_skin_put(records, 7, 2);
    h_skin_put(records + VV5_REC_STRIDE, 7, 2);
    vvfp_skin_all_open(&caf_skin, 5);
    caf_plan_skins(&caf_skin);
    h_check(caf_skin.count == 1 && caf_skin.record[0] == records && caf_skin.tone[0] == 2,
            "For All: Reset to original puts the birth tone back where the original look is known");
    caf_reset = 0;
    caf_plan_skins(&caf_skin);
    h_check(caf_skin.count == 0, "For All: without Reset to original, Leave as is changes no tone");
}

static void h_game(void) {
    int s, c, k, result, h, b, m;
    {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, VVFP_AX_RANDOM_MASK, VVFP_AX_UNDO, IDOK };
        h_fresh();
        h = 3; b = 4; m = 2;
        h_script = script; h_script_len = 5;
        ShowAppearanceChooser(0, 600, &h, &b, &m);
        h_check(h == 3 && b == 4 && m == 2, "Undo changes: the router is handed back what it had (no change)");
    }
    {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_MASK, IDCANCEL };
        h_fresh();
        h = 3; b = 4; m = 2;
        h_script = script; h_script_len = 3;
        result = ShowAppearanceChooser(0, 600, &h, &b, &m);
        h_check(result == 0 && h == 3 && b == 4 && m == 2, "Cancel hands nothing back");
    }
    {
        UINT script[] = { VVFP_AX_RESET, IDOK };
        h_fresh();
        h = 3; b = 4; m = 2;
        h_script = script; h_script_len = 2;
        ShowAppearanceChooser(0, 600, &h, &b, &m);
        h_check(h_unknown_said == 1 && h == 3 && b == 4 && m == 2,
                "no Original Look DLL: \"Original look not known\", nothing changed");
    }
    for (s = 0; s < 2; ++s) {
        for (c = 0; c < 5; ++c) {
            for (k = 0; k < 12; ++k) {
                UINT script[] = { (UINT)(VVFP_AX_HAIR_FIRST + c), IDOK };
                static const unsigned char *const groups[2][5] = {
                    { CAF_M_BLACK, CAF_M_BROWN, CAF_M_RED, CAF_M_BLONDE, CAF_M_OTHER },
                    { CAF_F_BLACK, CAF_F_BROWN, CAF_F_RED, CAF_F_BLONDE, CAF_F_OTHER } };
                static const int sizes[2][5] = {
                    { sizeof CAF_M_BLACK, sizeof CAF_M_BROWN, sizeof CAF_M_RED, sizeof CAF_M_BLONDE, sizeof CAF_M_OTHER },
                    { sizeof CAF_F_BLACK, sizeof CAF_F_BROWN, sizeof CAF_F_RED, sizeof CAF_F_BLONDE, sizeof CAF_F_OTHER } };
                h_fresh();
                h = 0; b = 0; m = 0;
                h_script = script; h_script_len = 2;
                ShowAppearanceChooser(s, 600, &h, &b, &m);
                h_check(h_in(groups[s][c], sizes[s][c], h),
                        "a hair colour gives a head of that colour group and the villager's sex");
            }
        }
    }
    for (k = 0; k < 20; ++k) {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, VVFP_AX_RANDOM_MASK, IDOK };
        h_fresh();
        h = 0; b = 0; m = 0;
        h_script = script; h_script_len = 4;
        ShowAppearanceChooser(1, 600, &h, &b, &m);
        h_check(h >= 0 && h < APPEARANCE_HEAD_COUNT && b >= 0 && b < APPEARANCE_BODY_COUNT && m >= 0
                && m < APPEARANCE_MASK_COUNT, "the randoms stay in range (the mask pool: none or any of the five)");
    }
    h_forall();
}

#elif HARNESS_GAME == 3
static unsigned char h_record[0x2000];

static void h_open(int sex) {
    vv3_appearance_sex = sex;
    vv3_appearance_age = 600;
    vv3_appearance_look_offered = 0;
    vv3_appearance_look = 0;
    vv3_appearance_head = vv3_appearance_open_head = 3;
    vv3_appearance_body = vv3_appearance_open_body = 4;
    vv3_appearance_mask = vv3_appearance_open_mask = 2;
    vv3_appearance_open_look = 0;
    vv3_appearance_record = h_record;
    vv3_appearance_rng = 77u;
}

static void h_game(void) {
    int s, c, k;
    {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, VVFP_AX_RANDOM_MASK, VVFP_AX_UNDO, IDOK };
        h_fresh();
        h_open(0);
        h_press(vv3_appearance_dialog, script, 5);
        h_check(vv3_appearance_head == 3 && vv3_appearance_body == 4 && vv3_appearance_mask == 2,
                "Undo changes: every control as the villager looks now");
    }
    {
        UINT script[] = { VVFP_AX_RESET, IDOK };
        h_fresh();
        h_open(0);
        h_press(vv3_appearance_dialog, script, 2);
        h_check(h_unknown_said == 1 && vv3_appearance_head == 3 && vv3_appearance_body == 4,
                "no Original Look DLL: \"Original look not known\", nothing changed");
        h_fresh();
        h_original_there = 1;
        h_original_record = h_record;
        h_original_head = 12; h_original_body = 13; h_original_mask = 0;
        h_open(0);
        h_press(vv3_appearance_dialog, script, 2);
        h_check(h_end_result == 1 && vv3_appearance_head == 12 && vv3_appearance_body == 13
                && vv3_appearance_mask == 0, "Reset to original: the known original");
        /* The owner, 2026-12-04: and the skin tone back to the birth tone. */
        h_fresh();
        h_original_there = 1;
        h_original_record = h_record;
        h_original_head = 12; h_original_body = 13; h_original_mask = 0;
        h_skin_there = 1;
        h_skin_put(h_record, 7, 2);
        h_open(0);
        vvfp_skin_window_open(&vv3_appearance_skin, 3, h_record);
        h_press(vv3_appearance_dialog, script, 2);
        h_check(h_end_result == 1 && vv3_appearance_head == 12 && vv3_appearance_skin.tone == 2,
                "Reset to original: the birth tone too");
        h_fresh();
        h_skin_there = 1;
        h_skin_put(h_record, 7, 2);
        h_open(0);
        vvfp_skin_window_open(&vv3_appearance_skin, 3, h_record);
        h_press(vv3_appearance_dialog, script, 2);
        h_check(h_unknown_said == 1 && vv3_appearance_skin.tone == 7,
                "original look not known: nothing changed, the tone neither");
    }
    {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, IDCANCEL };
        h_fresh();
        h_open(0);
        h_press(vv3_appearance_dialog, script, 2);
        h_check(h_end_result == 0, "Cancel ends with nothing to keep");
    }
    for (s = 0; s < 2; ++s) {
        for (c = 0; c < 5; ++c) {
            for (k = 0; k < 12; ++k) {
                UINT script[] = { (UINT)(VVFP_AX_HAIR_FIRST + c), IDOK };
                h_fresh();
                h_open(s);
                h_press(vv3_appearance_dialog, script, 2);
                /* vv3_appearance_sex 1 = female; the buckets are by sex. */
                h_check(h_in(s ? vv3_head_bucket_f[c] : vv3_head_bucket_m[c],
                             s ? vv3_head_bucket_f_count[c] : vv3_head_bucket_m_count[c], vv3_appearance_head),
                        "a hair colour gives a head of that colour group and the villager's sex");
            }
        }
    }
    for (k = 0; k < 20; ++k) {
        UINT script[] = { VVFP_AX_RANDOM_HEAD, VVFP_AX_RANDOM_BODY, VVFP_AX_RANDOM_MASK, IDOK };
        h_fresh();
        h_open(1);
        h_press(vv3_appearance_dialog, script, 4);
        h_check(vv3_appearance_head < VV3_HEAD_COUNT && vv3_appearance_body < VV3_BODY_COUNT
                && vv3_appearance_mask < VV3_MASK_COUNT, "the randoms stay in range");
    }
}

#elif HARNESS_GAME == 1
/* A New Home's per-villager buttons read the mask table in the game's own memory and cannot be driven here
   (tests/test_change_appearance_extras.py checks their source; in play they are UNCONFIRMED).  Change
   Appearance for All can: the game's own addresses are in h_backing, and
   the stand-in memory is zero -- no save manager and no captured slot, so the mask table fails closed
   (every mask reads "none" and none is written, nor any sidecar). */
static unsigned char *h_records, *h_ctx;

/* One man: head 3, body 4, mask none; his original head `original_head` (body 4, mask none: the body,
   mask and head look already match the originals). */
static void h_forall_village(int original_head) {
    unsigned char *rec;
    memset(h_records, 0, (size_t)VV_MASK_SLOTS * VV_RECORD_STRIDE);
    VV_MASK_MANAGER = h_records;
    rec = h_records;
    rec[VV_OCCUPIED_OFFSET] = 1;
    *(int *)(rec + VV_GENDER_OFFSET) = VV_GENDER_MALE;
    *(int *)(rec + VV_HEAD_OFFSET) = 3;
    *(int *)(rec + VV_CLOTHING_OFFSET) = 4;
    h_original_there = 1;
    h_original_record = rec;
    h_original_head = original_head;
    h_original_body = 4;
    h_original_mask = 0;
    forall_state.male_head = forall_state.male_body = forall_state.male_mask = FORALL_NO_CHANGE;
    forall_state.female_head = forall_state.female_body = forall_state.female_mask = FORALL_NO_CHANGE;
    forall_state.mask_override = forall_state.heads_override = forall_state.bodies_override = 0;
    forall_state.look[0] = forall_state.look[1] = VVFP_AX_LEAVE;
    forall_state.reset = 1;
    *(int *)(h_ctx + VV_TECH_POINTS_OFFSET) = 1000000;
}

static void h_game(void) {
    static const UINT ok[] = { IDOK };
    if (!h_game_memory(0x00480000u, 0x20000)) {
        h_check(0, "the game's addresses 0x480000..0x4A0000 for Change Appearance for All");
        return;
    }
    h_records = (unsigned char *)VirtualAlloc(NULL, (SIZE_T)VV_MASK_SLOTS * VV_RECORD_STRIDE,
                                              MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    h_ctx = (unsigned char *)VirtualAlloc(NULL, 0x10000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    /* Codex, PR #653: Reset to original (head 2) and the men's head 3 -- the look he has now.  Two writes,
       no change: nothing charged, nothing logged. */
    h_fresh();
    h_forall_village(2);
    forall_state.male_head = 3;
    h_script = ok;
    h_script_len = 1;
    h_check(ShowOriginsAppearanceForAll((int)(UINT_PTR)h_ctx) == 0
            && *(int *)(h_ctx + VV_TECH_POINTS_OFFSET) == 1000000,
            "For All: Reset to original plus an override back to the current look charges nothing");
    h_check(*(int *)(h_records + VV_HEAD_OFFSET) == 3 && h_log_lines == 0,
            "For All: the look is as it was, and no \"Appearance changed\" record");
    /* Reset to original alone, to a different original: one change, one charge, one record. */
    h_fresh();
    h_forall_village(2);
    h_script = ok;
    h_script_len = 1;
    h_check(ShowOriginsAppearanceForAll((int)(UINT_PTR)h_ctx) == 1
            && *(int *)(h_ctx + VV_TECH_POINTS_OFFSET) == 1000000 - VV_FORALL_COST,
            "For All: Reset to a different original is charged once");
    h_check(*(int *)(h_records + VV_HEAD_OFFSET) == 2 && h_log_lines == 1
            && strstr(h_log_last, "Old head: 3") != NULL && strstr(h_log_last, "New head: 2") != NULL,
            "For All: one \"Appearance changed\" record, old look to new");
    /* The owner, 2026-12-04: Reset to original also puts the skin tone back to the birth tone -- with the look,
       at the window's price; alone (the look already the original), free like any tone alone. */
    h_fresh();
    h_forall_village(2);
    h_skin_there = 1;
    h_skin_put(h_records, 7, 2);
    h_script = ok;
    h_script_len = 1;
    h_check(ShowOriginsAppearanceForAll((int)(UINT_PTR)h_ctx) == 1
            && *(int *)(h_ctx + VV_TECH_POINTS_OFFSET) == 1000000 - VV_FORALL_COST
            && *(int *)(h_records + VV_HEAD_OFFSET) == 2 && (h_skin_of(1, h_records) & 0xFF) == 2
            && h_skin_writes == 1, "For All: Reset to original, the look and the birth tone, charged once");
    h_fresh();
    h_forall_village(3);
    h_skin_there = 1;
    h_skin_put(h_records, 7, 2);
    h_script = ok;
    h_script_len = 1;
    h_check(ShowOriginsAppearanceForAll((int)(UINT_PTR)h_ctx) == 1
            && *(int *)(h_ctx + VV_TECH_POINTS_OFFSET) == 1000000 && (h_skin_of(1, h_records) & 0xFF) == 2,
            "For All: Reset to original changing only the tone is free, as any tone alone");
    h_fresh();
    h_forall_village(2);
    h_skin_there = 1;
    h_skin_put(h_records, 7, 0);
    h_script = ok;
    h_script_len = 1;
    (void)ShowOriginsAppearanceForAll((int)(UINT_PTR)h_ctx);
    h_check((h_skin_of(1, h_records) & 0xFF) == 7 && h_skin_writes == 0,
            "For All: no birth tone kept, the tone is left");
}

#else
/* The Tree of Life writes the live record from the dialog, and every button reads the mask table, which
   lives in the game's own memory (the mask manager, the side-table and its sidecar): its per-villager
   buttons cannot be driven here.  tests/test_change_appearance_extras.py checks their source; in play they
   are UNCONFIRMED. */
static void h_game(void) {
}
#endif

int main(void) {
    if (!harness_redirect_documents_process()) {
        printf("FAIL: Documents not redirected to a throwaway folder; not running\n");
        return 2;
    }
    setvbuf(stdout, NULL, _IONBF, 0);
#if HARNESS_GAME == 2
    h_record = (unsigned char *)VirtualAlloc(NULL, 0x10000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    h_other = (unsigned char *)VirtualAlloc(NULL, 0x10000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    h_player = (unsigned char *)VirtualAlloc(NULL, 0x40000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
#endif
    h_look_rows();
    h_skin_rows();
    h_game();
    printf("game %d: %d checks, %d failures\n", HARNESS_GAME, h_checks, h_failures);
    if (h_checks == 0) {
        return 2;
    }
    return h_failures == 0 ? 0 : 1;
}
