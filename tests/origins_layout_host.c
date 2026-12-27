/* A host for tests/test_origins_upgrades_layout.py: builds one game's real Tech menu ("Origins Upgrades") from the
   shipped Origins companion's own dialog template, adds that game's story buttons with their real labels, lays them
   out with the companions' own code (native/shared/story_layout.h) and prints every control's rectangle and text
   width as JSON; with a picture path it also saves the dialog as a 24-bit BMP.

   VVFP_WORK="<width> <height>" lays it out for that work area (a 1080p screen at 150%: "1920 1008"); a menu taller
   than it scrolls, and the JSON then also holds the scroll range, where one notch of the mouse wheel moves it, and
   every control once scrolled to the bottom (the picture is taken there).

   The companion is opened as a data file only (no code of it runs, nothing of a game is touched).

   origins_layout_host <companion.dll> <template id> <game 1-5> <font points> <free 0/1> [picture.bmp] */
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../native/shared/story_layout.h"

static int g_game;
static int g_free;
static int g_work_given;

/* The labels the Story DLL gives them (story_bridge.h vvfp_story_label_priced): "(0 tech points)" while the
   upgrades are free, otherwise the longest prices they show. */
static void add_button(HWND dialog, int id, const char *what, const char *price) {
    char text[256];
    WCHAR wide[256];
    HWND cancel = GetDlgItem(dialog, IDCANCEL);
    RECT rc;
    HWND button;
    sprintf(text, "%s (%s tech points)...", what, g_free ? "0" : price);
    MultiByteToWideChar(CP_ACP, 0, text, -1, wide, 256);
    GetWindowRect(cancel, &rc);
    MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
    button = CreateWindowExW(0, L"BUTTON", wide, WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON, rc.left, rc.top,
                             rc.right - rc.left, rc.bottom - rc.top, dialog, (HMENU)(INT_PTR)id, NULL, NULL);
    SendMessageW(button, WM_SETFONT, SendMessageW(dialog, WM_GETFONT, 0, 0), TRUE);
}

static INT_PTR CALLBACK proc(HWND dialog, UINT message, WPARAM wparam, LPARAM lparam) {
    (void)wparam;
    if (message == WM_GETMINMAXINFO) {
        /* the layout as the code makes it, whatever this machine's screen (VVFP_WORK stands in for it) */
        ((MINMAXINFO *)lparam)->ptMaxTrackSize.x = 8000;
        ((MINMAXINFO *)lparam)->ptMaxTrackSize.y = 8000;
        return TRUE;
    }
    if (message == WM_INITDIALOG) {
        int badge;
        /* as the owner's picture shows them: both Doublers owned, their green checks the only ones shown */
        for (badge = 1100; badge < 1120; ++badge) {
            ShowWindow(GetDlgItem(dialog, badge), badge == 1103 || badge == 1104 ? SW_SHOW : SW_HIDE);
        }
        SetDlgItemTextW(dialog, 1003, L"Remove");
        SetDlgItemTextW(dialog, 1004, L"Remove");
        /* each companion's order: the island event pair, the game's own, then Revive (which lays them out) */
        add_button(dialog, 4091, "Custom Island Event", "1,000,000");
        add_button(dialog, 4090, "Pick Island Event", "1,000,000");
        add_button(dialog, 4093, "Choose Time Skip Amount", "1,000,000");
        if (g_game == 2) {
            add_button(dialog, 4092, "Pick Gong of Wonder Outcome", "1,000,000");
        }
        if (g_game == 3) {
            add_button(dialog, 4094, "Recharge Chief Powers", "1,000,000");
        }
        add_button(dialog, 4095, "Revive Buried/Disappeared Villagers", "100,000");
        vvfp_story_arrange(dialog);
        return TRUE;
    }
    return FALSE;
}

/* Skips a sz_Or_Ord field of a dialog template. */
static const WORD *skip_sz_or_ord(const WORD *p) {
    if (*p == 0x0000) {
        return p + 1;
    }
    if (*p == 0xFFFF) {
        return p + 2;
    }
    while (*p != 0) {
        ++p;
    }
    return p + 1;
}

static int text_width(HWND control, const WCHAR *text, int n) {
    SIZE size = { 0, 0 };
    HFONT font = (HFONT)SendMessageW(control, WM_GETFONT, 0, 0);
    HDC dc = GetDC(control);
    HGDIOBJ old = font != NULL ? SelectObject(dc, font) : NULL;
    GetTextExtentPoint32W(dc, text, n, &size);
    if (old != NULL) {
        SelectObject(dc, old);
    }
    ReleaseDC(control, dc);
    return size.cx;
}

