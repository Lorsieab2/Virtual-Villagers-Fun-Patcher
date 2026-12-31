/* VVFP Time Controls -- "Time Controls", all five games.

   The owner (2026-12-30): "can you add Time Controls to all the VV games the way the Virtual Families and Fish/Plant
   Tycoon Patchers do?"

   THE STOCK GAMES (every address read from the stock executables).
     The clock.  Each game reads its time from one routine (tc_game.clock): the PC's time() less one stored number,
     the epoch (tc_game.epoch).  Aging, crops, fires, research, island events and catch-up all go by it.  The epoch
     is part of every save's file header ("ldwg", epoch, size): the save routine writes it and the load routine puts
     it back, so the clock belongs to the village.  It is the number the Origins Time Warp moves.
     The speed.  The state's speed field holds 10 (Slow), 6 (Normal) or 3 (Fast, twice Normal), plus 999 while paused.
     Dozens of rules know only those three values (food, crops, what a village may age while the game is closed).
     The Options screen (theOptionsDialog): built by a constructor that attaches its Done button with one `call`
     (tc_game.done_call); its messages come to vtable slot 3 as (8, a button's id) and its mouse to slot 1 as
     (2 = pressed, x, y).

   WHAT THIS DOES (every site, or none).
     1. The Done button's attach call goes through tc_attach, which makes the same call and then adds one more button
        of the game's own beside it: Done's own picture, colors and size, labelled "Time Controls" in the game's own
        small font (the stones are too narrow for the large one).
     2. Vtable slot 3: a click on that button opens the window; every other message goes to the game's own handler.
     3. The window: what the game is doing now; Pause, Resume, Slow, Normal, Fast, 5x and 10x; Choose Time Skip
        Amount when the Story / Cheat Upgrades are in the build (their own upgrade, at their own price); Close.
        Pause and the speeds are the game's own speed change, exactly as the Options screen's buttons make it.
     4. 5x and 10x: the game runs on its own Fast, and its clock is moved on as well -- the epoch goes back by 1.5 or
        4 more seconds for each second that passes -- so its time runs at exactly 5 or 10 times Normal (Fast is 2).
        NO NEW SPEED IS EVER STORED: the speed field says Fast, which every rule of the game knows, so nothing can
        catch up at 5x or 10x while the game is closed (a village saved at 10x once aged 26 years in seconds and
        died, in the Virtual Families port).  A second or two is moved at a time, never a jump.
        The move is made where the clock routine reads the epoch (tc_game.read_site), at most TC_STEP_MS of real time
        a call, so a PC that slept, a minimized game or an open window adds nothing extra.
     5. A faster speed ends when the player picks Slow, Normal or Fast here or on the Options screen (slot 1 sees a
        press on Fast, which would change nothing in the field), and when any save is loaded (tc_game.load_site, the
        load routine's own write of the epoch).  A pause only holds it.

   Nothing is written to a file, and no villager is touched.  Started by VVFP More Companions.dll (the fourth word,
   native/shared/startup_companions_4.h). */
#include <windows.h>
#include <string.h>
#include "../shared/install_sites.h"
#include "../shared/patcher_files.h"
#include "../shared/vvfp_translate.h"
#include "../shared/vvfp_dialog_kit.h"

#pragma comment(lib, "user32.lib")

#define TC_SPEED_FAST 3
#define TC_SPEED_NORMAL 6
#define TC_SPEED_SLOW 10
#define TC_SPEED_PAUSED 999
#define TC_STEP_MS 2000u        /* the most real time one read of the clock moves it for */
#define TC_CLOSED_MS 500u       /* the button does nothing this long after its window closed */
#define TC_BUTTON_ID 0x5443     /* 'TC': clear of the Options screen's own ids (2, 4..7) */
#define TC_GAP 14               /* between Done and this button */
#define TC_STORY_DLL "VVFP Story Upgrades.dll"

