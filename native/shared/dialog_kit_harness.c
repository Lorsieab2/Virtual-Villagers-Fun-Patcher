/* The dialog kit harness (scripts/build_dialog_kit_harness.ps1).

   Real Windows dialogs, hidden: every dialog template of each companion DLL
   named on the command line (loaded as a resource file only -- no code of
   it runs) is created with a dialog procedure that does what every
   companion dialog procedure does first: vk_dialog_hook()
   (native/shared/vvfp_dialog_kit.h).  For each one:

   * the window has a sizing frame and minimise and maximise boxes;
   * its smallest size is the template's own size;
   * at the template's size nothing moves; made half as large again, and
     made as large as the screen's work area (a maximised window), every
     shown control is inside the window, no two shown controls that did
     not overlap overlap, lists and text grow, and back at the template's
     size every control is where it was.  A template larger than the work
     area opens cut to it (scroll_both.h): that is its opening size, and
     there the bar that way is live instead of grayed.
   * on a smaller screen (a work area 816 and 600 pixels tall, made up for
     scroll_both.h, where this screen's is taller): a dialog taller than it
     opens as tall as the work area and wholly inside it, title bar too,
     with the vertical bar live and the last control reachable; one that
     fits opens exactly as it does here.

   Then the kit's wrapping lists and villager sorting on real controls:
   a long entry gets more than one line's height, and sorting a list and a
   drop-down by age and by name (numbered names in numeral order, ties by
   name) keeps the chosen entries chosen and leaves the other entries where
   they were.

   And scroll_both.h's focus on a dialog of its own, taller and wider than
   its window: Tab, Shift+Tab, an arrow key in a group of radio buttons and
   a mnemonic (Alt + a letter, on a label and on a check box) bring the
   control they focus into view; the dialog activated again (the focus
   given back to a control scrolled out of view) and a mouse click on a
   control keep the scroll position where it was.

   Prints one line per check that fails, "focus: N checks", "small screens:
   N checks" and "dialogs N,
   failures F"; exits with F. */
#include <windows.h>
#include <stdio.h>
#include <string.h>

/* A smaller screen, made up: while harness_work_height is not 0, scroll_both.h (and only it) sees the
   monitor's work area cut to that height, so every PC checks how a dialog taller than a small screen opens. */
static int harness_work_height;
static BOOL WINAPI harness_monitor_info(HMONITOR monitor, LPMONITORINFO info) {
    BOOL ok = GetMonitorInfoW(monitor, info);
    if (ok && harness_work_height > 0) {
        info->rcWork.bottom = info->rcWork.top + harness_work_height;
    }
    return ok;
}
#define GetMonitorInfoW harness_monitor_info
#include "vvfp_dialog_kit.h"
#undef GetMonitorInfoW
/* The DLLs are loaded as resource files only (no code of theirs runs), but every harness that
   loads a companion points the process at a throwaway Documents first. */
#include "harness_redirect_documents.h"

static int failures;
static int dialogs;
static int small_checks;
/* the dialog being checked opened cut to the work area that way: there the content is past the edge (the bar
   is live and reaches it) at the opening size */
static int clamped_w;
static int clamped_h;

static void fail(const char *dll, int id, const char *what) {
    printf("FAIL %s dialog %d: %s\n", dll, id, what);
    ++failures;
}

static INT_PTR CALLBACK harness_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    return message == WM_INITDIALOG;
}

#define MAX_CHILDREN 400

typedef struct {
    HWND window;
    RECT rect;
    int shown;
    unsigned int flags;
} child_rect;

static int take_children(HWND dialog, child_rect *out) {
    HWND child;
    int n = 0;
    for (child = GetWindow(dialog, GW_CHILD); child != NULL && n < MAX_CHILDREN;
         child = GetWindow(child, GW_HWNDNEXT)) {
        RECT r;
        GetWindowRect(child, &r);
        MapWindowPoints(NULL, dialog, (POINT *)&r, 2);
        out[n].window = child;
        out[n].rect = r;
        out[n].shown = (GetWindowLongA(child, GWL_STYLE) & WS_VISIBLE) != 0;
        out[n].flags = vk_classify(dialog, child, &r);
        ++n;
    }
    return n;
}

static int overlaps(const RECT *a, const RECT *b) {
    return a->left < b->right && b->left < a->right && a->top < b->bottom && b->top < a->bottom;
}

static int is_group_box(HWND w) {
    char cls[16];
    return GetClassNameA(w, cls, sizeof cls) && lstrcmpiA(cls, "Button") == 0
           && (GetWindowLongA(w, GWL_STYLE) & BS_TYPEMASK) == BS_GROUPBOX;
}

