/* skin_tone.h -- what "VVFP Skin Tones.dll" (native/vvfp_skin_tones) offers the other companions: the
   Change Appearance windows (each game's Origins DLL), Parentage Export (a conception and a birth) and the
   Revive snapshot (native/shared/revive_snapshot.h).  The numbers and the rule are skin_tone_rules.h's.

   Every caller finds the DLL with GetModuleHandleA (VVFP Startup.dll loads it at game start when the Skin
   Tones row is ticked); without it every call here does nothing and says 0. */
#ifndef VVFP_SKIN_TONE_H
#define VVFP_SKIN_TONE_H

#include "../vvfp_skin_tones/skin_tone_rules.h"

/* The Change Appearance row (inside appearance_extras.h's 3500..3539): "Skin tone:", the list ("Game's
   own", then the ten tones light to dark) and "Reset to birth tone". */
#define VVFP_AX_SKIN_LABEL 3508
#define VVFP_AX_SKIN_LIST  3509
#define VVFP_AX_SKIN_RESET 3515
#define VVFP_SKIN_LABEL_TEXT "Skin tone:"
#define VVFP_SKIN_RESET_TEXT "Reset to birth tone"
#define VVFP_SKIN_TITLE "Skin tone"

#ifndef RC_INVOKED
typedef int (__stdcall *vvfp_skin_game_fn)(int game);
typedef int (__stdcall *vvfp_skin_get_fn)(int game, const void *record);
typedef int (__stdcall *vvfp_skin_set_fn)(int game, const void *record, int tone);
typedef int (__stdcall *vvfp_skin_conceived_fn)(int game, const void *mother, const void *father);
typedef int (__stdcall *vvfp_skin_born_fn)(int game, const void *child, const void *mother, const void *first,
                                           int last);

static HMODULE vvfp_skin_dll(void) {
    return GetModuleHandleA(VVFP_SKIN_TONES_DLL);
}

static FARPROC vvfp_skin_export(const char *name) {
    HMODULE dll = vvfp_skin_dll();
    return dll != NULL ? GetProcAddress(dll, name) : NULL;
}

/* A CONCEPTION (Parentage Export, where the conception is logged): the baby's tone rolled now by the head
   rule on the parents' tones and kept on `carrier` (the villager who carries; `father` the other parent,
   NULL when not known).  It also replaces whatever was kept on the carrier before -- a tone chosen for a
   held baby that vanished.  The tone rolled, or 0. */
static int vvfp_skin_conceived(int game, const void *carrier, const void *father) {
    vvfp_skin_conceived_fn f = (vvfp_skin_conceived_fn)(void *)vvfp_skin_export("VvfpSkinToneConceived");
    return f != NULL && carrier != NULL ? f(game, carrier, father) : 0;
}

/* The tone kept on `carrier` for the baby to come (0: none). */
static int vvfp_skin_pending(int game, const void *carrier) {
    vvfp_skin_get_fn f = (vvfp_skin_get_fn)(void *)vvfp_skin_export("VvfpSkinTonePending");
    return f != NULL && carrier != NULL ? f(game, carrier) : 0;
}

/* A BIRTH (Parentage Export, where the birth is logged): the newborn in `child` gets the tone kept on
   `carrier`, or copies `first` (a twin or triplet: the first baby of the same delivery).  The tone given,
   or 0. */
static int vvfp_skin_born(int game, const void *child, const void *carrier, const void *first, int last) {
    vvfp_skin_born_fn f = (vvfp_skin_born_fn)(void *)vvfp_skin_export("VvfpSkinToneBorn");
    return f != NULL && child != NULL ? f(game, child, carrier, first, last) : 0;
}

#ifdef VVFP_SKIN_TONE_LOGS
/* THE LOGS (the owner, 2026-12-03: "record skin tone in all logs"): the tone a log record names for the villager
   in `record` (VvfpSkinToneLogged): 1..COUNT, 15 (Default/Base Game), or 0 -- nothing to name: the row is off,
   the draws are not in, or no tone is kept for a live villager there.  Only a log writer defines
   VVFP_SKIN_TONE_LOGS before including this, so no other companion's build changes. */
