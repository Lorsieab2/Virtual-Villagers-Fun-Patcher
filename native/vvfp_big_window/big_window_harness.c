/* big_window_harness -- "VVFP Big Window.dll" with a game's own executable, the games' own SDL2.dll and the full
   screen mouse fix, before any live test.

   usage: big_window_harness.exe <SDL2.dll folder> <game exe> <game 1-5> <Big Window test DLL>
                                 <"VVFP Fullscreen Mouse.dll" (its test build, under that name) | none> big|taken

   The game's executable (a stock copy) is mapped at its own base, 0x400000; its SDL2.dll imports are bound to the
   real SDL2.dll.  The full screen mouse fix (unless "none") and then Big Window are started as VVFP Window Restore.dll
   and VVFP More Companions.dll start them in the game, mouse fix first.  A window is made through the game's own
   imports, as the games make it (SDL_CreateWindow at the picture's size, resizable; the minimum size; the renderer;
   the ARGB8888 texture; the "linear" hint; the logical size), on a private desktop of its own that nobody sees (the
   software renderer).

     big     Big Window installed (games 1-4; New Believers installs nothing, its window is already 1024x768): the
             window opens at 1024x768 (or the largest 4:3 size the screen's work area holds, never below the picture);
             the minimum size is still the picture's; where the game reads the mouse (its SDL_GetMouseState import,
             through the mouse fix) is the picture's pixel SDL's own events give, exactly; after the game's
             full-screen round trip (its size saved, full screen, back, its size put back) the window is that size
             again.  With "none" (no Fix Vanilla Bugs): nothing installed, the window is the picture's own size.
     taken   the game's SDL_CreateWindow entry is already someone else's (as when the 4K filter is installed):
             nothing installed.

   Prints "ok <check>" / "FAIL <check>" and "== N check(s), M failure(s) ==".  Exit code 0 only with no failure. */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../shared/harness_redirect_documents.h"

typedef int(__cdecl *init_fn)(unsigned int);
typedef void *(__cdecl *create_window_fn)(const char *, int, int, int, int, unsigned int);
typedef void *(__cdecl *create_renderer_fn)(void *, int, unsigned int);
typedef void *(__cdecl *create_texture_fn)(void *, unsigned int, int, int, int);
typedef int(__cdecl *hint_fn)(const char *, const char *);
typedef int(__cdecl *logical_fn)(void *, int, int);
typedef void(__cdecl *window_size_fn)(void *, int, int);
typedef void(__cdecl *get_window_size_fn)(void *, int *, int *);
typedef int(__cdecl *fullscreen_fn)(void *, unsigned int);
typedef unsigned int(__cdecl *mouse_state_fn)(int *, int *);
typedef int(__cdecl *poll_fn)(void *);
typedef int(__cdecl *wm_info_fn)(void *, void *);
typedef int(__cdecl *int_ptr_fn)(void *);
typedef void(__cdecl *quit_fn)(void);
typedef void(__stdcall *startup_fn)(int, unsigned int);
typedef int(__stdcall *installed_fn)(void);
typedef void(__stdcall *use_module_fn)(HMODULE);

static const struct {
    int w, h;
} GAMES[5] = {{800, 600}, {800, 600}, {800, 600}, {800, 600}, {1024, 768}};

static HMODULE g_sdl;
static unsigned char *g_image;
static poll_fn s_poll;
static int g_checks, g_failures;
static create_window_fn g_real_create_window;
static HWND g_hwnd;

static void check(int condition, const char *name) {
    ++g_checks;
    if (!condition) {
        ++g_failures;
    }
    printf("%s %s\n", condition ? "ok" : "FAIL", name);
}

static void __stdcall unexpected_import(void) {
    printf("FAIL the game's code called an import other than SDL2.dll's\n");
    ExitProcess(20);
}

