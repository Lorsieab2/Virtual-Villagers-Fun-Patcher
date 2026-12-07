#define VV_AGE_OFFSET 0x530
#define VV_SKILL_FARMING_OFFSET 0x7E4
#define VV_SKILL_BUILDING_OFFSET 0x7E8
#define VV_SKILL_RESEARCH_OFFSET 0x7EC
#define VV_SKILL_HEALING_OFFSET 0x7F0
#define VV_SKILL_PARENTING_OFFSET 0x7F4
#define VV_LIKES_OFFSET 0x5F0
#define VV_DISLIKES_OFFSET 0x6E8
#define VV_LIKE_SLOT_COUNT 62
#define VV_ALREADY_LIKES_TEXT "Already 62 likes."
/* VV2 tunes its Details portrait separately from VV1 and must pin BOTH axes
   before the include, or VV1 retuning its own defaults silently moves VV2's
   masks. Screen Y grows downward, so +3 seats them 3 px lower as requested;
   +4 is the horizontal registration VV2 was tuned to, which VV1's move to +1
   must not drag left. */
#define VV_DETAILS_MASK_Y_NUDGE_PX 3
#define VV_DETAILS_MASK_X_NUDGE_PX 4
#define VV_STORY_GAME 2   /* Story / Cheat Upgrades: this is The Lost Children */
/* Change Appearance for All's "Skin tone:" list (native/shared/skin_tone.h).  1: a change of skin tone ALONE
   is free, like the per-villager row (the owner, 2026-11-28: "Skin tones and gender should be free"; 0 would make it cost 450,000).  With anything
   else that changes, the window's full price either way. */
#define SKIN_TONE_FOR_ALL_FREE 1
#include "../vv1_origins_icons/vv1_origins_icons.c"
#include "../shared/vvfp_translate.h" /* the drawn labels in the player's language, by key */
#include "../shared/mask_follow.h" /* masks follow their villagers through a reload */
#include <shlobj.h>   /* SHGetFolderPathA for the sidecar path (link shell32) */
#include <wincrypt.h> /* exact SHA-256 identity for the legacy mask atlas (link advapi32) */

/* Exports come only from vv2_origins_icons.def, under the undecorated names the
   executable's stubs pass to GetProcAddress (plus ShowVV2AppearanceForAll at
   ordinal 100).  Nothing here is __declspec(dllexport): that would add a second,
   decorated "_Name@N" export that no stub, companion or test ever resolves.
   Vv2MaskSyncVillage is called only by Vv2MaskSweep, so it is not exported. */

/* Task9-style prompt action / result codes and forward declarations, hoisted so
   the ApplyVV2* reporters below can route through the shared result renderer
   defined later in this file. */
enum {
    VV2_ACT_TIME_WARP = 0, VV2_ACT_ISLAND = 1, VV2_ACT_BARREL = 2,
    VV2_ACT_TECH_DOUBLER = 3, VV2_ACT_FOOD_DOUBLER = 4, VV2_ACT_CURE = 5,
    VV2_ACT_RUNNING_ALL = 6, VV2_ACT_MASTERY_ALL = 7, VV2_ACT_AGE_ALL = 8,
    VV2_ACT_COLLECT_COMPLETE = 9, VV2_ACT_COLLECT_RESET = 10,
    VV2_ACT_DIVIDE_PARENTING = 11, VV2_ACT_DIVIDE_NO_PARENTING = 12,
    VV2_ACT_APPEARANCE_ALL = 13,
    VV2_ACT_DETAIL_YOUTH = 100, VV2_ACT_DETAIL_MASTERY = 101,
    VV2_ACT_DETAIL_RUNNING = 102, VV2_ACT_DETAIL_AGE18 = 103,
    VV2_ACT_DETAIL_APPEARANCE = 104
};
enum {
    VV2_RES_SUCCESS = 0, VV2_RES_NO_CHANGE = 1, VV2_RES_INSUFFICIENT = 2,
    VV2_RES_INVALID = 3, VV2_RES_NO_SLOT = 4, VV2_RES_REMOVED = 5,
    VV2_RES_PURCHASED = 6, VV2_RES_POP_FULL = 7, VV2_RES_DISLIKE_ONLY = 8
};
void __stdcall ShowVV2UpgradeResult(
    int action, int status, unsigned int amount_a, unsigned int amount_b,
    unsigned int amount_c, unsigned int amount_d
);

/* ---- Everything an Origins purchase changes is logged (the owner, 2026-12-06: "everything is important and
   must be logged for everything in all vv and vf games"), as A New Home's (vv1_origins_icons.c vv1_log_*).

   The villagers: vv_change_log_begin when the player has confirmed a row that changes them (ConfirmVV2Upgrade,
   before any of the executable's writes), and vv_change_log_end with the row's name once its result says it ran
   (ShowVV2UpgradeResult for the Details rows, ShowVV2CureResult, and the companion's own ApplyVV2* rows); the
   Parentage Export writes the Age, Skills, Likes and dislikes, Health and Job records itself.  The village: one
   "Village changed" record per Island Event, Barrel of Babies, doubler bought or removed, and Complete / Reset
   All Collections.  Time Warp and each step of Choose Time Skip Amount: one "Time warp" record.

   The confirmed row is remembered until its own result arrives: a result for any other row, or a row whose
   purchase ended without a result (not enough tech points, the Barrel already on its way), never ends it, and
   the next confirmation replaces it.  Without the Parentage Export every call does nothing. */
#include "../shared/village_change_log.h"
#define VV2_LOG_GAME 2
#define VV2_LOG_WORLD (*(unsigned char *volatile *)(UINT_PTR)0x004997BCu)   /* the village object */
#define VV2_LOG_TECH 0x2EADC             /* tech points (the Tech menu's own afford checks) */
#define VV2_LOG_DOUBLERS 0x2EAE8         /* bit 0 Tech Point Doubler, bit 1 Food Point Doubler */
#define VV2_LOG_COLLECTIBLES 0x2E720     /* the 48 collectible found-flags (ApplyVV2Collections) */

static int vv2_log_action = -1;          /* the confirmed action awaiting its result; -1 none */
static int vv2_log_tech_before;          /* tech points when it was confirmed */
static int vv2_log_flag_before;          /* the doubler's flag when it was confirmed */

/* The rows' names as the player sees them (English); NULL for a row that logs elsewhere or not here (Time
   Warp: its own box; Change Appearance and Change Appearance for All: their own records). */
static const char *vv2_log_name(int action) {
    switch (action) {
    case VV2_ACT_ISLAND: return "Island Event";
    case VV2_ACT_BARREL: return "Barrel of Babies";
    case VV2_ACT_TECH_DOUBLER: return "Tech Point Doubler";
    case VV2_ACT_FOOD_DOUBLER: return "Food Point Doubler";
    case VV2_ACT_CURE: return "Full Heal / Cure All";
    case VV2_ACT_RUNNING_ALL: return "Grant Running to All Villagers";
    case VV2_ACT_MASTERY_ALL: return "Grant Full Mastery to All Villagers";
    case VV2_ACT_AGE_ALL: return "All Villagers are Exactly 18";
    case VV2_ACT_COLLECT_COMPLETE: return "Complete All Collections";
    case VV2_ACT_COLLECT_RESET: return "Reset All Collections";
    case VV2_ACT_DIVIDE_PARENTING: return "Equal Division of Labor (Includes Parenting)";
    case VV2_ACT_DIVIDE_NO_PARENTING: return "Equal Division of Labor (No Parenting)";
    case VV2_ACT_DETAIL_YOUTH: return "Grant Youth";
    case VV2_ACT_DETAIL_MASTERY: return "Grant Full Mastery";
    case VV2_ACT_DETAIL_RUNNING: return "Grant Running";
    case VV2_ACT_DETAIL_AGE18: return "Set Age to 18";
    default: return NULL;
    }
}

static int vv2_log_doubler(int action) {
    unsigned char *world = VV2_LOG_WORLD;
    return world != NULL
        && (*(int *)(world + VV2_LOG_DOUBLERS) & (action == VV2_ACT_TECH_DOUBLER ? 1 : 2)) != 0;
}

/* The player pressed OK on `action`: nothing has changed yet. */
static void vv2_log_confirmed(int action) {
    unsigned char *world = VV2_LOG_WORLD;
    vv2_log_action = -1;
    if (vv2_log_name(action) == NULL) {
        return;
    }
    vv2_log_action = action;
    vv2_log_tech_before = world != NULL ? *(int *)(world + VV2_LOG_TECH) : 0;
    vv2_log_flag_before = 0;
    if ((action >= VV2_ACT_ISLAND && action <= VV2_ACT_FOOD_DOUBLER)
        || action == VV2_ACT_COLLECT_COMPLETE || action == VV2_ACT_COLLECT_RESET) {
        if (action == VV2_ACT_TECH_DOUBLER || action == VV2_ACT_FOOD_DOUBLER) {
            vv2_log_flag_before = vv2_log_doubler(action);
        }
        return;                          /* the village's own rows: no villager changes */
    }
    vv_change_log_begin(VV2_LOG_GAME);
}

/* 1 when `action` is the confirmed action awaiting its result; it is forgotten either way. */
static int vv2_log_take(int action) {
    int match = vv2_log_action >= 0 && vv2_log_action == action;
    if (match) {
        vv2_log_action = -1;
    }
    return match;
}

/* The confirmed action's result: it ran, so what it changed in the villagers is written. */
static void vv2_log_villagers_changed(int action) {
    if (vv2_log_take(action)) {
        vv_change_log_end(VV2_LOG_GAME, vv2_log_name(action));
    }
}

/* One "Village changed" record: `what` (lines), the tech points `tech_before` -> `tech_after` when they
   differ, the row. */
static void vv2_log_village(int action, const char *what, int tech_before, int tech_after) {
    char lines[384];
    char line[128];
    lstrcpyA(lines, what);
    if (tech_after != tech_before) {
        wsprintfA(line, "  Tech points: %d -> %d\n", tech_before, tech_after);
        lstrcatA(lines, line);
    }
    wsprintfA(line, "  Changed by: %s\n", vv2_log_name(action));
    lstrcatA(lines, line);
    vv_change_log_village(VV2_LOG_GAME, VV_KIND_VILLAGE, lines);
}

/* Island Event, Barrel of Babies or a doubler bought ("<row> completed."): the executable has charged. */
static void vv2_log_village_bought(int action) {
    char what[128];
    unsigned char *world = VV2_LOG_WORLD;
    if (!vv2_log_take(action)) {
        return;
    }
    if (action == VV2_ACT_ISLAND || action == VV2_ACT_BARREL) {
        wsprintfA(what, "  %s: on its way\n", vv2_log_name(action));
    } else {
        wsprintfA(what, "  %s: %s -> %s\n", vv2_log_name(action), vv2_log_flag_before ? "on" : "off",
                  vv2_log_doubler(action) ? "on" : "off");
    }
    vv2_log_village(action, what, vv2_log_tech_before,
                    world != NULL ? *(int *)(world + VV2_LOG_TECH) : vv2_log_tech_before);
}

/* A doubler removed ("<row> was removed."): the Tech menu cleared its flag (it is only reached for an owned
   doubler, with no confirmation and no charge). */
static void vv2_log_village_removed(int action) {
    char what[128];
    wsprintfA(what, "  %s: on -> off\n", vv2_log_name(action));
    vv2_log_village(action, what, 0, 0);
}

/* How many of the 48 collectibles are found. */
static int vv2_log_collectibles(const unsigned char *player) {
    int i, found = 0;
    for (i = 0; i < 48; ++i) {
        found += player[VV2_LOG_COLLECTIBLES + i] != 0;
    }
    return found;
}

/* Complete / Reset All Collections changed the village (ApplyVV2Collections, about to return 1).  The Tech
   menu charges the row's 1,000,000 (0 while Story / Cheat Upgrades makes the upgrades free) only after this
   returns, so the tech points after are the ones it is about to charge to. */
static void vv2_log_collections(int action, const unsigned char *player, int found_before, unsigned int goals) {
    char what[160];
    char line[96];
    int tech;
    if (!vv2_log_take(action)) {
        return;
    }
    wsprintfA(what, "  Collectibles found: %d -> %d\n", found_before, vv2_log_collectibles(player));
    if (goals > 0) {
        wsprintfA(line, "  Collection goals triggered: %u\n", goals);
        lstrcatA(what, line);
    }
    tech = *(const int *)(player + VV2_LOG_TECH);
    vv2_log_village(action, what, tech, tech - vvfp_story_price(VV2_LOG_GAME, 1000000));
}

/* ---------- VV2 self-contained upgrade menus + Change Appearance ----------
   VV2 uses its own dialog resources (211 tech, 212 villager, 213 Change
   Appearance) and its own dialog procs/exports so nothing here touches the
   shared VV1 dialogs, symbols, or resource IDs. The shared enums (ID_BUY_FIRST,
   ID_CHECK_FIRST, STATE_*) come from the included base source. */

#define IDD_VV2_TECH       211
#define IDD_VV2_VILLAGER   212
#define IDD_VV2_APPEARANCE 213

/* VV2 tech screen now carries 14 rows (two-column layout): the 9 shared Origins
   upgrades, Complete all Collections (1009), Reset all Collections (1010), the
   two Equal Division of Labor rows (1011 Includes Parenting, 1012 No Parenting),
   and Change Appearance for All (1013).  The shared ID_BUY_LAST (1008) only
   bounds the VV1 dialogs, so the VV2 proc uses its own upper bound instead of
   editing the shared enum. */
#define VV2_TECH_ROW_COUNT 14
#define ID_VV2_BUY_LAST    1013
#define ID_VV2_CLEAR_PREFS 1014   /* 1014 Clear All Skill Preferences, 1015 / 1016 Check Highest Skill: companion-only rows */

/* The game can run fullscreen as a topmost SDL window at a resolution smaller
   than the desktop.  Our modal dialogs use DS_CENTER so Windows centers them on
   the display; this additionally lifts them above the fullscreen surface and to
   the foreground so they are visible and clickable in fullscreen.  Called from
   each dialog's WM_INITDIALOG. */
static void vv2_surface_dialog(HWND window) {
    SetWindowPos(
        window, HWND_TOPMOST, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
    );
    SetForegroundWindow(window);
}

/* The game is SDL2-based; in exclusive fullscreen SDL minimizes the window when
   it loses focus to our modal dialog, dropping the player to the desktop.  Turn
   off SDL's minimize-on-focus-loss so the game stays fullscreen behind the
   dialog.  SDL2.dll is already loaded by the game and re-reads the hint on
   focus loss, so setting it before we show a dialog is enough.  Call this
   BEFORE creating any dialog / message box. */
static void vv2_prep_fullscreen(void) {
    HMODULE sdl = GetModuleHandleA("SDL2.dll");
    if (sdl != NULL) {
        typedef int(__cdecl * set_hint_t)(const char *, const char *);
        set_hint_t set_hint = (set_hint_t)GetProcAddress(sdl, "SDL_SetHint");
        if (set_hint != NULL) {
            set_hint("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0");
        }
    }
}

/* VV2 upgrade dialog: every row stays visible and buyable. The game re-checks
   the selected villager / village state at click time and no-ops with a
   message (no charge) when there is nothing to do, so no row is hidden or
   disabled. The checkmark glyph is informational: it marks an already-
   satisfied row. */
/* Story / Cheat Upgrades, The Lost Children only: the Pick Gong of Wonder
   Outcome button, above the Pick Island Event button, while the row is
   active.  It calls "VVFP Story Upgrades.dll"'s VvfpStoryPickGongOutcome
   (already loaded by vvfp_story_bridge, by full path); an older story
   companion without that export gets no button.  Not an island event, so
   not under the Island Event row's lock. */
#define VV2_STORY_GONG_ID 4092

typedef int (__stdcall *vv2_story_gong_fn)(int game, HWND owner);

static vv2_story_gong_fn vv2_story_gong(void) {
    HMODULE module;
    if (!vvfp_story_offered(2)) {
        return NULL;
    }
    module = GetModuleHandleA(VVFP_STORY_DLL);
    return module != NULL ? (vv2_story_gong_fn)GetProcAddress(module, "VvfpStoryPickGongOutcome") : NULL;
}

static void vv2_story_add_gong_button(HWND dialog) {
    HWND pick = GetDlgItem(dialog, VVFP_STORY_PICK_ID);
    RECT rc;
    RECT unit = { 0, 0, 4, 4 };
    int height;
    char label[96];
    if (pick == NULL || vv2_story_gong() == NULL || GetDlgItem(dialog, VV2_STORY_GONG_ID) != NULL) {
        return;
    }
    vvfp_story_label(2, "Pick Gong of Wonder Outcome", label, sizeof label);
    GetWindowRect(pick, &rc);
    MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
    MapDialogRect(dialog, &unit);
    height = rc.bottom - rc.top;
    /* Above whichever story button is highest in Pick Island Event's column. */
    {
        HWND custom = GetDlgItem(dialog, VVFP_STORY_CUSTOM_ID);
        RECT cr;
        if (custom != NULL) {
            GetWindowRect(custom, &cr);
            MapWindowPoints(NULL, dialog, (POINT *)&cr, 2);
            if (cr.left == rc.left && cr.top < rc.top) {
                rc.top = cr.top;
            }
        }
    }
    vvfp_story_button(dialog, label, VV2_STORY_GONG_ID,
                      rc.left, rc.top - height - unit.bottom, rc.right - rc.left, height);
}

static int vv2_story_gong_clicked(HWND dialog) {
    vv2_story_gong_fn fn = vv2_story_gong();
    return fn != NULL && fn(2, dialog) == 1;
}