static void resize_to(HWND dialog, int width, int height) {
    SetWindowPos(dialog, NULL, 0, 0, width, height, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
}

static void check_layout(const char *dll, int id, HWND dialog, const child_rect *before, int n,
                         const char *label) {
    child_rect now[MAX_CHILDREN];
    RECT client;
    int m = take_children(dialog, now);
    int i;
    int j;
    char what[256];
    GetClientRect(dialog, &client);
    if (m != n) {
        sprintf(what, "%s: %d controls, %d before", label, m, n);
        fail(dll, id, what);
        return;
    }
    for (i = 0; i < n; ++i) {
        if (!now[i].shown) {
            continue;
        }
        if (now[i].rect.left < 0 || now[i].rect.top < 0 || (now[i].rect.right > client.right && !clamped_w)
            || (now[i].rect.bottom > client.bottom && !clamped_h)) {
            sprintf(what, "%s: control %d (%ld,%ld,%ld,%ld) outside the window (%ld x %ld)", label,
                    GetDlgCtrlID(now[i].window), now[i].rect.left, now[i].rect.top, now[i].rect.right,
                    now[i].rect.bottom, client.right, client.bottom);
            fail(dll, id, what);
        }
        for (j = i + 1; j < n; ++j) {
            if (!now[j].shown || is_group_box(now[i].window) || is_group_box(now[j].window)) {
                continue;
            }
            if (!overlaps(&before[i].rect, &before[j].rect) && overlaps(&now[i].rect, &now[j].rect)) {
                sprintf(what, "%s: controls %d and %d overlap", label, GetDlgCtrlID(now[i].window),
                        GetDlgCtrlID(now[j].window));
                fail(dll, id, what);
            }
        }
    }
}

/* ---- the always-on scroll bars (scroll_both.h) ----------------------------- */

/* Whether `which` (OBJID_HSCROLL / OBJID_VSCROLL) is on screen, and whether it is live. */
static void bar_state(HWND dialog, LONG which, int *shown, int *live) {
    SCROLLBARINFO info;
    info.cbSize = sizeof info;
    *shown = 0;
    *live = 0;
    if (GetScrollBarInfo(dialog, which, &info)) {
        *shown = !(info.rgstate[0] & STATE_SYSTEM_INVISIBLE);
        *live = *shown && !(info.rgstate[0] & STATE_SYSTEM_UNAVAILABLE);
    }
}

static void check_bars(const char *dll, int id, HWND dialog, int want_live, const char *label) {
    char what[200];
    int h_shown, h_live, v_shown, v_live;
    LONG style = GetWindowLongA(dialog, GWL_STYLE);
    if ((style & (WS_HSCROLL | WS_VSCROLL)) != (WS_HSCROLL | WS_VSCROLL)) {
        sprintf(what, "%s: not both WS_HSCROLL and WS_VSCROLL", label);
        fail(dll, id, what);
    }
    bar_state(dialog, OBJID_HSCROLL, &h_shown, &h_live);
    bar_state(dialog, OBJID_VSCROLL, &v_shown, &v_live);
    if (!h_shown || !v_shown) {
        sprintf(what, "%s: a scroll bar is hidden (horizontal %d, vertical %d)", label, h_shown, v_shown);
        fail(dll, id, what);
    }
    /* at the opening size a bar is grayed, unless the dialog was cut to the work area that way: then it is live */
    if (!want_live && ((h_live && !clamped_w) || (v_live && !clamped_h))) {
        sprintf(what, "%s: everything fits, yet a bar is live (horizontal %d, vertical %d)", label, h_live, v_live);
        fail(dll, id, what);
    }
    if (!want_live && ((clamped_w && !h_live) || (clamped_h && !v_live))) {
        sprintf(what, "%s: cut to the work area, yet its bar is grayed (horizontal %d, vertical %d)", label, h_live,
                v_live);
        fail(dll, id, what);
    }
}

/* The lowest-right shown control: where the content ends. */
static HWND last_control(HWND dialog) {
    HWND child, best = NULL;
    LONG best_edge = -1;
    for (child = GetWindow(dialog, GW_CHILD); child != NULL; child = GetWindow(child, GW_HWNDNEXT)) {
        RECT r;
        if (!(GetWindowLongA(child, GWL_STYLE) & WS_VISIBLE)) {
            continue;
        }
        GetWindowRect(child, &r);
        if (r.right + r.bottom > best_edge) {
            best_edge = r.right + r.bottom;
            best = child;
        }
    }
    return best;
}

static void check_scrolls(const char *dll, int id, HWND dialog) {
    char what[200];
    RECT client, before, after;
    HWND last = last_control(dialog);
    int h_shown, h_live, v_shown, v_live;
    if (last == NULL) {
        return;
    }
    check_bars(dll, id, dialog, 1, "smallest size");
    GetClientRect(dialog, &client);
    bar_state(dialog, OBJID_HSCROLL, &h_shown, &h_live);
    bar_state(dialog, OBJID_VSCROLL, &v_shown, &v_live);
    /* the wheel down moves the controls up, and only up */
    GetWindowRect(last, &before);
    SendMessageA(dialog, WM_MOUSEWHEEL, MAKEWPARAM(0, (WORD)(short)-WHEEL_DELTA), 0);
    GetWindowRect(last, &after);
    if (v_live && (after.top >= before.top || after.left != before.left)) {
        fail(dll, id, "the mouse wheel down did not scroll the content up");
    }
    /* Shift + the wheel down scrolls right (as in Tk): the controls move left, and only left */
    before = after;
    SendMessageA(dialog, WM_MOUSEWHEEL, MAKEWPARAM(MK_SHIFT, (WORD)(short)-WHEEL_DELTA), 0);
    GetWindowRect(last, &after);
    if (h_live && (after.left >= before.left || after.top != before.top)) {
        fail(dll, id, "Shift + the mouse wheel down did not scroll the content right");
    }
    /* Shift + the wheel up goes back left */
    before = after;
    SendMessageA(dialog, WM_MOUSEWHEEL, MAKEWPARAM(MK_SHIFT, (WORD)(short)WHEEL_DELTA), 0);
    GetWindowRect(last, &after);
    if (h_live && after.left <= before.left) {
        fail(dll, id, "Shift + the mouse wheel up did not scroll the content back left");
    }
    /* the sideways wheel tilted right (a positive delta) scrolls right: the controls move left */
    before = after;
    SendMessageA(dialog, WM_MOUSEHWHEEL, MAKEWPARAM(0, (WORD)(short)WHEEL_DELTA), 0);
    GetWindowRect(last, &after);
    if (h_live && (after.left >= before.left || after.top != before.top)) {
        fail(dll, id, "the sideways wheel tilted right did not scroll the content right");
    }
    /* the bars dragged to their ends: the last control is fully in view */
    SendMessageA(dialog, WM_VSCROLL, MAKEWPARAM(SB_BOTTOM, 0), 0);
    SendMessageA(dialog, WM_HSCROLL, MAKEWPARAM(SB_BOTTOM, 0), 0);
    GetWindowRect(last, &after);
    MapWindowPoints(NULL, dialog, (POINT *)&after, 2);
    if (after.right > client.right || after.bottom > client.bottom) {
        sprintf(what, "scrolled to the end, control %d still cut off (%ld,%ld in %ld x %ld)", GetDlgCtrlID(last),
                after.right, after.bottom, client.right, client.bottom);
        fail(dll, id, what);
    }
    SendMessageA(dialog, WM_VSCROLL, MAKEWPARAM(SB_TOP, 0), 0);
    SendMessageA(dialog, WM_HSCROLL, MAKEWPARAM(SB_TOP, 0), 0);
}

static void check_dialog(HMODULE module, const char *dll, int id) {
    HWND dialog = CreateDialogParamA(module, MAKEINTRESOURCEA(id), NULL, harness_dialog, 0);
    child_rect before[MAX_CHILDREN];
    child_rect grown[MAX_CHILDREN];
    child_rect back[MAX_CHILDREN];
    MINMAXINFO info;
    RECT window;
    RECT work;
    int n;
    int i;
    int w;
    int h;
    char what[200];
    if (dialog == NULL) {
        sprintf(what, "not created (error %lu)", GetLastError());
        fail(dll, id, what);
        return;
    }
    ++dialogs;
    if ((GetWindowLongA(dialog, GWL_STYLE) & VK_STYLES) != VK_STYLES) {
        fail(dll, id, "no sizing frame / minimise / maximise box");
    }
    if (!(GetWindowLongA(dialog, GWL_EXSTYLE) & WS_EX_APPWINDOW)) {
        fail(dll, id, "no taskbar button: a minimised dialog could not be found again");
    }
    GetWindowRect(dialog, &window);
    w = window.right - window.left;
    h = window.bottom - window.top;
    {
        /* a template larger than the work area opens cut to it (scroll_both.h): that is the opening size */
        MONITORINFO monitor;
        monitor.cbSize = sizeof monitor;
        clamped_w = clamped_h = 0;
        if (harness_monitor_info(MonitorFromWindow(dialog, MONITOR_DEFAULTTONEAREST), &monitor)) {
            clamped_w = w == monitor.rcWork.right - monitor.rcWork.left;
            clamped_h = h == monitor.rcWork.bottom - monitor.rcWork.top;
        }
    }
    memset(&info, 0, sizeof info);
    SendMessageA(dialog, WM_GETMINMAXINFO, 0, (LPARAM)&info);
    {
        /* scroll_both.h: a third of the opening size, never under 240 x 160 (nor over the opening size) */
        int want_w = w / 3 > 240 ? w / 3 : (w < 240 ? w : 240);
        int want_h = h / 3 > 160 ? h / 3 : (h < 160 ? h : 160);
        if (info.ptMinTrackSize.x != want_w || info.ptMinTrackSize.y != want_h) {
            sprintf(what, "smallest size %ld x %ld, want %d x %d", info.ptMinTrackSize.x,
                    info.ptMinTrackSize.y, want_w, want_h);
            fail(dll, id, what);
        }
    }
    n = take_children(dialog, before);
    resize_to(dialog, w, h);
    check_layout(dll, id, dialog, before, n, "template size");
    check_bars(dll, id, dialog, 0, "template size");

    /* shrunk to its smallest size: the bars come alive and the content really scrolls both ways */
    resize_to(dialog, info.ptMinTrackSize.x, info.ptMinTrackSize.y);
    check_scrolls(dll, id, dialog);
    resize_to(dialog, w, h);
    check_bars(dll, id, dialog, 0, "back at the template size");

    resize_to(dialog, w * 3 / 2, h * 3 / 2);
    check_layout(dll, id, dialog, before, n, "one and a half times");
    take_children(dialog, grown);
    for (i = 0; i < n; ++i) {
        if ((before[i].flags & VK_X)
            && grown[i].rect.right - grown[i].rect.left <= before[i].rect.right - before[i].rect.left) {
            sprintf(what, "control %d did not widen", GetDlgCtrlID(before[i].window));
            fail(dll, id, what);
        }
        if ((before[i].flags & VK_Y) && !(before[i].flags & VK_COMBO)
            && grown[i].rect.bottom - grown[i].rect.top <= before[i].rect.bottom - before[i].rect.top) {
            sprintf(what, "control %d did not grow taller", GetDlgCtrlID(before[i].window));
            fail(dll, id, what);
        }
    }

    SystemParametersInfoA(SPI_GETWORKAREA, 0, &work, 0);
    resize_to(dialog, work.right - work.left > w ? work.right - work.left : w,
              work.bottom - work.top > h ? work.bottom - work.top : h);
    check_layout(dll, id, dialog, before, n, "maximised");

    resize_to(dialog, w, h);
    take_children(dialog, back);
    for (i = 0; i < n; ++i) {
        const RECT *a = &before[i].rect;
        const RECT *b = &back[i].rect;
        if (abs(a->left - b->left) > 1 || abs(a->top - b->top) > 1 || abs(a->right - b->right) > 1
            || (abs(a->bottom - b->bottom) > 1 && !(before[i].flags & VK_COMBO))) {
            sprintf(what, "control %d not back in place at the template's size", GetDlgCtrlID(before[i].window));
            fail(dll, id, what);
        }
    }
    DestroyWindow(dialog);
    clamped_w = clamped_h = 0;
}

/* A dialog on a smaller screen (a work area `height` pixels tall, made up for scroll_both.h): one taller than
   that opens as tall as the work area, wholly inside it (its title bar too), with the vertical bar live and
   the last control reachable; one that fits opens exactly as it does on this screen. */
static void check_small_screen(HMODULE module, const char *dll, int id, int height) {
    HWND dialog;
    HWND last;
    RECT full, now, client, end;
    MONITORINFO monitor;
    int full_h, want_h, v_shown, v_live;
    char what[240];
    dialog = CreateDialogParamA(module, MAKEINTRESOURCEA(id), NULL, harness_dialog, 0);
    if (dialog == NULL) {
        return;
    }
    GetWindowRect(dialog, &full);
    DestroyWindow(dialog);
    harness_work_height = height;
    dialog = CreateDialogParamA(module, MAKEINTRESOURCEA(id), NULL, harness_dialog, 0);
    if (dialog == NULL) {
        harness_work_height = 0;
        return;
    }
    ++small_checks;
    monitor.cbSize = sizeof monitor;
    harness_monitor_info(MonitorFromWindow(dialog, MONITOR_DEFAULTTONEAREST), &monitor);
    harness_work_height = 0;
    GetWindowRect(dialog, &now);
    full_h = full.bottom - full.top;
    want_h = full_h < height ? full_h : height;
    if (now.bottom - now.top != want_h) {
        sprintf(what, "work area %d px tall: opens %ld px tall, want %d", height, now.bottom - now.top, want_h);
        fail(dll, id, what);
    }
    if (full_h <= height) {
        if (!EqualRect(&now, &full)) {
            sprintf(what, "work area %d px tall: it fits, yet it moved or changed size", height);
            fail(dll, id, what);
        }
    } else {
        if (now.left < monitor.rcWork.left || now.top < monitor.rcWork.top || now.right > monitor.rcWork.right
            || now.bottom > monitor.rcWork.bottom) {
            sprintf(what, "work area %d px tall: window (%ld,%ld,%ld,%ld) not inside the work area (%ld,%ld,%ld,%ld)",
                    height, now.left, now.top, now.right, now.bottom, monitor.rcWork.left, monitor.rcWork.top,
                    monitor.rcWork.right, monitor.rcWork.bottom);
            fail(dll, id, what);
        }
        bar_state(dialog, OBJID_VSCROLL, &v_shown, &v_live);
        if (!v_live) {
            sprintf(what, "work area %d px tall: cut to the work area, yet the vertical bar is not live", height);
            fail(dll, id, what);
        }
        last = last_control(dialog);
        if (last != NULL) {
            SendMessageA(dialog, WM_VSCROLL, MAKEWPARAM(SB_BOTTOM, 0), 0);
            GetClientRect(dialog, &client);
            GetWindowRect(last, &end);
            MapWindowPoints(NULL, dialog, (POINT *)&end, 2);
            if (end.bottom > client.bottom) {
                sprintf(what, "work area %d px tall: scrolled to the end, control %d still cut off", height,
                        GetDlgCtrlID(last));
                fail(dll, id, what);
            }
        }
    }
    DestroyWindow(dialog);
}

static int ids[256];
static int id_count;

static BOOL CALLBACK collect(HMODULE module, LPCSTR type, LPSTR name, LONG_PTR param) {
    (void)module;
    (void)type;
    (void)param;
    if (IS_INTRESOURCE(name) && id_count < 256) {
        ids[id_count++] = (int)(ULONG_PTR)name;
    }
    return TRUE;
}

/* ---- the wrapping list and the villager sort on real controls ----------- */

static const char *const NAMES[] = {
    "Kenobi III", "kenobi II", "Anna Zed", "anna Young", "Kenobi X", "Kenobi IV", "Bo 10", "Bo 2"
};
static const int AGES[] = { 300, 900, 900, 100, 50, 900, 20, 20 };

static int about(void *context, LPARAM data, vk_villager *out) {
    (void)context;
    if (data < 0 || data >= 8) {
        return 0;
    }
    out->name = NAMES[data];
    out->age = AGES[data];
    out->rank = (int)data;
    return 1;
}

static void expect_order(HWND control, int combo, const int *want, int n, const char *label) {
    int i;
    char what[200];
    for (i = 0; i < n; ++i) {
        LPARAM data = (LPARAM)SendMessageA(control, combo ? CB_GETITEMDATA : LB_GETITEMDATA, (WPARAM)i, 0);
        if ((int)data != want[i]) {
            sprintf(what, "%s: entry %d is %d, want %d", label, i, (int)data, want[i]);
            fail("kit", 0, what);
            return;
        }
    }
}

static int selected_data(HWND list, int *out) {
    int n = (int)SendMessageA(list, LB_GETCOUNT, 0, 0);
    int i;
    int k = 0;
    for (i = 0; i < n; ++i) {
        if (SendMessageA(list, LB_GETSEL, (WPARAM)i, 0) > 0) {
            out[k++] = (int)SendMessageA(list, LB_GETITEMDATA, (WPARAM)i, 0);
        }
    }
    return k;
}

static void check_sorting(void) {
    HWND host = CreateWindowExA(0, "STATIC", "", WS_POPUP, 0, 0, 400, 400, NULL, NULL, NULL, NULL);
    HWND list = CreateWindowExA(0, "LISTBOX", "", WS_CHILD | LBS_EXTENDEDSEL | LBS_NOTIFY, 0, 0, 200, 300, host,
                                (HMENU)1, NULL, NULL);
    HWND combo = CreateWindowExA(0, "COMBOBOX", "", WS_CHILD | CBS_DROPDOWNLIST, 0, 0, 200, 300, host,
                                 (HMENU)2, NULL, NULL);
    /* by name: Anna Young / Anna Zed, Bo 2 < Bo 10, Kenobi II < III < IV < X */
    static const int by_name[] = { 3, 2, 7, 6, 1, 0, 5, 4 };
    /* oldest first, ties by name: 900 Anna Zed, kenobi II, Kenobi IV; 300; 100; 50; 20 Bo 2, Bo 10 */
    static const int by_age[] = { 2, 1, 5, 0, 3, 4, 7, 6 };
    static const int game[] = { 0, 1, 2, 3, 4, 5, 6, 7 };
    int combo_name[9];
    int chosen[8];
    int k;
    int i;
    for (i = 0; i < 8; ++i) {
        int at = (int)SendMessageA(list, LB_ADDSTRING, 0, (LPARAM)NAMES[i]);
        SendMessageA(list, LB_SETITEMDATA, (WPARAM)at, i);
    }
    SendMessageA(list, LB_SETSEL, TRUE, 1);              /* kenobi II */
    SendMessageA(list, LB_SETSEL, TRUE, 6);              /* Bo 10 */
    vk_sort_control(list, 0, VK_SORT_NAME, about, NULL);
    expect_order(list, 0, by_name, 8, "list by name");
    k = selected_data(list, chosen);
    if (k != 2 || !((chosen[0] == 6 && chosen[1] == 1) || (chosen[0] == 1 && chosen[1] == 6))) {
        fail("kit", 0, "list by name: the chosen villagers changed");
    }
    vk_sort_control(list, 0, VK_SORT_AGE, about, NULL);
    expect_order(list, 0, by_age, 8, "list by age");
    k = selected_data(list, chosen);
    if (k != 2 || !((chosen[0] == 1 && chosen[1] == 6) || (chosen[0] == 6 && chosen[1] == 1))) {
        fail("kit", 0, "list by age: the chosen villagers changed");
    }
    vk_sort_control(list, 0, VK_SORT_GAME, about, NULL);
    expect_order(list, 0, game, 8, "list back in the game's order");

    /* a drop-down with a first entry that is not a villager: it stays first */
    k = (int)SendMessageA(combo, CB_ADDSTRING, 0, (LPARAM)"Random (original game)");
    SendMessageA(combo, CB_SETITEMDATA, (WPARAM)k, -1);
    for (i = 0; i < 8; ++i) {
        int at = (int)SendMessageA(combo, CB_ADDSTRING, 0, (LPARAM)NAMES[i]);
        SendMessageA(combo, CB_SETITEMDATA, (WPARAM)at, i);
    }
    SendMessageA(combo, CB_SETCURSEL, 5, 0);             /* Kenobi IV (data 4) */
    vk_sort_control(combo, 1, VK_SORT_NAME, about, NULL);
    combo_name[0] = -1;
    for (i = 0; i < 8; ++i) {
        combo_name[i + 1] = by_name[i];
    }
    expect_order(combo, 1, combo_name, 9, "drop-down by name");
    k = (int)SendMessageA(combo, CB_GETCURSEL, 0, 0);
    if ((int)SendMessageA(combo, CB_GETITEMDATA, (WPARAM)k, 0) != 4) {
        fail("kit", 0, "drop-down by name: the chosen villager changed");
    }
    DestroyWindow(host);
}

static void check_wrapping(HMODULE module, const char *dll) {
    HWND dialog = CreateDialogParamA(module, MAKEINTRESOURCEA(301), NULL, harness_dialog, 0);
    HWND list;
    int one;
    int long_one;
    static const char LONG_TEXT[] =
        "Takes youth: villager slot 6 gets age value 1001 (stock writes record 6, NOT the ringer; or the "
        "villager chosen in 'The villager who rang it') and every other word of a long entry is shown";
    if (dialog == NULL) {
        return;                                         /* only the Story Upgrades have 301 */
    }
    list = GetDlgItem(dialog, 3001);
    if (list == NULL || !vk_is_wrap_list(list)) {
        fail(dll, 301, "the list on the left does not wrap its entries");
        DestroyWindow(dialog);
        return;
    }
    SendMessageA(list, LB_ADDSTRING, 0, (LPARAM)"Random (original game)");
    SendMessageA(list, LB_ADDSTRING, 0, (LPARAM)LONG_TEXT);
    one = (int)SendMessageA(list, LB_GETITEMHEIGHT, 0, 0);
    long_one = (int)SendMessageA(list, LB_GETITEMHEIGHT, 1, 0);
    if (!(long_one >= 2 * one - 4)) {
        char what[120];
        sprintf(what, "a long entry is not given more than one line (%d, one line %d)", long_one, one);
        fail(dll, 301, what);
    }
    resize_to(dialog, 3000, 1000);
    if ((int)SendMessageA(list, LB_GETITEMHEIGHT, 1, 0) >= long_one) {
        fail(dll, 301, "a long entry is not measured again when the list widens");
    }
    DestroyWindow(dialog);
}

/* ---- the focus brought into view by the keyboard only (scroll_both.h) --- */

#define FOCUS_TOP 1001
#define FOCUS_SECOND 1002
#define FOCUS_RADIO_A 1003
#define FOCUS_RADIO_B 1004
#define FOCUS_LABEL 1005
#define FOCUS_EDIT 1006
#define FOCUS_CHECK 1007
#define FOCUS_BOTTOM 1008

static int focus_checks;
static DWORD focus_template[512];
static WORD *focus_at;

static void put_word(WORD w) {
    *focus_at++ = w;
}

static void put_long(DWORD d) {
    put_word(LOWORD(d));
    put_word(HIWORD(d));
}

static void put_text(const char *text) {
    do {
        put_word((WORD)(unsigned char)*text);
    } while (*text++ != '\0');
}

/* One control of the template; `kind` is its class atom (0x80 a button, 0x81 an edit, 0x82 a static). */
static void put_control(WORD kind, DWORD style, int x, int y, int cx, int cy, int id, const char *text) {
    while (((ULONG_PTR)focus_at & 3) != 0) {
        put_word(0);
    }
    put_long(style | WS_CHILD | WS_VISIBLE);
    put_long(0);
    put_word((WORD)x);
    put_word((WORD)y);
    put_word((WORD)cx);
    put_word((WORD)cy);
    put_word((WORD)id);
    put_word(0xFFFF);
    put_word(kind);
    put_text(text);
    put_word(0);                                        /* no creation data */
}

/* 240 x 340 dialog units: Top and Second at the top left, a group of two radio buttons far apart, a label with a
   mnemonic before an edit and a check box near the bottom, and Bottom at the bottom right.  The tab order is
   Top, Second, Radio A, the edit, Zed, Bottom. */
static const DLGTEMPLATE *focus_dialog_template(void) {
    focus_at = (WORD *)focus_template;
    put_long(WS_POPUP | WS_CAPTION | WS_SYSMENU);
    put_long(0);
    put_word(8);
    put_word(0);
    put_word(0);
    put_word(240);
    put_word(340);
    put_word(0);                                        /* no menu */
    put_word(0);                                        /* the dialog class */
    put_text("Focus");
    put_control(0x80, BS_PUSHBUTTON | WS_TABSTOP | WS_GROUP, 6, 6, 50, 14, FOCUS_TOP, "&Top");
    put_control(0x80, BS_PUSHBUTTON | WS_TABSTOP, 6, 24, 50, 14, FOCUS_SECOND, "Second");
    put_control(0x80, BS_AUTORADIOBUTTON | WS_TABSTOP | WS_GROUP, 6, 44, 60, 12, FOCUS_RADIO_A, "Radio &A");
    put_control(0x80, BS_AUTORADIOBUTTON, 6, 240, 60, 12, FOCUS_RADIO_B, "Radio &B");
    put_control(0x82, SS_LEFT | WS_GROUP, 6, 262, 30, 10, FOCUS_LABEL, "&Name:");
    put_control(0x81, ES_AUTOHSCROLL | WS_BORDER | WS_TABSTOP, 40, 260, 60, 14, FOCUS_EDIT, "");
    put_control(0x80, BS_AUTOCHECKBOX | WS_TABSTOP | WS_GROUP, 6, 282, 50, 12, FOCUS_CHECK, "&Zed");
    put_control(0x80, BS_PUSHBUTTON | WS_TABSTOP | WS_GROUP, 180, 310, 50, 14, FOCUS_BOTTOM, "Bottom");
    return (const DLGTEMPLATE *)focus_template;
}

static INT_PTR CALLBACK focus_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    (void)wparam;
    (void)lparam;
    if (message == WM_INITDIALOG) {
        scroll_both_attach(window);
        return TRUE;
    }
    return FALSE;
}