typedef struct tc_game {
    unsigned int epoch;         /* the clock's epoch */
    int wide;                   /* 1: 64-bit */
    unsigned int read_site;     /* the clock routine's read of it (6 bytes) */
    unsigned char read_stock[6];
    unsigned int load_site;     /* the load routine's `mov [epoch], ecx` (6 bytes) */
    unsigned int done_call;     /* the constructor's `call attach` for Done */
    unsigned int attach;        /* thiscall(dialog; child) ret 4 */
    unsigned int vtable;        /* theOptionsDialog's */
    unsigned int mouse;         /* slot 1: thiscall(dialog; msg, x, y) ret 0xC */
    unsigned int message;       /* slot 3: thiscall(dialog; msg, id) ret 8 */
    int state;                  /* the dialog's game state */
    int x, y;                   /* the dialog's left and top, as its rows are drawn from */
    unsigned int fast_y;        /* where the drawing code holds the Fast radio button's y, from the dialog's top (read
                                   live: Difficulty Settings moves the row) */
    int strings;                /* the dialog's string table, whose first word is the small font (ldwarialbold) */
    int speed;                  /* the state's speed field */
    unsigned int kept;          /* the word the game keeps its state's address in (0: none yet) */
    unsigned int make;          /* cdecl(size): operator new */
    unsigned int button;        /* thiscall(button; id, picture, x, y, parent, 0) ret 0x18 */
    unsigned int label;         /* thiscall(button; text, color, hover, pressed, font) ret 0x14 */
    const char *picture;        /* A New Home, The Lost Children: the picture's name */
    unsigned int images;        /* the later three: cdecl, the picture manager */
    unsigned int image;         /* thiscall(manager; id) ret 4 */
    int image_id;
    unsigned int colors;        /* the later three: Done's label colors, three words */
} tc_game;

static const tc_game GAMES[6] = {
    {0},
    {0x4860F0u, 0, 0x402FA5u, {0x8B, 0x0D, 0xF0, 0x60, 0x48, 0x00}, 0x40306Fu, 0x429A6Eu, 0x40AB80u, 0x459B18u,
     0x429180u, 0x4289C0u, 0x78, 0x7C, 0x84, 0x428D30u, 0xA4, 0xA318, 0x48AEDCu, 0x44AF03u, 0x4019B0u, 0x4015B0u,
     "main_wide_button2.png", 0, 0, 0, 0},
    {0x4950F0u, 0, 0x403235u, {0x8B, 0x0D, 0xF0, 0x50, 0x49, 0x00}, 0x4032FFu, 0x435F12u, 0x40B560u, 0x476E2Cu,
     0x4355E0u, 0x434C00u, 0x78, 0x7C, 0x84, 0x4350A0u, 0xAC, 0x2EB08, 0x4997BCu, 0x467F83u, 0x4019D0u, 0x4015D0u,
     "popup_button1.png", 0, 0, 0, 0},
    {0x4A4210u, 0, 0x403365u, {0x8B, 0x0D, 0x10, 0x42, 0x4A, 0x00}, 0x40343Fu, 0x41D579u, 0x40C1F0u, 0x47F3E0u,
     0x41D760u, 0x41C830u, 0x74, 0x78, 0x80, 0x41CCE5u, 0xA8, 0x12F20, 0x4B309Cu, 0x46EC93u, 0x4019F0u, 0x401620u,
     NULL, 0x42E9D0u, 0x42E8A0u, 0x10, 0x4A49B8u},
    {0x4B8230u, 1, 0x40379Du, {0x8B, 0x15, 0x34, 0x82, 0x4B, 0x00}, 0x4038AFu, 0x41A268u, 0x40C190u, 0x48D42Cu,
     0x41AD60u, 0x41A440u, 0x74, 0x78, 0x80, 0x41A8EEu, 0xA8, 0x17110, 0x4CB51Cu, 0x470C5Cu, 0x401C20u, 0x401600u,
     NULL, 0x44CCF0u, 0x44CB60u, 0x82, 0x4B9978u},
    {0x4C6250u, 1, 0x40372Du, {0x8B, 0x15, 0x54, 0x62, 0x4C, 0x00}, 0x40383Fu, 0x41AAB7u, 0x40C680u, 0x49863Cu,
     0x41B5C0u, 0x41AC90u, 0x74, 0x78, 0x80, 0x41B13Eu, 0xA8, 0x17D7C, 0x4DACE0u, 0x47BBDCu, 0x401BD0u, 0x4015D0u,
     NULL, 0x44FBB0u, 0x44FA20u, 0x75, 0x4C7954u},
};

typedef void *(__cdecl *tc_new_fn)(unsigned int size);
typedef void *(__cdecl *tc_get_fn)(void);
typedef void *(__fastcall *tc_image_fn)(void *manager, void *edx, int id);
typedef void *(__fastcall *tc_button_fn)(void *button, void *edx, int id, const void *picture, int x, int y,
                                         void *parent, int zero);