static INT_PTR CALLBACK vv2_upgrade_dialog(
    HWND window,
    UINT message,
    WPARAM wparam,
    LPARAM lparam
) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &vk_handled)) {
        return vk_handled;
    }
    if (message == WM_INITDIALOG) {
        int villager_menu = (lparam & STATE_VILLAGER) != 0;
        int village_wide_buy = (lparam & STATE_VILLAGE_WIDE_BUY) != 0;
        int row_count = villager_menu ? 5 : VV2_TECH_ROW_COUNT;
        int row;
        int blocked;
        /* Hide EVERY badge the dialog can carry, not just the first nine.
           The tech menu runs to 14 rows (6 base + 3 village-wide grants +
           Complete/Reset Collections + two Equal Division rows + Change
           Appearance for All).  The resource creates those badges VISIBLE, so
           stopping at 9 left rows 9-13 showing a green checkmark permanently,
           whatever the player owned.  The show loop below re-shows only the
           rows whose owned bit is set, and the exe sets only bits 3 and 4 --
           the Tech and Food Point Doublers -- so those two rows are the only
           ones that can ever display a checkmark, and only while owned in the
           current save.  GetDlgItem returns NULL for a row this game does not
           declare and ShowWindow(NULL, ...) is a harmless no-op. */
        for (row = 0; row < ROW_STATE_MAX; ++row) {
            block_reasons[row] = BLOCK_NONE;
        }
        for (row = 0; row < 14; ++row) {
            ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_HIDE);
        }
        for (row = 0; row < row_count; ++row) {
            int satisfied = (lparam & (1 << row)) != 0;
            /* Only the two Doublers may ever show a green check, and only
               while they are owned in the current save. */
            if (satisfied && !villager_menu && (row == 3 || row == 4)) {
                ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_SHOW);
            }
            blocked = row_block_reason(villager_menu, row, (long)lparam);
            if (blocked != BLOCK_NONE) {
                /* Enabled on purpose: a disabled button swallows the click,
                   leaving nothing to explain the refusal with. See
                   block_reason_text() in vv1_origins_icons.c, which this
                   file includes. */
                block_reasons[row] = blocked;
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Why not?");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
                continue;
            }
            if (!villager_menu && satisfied && !(village_wide_buy && row >= 6)) {
                /* Owned Tech/Food Doubler: offer the removal toggle. */
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Remove");
            } else {
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Buy");
            }
            EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
        }
        /* Story / Cheat Upgrades: every price reads 0, and the Tech menu
           gains Pick Island Event. */
        vvfp_story_relabel(2, window);
        if (!villager_menu) {
            vvfp_story_add_pick_button(2, window);
            vv2_story_add_gong_button(window);
            /* Revive Buried/Disappeared Villagers: last, its place found among every story button. */
            vvfp_story_add_revive_button(2, window);
        }
        vv2_surface_dialog(window);
        return TRUE;
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        if (command == VV2_STORY_GONG_ID) {
            /* Pick Gong of Wonder Outcome: not an island event, no lock. */
            if (vv2_story_gong_clicked(window)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command == VVFP_STORY_REVIVE_ID) {
            /* Revive Buried/Disappeared Villagers: not an island event, no lock. */
            if (vvfp_story_revive_clicked(2, window)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command == VVFP_STORY_PICK_ID || command == VVFP_STORY_CUSTOM_ID
            || command == VVFP_STORY_TIME_SKIP_ID) {
            /* Pick Island Event and Custom Island Event share the Island
               Event row's lock (Choose Time Skip Amount ignores it). */
            if (vvfp_story_pick_clicked(
                    2, window, (int)command,
                    block_reasons[PENDING_ROW_ISLAND] != BLOCK_NONE
                        ? block_reason_text(block_reasons[PENDING_ROW_ISLAND], PENDING_ROW_ISLAND)
                        : NULL)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (vv_prefs_kind_of(command, ID_VV2_CLEAR_PREFS) >= 0) {
            /* Clear All Skill Preferences / Check Highest Skill: the whole
               purchase happens in the companion (vv_prefs_purchase); the menu
               stays open. */
            vv_prefs_purchase(window, vv_prefs_kind_of(command, ID_VV2_CLEAR_PREFS));
            return TRUE;
        }
        if (command >= ID_BUY_FIRST && command <= ID_VV2_BUY_LAST) {
            int clicked = (int)(command - ID_BUY_FIRST);
            if (clicked >= 0 && clicked < ROW_STATE_MAX
                && block_reasons[clicked] != BLOCK_NONE) {
                MessageBoxA(window,
                            block_reason_text(block_reasons[clicked], clicked),
                            "Not right now",
                            MB_OK | MB_ICONINFORMATION);
                return TRUE;
            }
            EndDialog(window, (INT_PTR)(command - ID_BUY_FIRST));
            return TRUE;
        }
        if (command == IDCANCEL) {
            EndDialog(window, -1);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, -1);
        return TRUE;
    }
    return FALSE;
}

int __stdcall ShowVV2UpgradeMenuState(
    int villager_menu,
    int dialog_state
) {
    int resource = villager_menu ? IDD_VV2_VILLAGER : IDD_VV2_TECH;
    vvfp_story_bridge(2);   /* before any price is shown or charged */
    vvfp_cause_bridge(2);  /* cause of death companion: once, fail-open */
    vv2_prep_fullscreen();
    if (villager_menu) {
        dialog_state |= STATE_VILLAGER;
    }
    return (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(resource),
        GetForegroundWindow(),
        vv2_upgrade_dialog,
        dialog_state
    );
}

/* Full Heal / Cure All result message. sick = villagers whose sickness was
   cleared; health = villagers restored to full health. When both are zero the
   caller charged nothing. */
void __stdcall ShowVV2CureResult(int sick, int health) {
    char message[256];
    if (sick == 0 && health == 0) {
        vv2_log_take(VV2_ACT_CURE);      /* nothing changed: nothing to end */
        MessageBoxA(
            GetForegroundWindow(),
            "Everyone is at full health already. No villagers are sick. "
            "No tech points have been deducted.",
            "Origins Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return;
    }
    vv2_log_villagers_changed(VV2_ACT_CURE);   /* healed and cured (the Tech menu's cure, already run) */
    wsprintfA(
        message,
        "Cured sickness from %d %s.\r\n\r\n"
        "Restored %d %s to full health.",
        sick, vv_villagers_word(sick), health, vv_villagers_word(health)
    );
    MessageBoxA(
        GetForegroundWindow(), message, "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
}

/* ---- Village-wide Grant Running / Grant Full Mastery, with counted reports.
   `base` is the certified record array (sub_44F4E0 result): 256 records, stride
   0xE48C, record 0 at base+0.  Field offsets match the whole-village helper:
   +0x30 active byte, +0x52C health, +0x558 special flag, +0x5F0 likes[62],
   +0x6E8 dislikes[62], +0x7E4 the five skills.  A slot holds -1 when empty and
   a positive preference id otherwise; running is id 38. ---- */
#define VV2_RECORD_STRIDE   0xE48C
#define VV2_RECORD_COUNT    256
#define VV2_ACTIVE_OFFSET   0x30
#define VV2_HEALTH_OFFSET   0x52C
#define VV2_SPECIAL_OFFSET  0x558
#define VV2_LIKES_OFFSET    0x5F0
#define VV2_DISLIKES_OFFSET 0x6E8
#define VV2_PREF_SLOTS      62
#define VV2_RUNNING_PREF    38
#define VV2_LIKE_CAP        3
#define VV2_SKILL0_OFFSET   0x7E4

/* vv_migrate_legacy_sidecar comes from vv1_origins_icons.c, which this
   translation unit includes wholesale. */

static int vv2_record_eligible(const unsigned char *record) {
    if (record[VV2_ACTIVE_OFFSET] == 0) {
        return 0;
    }
    if (*(const int *)(record + VV2_HEALTH_OFFSET) <= 0) {
        return 0;
    }
    if (record[VV2_SPECIAL_OFFSET] != 0) {
        return 0;
    }
    return 1;
}

/* Clear Running from a villager's Dislike slots; returns 1 if any were cleared.
   Called for every eligible villager: even one whose Likes are full (so Running
   can't be added) has their Running dislike removed, and is then reported under
   BOTH "removed a Running dislike" and "skipped: already have 3 likes" so the
   player sees exactly what happened. */
static int vv2_remove_running_dislikes(int *dislikes) {
    int j, removed = 0;
    for (j = 0; j < VV2_PREF_SLOTS; ++j) {
        if (dislikes[j] == VV2_RUNNING_PREF) {
            dislikes[j] = -1;
            removed = 1;
        }
    }
    return removed;
}

int __stdcall ApplyVV2RunningToAll(unsigned char *base) {
    int already_like = 0, full_likes = 0, granted = 0, removed_dislike = 0;
    int i, j;
    unsigned char *record = base;
    if (base == 0) {
        return 0;
    }
    for (i = 0; i < VV2_RECORD_COUNT; ++i, record += VV2_RECORD_STRIDE) {
        int *likes, *dislikes;
        int has_running = 0, occupied = 0, free_slot = -1;
        if (!vv2_record_eligible(record)) {
            continue;
        }
        dislikes = (int *)(record + VV2_DISLIKES_OFFSET);
        likes = (int *)(record + VV2_LIKES_OFFSET);
        for (j = 0; j < VV2_PREF_SLOTS; ++j) {
            int value = likes[j];
            if (value == VV2_RUNNING_PREF) {
                has_running = 1;
            } else if (value == -1) {
                if (free_slot < 0) {
                    free_slot = j;
                }
            } else if (value > 0) {
                ++occupied;
            }
        }
        /* Always clear a Running dislike, even when the Like can't be added, and
           count it -- a full-Likes villager with a Running dislike is reported
           under both "removed a dislike" and "skipped: already have 3 likes". */
        if (vv2_remove_running_dislikes(dislikes)) {
            ++removed_dislike;
        }
        if (has_running) {
            ++already_like;
        } else if (occupied >= VV2_LIKE_CAP || free_slot < 0) {
            ++full_likes;
        } else {
            likes[free_slot] = VV2_RUNNING_PREF;
            ++granted;
        }
    }
    if (granted == 0 && removed_dislike == 0) {
        ShowVV2UpgradeResult(VV2_ACT_RUNNING_ALL, VV2_RES_NO_CHANGE, 0, 0, 0, 0);
        return 0;
    }
    vv2_log_villagers_changed(VV2_ACT_RUNNING_ALL);
    ShowVV2UpgradeResult(
        VV2_ACT_RUNNING_ALL, VV2_RES_SUCCESS,
        (unsigned int)granted, (unsigned int)removed_dislike,
        (unsigned int)already_like, (unsigned int)full_likes
    );
    return 1;
}

int __stdcall ApplyVV2MasteryToAll(unsigned char *base) {
    int granted = 0, already_mastered = 0;
    int i;
    unsigned char *record = base;
    if (base == 0) {
        return 0;
    }
    for (i = 0; i < VV2_RECORD_COUNT; ++i, record += VV2_RECORD_STRIDE) {
        int *skills;
        if (!vv2_record_eligible(record)) {
            continue;
        }
        skills = (int *)(record + VV2_SKILL0_OFFSET);
        if (skills[0] == 100 && skills[1] == 100 && skills[2] == 100 &&
            skills[3] == 100 && skills[4] == 100) {
            ++already_mastered;
        } else {
            skills[0] = 100;
            skills[1] = 100;
            skills[2] = 100;
            skills[3] = 100;
            skills[4] = 100;
            ++granted;
        }
    }
    if (granted == 0) {
        ShowVV2UpgradeResult(VV2_ACT_MASTERY_ALL, VV2_RES_NO_CHANGE, 0, 0, 0, 0);
        return 0;
    }
    vv2_log_villagers_changed(VV2_ACT_MASTERY_ALL);
    ShowVV2UpgradeResult(
        VV2_ACT_MASTERY_ALL, VV2_RES_SUCCESS,
        (unsigned int)granted, (unsigned int)already_mastered, 0, 0
    );
    return 1;
}

/* Set every eligible villager's age (+0x530) to exactly 360 (18 years)
   regardless of current age.  The age is MOVED, not just written: the lived
   age (+0x534, the life loop's cursor -- 0x43BA92 steps every villager whose
   +0x534 is behind +0x530 one unit at a time until none is, all in one
   update, job turns included) and a running conception mark (+0x540, the
   lived age at the conception; the birth is due 40 units later) move by the
   same delta, as the stock age change does (VV1 0x419543-0x4195BE).  Written
   alone, as until v1.35.97, a child made 18 lived every missing year at once
   (New Believers live, 2026-11-20: four to seven conceptions and births each
   at shown age 360) and an elder stopped living until the age caught up.
   Returns 1 if any villager changed (so the Tech menu charges), 0 if all were
   already 18. */
int __stdcall ApplyVV2AgeToAll(unsigned char *base) {
    int changed = 0, already = 0;
    int i;
    unsigned char *record = base;
    if (base == 0) {
        return 0;
    }
    for (i = 0; i < VV2_RECORD_COUNT; ++i, record += VV2_RECORD_STRIDE) {
        int *age;
        if (!vv2_record_eligible(record)) {
            continue;
        }
        age = (int *)(record + 0x530);
        if (*age != 360) {
            int delta = 360 - *age;
            *age = 360;
            *(int *)(record + 0x534) += delta;
            if (*(int *)(record + 0x540) != 0) {
                *(int *)(record + 0x540) += delta;
            }
            ++changed;
        } else {
            ++already;
        }
    }
    if (changed == 0) {
        ShowVV2UpgradeResult(VV2_ACT_AGE_ALL, VV2_RES_NO_CHANGE, 0, 0, 0, 0);
        return 0;
    }
    vv2_log_villagers_changed(VV2_ACT_AGE_ALL);
    ShowVV2UpgradeResult(VV2_ACT_AGE_ALL, VV2_RES_SUCCESS,
                         (unsigned int)changed, (unsigned int)already, 0, 0);
    return 1;
}

/* ---- Complete (mode 9) / Reset (mode 10) all Collections.  `player` is the
   Tech menu's game object: 48 collectible found-flags at +0x2E720, and the
   per-group goal "pending" bytes at +0x20F..+0x213.  Complete fills the flags
   and enqueues the four group goals plus the master goal through the stock goal
   queue (sub_4257A0, __thiscall on the player object) exactly the way the stock
   deposit handler does; Reset clears the flags and re-arms those pending bytes
   so a later real completion can fire them again. ---- */
/* sub_4257A0 is __thiscall (player in ECX, message id + flag on the stack,
   callee-cleaned).  Call it from C via __fastcall with an ignored EDX slot: the
   player lands in ECX, the ignored value in EDX, and message id + flag spill to
   the stack exactly where the thiscall expects them. */
typedef int(__fastcall *vv2_fire_goal_t)(
    void *player, int edx_ignored, int message_id, int flag
);

int __stdcall ApplyVV2Collections(
    unsigned char *player,
    int mode
) {
    static const int goal_pending[5] = {0x20F, 0x210, 0x211, 0x212, 0x213};
    static const int goal_message[5] = {0x1DE, 0x1DF, 0x1E0, 0x1E1, 0x1E2};
    unsigned char want = (mode == 9) ? 1 : 0;
    int action = (mode == 9) ? VV2_ACT_COLLECT_COMPLETE : VV2_ACT_COLLECT_RESET;
    unsigned int goals = 0;
    int changed = 0;
    int found_before;
    int i;
    if (player == 0) {
        return 0;
    }
    found_before = vv2_log_collectibles(player);
    for (i = 0; i < 48; ++i) {
        if (player[0x2E720 + i] != want) {
            player[0x2E720 + i] = want;
            changed = 1;
        }
    }
    if (mode == 9) {
        vv2_fire_goal_t fire = (vv2_fire_goal_t)(UINT_PTR)0x004257A0;
        for (i = 0; i < 5; ++i) {
            if (player[goal_pending[i]] != 0) {
                player[goal_pending[i]] = 0;
                fire(player, 0, goal_message[i], 1);
                ++goals;
                changed = 1;
            }
        }
    } else {
        for (i = 0; i < 5; ++i) {
            if (player[goal_pending[i]] != 1) {
                player[goal_pending[i]] = 1;
                changed = 1;
            }
        }
    }
    /* Nothing to do (already fully found, or already fully cleared): report it
       and charge nothing, matching the other village-wide rows. */
    if (!changed) {
        ShowVV2UpgradeResult(action, VV2_RES_NO_CHANGE, 0, 0, 0, 0);
        return 0;
    }
    vv2_log_collections(action, player, found_before, goals);
    ShowVV2UpgradeResult(action, VV2_RES_SUCCESS, goals, 0, 0, 0);
    return 1;
}

/* ---- Equal Division of Labor -------------------------------------------------
   Split every eligible villager's job-preference checkmark evenly across the
   professions.  Record fields: sex at +0x538 (1 = male, otherwise female), job
   preference at +0x7F8, five int skills at +0x7E4..+0x7F4.

   The preference codes are the stock game's own, read from its five-job
   chooser 0x449C60 (`mov eax,[edi+0x7F8]; dec eax; jmp [eax*4+0x449E60]`) and
   its Details-screen switch 0x429BA1, both of which turn the code into the
   skill it rates:
       1 -> +0x7EC Farming      2 -> +0x7E4 Parenting   3 -> +0x7F0 Healing
       4 -> +0x7F4 Research     5 -> +0x7E8 Building    (0 = none)
   (skill names: docs/villager-record-reference.md; 2 is the Parenting
   category the stock birth gate at 0x449E29 tests; Work First's VV2 Building
   5 / Healing 3).  Until v1.35.70 this wrote 1..5 as if they were Farming,
   Building, Research, Healing, Breeding, so its "Building" seat really
   selected Parenting and "(No Parenting)" never chose Building at all.

   Seats per profession: each sex is dealt round-robin in the order Farming,
   Building, Research, Healing[, Breeding], and the female cycle continues from
   where the male cycle ends (female seats start at the male total) so that
   when both counts leave a remainder they don't stack onto the same
   professions -- the overall per-profession total then differs by at most
   one.  `parenting` picks 5 professions (Farmer..Breeding) or 4 (no Breeding).
   Who sits in which seat follows the villagers' skill progress
   (native/shared/equal_division.h): most-progressed job first, random for
   ties and anyone left.  The preference is overwritten unconditionally, so
   the count is simply how many villagers were eligible.  VV2 has no Golden
   Child, so nothing is excluded.  Eligibility here is deliberately EVERYONE
   alive -- children of any age, nursing mothers, and adults -- so it uses only
   the active + positive-health checks, not the special-state filter the other
   village-wide rows apply.  The per-profession, per-sex breakdown does not fit
   ShowVV2UpgradeResult's four counts, so this composes and shows its own
   result. ---- */
#define VV2_SEX_OFFSET        0x538
#define VV2_PREFERENCE_OFFSET 0x7F8

/* Seat order Farming, Building, Research, Healing, Breeding: the code written
   to +0x7F8 and the skill read for each seat. */
static const int vv2_ed_code[5] = { 1, 5, 4, 3, 2 };
static const int vv2_ed_skill[5] = { 0x7EC, 0x7E8, 0x7F4, 0x7F0, 0x7E4 };

int __stdcall ApplyVV2EqualDivision(
    unsigned char *base,
    int parenting
) {
    static const char *const profession_name[5] = {
        "Farming", "Building", "Research", "Healing", "Breeding"
    };
    static unsigned char *who[VVED_MAX_VILLAGERS];
    static int group[VVED_MAX_VILLAGERS];
    static float skill[VVED_MAX_VILLAGERS * VVED_MAX_SEATS];
    static int seat_of[VVED_MAX_VILLAGERS];
    int quota[2 * VVED_MAX_SEATS];
    int professions = parenting ? 5 : 4;
    int male_total = 0, female_total = 0;
    int male_count[5] = {0, 0, 0, 0, 0};
    int female_count[5] = {0, 0, 0, 0, 0};
    int total = 0;
    int i, p;
    int repaired = 0;
    unsigned int rng;
    char message[512];
    char line[128];
    unsigned char *record = base;
    if (base == 0) {
        return 0;
    }
    for (i = 0; i < VV2_RECORD_COUNT; ++i, record += VV2_RECORD_STRIDE) {
        if (record[VV2_ACTIVE_OFFSET] == 0) {
            continue;
        }
        if (*(int *)(record + VV2_HEALTH_OFFSET) <= 0) {
            continue;
        }
        if (total >= VVED_MAX_VILLAGERS) {
            break;
        }
        who[total] = record;
        /* Out-of-range skills are reset before they are ranked
           (native/shared/skill_repair.h). */
        repaired += vv_repair_int_skills(record, 0x7E4, 5);
        group[total] = *(int *)(record + VV2_SEX_OFFSET) == 1 ? 0 : 1;
        if (group[total] == 0) {
            ++male_total;
        } else {
            ++female_total;
        }
        for (p = 0; p < VVED_MAX_SEATS; ++p) {
            skill[total * VVED_MAX_SEATS + p] = p < professions
                ? (float)*(int *)(record + vv2_ed_skill[p]) : 0.0f;
        }
        ++total;
    }
    /* Same seat counts as the round-robin always produced. */
    vved_cycle_quota(male_total, professions, 0, quota);
    vved_cycle_quota(female_total, professions, male_total % professions,
                     quota + VVED_MAX_SEATS);
    rng = GetTickCount() ^ (unsigned int)(UINT_PTR)base ^ 0x5EED0002u;
    vved_assign(total, professions, group, skill, quota, seat_of, &rng);
    for (i = 0; i < total; ++i) {
        int seat = seat_of[i];
        if (seat < 0) {
            continue;
        }
        if (group[i] == 0) {
            ++male_count[seat];
        } else {
            ++female_count[seat];
        }
        *(int *)(who[i] + VV2_PREFERENCE_OFFSET) = vv2_ed_code[seat];
    }
    if (total == 0) {
        vv2_log_take(parenting ? VV2_ACT_DIVIDE_PARENTING : VV2_ACT_DIVIDE_NO_PARENTING);
        MessageBoxA(
            GetForegroundWindow(),
            "No villagers were eligible. No tech points have been deducted.",
            "Origins Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return 0;
    }
    /* The seats by skill (and any skill resets) have been written. */
    vv2_log_villagers_changed(parenting ? VV2_ACT_DIVIDE_PARENTING : VV2_ACT_DIVIDE_NO_PARENTING);
    wsprintfA(message, "Set %u %s Job Preferences.", (unsigned int)total,
              vv_villagers_possessive((int)total));
    for (p = 0; p < professions; ++p) {
        wsprintfA(line, "\r\n\r\n%s: %u %s (%u Male, %u Female).",
                  profession_name[p],
                  (unsigned int)(male_count[p] + female_count[p]),
                  vv_villagers_word_uc(male_count[p] + female_count[p]),
                  (unsigned int)male_count[p], (unsigned int)female_count[p]);
        lstrcatA(message, line);
    }
    vv_append_skill_repairs(message, repaired);
    MessageBoxA(
        GetForegroundWindow(), message, "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 1;
}

/* ---- VV5 Task9-style purchase prompts for every VV2 upgrade -----------------
   Confirm: an OK/Cancel box stating the action and its cost (with counts for
   Full Heal / Cure All), ending "Press OK to confirm, or Cancel." Result:
   status-based, counted where meaningful, else "<Action> completed." Every
   no-change / guard outcome ends "No tech points have been deducted." "Villager"
   and the named upgrades are capitalized, and counts use correct singular /
   plural. All wording lives here (the exe payload string cave is full).

   action codes: tech rows 0..10, detail rows 100..104. ---- */
static const char *vv2_action_name(int action) {
    switch (action) {
    case VV2_ACT_TIME_WARP: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s0", "Time Warp", 0);
    case VV2_ACT_ISLAND: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s1", "Island Event", 0);
    case VV2_ACT_BARREL: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s2", "Barrel of Babies", 0);
    case VV2_ACT_TECH_DOUBLER: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s3", "Tech Point Doubler", 0);
    case VV2_ACT_FOOD_DOUBLER: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s4", "Food Point Doubler", 0);
    case VV2_ACT_CURE: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s19", "Full Heal / Cure All", 0);
    case VV2_ACT_RUNNING_ALL: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s5", "Grant Running to All Villagers", 0);
    case VV2_ACT_MASTERY_ALL: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s6", "Grant Full Mastery to All Villagers", 0);
    case VV2_ACT_AGE_ALL: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s7", "All Villagers are Exactly 18", 0);
    case VV2_ACT_COLLECT_COMPLETE: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s8", "Complete All Collections", 0);
    case VV2_ACT_COLLECT_RESET: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s9", "Reset All Collections", 0);
    case VV2_ACT_DIVIDE_PARENTING:
        return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s10", "Equal Division of Labor (Includes Parenting)", 0);
    case VV2_ACT_DIVIDE_NO_PARENTING:
        return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s11", "Equal Division of Labor (No Parenting)", 0);
    case VV2_ACT_APPEARANCE_ALL: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s12", "Change Appearance for All", 0);
    case VV2_ACT_DETAIL_YOUTH: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s13", "Grant Youth", 0);
    case VV2_ACT_DETAIL_MASTERY: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s14", "Grant Full Mastery", 0);
    case VV2_ACT_DETAIL_RUNNING: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s15", "Grant Running", 0);
    case VV2_ACT_DETAIL_AGE18: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s16", "Set Age to 18", 0);
    case VV2_ACT_DETAIL_APPEARANCE: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s17", "Change Appearance", 0);
    default: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_action_name.s18", "Origins upgrade", 0);
    }
}

static const char *vv2_villager_word(unsigned int count) {
    return count == 1 ? "Villager" : "Villagers";
}

static const char *vv2_result_title(int action) {
    return action >= 100 ? "Villager Upgrades" : "Origins Upgrades";
}

static const char *const vv2_tech_action_costs[] = {
    "50,000", "30,000", "75,000", "500,000", "500,000", "30,000",
    "1,000,000", "1,000,000", "1,000,000", "1,000,000", "1,000,000",
    "1,000,000", "1,000,000", "450,000"
};

static const char *const vv2_detail_action_costs[] = {
    "50,000", "100,000", "40,000", "50,000", "5,000"
};

static const char *vv2_action_cost(int action) {
    if (action >= 0 && action <= VV2_ACT_APPEARANCE_ALL) {
        return vvfp_story_price_text(2, vv2_tech_action_costs[action]);
    }
    if (action >= VV2_ACT_DETAIL_YOUTH && action <= VV2_ACT_DETAIL_APPEARANCE) {
        return vvfp_story_price_text(2, vv2_detail_action_costs[action - VV2_ACT_DETAIL_YOUTH]);
    }
    return "0";
}

/* Task9-style purchase confirmation: an OK/Cancel box naming the action and its
   cost.  Returns 1 on OK, 0 on Cancel.  The payload passes only the action id;
   the price table above mirrors the payload's tech_costs / detail_costs. */
int __stdcall ConfirmVV2Upgrade(int action) {
    char message[1100];
    wsprintfA(
        message,
        vvfp_tr("vvfp.origins/vv2_origins_icons.ConfirmVV2Upgrade.s0",
                "Do you want to buy %s for %s tech points?\r\nPress OK to confirm, or Cancel.%s", 400),
        vv2_action_name(action), vv2_action_cost(action),
        (action == VV2_ACT_BARREL) ? vvfp_tr("vvfp.origins/vv1_origins_icons.BARREL_CAPACITY_NOTE", BARREL_CAPACITY_NOTE, 500) : ""
    );
    if (MessageBoxA(
            GetForegroundWindow(), message, vv2_result_title(action),
            MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND
        ) != IDOK) {
        vv2_log_action = -1;             /* cancelled: nothing awaits a result */
        return 0;
    }
    /* Before any of the executable's writes for this row: the villagers as
       they are, and the tech points and doubler for the village's rows. */
    vv2_log_confirmed(action);
    return 1;
}

void __stdcall ShowVV2UpgradeResult(
    int action,
    int status,
    unsigned int amount_a,
    unsigned int amount_b,
    unsigned int amount_c,
    unsigned int amount_d
) {
    char message[512];
    char line[160];
    const char *name = vv2_action_name(action);

    /* What the row changed is logged (vv2_log_confirmed): a Details row that
       ran -- a Running dislike cleared for free included -- and the Tech
       screen's village rows bought, or a doubler removed.  The companion's own
       rows (Running / Full Mastery / Age to All, Collections) have ended
       theirs before they show this. */
    if (action >= VV2_ACT_DETAIL_YOUTH && action <= VV2_ACT_DETAIL_AGE18) {
        if (status == VV2_RES_SUCCESS
            || (action == VV2_ACT_DETAIL_RUNNING && status == VV2_RES_DISLIKE_ONLY)) {
            vv2_log_villagers_changed(action);
        }
    } else if (status == VV2_RES_SUCCESS && action >= VV2_ACT_ISLAND && action <= VV2_ACT_FOOD_DOUBLER) {
        vv2_log_village_bought(action);
    } else if (status == VV2_RES_REMOVED
               && (action == VV2_ACT_TECH_DOUBLER || action == VV2_ACT_FOOD_DOUBLER)) {
        vv2_log_village_removed(action);
    }
    /* Any other result for the confirmed row (nothing to change, refused)
       ends it: a later result never ends it. */
    vv2_log_take(action);

    if (status == VV2_RES_SUCCESS) {
        switch (action) {
        case VV2_ACT_CURE:
            wsprintfA(
                message,
                "Cleared sickness from %u %s and restored full health to %u %s.",
                amount_a, vv2_villager_word(amount_a),
                amount_b, vv2_villager_word(amount_b)
            );
            break;
        case VV2_ACT_RUNNING_ALL:
            /* a=granted, b=removed dislike, c=already like, d=at 3-like cap */
            wsprintfA(message, "Granted Running to %u %s.",
                      amount_a, vv2_villager_word(amount_a));
            wsprintfA(line, "\r\n\r\nRemoved a Running dislike from %u %s.",
                      amount_b, vv2_villager_word(amount_b));
            lstrcatA(message, line);
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already like Running.",
                      amount_c, vv2_villager_word(amount_c));
            lstrcatA(message, line);
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already have 3 likes.",
                      amount_d, vv2_villager_word(amount_d));
            lstrcatA(message, line);
            break;
        case VV2_ACT_MASTERY_ALL:
            /* a=granted, b=already mastered */
            wsprintfA(message, "Granted Full Mastery to %u %s.",
                      amount_a, vv2_villager_word(amount_a));
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already fully mastered.",
                      amount_b, vv2_villager_word(amount_b));
            lstrcatA(message, line);
            break;
        case VV2_ACT_AGE_ALL:
            /* a=set to 18, b=already 18 */
            wsprintfA(message, "Set %u %s to Age 18.",
                      amount_a, vv2_villager_word(amount_a));
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already exactly 18.",
                      amount_b, vv2_villager_word(amount_b));
            lstrcatA(message, line);
            break;
        case VV2_ACT_COLLECT_COMPLETE:
            wsprintfA(
                message,
                "Marked all 48 collectibles as found and triggered %u "
                "collection goal%s.",
                amount_a, amount_a == 1 ? "" : "s"
            );
            break;
        case VV2_ACT_COLLECT_RESET:
            lstrcpyA(message, "Cleared all 48 collectibles.");
            break;
        default:
            wsprintfA(message, "%s completed.", name);
            break;
        }
    } else if (status == VV2_RES_NO_CHANGE) {
        switch (action) {
        case VV2_ACT_CURE:
            lstrcpyA(message,
                     "Everyone is at full health already. No villagers are sick. "
                     "No tech points have been deducted.");
            break;
        case VV2_ACT_RUNNING_ALL:
            lstrcpyA(message,
                     "Everyone already likes running, or has full Likes slots. "
                     "No tech points have been deducted.");
            break;
        case VV2_ACT_MASTERY_ALL:
            lstrcpyA(message,
                     "Everyone has already mastered their skills. No tech "
                     "points have been deducted.");
            break;
        case VV2_ACT_AGE_ALL:
            lstrcpyA(message,
                     "Everyone is already exactly 18. No tech points have been "
                     "deducted.");
            break;
        case VV2_ACT_DETAIL_YOUTH:
            lstrcpyA(message,
                     "This villager is already full of youth. No tech points "
                     "have been deducted.");
            break;
        case VV2_ACT_DETAIL_MASTERY:
            lstrcpyA(message,
                     "This villager is already fully mastered. No tech points "
                     "have been deducted.");
            break;
        case VV2_ACT_DETAIL_RUNNING:
            lstrcpyA(message,
                     "This villager already likes Running. No tech points have "
                     "been deducted.");
            break;
        case VV2_ACT_DETAIL_AGE18:
            lstrcpyA(message,
                     "No changes were needed. No tech points have been "
                     "deducted.");
            break;
        case VV2_ACT_DETAIL_APPEARANCE:
            lstrcpyA(message,
                     "The appearance is unchanged. No tech points have been "
                     "deducted.");
            break;
        case VV2_ACT_COLLECT_COMPLETE:
            lstrcpyA(message,
                     "All collectibles are already found. No tech points have "
                     "been deducted.");
            break;
        case VV2_ACT_COLLECT_RESET:
            lstrcpyA(message,
                     "The collections are already cleared. No tech points have "
                     "been deducted.");
            break;
        default:
            wsprintfA(message,
                      "%s is already complete. No tech points have been "
                      "deducted.", name);
            break;
        }
    } else if (status == VV2_RES_INSUFFICIENT) {
        lstrcpyA(message, "Not enough tech points.");
    } else if (status == VV2_RES_INVALID) {
        lstrcpyA(message,
                 "No valid living villager is selected. No tech points have "
                 "been deducted.");
    } else if (status == VV2_RES_NO_SLOT) {
        lstrcpyA(message,
                 "This villager already has full Likes slots. Running can not "
                 "be added.");
    } else if (status == VV2_RES_REMOVED) {
        wsprintfA(message, "%s was removed. No refund was issued.", name);
    } else if (status == VV2_RES_PURCHASED) {
        wsprintfA(message, "%s was purchased.", name);
    } else if (status == VV2_RES_POP_FULL) {
        lstrcpyA(message,
                 "Village population is close to its maximum. The Barrel of "
                 "Babies needs room for 3 children. No tech points have been "
                 "deducted.");
    } else if (status == VV2_RES_DISLIKE_ONLY) {
        lstrcpyA(message,
                 "This villager's Likes are full, so Running could not be "
                 "added, but its Running dislike was removed. No tech points "
                 "have been deducted.");
    } else {
        lstrcpyA(message, "The action stopped without a verified charge.");
    }

    MessageBoxA(
        GetForegroundWindow(), message, vv2_result_title(action),
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
}

/* ---- Barrel of Babies capacity gate ----------------------------------------
   The Barrel event drops in 3 children, so before we cue it (and before any
   tech points are deducted) confirm the village can actually hold 3 more.  We
   ask the game the same question its own birth code asks: sub_425860 returns
   the current population demand (living villagers plus pending / nursing
   babies), and the cap is whatever the population predicate at 0x44B310
   enforces for the build the player is running.

   That cap is dynamic: the Fun Patcher offers three population modes, and each
   edits 0x44B310 itself, so we read those edits live rather than assume the
   stock formula:
     - Stock / No Population Increase: base 90 plus a 0-25 collection bonus
       (each of the four 12-item collections adds 5; all four counts as 25).
       Both mode sites keep their stock 0x83 opcode.
     - Collection Progression detours the base add at 0x44B3AD (stock opcode
       0x83 -> 0xEB), raising the base from 90 to 231 while keeping the bonus.
     - Immediate Fixed rewrites the collection-bonus compare at 0x44B378 (stock
       opcode 0x83 -> 0xBF) so the bonus is discarded and the maximum is a flat
       256 at every collection state.
   The mode sites and their patched opcodes come straight from the population
   variants in data/builds.json; test_vv2_barrel_gate_matches_population_modes
   keeps this in sync.  If fewer than 3 slots remain, show the "close to
   maximum" notice and return 0 so the payload skips the charge and the cue;
   otherwise return 1.  `pool` is the Tech-menu game object (EDI): it carries
   both the +0x305A4 record-pool chain sub_425860 walks and the +0x2E720
   collectible flags sub_426120 reads. */
typedef int(__fastcall *vv2_pop_demand_t)(void *pool, int edx_ignored);
typedef char(__fastcall *vv2_collection_done_t)(
    void *pool, int edx_ignored, int start
);

static int vv2_population_cap(vv2_collection_done_t collection_done,
                              void *pool) {
    const unsigned char *fixed_site = (const unsigned char *)(UINT_PTR)0x0044B378;
    const unsigned char *base_site = (const unsigned char *)(UINT_PTR)0x0044B3AD;
    int bonus;
    if (fixed_site[0] == 0xBF) {
        /* Immediate Fixed: collection bonus overwritten with a constant, so the
           maximum is a flat 256 regardless of collections. */
        return 256;
    }
    /* Stock and Collection Progression both keep the 0-25 collection bonus. */
    bonus = 0;
    if (collection_done(pool, 0, 0x00)) {
        bonus += 5;
    }
    if (collection_done(pool, 0, 0x0C)) {
        bonus += 5;
    }
    if (collection_done(pool, 0, 0x18)) {
        bonus += 5;
    }
    if (collection_done(pool, 0, 0x24)) {
        bonus += 5;
    }
    if (bonus == 20) {
        bonus = 25;
    }
    /* Stock base is 90 (add edi,0x5a); Collection Progression's detour raises
       it to 231. */
    return (base_site[0] == 0xEB ? 231 : 90) + bonus;
}

/* ------------------------------------------------------------------ *
 *  Time Warp                                                          *
 * ------------------------------------------------------------------ *
 *
 * Same mechanism, same numbers as VV1 -- the aging code is identical in all
 * five games, only the addresses differ.
 *
 * How the engine ages a villager (stock, read off this exact build):
 *
 *   [0x004950F0] is a time_t epoch.  sub_403200 returns "real seconds since
 *   that epoch".  Each villager keeps the slice it has not yet converted at
 *   +0x524 and the elapsed value it last saw at +0x528.  Its tick adds the
 *   difference into +0x524 and then, at 0x0043B86A, CLAMPS it:
 *
 *       > 86400                                   -> forced to 86400
 *       > 23800 slow / 31000 normal / 38200 fast  -> forced to 31000
 *
 *   before converting with  units += (pending / 60) / speed_code  into the
 *   age at +0x530, where 20 units is one villager year.
 *
 * That clamp is why simply moving the epoch cannot work.  The advance the
 * targets need -- 36000 s at slow, 43200 s at normal and fast -- is over the
 * threshold at every speed, so all three collapse to 31000 and yield
 * 2.55 / 4.3 / 8.6 years instead of 3 / 6 / 12.  Pushing a LARGER number in
 * makes the warp smaller, which is exactly the reported bug.
 *
 * So the advance is applied in two halves:
 *
 *   1. the epoch moves by the true delta, so every other time-based system
 *      (research, events, growth) sees a real jump of the right size; and
 *   2. each living villager is credited the exact age units directly, and has
 *      its "last seen" marker moved by the same delta so its own tick does
 *      not process -- and clamp -- the same jump a second time.
 *
 * The result is exact at every speed and does not depend on the clamp.
 */
#define VV2_TW_SPEED_OFFSET      0x2EB08  /* game speed; 999 while paused        */
#define VV2_TW_SPEED_PAUSED      999
#define VV2_TW_TECH_POINTS_OFFSET 0x2EADC /* the payload's own afford check      */
#define VV2_TW_RECORD_POOL_OFFSET 0x305A4 /* villager record pool, off the ctx   */
#define VV2_TW_TIME_EPOCH_VA     0x004950F0u
#define VV2_TW_LAST_SEEN_OFFSET  0x528    /* elapsed value this record last saw  */
#define VV2_TW_UNITS_PER_YEAR    20       /* confirmed at 0x0043B915             */
/* Pinned rather than reusing VV_AGE_OFFSET, which this file defines for the
   included VV1 sources: every Time Warp constant is game-scoped so neither
   game's block can be silently retargeted by the other's build. */
#define VV2_AGE_OFFSET           0x530

/* Speed codes are the engine's own divisors.  A year is 20 * 60 * code
   seconds: 2 hours at normal and 1 at fast exactly, and 3h20m at slow -- slow
   is NOT the 4 hours it is often quoted as, which is why the years are
   targeted directly here instead of derived from an hours-per-year figure. */
#define VV2_TW_SPEED_SLOW        10
#define VV2_TW_SPEED_NORMAL      6
#define VV2_TW_SPEED_FAST        3

static int vv2_time_warp_years(int speed) {
    switch (speed) {
    case VV2_TW_SPEED_SLOW:   return 3;
    case VV2_TW_SPEED_NORMAL: return 6;
    case VV2_TW_SPEED_FAST:   return 12;
    default:              return 0;   /* paused, or a code we do not know */
    }
}

static const char *vv2_speed_name(int speed) {
    switch (speed) {
    case VV2_TW_SPEED_SLOW:   return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_speed_name.s0", "slow", 0);
    case VV2_TW_SPEED_NORMAL: return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_speed_name.s1", "normal", 0);
    case VV2_TW_SPEED_FAST:   return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_speed_name.s2", "fast", 0);
    default:              return vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_speed_name.s3", "unknown", 0);
    }
}

/* The speed's English name for the "Time warp" record (vv2_speed_name above is the player's language). */
static const char *vv2_log_speed(int speed) {
    switch (speed) {
    case VV2_TW_SPEED_SLOW:   return "slow";
    case VV2_TW_SPEED_NORMAL: return "normal";
    case VV2_TW_SPEED_FAST:   return "fast";
    default:                  return "unknown";
    }
}

/* The moment the game's world clock is read at, in the game's own time() count: seconds since
   1970-01-01 UTC (the C library's time(), which this system time is). */
static int vv2_log_now(void) {
    FILETIME ft;
    ULARGE_INTEGER t;
    GetSystemTimeAsFileTime(&ft);
    t.LowPart = ft.dwLowDateTime;
    t.HighPart = ft.dwHighDateTime;
    return (int)((t.QuadPart - 116444736000000000ULL) / 10000000ULL);
}

/* The world clock in seconds, as the game computes it: its clock routine sub_403200 calls time() (0x403206)
   and returns difftime(now, [0x004950F0]) (0x40323D -> 0x46877E, a plain subtraction) truncated to an int
   (0x403245 -> 0x468248) -- `now` less the epoch the Time Warp moves.  Read at one `now` before and after
   the move, so the two differ by exactly what the warp moved the epoch. */
static int vv2_log_world_clock(int now) {
    return now - *(int *)(UINT_PTR)VV2_TW_TIME_EPOCH_VA;
}

/* One "Time warp" record: `years` at `speed`, the world clock `before` -> `after` seconds. */
static void vv2_log_time_warp(int years, int speed, int before, int after, const char *changed_by) {
    char lines[256];
    wsprintfA(lines, "  Time: %d years (%s speed)\n  World clock: %d -> %d (seconds)\n  Changed by: %s\n",
              years, vv2_log_speed(speed), before, after, changed_by);
    vv_change_log_village(VV2_LOG_GAME, VV_KIND_TIME_WARP, lines);
}

/* Applies the warp.  Returns the number of villagers whose age was credited,
   which is 0 when the record pool is not up yet or the village holds nobody to
   age -- the caller treats that as "nothing happened" and does not charge. */
static int vv2_time_warp_apply(unsigned char *base, int speed, int years) {
    int units = years * VV2_TW_UNITS_PER_YEAR;
    int delta = units * 60 * speed;   /* the real seconds those units cost */
    int i, credited = 0;
    unsigned char *record;

    if (base == 0) {
        return 0;
    }
    /* Count BEFORE touching anything.  A village with no one to age must not
       move the world clock: the caller reads a zero return as "nothing
       happened" and charges nothing, so advancing global time here would give
       the jump away for free. */
    record = base;
    for (i = 0; i < VV2_RECORD_COUNT; ++i, record += VV2_RECORD_STRIDE) {
        if (record[VV2_ACTIVE_OFFSET] != 0) {
            ++credited;
        }
    }
    if (credited == 0) {
        return 0;
    }

    /* Half one: the world clock.  Moving the epoch backwards is how the game
       itself expresses "more time has passed"; sub_403200 subtracts it. */
    *(int *)(UINT_PTR)VV2_TW_TIME_EPOCH_VA -= delta;

    /* Half two: exact ages, past the clamp. */
    record = base;
    for (i = 0; i < VV2_RECORD_COUNT; ++i, record += VV2_RECORD_STRIDE) {
        if (record[VV2_ACTIVE_OFFSET] == 0) {
            continue;
        }
        /* The marker moves for EVERY occupied record, including the ones the
           age credit skips (dead, or engine-special).  It is what stops that
           villager's own tick from putting this jump through the clamp -- so
           leaving a skipped record's marker alone would not hold its age, it
           would advance it by the clamped 2.55 / 4.3 / 8.6 years instead of
           by nothing.  VV2 has no Golden Child, so the eligibility rule below
           is the same active/living/non-special one every other VV2
           village-wide upgrade uses. */
        *(int *)(record + VV2_TW_LAST_SEEN_OFFSET) += delta;
        if (!vv2_record_eligible(record)) {
            continue;
        }
        *(int *)(record + VV2_AGE_OFFSET) += units;
    }
    return credited;
}

/* Tech-menu row 0.  Owns its own confirmation, afford check, charge and
   result, because what it advances and what it says both depend on the game
   speed at the moment of purchase and the shared ConfirmVV2Upgrade box cannot
   vary its wording.

   Return value, which the caller branches on:
     0  the player pressed Cancel -- nothing was said and nothing was done, so
        the Tech menu reopens, exactly as Cancel does on every other row;
     1  applied and charged;
     2  refused, with the reason already shown -- the menu closes afterwards,
        which is what every other refusal in this menu does. */
#define VV2_TW_CANCELLED 0
#define VV2_TW_APPLIED   1
#define VV2_TW_REFUSED   2
int __stdcall ShowVV2TimeWarp(int gamectx_ptr, int cost) {
    unsigned char *ctx = (unsigned char *)(UINT_PTR)(unsigned int)gamectx_ptr;
    const char *title = vv2_result_title(VV2_ACT_TIME_WARP);
    char message[1100];
    HWND owner = GetForegroundWindow();
    unsigned char *base;
    int *tech;
    int speed, years;
    int now, clock_before;

    if (ctx == 0) {
        return VV2_TW_REFUSED;
    }
    speed = *(int *)(ctx + VV2_TW_SPEED_OFFSET);
    years = vv2_time_warp_years(speed);
    if (years <= 0) {
        /* Paused advances nothing at all, so it must refuse BEFORE any
           charge rather than bill for a no-op. */
        MessageBoxA(
            owner,
            speed >= VV2_TW_SPEED_PAUSED
                ? "Time Warp is unavailable while the game is paused."
                : "Time Warp could not read the game speed. No tech points "
                  "have been deducted.",
            title,
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return VV2_TW_REFUSED;
    }
    wsprintfA(
        message,
                vvfp_tr("vvfp.origins/vv2_origins_icons.ShowVV2TimeWarp.s2",
                "Do you want to buy Time Warp for %s tech points?\r\nOn %s game speed, this will advance %d villager years.\r\nPress OK to confirm, or Cancel.", 700),
        vv2_action_cost(VV2_ACT_TIME_WARP),
        vv2_speed_name(speed),
        years
    );
    if (MessageBoxA(
            owner, message, title,
            MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND
        ) != IDOK) {
        return VV2_TW_CANCELLED;
    }
    tech = (int *)(ctx + VV2_TW_TECH_POINTS_OFFSET);
    if (*tech < cost) {
        MessageBoxA(
            owner, "Not enough tech points.", title,
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return VV2_TW_REFUSED;
    }
    base = *(unsigned char **)(ctx + VV2_TW_RECORD_POOL_OFFSET);
    now = vv2_log_now();
    clock_before = vv2_log_world_clock(now);
    if (vv2_time_warp_apply(base, speed, years) <= 0) {
        MessageBoxA(
            owner,
            "Time Warp could not reach the village records. No tech points "
            "have been deducted.",
            title,
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return VV2_TW_REFUSED;
    }
    *tech -= cost;
    /* One "Time warp" record; its aging is the warp itself, not a villager record. */
    vv2_log_time_warp(years, speed, clock_before, vv2_log_world_clock(now), "Time Warp");
    wsprintfA(message, "Advanced %d years.", years);
    MessageBoxA(
        owner, message, title,
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return VV2_TW_APPLIED;
}

/* Does the village have room for the Barrel's three children?  Shared by both
   entry points below so the purchase gate and the delivery recheck cannot
   drift apart -- two copies of one capacity rule is how a deferred barrel ends
   up disagreeing with the row that sold it. */
static int vv2_barrel_has_room(void *pool) {
    vv2_pop_demand_t population_demand =
        (vv2_pop_demand_t)(UINT_PTR)0x00425860;
    vv2_collection_done_t collection_done =
        (vv2_collection_done_t)(UINT_PTR)0x00426120;
    if (pool == 0) {
        return 0;
    }
    return population_demand(pool, 0) + 3
        <= vv2_population_cap(collection_done, pool);
}

int __stdcall GateVV2Barrel(void *pool) {
    if (!vv2_barrel_has_room(pool)) {
        ShowVV2UpgradeResult(VV2_ACT_BARREL, VV2_RES_POP_FULL, 0, 0, 0, 0);
        return 0;
    }
    return 1;
}

/* Silent probe for the DELIVERY path.  The Barrel is cued and only dispatched
   BARREL_CUE_FRAMES later, so a pregnancy or event can take a slot inside that
   window; the paid event is then held and retried rather than spent on a short
   count.  A retry every cue period must not raise the "close to maximum"
   dialog each time, which is the only reason this is separate from
   GateVV2Barrel -- the arithmetic is identical. */
int __stdcall GateVV2BarrelSilent(void *pool) {
    return vv2_barrel_has_room(pool);
}

/* ---- Change Appearance chooser (213) ---- */

#define IDB_HEAD_M_YOUNG 3001
#define IDB_HEAD_M_OLD   3002
#define IDB_HEAD_F_YOUNG 3003
#define IDB_HEAD_F_OLD   3004
#define IDB_BODY_M       3011
#define IDB_BODY_F       3012
#define IDC_BODY_PREVIEW 3101
#define IDC_HEAD_PREVIEW 3102
#define IDC_BODY_PREV    3103
#define IDC_BODY_NEXT    3104
#define IDC_HEAD_PREV    3105
#define IDC_HEAD_NEXT    3106
#define IDB_MASK         3020     /* 6-cell strip: none + 5 masks (40x65) */
#define IDC_MASK_PREVIEW 3107
#define IDC_MASK_PREV    3108
#define IDC_MASK_NEXT    3109
#define VV2_APPEARANCE_COUNT 30
#define VV2_MASK_COUNT   6        /* 0=none, 1..5 = Blue/Orange/Red/Purple/Chief */
#define VV2_APPEARANCE_CELL_W 40
#define VV2_APPEARANCE_CELL_H 65

/* Patch-owned per-villager mask table appended to the exe (.mtab @ 0x004B3000),
   indexed by record index; 0=none, 1..5=mask. The DLL runs in-process so it can
   read/write it directly. The render stubs (in the exe's .vvmk section) read it. */
#define VV2_MASK_TABLE       ((unsigned char *)0x004B3000)
#define VV2_MASK_TABLE_BYTES 256
/* Published by the exe's save-path hook (0x403160, the only "%s%d.ldw" builder).
   0 = no village loaded yet. The sidecar is keyed on this so village 2 cannot
   display -- or overwrite -- village 1's masks. */
#define VV2_MASK_SLOT        (*(int *)0x004B3F10)
/* The slot the masks belong to: the game's own current slot (its save manager,
   native/shared/game_save_slot.h), else the stub's.  The stub alone was wrong
   after every save-all (each 600 s autosave, Change Tribe, a new tribe): it
   keeps the backup generation, slot + 20, so the masks had no slot until the
   next load or quit save. */
#define VV2_MASK_SLOT_NOW    vv_current_save_slot(2, VV2_MASK_SLOT)

/* The .mtab section exists ONLY in a mask-patched exe. On a build produced by the
   patcher without the mask exe-patch, 0x004B3000 is one byte past the end of the
   stock image and is NOT mapped, so touching it would access-violate and take the
   game down. Probe once with VirtualQuery and cache the answer; every access below
   is gated on it, so the DLL degrades to "no masks" instead of crashing. */
static int vv2_mask_table_state;   /* 0 = unprobed, 1 = usable, -1 = absent */

static int vv2_mask_table_ok(void)
{
    MEMORY_BASIC_INFORMATION mbi;
    if (vv2_mask_table_state == 0) {
        vv2_mask_table_state = -1;
        if (VirtualQuery((LPCVOID)VV2_MASK_TABLE, &mbi, sizeof(mbi)) == sizeof(mbi)
            && mbi.State == MEM_COMMIT
            && (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY
                               | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY))
            && mbi.RegionSize >= VV2_MASK_TABLE_BYTES) {
            vv2_mask_table_state = 1;
        }
    }
    return vv2_mask_table_state > 0;
}

static int vv2_appearance_sex;   /* 0 = male, 1 = female */
static int vv2_appearance_old;   /* 0 = young head atlas, 1 = old head atlas */
static int vv2_appearance_head;
static int vv2_appearance_body;
static int vv2_appearance_mask;  /* 0=none, 1..5 */

static int vv2_appearance_head_bitmap(void) {
    if (vv2_appearance_sex) {
        return vv2_appearance_old ? IDB_HEAD_F_OLD : IDB_HEAD_F_YOUNG;
    }
    return vv2_appearance_old ? IDB_HEAD_M_OLD : IDB_HEAD_M_YOUNG;
}

static int vv2_appearance_body_bitmap(void) {
    return vv2_appearance_sex ? IDB_BODY_F : IDB_BODY_M;
}

static void vv2_appearance_draw(DRAWITEMSTRUCT *item, int bitmap_id, int index) {
    /* The None entry has no artwork, so blitting its cell leaves an
       empty grey box next to Body and Head, which print words. Name
       it instead: a blank cell reads as a broken preview rather than
       a deliberate choice. */
    if (bitmap_id == IDB_MASK && index == 0) {
        RECT none_rc = item->rcItem;
        HBRUSH none_bg = CreateSolidBrush(RGB(236, 236, 236));
        FillRect(item->hDC, &none_rc, none_bg);
        DeleteObject(none_bg);
        SetBkMode(item->hDC, TRANSPARENT);
        vvfp_draw_text(item->hDC, vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_appearance_draw.s0","(None)",0), &none_rc,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }

    RECT rc = item->rcItem;
    int width = rc.right - rc.left;
    int height = rc.bottom - rc.top;
    HBRUSH background = CreateSolidBrush(RGB(236, 236, 236));
    HBITMAP bitmap;
    HDC source;
    HBITMAP previous;
    double scale_x, scale_y, scale;
    int draw_w, draw_h, draw_x, draw_y;

    FillRect(item->hDC, &rc, background);
    DeleteObject(background);

    bitmap = LoadBitmapA(module_instance, MAKEINTRESOURCEA(bitmap_id));
    if (bitmap == NULL) {
        return;
    }
    source = CreateCompatibleDC(item->hDC);
    previous = (HBITMAP)SelectObject(source, bitmap);

    scale_x = (double)width / VV2_APPEARANCE_CELL_W;
    scale_y = (double)height / VV2_APPEARANCE_CELL_H;
    scale = scale_x < scale_y ? scale_x : scale_y;
    draw_w = (int)(VV2_APPEARANCE_CELL_W * scale);
    draw_h = (int)(VV2_APPEARANCE_CELL_H * scale);
    draw_x = rc.left + (width - draw_w) / 2;
    draw_y = rc.top + (height - draw_h) / 2;

    SetStretchBltMode(item->hDC, COLORONCOLOR);
    StretchBlt(
        item->hDC, draw_x, draw_y, draw_w, draw_h,
        source, index * VV2_APPEARANCE_CELL_W, 0,
        VV2_APPEARANCE_CELL_W, VV2_APPEARANCE_CELL_H, SRCCOPY
    );

    SelectObject(source, previous);
    DeleteDC(source);
    DeleteObject(bitmap);
}

static void vv2_appearance_repaint(HWND window, int control) {
    InvalidateRect(GetDlgItem(window, control), NULL, TRUE);
}

/* Draw a centered text label in a preview cell (used for the mask picker's
   "(none)" / "No change" states instead of a sprite). */
static void vv2_draw_label(DRAWITEMSTRUCT *item, const char *text) {
    RECT rc = item->rcItem, calc = item->rcItem;
    HBRUSH bg = CreateSolidBrush(RGB(236, 236, 236));
    int th, top;
    FillRect(item->hDC, &rc, bg);
    DeleteObject(bg);
    SetBkMode(item->hDC, TRANSPARENT);
    /* DT_VCENTER only works with single-line text, so center manually: measure
       the wrapped height, then offset the draw rect to the vertical middle. */
    vvfp_draw_text(item->hDC, text, &calc, DT_CENTER | DT_WORDBREAK | DT_CALCRECT);
    th = calc.bottom - calc.top;
    top = rc.top + ((rc.bottom - rc.top) - th) / 2;
    if (top > rc.top) rc.top = top;
    vvfp_draw_text(item->hDC, text, &rc, DT_CENTER | DT_WORDBREAK);
}

/* THE HEAD LOOK (native/shared/head_look.h): Auto, Young or Old, kept by "VVFP Head Look.dll" for the
   villager, never in the record.  Offered (dialog 218) when that DLL is in the game; kept on OK with the
   head, body and mask, and charged like any change -- a look chosen alone too. */
#define IDD_VV2_APPEARANCE_LOOK 218
#define IDC_VV2_LOOK_AUTO 3120
#define IDC_VV2_LOOK_OLD  3122
static vvfp_head_look_api vv2_appearance_look_api;
static int vv2_appearance_look_offered;
static int vv2_appearance_look;      /* 0 Auto, 1 Young, 2 Old */
static int vv2_appearance_age;
/* Undo changes, Reset to original and the randoms (native/shared/appearance_extras.h): the villager, what
   it looks like as the window opens, and the window's dice. */
static const unsigned char *vv2_appearance_record;
static int vv2_appearance_open_head, vv2_appearance_open_body, vv2_appearance_open_mask;
static int vv2_appearance_open_look;
static unsigned int vv2_appearance_rng;
/* Change sex... (native/shared/sex_change_ui.h) writes the live record at once: the record and its index. */
static unsigned char *vv2_appearance_live;
static int vv2_appearance_index;
static int vv2_appearance_hair_head(int colour);
/* Gender presentation (native/shared/gender_presentation.h): the other sex's look, kept on OK, free.  The
   preview's vv2_appearance_sex is the drawn sex. */
static vvfp_gp_window vv2_appearance_gp;
/* The skin tone (native/shared/skin_tone.h): kept on OK, free like the gender presentation, logged by
   "VVFP Skin Tones.dll"; the preview drawn in it (appearance_draw_toned, the shared picker's). */
static vvfp_skin_window vv2_appearance_skin;
static int vv2_appearance_skin_kept;

/* Every control as the chosen values say: the window's start, and after Undo changes or Reset to
   original. */
static void vv2_appearance_show(HWND window) {
    vv2_appearance_old = vvfp_head_look_old(vv2_appearance_look, vv2_appearance_age);
    if (vv2_appearance_live != NULL) {
        vv2_appearance_sex = vvfp_gp_window_sex(&vv2_appearance_gp, 2, vv2_appearance_live) == 1 ? 0 : 1;
    }
    vvfp_gp_window_show(window, &vv2_appearance_gp, 2, vv2_appearance_live);
    vvfp_skin_window_show(window, &vv2_appearance_skin, 2, vv2_appearance_live);
    if (vv2_appearance_look_offered) {
        CheckRadioButton(window, IDC_VV2_LOOK_AUTO, IDC_VV2_LOOK_OLD, IDC_VV2_LOOK_AUTO + vv2_appearance_look);
    }
    vv2_appearance_repaint(window, IDC_BODY_PREVIEW);
    vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
    vv2_appearance_repaint(window, IDC_MASK_PREVIEW);
}

static INT_PTR CALLBACK vv2_appearance_dialog(
    HWND window,
    UINT message,
    WPARAM wparam,
    LPARAM lparam
) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &vk_handled)) {
        return vk_handled;
    }
    (void)lparam;
    if (message == WM_INITDIALOG) {
        vvfp_story_relabel(2, window);   /* "OK deducts 0 tech points" */
        vv2_appearance_show(window);
        vv2_surface_dialog(window);
        return TRUE;
    } else if (message == WM_DRAWITEM) {
        DRAWITEMSTRUCT *item = (DRAWITEMSTRUCT *)lparam;
        int tone = vvfp_skin_window_drawn(&vv2_appearance_skin);
        if (item->CtlID == IDC_BODY_PREVIEW) {
            if (!appearance_draw_toned(item, tone, 0, !vv2_appearance_sex, 0, 0, vv2_appearance_body)) {
                vv2_appearance_draw(item, vv2_appearance_body_bitmap(), vv2_appearance_body);
            }
            return TRUE;
        }
        if (item->CtlID == IDC_HEAD_PREVIEW) {
            if (!appearance_draw_toned(item, tone, 1, !vv2_appearance_sex, vv2_appearance_old, 0,
                                       vv2_appearance_head)) {
                vv2_appearance_draw(item, vv2_appearance_head_bitmap(), vv2_appearance_head);
            }
            return TRUE;
        }
        if (item->CtlID == IDC_MASK_PREVIEW) {
            if (vv2_appearance_mask == 0) {
                vv2_draw_label(item, vvfp_tr("vvfp.origins/vv2_origins_icons.vv2_appearance_dialog.s0","(none)",0));
            } else {
                vv2_appearance_draw(item, IDB_MASK, vv2_appearance_mask);
            }
            return TRUE;
        }
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        if (vv2_appearance_look_offered && command >= IDC_VV2_LOOK_AUTO && command <= IDC_VV2_LOOK_OLD) {
            /* The preview shows the head the village will draw with the chosen look. */
            vv2_appearance_look = (int)(command - IDC_VV2_LOOK_AUTO);
            vv2_appearance_old = vvfp_head_look_old(vv2_appearance_look, vv2_appearance_age);
            vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == VVFP_AX_UNDO) {
            vv2_appearance_head = vv2_appearance_open_head;
            vv2_appearance_body = vv2_appearance_open_body;
            vv2_appearance_mask = vv2_appearance_open_mask;
            vv2_appearance_look = vv2_appearance_open_look;
            vv2_appearance_gp.on = vv2_appearance_gp.was;
            vvfp_skin_window_undo(&vv2_appearance_skin);
            vv2_appearance_show(window);
            return TRUE;
        }
        if (command == VVFP_AX_SKIN_LIST || command == VVFP_AX_SKIN_RESET) {
            if (vv2_appearance_live != NULL
                && vvfp_skin_window_command(window, &vv2_appearance_skin, 2, vv2_appearance_live, command,
                                            HIWORD(wparam))) {
                vv2_appearance_repaint(window, IDC_BODY_PREVIEW);
                vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
            }
            return TRUE;
        }
        if (command == VVFP_AX_PRESENTATION) {
            if (vv2_appearance_live != NULL
                && vvfp_gp_window_toggle(window, &vv2_appearance_gp, 2, vv2_appearance_live)) {
                vv2_appearance_show(window);
            }
            return TRUE;
        }
        if (command == VVFP_AX_RESET) {
            int h, b, m;
            if (!vvfp_original_look(2, vv2_appearance_record, &h, &b, &m) || h < 0 || h >= VV2_APPEARANCE_COUNT
                || b < 0 || b >= VV2_APPEARANCE_COUNT || m < 0 || m >= VV2_MASK_COUNT) {
                MessageBoxA(window, VVFP_ORIGINAL_LOOK_UNKNOWN ". Nothing was changed.", "Villager Upgrades",
                            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
                return TRUE;
            }
            vv2_appearance_head = h;
            vv2_appearance_body = b;
            vv2_appearance_mask = m;
            if (vv2_appearance_look_offered) {
                vv2_appearance_look = VVFP_HEAD_LOOK_AUTO;
            }
            if (vv2_appearance_live != NULL) {   /* the birth tone */
                (void)vvfp_skin_window_reset(window, &vv2_appearance_skin, 2, vv2_appearance_live);
            }
            vv2_appearance_show(window);
            return TRUE;
        }
        if (command == VVFP_AX_CHANGE_SEX) {
            /* Made at once on Yes, not by OK, Cancel or Undo changes: the previews and the hair colours
               follow the new sex, the same head and body rows. */
            if (vvfp_ax_change_sex(window, 2, vv2_appearance_live, vv2_appearance_index)) {
                vv2_appearance_sex = *(int *)(vv2_appearance_live + VV2_SEX_OFFSET) == 1 ? 0 : 1;
                vv2_appearance_show(window);
            }
            return TRUE;
        }
        if (command == VVFP_AX_RANDOM_HEAD) {
            vv2_appearance_head = vvfp_ax_pick_other(&vv2_appearance_rng, VV2_APPEARANCE_COUNT, vv2_appearance_head);
            vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command >= VVFP_AX_HAIR_FIRST && command <= VVFP_AX_HAIR_LAST) {
            vv2_appearance_head = vv2_appearance_hair_head((int)(command - VVFP_AX_HAIR_FIRST));
            vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == VVFP_AX_RANDOM_BODY) {
            vv2_appearance_body = vvfp_ax_pick_other(&vv2_appearance_rng, VV2_APPEARANCE_COUNT, vv2_appearance_body);
            vv2_appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == VVFP_AX_RANDOM_MASK) {
            vv2_appearance_mask = vvfp_ax_pick_other(&vv2_appearance_rng, VV2_MASK_COUNT, vv2_appearance_mask);
            vv2_appearance_repaint(window, IDC_MASK_PREVIEW);
            return TRUE;
        }
        if (command == VVFP_AX_RANDOM_LOOK && vv2_appearance_look_offered) {
            vv2_appearance_look = vvfp_ax_random_look(&vv2_appearance_rng, vv2_appearance_look);
            vv2_appearance_show(window);
            return TRUE;
        }
        if (command == IDC_BODY_PREV) {
            vv2_appearance_body = (vv2_appearance_body + VV2_APPEARANCE_COUNT - 1) % VV2_APPEARANCE_COUNT;
            vv2_appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == IDC_BODY_NEXT) {
            vv2_appearance_body = (vv2_appearance_body + 1) % VV2_APPEARANCE_COUNT;
            vv2_appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == IDC_HEAD_PREV) {
            vv2_appearance_head = (vv2_appearance_head + VV2_APPEARANCE_COUNT - 1) % VV2_APPEARANCE_COUNT;
            vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == IDC_HEAD_NEXT) {
            vv2_appearance_head = (vv2_appearance_head + 1) % VV2_APPEARANCE_COUNT;
            vv2_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == IDC_MASK_PREV) {
            vv2_appearance_mask = (vv2_appearance_mask + VV2_MASK_COUNT - 1) % VV2_MASK_COUNT;
            vv2_appearance_repaint(window, IDC_MASK_PREVIEW);
            return TRUE;
        }
        if (command == IDC_MASK_NEXT) {
            vv2_appearance_mask = (vv2_appearance_mask + 1) % VV2_MASK_COUNT;
            vv2_appearance_repaint(window, IDC_MASK_PREVIEW);
            return TRUE;
        }
        if (command == IDOK) {
            if (vv2_appearance_live != NULL) {
                (void)vvfp_gp_window_keep(window, &vv2_appearance_gp, 2, vv2_appearance_live);
                vv2_appearance_skin_kept = vvfp_skin_window_changed(&vv2_appearance_skin)
                    && vvfp_skin_window_keep(window, &vv2_appearance_skin, 2, vv2_appearance_live);
            }
            EndDialog(window, 1);
            return TRUE;
        }
        if (command == IDCANCEL) {
            EndDialog(window, 0);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, 0);
        return TRUE;
    }
    return FALSE;
}

/* ---- Mask persistence: a sidecar file, NEVER the game save (adapted from VV1's
   CRT-less design). The sidecar MUST sit next to the LDW saves, so the folder is
   derived from the EXE BASENAME exactly as the engine derives its save folder
   (GetModuleFileNameA -> strip dir + ".exe"). An earlier version hardcoded the
   canonical title, which put the sidecar in
   "...\LDW\Virtual Villagers - The Lost Children\" while a "- Modded" exe writes
   its .ldw saves to "...\LDW\Virtual Villagers - The Lost Children - Modded\" —
   i.e. NOT beside the saves (caught by the VV1 chat, verified on disk 2026-08-26;
   VV1/VV3/VV4 already derive from the basename and land correctly).
   Win32-only (wsprintfA/memcpy = intrinsics) to stay CRT-less.
   NEVER call from DllMain (loader lock + SHGetFolderPath). Index-keyed -- and
   the game does NOT reload villagers into the same records: it saves only
   its occupied records, packed, and loads them into records 0, 1, 2, ...
   (seen live: a record cleared below six villagers, a save and a relaunch,
   and all six came back one record lower).  So the table is re-keyed by
   each villager's identity whenever the records move (vv2_mask_follow). ---- */
/* 'VM04'.  Bumped from 'VM03' when the single village tag became a per-slot
   roster snapshot -- see the overlap rule at vv2_roster_overlap.  Bumped
   from 'VM02' before that when a village binding was first added.

   The tag is what makes detecting a village change useful: the sweep can see
   that the roster changed, but if the file it then loads is keyed only by slot
   it simply restores the DEAD village's masks and the bleed survives.  An older
   'VM02' file has no tag, fails this magic, and is ignored -- that village
   loses its mask CHOICES once, recovered in seconds from the chooser, rather
   than wearing another village's masks. */
#define VV2_MASK_SIDECAR_MAGIC 0x34304D56u  /* 'V','M','0','4' */
/* 'VM06' (this build): the same shape, but each roster entry is the
   villager's IDENTITY -- name, gender and the parents' names -- not the name
   alone, so a mask moved to its villager after a reload cannot go to a
   living namesake of a dead one.  A 'VM04' file is still read (its name
   roster binds the village and moves masks only DOWN a record, what a
   packed load does) and is rewritten in this format at once. */
#define VV2_MASK_SIDECAR_MAGIC_V6 0x36304D56u

static int vv2_mask_sidecar_path_slot(char *out, int slot) {
    char docs[MAX_PATH];
    char exe[MAX_PATH];
    char *base;
    int i, last = -1, len;
    DWORD n;
    /* Slot 0 is reserved for the legacy unsuffixed migration read.  The game
       has five numbered village saves; reject any other value before the
       decimal slot is formatted.  Besides keeping bogus sidecars out of the
       namespace, this makes the fixed two-digit MAX_PATH budget below exact. */
    if (slot < 0 || slot > 5) return 0;
    if (FAILED(SHGetFolderPathA(NULL, CSIDL_PERSONAL, NULL, 0, docs))) return 0;
    n = GetModuleFileNameA(GetModuleHandleA(NULL), exe, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return 0;          /* empty or truncated -> skip */
    for (i = 0; exe[i]; ++i) if (exe[i] == '\\' || exe[i] == '/') last = i;
    base = exe + last + 1;                          /* "<name>.exe" */
    len = lstrlenA(base);
    if (len > 4) {                                  /* strip a trailing ".exe" */
        char *ext = base + len - 4;
        if (ext[0] == '.' &&
            (ext[1] == 'e' || ext[1] == 'E') &&
            (ext[2] == 'x' || ext[2] == 'X') &&
            (ext[3] == 'e' || ext[3] == 'E')) {
            *ext = 0;
        }
    }
    if (base[0] == 0) return 0;                     /* no usable basename -> skip */
    /* MAX_PATH budget: docs + "\LDW\" + basename + "v2_masks_NN.dat" */
    if (lstrlenA(docs) + 5 + lstrlenA(base) + (int)sizeof("\\" VV_DATA_FOLDER "\\Virtual Villagers 2 Village Masks - Save 00.dat") >= MAX_PATH) {
        return 0;
    }
    wsprintfA(out, "%s\\LDW", docs);
    CreateDirectoryA(out, NULL);
    wsprintfA(out, "%s\\LDW\\%s", docs, base);
    CreateDirectoryA(out, NULL);
    /* The data files now live in their own clearly named folder rather
       than loose beside the .ldw saves, so create that component too. */
    wsprintfA(out, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher Data", docs, base);
    CreateDirectoryA(out, NULL);
    /* SLOT 0 IS NOT A VILLAGE. Before the first save or load the slot
       scratch reads 0, and an unsuffixed file shared by EVERY village used
       to be built for that case. That shared file is precisely the
       cross-save bleed this keying exists to stop -- the owner's carried
       144 masked villagers into a village that never chose any. VV1 has
       always refused slot 0 and has never shown the bleed, so the other
       games now match it. A pre-load read simply finds nothing, which is
       correct: a village that has not been loaded has no masks to show. */
    if (slot <= 0) return 0;
    /* The masks have a folder of their own inside it, "Village Masks". A
       file an older build left loose in the Data folder is moved in on the
       way (native/shared/data_subfolder.h); if it will not move, the loose
       file is the one read and written, so nothing is shadowed. */
    {
        char name[64];
        wsprintfA(name, "Virtual Villagers 2 Village Masks - Save %d.dat", slot);
        if (!vv_data_file_path(out, MAX_PATH, VV_DATA_SUB_MASKS, name, VV_DATA_RESERVE)) {
            return 0;
        }
    }
    /* A player upgrading from a build that wrote the loose name still
       has their masks under it; move them into place. */
    /* A legacy file that exists and will not move means the masks
       are still under the old name. Refuse rather than hand back a
       path to a file that does not exist: an empty table published
       there would overwrite them for good. Found in review. */
    if (!vv_migrate_legacy_sidecar(out, "vv2_masks_", docs, base, slot)) {
        return 0;
    }
    return 1;
}

/* the CURRENT village's sidecar; slot published by the exe save-path hook */
static int vv2_mask_sidecar_path(char *out) {
    return vv2_mask_sidecar_path_slot(out, VV2_MASK_SLOT_NOW);
}



/* exe-callable so an early exe hook can restore at startup, OUTSIDE the loader lock */

/* ---- Village identity, from the living villager roster --------------------

   VV2 stores no village identity of its own -- unlike VV1 and VV5, which stamp
   a creation-time value into the save.  Measured across the owner's saves,
   39,691 aligned dwords stay constant within every village and the most
   discriminating of them takes only five distinct values across twenty
   villages, so there is nothing in the save that names which village it is.

   The roster is the identity instead, matched by OVERLAP rather than by an
   exact hash.  An exact hash of the active records changes on every birth and
   death and read every ordinary population change as a village replacement;
   a reviewer caught that before it shipped.  The rule that survives it comes
   from the owner's own reasoning in reverse: two different villages share
   ZERO villagers (100% of the roster changed on the owner's real
   delete-and-recreate), while the same village across a birth or a death
   shares almost all of them.  So a village is the same village when a
   MAJORITY of the smaller roster survives at the same slots, and replaced when
   it does not -- one shared slot-name is a coincidence, not an identity.

   Offsets come from the population exporter's per-game table, which derived
   them from a save file and independently from live memory, and which the
   owner's own Village Population log confirms by printing correct names.

   +0x5C0 is NOT used here: that is the FATHER's name copied onto the mother at
   conception, so hashing it would collide across unrelated villagers. */
#define VV2_NAME_OFFSET     0x564
#define VV2_NAME_CAPACITY   0x18
/* The villager's OWN parents' names (set at birth, empty for founders and
   arrivals): the population exporter's VV2 row, 0x57D / 0x596, 0x18 each. */
#define VV2_FATHER_OFFSET   0x57D
#define VV2_MOTHER_OFFSET   0x596
#define VV2_IDENTITY_SEX    0x538      /* dword, 1 = male, 2 = female */

/* The per-frame sweep's state in the R/W .mtab page: the seen-alive latch
   (one byte per record) and the cleared-this-pass flag.  Declared here
   because the village sync resets the latches on a replacement. */
#define VV2_SEEN_ALIVE      ((unsigned char *)0x004B3100)  /* .mtab +0x100 */
#define VV2_SWEEP_CLEARED   ((unsigned char *)0x004B3F20)  /* .mtab +0xF20 */

/* The roster the mask table currently corresponds to: one name hash per
   record slot, 0 for an inactive slot.  Lives here so the executable's shared
   appended page carries none of it. */
static unsigned int g_vv2_roster[VV2_RECORD_COUNT];
static int g_vv2_have_roster;
/* The part of each of those identities a rename does not change -- gender
   and the parents' names -- taken at the same moment (memory only; 0 for an
   empty record).  How the village sync tells a rename from a new occupant
   (vv_roster_renamed, native/shared/mask_follow.h). */
static unsigned int g_vv2_stable[VV2_RECORD_COUNT];
/* The save slot the table was loaded for.  The sidecar is keyed per slot, so
   a slot change must re-read that slot's file even when the roster still
   matches -- which it does whenever the owner copies a save between slots.
   The old cave zeroed LOADED_VA for this; the DLL tracks it directly. */
static int g_vv2_slot;

/* Fill out[] from the live records.  Returns the number of living villagers;
   0 means "no village is loaded", and every caller treats that as unknown. */
static int vv2_roster_snapshot(const unsigned char *base,
                               unsigned int *out) {
    int i, live = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        const unsigned char *rec = base + (unsigned int)i * VV2_RECORD_STRIDE;
        const unsigned char *name;
        unsigned int h = 2166136261u;          /* FNV-1a */
        int k;
        if (rec[VV2_ACTIVE_OFFSET] == 0) {
            out[i] = 0;
            continue;
        }
        name = rec + VV2_NAME_OFFSET;
        for (k = 0; k < VV2_NAME_CAPACITY && name[k]; ++k) {
            h = (h ^ name[k]) * 16777619u;
        }
        h = (h ^ 0xFFu) * 16777619u;           /* terminator: "Lu" != "Lulu" */
        out[i] = h ? h : 1u;                   /* reserve 0 for "inactive" */
        ++live;
    }
    return live;
}

static unsigned int vv2_fnv_text(unsigned int h, const unsigned char *text, int capacity) {
    int k;
    for (k = 0; k < capacity && text[k]; ++k) {
        h = (h ^ text[k]) * 16777619u;
    }
    return h;
}

/* One living record's identity: name, gender and the parents' names -- of
   which only the gender ever changes, by a sex change (native/shared/
   sex_change.h).  Never 0. */
static unsigned int vv2_record_identity(const unsigned char *rec) {
    unsigned int h = vv2_fnv_text(2166136261u, rec + VV2_NAME_OFFSET, VV2_NAME_CAPACITY);
    int k;
    h = (h ^ 0xFFu) * 16777619u;
    for (k = 0; k < 4; ++k) {
        h = (h ^ rec[VV2_IDENTITY_SEX + k]) * 16777619u;
    }
    h = vv2_fnv_text(h, rec + VV2_FATHER_OFFSET, VV2_NAME_CAPACITY);
    h = (h ^ 0xFEu) * 16777619u;
    h = vv2_fnv_text(h, rec + VV2_MOTHER_OFFSET, VV2_NAME_CAPACITY);
    h = (h ^ 0xFDu) * 16777619u;
    return h ? h : 1u;
}

/* The part of it a rename leaves alone: gender and the parents' names.  Never 0. */
static unsigned int vv2_record_stable(const unsigned char *rec) {
    unsigned int h = 2166136261u;
    int k;
    for (k = 0; k < 4; ++k) {
        h = (h ^ rec[VV2_IDENTITY_SEX + k]) * 16777619u;
    }
    h = vv2_fnv_text(h, rec + VV2_FATHER_OFFSET, VV2_NAME_CAPACITY);
    h = (h ^ 0xFEu) * 16777619u;
    h = vv2_fnv_text(h, rec + VV2_MOTHER_OFFSET, VV2_NAME_CAPACITY);
    h = (h ^ 0xFDu) * 16777619u;
    return h ? h : 1u;
}

/* Fill out[] with each living record's identity: name, gender and the
   parents' names, none of which changes during a life.  Never 0 for a
   living record.  Returns the number of living villagers. */
static int vv2_roster_identities(const unsigned char *base, unsigned int *out) {
    int i, live = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        const unsigned char *rec = base + (unsigned int)i * VV2_RECORD_STRIDE;
        out[i] = 0;
        if (rec[VV2_ACTIVE_OFFSET] == 0) {
            continue;
        }
        out[i] = vv2_record_identity(rec);
        ++live;
    }
    return live;
}

/* Fill out[] with the part of each living record's identity that a rename
   leaves alone: gender and the parents' names.  0 for an empty record. */
static void vv2_roster_stables(const unsigned char *base, unsigned int *out) {
    int i, k;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        const unsigned char *rec = base + (unsigned int)i * VV2_RECORD_STRIDE;
        unsigned int h = 2166136261u;
        out[i] = 0;
        if (rec[VV2_ACTIVE_OFFSET] == 0) {
            continue;
        }
        for (k = 0; k < 4; ++k) {
            h = (h ^ rec[VV2_IDENTITY_SEX + k]) * 16777619u;
        }
        h = vv2_fnv_text(h, rec + VV2_FATHER_OFFSET, VV2_NAME_CAPACITY);
        h = (h ^ 0xFEu) * 16777619u;
        h = vv2_fnv_text(h, rec + VV2_MOTHER_OFFSET, VV2_NAME_CAPACITY);
        h = (h ^ 0xFDu) * 16777619u;
        out[i] = h ? h : 1u;
    }
}

/* A SEX CHANGE (native/shared/sex_change.h): the records of the array
   vv2_sex_base, for the slot's "Sex Changes" log and the pair a change
   leaves (villager_rekey.h). */
static const unsigned char *vv2_sex_base;

static const unsigned char *vv2_sex_record(int index) {
    return vv2_sex_base != NULL && index >= 0 && index < VV2_RECORD_COUNT
        ? vv2_sex_base + (unsigned int)index * VV2_RECORD_STRIDE : NULL;
}

static int vv2_sex_present(const unsigned char *rec) {
    return rec[VV2_ACTIVE_OFFSET] != 0;
}

/* How many of the recorded villagers in `a` are in `b` at the same record
   or at their RANK in `a` -- the record a packed load puts them in.  Both
   are exact positions, so a coincidence still has to land on one of two
   records. */
static int vv2_roster_overlap(const unsigned int *a, const unsigned int *b) {
    int i, n = 0, rank = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        if (a[i] == 0) {
            continue;
        }
        if (a[i] == b[i] || a[i] == b[rank]) {
            ++n;
        }
        ++rank;
    }
    return n;
}

/* Move each mask from the record `stored` names to where that villager is
   in `live` (native/shared/mask_follow.h); `weak` for a name-only roster,
   which only moves a mask DOWN a record.  Returns 1 when the table changed. */
/* The identity each entry was stored with (orphan_masks.h, vv_om_track):
   the roster says 0 for a record nobody holds, so an entry left on a record
   that empties keeps the identity it was stored with only here.  Reset by
   every load; a 'VM04' file's name hashes become identities there
   (vv_om_from_names). */
static unsigned int g_vv2_mask_id[VV2_RECORD_COUNT];
/* The record array the per-frame sweep was last handed (0: no village). */
static unsigned char *g_vv2_sweep_base;

/* in_play: two looks during play, never the first after a load (vv_mask_follow_in_play). */
static int vv2_mask_follow(const unsigned int *stored, const unsigned int *live, int weak, int in_play) {
    static unsigned char moved[VV2_RECORD_COUNT];
    static unsigned int moved_id[VV2_RECORD_COUNT];
    int changed = in_play
        ? vv_mask_follow_in_play(VV2_RECORD_COUNT, VV2_MASK_TABLE, stored, stored, live, weak, moved, moved_id)
        : vv_mask_follow(VV2_RECORD_COUNT, VV2_MASK_TABLE, stored, stored, live, weak, moved, moved_id);
    vv_om_track(VV2_RECORD_COUNT, moved, moved_id, g_vv2_mask_id);
    if (!changed) {
        return 0;
    }
    memcpy(VV2_MASK_TABLE, moved, VV2_MASK_TABLE_BYTES);
    return 1;
}

/* Set by the load when the restored table must be written back at once. */
static int g_vv2_rewrite_after_load;

static int vv2_roster_living(const unsigned int *a) {
    int i, n = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        if (a[i] != 0) {
            ++n;
        }
    }
    return n;
}

/* Are two rosters the same village?

   ONE shared slot-name is not proof.  The game fills founder slots in order
   from a finite name pool, so a recreated village landing the same name in
   the same slot as its predecessor is roughly one-in-pool-size per slot --
   a reviewer caught that `overlap > 0` let a single coincidence keep the
   dead village's masks and write them under the new one.

   The rule that survives it is the owner's argument at the right
   granularity: different villages share essentially nothing, while the same
   village across one event -- a birth, a death, a barrel of babies into a
   tiny village -- shares nearly everything.  So the overlap must cover a
   STRICT majority of the smaller roster:

       need = min(living_a, living_b) / 2 + 1

   Not (n + 1) / 2: that is exactly half when n is even, so one-of-two and
   two-of-four passed -- a reviewer caught it.  Strict majority still admits
   every ordinary event, because a birth or a death keeps every member of the
   smaller roster: one death gives prev - 1 >= (prev - 1) / 2 + 1 for prev >= 3
   and 1 >= 1 for prev = 2; births keep all prev >= prev / 2 + 1 for prev >= 2
   and 1 >= 1 for prev = 1.  A fresh 7-villager start replacing an old village
   of 7 or more needs four independent slot-name coincidences.

   The one legitimate case this rejects that half accepted: a two-villager
   village losing one and gaining one in the SAME frame (overlap 1 < need 2),
   which reloads and, since the file snapshot also overlaps by only 1, clears
   the masks of that village.  Stated rather than hidden; it needs both
   events in one frame of a two-person village.

   Residual, stated rather than hidden: a predecessor that had one or two
   living villagers when it was replaced can still be matched by a single
   coincidence at the same slot. */
static int vv2_roster_same(const unsigned int *a, const unsigned int *b) {
    int la = vv2_roster_living(a);
    int lb = vv2_roster_living(b);
    int need = la < lb ? la : lb;
    if (need == 0) {
        return 0;                              /* an empty roster matches nothing */
    }
    need = need / 2 + 1;                       /* STRICT majority of the smaller roster */
    return vv2_roster_overlap(a, b) >= need;
}

static int vv2_roster_equal(const unsigned int *a, const unsigned int *b) {
    int i;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        if (a[i] != b[i]) {
            return 0;
        }
    }
    return 1;
}

/* Persist the table together with the roster it belongs to.  A village that
   has never been identified writes nothing: an unsnapshotted file could never
   be matched, and writing one would recreate the very bleed this exists to
   stop. */
/* The load/publish gate for this slot's sidecar (native/shared/sidecar_io.h):
   a write is refused until the slot's file has loaded, been found missing,
   or -- when present but invalid -- been moved aside intact. */
static vv_sidecar_gate g_vv2_mask_gate;
static int g_vv2_mask_foreign;   /* the slot's file is another village's: never replaced (foreign_sidecar.h) */

#define VV2_MASK_SIDECAR_BYTES \
    (4 + sizeof(g_vv2_roster) + VV2_MASK_TABLE_BYTES)

static int vv2_mask_sidecar_valid(const unsigned char *data, DWORD len,
                                  void *ctx) {
    unsigned int m;
    (void)ctx;
    if (len < VV2_MASK_SIDECAR_BYTES) return 0;
    memcpy(&m, data, 4);
    return m == VV2_MASK_SIDECAR_MAGIC || m == VV2_MASK_SIDECAR_MAGIC_V6;
}

/* 1 when the table is on disk (the orphan repair needs to know). */
static int vv2_mask_sidecar_save(void) {
    char path[MAX_PATH];
    unsigned int m = VV2_MASK_SIDECAR_MAGIC_V6;
    static unsigned int written_roster[VV2_RECORD_COUNT];
    const void *parts[3];
    DWORD sizes[3];
    if (!vv2_mask_table_ok()) return 0;        /* no .mtab -> nothing to persist */
    if (!g_vv2_have_roster) return 0;          /* unknown village -> do not write */
    /* Never before this slot's load settled: a file that is present but
       could not be opened still holds the masks this empty table lacks. */
    if (!vv_sidecar_gate_ready(&g_vv2_mask_gate, VV2_MASK_SLOT_NOW)) return 0;
    if (!vv2_mask_sidecar_path(path)) return 0;
    /* ATOMIC: this used to CREATE_ALWAYS the real file -- truncating it at
       once -- and ignore every WriteFile, so a crash or a full disk left a
       short file the loader rejected, and every mask was lost.  Now the
       payload goes to "<path>.tmp", each write is checked, and only a
       complete, flushed file replaces the published one. */
    parts[0] = &m;               sizes[0] = 4;
    /* The roster binds the file to its village; an empty record keeps the
       identity of an ambiguous mask left on it (vv_om_roster_to_write). */
    vv_om_roster_to_write(VV2_RECORD_COUNT, g_vv2_roster, VV2_MASK_TABLE, g_vv2_mask_id, written_roster);
    parts[1] = written_roster;   sizes[1] = sizeof(written_roster);
    parts[2] = VV2_MASK_TABLE;   sizes[2] = VV2_MASK_TABLE_BYTES;
    {
        /* ANOTHER VILLAGE'S FILE (native/shared/foreign_sidecar.h): an empty
           table is never written over it, and the first table with a mask in
           it moves it aside first.  It used to be "left in place for this
           village's first write to replace" -- and at a title screen whose
           slot field already names the slot, the "village" on screen may be
           only the startup slot list's leftovers, not the one about to load. */
        int nothing;
        if (!vv_foreign_before_write(&g_vv2_mask_foreign, path,
                                     vv_table_any(VV2_MASK_TABLE, VV2_MASK_TABLE_BYTES), &nothing)) {
            return nothing;
        }
    }
    return vv_sidecar_publish(&g_vv2_mask_gate, path, parts, sizes, 3);
}

/* Load the table for the village whose living roster is `live`.  Clears
   first, so every failure path -- no file, short read, wrong magic, a file
   from a village that shares no villager with this one -- leaves NO masks,
   which is exactly what a village that never chose any sees. */
/* 1 when the load settled (read, legitimately absent, or an invalid file
   moved aside), 0 when it must stay pending: the path was refused, or the
   file is present but cannot be opened.  Pending never permits a write. */
static int vv2_mask_sidecar_load(const unsigned char *base, const unsigned int *live) {
    char path[MAX_PATH];
    DWORD g;
    unsigned int filesnap[VV2_RECORD_COUNT];
    unsigned int names[VV2_RECORD_COUNT];
    const unsigned int *against = live;
    unsigned int magic;
    int weak;
    unsigned char file[VV2_MASK_SIDECAR_BYTES];
    unsigned char buf[VV2_MASK_TABLE_BYTES];
    int i;
    int status;
    int sex_changed = 0;
    /* FAIL CLOSED: the clear precedes EVERY exit, so a load that does not
       complete cannot leave the PREVIOUS village's masks on screen. That
       outranks preserving a locked legacy sidecar: showing one village's
       masks on another is a visible wrong result, while a refused
       migration is retried on the next call.

       The refusal is still REPORTED, so the caller does not latch the
       roster and adopt an empty table as this village's state. */
    if (vv2_mask_table_ok())
        for (i = 0; i < VV2_MASK_TABLE_BYTES; ++i) VV2_MASK_TABLE[i] = 0;
    memset(g_vv2_mask_id, 0, sizeof(g_vv2_mask_id));
    g_vv2_rewrite_after_load = 0;
    g_vv2_mask_foreign = 0;
    vv_sidecar_gate_bind(&g_vv2_mask_gate, VV2_MASK_SLOT_NOW);
    if (vv_sidecar_gate_throttled(&g_vv2_mask_gate)) return 0; /* retry window: no I/O */
    if (!vv2_mask_sidecar_path(path)) {
        vv_sidecar_gate_block(&g_vv2_mask_gate);
        return 0;
    }
    /* Only a genuinely missing file is "no masks".  A present file that fails
       the magic or is short is moved aside intact before anything may be
       written; one that cannot be opened at all keeps the load pending. */
    status = vv_sidecar_load(&g_vv2_mask_gate, path, file, sizeof(file), &g,
                             vv2_mask_sidecar_valid, NULL);
    if (status == VV_SIDECAR_LOAD_BLOCKED) return 0;
    if (status != VV_SIDECAR_LOAD_VALID) {
        /* NO FALLBACK. A village with no sidecar of its own has no masks.

           Two fallbacks used to live here and both bled state between villages.
           One rebuilt the path from a HARDCODED folder name, so a renamed exe
           read the vanilla install's file -- the owner's masks were in the
           vanilla folder while the Modded folder he played had none, and 144
           masked villagers appeared in whatever village held slot 1. The other
           read the pre-slot-keyed shared vv2_masks.dat into slot 1 so a
           returning player kept their masks, which is indistinguishable from a
           brand-new village started with Start Over on that slot.

           VV1 has never had either fallback and has never shown this bleed, so
           matching it is also what makes the five games behave alike. */
        return 1;
    }
    /* THE ROSTER DECIDES, not the slot.  Slots are reused, so a file left by
       the previous village is exactly what a Start Over or a
       delete-and-recreate leaves behind.  Its snapshot shares at most a
       coincidence or two with the village on screen -- never a majority -- so
       it is ignored, and the table was already cleared above.  That is a
       VALID file of another village, not a damaged one: it is left in place,
       as before, for this village's first write to replace. */
    memcpy(filesnap, file + 4, sizeof(filesnap));
    memcpy(buf, file + 4 + sizeof(filesnap), sizeof(buf));
    memcpy(&magic, file, sizeof(magic));
    weak = magic == VV2_MASK_SIDECAR_MAGIC;
    if (!weak && base != 0) {
        /* A villager the slot's log names whose sex the save and the file
           tell differently (the save not saved after the change,
           native/shared/sex_change.h): each identity the file keeps for them
           reads as the one they have now -- by the log's pairs and those a
           change in this session left -- before the village test and the
           follow. */
        vv2_sex_base = base;
        (void)vv_sex_log_note(2, VV2_MASK_SLOT_NOW, VV2_RECORD_COUNT, vv2_sex_record, vv2_sex_present,
                              vv2_record_identity);
        sex_changed = vv_rekey_apply(VV2_MASK_SLOT_NOW, filesnap, VV2_RECORD_COUNT);
    }
    if (weak) {
        /* a name-only file is compared with names (none while no village is up) */
        if (base != 0) {
            vv2_roster_snapshot(base, names);
        } else {
            memset(names, 0, sizeof(names));
        }
        against = names;
    }
    g_vv2_mask_foreign = !vv2_roster_same(filesnap, against);
    if (!g_vv2_mask_foreign) {
        /* Sidecars are user-writable and older builds did not constrain every
           byte. Normalize before publishing anything to the render thunks:
           only 0 (none) through 5 (the five atlas rows) are valid. */
        for (i = 0; i < VV2_MASK_TABLE_BYTES; ++i) {
            if (buf[i] >= VV2_MASK_COUNT) buf[i] = 0;
        }
        if (vv2_mask_table_ok()) {
            memcpy(VV2_MASK_TABLE, buf, sizeof(buf));
            /* Written against the records as they were; a reload has packed
               them since.  Each mask goes to its villager. */
            g_vv2_rewrite_after_load = vv2_mask_follow(filesnap, against, weak, 0) || weak;
            if (sex_changed > 0) {
                g_vv2_rewrite_after_load = 1;   /* written again under the identities they have now */
            }
            if (weak) {
                vv_om_from_names(VV2_RECORD_COUNT, g_vv2_mask_id, names, live);
            }
        }
    }
    return 1;
}

/* The village-change decision, kept in the DLL rather than in the appended
   page: that page is shared with the parentage cave (0x41A..0x4D8) and the
   villagers-died payload (from 0x4D8), and the decision did not fit between
   them.

   Per frame:
     slot unpublished       -> unknown; touch nothing
     no living villagers    -> unknown; touch nothing
     slot changed           -> replaced, whatever the roster looks like
     majority, unchanged    -> same village, nothing to do
     majority, changed      -> same village, a birth or a death: adopt the new
                               snapshot and persist it, so the file is never
                               more than one event behind
     no majority            -> replaced: clear, reload only a file whose
                               snapshot shares a majority, adopt the new one */
/* Returns 1 when a village is on screen and the table now corresponds to it,
   0 when nothing is known -- and on 0 the caller must not sweep or persist,
   because the latches and the slot number may both belong to a village that
   is not the one about to appear. */
static int __stdcall Vv2MaskSyncVillage(unsigned char *base) {
    unsigned int cur[VV2_RECORD_COUNT];
    unsigned int cur_stable[VV2_RECORD_COUNT];
    int slot = VV2_MASK_SLOT_NOW;   /* the game's slot, else the stub's; 0 = none yet */
    int i;
    if (base == 0 || slot <= 0) {
        return 0;               /* nothing known yet -> do not touch anything */
    }
    if (vv2_roster_identities(base, cur) == 0) {
        return 0;               /* unknown village -> do not touch anything */
    }
    vv2_roster_stables(base, cur_stable);
    /* A RENAME (Codex, #516).  The identity hashes the name, so a villager
       the player renames would read as a new occupant: their mask dropped by
       the follow, and in a village of one or two the roster taken for
       another village's and every mask cleared.  One record changed, its
       gender and parents unchanged: the same villager.  The mask stays on
       its record, which takes the new identity, and the file says so now. */
    if (g_vv2_have_roster && slot == g_vv2_slot) {
        int renamed = vv_roster_renamed_in_play(VV2_RECORD_COUNT, g_vv2_roster, g_vv2_stable, cur, cur_stable);
        if (renamed >= 0) {
            g_vv2_roster[renamed] = cur[renamed];
            memcpy(g_vv2_stable, cur_stable, sizeof(cur_stable));
            vv2_mask_sidecar_save();
            return 1;
        }
    }
    /* Same village means the same SLOT and a roster majority.  A slot change
       always reloads: the file is keyed per slot, and two slots can hold
       overlapping rosters when a save has been copied between them. */
    if (g_vv2_have_roster && slot == g_vv2_slot && vv2_roster_same(g_vv2_roster, cur)) {
        if (!vv2_roster_equal(g_vv2_roster, cur)) {
            /* A birth, a death, or villagers renumbered: each mask goes to
               its villager -- and a record reused by a newborn no longer
               hands it the dead villager's mask. */
            vv2_mask_follow(g_vv2_roster, cur, 0, 1);   /* in play */
            memcpy(g_vv2_roster, cur, sizeof(cur));
            memcpy(g_vv2_stable, cur_stable, sizeof(cur_stable));
            vv2_mask_sidecar_save();
        }
        return 1;               /* same village -> keep the masks as they are */
    }
    /* REPLACED.  The seen-alive latches belonged to the previous village;
       carried into this one they would let its first frames clear masks for
       slots the old village had alive.  Reset them with the table. */
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        VV2_SEEN_ALIVE[i] = 0;
    }
    /* ADOPT ONLY A SETTLED LOAD. A refused path -- the migration
       declining because a legacy sidecar is locked -- used to be
       adopted anyway, so an empty table sat latched with no retry and
       the next write migrated the real file and truncated it. Found in
       review. */
    if (!vv2_mask_sidecar_load(base, cur)) {
        return 0;               /* stay pending; retried on the next call */
    }
    memcpy(g_vv2_roster, cur, sizeof(cur));
    memcpy(g_vv2_stable, cur_stable, sizeof(cur_stable));
    g_vv2_have_roster = 1;
    g_vv2_slot = slot;
    if (g_vv2_rewrite_after_load) {
        vv2_mask_sidecar_save();    /* the followed table, in this build's format */
        g_vv2_rewrite_after_load = 0;
    }
    return 1;
}

/* ---- The per-frame mask sweep, moved out of the appended page --------------

   Line-for-line port of the assembly it replaces, over the same .mtab bytes:
   a record seen alive that is now free loses its mask and its latch; a record
   never seen alive is left alone, so a mask restored on the load frame is not
   wiped before its villager exists; the sidecar is persisted once per pass,
   only when something was actually cleared. */

/* base = record[0], forwarded from the compositor's ECX before any call could
   clobber it, so the sweep walks exactly the array the game is about to draw.
   A null base means the hook fired with no village; do nothing. */
/* The Barrel of Babies bought and not delivered yet (native/shared/paid_purchases.h):
   its pending token 0x49C700 (1 bought, 2 the Tech screen closed, 3 counting
   down) and cue counter 0x49C708, re-armed as 2 after a relaunch. */
#include "../shared/paid_purchases.h"
static const vv_paid_game VV2_PAID = {
    (volatile unsigned char *)0x0049C700, (volatile unsigned int *)0x0049C708, 2,
    "Virtual Villagers - The Lost Children"
};

static void vv2_paid_tick(const unsigned char *base) {
    static unsigned int ids[VV2_RECORD_COUNT];
    if (base == 0 || vv2_roster_identities(base, ids) == 0) {
        return;
    }
    vv_paid_tick(2, VV2_MASK_SLOT_NOW, ids, &VV2_PAID);
}

/* Bought island events do not change when the game's own island events come
   (native/shared/island_timer_keep.h): the Origins Island Event's write
   (0x494824), the Story / Cheat Upgrades' arms (the host table below) and
   the trigger's own (0x42EECD and its four writes).  The roster is read
   from the records the sweep last drew, or -- before the first frame, in a
   load's catch-up -- from the village's own record pool ([0x499F24]). */
#include "../shared/island_timer_keep.h"
#include "../shared/island_timer_vv2.inc"
static int __stdcall vv2_story_slot(void);
static int vv2_itk_roster(unsigned int *out) {
    const unsigned char *base = g_vv2_sweep_base != NULL
        ? g_vv2_sweep_base : *(const unsigned char *volatile *)(UINT_PTR)0x00499F24u;
    return base != NULL ? vv2_roster_identities(base, out) : 0;
}
static const itk_game VV2_ITK = {
    2, ITK_VV2_SITES, sizeof ITK_VV2_SITES / sizeof ITK_VV2_SITES[0], vv2_story_slot, vv2_itk_roster,
    "Virtual Villagers - The Lost Children"
};

/* START OVER, OR THE TRIBE DELETED, IN THE SLOT OF THE VILLAGE IN MEMORY:
   called by "VVFP Save Reset.dll" (ResetDeletedTribe) before the game erases
   the village.  As A New Home's (vv1_origins_icons.c): the Barrel's token
   0x49C700 and cue counter 0x49C708 go with the village that paid for them,
   no refund; the keeper forgets its bought island event.  Another slot's
   tribe deleted from the menu leaves the village in memory as it is. */
void __stdcall VvfpOriginsVillageReset(int game, int slot) {
    if (game != 2 || slot < 1 || slot > 5 || slot != vv2_story_slot()) {
        return;
    }
    vv_paid_village_reset(&VV2_PAID);
    itk_village_reset(slot);
}

void __stdcall Vv2MaskSweep(unsigned char *base) {
    int i;
    vvfp_pathfinding_bridge(2); /* pathfinding companion: installs its detours once, fail-open */
    vvfp_fix_huts_bridge(2);    /* fix-huts companion: once, fail-open */
    vvfp_lesson_cap_bridge(2);  /* lesson-cap companion: once, fail-open */
    vvfp_healers_study_bridge(2); /* healers-study companion: once, fail-open */
    vvfp_story_bridge(2);       /* story / cheat upgrades companion: once, fail-open */
    vvfp_cause_bridge(2);  /* cause of death companion: once, fail-open */
    g_vv2_sweep_base = base;    /* the records the cross-check's mask scan reads */
    vvfp_crosscheck_bridge(2, base != 0);  /* the cross-check, silent while played (A New Home's header, compiled in) */
    vv2_paid_tick(base);        /* a bought Barrel not delivered yet survives a quit */
    itk_install(&VV2_ITK);      /* bought island events keep the natural timer: once (game start made it) */
    if (base == 0 || !vv2_mask_table_ok()) {
        return;
    }
    /* Which village is on screen?  Reloads the sidecar on a village change --
       first load and a same-slot Start Over alike.  On a frame where nothing
       is known -- a slot switch publishes the new slot before its records
       exist, and every record briefly reads free -- the death loop MUST NOT
       run: the old village's latches would clear the table and the persist
       would write that emptied table into the NEW slot's file, destroying a
       valid sidecar before its village even appeared. */
    if (!Vv2MaskSyncVillage(base)) {
        return;
    }

    *VV2_SWEEP_CLEARED = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        const unsigned char *rec = base + (unsigned int)i * VV2_RECORD_STRIDE;
        if (rec[VV2_ACTIVE_OFFSET] != 0) {
            VV2_SEEN_ALIVE[i] = 1;             /* latch: seen active */
            continue;
        }
        if (VV2_SEEN_ALIVE[i] == 0) {
            continue;                          /* never seen alive -> leave (load frame) */
        }
        VV2_MASK_TABLE[i] = 0;                 /* died: clear its mask */
        VV2_SEEN_ALIVE[i] = 0;                 /* reset latch for reuse */
        *VV2_SWEEP_CLEARED = 1;
    }
    /* A dead/reused record must not regain its old mask from the sidecar on
       the next reload.  Persist a single post-sweep snapshot only when this
       pass actually cleared one or more masks. */
    if (*VV2_SWEEP_CLEARED) {
        vv2_mask_sidecar_save();
    }
}

