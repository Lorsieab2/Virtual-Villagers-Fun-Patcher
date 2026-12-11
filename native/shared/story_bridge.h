/* The Origins companions' side of "Story / Cheat Upgrades".

   "VVFP Story Upgrades.dll" ships only with the Story / Cheat Upgrades row.
   Each game's Origins companion loads it by full path from the executable's
   own directory (never by a bare name), outside DllMain, and asks it to
   install for that game.  It is installed only when EVERY site it writes
   holds exactly the bytes the Origins payload put there; only then does
   VvfpStoryActive answer 1, and only then does this companion show and
   charge 0 for its own upgrades and offer Pick Island Event.  Not shipped
   (the row is off), or refused: nothing changes, the normal prices apply.

   Included once per companion; everything is file-static. */
#ifndef VVFP_STORY_BRIDGE_H
#define VVFP_STORY_BRIDGE_H

#include <windows.h>
#include <string.h>
#include "startup_companions.h" /* only the companions this build ships */
#include "patcher_files.h"       /* the patcher's folder; full-path, wide loads */
#include "vvfp_translate.h"      /* the buttons' and price lines' text in the player's language, by key */
#include "story_layout.h"        /* the story buttons' grid below the menu's rows */

#define VVFP_STORY_DLL "VVFP Story Upgrades.dll"
/* The Pick Island Event button the Tech menu gains while the row is active.
   Clear of every control id the Origins dialogs use (buttons 1000+row,
   badges 1100+row, pickers 2000-2023, bitmaps 3000s). */
#define VVFP_STORY_PICK_ID 4090
/* The Custom Island Event button, beside it. */
#define VVFP_STORY_CUSTOM_ID 4091
/* The Choose Time Skip Amount button (4092 is a button The Lost Children's
   companion adds itself). */
#define VVFP_STORY_TIME_SKIP_ID 4093

/* What the story companion asks of the Origins companion that hosts it: the
   save slot this companion keys its own sidecars by, and its own mask store
   (the Heathen masks are the Origins companion's, never game data).  Each
   Origins companion defines vvfp_story_host_table() after including this
   header. */
typedef struct {
    int size;                                          /* sizeof(vvfp_story_host) */
    int (__stdcall *slot)(void);                       /* 1..5, 0 = no village slot yet */
    int (__stdcall *mask_get)(void *record);           /* 0 = none, 1..5 */
    int (__stdcall *mask_set)(void *record, int mask); /* stored and persisted: 1 */
    void (__stdcall *preferences_changing)(int after); /* NULL, or bracket a likes/dislikes write */
    /* Choose Time Skip Amount: NULL in a companion that does not offer it.
       time_skip_step(years) runs this companion's own Time Warp advance for
       min(years, the years one Time Warp buys at the current speed) and
       returns the years advanced; 0 when there is no village to advance,
       -1 when the game is paused or its speed unknown (nothing changed).
       time_skip_settled() is 1 once the game's own villager tick has run
       since the last step (so its catch-up has replayed that step).
       time_skip_running() is 1 while the game's clock runs (not paused, a
       speed this companion knows): only that time counts toward the
       replay wait's lapse. */
    int (__stdcall *time_skip_step)(int years);
    int (__stdcall *time_skip_settled)(void);
    int (__stdcall *time_skip_running)(void);
    /* Bought island events keep the game's own island-event timer
       (native/shared/island_timer_keep.h): called by an arm with the timer
       and the value about to be written into it.  NULL: nothing kept. */
    void (__stdcall *island_arming)(void *field, unsigned int value);
    /* 1 while a bought island event of this village is on its way: from its
       purchase until the game's trigger delivers it (island_timer_keep.h
       itk_on_its_way), however long the paused Tech screen keeps it due.
       NULL: the Story companion goes by the timer alone. */
    int (__stdcall *island_on_its_way)(void);
} vvfp_story_host;
static const vvfp_story_host *vvfp_story_host_table(void);