/* The thread's keyboard as a window reads it while it handles a message: `first` and `second` down (0: none),
   every other key up.  Only real input changes that state, never a message handed over by hand, so it is set
   here around each one. */
static void keys_set(int first, int second) {
    BYTE keys[256];
    int k;
    GetKeyboardState(keys);
    for (k = 0; k < 256; ++k) {
        keys[k] &= 0x01;                                /* the toggles (Caps Lock ...) stay */
    }
    if (first != 0) {
        keys[first] |= 0x80;
    }
    if (second != 0) {
        keys[second] |= 0x80;
    }
    SetKeyboardState(keys);
}

/* A key as the dialog manager takes it from the queue: `vk` and `held` down while IsDialogMessage handles
   `message` (WM_KEYDOWN with the key, or WM_SYSCHAR with the letter for Alt + the letter). */
static void press(HWND dialog, UINT message, WPARAM code, int vk, int held) {
    MSG msg;
    memset(&msg, 0, sizeof msg);
    msg.hwnd = GetFocus();
    msg.message = message;
    msg.wParam = code;
    msg.lParam = 1 | (message == WM_SYSCHAR ? 0x20000000 : 0);
    msg.time = GetTickCount();
    keys_set(vk, held);
    IsDialogMessageA(dialog, &msg);
    keys_set(0, 0);
}