/* exe-callable early restore.  Resolves the record array itself; with no
   village loaded the snapshot is empty, nothing can match, and the table is
   simply left cleared -- the same fail-closed result as every other path. */
/* The village object (the record array) the getter 0x44F4E0 keeps at 0x499F24, or 0 before it is built: read, never
   the getter, which builds it -- and this companion's hooks run inside that object's constructor (the init hook at
   0x44C5E6), where the getter would build it again without end (the New Believers start-up crash, 2026-11-18). */
#define VV2_RECORD_ARRAY_WORD 0x00499F24u
static unsigned char *vv2_record_array(void) {
    return *(unsigned char *volatile *)(UINT_PTR)VV2_RECORD_ARRAY_WORD;
}

void __stdcall Vv2MaskRestore(void) {
    unsigned int cur[VV2_RECORD_COUNT];
    unsigned char *base = vv2_record_array();
    int i;
    if (base == 0) {
        for (i = 0; i < VV2_RECORD_COUNT; ++i) cur[i] = 0;
    } else {
        vv2_roster_identities(base, cur);
    }
    /* The other load site. The loader now builds its path before it
       clears anything, so a refusal leaves the table untouched and the
       next call retries. Found in review. */
    (void)vv2_mask_sidecar_load(base, cur);
}
/* exe-callable so the appearance handler can persist right after committing .mtab */
void __stdcall Vv2MaskSaveSidecar(void) { (void)vv2_mask_sidecar_save(); }