static int vvfp_skin_logged(int game, const void *record) {
    vvfp_skin_get_fn f = (vvfp_skin_get_fn)(void *)vvfp_skin_export("VvfpSkinToneLogged");
    return f != NULL && record != NULL ? f(game, record) : 0;
}

/* The line "<indent>Skin tone: <name>\n" (the tone's name as the patcher's windows show it, "Default/Base Game"
   included) for the villager in `record`, into `out` (`size` bytes); "" when there is no tone to name. */
static const char *vvfp_skin_log_line(int game, const void *record, const char *indent, char *out, int size) {
    static const char *const names[VVFP_SKIN_TONE_COUNT] = VVFP_SKIN_TONE_NAMES;
    int tone = vvfp_skin_logged(game, record);
    const char *name = tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT ? names[tone - 1]
                       : tone == VVFP_SKIN_TONE_GAMES_OWN ? VVFP_SKIN_TONE_GAMES_OWN_NAME : NULL;
    if (out == NULL || size <= 0) {
        return "";
    }
    out[0] = '\0';
    if (name != NULL && lstrlenA(indent) + lstrlenA(name) + 13 < size) {
        lstrcpyA(out, indent);                  /* kernel32 only: Parentage Export links no user32 */
        lstrcatA(out, "Skin tone: ");
        lstrcatA(out, name);
        lstrcatA(out, "\n");
    }
    return out;
}

#include "../vvfp_skin_tones/skin_tone_twins.h"
/* The Birth record's twins line (the owner's rule that everything is logged; skin_tone_twins.h TWINS AND
   TRIPLETS):"<indent>Twins and triplets skin tone: <outcome>\n" -- the one outcome the delivery rolled, "Same
   tone", "Each inherits from the parents" or "Each random" -- for a second or third baby, and for the first baby
   when `litter` says the delivery was two or three; "" otherwise (VvfpSkinToneTwins). */
#define VVFP_SKIN_TWINS_LOG_LABEL "Twins and triplets skin tone: "
static const char *vvfp_skin_twins_line(int game, const void *record, int litter, const char *indent, char *out,
                                        int size) {
    static const char *const names[3] = VVFP_SKIN_TONE_TWINS_NAMES;
    vvfp_skin_get_fn f = (vvfp_skin_get_fn)(void *)vvfp_skin_export("VvfpSkinToneTwins");
    int noted = f != NULL && record != NULL ? f(game, record) : 0, outcome = noted & 0x0F;
    if (out == NULL || size <= 0) {
        return "";
    }
    out[0] = '\0';
    if (outcome < VVFP_SKIN_TONE_TWINS_SAME || outcome > VVFP_SKIN_TONE_TWINS_RANDOM
        || ((noted & 0x10) != 0 && litter != 2 && litter != 3)) {
        return out;
    }
    if (lstrlenA(indent) + lstrlenA(VVFP_SKIN_TWINS_LOG_LABEL) + lstrlenA(names[outcome - 1]) + 2 < size) {
        lstrcpyA(out, indent);
        lstrcatA(out, VVFP_SKIN_TWINS_LOG_LABEL);
        lstrcatA(out, names[outcome - 1]);
        lstrcatA(out, "\n");
    }
    return out;
}
#endif

/* ---- the Change Appearance windows ---------------------------------------------------------------------- */

typedef struct {
    vvfp_skin_get_fn get;        /* VvfpSkinToneOf: the kept tone (low byte: 0, 1..COUNT, 15) */
    vvfp_skin_set_fn set;        /* VvfpSkinToneSet: keep and log */
    vvfp_skin_get_fn birth;      /* VvfpSkinToneBirth */
} vvfp_skin_api;

/* 1 when the tone may be offered for `game`: the DLL is in the game and that game's draws follow the tone
   (VvfpSkinToneDrawn). */
static int vvfp_skin_find(int game, vvfp_skin_api *api) {
    vvfp_skin_game_fn drawn = (vvfp_skin_game_fn)(void *)vvfp_skin_export("VvfpSkinToneDrawn");
    api->get = NULL;
    api->set = NULL;
    api->birth = NULL;
    if (drawn == NULL || !drawn(game)) {
        return 0;
    }
    api->get = (vvfp_skin_get_fn)(void *)vvfp_skin_export("VvfpSkinToneOf");
    api->set = (vvfp_skin_set_fn)(void *)vvfp_skin_export("VvfpSkinToneSet");
    api->birth = (vvfp_skin_get_fn)(void *)vvfp_skin_export("VvfpSkinToneBirth");
    if (api->get == NULL || api->set == NULL || api->birth == NULL) {
        api->get = NULL;
        api->set = NULL;
        api->birth = NULL;
        return 0;
    }
    return 1;
}