typedef void (__fastcall *tc_label_fn)(void *button, void *edx, const char *text, unsigned int color,
                                       unsigned int hover, unsigned int pressed, void *font);
typedef void (__fastcall *tc_attach_fn)(void *dialog, void *edx, void *child);
typedef int (__fastcall *tc_size_fn)(void *button, void *edx);
typedef int (__fastcall *tc_mouse_fn)(void *dialog, void *edx, int message, int x, int y);
typedef int (__fastcall *tc_message_fn)(void *dialog, void *edx, int message, int id);
typedef void (__fastcall *tc_none_fn)(void *self, void *edx);
typedef void (__fastcall *tc_one_fn)(void *self, void *edx, int value);
typedef void (__fastcall *tc_two_fn)(void *self, void *edx, int old_speed, int new_speed);
typedef int (__stdcall *tc_story_fn)(int game);
typedef int (__stdcall *tc_skip_fn)(int game, HWND owner);

/* What the window's buttons (and VvfpTimeControlsSet, for the tests' emulation) ask for. */
enum { TC_SET_PAUSE = 1, TC_SET_RESUME, TC_SET_SLOW, TC_SET_NORMAL, TC_SET_FAST, TC_SET_5X, TC_SET_10X };

static HINSTANCE g_module;
static const tc_game *g_game;           /* the installed game, else NULL */
static int g_number;
static int g_boost;                     /* 0, 5 or 10 (times Normal) */
static unsigned char *g_state;          /* the game state the faster speed was picked in */
static DWORD g_thread;                  /* the game's own thread (it opens the Options screen) */
static DWORD g_last;                    /* the PC's tick count at the last read of the clock */
static unsigned int g_left;             /* thousandths of a second not moved yet */
static unsigned int g_epoch;            /* the epoch's address, for the load stub */
static char g_label[64];

/* ---- the clock ------------------------------------------------------------------------------------------------ */

static int *tc_speed(unsigned char *state) {
    return (int *)(state + g_game->speed);
}

/* `ms` of real time passed at the faster speed: the clock is moved on by what Fast (twice Normal) leaves short of 5
   (1.5 seconds for each second) or 10 (4).  The epoch goes back, as the Origins Time Warp moves it. */
static void tc_advance(DWORD ms) {
    unsigned int seconds;
    unsigned int *epoch = (unsigned int *)(UINT_PTR)g_game->epoch;
    if (ms > TC_STEP_MS) {
        ms = TC_STEP_MS;
    }
    g_left += g_boost == 5 ? ms + ms / 2 : ms * 4;
    seconds = g_left / 1000;
    if (seconds == 0) {
        return;
    }
    g_left -= seconds * 1000;
    if (g_game->wide && epoch[0] < seconds) {
        epoch[1] -= 1;
    }
    epoch[0] -= seconds;
}

/* At every read of the epoch in the clock routine, before it. */
static void __cdecl tc_tick(void) {
    DWORD now;
    int speed;
    if (g_boost == 0 || GetCurrentThreadId() != g_thread) {
        return;
    }
    if (*(unsigned char *const *)(UINT_PTR)g_game->kept != g_state) {
        g_boost = 0;                    /* that game state is gone */
        return;
    }
    now = GetTickCount();
    speed = *tc_speed(g_state);
    if (speed != TC_SPEED_FAST) {
        if (speed < TC_SPEED_PAUSED) {
            g_boost = 0;                /* another speed was picked, or a new village begun */
        }
        g_last = now;                   /* paused: held, nothing moves */
        return;
    }
    if (now - g_last >= 2) {
        DWORD even = (now - g_last) & ~1u;      /* whole pairs: 1.5 of an odd millisecond is not whole */
        tc_advance(even);
        g_last += even;
    }
}

static __declspec(naked) void tc_read_narrow(void) {
    __asm {
        pushfd
        pushad
        cld
        call tc_tick
        popad
        popfd
        mov ecx, g_epoch
        mov ecx, [ecx]
        ret
    }
}

static __declspec(naked) void tc_read_wide(void) {
    __asm {
        pushfd
        pushad
        cld
        call tc_tick
        popad
        popfd
        mov edx, g_epoch
        mov edx, [edx + 4]
        ret
    }
}