/* ---- The cross-check's orphan mask entries (orphan_masks.h) ---------------
   The table is kept by record and the file by roster: the identity each
   entry was stored with is g_vv2_mask_id.  An orphan: a mask on a record
   nobody holds whose identity -- none, or one no villager carries -- is no
   villager's.  The record array is the one the sweep last drew. */
static vv_om_list g_vv2_om_asked;

static void vv2_om_put(int index, unsigned char value, unsigned int id) {
    VV2_MASK_TABLE[index] = value;
    g_vv2_mask_id[index] = id;
}

/* -1 until this slot's masks are loaded onto the village on screen. */
static int vv2_om_scan(int slot, vv_om_list *out) {
    static unsigned int ids[VV2_RECORD_COUNT];
    const unsigned char *base = g_vv2_sweep_base;
    int i;
    out->count = 0;
    if (slot < 1 || base == 0 || !vv2_mask_table_ok() || !g_vv2_have_roster || g_vv2_slot != slot
        || VV2_MASK_SLOT_NOW != slot || !vv_sidecar_gate_ready(&g_vv2_mask_gate, slot)
        || vv2_roster_identities(base, ids) == 0) {
        return -1;
    }
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        unsigned char value = VV2_MASK_TABLE[i];
        if (vv_om_orphan(value, ids[i] != 0, g_vv2_mask_id[i], ids, VV2_RECORD_COUNT)) {
            vv_om_add(out, i, value, g_vv2_mask_id[i]);
        }
    }
    return out->count;
}

