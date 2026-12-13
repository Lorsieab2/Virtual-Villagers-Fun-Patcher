/* The Tech menu's story buttons, laid out in one tidy grid (the owner, 2026-12-08: "Make sure the buttons arent
   jumbled!!").

   Each Origins companion adds its story buttons at WM_INITDIALOG -- Custom Island Event, Pick Island Event, The
   Lost Children's Pick Gong of Wonder Outcome, The Secret City's Recharge Chief Powers, Choose Time Skip Amount and
   Revive Buried/Disappeared Villagers, whichever this game and this Story DLL offer -- and then calls
   vvfp_story_arrange once.  It places them below the menu's rows, never on them:

       rows of the menu (untouched)
       [ Custom Island Event ... ]  [ Pick Island Event ... ]
       [ Choose Time Skip Amount ... ]  [ Revive Buried/Disappeared Villagers ... ]
                       Press ESC to exit this menu.
                               [ Cancel ]

   Every button is as wide as the longest label needs (in the dialog's own font, so a translation or a larger
   Windows text scale widens them instead of cutting a word), the columns line up, the spacing is even, and the
   dialog grows to hold the grid (wider too when one button is wider than the menu).  It stays centered where it
   was and inside its monitor's work area.

   Before this, each button looked for a free spot above the one before it and, when the menu's two full columns
   left none, was dropped at the top of the menu over the Time Warp row.

   Both scroll bars are always shown (scroll_both.h; the owner, 2026-12-12): a menu taller than the screen keeps all
   of it and scrolls, never drops anything.

   Only windows.h: tests/test_origins_upgrades_layout.py builds this header into a small host that lays out each
   game's real Tech menu template and checks the result. */
#ifndef VVFP_STORY_LAYOUT_H
#define VVFP_STORY_LAYOUT_H

#include <windows.h>

#include "scroll_both.h"

/* The grid's order: the island event pair first, then the game's own button, then the two village-wide ones. */
static const int vvfp_story_grid_ids[] = {
    4091, /* Custom Island Event (VVFP_STORY_CUSTOM_ID) */
    4090, /* Pick Island Event (VVFP_STORY_PICK_ID) */
    4092, /* The Lost Children: Pick Gong of Wonder Outcome */
    4094, /* The Secret City: Recharge Chief Powers */
    4093, /* Choose Time Skip Amount (VVFP_STORY_TIME_SKIP_ID) */
    4095, /* Revive Buried/Disappeared Villagers (VVFP_STORY_REVIVE_ID) */
};
#define VVFP_STORY_GRID_MAX ((int)(sizeof vvfp_story_grid_ids / sizeof vvfp_story_grid_ids[0]))
/* At most this many buttons side by side. */
#define VVFP_STORY_GRID_COLUMNS 3

static int vvfp_story_is_grid_button(HWND dialog, HWND child) {
    int i;
    for (i = 0; i < VVFP_STORY_GRID_MAX; ++i) {
        if (GetDlgItem(dialog, vvfp_story_grid_ids[i]) == child) {
            return 1;
        }
    }
    return 0;
}

static RECT vvfp_story_child_rect(HWND dialog, HWND child) {
    RECT rc;
    GetWindowRect(child, &rc);
    MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
    return rc;
}

/* The width of `child`'s own text in the dialog's font. */
static int vvfp_story_text_width(HWND dialog, HWND child) {
    WCHAR text[512];
    SIZE size = { 0, 0 };
    int n = GetWindowTextW(child, text, 512);
    HFONT font = (HFONT)SendMessageW(dialog, WM_GETFONT, 0, 0);
    HDC dc = GetDC(dialog);
    if (dc != NULL) {
        HGDIOBJ old = font != NULL ? SelectObject(dc, font) : NULL;
        GetTextExtentPoint32W(dc, text, n, &size);
        if (old != NULL) {
            SelectObject(dc, old);
        }
        ReleaseDC(dialog, dc);
    }
    return size.cx;
}

/* The work area to fit in; NULL: the dialog's monitor's (tests/origins_layout_host.c sets a 1080p one). */
static const RECT *vvfp_story_work_override;