/* The load routine's `mov [epoch], ecx`: the village's own clock is back, and any faster speed is over. */
static __declspec(naked) void tc_load(void) {
    __asm {
        push eax
        mov eax, g_epoch
        mov [eax], ecx
        mov g_boost, 0
        pop eax
        ret
    }
}

/* ---- the speed: the game's own change, as the Options screen's buttons make it ---------------------------------- */

static void tc_change(unsigned char *dialog, int speed) {
    unsigned char *state = *(unsigned char **)(dialog + g_game->state);
    int *field = tc_speed(state);
    int now = *field;
    if (speed == now || (speed == TC_SPEED_PAUSED && now >= TC_SPEED_PAUSED)) {
        return;
    }
    switch (g_number) {
    case 1:                             /* 0x4294A6..0x4294C4, paused 0x429456..0x429480 */
        ((tc_two_fn)0x42E830u)(((tc_get_fn)0x42E890u)(), NULL, now, speed);
        *field = speed == TC_SPEED_PAUSED ? now + TC_SPEED_PAUSED : speed;
        break;
    case 2:                             /* 0x435906..0x435924, paused 0x4358B6..0x4358E0 */
        ((tc_two_fn)0x43B5A0u)(((tc_get_fn)0x43B620u)(), NULL, now, speed);
        *field = speed == TC_SPEED_PAUSED ? now + TC_SPEED_PAUSED : speed;
        break;
    case 3:                             /* 0x41DAF8..0x41DB24, paused 0x41DA9F..0x41DACE */
        ((tc_none_fn)0x428C60u)(((tc_get_fn)0x428BF0u)(), NULL);
        ((tc_one_fn)0x426630u)((void *)0x5825D4u, NULL, speed);
        *field = speed == TC_SPEED_PAUSED ? now + TC_SPEED_PAUSED : speed;
        ((tc_none_fn)0x428C60u)(((tc_get_fn)0x428BF0u)(), NULL);
        break;
    case 4:                             /* the Options screen's own routine */
        ((tc_one_fn)0x41ACB0u)(dialog, NULL, speed);
        break;
    default:
        ((tc_one_fn)0x41B500u)(dialog, NULL, speed);
        break;
    }
}

static int tc_running_speed(unsigned char *dialog) {
    int speed = *tc_speed(*(unsigned char **)(dialog + g_game->state));
    if (speed >= TC_SPEED_PAUSED) {
        speed -= TC_SPEED_PAUSED;
    }
    return speed == 0 ? TC_SPEED_NORMAL : speed;
}

static void tc_set(unsigned char *dialog, int what) {
    int boost = what == TC_SET_5X ? 5 : what == TC_SET_10X ? 10 : 0;
    switch (what) {
    case TC_SET_PAUSE:
        tc_change(dialog, TC_SPEED_PAUSED);
        return;
    case TC_SET_RESUME:
        tc_change(dialog, tc_running_speed(dialog));
        g_last = GetTickCount();
        return;
    case TC_SET_SLOW:
        g_boost = 0;
        tc_change(dialog, TC_SPEED_SLOW);
        return;
    case TC_SET_NORMAL:
        g_boost = 0;
        tc_change(dialog, TC_SPEED_NORMAL);
        return;
    case TC_SET_FAST:
    case TC_SET_5X:
    case TC_SET_10X:
        g_boost = 0;
        tc_change(dialog, TC_SPEED_FAST);
        g_state = *(unsigned char **)(dialog + g_game->state);
        g_thread = GetCurrentThreadId();
        g_last = GetTickCount();
        g_left = 0;
        g_boost = boost;
        return;
    default:
        return;
    }
}

/* ---- the window --------------------------------------------------------------------------------------------------- */

enum { TC_ID_STATUS = 100, TC_ID_NOTE, TC_ID_SKIP, TC_ID_SET = 200 };

static unsigned char *g_dialog;         /* the Options screen the window is open for */
static DWORD g_closed;                  /* the PC's tick count when the window was last closed */
static int g_opened;                    /* times it was opened */

static void tc_text(HWND window, const char *text) {
    WCHAR wide[512];
    vvfp_to_wide(text, wide, 512);
    SetWindowTextW(window, wide);
}