static void json_string(const WCHAR *text) {
    char utf8[1024];
    const char *c;
    WideCharToMultiByte(CP_UTF8, 0, text, -1, utf8, sizeof utf8, NULL, NULL);
    putchar('"');
    for (c = utf8; *c; ++c) {
        if (*c == '"' || *c == '\\') {
            putchar('\\');
        }
        putchar(*c);
    }
    putchar('"');
}

static void dump(HWND dialog) {
    HWND child;
    int first = 1;
    printf("[");
    for (child = GetWindow(dialog, GW_CHILD); child != NULL; child = GetWindow(child, GW_HWNDNEXT)) {
        WCHAR text[512], cls[64];
        RECT rc;
        int n = GetWindowTextW(child, text, 512);
        LONG style = GetWindowLongW(child, GWL_STYLE);
        GetClassNameW(child, cls, 64);
        GetWindowRect(child, &rc);
        MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
        if ((style & SS_TYPEMASK) == SS_ICON && lstrcmpiW(cls, L"Static") == 0) {
            n = 0;
            text[0] = 0;
        }
        printf("%s{\"id\": %d, \"class\": ", first ? "" : ", ", (int)(short)GetDlgCtrlID(child));
        json_string(cls);
        printf(", \"text\": ");
        json_string(text);
        printf(", \"rect\": [%ld, %ld, %ld, %ld], \"text_width\": %d, \"visible\": %d, \"style\": %ld}", rc.left,
               rc.top, rc.right, rc.bottom, n > 0 ? text_width(child, text, n) : 0, (style & WS_VISIBLE) != 0,
               style);
        first = 0;
    }
    printf("]");
}

static void save_bmp(HWND dialog, const char *path) {
    RECT rc;
    int w, h, row;
    HDC screen, mem;
    HBITMAP bitmap;
    HGDIOBJ old;
    BITMAPINFOHEADER info;
    BITMAPFILEHEADER file;
    unsigned char *bits;
    FILE *out;
    GetWindowRect(dialog, &rc);
    w = rc.right - rc.left;
    h = rc.bottom - rc.top;
    screen = GetDC(NULL);
    mem = CreateCompatibleDC(screen);
    bitmap = CreateCompatibleBitmap(screen, w, h);
    old = SelectObject(mem, bitmap);
    /* on screen: as Windows shows it (scroll bar and frame included); past the screen's edge: drawn by WM_PRINT */
    PrintWindow(dialog, mem,
                rc.left >= 0 && rc.top >= 0 && rc.right <= GetSystemMetrics(SM_CXSCREEN)
                        && rc.bottom <= GetSystemMetrics(SM_CYSCREEN)
                    ? 2 /* PW_RENDERFULLCONTENT */
                    : 0);
    SelectObject(mem, old);
    memset(&info, 0, sizeof info);
    info.biSize = sizeof info;
    info.biWidth = w;
    info.biHeight = h;
    info.biPlanes = 1;
    info.biBitCount = 24;
    row = ((w * 3 + 3) / 4) * 4;
    bits = (unsigned char *)malloc((size_t)row * h);
    GetDIBits(mem, bitmap, 0, (UINT)h, bits, (BITMAPINFO *)&info, DIB_RGB_COLORS);
    memset(&file, 0, sizeof file);
    file.bfType = 0x4D42;
    file.bfOffBits = sizeof file + sizeof info;
    file.bfSize = file.bfOffBits + (DWORD)row * h;
    out = fopen(path, "wb");
    if (out != NULL) {
        fwrite(&file, sizeof file, 1, out);
        fwrite(&info, sizeof info, 1, out);
        fwrite(bits, (size_t)row, (size_t)h, out);
        fclose(out);
    }
    free(bits);
    DeleteObject(bitmap);
    DeleteDC(mem);
    ReleaseDC(NULL, screen);
}