/* The list's entries: the eleven tones of `game`'s scale, light to dark (skin_tone_rules.h THE SCALE: the
   game's own art, "Default/Base Game", first).  A tone of 0 (none kept yet) shows as
   Default/Base Game, which is how such a villager is drawn. */
static int vvfp_skin_entry_of(int game, int tone) {
    int rank = vvfp_skin_tone_rank(game, tone);
    return (rank != 0 ? rank : vvfp_skin_tone_base_rank(game)) - 1;
}

static int vvfp_skin_tone_of_entry(int game, int entry) {
    return vvfp_skin_tone_at(game, entry + 1);
}

/* A tone's name as the lists show it. */
static const char *vvfp_skin_tone_label(int tone) {
    static const char *const names[VVFP_SKIN_TONE_COUNT] = VVFP_SKIN_TONE_NAMES;
    return tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT ? names[tone - 1] : VVFP_SKIN_TONE_GAMES_OWN_NAME;
}

/* Fill `list` with `game`'s scale, light to dark. */
static void vvfp_skin_list_tones(HWND list, int game) {
    int k;
    for (k = 1; k <= VVFP_SKIN_TONE_SCALE; ++k) {
        SendMessageA(list, CB_ADDSTRING, 0, (LPARAM)vvfp_skin_tone_label(vvfp_skin_tone_at(game, k)));
    }
}

/* The preview's picture for a stock sheet `own` ("Images\\female_heads00.png" etc.) in `tone` -- the tone's
   copy "Images\\vvfp_skin_NN_<the rest>" when that file is there -- into `out` (MAX_PATH wide characters).
   0 (and `out` the stock name) for the game's own art or a copy that is not there. */
static int vvfp_skin_preview_path(WCHAR *out, const WCHAR *own, int tone) {
    const WCHAR *leaf = own, *p;
    int folder;
    for (p = own; *p; ++p) {
        if (*p == L'\\') {
            leaf = p + 1;
        }
    }
    lstrcpynW(out, own, MAX_PATH);
    if (tone < 1 || tone > VVFP_SKIN_TONE_COUNT) {
        return 0;
    }
    folder = (int)(leaf - own);
    if (folder + 13 + lstrlenW(leaf) >= MAX_PATH) {
        return 0;
    }
    wsprintfW(out + folder, L"vvfp_skin_%02d_%ls", tone, leaf);
    if (GetFileAttributesW(out) == INVALID_FILE_ATTRIBUTES) {
        lstrcpynW(out, own, MAX_PATH);
        return 0;
    }
    return 1;
}

typedef struct {
    vvfp_skin_api api;
    int offered;                 /* the row is shown */
    int tone;                    /* what the preview shows: 1..COUNT, or 15 the game's own */
    int was;                     /* what is kept now (0 none, 1..COUNT, 15) */
    int game;                    /* the list's scale */
} vvfp_skin_window;

/* As the window opens for villager `record` of `game`. */
static void vvfp_skin_window_open(vvfp_skin_window *w, int game, const void *record) {
    w->offered = record != NULL && vvfp_skin_find(game, &w->api);
    w->was = w->offered ? (w->api.get(game, record) & 0xFF) : 0;
    w->game = game;
    w->tone = vvfp_skin_tone_of_entry(game, vvfp_skin_entry_of(game, w->was));
}

/* The tone the preview draws with: 1..COUNT, or 0 for the game's own art. */
static int vvfp_skin_window_drawn(const vvfp_skin_window *w) {
    return w->offered && w->tone >= 1 && w->tone <= VVFP_SKIN_TONE_COUNT ? w->tone : 0;
}