static int vvfp_xc_masks_scan(int game, int slot) {
    return game == 2 ? vv2_om_scan(slot, &g_vv2_om_asked) : 0;
}

/* 1 when nothing the scan noted is left undone: removed, or no longer an
   orphan; 0 when the masks cannot be told now or the change could not be
   made (the next scan finds them again). */
static int vvfp_xc_masks_repair(int game, int slot) {
    static vv_om_list now, gone;
    static const vv_om_table table = { vv2_om_put, vv2_mask_sidecar_save, 1 };
    char path[MAX_PATH];
    int done = 1;
    if (game == 2 && g_vv2_om_asked.count > 0) {
        done = 0;
        if (vv2_om_scan(slot, &now) >= 0) {
            vv_om_still(&g_vv2_om_asked, &now, &gone);
            done = gone.count == 0
                   || (vv2_mask_sidecar_path(path) && vv_om_commit(2, slot, path, &gone, &table));
        }
    }
    g_vv2_om_asked.count = 0;
    return done;
}

/* ---- Story / Cheat Upgrades host (Custom Island Event) -----------------
   The save slot the mask sidecar is keyed by, and one villager's mask, set
   exactly as the per-villager Change Appearance commits one (the .mtab
   table by record index, then the sidecar). */
static int vv2_story_index(void *record) {
    unsigned char *pool = *(unsigned char **)(UINT_PTR)0x00499F24u;
    unsigned int delta;
    if (pool == NULL || (unsigned char *)record < pool) {
        return -1;
    }
    delta = (unsigned int)((unsigned char *)record - pool);
    if (delta % 0xE48Cu != 0 || delta / 0xE48Cu >= VV2_MASK_TABLE_BYTES) {
        return -1;
    }
    return (int)(delta / 0xE48Cu);
}