/* Map the executable at its own base; bind SDL2.dll's imports; trap the others.  0 on failure. */
static int map_game(const char *path) {
    HANDLE file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    DWORD size, got;
    unsigned char *raw;
    IMAGE_NT_HEADERS *nt;
    IMAGE_SECTION_HEADER *section;
    IMAGE_IMPORT_DESCRIPTOR *d;
    int i;
    if (file == INVALID_HANDLE_VALUE) {
        return 0;
    }
    size = GetFileSize(file, NULL);
    raw = (unsigned char *)malloc(size);
    if (raw == NULL || !ReadFile(file, raw, size, &got, NULL) || got != size) {
        CloseHandle(file);
        return 0;
    }
    CloseHandle(file);
    nt = (IMAGE_NT_HEADERS *)(raw + ((IMAGE_DOS_HEADER *)raw)->e_lfanew);
    g_image = (unsigned char *)VirtualAlloc((void *)(UINT_PTR)nt->OptionalHeader.ImageBase,
                                            nt->OptionalHeader.SizeOfImage, MEM_COMMIT, PAGE_EXECUTE_READWRITE);
    if (g_image != (unsigned char *)(UINT_PTR)nt->OptionalHeader.ImageBase) {
        printf("FAIL the game's base is taken in this process\n");
        return 0;
    }
    memcpy(g_image, raw, nt->OptionalHeader.SizeOfHeaders);
    section = IMAGE_FIRST_SECTION(nt);
    for (i = 0; i < nt->FileHeader.NumberOfSections; ++i) {
        memcpy(g_image + section[i].VirtualAddress, raw + section[i].PointerToRawData,
               min(section[i].SizeOfRawData,
                   section[i].Misc.VirtualSize ? section[i].Misc.VirtualSize : section[i].SizeOfRawData));
    }
    free(raw);
    nt = (IMAGE_NT_HEADERS *)(g_image + ((IMAGE_DOS_HEADER *)g_image)->e_lfanew);
    for (d = (IMAGE_IMPORT_DESCRIPTOR *)(g_image +
                                         nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
         d->Name != 0; ++d) {
        int sdl = lstrcmpiA((const char *)(g_image + d->Name), "SDL2.dll") == 0;
        IMAGE_THUNK_DATA *names = (IMAGE_THUNK_DATA *)(g_image + d->OriginalFirstThunk);
        IMAGE_THUNK_DATA *slots = (IMAGE_THUNK_DATA *)(g_image + d->FirstThunk);
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            void *target = (void *)unexpected_import;
            if (sdl && !IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal)) {
                const char *name = (const char *)((IMAGE_IMPORT_BY_NAME *)(g_image + names->u1.AddressOfData))->Name;
                target = (void *)GetProcAddress(g_sdl, name);
                if (target == NULL) {
                    printf("FAIL SDL2.dll has no %s\n", name);
                    return 0;
                }
            }
            slots->u1.Function = (DWORD)(UINT_PTR)target;
        }
    }
    return 1;
}

static void **game_import(const char *name) {
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(g_image + ((IMAGE_DOS_HEADER *)g_image)->e_lfanew);
    IMAGE_IMPORT_DESCRIPTOR *d;
    for (d = (IMAGE_IMPORT_DESCRIPTOR *)(g_image +
                                         nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
         d->Name != 0; ++d) {
        IMAGE_THUNK_DATA *names = (IMAGE_THUNK_DATA *)(g_image + d->OriginalFirstThunk);
        IMAGE_THUNK_DATA *slots = (IMAGE_THUNK_DATA *)(g_image + d->FirstThunk);
        if (lstrcmpiA((const char *)(g_image + d->Name), "SDL2.dll") != 0) {
            continue;
        }
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            if (!IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) &&
                strcmp((const char *)((IMAGE_IMPORT_BY_NAME *)(g_image + names->u1.AddressOfData))->Name, name) == 0) {
                return (void **)&slots->u1.Function;
            }
        }
    }
    printf("FAIL the game imports no %s\n", name);
    ExitProcess(21);
}

/* Someone else's SDL_CreateWindow entry (as the 4K filter's): passes the call on unchanged. */
static void *__cdecl other_create_window(const char *title, int x, int y, int w, int h, unsigned int flags) {
    return g_real_create_window(title, x, y, w, h, flags);
}

/* The size the companion should choose: 1024x768, or the largest 4:3 size whose window fits the work area, never
   below the picture (worked out here on its own, from the same Windows facts). */
static void expected_size(int fw, int fh, int *w, int *h) {
    RECT work, frame = {0, 0, 0, 0};
    int room_w, room_h;
    *w = 1024;
    *h = 768;
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &work, 0);
    AdjustWindowRectEx(&frame, WS_OVERLAPPEDWINDOW, FALSE, 0);
    room_w = (work.right - work.left) - (frame.right - frame.left);
    room_h = (work.bottom - work.top) - (frame.bottom - frame.top);
    printf("   the work area %ldx%ld, the window's frame %ldx%ld\n", work.right - work.left, work.bottom - work.top,
           frame.right - frame.left, frame.bottom - frame.top);
    if (room_w >= 1024 && room_h >= 768) {
        return;
    }
    if (room_w * 3 <= room_h * 4) {
        *w = room_w;
        *h = MulDiv(room_w, 3, 4);
    } else {
        *h = room_h;
        *w = MulDiv(room_h, 4, 3);
    }
    if (*w < fw || *h < fh) {
        *w = fw;
        *h = fh;
    }
}