static const char *tc_speed_name(int speed) {
    if (speed == TC_SPEED_FAST && g_boost == 10) {
        return vvfp_tr("vvfp.timecontrols/vvfp_time_controls.name10x", "10x (ten times Normal)", 64);
    }
    if (speed == TC_SPEED_FAST && g_boost == 5) {
        return vvfp_tr("vvfp.timecontrols/vvfp_time_controls.name5x", "5x (five times Normal)", 64);
    }
    return speed == TC_SPEED_FAST   ? vvfp_tr("vvfp.timecontrols/vvfp_time_controls.namefast", "Fast (twice Normal)", 64)
         : speed == TC_SPEED_SLOW   ? vvfp_tr("vvfp.timecontrols/vvfp_time_controls.nameslow", "Slow", 64)
         : speed == TC_SPEED_NORMAL ? vvfp_tr("vvfp.timecontrols/vvfp_time_controls.namenormal", "Normal", 64)
                              : vvfp_tr("vvfp.timecontrols/vvfp_time_controls.nameother", "a speed of its own", 64);
}

static void tc_show(HWND window) {
    char text[256];
    int paused = *tc_speed(*(unsigned char **)(g_dialog + g_game->state)) >= TC_SPEED_PAUSED;
    wsprintfA(text, paused ? vvfp_tr("vvfp.timecontrols/vvfp_time_controls.paused", "The game is paused. When it goes on, its speed is %s.", 180)
                           : vvfp_tr("vvfp.timecontrols/vvfp_time_controls.running", "The game is running. Its speed is %s.", 180),
              tc_speed_name(tc_running_speed(g_dialog)));
    tc_text(GetDlgItem(window, TC_ID_STATUS), text);
    EnableWindow(GetDlgItem(window, TC_ID_SET + TC_SET_PAUSE), !paused);
    EnableWindow(GetDlgItem(window, TC_ID_SET + TC_SET_RESUME), paused);
}

/* Choose Time Skip Amount, when the Story / Cheat Upgrades are in this build and running. */
static tc_skip_fn tc_skip(void) {
    HMODULE story = GetModuleHandleA(TC_STORY_DLL);
    tc_story_fn installed = story != NULL ? (tc_story_fn)(void *)GetProcAddress(story, "VvfpStoryInstalled") : NULL;
    return installed != NULL && installed(g_number) != 0
        ? (tc_skip_fn)(void *)GetProcAddress(story, "VvfpStoryChooseTimeSkip") : NULL;
}

static void tc_control(HWND window, const WCHAR *kind, const char *text, int id, DWORD style, int x, int y, int w,
                       int h) {
    RECT at;
    HWND control;
    SetRect(&at, x, y, x + w, y + h);
    MapDialogRect(window, &at);
    control = CreateWindowExW(0, kind, L"", WS_CHILD | WS_VISIBLE | style, at.left, at.top, at.right - at.left,
                              at.bottom - at.top, window, (HMENU)(INT_PTR)id, g_module, NULL);
    if (control != NULL) {
        SendMessageW(control, WM_SETFONT, (WPARAM)SendMessageW(window, WM_GETFONT, 0, 0), TRUE);
        tc_text(control, text);
    }
}

#define TC_PUSH(text, id, x, y, w) tc_control(window, L"BUTTON", text, id, WS_TABSTOP | BS_PUSHBUTTON, x, y, w, 16)

static INT_PTR CALLBACK tc_window(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (message == WM_INITDIALOG) {
        tc_text(window, g_label);
        tc_control(window, L"STATIC", "", TC_ID_STATUS, SS_LEFT | SS_NOPREFIX, 10, 8, 230, 20);
        TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.pause", "Pause", 40), TC_ID_SET + TC_SET_PAUSE, 10, 32, 112);
        TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.resume", "Resume", 40), TC_ID_SET + TC_SET_RESUME, 128, 32, 112);
        TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.slow", "Slow", 40), TC_ID_SET + TC_SET_SLOW, 10, 54, 73);
        TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.normal", "Normal", 40), TC_ID_SET + TC_SET_NORMAL, 88, 54, 73);
        TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.fast", "Fast (2x)", 40), TC_ID_SET + TC_SET_FAST, 167, 54, 73);
        TC_PUSH("5x", TC_ID_SET + TC_SET_5X, 10, 76, 112);
        TC_PUSH("10x", TC_ID_SET + TC_SET_10X, 128, 76, 112);
        tc_control(window, L"STATIC",
                   vvfp_tr("vvfp.timecontrols/vvfp_time_controls.note", "5x and 10x last until you pick another speed, load a village or close the game. While the game is closed, your village goes on at Fast.", 360),
                   TC_ID_NOTE, SS_LEFT | SS_NOPREFIX, 10, 98, 230, 28);
        if (tc_skip() != NULL) {
            TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.skip", "Choose Time Skip Amount...", 80), TC_ID_SKIP, 10, 130, 146);
        }
        TC_PUSH(vvfp_tr("vvfp.timecontrols/vvfp_time_controls.close", "Close", 40), IDCANCEL, 167, 130, 73);
        vk_dialog_hook(window, message, wparam, lparam, &handled);
        tc_show(window);
        return TRUE;
    }
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        if (id > TC_ID_SET && id <= TC_ID_SET + TC_SET_10X) {
            tc_set(g_dialog, id - TC_ID_SET);
            tc_show(window);
            return TRUE;
        }
        if (id == TC_ID_SKIP || id == IDCANCEL) {
            EndDialog(window, id);
            return TRUE;
        }
    }
    return FALSE;
}