int main(int argc, char **argv) {
    WCHAR dll[MAX_PATH];
    HMODULE module;
    HRSRC found;
    DWORD size;
    BYTE *copy;
    const WORD *p;
    HWND dialog;
    RECT client, window, work;
    MONITORINFO monitor;
    int scrolls;
    const char *env = getenv("VVFP_WORK");
    if (argc < 6) {
        fprintf(stderr, "usage: origins_layout_host <dll> <template> <game> <points> <free> [picture.bmp]\n");
        return 2;
    }
    MultiByteToWideChar(CP_ACP, 0, argv[1], -1, dll, MAX_PATH);
    g_game = atoi(argv[3]);
    g_free = atoi(argv[5]);
    if (env != NULL && sscanf(env, "%ld %ld", &work.right, &work.bottom) == 2) {
        work.left = 0;
        work.top = 0;
        g_work_given = 1;
        vvfp_story_work_override = &work;
    }
    module = LoadLibraryExW(dll, NULL, LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE);
    if (module == NULL) {
        fprintf(stderr, "cannot open %s\n", argv[1]);
        return 3;
    }
    found = FindResourceW(module, MAKEINTRESOURCEW(atoi(argv[2])), (LPCWSTR)RT_DIALOG);
    if (found == NULL) {
        fprintf(stderr, "no dialog %s\n", argv[2]);
        return 4;
    }
    size = SizeofResource(module, found);
    copy = (BYTE *)malloc(size);
    memcpy(copy, LockResource(LoadResource(module, found)), size);
    /* DLGTEMPLATEEX: the font's point size follows the menu, class and caption (a larger Windows text scale) */
    p = (const WORD *)copy;
    if (p[1] != 0xFFFF) {
        fprintf(stderr, "not a DIALOGEX\n");
        return 5;
    }
    p = (const WORD *)(copy + 26);
    p = skip_sz_or_ord(p); /* menu */
    p = skip_sz_or_ord(p); /* class */
    p = skip_sz_or_ord(p); /* caption */
    *(WORD *)p = (WORD)atoi(argv[4]);
    dialog = CreateDialogIndirectParamW(module, (LPCDLGTEMPLATEW)copy, NULL, proc, 0);
    if (dialog == NULL) {
        fprintf(stderr, "CreateDialogIndirectParamW failed: %lu\n", GetLastError());
        return 6;
    }
    GetClientRect(dialog, &client);
    GetWindowRect(dialog, &window);
    if (g_work_given) {
        monitor.rcWork = work;
    } else {
        monitor.cbSize = sizeof monitor;
        GetMonitorInfoW(MonitorFromWindow(dialog, MONITOR_DEFAULTTONEAREST), &monitor);
    }
    printf("{\"client\": [%ld, %ld], \"window\": [%ld, %ld, %ld, %ld], \"work\": [%ld, %ld, %ld, %ld], ",
           client.right, client.bottom, window.left, window.top, window.right, window.bottom, monitor.rcWork.left,
           monitor.rcWork.top, monitor.rcWork.right, monitor.rcWork.bottom);
    /* both scroll bars, always shown (scroll_both.h): 1 when the window carries both */
    printf("\"both_bars\": %d, ",
           (GetWindowLongW(dialog, GWL_STYLE) & (WS_HSCROLL | WS_VSCROLL)) == (WS_HSCROLL | WS_VSCROLL));
    scrolls = (GetWindowLongW(dialog, GWL_STYLE) & WS_VSCROLL) != 0;
    if (scrolls) {
        SCROLLINFO info;
        info.cbSize = sizeof info;
        info.fMask = SIF_ALL;
        GetScrollInfo(dialog, SB_VERT, &info);
        printf("\"vscroll\": [%d, %d, %u, %d], ", info.nMin, info.nMax, info.nPage, info.nPos);
    } else {
        printf("\"vscroll\": null, ");
    }
    printf("\"controls\": ");
    dump(dialog);
    if (scrolls) {
        SCROLLINFO info;
        info.cbSize = sizeof info;
        info.fMask = SIF_POS;
        /* one notch of the mouse wheel down, then the bottom */
        SendMessageW(dialog, WM_MOUSEWHEEL, MAKEWPARAM(0, (WORD)(short)-WHEEL_DELTA), 0);
        GetScrollInfo(dialog, SB_VERT, &info);
        printf(", \"wheel_pos\": %d", info.nPos);
        SendMessageW(dialog, WM_VSCROLL, SB_BOTTOM, 0);
        GetScrollInfo(dialog, SB_VERT, &info);
        printf(", \"bottom_pos\": %d, \"bottom\": ", info.nPos);
        dump(dialog);
    }
    printf("}\n");
    if (argc > 6) {
        SetWindowPos(dialog, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW);
        {
            /* let every control paint, then draw the whole window */
            MSG msg;
            DWORD until = GetTickCount() + 300;
            RedrawWindow(dialog, NULL, NULL, RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW);
            while (GetTickCount() < until) {
                while (PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE)) {
                    TranslateMessage(&msg);
                    DispatchMessageW(&msg);
                }
                Sleep(10);
            }
        }
        save_bmp(dialog, argv[6]);
    }
    DestroyWindow(dialog);
    return 0;
}