/* For the log exporters' "Mask:" line (the owner, 2026-10-06: a villager's
   mask in every villager record and snapshot): the mask this companion keeps
   on `record` -- 0 none, 1 Blue, 2 Orange, 3 Red, 4 Purple, 5 the Tribal
   Chief's -- through the same store the Story companion is given. */
int __stdcall VvfpMaskOf(void *record) {
    const vvfp_story_host *host = vvfp_story_host_table();
    return record != NULL && host->mask_get != NULL ? host->mask_get(record) : 0;
}

typedef int (__stdcall *vvfp_story_install_fn)(int game);
typedef int (__stdcall *vvfp_story_active_fn)(int game);
typedef int (__stdcall *vvfp_story_pick_fn)(int game, HWND owner);
typedef int (__stdcall *vvfp_story_attach_fn)(int game, const vvfp_story_host *host);
typedef void (__stdcall *vvfp_story_charge_fn)(int game);
typedef void (__stdcall *vvfp_story_refused_fn)(int game, const char *reason);

static int vvfp_story_state;     /* 0 = not tried, 1 = loaded, -1 = unavailable */
static vvfp_story_install_fn vvfp_story_install;
static vvfp_story_install_fn vvfp_story_arm;
static vvfp_story_active_fn vvfp_story_active;
static vvfp_story_pick_fn vvfp_story_pick;
static vvfp_story_pick_fn vvfp_story_custom;
/* Choose Time Skip Amount: NULL in a Story DLL older than that upgrade. */
static vvfp_story_pick_fn vvfp_story_time_skip;
static vvfp_story_attach_fn vvfp_story_attach;
/* "Story / Cheat Upgrades cost Tech Points": NULL in a Story DLL older
   than that row (it then never charges). */
static vvfp_story_charge_fn vvfp_story_charge;
static vvfp_story_active_fn vvfp_story_installed;
static vvfp_story_active_fn vvfp_story_event_price;
/* What Choose Time Skip Amount costs (the Time Warp's price, not the Island Event's): NULL in a Story DLL
   older than that upgrade, which never offers the button. */
static vvfp_story_active_fn vvfp_story_time_skip_price;

static int vvfp_story_load(void) {
    HMODULE module;
    if (vvfp_story_state != 0) {
        return vvfp_story_state == 1;
    }
    vvfp_story_state = -1;
    module = vvfp_startup_ships(VVFP_STORY_DLL) ? vvfp_load_patcher_dll(VVFP_STORY_DLL) : NULL;
    if (module == NULL) {
        return 0;                     /* not shipped: the row is off */
    }
    vvfp_story_install = (vvfp_story_install_fn)GetProcAddress(module, "VvfpStoryInstall");
    vvfp_story_arm = (vvfp_story_install_fn)GetProcAddress(module, "VvfpStoryArm");
    vvfp_story_active = (vvfp_story_active_fn)GetProcAddress(module, "VvfpStoryActive");
    vvfp_story_pick = (vvfp_story_pick_fn)GetProcAddress(module, "VvfpStoryPickIslandEvent");
    vvfp_story_custom = (vvfp_story_pick_fn)GetProcAddress(module, "VvfpStoryCustomIslandEvent");
    vvfp_story_time_skip = (vvfp_story_pick_fn)GetProcAddress(module, "VvfpStoryChooseTimeSkip");
    vvfp_story_attach = (vvfp_story_attach_fn)GetProcAddress(module, "VvfpStoryAttachHost");
    vvfp_story_charge = (vvfp_story_charge_fn)GetProcAddress(module, "VvfpStoryCharge");
    vvfp_story_installed = (vvfp_story_active_fn)GetProcAddress(module, "VvfpStoryInstalled");
    vvfp_story_event_price = (vvfp_story_active_fn)GetProcAddress(module, "VvfpStoryEventPrice");
    vvfp_story_time_skip_price = (vvfp_story_active_fn)GetProcAddress(module, "VvfpStoryTimeSkipPrice");
    if (vvfp_story_install == NULL || vvfp_story_arm == NULL || vvfp_story_active == NULL || vvfp_story_pick == NULL
        || vvfp_story_custom == NULL || vvfp_story_attach == NULL) {
        return 0;
    }
    vvfp_story_state = 1;
    return 1;
}