static void vvfp_story_arrange(HWND dialog) {
    HWND cancel = GetDlgItem(dialog, IDCANCEL);
    HWND buttons[VVFP_STORY_GRID_MAX];
    HWND esc = NULL;
    HWND child;
    HWND after;
    RECT unit = { 0, 0, 4, 4 }, wide = { 0, 0, 120, 10 }, client, cr, er = { 0, 0, 0, 0 };
    int n = 0, i, width, gap_x, gap_y, height, side, avail, columns, rows, grid_width, top, content_bottom = 0;
    int content_right = 0;
    int esc_gap, cancel_gap, bottom_margin, client_width, client_height, grow_x, grow_y;
    int tall = 0;
    for (i = 0; i < VVFP_STORY_GRID_MAX; ++i) {
        HWND button = GetDlgItem(dialog, vvfp_story_grid_ids[i]);
        if (button != NULL) {
            buttons[n++] = button;
        }
    }
    if (n == 0 || cancel == NULL) {
        return;
    }
    /* both bars, always shown (the dialog kit has given them already; a second call changes nothing) */
    scroll_both_attach(dialog);
    MapDialogRect(dialog, &unit);
    MapDialogRect(dialog, &wide);
    GetClientRect(dialog, &client);
    cr = vvfp_story_child_rect(dialog, cancel);
    /* The "Press ESC to exit this menu." line: the lowest control above Cancel that spans Cancel's middle. */
    for (child = GetWindow(dialog, GW_CHILD); child != NULL; child = GetWindow(child, GW_HWNDNEXT)) {
        RECT rc;
        int middle = (cr.left + cr.right) / 2;
        if (child == cancel || vvfp_story_is_grid_button(dialog, child)) {
            continue;
        }
        rc = vvfp_story_child_rect(dialog, child);
        if (rc.bottom <= cr.top && rc.left <= middle && rc.right >= middle && (esc == NULL || rc.top > er.top)) {
            esc = child;
            er = rc;
        }
    }
    /* The bottom of the menu's own rows: everything else. */
    for (child = GetWindow(dialog, GW_CHILD); child != NULL; child = GetWindow(child, GW_HWNDNEXT)) {
        RECT rc;
        if (child == cancel || child == esc || vvfp_story_is_grid_button(dialog, child)) {
            continue;
        }
        rc = vvfp_story_child_rect(dialog, child);
        if (rc.bottom > content_bottom) {
            content_bottom = rc.bottom;
        }
        if (rc.right > content_right) {
            content_right = rc.right;
        }
    }
    gap_x = 2 * unit.right;   /* 8 dialog units */
    gap_y = unit.bottom;      /* 4 dialog units */
    height = cr.bottom - cr.top;
    side = wide.bottom;       /* 10 dialog units, the template's own margin */
    /* the template's own spacing below the rows, between the ESC line and Cancel, and below Cancel */
    esc_gap = esc != NULL && er.top > content_bottom ? er.top - content_bottom : 2 * gap_y;
    cancel_gap = esc != NULL && cr.top > er.bottom ? cr.top - er.bottom : gap_y;
    bottom_margin = client.bottom > cr.bottom ? client.bottom - cr.bottom : gap_y;
    /* Windows can make a menu narrower than its template on a small screen at a large text scale: wide enough
       again for the rows' own controls. */
    client_width = content_right + side > client.right ? content_right + side : client.right;
    /* As wide as the longest label and a margin on each side needs, never under 120 dialog units. */
    width = wide.right;
    for (i = 0; i < n; ++i) {
        int need = vvfp_story_text_width(dialog, buttons[i]) + 3 * unit.right;
        if (need > width) {
            width = need;
        }
    }
    avail = client_width - 2 * side;
    columns = (avail + gap_x) / (width + gap_x);
    if (columns > VVFP_STORY_GRID_COLUMNS) {
        columns = VVFP_STORY_GRID_COLUMNS;
    }
    if (columns < 1) {
        columns = 1;
    }
    /* as few rows as fit, then as few columns as those rows need (four buttons make two rows of two) */
    rows = (n + columns - 1) / columns;
    columns = (n + rows - 1) / rows;
    grid_width = columns * width + (columns - 1) * gap_x;
    if (grid_width + 2 * side > client_width) {
        client_width = grid_width + 2 * side;
    }
    top = content_bottom + esc_gap;
    after = esc != NULL ? esc : GetWindow(cancel, GW_HWNDPREV);
    for (i = 0; i < n; ++i) {
        int x = (client_width - grid_width) / 2 + (i % columns) * (width + gap_x);
        int y = top + (i / columns) * (height + gap_y);
        /* the tab order follows the grid: after the menu's rows, before Cancel */
        SetWindowPos(buttons[i], after != NULL ? after : HWND_TOP, x, y, width, height, SWP_NOACTIVATE);
        after = buttons[i];
    }
    top += rows * height + (rows - 1) * gap_y;
    if (esc != NULL) {
        top += esc_gap;
        SetWindowPos(esc, NULL, side, top, client_width - 2 * side, er.bottom - er.top,
                     SWP_NOZORDER | SWP_NOACTIVATE);
        top += (er.bottom - er.top) + cancel_gap;
    } else {
        top += esc_gap;
    }
    SetWindowPos(cancel, NULL, (client_width - (cr.right - cr.left)) / 2, top, cr.right - cr.left, height,
                 SWP_NOZORDER | SWP_NOACTIVATE);
    client_height = top + height + bottom_margin;
    grow_x = client_width - client.right;
    grow_y = client_height - client.bottom;
    if (grow_x != 0 || grow_y != 0) {
        RECT outer, work;
        MONITORINFO monitor;
        int x, y, w, h;
        GetWindowRect(dialog, &outer);
        w = outer.right - outer.left + grow_x;
        h = outer.bottom - outer.top + grow_y;
        /* still centered where it was, and inside the monitor's work area */
        x = outer.left - grow_x / 2;
        y = outer.top - grow_y / 2;
        monitor.cbSize = sizeof monitor;
        if (vvfp_story_work_override != NULL) {
            work = *vvfp_story_work_override;
        } else if (GetMonitorInfoW(MonitorFromWindow(dialog, MONITOR_DEFAULTTONEAREST), &monitor)) {
            work = monitor.rcWork;
        } else {
            SetRect(&work, x, y, x + w, y + h);
        }
        if (h > work.bottom - work.top) {
            /* Taller than the screen (a large Windows text scale on a small screen): the menu keeps all of it and
               scrolls (the owner: text must fit on screen; a popup too tall scrolls, never drops anything). */
            h = work.bottom - work.top;
            y = work.top;
            tall = 1;
        } else {
            y = outer.top - grow_y / 2;
        }
        x = outer.left - (w - (outer.right - outer.left)) / 2;
        if (tall) {
            /* as tall as the screen: centered across it */
            x = work.left + ((work.right - work.left) - w) / 2;
        }
        if (x + w > work.right) {
            x = work.right - w;
        }
        if (y + h > work.bottom) {
            y = work.bottom - h;
        }
        if (x < work.left) {
            x = work.left;
        }
        if (y < work.top) {
            y = work.top;
        }
        SetWindowPos(dialog, NULL, x, y, w, h, SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    }
    /* the bars measured again over the grid's new place */
    scroll_both_refresh(dialog);
}

#endif