static void drain(void) {
    unsigned char event[64];
    MSG message;
    while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    while (s_poll(event)) {
    }
}

/* A move to window pixel (x, y): where SDL's own event puts it in the picture, and what the game reads. */
static int move(int x, int y, int *sdl_x, int *sdl_y, int *game_x, int *game_y) {
    unsigned char event[64];
    MSG leave;
    int seen = 0;
    drain();
    SendMessageW(g_hwnd, WM_MOUSEMOVE, 0, MAKELPARAM(x, y));
    /* Nobody's pointer is on this private desktop, so Windows posts WM_MOUSELEAVE at once; a real pointer over the
       game sends no such message. */
    while (PeekMessageW(&leave, g_hwnd, WM_MOUSELEAVE, WM_MOUSELEAVE, PM_REMOVE)) {
    }
    while (s_poll(event)) {
        if (*(unsigned int *)event == 0x400u && !seen) {   /* SDL_MOUSEMOTION */
            *sdl_x = *(int *)(event + 20);
            *sdl_y = *(int *)(event + 24);
            seen = 1;
        }
    }
    ((mouse_state_fn)*game_import("SDL_GetMouseState"))(game_x, game_y);
    return seen;
}

static int run(int argc, char **argv) {
    char path[MAX_PATH * 2], desktop_name[64], name[256];
    HDESK desktop;
    int game, big, taken, with_mouse, installed, fw, fh, ww = 0, wh = 0, want_w, want_h;
    HMODULE fix, mouse;
    startup_fn startup;
    installed_fn is_installed;
    use_module_fn use_module;
    void *window, *renderer;
    unsigned char info[64];
    get_window_size_fn s_get_size;

    {
        MEMORY_BASIC_INFORMATION mbi;
        VirtualQuery((void *)0x400000, &mbi, sizeof mbi);
        if (!(mbi.State == MEM_RESERVE && mbi.AllocationBase == (void *)0x400000)) {
            /* Windows maps its own data into low addresses while a process starts: start again, suspended, with
               0x400000 held for the game's executable, and pass on the exit code. */
            STARTUPINFOW si;
            PROCESS_INFORMATION pi;
            DWORD code = 1;
            if (GetEnvironmentVariableA("VVFP_BIG_WINDOW_CHILD", path, sizeof path) != 0) {
                printf("FAIL 0x400000 could not be held for the game\n");
                return 2;
            }
            SetEnvironmentVariableA("VVFP_BIG_WINDOW_CHILD", "1");
            memset(&si, 0, sizeof si);
            si.cb = sizeof si;
            si.dwFlags = STARTF_USESTDHANDLES;
            si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
            si.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
            si.hStdError = GetStdHandle(STD_ERROR_HANDLE);
            if (!CreateProcessW(NULL, GetCommandLineW(), NULL, NULL, TRUE, CREATE_SUSPENDED, NULL, NULL, &si, &pi)) {
                printf("FAIL start the harness again (%lu)\n", GetLastError());
                return 2;
            }
            if (VirtualAllocEx(pi.hProcess, (void *)0x400000, 0x1000000, MEM_RESERVE, PAGE_EXECUTE_READWRITE) !=
                (void *)0x400000) {
                printf("FAIL hold 0x400000 in the started copy (%lu)\n", GetLastError());
                TerminateProcess(pi.hProcess, 2);
                return 2;
            }
            ResumeThread(pi.hThread);
            WaitForSingleObject(pi.hProcess, INFINITE);
            GetExitCodeProcess(pi.hProcess, &code);
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
            return (int)code;
        }
    }
    if (argc < 7) {
        printf("usage: big_window_harness <SDL2.dll folder> <game exe> <game> <companion> <mouse fix|none> "
               "big|taken\n");
        return 2;
    }
    game = atoi(argv[3]);
    with_mouse = strcmp(argv[5], "none") != 0;
    big = strcmp(argv[6], "big") == 0;
    taken = strcmp(argv[6], "taken") == 0;
    if (game < 1 || game > 5 || (!big && !taken)) {
        return 2;
    }
    fw = GAMES[game - 1].w;
    fh = GAMES[game - 1].h;

    sprintf_s(desktop_name, sizeof desktop_name, "vvfp_big_window_%lu", GetCurrentProcessId());
    desktop = CreateDesktopA(desktop_name, NULL, NULL, 0, GENERIC_ALL, NULL);
    if (desktop == NULL || !SetThreadDesktop(desktop)) {
        printf("FAIL private desktop (%lu)\n", GetLastError());
        return 3;
    }
    sprintf_s(path, sizeof path, "%s\\SDL2.dll", argv[1]);
    g_sdl = LoadLibraryA(path);
    if (g_sdl == NULL || !map_game(argv[2])) {
        printf("FAIL load SDL2.dll or map %s\n", argv[2]);
        return 4;
    }
    s_poll = (poll_fn)GetProcAddress(g_sdl, "SDL_PollEvent");
    if (with_mouse) {
        /* VVFP Window Restore.dll starts the mouse fix first (bit 20; Big Window is bit 26). */
        mouse = LoadLibraryA(argv[5]);
        startup = mouse ? (startup_fn)GetProcAddress(mouse, "VvfpStartup") : NULL;
        use_module = mouse ? (use_module_fn)GetProcAddress(mouse, "VvfpFullscreenMouseTestUseModule") : NULL;
        is_installed = mouse ? (installed_fn)GetProcAddress(mouse, "VvfpFullscreenMouseInstalled") : NULL;
        if (!startup || !use_module || !is_installed || GetModuleHandleA("VVFP Fullscreen Mouse.dll") != mouse) {
            printf("FAIL the mouse fix's test build, loaded as \"VVFP Fullscreen Mouse.dll\"\n");
            return 5;
        }
        use_module((HMODULE)g_image);
        startup(game, 0);
        check(is_installed() == 1, "the full screen mouse fix is installed");
    }
    if (taken) {
        void **slot = game_import("SDL_CreateWindow");
        g_real_create_window = (create_window_fn)*slot;
        *slot = (void *)other_create_window;
    }
    fix = LoadLibraryA(argv[4]);
    startup = fix ? (startup_fn)GetProcAddress(fix, "VvfpStartup") : NULL;
    is_installed = fix ? (installed_fn)GetProcAddress(fix, "VvfpBigWindowInstalled") : NULL;
    use_module = fix ? (use_module_fn)GetProcAddress(fix, "VvfpBigWindowTestUseModule") : NULL;
    if (!startup || !is_installed || !use_module) {
        printf("FAIL companion exports\n");
        return 6;
    }
    use_module((HMODULE)g_image);
    startup(game, 0);
    installed = is_installed();
    big = big && with_mouse && game <= 4;
    if (taken) {
        check(installed == 0, "nothing installed when the game's SDL_CreateWindow entry is already someone else's");
        check(*game_import("SDL_CreateWindow") == (void *)other_create_window, "the other entry is left as it was");
    } else if (game == 5) {
        check(installed == 0, "New Believers: nothing installed (its window is already 1024x768)");
    } else if (!with_mouse) {
        check(installed == 0, "without the full screen mouse fix (Fix Vanilla Bugs): nothing installed");
    } else {
        check(installed == 1, "installed with the stock SDL 2.0.3 and game and the mouse fix");
    }

    ((hint_fn)GetProcAddress(g_sdl, "SDL_SetHint"))("SDL_RENDER_DRIVER", "software");
    if (((init_fn)GetProcAddress(g_sdl, "SDL_Init"))(0x20u) != 0) {
        printf("FAIL SDL_Init\n");
        return 7;
    }
    /* As the games (the window setup, docs/4k-filter-design.md section 13): through the game's own imports. */
    window = ((create_window_fn)*game_import("SDL_CreateWindow"))("big_window_harness", 0x2FFF0000, 0x2FFF0000, fw, fh,
                                                                  0x20u);
    if (window != NULL) {
        ((window_size_fn)*game_import("SDL_SetWindowMinimumSize"))(window, fw, fh);
    }
    renderer = window ? ((create_renderer_fn)*game_import("SDL_CreateRenderer"))(window, -1, 0) : NULL;
    if (renderer == NULL || ((create_texture_fn)*game_import("SDL_CreateTexture"))(renderer, 0x16362004u, 1, fw,
                                                                                   fh) == NULL) {
        printf("FAIL SDL window, renderer or texture\n");
        return 8;
    }
    ((hint_fn)*game_import("SDL_SetHint"))("SDL_RENDER_SCALE_QUALITY", "linear");
    ((logical_fn)*game_import("SDL_RenderSetLogicalSize"))(renderer, fw, fh);
    memset(info, 0, sizeof info);
    info[0] = 2;
    info[2] = 3;
    if (!((wm_info_fn)GetProcAddress(g_sdl, "SDL_GetWindowWMInfo"))(window, info) ||
        (g_hwnd = *(HWND *)(info + 8)) == NULL) {
        printf("FAIL window handle\n");
        return 9;
    }
    ((int_ptr_fn)GetProcAddress(g_sdl, "SDL_RenderClear"))(renderer);
    ((int_ptr_fn)GetProcAddress(g_sdl, "SDL_RenderPresent"))(renderer);
    drain();

    if (big) {
        expected_size(fw, fh, &want_w, &want_h);
    } else {
        want_w = fw;
        want_h = fh;
    }
    {
        RECT client;
        GetClientRect(g_hwnd, &client);
        sprintf_s(name, sizeof name, "the window opens at %dx%d (%s): %ldx%ld", want_w, want_h,
                  big ? "New Believers' size, or what the screen holds" : "the game's own size", client.right,
                  client.bottom);
        check(client.right == want_w && client.bottom == want_h, name);
    }
    {
        int mw = 0, mh = 0;
        ((get_window_size_fn)GetProcAddress(g_sdl, "SDL_GetWindowMinimumSize"))(window, &mw, &mh);
        sprintf_s(name, sizeof name, "the minimum size is still the picture's (%dx%d)", mw, mh);
        check(mw == fw && mh == fh, name);
    }
    {
        /* The mouse: the game reads the picture's pixel under the pointer, as SDL's own events say. */
        static const int at[6][2] = {{0, 0}, {1, 1}, {-1, -1}, {2, 1}, {1, 3}, {3, 2}};   /* -1: the last pixel */
        int i, worst = 0, seen = 0, sx = 0, sy = 0, gx = 0, gy = 0;
        s_get_size = (get_window_size_fn)GetProcAddress(g_sdl, "SDL_GetWindowSize");
        s_get_size(window, &ww, &wh);
        move(ww / 2 + 1, wh / 2 + 1, &sx, &sy, &gx, &gy);   /* SDL drops a move to where its mouse already is */
        for (i = 0; i < 6; ++i) {
            int x = at[i][0] < 0 ? ww - 1 : at[i][0] * ww / 4, y = at[i][1] < 0 ? wh - 1 : at[i][1] * wh / 4;
            if (x == ww / 2 + 1 && y == wh / 2 + 1) {
                continue;
            }
            if (move(x, y, &sx, &sy, &gx, &gy)) {
                int dx = abs(gx - sx), dy = abs(gy - sy);
                ++seen;
                if (dx > worst) worst = dx;
                if (dy > worst) worst = dy;
                printf("   window (%d,%d): SDL's event (%d,%d), the game reads (%d,%d)\n", x, y, sx, sy, gx, gy);
            }
        }
        sprintf_s(name, sizeof name, "the game reads the picture's pixel under the pointer, exactly (%d moves, "
                  "largest difference %d)", seen, worst);
        check(seen >= 5 && worst == 0, name);
    }
    {
        /* The game's full-screen key (A New Home 0x4038B0 ... ): the size saved, full screen desktop, back, the
           size put back. */
        int sw = 0, sh = 0;
        RECT client;
        s_get_size(window, &sw, &sh);
        ((fullscreen_fn)*game_import("SDL_SetWindowFullscreen"))(window, 0x1001u);
        drain();
        ((fullscreen_fn)*game_import("SDL_SetWindowFullscreen"))(window, 0);
        drain();
        ((window_size_fn)*game_import("SDL_SetWindowSize"))(window, sw, sh);
        drain();
        GetClientRect(g_hwnd, &client);
        sprintf_s(name, sizeof name, "back from full screen: the window is %ldx%ld again (was %dx%d)", client.right,
                  client.bottom, want_w, want_h);
        check(client.right == want_w && client.bottom == want_h, name);
    }
    ((quit_fn)GetProcAddress(g_sdl, "SDL_Quit"))();
    printf("== %d check(s), %d failure(s) ==\n", g_checks, g_failures);
    return g_failures ? 1 : 0;
}

int main(int argc, char **argv) {
    /* Never the real Documents (the owner, 2026-10-10): a throwaway %TEMP% Documents, in this process and in the
       copy run() starts, before anything is loaded. */
    if (!harness_redirect_documents_process()) return 2;
    return run(argc, argv);
}