/* Load, hand it this companion's slot and mask store (once), and install
   for `game` -- nothing else: no tick.  What the companion's VvfpStartup
   export runs at game start (from "VVFP Startup.dll", at the executable's
   call of WinMain), before any village exists, so the story detours are in
   place for the first load-time catch-up.  Returns whether it is active. */
static int vvfp_story_startup(int game) {
    static int attached;
    if (!vvfp_story_load()) {
        return 0;
    }
    if (!attached) {
        attached = 1;
        vvfp_story_attach(game, vvfp_story_host_table());
        /* The patcher's "cost Tech Points" row: before the install, so the
           zero prices are never written. */
        if (vvfp_story_charge != NULL && vvfp_startup_known
            && (vvfp_startup_shipped & VVFP_STARTUP_STORY_CHARGES) != 0u) {
            vvfp_story_charge(game);
        }
    }
    return vvfp_story_arm(game) != 0;
}

/* The same (a no-op once game start has made it), then the story
   companion's tick; whether the upgrades are free.  Called every frame from
   the companion's per-frame path. */
static int vvfp_story_bridge(int game) {
    if (!vvfp_story_startup(game)) {
        return 0;
    }
    return vvfp_story_install(game) != 0;
}

/* Whether this game's Origins upgrades cost 0 right now. */
static int vvfp_story_free(int game) {
    return vvfp_story_load() && vvfp_story_active(game) != 0;
}

/* Whether the story buttons are offered: the row is in place, free or
   charged ("cost Tech Points"). */
static int vvfp_story_offered(int game) {
    if (!vvfp_story_load()) {
        return 0;
    }
    return vvfp_story_installed != NULL ? vvfp_story_installed(game) != 0 : vvfp_story_active(game) != 0;
}

/* A story button's label: "<what> (<price> tech points)...", the price
   what the Story DLL charges for it now (0, or the Island Event's).  `what`
   is already the name's own translation; the rest is its own row, asked for
   by key and filled with the same values.  `out` holds VVFP_STORY_LABEL
   bytes: the name (at most 128) and the format (at most 200) always fit. */
#define VVFP_STORY_LABEL 512
static const char *vvfp_story_label_priced(int game, const char *what, char *out, int size,
                                           vvfp_story_active_fn price_of) {
    int price = price_of != NULL ? price_of(game) : 0;
    if (price >= 1000) {
        wsprintfA(out, vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_label_priced.s0",
                               "%s (%d,%03d tech points)...", 200), what, price / 1000, price % 1000);
    } else {
        wsprintfA(out, vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_label_priced.s1",
                               "%s (%d tech points)...", 200), what, price);
    }
    (void)size;
    return out;
}

/* ...an island event button's: the Island Event upgrade's price. */
static const char *vvfp_story_label(int game, const char *what, char *out, int size) {
    return vvfp_story_label_priced(game, what, out, size, vvfp_story_event_price);
}

/* A price as this companion shows and charges it: 0 while the row is active. */
static int vvfp_story_price(int game, int price) {
    return vvfp_story_free(game) ? 0 : price;
}

static const char *vvfp_story_price_text(int game, const char *text) {
    return vvfp_story_free(game) ? "0" : text;
}

/* Rewrite every formatted price ("50,000", "1,000,000") in a static text
   that mentions tech points to "0". */