static int __stdcall vv2_story_slot(void) {
    /* Not the stub's VV2_MASK_SLOT alone: after every save-all it holds the
       backup generation, slot + 20 (native/shared/game_save_slot.h). */
    return vv_current_save_slot(2, VV2_MASK_SLOT);
}

static int __stdcall vv2_story_mask_get(void *record) {
    int index = vv2_story_index(record);
    if (index < 0 || !vv2_mask_table_ok()) {
        return 0;
    }
    return VV2_MASK_TABLE[index] < VV_MASK_COUNT ? VV2_MASK_TABLE[index] : 0;
}

static int __stdcall vv2_story_mask_set(void *record, int mask) {
    int index = vv2_story_index(record);
    if (index < 0 || mask < 0 || mask >= VV_MASK_COUNT || !vv2_mask_table_ok()) {
        return 0;
    }
    VV2_MASK_TABLE[index] = (unsigned char)mask;
    vv2_mask_sidecar_save();
    return 1;
}

/* A VILLAGER'S SEX CHANGED (native/shared/sex_change.h): `record` live with
   the new sex, `before` a copy as it was.  The mask stays theirs.  The
   identity holds the sex, so the village sync would take them for a new
   occupant of their record and drop the mask: the record's roster entry, its
   stable part (so a later rename is still told as one) and the identity its
   mask was stored with take the new identity now, and the file is written
   under it.  The pair is kept for the slot too, for a file read later in this
   session.  1 when anything was carried. */
int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    const unsigned char *now = (const unsigned char *)record;
    unsigned int from, to, was;
    int index, carried;
    if (game != 2 || record == NULL || before == NULL) {
        return 0;
    }
    vv2_sex_base = *(unsigned char **)(UINT_PTR)0x00499F24u;
    was = vv2_record_identity((const unsigned char *)before);
    carried = vv_sex_changed_note(slot, now, (const unsigned char *)before, VV2_RECORD_COUNT, vv2_sex_record,
                                  vv2_sex_present, vv2_record_identity, &from, &to);
    index = vv2_story_index((void *)record);
    /* The record itself is the villager: no guess, so this is done even when another villager still
       carries the old identity (the pair is then not kept). */
    if (g_vv2_have_roster && slot >= 1 && slot == g_vv2_slot && index >= 0 && g_vv2_roster[index] == was) {
        g_vv2_roster[index] = vv2_record_identity(now);
        g_vv2_stable[index] = vv2_record_stable(now);
        if (g_vv2_mask_id[index] == was) {
            g_vv2_mask_id[index] = g_vv2_roster[index];
        }
        (void)vv2_mask_sidecar_save();
        carried = 1;
    }
    return carried;
}

/* Choose Time Skip Amount (the Story DLL drives it): one step of the Time
   Warp above, at most the years one Time Warp buys at the current speed.
   The game's villager tick (the catch-up loop that replays the new age
   units) rewrites every living record's marker (+0x528) each time it runs,
   so a marker that moved off the value the step left is the sign that it
   has replayed the step.  The world is [0x4997BC], the context the Time
   Warp is handed (its pool at +0x305A4, its speed at +0x2EB08). */
#define VV2_TS_WORLD_GLOBAL 0x004997BCu
static int vv2_skip_watch = -1;
static int vv2_skip_mark;

static unsigned char *vv2_skip_record(int i) {
    unsigned char *world = *(unsigned char **)(UINT_PTR)VV2_TS_WORLD_GLOBAL;
    unsigned char *base = world != NULL ? *(unsigned char **)(world + VV2_TW_RECORD_POOL_OFFSET) : NULL;
    return base != NULL ? base + (size_t)i * VV2_RECORD_STRIDE : NULL;
}

static int __stdcall vv2_story_time_skip_step(int years) {
    unsigned char *world = *(unsigned char **)(UINT_PTR)VV2_TS_WORLD_GLOBAL;
    unsigned char *base;
    int speed, step, i;
    int now, clock_before;
    if (world == NULL || years <= 0) {
        return 0;
    }
    base = *(unsigned char **)(world + VV2_TW_RECORD_POOL_OFFSET);
    speed = *(int *)(world + VV2_TW_SPEED_OFFSET);
    step = vv2_time_warp_years(speed);
    if (step <= 0) {
        return -1;                     /* paused, or a speed we do not know */
    }
    if (step > years) {
        step = years;
    }
    now = vv2_log_now();
    clock_before = vv2_log_world_clock(now);
    if (vv2_time_warp_apply(base, speed, step) <= 0) {
        return 0;
    }
    /* Each step is one Time Warp: one "Time warp" record. */
    vv2_log_time_warp(step, speed, clock_before, vv2_log_world_clock(now), "Choose Time Skip Amount");
    vv2_skip_watch = -1;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        unsigned char *record = base + (size_t)i * VV2_RECORD_STRIDE;
        if (record[VV2_ACTIVE_OFFSET] != 0 && vv2_record_eligible(record)) {
            vv2_skip_watch = i;
            vv2_skip_mark = *(int *)(record + VV2_TW_LAST_SEEN_OFFSET);
            break;
        }
    }
    return step;
}

static int __stdcall vv2_story_time_skip_settled(void) {
    unsigned char *record = vv2_skip_watch >= 0 ? vv2_skip_record(vv2_skip_watch) : NULL;
    if (record == NULL) {
        return 1;
    }
    return record[VV2_ACTIVE_OFFSET] == 0 || !vv2_record_eligible(record)
        || *(int *)(record + VV2_TW_LAST_SEEN_OFFSET) != vv2_skip_mark;
}

/* Whether the game's clock runs (a known speed, not paused): only that time
   counts toward the time skip's replay wait (native/shared/story_bridge.h). */
static int __stdcall vv2_story_time_skip_running(void) {
    unsigned char *world = *(unsigned char **)(UINT_PTR)VV2_TS_WORLD_GLOBAL;
    return world != NULL && vv2_time_warp_years(*(int *)(world + VV2_TW_SPEED_OFFSET)) > 0;
}

static const vvfp_story_host *vvfp_story_host_table(void) {
    static const vvfp_story_host host = {
        sizeof(vvfp_story_host), vv2_story_slot, vv2_story_mask_get, vv2_story_mask_set, NULL,
        vv2_story_time_skip_step, vv2_story_time_skip_settled, vv2_story_time_skip_running,
        itk_story_arming, itk_story_on_its_way
    };
    return &host;
}