/* A left click near the bottom of `control`, the button down while the control handles it. */
static void click(HWND control) {
    RECT r;
    LPARAM at;
    GetClientRect(control, &r);
    at = MAKELPARAM(r.right / 2, r.bottom - 3);
    keys_set(VK_LBUTTON, 0);
    SendMessageA(control, WM_LBUTTONDOWN, MK_LBUTTON, at);
    keys_set(0, 0);
    SendMessageA(control, WM_LBUTTONUP, 0, at);
}

static int in_view(HWND dialog, HWND control) {
    RECT r, client;
    GetWindowRect(control, &r);
    MapWindowPoints(NULL, dialog, (POINT *)&r, 2);
    GetClientRect(dialog, &client);
    return r.left >= 0 && r.top >= 0 && r.right <= client.right && r.bottom <= client.bottom;
}

static void scroll_to(HWND dialog, int x, int y) {
    scroll_both_to(dialog, SB_HORZ, x);
    scroll_both_to(dialog, SB_VERT, y);
}

/* The content where it was (`at`), the focus on `want`. */
static void expect_kept(HWND dialog, POINT at, HWND want, const char *label) {
    char what[200];
    POINT now = scroll_both_offset(dialog);
    ++focus_checks;
    if (GetFocus() != want) {
        sprintf(what, "%s: the focus is on control %d, not %d", label, GetDlgCtrlID(GetFocus()), GetDlgCtrlID(want));
        fail("focus", 0, what);
    }
    if (now.x != at.x || now.y != at.y) {
        sprintf(what, "%s: the content moved from %ld,%ld to %ld,%ld", label, at.x, at.y, now.x, now.y);
        fail("focus", 0, what);
    }
}