/* WM_INITDIALOG (and after Undo changes): the row filled and shown, or hidden. */
static void vvfp_skin_window_show(HWND window, const vvfp_skin_window *w, int game, const void *record) {
    HWND list = GetDlgItem(window, VVFP_AX_SKIN_LIST);
    int show = w->offered ? SW_SHOW : SW_HIDE;
    ShowWindow(GetDlgItem(window, VVFP_AX_SKIN_LABEL), show);
    ShowWindow(GetDlgItem(window, VVFP_AX_SKIN_RESET), show);
    if (list == NULL) {
        return;
    }
    ShowWindow(list, show);
    if (SendMessageA(list, CB_GETCOUNT, 0, 0) == 0) {
        vvfp_skin_list_tones(list, game);
    }
    SendMessageA(list, CB_SETCURSEL, (WPARAM)vvfp_skin_entry_of(game, w->tone), 0);
    EnableWindow(GetDlgItem(window, VVFP_AX_SKIN_RESET),
                 w->offered && w->api.birth != NULL && w->api.birth(game, record) != 0);
}

/* WM_COMMAND for one of the row's controls: 1 when the preview must be drawn again (the tone changed). */
static int vvfp_skin_window_command(HWND window, vvfp_skin_window *w, int game, const void *record,
                                    unsigned int id, unsigned int code) {
    int tone;
    if (!w->offered) {
        return 0;
    }
    if (id == VVFP_AX_SKIN_LIST && code == CBN_SELCHANGE) {
        tone = vvfp_skin_tone_of_entry(game, (int)SendDlgItemMessageA(window, VVFP_AX_SKIN_LIST, CB_GETCURSEL, 0, 0));
    } else if (id == VVFP_AX_SKIN_RESET && code == BN_CLICKED) {
        tone = w->api.birth(game, record);
        if (tone == 0) {
            return 0;
        }
        SendDlgItemMessageA(window, VVFP_AX_SKIN_LIST, CB_SETCURSEL, (WPARAM)vvfp_skin_entry_of(game, tone), 0);
    } else {
        return 0;
    }
    if (tone == w->tone) {
        return 0;
    }
    w->tone = tone;
    return 1;
}

/* Reset to original (the owner, 2026-12-04: Reset to original also puts the skin tone back to the birth tone):
   the same tone as the row's own Reset to birth tone (VvfpSkinToneBirth).  Nothing when the row is not shown
   (the Skin Tones row is off) or no birth tone is kept.  OK keeps it like any choice of tone: the same price
   and the same "Appearance changed" record.  1 when the tone changed. */
static int vvfp_skin_window_reset(HWND window, vvfp_skin_window *w, int game, const void *record) {
    return vvfp_skin_window_command(window, w, game, record, VVFP_AX_SKIN_RESET, BN_CLICKED);
}

/* Undo changes: back to what is kept. */
static void vvfp_skin_window_undo(vvfp_skin_window *w) {
    w->tone = vvfp_skin_tone_of_entry(w->game, vvfp_skin_entry_of(w->game, w->was));
}

/* 1 when OK has a tone to keep. */
static int vvfp_skin_window_changed(const vvfp_skin_window *w) {
    return w->offered && w->tone != vvfp_skin_tone_of_entry(w->game, vvfp_skin_entry_of(w->game, w->was));
}

#ifndef VVFP_SKIN_MESSAGE_BOX
#define VVFP_SKIN_MESSAGE_BOX MessageBoxA
#endif

/* OK: keep the tone when it changed (VvfpSkinToneSet logs "Appearance changed" with "Old skin tone" and "New
   skin tone").  1 when kept (or nothing to keep); a failure is told and 0 returned. */
static int vvfp_skin_window_keep(HWND window, vvfp_skin_window *w, int game, const void *record) {
    if (!vvfp_skin_window_changed(w)) {
        return 1;
    }
    if (w->api.set(game, record, w->tone) == 1) {
        w->was = w->tone;
        return 1;
    }
    (void)VVFP_SKIN_MESSAGE_BOX(window, "The skin tone could not be kept: the patcher's file for this save could "
                                "not be written. Nothing was changed.", VVFP_SKIN_TITLE, MB_OK | MB_ICONWARNING);
    return 0;
}
#endif