/* Earlier VV2 mask builds bundled four distinct 320x440 atlases. Those exact
   files are the only existing files this migration is allowed to replace.
   Geometry alone is not
   enough: a player may have supplied their own 320x440 art, so the file must
   also match one of the exact repository-bundled SHA-256 identities. */
#define VV2_LEGACY_ATLAS_WIDTH  320
#define VV2_LEGACY_ATLAS_HEIGHT 440
static const DWORD VV2_LEGACY_ATLAS_SIZES[] = {
    64965, 64852, 78917, 79105
};
static const char *const VV2_LEGACY_ATLAS_SHA256[] = {
    "CAE2F56C58D504EB26AD8AA9772A92F616D8CD26B546EE1091D889A19F616FB4",
    "10819268622323D4B289CB27A35BFA4B1398AC149A55399AE627AA4CBB4EA57C",
    "1D2CC1CB3230E59A66D847DAB2EF482075DA538357CCBCAF97A121705CC09E81",
    "3CE015BA025BF847C65FB0389016658E7D624AFA2038A3AAD7C1530367FE8AC7"
};

static unsigned int vv2_hex_nibble(char value) {
    if (value >= '0' && value <= '9') return (unsigned int)(value - '0');
    if (value >= 'A' && value <= 'F') return (unsigned int)(value - 'A' + 10);
    if (value >= 'a' && value <= 'f') return (unsigned int)(value - 'a' + 10);
    return 0x100;
}

static int vv2_digest_matches(const BYTE *digest, const char *expected) {
    unsigned int i, high, low;
    for (i = 0; i < 32; ++i) {
        high = vv2_hex_nibble(expected[i * 2]);
        low = vv2_hex_nibble(expected[i * 2 + 1]);
        if (high > 0xF || low > 0xF || digest[i] != (BYTE)((high << 4) | low)) {
            return 0;
        }
    }
    return 1;
}

static DWORD vv2_be32(const BYTE *value) {
    return ((DWORD)value[0] << 24) | ((DWORD)value[1] << 16)
        | ((DWORD)value[2] << 8) | (DWORD)value[3];
}

static int vv2_legacy_atlas_identity(const wchar_t *filename) {
    static const BYTE png_signature[8] = {
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A
    };
    HANDLE file = INVALID_HANDLE_VALUE;
    LARGE_INTEGER file_size;
    HCRYPTPROV provider = 0;
    HCRYPTHASH hash = 0;
    BYTE header[24];
    BYTE buffer[4096];
    BYTE digest[32];
    DWORD got, digest_length;
    unsigned int i;
    int known_size = 0;
    int legacy = 0;

    file = CreateFileW(filename, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                        FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) return 0;
    if (!GetFileSizeEx(file, &file_size) || file_size.HighPart != 0) goto done;
    for (i = 0; i < sizeof(VV2_LEGACY_ATLAS_SIZES) / sizeof(VV2_LEGACY_ATLAS_SIZES[0]); ++i) {
        if (file_size.LowPart == VV2_LEGACY_ATLAS_SIZES[i]) {
            known_size = 1;
            break;
        }
    }
    if (!known_size) goto done;
    if (!ReadFile(file, header, sizeof(header), &got, NULL) || got != sizeof(header)) goto done;
    if (memcmp(header, png_signature, sizeof(png_signature)) != 0
        || memcmp(header + 12, "IHDR", 4) != 0
        || vv2_be32(header + 16) != VV2_LEGACY_ATLAS_WIDTH
        || vv2_be32(header + 20) != VV2_LEGACY_ATLAS_HEIGHT) {
        goto done;
    }
    if (!CryptAcquireContextA(&provider, NULL, NULL, PROV_RSA_AES, CRYPT_VERIFYCONTEXT)) goto done;
    if (!CryptCreateHash(provider, CALG_SHA_256, 0, 0, &hash)) goto done;
    if (!CryptHashData(hash, header, sizeof(header), 0)) goto done;
    for (;;) {
        if (!ReadFile(file, buffer, sizeof(buffer), &got, NULL)) goto done;
        if (got == 0) break;
        if (!CryptHashData(hash, buffer, got, 0)) goto done;
    }
    digest_length = sizeof(digest);
    if (!CryptGetHashParam(hash, HP_HASHVAL, digest, &digest_length, 0)
        || digest_length != sizeof(digest)) goto done;
    for (i = 0; i < sizeof(VV2_LEGACY_ATLAS_SHA256) / sizeof(VV2_LEGACY_ATLAS_SHA256[0]); ++i) {
        if (vv2_digest_matches(digest, VV2_LEGACY_ATLAS_SHA256[i])) {
            legacy = 1;
            break;
        }
    }
done:
    if (hash != 0) CryptDestroyHash(hash);
    if (provider != 0) CryptReleaseContext(provider, 0);
    CloseHandle(file);
    return legacy;
}

/* GAME START.  "VVFP Startup.dll" calls this from the executable's call of
   WinMain -- the game's own thread, outside the loader lock, before the
   game has a window, a village or a save slot -- so every runtime
   companion is loaded and its detours written before the title screen, the
   slot menu and the first load-time catch-up.  Only loads and installs:
   nothing here reads or writes the game's data or calls a game routine.
   The ticks stay on Vv2MaskSweep; every bridge is install-once, so the
   later calls from Vv2ExtractAtlas and the sweep are no-ops for the
   installs.  `game` is the executable's own number (2); `shipped` is
   this build's companion bits (native/shared/startup_companions.h). */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)game;
    vvfp_startup_note_shipped(shipped);   /* every bridge loads only what this build ships */
    VVFP_STARTUP_GUARDED(itk_install(&VV2_ITK));     /* bought island events keep the natural timer */
    VVFP_STARTUP_GUARDED(vvfp_pathfinding_bridge(2));
    VVFP_STARTUP_GUARDED(vvfp_fix_huts_bridge(2));         /* loads and installs Builders and Healers Work First too */
    VVFP_STARTUP_GUARDED(vvfp_lesson_cap_bridge(2));
    VVFP_STARTUP_GUARDED(vvfp_healers_study_bridge(2));
    VVFP_STARTUP_GUARDED(vvfp_story_startup(2));
    VVFP_STARTUP_GUARDED(vvfp_cause_install_once(2));
    VVFP_STARTUP_GUARDED(vvfp_crosscheck_startup(2));   /* the quit check's hook, after the quit save (crosscheck_bridge.h) */
}

/* Self-extract the embedded mask render atlas (RCDATA 5000) to <exe dir>\Images\
   heathen_masks.png if it is missing, or if the existing file is one of the
   exact obsolete 320x440 bundled atlases above.  Current/custom art is left
   untouched.  Uses the EXE's own directory (not cwd), so it works under any
   launch dir / renamed exe.  Called by the exe's init hook BEFORE it loads the
   atlas — at startup, outside the loader lock.  CRT-less (Win32 only).

   It is also where the runtime companions are installed first.  The init hook
   (0x44C5E6) is the tail of the village object's constructor (0x44C1B0,
   reached only from the singleton getter 0x44F4E0), and the catch-up worker
   (0x43B4D0, from 0x43B690) works on that object's villager records, so this
   call precedes the first catch-up of every session.  The compositor's
   Vv2MaskSweep, where the bridges used to run first, need not: the frame
   0x42D2A0 runs the life update (0x42EBBC, which catches up the time that
   passed while the game was closed) ahead of the compositor (0x42FAD0).
   Each bridge installs once; the sweep keeps calling them, a no-op after
   this. */
void __stdcall Vv2ExtractAtlas(void) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    wchar_t tmp[VVFP_PATCHER_FILES_PATH_CAP];
    HRSRC res;
    HGLOBAL h;
    void *p;
    DWORD sz, w;
    HANDLE f;
    BOOL ok;
    BOOL replace_legacy = FALSE;
    vvfp_pathfinding_bridge(2); /* the runtime companions: before the first catch-up */
    vvfp_fix_huts_bridge(2);
    vvfp_lesson_cap_bridge(2);
    vvfp_healers_study_bridge(2);
    vvfp_story_bridge(2);
    vvfp_cause_bridge(2);  /* cause of death companion: once, fail-open */
    /* The game's own Images folder beside the executable: the game's sprite
       loader reads the atlas from there, so it stays in place (not in the
       patcher's folder).  Wide paths, built from the executable's own path
       (native/shared/patcher_files.h), so a game folder the ANSI code page
       cannot spell still gets its atlas; the ".tmp" staging name is built the
       same way, so if either does not fit nothing is written. */
    if (vvfp_game_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, "Images") == 0) return;
    CreateDirectoryW(path, NULL);
    if (vvfp_game_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, "Images\\heathen_masks.png") == 0
        || vvfp_game_file_path_w(tmp, VVFP_PATCHER_FILES_PATH_CAP, "Images\\heathen_masks.png.tmp") == 0) {
        return;
    }
    if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) {
        if (!vv2_legacy_atlas_identity(path)) return;  /* preserve current/custom art */
        replace_legacy = TRUE;
    }
    res = FindResourceA(module_instance, MAKEINTRESOURCEA(5000), RT_RCDATA);
    if (res == NULL) return;
    h = LoadResource(module_instance, res);
    if (h == NULL) return;
    p = LockResource(h);
    sz = SizeofResource(module_instance, res);
    if (p == NULL || sz == 0) return;
    /* Write to a temp file, verify the FULL payload landed, then atomically publish
       via MoveFileExW. A disk-full / short WriteFile therefore never leaves a
       zero-length or truncated heathen_masks.png that the loader would choke on. */
    f = CreateFileW(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) return;         /* can't write -> skip */
    ok = WriteFile(f, p, sz, &w, NULL);
    CloseHandle(f);
    if (!ok || w != sz) { DeleteFileW(tmp); return; }   /* incomplete write -> discard */
    /* Re-check before replacing: if the old file was edited while the resource
       was being prepared, preserve the newly-customized art.  A new file that
       appears during this call is never overwritten because replacement is
       enabled only for the exact legacy identity seen above. */
    if (replace_legacy && !vv2_legacy_atlas_identity(path)) {
        DeleteFileW(tmp);
        return;
    }
    if (!MoveFileExW(tmp, path,
            (replace_legacy ? MOVEFILE_REPLACE_EXISTING : 0) | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileW(tmp);        /* publish failed or lost a race -> clean up */
    }
}

/* Record field offsets + the per-villager cost, hoisted so the chooser (which now
   owns the whole commit) can read/write the record and charge itself.
   (VV2_SEX_OFFSET is already defined above.) */
#define VV2_HEAD_OFFSET         0x548
#define VV2_BODY_OFFSET         0x54C
#define VV2_TECH_BALANCE_OFFSET 0x2EADC
#define VV2_APPEARANCE_COST_DLL 5000

/* Per-villager Change Appearance: the DLL owns the ENTIRE flow — chooser dialog,
   the 5,000-tech charge, the record head/body + .mtab mask writes, and the
   sidecar SAVE — so the exe handler is a trivial one-call bridge that can never
   overrun its fixed 0x100 box (an earlier version that did the save exe-side
   overran the neighbouring handler and crashed).  player = the Detail/Tech player
   object (tech balance at +0x2EADC); record = the villager record base; idx = its
   record index (the .mtab entry).  Returns 1 if a change was applied.  The DLL
   only ever writes its own sidecar file, never the GAME save. */
int __stdcall ShowVV2AppearanceChooser(
    void *player,
    unsigned char *record,
    int idx
) {
    INT_PTR result;
    int *tech;
    int sex, age, h, b, m, orig_head, orig_body, orig_mask, look_was, look_changed, same, gp_open;
    if (player == 0 || record == 0 || idx < 0 || idx >= VV2_MASK_TABLE_BYTES) {
        return 0;
    }
    tech = (int *)((unsigned char *)player + VV2_TECH_BALANCE_OFFSET);
    sex = *(int *)(record + VV2_SEX_OFFSET);
    age = *(int *)(record + VV_AGE_OFFSET);
    h = *(int *)(record + VV2_HEAD_OFFSET);
    b = *(int *)(record + VV2_BODY_OFFSET);
    m = vv2_mask_table_ok() ? VV2_MASK_TABLE[idx] : 0;
    /* VV2 stores sex as 1 (male) or 2 (female); the stock renderer branches on
       `sex == 1` (0x4456A3). Match it: sex 1 -> male atlas (0), else female (1). */
    vv2_appearance_sex = (sex == 1) ? 0 : 1;
    vv2_appearance_age = age;
    vv2_appearance_look_offered = vvfp_head_look_find(2, &vv2_appearance_look_api);
    vv2_appearance_look = look_was = vv2_appearance_look_offered
        ? vv2_appearance_look_api.get(2, record) : VVFP_HEAD_LOOK_AUTO;
    vv2_appearance_old = vvfp_head_look_old(vv2_appearance_look, age);
    vv2_appearance_head = (h >= 0 && h < VV2_APPEARANCE_COUNT) ? h : 0;
    vv2_appearance_body = (b >= 0 && b < VV2_APPEARANCE_COUNT) ? b : 0;
    vv2_appearance_mask = (m >= 0 && m < VV2_MASK_COUNT) ? m : 0;
    orig_head = vv2_appearance_open_head = vv2_appearance_head;
    orig_body = vv2_appearance_open_body = vv2_appearance_body;
    orig_mask = vv2_appearance_open_mask = vv2_appearance_mask;
    vv2_appearance_open_look = vv2_appearance_look;
    vv2_appearance_record = record;
    vv2_appearance_live = record;
    vv2_appearance_index = idx;
    vv2_appearance_rng = GetTickCount() | 1u;
    vvfp_gp_window_open(&vv2_appearance_gp, 2, record);
    vvfp_skin_window_open(&vv2_appearance_skin, 2, record);
    vv2_appearance_skin_kept = 0;
    gp_open = vv2_appearance_gp.was;

    result = DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(vv2_appearance_look_offered ? IDD_VV2_APPEARANCE_LOOK : IDD_VV2_APPEARANCE),
        GetForegroundWindow(),
        vv2_appearance_dialog,
        0
    );
    if (result != 1) {
        return 0;
    }
    look_changed = vv2_appearance_look_offered && vv2_appearance_look != look_was;
    same = vv2_appearance_head == orig_head && vv2_appearance_body == orig_body && vv2_appearance_mask == orig_mask;
    /* OK with nothing actually changed: write nothing, charge nothing. */
    if (same && !look_changed && (vv2_appearance_gp.was != gp_open || vv2_appearance_skin_kept)) {
        return 0;               /* only the gender presentation or the skin tone, kept on OK and free */
    }
    if (same && !look_changed) {
        ShowVV2UpgradeResult(VV2_ACT_DETAIL_APPEARANCE, VV2_RES_NO_CHANGE, 0, 0, 0, 0);
        return 0;
    }
    /* The head field is hereditary, so changing it affects descendants.  Warn and
       let the player back out with no write and no charge. */
    if (vv2_appearance_head != orig_head) {
        if (MessageBoxA(
                GetForegroundWindow(),
                "Warning: This will change the villager's head genetics.",
                "Villager Upgrades",
                MB_OKCANCEL | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND
            ) != IDOK) {
            return 0;
        }
    }
    if (*tech < vvfp_story_price(2, VV2_APPEARANCE_COST_DLL)) {
        ShowVV2UpgradeResult(VV2_ACT_DETAIL_APPEARANCE, VV2_RES_INSUFFICIENT, 0, 0, 0, 0);
        return 0;
    }
    /* The head look (VVFP Head Look.dll's own file) is the one step that can fail: kept first, so a
       failure changes and charges nothing.  It costs what any change costs, alone too. */
    if (look_changed && !vv2_appearance_look_api.set(2, record, vv2_appearance_look)) {
        MessageBoxA(GetForegroundWindow(),
            "The head look could not be kept: the patcher's file for this save could not be written. "
            "Nothing was changed and no tech points have been deducted.",
            "Villager Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    *tech -= vvfp_story_price(2, VV2_APPEARANCE_COST_DLL);
    if (same) {
        return 1;
    }
    *(int *)(record + VV2_HEAD_OFFSET) = vv2_appearance_head;
    *(int *)(record + VV2_BODY_OFFSET) = vv2_appearance_body;
    if (vv2_mask_table_ok()) VV2_MASK_TABLE[idx] = (unsigned char)vv2_appearance_mask;
    vv2_mask_sidecar_save();   /* persist the mask table right after committing */
    vv_log_appearance_mask(2, record, h, b, vv2_mask_table_ok() ? orig_mask : -1, vv2_appearance_head,
                           vv2_appearance_body, vv2_mask_table_ok() ? vv2_appearance_mask : -1);
    return 1;
}

/* ---- Change Appearance for All (214): per-sex Head/Body/Mask + distribution
   + village-wide single mask, applied across every villager record. ---- */

#define IDD_VV2_APPEARANCE_ALL 214
#define VV2_SEX_OFFSET   0x538   /* 1 = male, 2 = female */
#define VV2_HEAD_OFFSET  0x548
#define VV2_BODY_OFFSET  0x54C

/* preview control ids: [sex][kind] kind 0=body,1=head,2=mask; sex 0=male,1=female */
static const int caf_preview_id[2][3] = {
    { 3201, 3202, 3203 }, { 3204, 3205, 3206 }
};

/* selector state; -1 = "No change" (default), so an untouched selector writes
   nothing.  head/body: 0..29.  mask: 0=None..5=Chief. */
static int caf_body[2], caf_head[2], caf_mask[2];
static int caf_dist;      /* 0 Off, 1 VV5, 2 Random(all5+none), 3 Equal, 4 Random(all5) */
static int caf_village;   /* -1 Off, else 0=None..5=Chief (table value) */
static int caf_head_mode; /* 0 Off, 1 Random(by gender), 2..6 = All Black/Brown/Red/Blonde/Other */
static int caf_body_mode; /* 0 Off, 1 Random(by gender) */

/* Village-wide head hair-colour buckets: head INDICES per gender per colour.
   [0]=male [1]=female; colours 0 Black,1 Brown,2 Red,3 Blonde,4 Other. Bucketed
   from the head-atlas hair band; adjust an index if any head is miscategorised. */
#define VV2_HAIR_MAX 7
static const unsigned char caf_hair[2][5][VV2_HAIR_MAX] = {
    { /* male */
        { 0, 1, 2, 3, 4, 6, 8 },       /* Black  */
        { 9, 11, 12, 13, 19, 20, 22 }, /* Brown  */
        { 10, 15, 16, 17, 18, 0, 0 },  /* Red    */
        { 14, 21, 23, 24, 25, 27, 28 },/* Blonde */
        { 5, 7, 26, 29, 0, 0, 0 },     /* Other  */
    },
    { /* female */
        { 0, 1, 2, 5, 6, 8, 9 },       /* Black  */
        { 4, 11, 12, 14, 20, 21, 0 },  /* Brown  */
        { 10, 16, 17, 18, 19, 0, 0 },  /* Red    */
        { 22, 23, 24, 25, 26, 27, 28 },/* Blonde */
        { 3, 7, 13, 15, 29, 0, 0 },    /* Other  */
    }
};
static const unsigned char caf_hair_n[2][5] = {
    { 7, 7, 5, 7, 4 },   /* male   counts */
    { 7, 6, 5, 7, 5 }    /* female counts */
};

static unsigned int caf_rng;
static unsigned int caf_rand(void) {
    caf_rng ^= caf_rng << 13; caf_rng ^= caf_rng >> 17; caf_rng ^= caf_rng << 5;
    return caf_rng;
}

/* Change Appearance's "Head by hair colour" (colour 0 Black .. 4 Other): a head of the villager's sex from
   the colour groups above, another one than now when the group has one. */
static int vv2_appearance_hair_head(int colour) {
    return vvfp_ax_pick_from(&vv2_appearance_rng, caf_hair[vv2_appearance_sex][colour],
                             caf_hair_n[vv2_appearance_sex][colour], vv2_appearance_head);
}

/* The Head look rows ([0] men, [1] women) and Reset to original (native/shared/appearance_extras.h). */
static int caf_look[2];
static int caf_reset;
static vvfp_head_look_api caf_look_api;
static int caf_look_offered;
static const unsigned char *caf_base;      /* the village's records while the window is open */
static vvfp_skin_all caf_skin;             /* the Skin tone list (SKIN_TONE_FOR_ALL_FREE above) */

/* A villager's original look for Reset to original, when known and in this window's ranges. */
static int caf_original(const unsigned char *rec, int *head, int *body, int *mask) {
    return vvfp_original_look(2, rec, head, body, mask) && *head >= 0 && *head < VV2_APPEARANCE_COUNT
        && *body >= 0 && *body < VV2_APPEARANCE_COUNT && *mask >= 0 && *mask < VV2_MASK_COUNT;
}

/* How many active villagers' originals are known and not. */
static void caf_count_originals(const unsigned char *base, int *known, int *unknown) {
    int i, h, b, m;
    const unsigned char *rec = base;
    *known = *unknown = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i, rec += VV2_RECORD_STRIDE) {
        if (rec[VV2_ACTIVE_OFFSET] == 0) continue;
        if (caf_original(rec, &h, &b, &m)) ++*known; else ++*unknown;
    }
}

/* The Head look rows' (and Reset to original's) looks for every active villager, planned before anything
   is written. */
static void caf_plan_looks(const unsigned char *base, vvfp_ax_look_plan *plan) {
    int i, h, b, m;
    const unsigned char *rec = base;
    plan->count = 0;
    if (!caf_look_offered) return;
    for (i = 0; i < VV2_RECORD_COUNT; ++i, rec += VV2_RECORD_STRIDE) {
        if (rec[VV2_ACTIVE_OFFSET] == 0) continue;
        vvfp_ax_look_plan_add(plan, &caf_look_api, 2, rec, caf_look[*(const int *)(rec + VV2_SEX_OFFSET) == 1 ? 0 : 1],
                              caf_reset && caf_original(rec, &h, &b, &m), &caf_rng);
    }
}

/* The Skin tone list's tones (and Reset to original's birth tones) for every active villager, planned before
   anything is written. */
static void caf_plan_skins(const unsigned char *base, vvfp_skin_all *plan) {
    int i, h, b, m;
    const unsigned char *rec = base;
    plan->count = 0;
    for (i = 0; i < VV2_RECORD_COUNT; ++i, rec += VV2_RECORD_STRIDE) {
        if (rec[VV2_ACTIVE_OFFSET] == 0) continue;
        vvfp_skin_all_plan_reset(plan, 2, rec, &caf_rng, caf_reset && caf_original(rec, &h, &b, &m));
    }
}