/* The game's own window: the foreground one when it is this thread's, else this thread's first visible one. */
static BOOL CALLBACK tc_first_window(HWND window, LPARAM found) {
    if (IsWindowVisible(window) && GetWindow(window, GW_OWNER) == NULL) {
        *(HWND *)found = window;
        return FALSE;
    }
    return TRUE;
}

static HWND tc_owner(void) {
    HWND window = GetForegroundWindow();
    if (window != NULL && GetWindowThreadProcessId(window, NULL) == GetCurrentThreadId()) {
        return window;
    }
    window = NULL;
    EnumThreadWindows(GetCurrentThreadId(), tc_first_window, (LPARAM)&window);
    return window;
}

static void tc_open(unsigned char *dialog) {
    /* An empty template; tc_window makes the controls (their texts may be translations). */
    static const struct {
        DWORD style, extended;
        WORD count, x, y, w, h, menu, kind, title, points;
        WCHAR font[13];
    } TEMPLATE = {WS_POPUP | WS_CAPTION | WS_SYSMENU | WS_CLIPCHILDREN | DS_CENTER | DS_SETFONT | DS_SETFOREGROUND
                      | VK_STYLES,
                  0, 0, 0, 0, 250, 154, 0, 0, 0, 9, L"MS Shell Dlg"};
    HWND owner = tc_owner();
    INT_PTR answer;
    /* A click made while the window was open or opening (a double-click's second) waits in the game's queue and
       arrives as it closes: not a new one. */
    if (g_dialog != NULL || (g_opened != 0 && GetTickCount() - g_closed < TC_CLOSED_MS)) {
        return;
    }
    g_dialog = dialog;
    ++g_opened;
    answer = DialogBoxIndirectParamW(g_module, (const DLGTEMPLATE *)&TEMPLATE, owner, tc_window, 0);
    g_dialog = NULL;
    g_last = GetTickCount();
    if (answer == TC_ID_SKIP) {
        tc_skip_fn skip = tc_skip();
        if (skip != NULL) {
            skip(g_number, owner);
        }
        g_last = GetTickCount();
    }
    g_closed = GetTickCount();
}

/* ---- the Options screen ------------------------------------------------------------------------------------------- */

/* In the constructor, for the Done button's attach: the same call, and this button beside Done. */
static void __fastcall tc_attach(unsigned char *dialog, void *edx, void *done) {
    const tc_game *g = g_game;
    /* Done's place in the dialog, before the attach turns it into the screen's: the control's inner part (+0x10)
       holds its x and y (+8, +0xC). */
    const int *inner = *(const int *const *)((unsigned char *)done + 0x10);
    int x = inner[2], y = inner[3];
    int width = ((tc_size_fn)(*(void ***)done)[3])(done, NULL);
    const void *picture = g->picture;
    static const unsigned int BLACK[3] = {0xFF000000u, 0xFF555555u, 0xFF555555u};
    const unsigned int *colors = g->colors != 0 ? (const unsigned int *)(UINT_PTR)g->colors : BLACK;
    void **strings, *font, *button;
    (void)edx;
    ((tc_attach_fn)(UINT_PTR)g->attach)(dialog, NULL, done);
    if (picture == NULL) {
        void *manager = ((tc_get_fn)(UINT_PTR)g->images)();
        picture = manager != NULL ? ((tc_image_fn)(UINT_PTR)g->image)(manager, NULL, g->image_id) : NULL;
        if (picture == NULL) {
            return;
        }
    }
    strings = *(void ***)(dialog + g->strings);
    font = strings != NULL ? strings[0] : NULL;
    button = ((tc_new_fn)(UINT_PTR)g->make)(0x14);
    if (button == NULL) {
        return;
    }
    button = ((tc_button_fn)(UINT_PTR)g->button)(button, NULL, TC_BUTTON_ID, picture, x + width + TC_GAP, y, dialog, 0);
    lstrcpynA(g_label, vvfp_tr("vvfp.timecontrols/vvfp_time_controls.button", "Time Controls", sizeof g_label), sizeof g_label);
    ((tc_label_fn)(UINT_PTR)g->label)(button, NULL, g_label, colors[0], colors[1], colors[2], font);
    ((tc_attach_fn)(UINT_PTR)g->attach)(dialog, NULL, button);
}