static void vvfp_story_zero_prices(char *text) {
    char out[512];
    int i = 0, o = 0;
    if (strstr(text, "tech point") == NULL) {
        return;
    }
    while (text[i] != '\0' && o < (int)sizeof(out) - 2) {
        if (text[i] >= '0' && text[i] <= '9') {
            int j = i, comma = 0;
            while ((text[j] >= '0' && text[j] <= '9') || (text[j] == ',' && text[j + 1] >= '0'
                                                          && text[j + 1] <= '9')) {
                comma |= text[j] == ',';
                ++j;
            }
            if (comma) {
                out[o++] = '0';
                i = j;
                continue;
            }
        }
        out[o++] = text[i++];
    }
    out[o] = '\0';
    lstrcpynA(text, out, 512);
}

/* A fixed prompt that names a price ("... for 1,000,000 tech points?"),
   with the price shown as 0 while the row is active.  One buffer: the
   prompts are modal and shown one at a time. */
static const char *vvfp_story_text(int game, const char *text) {
    static char buffer[512];
    if (!vvfp_story_free(game)) {
        return text;
    }
    lstrcpynA(buffer, text, sizeof buffer);
    vvfp_story_zero_prices(buffer);
    return buffer;
}

/* A patcher text set on a window as UTF-16 (vvfp_to_wide), so a translation
   is never read in the ANSI code page. */
static void vvfp_story_set_text(HWND window, const char *text) {
    WCHAR wide[512];
    vvfp_to_wide(text, wide, 512);
    SetWindowTextW(window, wide);
}

/* A price line the Origins dialogs show once its price is 0, in the player's
   language: each line its own row (the dialog's own row is for the real
   price); a line without one stays as it is. */
static const char *vvfp_story_zeroed_text(const char *text) {
    if (lstrcmpA(text, "0 tech points") == 0) {
        return vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_zeroed_text.s0", text, 200);
    }
    if (lstrcmpA(text, "OK deducts 0 tech points. Cancel changes nothing.") == 0) {
        return vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_zeroed_text.s1", text, 400);
    }
    if (lstrcmpA(text, "OK deducts 0 tech points, for the head look too. Cancel changes nothing.") == 0) {
        return vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_zeroed_text.s2", text, 400);
    }
    return text;
}

static BOOL CALLBACK vvfp_story_relabel_child(HWND child, LPARAM unused) {
    char cls[16];
    char text[512];
    (void)unused;
    if (GetClassNameA(child, cls, sizeof cls) && lstrcmpiA(cls, "Static") == 0
        && GetWindowTextA(child, text, sizeof text) > 0) {
        char before[512];
        lstrcpynA(before, text, sizeof before);
        vvfp_story_zero_prices(text);
        if (lstrcmpA(before, text) != 0) {
            vvfp_story_set_text(child, vvfp_story_zeroed_text(text));
        }
    }
    return TRUE;
}

/* Every price an Origins dialog prints, shown as 0 while the row is active. */
static void vvfp_story_relabel(int game, HWND dialog) {
    if (vvfp_story_free(game)) {
        EnumChildWindows(dialog, vvfp_story_relabel_child, 0);
    }
}

/* A story button of the Tech menu, in the dialog's font.  Where it goes is
   vvfp_story_arrange's (story_layout.h), once every story button is in. */
static HWND vvfp_story_button(HWND dialog, const char *text, int id, int x, int y, int width,
                              int height) {
    HWND button = CreateWindowExW(0, L"BUTTON", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                  x, y, width, height, dialog, (HMENU)(INT_PTR)id, NULL, NULL);
    if (button != NULL) {
        SendMessageA(button, WM_SETFONT, SendMessageA(dialog, WM_GETFONT, 0, 0), TRUE);
        vvfp_story_set_text(button, text);
    }
    return button;
}

/* Whether Choose Time Skip Amount is offered: the row is in place, the
   Story DLL has the upgrade and this companion can advance its clock. */
static int vvfp_story_time_skip_offered(int game) {
    const vvfp_story_host *host = vvfp_story_host_table();
    return vvfp_story_offered(game) && vvfp_story_time_skip != NULL && host->time_skip_step != NULL
        && host->time_skip_settled != NULL;
}