/* Draw one selector preview: sex-appropriate strip, or "No change" when idx<0. */
static void caf_draw(DRAWITEMSTRUCT *item, int sex, int kind, int idx) {
    if (idx < 0) {
        vv2_draw_label(item, vvfp_tr("vvfp.origins/vv2_origins_icons.caf_draw.s0","No change",0));
        return;
    }
    if (kind == 2) {
        if (idx == 0) {
            vv2_draw_label(item, vvfp_tr("vvfp.origins/vv2_origins_icons.caf_draw.s1","(none)",0));
        } else {
            vv2_appearance_draw(item, IDB_MASK, idx);
        }
    } else if (kind == 1) {
        vv2_appearance_draw(item, sex ? IDB_HEAD_F_YOUNG : IDB_HEAD_M_YOUNG, idx);
    } else {
        vv2_appearance_draw(item, sex ? IDB_BODY_F : IDB_BODY_M, idx);
    }
}

/* cycle a selector value; -1 (No change) is one position before 0, count is the
   number of real options (30 for head/body, 6 for mask). */
static int caf_cycle(int value, int count, int delta) {
    value += delta;
    if (value < -1) value = count - 1;
    if (value >= count) value = -1;
    return value;
}

/* The 10 "mask for everyone" radios form ONE mutually-exclusive choice spread
   across two visual boxes: 3230 Off, 3231 VV5, 3232 Random, 3233 Equal, and
   3241..3246 = single mask None/Blue/Orange/Red/Purple/Chief. */
/* The three override groups (Masks / Heads / Bodies).  Each is one mutually-
   exclusive radio set; Off = use the per-sex cyclers, any other option overrides
   them.  Mask spans two visual boxes (distribution + single colour). */
static const int caf_mask_radio[11] = {
    3230, 3231, 3232, 3234, 3233, 3241, 3242, 3243, 3244, 3245, 3246
};
static const int caf_head_radio[7] = { 3250, 3251, 3252, 3253, 3254, 3255, 3256 };
static const int caf_body_radio[2] = { 3260, 3261 };
/* the four per-sex cycler buttons to grey when a group's override is active:
   male <, male >, female <, female > */
static const int caf_mask_cyc[4] = { 3213, 3223, 3216, 3226 };
static const int caf_head_cyc[4] = { 3212, 3222, 3215, 3225 };
static const int caf_body_cyc[4] = { 3211, 3221, 3214, 3224 };

/* Enforce single-select across `radios`, and grey the four per-sex cyclers when
   an override (anything but `off_id`) is chosen — so a per-sex selector and a
   village-wide override for the same part can never both apply.  `preview_col`
   (0 body / 1 head / 2 mask) + `slots` = the per-sex values to clear/repaint. */
static void caf_set_group(HWND w, const int *radios, int n, int selected,
                          int off_id, const int *cyc, int *slots, int preview_col) {
    int i, off = (selected == off_id);
    for (i = 0; i < n; ++i)
        CheckDlgButton(w, radios[i], radios[i] == selected ? BST_CHECKED : BST_UNCHECKED);
    for (i = 0; i < 4; ++i) EnableWindow(GetDlgItem(w, cyc[i]), off);
    if (!off) {                               /* override wins: clear the per-sex pair */
        slots[0] = slots[1] = -1;
        vv2_appearance_repaint(w, caf_preview_id[0][preview_col]);
        vv2_appearance_repaint(w, caf_preview_id[1][preview_col]);
    }
}
static void caf_set_mask_mode(HWND w, int sel) {
    caf_set_group(w, caf_mask_radio, 11, sel, 3230, caf_mask_cyc, caf_mask, 2);
}
static void caf_set_head_mode(HWND w, int sel) {
    caf_set_group(w, caf_head_radio, 7, sel, 3250, caf_head_cyc, caf_head, 1);
}
static void caf_set_body_mode(HWND w, int sel) {
    caf_set_group(w, caf_body_radio, 2, sel, 3260, caf_body_cyc, caf_body, 0);
}

/* Every control to its start: the window opening, and Undo changes. */
static void caf_start(HWND w) {
    int s, k;
    caf_body[0] = caf_head[0] = caf_mask[0] = -1;
    caf_body[1] = caf_head[1] = caf_mask[1] = -1;
    caf_reset = 0;
    caf_set_head_mode(w, 3250);   /* defaults: all three groups Off */
    caf_set_body_mode(w, 3260);
    caf_set_mask_mode(w, 3230);
    vvfp_ax_look_rows_init(w, caf_look_offered, caf_look);
    vvfp_skin_all_start(w, &caf_skin);
    for (s = 0; s < 2; ++s)
        for (k = 0; k < 3; ++k) vv2_appearance_repaint(w, caf_preview_id[s][k]);
}

static INT_PTR CALLBACK caf_dialog(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(w, msg, wp, lp, &vk_handled)) {
        return vk_handled;
    }
    (void)lp;
    if (msg == WM_INITDIALOG) {
        vvfp_story_relabel(2, w);     /* "OK deducts 0 tech points" */
        caf_start(w);
        vv2_surface_dialog(w);
        return TRUE;
    } else if (msg == WM_DRAWITEM) {
        DRAWITEMSTRUCT *item = (DRAWITEMSTRUCT *)lp;
        int s, k;
        for (s = 0; s < 2; ++s) {
            for (k = 0; k < 3; ++k) {
                if ((int)item->CtlID == caf_preview_id[s][k]) {
                    int v = k == 0 ? caf_body[s] : k == 1 ? caf_head[s] : caf_mask[s];
                    caf_draw(item, s, k, v);
                    return TRUE;
                }
            }
        }
    } else if (msg == WM_COMMAND) {
        unsigned int cmd = LOWORD(wp);
        if (cmd >= 3211 && cmd <= 3226) {
            int prev = cmd <= 3216;                 /* 3211-3216 prev, 3221-3226 next */
            int base = prev ? 3211 : 3221;
            int s = (cmd - base) / 3;               /* 0 male, 1 female */
            int k = (cmd - base) % 3;               /* 0 body,1 head,2 mask */
            int count = (k == 2) ? VV2_MASK_COUNT : VV2_APPEARANCE_COUNT;
            int *slot = k == 0 ? &caf_body[s] : k == 1 ? &caf_head[s] : &caf_mask[s];
            *slot = caf_cycle(*slot, count, prev ? -1 : 1);
            vv2_appearance_repaint(w, caf_preview_id[s][k]);
            return TRUE;
        }
        if ((cmd >= 3230 && cmd <= 3234) || (cmd >= 3241 && cmd <= 3246)) {
            caf_set_mask_mode(w, (int)cmd);   /* one exclusive mask choice */
            return TRUE;
        }
        if (vvfp_ax_look_rows_command(cmd, caf_look)) return TRUE;
        if (vvfp_skin_all_command(w, &caf_skin, cmd, HIWORD(wp))) return TRUE;
        if (cmd == VVFP_AX_UNDO) { caf_start(w); return TRUE; }
        if (cmd == VVFP_AX_RESET) {
            int known, unknown;
            caf_count_originals(caf_base, &known, &unknown);
            if (vvfp_ax_reset_all_ask(w, "Change Appearance for All", known, unknown, caf_skin.offered)) caf_reset = 1;
            return TRUE;
        }
        if (cmd >= 3250 && cmd <= 3256) { caf_set_head_mode(w, (int)cmd); return TRUE; }
        if (cmd >= 3260 && cmd <= 3261) { caf_set_body_mode(w, (int)cmd); return TRUE; }
        if (cmd == IDOK) {
            int r;
            caf_dist = 0;
            caf_village = -1;
            if (IsDlgButtonChecked(w, 3231)) caf_dist = 1;        /* VV5-style */
            else if (IsDlgButtonChecked(w, 3232)) caf_dist = 2;   /* Random (All 5 + No Mask) */
            else if (IsDlgButtonChecked(w, 3234)) caf_dist = 4;   /* Random (All 5) */
            else if (IsDlgButtonChecked(w, 3233)) caf_dist = 3;   /* Equal */
            else for (r = 0; r < 6; ++r)                          /* single mask 0..5 */
                if (IsDlgButtonChecked(w, 3241 + r)) { caf_village = r; break; }
            /* Heads: 3250 Off..3256 Other -> mode 0..6.  Bodies: Off/Random. */
            caf_head_mode = 0;
            for (r = 0; r < 7; ++r)
                if (IsDlgButtonChecked(w, 3250 + r)) { caf_head_mode = r; break; }
            caf_body_mode = IsDlgButtonChecked(w, 3261) ? 1 : 0;
            /* an active override ignores the matching per-sex cyclers */
            if (caf_dist != 0 || caf_village >= 0) caf_mask[0] = caf_mask[1] = -1;
            if (caf_head_mode != 0) caf_head[0] = caf_head[1] = -1;
            if (caf_body_mode != 0) caf_body[0] = caf_body[1] = -1;
            EndDialog(w, 1);
            return TRUE;
        }
        if (cmd == IDCANCEL) { EndDialog(w, 0); return TRUE; }
    } else if (msg == WM_CLOSE) {
        EndDialog(w, 0);
        return TRUE;
    }
    return FALSE;
}

/* Fisher-Yates shuffle of an int array using caf_rand. */
static void caf_shuffle(int *a, int n) {
    int i, j, t;
    for (i = n - 1; i > 0; --i) {
        j = (int)(caf_rand() % (unsigned int)(i + 1));
        t = a[i]; a[i] = a[j]; a[j] = t;
    }
}

/* Apply the current selectors to every active villager record.  Order: per-sex
   Head/Body/Mask first, then a distribution preset (overrides masks), then a
   village-wide single mask (final override) — so leaving the later groups Off
   makes the per-sex selectors authoritative. */
/* The random/distribution selectors must be planned before the no-op gate:
   otherwise a one-villager village can randomly receive its current value and
   still be charged.  The plan is also the only source used by the write pass,
   so the exact values compared here are the exact values applied below. */
static int caf_plan_head[VV2_RECORD_COUNT];
static int caf_plan_body[VV2_RECORD_COUNT];
static int caf_plan_mask[VV2_RECORD_COUNT];

static void vv2_caf_build_plan(unsigned char *base, int mask_ok,
                               int *idx, int *sexof, int *count) {
    unsigned char *rec = base;
    int n = 0, i;
    for (i = 0; i < VV2_RECORD_COUNT; ++i) {
        caf_plan_head[i] = -1;
        caf_plan_body[i] = -1;
        caf_plan_mask[i] = -1;
    }
    for (i = 0; i < VV2_RECORD_COUNT; ++i, rec += VV2_RECORD_STRIDE) {
        int s;
        if (rec[VV2_ACTIVE_OFFSET] == 0) continue;
        s = (*(int *)(rec + VV2_SEX_OFFSET) == 1) ? 0 : 1;
        idx[n] = i;
        sexof[n] = s;
        ++n;
        if (caf_reset) {          /* Reset to original first; every other choice is applied over it */
            int h, b, m;
            if (caf_original(rec, &h, &b, &m)) {
                caf_plan_head[i] = h;
                caf_plan_body[i] = b;
                if (mask_ok) caf_plan_mask[i] = m;
            }
        }
        if (caf_head[s] >= 0) caf_plan_head[i] = caf_head[s];
        if (caf_body[s] >= 0) caf_plan_body[i] = caf_body[s];
        if (mask_ok && caf_mask[s] >= 0) caf_plan_mask[i] = caf_mask[s];
    }
    if (caf_head_mode != 0) {
        for (i = 0; i < n; ++i) {
            int s = sexof[i], h;
            if (caf_head_mode == 1) {
                h = (int)(caf_rand() % (unsigned)VV2_APPEARANCE_COUNT);
            } else {
                int c = caf_head_mode - 2;
                h = caf_hair[s][c][caf_rand() % caf_hair_n[s][c]];
            }
            caf_plan_head[idx[i]] = h;
        }
    }
    if (caf_body_mode == 1) {
        for (i = 0; i < n; ++i)
            caf_plan_body[idx[i]] =
                (int)(caf_rand() % (unsigned)VV2_APPEARANCE_COUNT);
    }
    if (caf_dist == 1 && mask_ok) {
        int order[VV2_RECORD_COUNT], k;
        static const int tier_mask[4] = { 5, 4, 3, 2 };
        static const int tier_cap[4]  = { 1, 4, 7, 10 };
        int t, cursor = 0;
        for (k = 0; k < n; ++k) order[k] = idx[k];
        caf_shuffle(order, n);
        for (k = 0; k < n; ++k) caf_plan_mask[order[k]] = 1;
        for (t = 0; t < 4 && cursor < n; ++t) {
            int c;
            for (c = 0; c < tier_cap[t] && cursor < n; ++c, ++cursor)
                caf_plan_mask[order[cursor]] = tier_mask[t];
        }
    } else if (caf_dist == 2 && mask_ok) {
        for (i = 0; i < n; ++i)
            caf_plan_mask[idx[i]] = (int)(caf_rand() % 6u);
    } else if (caf_dist == 4 && mask_ok) {
        for (i = 0; i < n; ++i)
            caf_plan_mask[idx[i]] = (int)(1u + caf_rand() % 5u);
    } else if (caf_dist == 3 && mask_ok) {
        int order[VV2_RECORD_COUNT], males[VV2_RECORD_COUNT];
        int females[VV2_RECORD_COUNT], nm = 0, nf = 0, k, o = 0;
        for (k = 0; k < n; ++k) {
            if (sexof[k]) females[nf++] = idx[k];
            else males[nm++] = idx[k];
        }
        caf_shuffle(males, nm);
        caf_shuffle(females, nf);
        {
            int a = 0, b = 0;
            while (a < nm || b < nf) {
                if (a < nm) order[o++] = males[a++];
                if (b < nf) order[o++] = females[b++];
            }
        }
        for (k = 0; k < n; ++k)
            caf_plan_mask[order[k]] = (k % 5) + 1;
    }
    if (caf_village >= 0 && mask_ok) {
        for (i = 0; i < n; ++i) caf_plan_mask[idx[i]] = caf_village;
    }
    *count = n;
}

/* Compare the materialized result, not merely selector presence. */
static int vv2_caf_record_needs_change(const unsigned char *rec, int index,
                                       int sex, int mask_ok) {
    (void)sex;
    if (caf_plan_head[index] >= 0 &&
        *(const int *)(rec + VV2_HEAD_OFFSET) != caf_plan_head[index]) {
        return 1;
    }
    if (caf_plan_body[index] >= 0 &&
        *(const int *)(rec + VV2_BODY_OFFSET) != caf_plan_body[index]) {
        return 1;
    }
    if (mask_ok && caf_plan_mask[index] >= 0 &&
        VV2_MASK_TABLE[index] != (unsigned char)caf_plan_mask[index]) {
        return 1;
    }
    return 0;
}

/* Returns the number of distinct active records for which at least one selected
   operation would change a value (0 = no mutation, so the caller must not
   charge). */
static int vv2_apply_caf(unsigned char *base) {
    int idx[VV2_RECORD_COUNT];       /* active record indices */
    int sexof[VV2_RECORD_COUNT];     /* 0 male, 1 female (parallel to idx) */
    int n = 0, affected = 0, mask_ok, mask_requested, i, old_head, old_body, old_mask;
    unsigned char *rec = base;
    if (base == 0) {
        return 0;
    }
    mask_requested = (caf_mask[0] >= 0 || caf_mask[1] >= 0 ||
                      caf_dist != 0 || caf_village >= 0 || caf_reset);
    mask_ok = mask_requested && vv2_mask_table_ok();
    /* Materialize the final values once, then count only records whose stored
       head/body/table value differs from that exact plan. */
    vv2_caf_build_plan(base, mask_ok, idx, sexof, &n);
    for (i = 0; i < n; ++i) {
        rec = base + idx[i] * VV2_RECORD_STRIDE;
        if (vv2_caf_record_needs_change(rec, idx[i], sexof[i], mask_ok))
            ++affected;
    }
    if (affected == 0) {
        return 0;
    }
    for (i = 0; i < n; ++i) {
        rec = base + idx[i] * VV2_RECORD_STRIDE;
        if (!vv2_caf_record_needs_change(rec, idx[i], sexof[i], mask_ok)) continue;
        old_head = *(int *)(rec + VV2_HEAD_OFFSET);
        old_body = *(int *)(rec + VV2_BODY_OFFSET);
        old_mask = vv2_mask_table_ok() ? VV2_MASK_TABLE[idx[i]] : -1;
        if (caf_plan_head[idx[i]] >= 0)
            *(int *)(rec + VV2_HEAD_OFFSET) = caf_plan_head[idx[i]];
        if (caf_plan_body[idx[i]] >= 0)
            *(int *)(rec + VV2_BODY_OFFSET) = caf_plan_body[idx[i]];
        if (mask_ok && caf_plan_mask[idx[i]] >= 0)
            VV2_MASK_TABLE[idx[i]] = (unsigned char)caf_plan_mask[idx[i]];
        /* Change Appearance for All is logged too (Codex, #558), with the masks. */
        vv_log_appearance_mask(2, rec, old_head, old_body, old_mask, *(int *)(rec + VV2_HEAD_OFFSET),
                               *(int *)(rec + VV2_BODY_OFFSET), old_mask >= 0 ? VV2_MASK_TABLE[idx[i]] : -1);
    }
    return affected;
}

#define VV2_CAF_COST 450000
#define VV2_TECH_BALANCE_OFFSET 0x2EADC   /* int tech-point balance in the player obj */

/* player = the Tech-menu player object (exe passes EDI).  Derives the tech-point
   balance (+0x2EADC) and the certified record array (the stock getter the exe's
   other apply paths use) itself, so the exe dispatch is a one-arg call with no
   handler growth.  On OK — with a real change and enough points — charges 450k,
   applies to all villagers, and persists the mask table to the sidecar. */
int __stdcall ShowVV2AppearanceForAll(void *player) {
    INT_PTR result;
    int changed_head, known, unknown, others, skin_only;
    unsigned char *base;
    int *tech;
    static vvfp_ax_look_plan looks;
    char done[320];
    if (player == 0) return 0;
    tech = (int *)((unsigned char *)player + VV2_TECH_BALANCE_OFFSET);
    base = vv2_record_array();
    if (base == 0) return 0;
    caf_body[0] = caf_head[0] = caf_mask[0] = -1;
    caf_body[1] = caf_head[1] = caf_mask[1] = -1;
    caf_dist = 0;
    caf_village = -1;
    caf_head_mode = 0;
    caf_body_mode = 0;
    caf_rng = GetTickCount() | 1u;
    caf_base = base;
    caf_look_offered = vvfp_head_look_find(2, &caf_look_api);
    vvfp_skin_all_open(&caf_skin, 2);
    vv2_prep_fullscreen();

    result = DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_VV2_APPEARANCE_ALL),
                             GetForegroundWindow(), caf_dialog, 0);
    if (result != 1) return 0;   /* caf_dialog captured the radios before closing */

    /* nothing selected in any of the groups -> no change, no charge (the Skin tone list alone: free) */
    skin_only = caf_body[0] < 0 && caf_head[0] < 0 && caf_mask[0] < 0 &&
        caf_body[1] < 0 && caf_head[1] < 0 && caf_mask[1] < 0 &&
        caf_dist == 0 && caf_village < 0 &&
        caf_head_mode == 0 && caf_body_mode == 0 && !caf_reset &&
        caf_look[0] == VVFP_AX_LEAVE && caf_look[1] == VVFP_AX_LEAVE;
    if (skin_only && !vvfp_skin_all_chosen(&caf_skin)) {
        MessageBoxA(GetForegroundWindow(),
                    "No appearance options were selected. No tech points deducted.",
                    "Change Appearance for All",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }

    if (!(skin_only && SKIN_TONE_FOR_ALL_FREE) && tech && *tech < vvfp_story_price(2, VV2_CAF_COST)) {
        MessageBoxA(GetForegroundWindow(),
                    "Not enough tech points. This upgrade costs 450,000.",
                    "Change Appearance for All",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }

    /* changing a head field rewrites hereditary genetics; warn once for all */
    changed_head = (caf_head[0] >= 0 || caf_head[1] >= 0 || caf_head_mode != 0 || caf_reset);
    if (changed_head) {
        if (MessageBoxA(GetForegroundWindow(),
                "Warning: This will change the head genetics of every villager "
                "of the selected sex, affecting their descendants.\r\n\r\nProceed?",
                "Change Appearance for All",
                MB_OKCANCEL | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND) != IDOK) {
            return 0;
        }
    }

    /* The looks first, in one write: the only step that can fail, so a failure changes nothing. */
    caf_count_originals(base, &known, &unknown);
    caf_plan_looks(base, &looks);
    if (!vvfp_ax_look_plan_commit(&looks, &caf_look_api, 2)) {
        MessageBoxA(GetForegroundWindow(),
                    "The head looks could not be kept: the patcher's file for this save could not be "
                    "written. Nothing was changed and no tech points have been deducted.",
                    "Change Appearance for All",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* The tones right after the looks, in one write; a failure puts the looks back. */
    caf_plan_skins(base, &caf_skin);
    if (!vvfp_skin_all_commit(&caf_skin, 2)) {
        vvfp_ax_look_plan_undo(&looks, &caf_look_api, 2);
        MessageBoxA(GetForegroundWindow(), VVFP_SKIN_ALL_FAILED_TEXT, "Change Appearance for All",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* Apply; charge only if at least one active villager changed (no-op selections / an empty village
       must not deduct 450k). */
    others = vv2_apply_caf(base) + looks.count;
    if (others + caf_skin.count == 0) {
        MessageBoxA(GetForegroundWindow(),
                    "No active villagers matched the selected appearance options. "
                    "No tech points were deducted.",
                    "Change Appearance for All",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (tech && vvfp_skin_all_charges(others, &caf_skin, SKIN_TONE_FOR_ALL_FREE)) {
        *tech -= vvfp_story_price(2, VV2_CAF_COST);
    }
    vv2_mask_sidecar_save();
    vvfp_ax_applied_text(done, others == 0 && SKIN_TONE_FOR_ALL_FREE ? VVFP_SKIN_ALL_FREE_TEXT
                         : "Change Appearance for All applied to every villager.", caf_reset, unknown);
    MessageBoxA(GetForegroundWindow(), done, "Change Appearance for All",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return 1;
}