/* ---- Change Appearance for All: one "Skin tone:" list for everyone --------------------------------------
   The same two ids as the per-villager row (the for-all windows use neither).  The list: Leave as is (the
   default), Random (any of the eleven, each villager rolled alone), Reset to birth tone (a villager with no
   birth tone kept is left as is), then the game's eleven tones light to dark (Default/Base Game among them).  Shown only when the tone is drawn.

   THE PRICE: each game's window names its own SKIN_TONE_FOR_ALL_FREE.  1 (the owner, 2026-11-28: "Skin tones
   and gender should be free"): a change of skin tone ALONE is free, like the per-villager row; 0: it would cost
   the window's normal price.  A change that also changes
   anything the window already charges for keeps the window's normal full price either way
   (vvfp_skin_all_charges). */
#define VVFP_SKIN_ALL_LEAVE      0
#define VVFP_SKIN_ALL_RANDOM     1
#define VVFP_SKIN_ALL_BIRTH      2
#define VVFP_SKIN_ALL_FIRST_TONE 3      /* the list entry of rank 1; rank k is entry 2 + k */
#define VVFP_SKIN_ALL_MAX        256
#define VVFP_SKIN_ALL_LEAVE_TEXT  "Leave as is"
#define VVFP_SKIN_ALL_RANDOM_TEXT "Random"
#define VVFP_SKIN_ALL_FAILED_TEXT "The skin tones could not be kept: the patcher's file for this save could not be " \
                                  "written. Nothing was changed and no tech points have been deducted."
#define VVFP_SKIN_ALL_FREE_TEXT   "Change Appearance for All applied to every villager. Only skin tones changed, " \
                                  "which is free: no tech points have been deducted."

#ifndef RC_INVOKED
typedef int (__stdcall *vvfp_skin_many_fn)(int game, const void *const *records, const int *tones, int count);

typedef struct {
    vvfp_skin_api api;
    vvfp_skin_many_fn set_many;  /* VvfpSkinToneSetMany: every tone in one write, each logged */
    int offered;                 /* the row is shown */
    int choice;                  /* the list's entry */
    const void *record[VVFP_SKIN_ALL_MAX];
    int tone[VVFP_SKIN_ALL_MAX];
    int was[VVFP_SKIN_ALL_MAX];
    int count;                   /* the planned changes */
    int game;                    /* the list's scale */
} vvfp_skin_all;

/* Before the window opens: Leave as is, nothing planned. */
static void vvfp_skin_all_open(vvfp_skin_all *s, int game) {
    s->offered = vvfp_skin_find(game, &s->api);
    s->set_many = s->offered ? (vvfp_skin_many_fn)(void *)vvfp_skin_export("VvfpSkinToneSetMany") : NULL;
    if (s->set_many == NULL) {
        s->offered = 0;
    }
    s->choice = VVFP_SKIN_ALL_LEAVE;
    s->count = 0;
    s->game = game;
}

/* WM_INITDIALOG and Undo changes: back to Leave as is; the row filled and shown, or hidden. */
static void vvfp_skin_all_start(HWND window, vvfp_skin_all *s) {
    HWND list = GetDlgItem(window, VVFP_AX_SKIN_LIST);
    int show = s->offered ? SW_SHOW : SW_HIDE;
    s->choice = VVFP_SKIN_ALL_LEAVE;
    ShowWindow(GetDlgItem(window, VVFP_AX_SKIN_LABEL), show);
    if (list == NULL) {
        return;
    }
    ShowWindow(list, show);
    if (SendMessageA(list, CB_GETCOUNT, 0, 0) == 0) {
        SendMessageA(list, CB_ADDSTRING, 0, (LPARAM)VVFP_SKIN_ALL_LEAVE_TEXT);
        SendMessageA(list, CB_ADDSTRING, 0, (LPARAM)VVFP_SKIN_ALL_RANDOM_TEXT);
        SendMessageA(list, CB_ADDSTRING, 0, (LPARAM)VVFP_SKIN_RESET_TEXT);
        vvfp_skin_list_tones(list, s->game);
    }
    SendMessageA(list, CB_SETCURSEL, (WPARAM)VVFP_SKIN_ALL_LEAVE, 0);
}