/* The Choose Time Skip Amount button (its place: vvfp_story_arrange). */
static void vvfp_story_add_time_skip_button(int game, HWND dialog) {
    HWND cancel = GetDlgItem(dialog, IDCANCEL);
    RECT rc;
    char label[VVFP_STORY_LABEL];
    if (!vvfp_story_time_skip_offered(game) || cancel == NULL
        || GetDlgItem(dialog, VVFP_STORY_TIME_SKIP_ID) != NULL) {
        return;
    }
    /* The Time Warp's price, which is what it charges (story_time_skip.inc time_skip_price). */
    vvfp_story_label_priced(game,
                            vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_add_time_skip_button.s0",
                                    "Choose Time Skip Amount", 128),
                            label, sizeof label, vvfp_story_time_skip_price);
    GetWindowRect(cancel, &rc);
    MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
    vvfp_story_button(dialog, label, VVFP_STORY_TIME_SKIP_ID, rc.left, rc.top, rc.right - rc.left,
                      rc.bottom - rc.top);
}

/* ---- Revive Buried/Disappeared Villagers (the owner, 2026-11-22) -------------------------------------------

   Its own row ships a flag file beside the companions; the Story DLL says whether the button is offered
   (VvfpStoryReviveOffered: Story / Cheat Upgrades in place and that file there), what it costs
   (VvfpStoryRevivePrice: always 100,000) and runs the purchase (VvfpStoryReviveFromGraves).  A Story DLL older than
   the upgrade has none of the three: no button.  Not an island event, so not under the Island Event row's lock.
   Each Origins companion adds the button LAST, after its own story buttons (The Lost Children's and The Secret
   City's), and this then lays out the whole grid of them (vvfp_story_arrange, story_layout.h): before, the button
   looked for a free spot above the others and, finding none in a menu whose two columns are full, landed on the
   Time Warp row. */
#define VVFP_STORY_REVIVE_ID 4095

static vvfp_story_pick_fn vvfp_story_revive_fn(void) {
    HMODULE module;
    if (!vvfp_story_load()) {
        return NULL;
    }
    module = GetModuleHandleA(VVFP_STORY_DLL);
    return module != NULL ? (vvfp_story_pick_fn)GetProcAddress(module, "VvfpStoryReviveFromGraves") : NULL;
}

static int vvfp_story_revive_offered(int game) {
    HMODULE module;
    vvfp_story_active_fn offered;
    if (!vvfp_story_offered(game) || vvfp_story_revive_fn() == NULL) {
        return 0;
    }
    module = GetModuleHandleA(VVFP_STORY_DLL);
    offered = module != NULL ? (vvfp_story_active_fn)GetProcAddress(module, "VvfpStoryReviveOffered") : NULL;
    return offered != NULL && offered(game) != 0;
}

static vvfp_story_active_fn vvfp_story_revive_price(void) {
    HMODULE module = GetModuleHandleA(VVFP_STORY_DLL);
    return module != NULL ? (vvfp_story_active_fn)GetProcAddress(module, "VvfpStoryRevivePrice") : NULL;
}

/* The button: "Revive Buried/Disappeared Villagers (100,000 tech points)...", when it is offered; then every story
   button is laid out below the menu's rows (offered or not). */
static void vvfp_story_add_revive_button(int game, HWND dialog) {
    HWND cancel = GetDlgItem(dialog, IDCANCEL);
    RECT rc;
    char label[VVFP_STORY_LABEL];
    if (cancel != NULL && GetDlgItem(dialog, VVFP_STORY_REVIVE_ID) == NULL && vvfp_story_revive_offered(game)) {
        vvfp_story_label_priced(game,
                                vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_add_revive_button.s0",
                                        "Revive Buried/Disappeared Villagers", 128),
                                label, sizeof label, vvfp_story_revive_price());
        GetWindowRect(cancel, &rc);
        MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
        vvfp_story_button(dialog, label, VVFP_STORY_REVIVE_ID, rc.left, rc.top, rc.right - rc.left,
                          rc.bottom - rc.top);
    }
    vvfp_story_arrange(dialog);
}