static int __fastcall tc_message(void *dialog, void *edx, int message, int id) {
    if (message == 8 && id == TC_BUTTON_ID) {
        tc_open((unsigned char *)dialog);
        return 1;
    }
    return ((tc_message_fn)(UINT_PTR)g_game->message)(dialog, edx, message, id);
}

/* A press on the Options screen's own Fast button: plain Fast from here (the field already says Fast). */
static int __fastcall tc_mouse(unsigned char *dialog, void *edx, int message, int x, int y) {
    if (message == 2 && g_boost != 0) {
        int left = *(int *)(dialog + g_game->x) + 0x224;
        int top = *(int *)(dialog + g_game->y) + *(const int *)(UINT_PTR)g_game->fast_y;
        if (x >= left && x <= left + 0x28 && y >= top && y <= top + 0x28) {
            g_boost = 0;
        }
    }
    return ((tc_mouse_fn)(UINT_PTR)g_game->mouse)(dialog, edx, message, x, y);
}

/* ---- installing ----------------------------------------------------------------------------------------------------- */

/* 1 when every site is installed, else 0. */
int __stdcall VvfpTimeControlsInstalled(void) {
    return g_game != NULL;
}

/* The faster speed now: 0, 5 or 10. */
int __stdcall VvfpTimeControlsBoost(void) {
    return g_boost;
}

/* What the window's buttons do (TC_SET_...), for the tests' emulation. */
void __stdcall VvfpTimeControlsSet(void *dialog, int what) {
    if (g_game != NULL) {
        tc_set((unsigned char *)dialog, what);
    }
}

/* `ms` of real time at the faster speed (which 0), or the running check alone (which 1), for the emulation. */
void __stdcall VvfpTimeControlsTick(DWORD ms, int which) {
    if (g_game == NULL) {
        return;
    }
    if (which) {
        tc_tick();
    } else if (g_boost != 0) {
        tc_advance(ms);
    }
}

/* Called once by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write sites[5];
    unsigned char load[6] = {0x89, 0x0D}, done[5] = {0xE8}, slots[2][4], wrapped[2][4];
    const tc_game *g;
    unsigned int value;
    (void)shipped;
    if (g_game != NULL || game < 1 || game > 5) {
        return;
    }
    g = &GAMES[game];
    memcpy(load + 2, &g->epoch, 4);
    value = g->attach - (g->done_call + 5);
    memcpy(done + 1, &value, 4);
    memcpy(slots[0], &g->mouse, 4);
    memcpy(slots[1], &g->message, 4);
    value = (unsigned int)(UINT_PTR)tc_mouse;
    memcpy(wrapped[0], &value, 4);
    value = (unsigned int)(UINT_PTR)tc_message;
    memcpy(wrapped[1], &value, 4);
    vvfp_site_branch(&sites[0], g->read_site, 6, g->read_stock, 0xE8,
                     g->wide ? (const void *)tc_read_wide : (const void *)tc_read_narrow);
    vvfp_site_branch(&sites[1], g->load_site, 6, load, 0xE8, (const void *)tc_load);
    vvfp_site_branch(&sites[2], g->done_call, 5, done, 0xE8, (const void *)tc_attach);
    vvfp_site_bytes(&sites[3], g->vtable + 4, 4, slots[0], wrapped[0]);
    vvfp_site_bytes(&sites[4], g->vtable + 12, 4, slots[1], wrapped[1]);
    g_epoch = g->epoch;
    g_number = game;
    g_game = g;                         /* before the sites: they may only run with it */
    if (!vvfp_install_sites(sites, 5)) {
        g_game = NULL;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        g_module = instance;
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