/* From `from` (in view, the content scrolled from its origin only as far as that takes), the key moves the
   focus to `to`, out of view before it and in view after it. */
static void expect_brought(HWND dialog, int from, int to, UINT message, WPARAM code, int vk, int held,
                           const char *label) {
    char what[200];
    HWND target = GetDlgItem(dialog, to);
    ++focus_checks;
    SetFocus(GetDlgItem(dialog, from));
    scroll_to(dialog, 0, 0);
    scroll_both_show(dialog, GetDlgItem(dialog, from));
    if (in_view(dialog, target)) {
        sprintf(what, "%s: control %d is in view before the key", label, to);
        fail("focus", 0, what);
        return;
    }
    press(dialog, message, code, vk, held);
    if (GetFocus() != target) {
        sprintf(what, "%s: the focus went to control %d, not %d", label, GetDlgCtrlID(GetFocus()), to);
        fail("focus", 0, what);
    } else if (!in_view(dialog, target)) {
        sprintf(what, "%s: control %d was not brought into view", label, to);
        fail("focus", 0, what);
    }
}

static void check_focus_scrolling(void) {
    HWND dialog = CreateDialogIndirectParamA(GetModuleHandleA(NULL), focus_dialog_template(), NULL, focus_dialog, 0);
    HWND other = CreateWindowExA(0, "STATIC", "", WS_POPUP, 0, 0, 100, 100, NULL, NULL, NULL, NULL);
    HWND top;
    HWND second;
    RECT r;
    POINT at;
    if (dialog == NULL) {
        fail("focus", 0, "the dialog was not created");
        return;
    }
    keys_set(0, 0);
    SetWindowPos(dialog, NULL, 0, 0, 300, 220, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
    top = GetDlgItem(dialog, FOCUS_TOP);
    second = GetDlgItem(dialog, FOCUS_SECOND);

    /* Activated again, Windows gives the focus back to Top, scrolled out of view: the content stays.  The
       activation is the messages Windows sends (a hidden dialog on a busy desktop is never really brought to
       the front): WM_NCACTIVATE and WM_ACTIVATE away (the dialog keeps its focus control) and back (it gives
       the focus back), with nothing and with Alt + Tab held; the dialog given the focus itself (WM_SETFOCUS);
       and the thread's own active window moved to another window and back. */
    SetFocus(top);
    scroll_to(dialog, 100000, 100000);
    at = scroll_both_offset(dialog);
    if (at.x == 0 || at.y == 0 || in_view(dialog, top)) {
        fail("focus", 0, "the content did not scroll away from the focus");
    }
    SendMessageA(dialog, WM_NCACTIVATE, FALSE, 0);
    SendMessageA(dialog, WM_ACTIVATE, MAKEWPARAM(WA_INACTIVE, 0), 0);
    SetFocus(NULL);
    SendMessageA(dialog, WM_NCACTIVATE, TRUE, 0);
    SendMessageA(dialog, WM_ACTIVATE, MAKEWPARAM(WA_ACTIVE, 0), 0);
    expect_kept(dialog, at, top, "activated again");
    SendMessageA(dialog, WM_NCACTIVATE, FALSE, 0);
    SendMessageA(dialog, WM_ACTIVATE, MAKEWPARAM(WA_INACTIVE, 0), 0);
    SetFocus(NULL);
    keys_set(VK_MENU, VK_TAB);
    SendMessageA(dialog, WM_NCACTIVATE, TRUE, 0);
    SendMessageA(dialog, WM_ACTIVATE, MAKEWPARAM(WA_ACTIVE, 0), 0);
    keys_set(0, 0);
    expect_kept(dialog, at, top, "activated again with Alt + Tab");
    SendMessageA(dialog, WM_ACTIVATE, MAKEWPARAM(WA_INACTIVE, 0), 0);
    SetFocus(NULL);
    SetFocus(dialog);
    expect_kept(dialog, at, top, "the dialog given the focus");
    SetActiveWindow(other);
    if (GetActiveWindow() != other || GetFocus() == top) {
        fail("focus", 0, "the dialog was not deactivated");
    }
    SetActiveWindow(dialog);
    expect_kept(dialog, at, top, "another window activated, then the dialog");

    /* A click on Second, half of it above the top edge, gives it the focus; the content stays. */
    SetFocus(top);
    scroll_to(dialog, 0, 0);
    GetWindowRect(second, &r);
    MapWindowPoints(NULL, dialog, (POINT *)&r, 2);
    scroll_to(dialog, 0, (r.top + r.bottom) / 2);
    at = scroll_both_offset(dialog);
    click(second);
    expect_kept(dialog, at, second, "a click on a control cut off");
    scroll_to(dialog, 0, 0);
    at = scroll_both_offset(dialog);
    click(top);
    expect_kept(dialog, at, top, "a click on a control in view");

    /* The keyboard brings the control it focuses into view, both ways. */
    expect_brought(dialog, FOCUS_RADIO_A, FOCUS_EDIT, WM_KEYDOWN, VK_TAB, VK_TAB, 0, "Tab");
    expect_brought(dialog, FOCUS_TOP, FOCUS_BOTTOM, WM_KEYDOWN, VK_TAB, VK_TAB, VK_SHIFT, "Shift+Tab");
    expect_brought(dialog, FOCUS_RADIO_A, FOCUS_RADIO_B, WM_KEYDOWN, VK_DOWN, VK_DOWN, 0, "the down arrow");
    expect_brought(dialog, FOCUS_TOP, FOCUS_EDIT, WM_SYSCHAR, 'n', 'N', VK_MENU, "Alt+N (a label's mnemonic)");
    expect_brought(dialog, FOCUS_TOP, FOCUS_CHECK, WM_SYSCHAR, 'z', 'Z', VK_MENU, "Alt+Z (a check box's mnemonic)");
    expect_brought(dialog, FOCUS_BOTTOM, FOCUS_TOP, WM_KEYDOWN, VK_TAB, VK_TAB, 0, "Tab round to the top");
    DestroyWindow(other);
    DestroyWindow(dialog);
    printf("focus: %d checks\n", focus_checks);
}

int main(int argc, char **argv) {
    int a;
    int i;
    if (!harness_redirect_documents_process()) {
        printf("FAIL: Documents not redirected\n");
        return 1;
    }
    for (a = 1; a < argc; ++a) {
        HMODULE module = LoadLibraryExA(argv[a], NULL, LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE);
        if (module == NULL) {
            printf("FAIL %s: not loaded (error %lu)\n", argv[a], GetLastError());
            ++failures;
            continue;
        }
        id_count = 0;
        EnumResourceNamesA(module, (LPCSTR)RT_DIALOG, collect, 0);
        for (i = 0; i < id_count; ++i) {
            int s;
            static const int SMALL[] = { 816, 600 };
            RECT work;
            check_dialog(module, argv[a], ids[i]);
            SystemParametersInfoA(SPI_GETWORKAREA, 0, &work, 0);
            for (s = 0; s < 2; ++s) {
                if (SMALL[s] < work.bottom - work.top) {   /* only smaller than this screen's own */
                    check_small_screen(module, argv[a], ids[i], SMALL[s]);
                }
            }
        }
        printf("%s: %d dialogs\n", argv[a], id_count);
        check_wrapping(module, argv[a]);
        FreeLibrary(module);
    }
    check_focus_scrolling();
    check_sorting();
    printf("small screens: %d checks\n", small_checks);
    printf("dialogs %d, failures %d\n", dialogs, failures);
    return failures;
}