/* The button was clicked: 1 when a villager came back (the caller closes the menu). */
static int vvfp_story_revive_clicked(int game, HWND dialog) {
    vvfp_story_pick_fn revive = vvfp_story_revive_fn();
    return vvfp_story_revive_offered(game) && revive != NULL && revive(game, dialog) == 1;
}

static void vvfp_story_add_event_buttons(int game, HWND dialog);

static void vvfp_story_add_pick_button(int game, HWND dialog) {
    vvfp_story_add_event_buttons(game, dialog);
    vvfp_story_add_time_skip_button(game, dialog);
}

static void vvfp_story_add_event_buttons(int game, HWND dialog) {
    HWND cancel = GetDlgItem(dialog, IDCANCEL);
    RECT rc;
    char custom_label[VVFP_STORY_LABEL];
    char pick_label[VVFP_STORY_LABEL];
    if (!vvfp_story_offered(game) || cancel == NULL || GetDlgItem(dialog, VVFP_STORY_PICK_ID) != NULL) {
        return;
    }
    vvfp_story_label(game, vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_add_event_buttons.s0",
                                   "Custom Island Event", 128),
                     custom_label, sizeof custom_label);
    vvfp_story_label(game, vvfp_tr("vvfp.storybridge/story_bridge.vvfp_story_add_event_buttons.s1",
                                   "Pick Island Event", 128),
                     pick_label, sizeof pick_label);
    GetWindowRect(cancel, &rc);
    MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
    /* their places: vvfp_story_arrange, once every story button is in */
    vvfp_story_button(dialog, custom_label, VVFP_STORY_CUSTOM_ID, rc.left, rc.top, rc.right - rc.left,
                      rc.bottom - rc.top);
    vvfp_story_button(dialog, pick_label, VVFP_STORY_PICK_ID, rc.left, rc.top, rc.right - rc.left,
                      rc.bottom - rc.top);
}


/* The Pick Island Event, Custom Island Event or Choose Time Skip Amount
   button (`command`) was clicked.  `blocked_reason` is the text the Island Event row would show for
   its own lock, or NULL when it is not locked: both share that lock.
   Returns 1 when an event is now on its way (the caller closes the menu). */
static int vvfp_story_pick_clicked(int game, HWND dialog, int command, const char *blocked_reason) {
    if (!vvfp_story_offered(game)) {
        return 0;
    }
    if (command == VVFP_STORY_TIME_SKIP_ID) {
        /* Not an island event: the Island Event row's lock does not apply. */
        return vvfp_story_time_skip_offered(game) && vvfp_story_time_skip(game, dialog) == 1;
    }
    if (command == VVFP_STORY_CUSTOM_ID) {
        /* The Story companion keeps the same lock itself, with the one case
           this row cannot see: in a village where everyone has died, the
           island event already bought can never come (the game's trigger
           waits for a villager), so a Custom Island Event that brings
           villagers may take its place there (story_custom_ui.inc). */
        return vvfp_story_custom(game, dialog) == 1;
    }
    if (blocked_reason != NULL) {
        /* Refused before the Story companion's picker opens: it writes the "not bought" record all the same
           (the owner, 2026-12-06: everything must be logged).  NULL in a Story DLL older than that record. */
        HMODULE module = GetModuleHandleA(VVFP_STORY_DLL);
        vvfp_story_refused_fn refused =
            module != NULL ? (vvfp_story_refused_fn)GetProcAddress(module, "VvfpStoryLogPickRefused") : NULL;
        MessageBoxA(dialog, blocked_reason, "Not right now", MB_OK | MB_ICONINFORMATION);
        if (refused != NULL) {
            refused(game, blocked_reason);
        }
        return 0;
    }
    return vvfp_story_pick(game, dialog) == 1;
}

#endif