/* WM_COMMAND: 1 when it was the list (and `choice` says what it now is). */
static int vvfp_skin_all_command(HWND window, vvfp_skin_all *s, unsigned int id, unsigned int code) {
    int entry;
    if (id != VVFP_AX_SKIN_LIST) {
        return 0;
    }
    if (code == CBN_SELCHANGE && s->offered) {
        entry = (int)SendDlgItemMessageA(window, VVFP_AX_SKIN_LIST, CB_GETCURSEL, 0, 0);
        s->choice = entry >= 0 && entry < VVFP_SKIN_ALL_FIRST_TONE + VVFP_SKIN_TONE_SCALE ? entry : VVFP_SKIN_ALL_LEAVE;
    }
    return 1;
}

/* 1 when the list is on anything but Leave as is. */
static int vvfp_skin_all_chosen(const vvfp_skin_all *s) {
    return s->offered && s->choice != VVFP_SKIN_ALL_LEAVE;
}

/* xorshift32 over `rng` (never left 0): Random's roll, any of `game`'s eleven tones. */
static int vvfp_skin_all_roll(int game, unsigned int *rng) {
    unsigned int x = *rng != 0 ? *rng : 0x9E3779B9u;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *rng = x;
    return vvfp_skin_tone_at(game, 1 + (int)(x % (unsigned int)VVFP_SKIN_TONE_SCALE));
}

/* Plan a covered villager's tone (Random rolled here, so the plan is what is kept).  Only a change is kept;
   a villager with no tone kept yet counts as the game's own, which is how they are drawn. */
static void vvfp_skin_all_plan_add(vvfp_skin_all *s, int game, const void *record, unsigned int *rng) {
    int want, was;
    if (!vvfp_skin_all_chosen(s) || record == NULL || s->count >= VVFP_SKIN_ALL_MAX) {
        return;
    }
    if (s->choice == VVFP_SKIN_ALL_RANDOM) {
        want = vvfp_skin_all_roll(game, rng);
    } else if (s->choice == VVFP_SKIN_ALL_BIRTH) {
        want = s->api.birth(game, record);
        if (!vvfp_skin_tone_is(want)) {
            return;
        }
    } else {
        want = vvfp_skin_tone_at(game, s->choice - VVFP_SKIN_ALL_FIRST_TONE + 1);
    }
    was = vvfp_skin_tone_of_entry(game, vvfp_skin_entry_of(game, s->api.get(game, record) & 0xFF));
    if (was == want) {
        return;
    }
    s->record[s->count] = record;
    s->tone[s->count] = want;
    s->was[s->count] = was;
    ++s->count;
}

/* As vvfp_skin_all_plan_add, for a villager Reset to original reaches (`reset`: the window's Reset to original
   is set and this villager's original look is known -- the same villagers it puts back): with the list on Leave
   as is, the tone goes back to the birth tone, as the list's Reset to birth tone does (the owner, 2026-12-04).
   Any other choice of the list is applied over the reset, as every other choice is. */
static void vvfp_skin_all_plan_reset(vvfp_skin_all *s, int game, const void *record, unsigned int *rng, int reset) {
    int choice = s->choice;
    if (reset && s->offered && choice == VVFP_SKIN_ALL_LEAVE) {
        s->choice = VVFP_SKIN_ALL_BIRTH;
        vvfp_skin_all_plan_add(s, game, record, rng);
        s->choice = choice;
        return;
    }
    vvfp_skin_all_plan_add(s, game, record, rng);
}

/* Keep the planned tones in one write (VvfpSkinToneSetMany logs each "Appearance changed"): 1 when kept (or
   nothing to keep). */
static int vvfp_skin_all_commit(const vvfp_skin_all *s, int game) {
    if (s->count == 0) {
        return 1;
    }
    return s->set_many != NULL && s->set_many(game, s->record, s->tone, s->count) == 1;
}

/* Put the tones back after a later step of the same OK failed. */
static void vvfp_skin_all_undo(const vvfp_skin_all *s, int game) {
    if (s->count != 0 && s->set_many != NULL) {
        (void)s->set_many(game, s->record, s->was, s->count);
    }
}

/* 1 when the window takes its price: `others` (what it already charges for) changed anyone, or tones
   changed and a tone alone is not free (`free_alone`: the game's SKIN_TONE_FOR_ALL_FREE). */
static int vvfp_skin_all_charges(int others, const vvfp_skin_all *s, int free_alone) {
    return others > 0 || (!free_alone && s->count > 0);
}
#endif

#endif /* VVFP_SKIN_TONE_H */
