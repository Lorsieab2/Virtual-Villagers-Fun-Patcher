/* VVFP Big Window -- the game's window opens big, at New Believers' size, 1024x768, in every game (the owner,
   2026-12-05: "Wow I like how VF1's window's so big! I want that for all games!!" -- and, asked whether that holds
   with the 4K filter off: "Always big").

   WHAT THE GAME DOES.  A New Home, The Lost Children, The Secret City and The Tree of Life open their window at the
   size of their 800x600 picture (New Believers at its 1024x768): SDL_CreateWindow(title, centered, centered, W, H,
   SDL_WINDOW_RESIZABLE), then SDL_SetWindowMinimumSize(W, H) and SDL_RenderSetLogicalSize(W, H) (docs/4k-filter-
   design.md sections 2 and 13).  The games are not DPI aware, so Windows shows that window times the Windows scaling
   (at 150%, New Believers' 1024x768 is about 1536x1152 on the screen) and stretches it itself.

   WHAT THIS COMPANION DOES.  It replaces one entry of the game's import table, SDL_CreateWindow: the game's window
   is made 1024x768 instead of 800x600.  Nothing else changes:
     * the game still draws its 800x600 picture, and SDL stretches it over the window exactly as it does for a
       window the player makes bigger or for full screen (the logical size the game sets); Windows then scales the
       window as it scales every window of a program that is not DPI aware -- the same plain scaling New Believers'
       window gets, no sharpening;
     * the minimum size stays the game's own 800x600; full screen, and the way back from it, are the game's own: its
       full-screen key saves the window's size before switching and puts it back after, so leaving full screen
       returns to this size;
     * on a screen too small for a 1024x768 window with its frame (the work area, in the game's own pixels), the
       window opens at the largest 4:3 size that fits, never smaller than the game's own size.
   New Believers already opens at 1024x768: nothing to do there (game 5 installs nothing).

   THE MOUSE.  In a window bigger than the picture, the stock games read the mouse in window pixels (SDL 2.0.3's
   SDL_GetMouseState is not converted to the picture); "VVFP Fullscreen Mouse.dll" (Fix Vanilla Bugs) converts it
   exactly as SDL converts its own events.  So this companion makes the window big ONLY when that companion is
   installed in this game (started earlier by VVFP Window Restore.dll, bit 20 of the third word; this one is bit
   26): without Fix Vanilla Bugs the window keeps the game's own size, and the mouse is never off.

   WITH THE 4K FILTER.  "VVFP Sharp Picture.dll" (bit 24, started before this one) already opens the window at
   1024x768 times the Windows scaling and draws it sharp.  When it is installed the game's SDL_CreateWindow entry
   is no longer SDL2.dll's own, and this companion installs nothing: one companion sizes the window, never two.

   ALL OR NONE.  Installed only for A New Home .. The Tree of Life, when SDL2.dll is loaded and reports 2.0.3, the
   game's one SDL_CreateWindow call is a call of its own import of that name, that import still holds SDL2.dll's own
   address, and VVFP Fullscreen Mouse.dll says it is installed.  No byte of the game's code or of SDL2.dll is written;
   no file is read or written; game files, art and saves are untouched.  Started by VVFP More Companions.dll (the
   third word) before WinMain, on the game's own thread.  No debug output. */
#include <windows.h>

#define BW_WINDOW_W 1024   /* New Believers' window, for every game */
#define BW_WINDOW_H 768

typedef struct {
    unsigned char major, minor, patch;
} bw_sdl_version;
typedef void(__cdecl *bw_get_version_fn)(bw_sdl_version *);
typedef void *(__cdecl *bw_create_window_fn)(const char *, int, int, int, int, unsigned int);
typedef int(__stdcall *bw_installed_fn)(void);

/* Per game: the window setup's SDL_CreateWindow call and the game's picture. */
static const struct {
    unsigned int call;
    int w, h;
} BW_GAMES[5] = {
    {0x40846A, 800, 600},    /* A New Home */
    {0x4086FA, 800, 600},    /* The Lost Children */
    {0x408D2A, 800, 600},    /* The Secret City */
    {0x408592, 800, 600},    /* The Tree of Life */
    {0x408572, 1024, 768},   /* New Believers: already this size */
};

static bw_create_window_fn g_create_window;
static int g_frame_w, g_frame_h;
static int g_installed;
#ifdef VVFP_TEST
static HMODULE g_test_module;   /* the harness's copy of the game, instead of this process's executable */
#endif

static HMODULE bw_sdl(void) {
    HMODULE sdl = GetModuleHandleA("SDL2.dll");
    bw_get_version_fn get_version;
    bw_sdl_version version;
    if (sdl == NULL) {
        return NULL;
    }
    get_version = (bw_get_version_fn)GetProcAddress(sdl, "SDL_GetVersion");
    if (get_version == NULL) {
        return NULL;
    }
    version.major = version.minor = version.patch = 0;
    get_version(&version);
    return version.major == 2 && version.minor == 0 && version.patch == 3 ? sdl : NULL;
}

/* The game's import table entry for SDL2.dll's `name`, or NULL. */
static void **bw_import(HMODULE module, const char *name) {
    const unsigned char *base = (const unsigned char *)module;
    const IMAGE_NT_HEADERS *nt = (const IMAGE_NT_HEADERS *)(base + ((const IMAGE_DOS_HEADER *)base)->e_lfanew);
    const IMAGE_DATA_DIRECTORY *dir = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    const IMAGE_IMPORT_DESCRIPTOR *d;
    if (dir->VirtualAddress == 0) {
        return NULL;
    }
    for (d = (const IMAGE_IMPORT_DESCRIPTOR *)(base + dir->VirtualAddress); d->Name != 0; ++d) {
        const IMAGE_THUNK_DATA *names;
        IMAGE_THUNK_DATA *slots;
        if (lstrcmpiA((const char *)(base + d->Name), "SDL2.dll") != 0 || d->OriginalFirstThunk == 0) {
            continue;
        }
        names = (const IMAGE_THUNK_DATA *)(base + d->OriginalFirstThunk);
        slots = (IMAGE_THUNK_DATA *)(base + d->FirstThunk);
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            if (!IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) &&
                lstrcmpA((const char *)((const IMAGE_IMPORT_BY_NAME *)(base + names->u1.AddressOfData))->Name,
                         name) == 0) {
                return (void **)&slots->u1.Function;
            }
        }
    }
    return NULL;
}

/* 1 when `site` is `call <thunk>` and the thunk is `jmp dword ptr [slot]`. */
static int bw_calls_slot(unsigned int site, void **slot) {
    const unsigned char *s = (const unsigned char *)(UINT_PTR)site;
    const unsigned char *thunk;
    if (s[0] != 0xE8) {
        return 0;
    }
    thunk = s + 5 + *(const int *)(s + 1);
    return thunk[0] == 0xFF && thunk[1] == 0x25 && *(void *const *)(thunk + 2) == (void *)slot;
}

/* 1 when "VVFP Fullscreen Mouse.dll" (Fix Vanilla Bugs) is loaded and installed in this game. */
static int bw_mouse_fixed(void) {
    HMODULE mouse = GetModuleHandleA("VVFP Fullscreen Mouse.dll");   /* only if it is already loaded */
    bw_installed_fn installed = mouse != NULL ? (bw_installed_fn)GetProcAddress(mouse, "VvfpFullscreenMouseInstalled")
                                              : NULL;
    return installed != NULL && installed() == 1;
}

/* The window's size: 1024x768, or the largest 4:3 size whose window fits the screen's work area; never smaller
   than the game's own picture. */
static void bw_size(int *w, int *h) {
    RECT work, frame = {0, 0, 0, 0};
    int room_w, room_h;
    *w = BW_WINDOW_W;
    *h = BW_WINDOW_H;
    if (!SystemParametersInfoW(SPI_GETWORKAREA, 0, &work, 0) ||
        !AdjustWindowRectEx(&frame, WS_OVERLAPPEDWINDOW, FALSE, 0)) {
        return;
    }
    room_w = (work.right - work.left) - (frame.right - frame.left);
    room_h = (work.bottom - work.top) - (frame.bottom - frame.top);
    if (room_w >= *w && room_h >= *h) {
        return;
    }
    if ((long long)room_w * BW_WINDOW_H <= (long long)room_h * BW_WINDOW_W) {
        *w = room_w;
        *h = MulDiv(room_w, BW_WINDOW_H, BW_WINDOW_W);
    } else {
        *h = room_h;
        *w = MulDiv(room_h, BW_WINDOW_W, BW_WINDOW_H);
    }
    if (*w < g_frame_w || *h < g_frame_h) {
        *w = g_frame_w;
        *h = g_frame_h;
    }
}

static void *__cdecl bw_create_window(const char *title, int x, int y, int w, int h, unsigned int flags) {
    if (w == g_frame_w && h == g_frame_h) {   /* the game's own window, at its own size */
        bw_size(&w, &h);
    }
    return g_create_window(title, x, y, w, h, flags);
}

/* 1 when the hook is installed (for the tests), else 0. */
int __stdcall VvfpBigWindowInstalled(void) {
    return g_installed;
}

#ifdef VVFP_TEST
/* The harness runs a copy of the game's code mapped into its own process: look at that copy's imports. */
void __stdcall VvfpBigWindowTestUseModule(HMODULE module) {
    g_test_module = module;
}
#endif

/* Called by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    HMODULE sdl, module;
    void **slot;
    DWORD old;
    (void)shipped;
    if (g_installed || game < 1 || game > 5) {
        return;
    }
    if (BW_GAMES[game - 1].w >= BW_WINDOW_W && BW_GAMES[game - 1].h >= BW_WINDOW_H) {
        return;   /* New Believers: its own window is already this size */
    }
    sdl = bw_sdl();
    if (sdl == NULL || !bw_mouse_fixed()) {
        return;
    }
    module = GetModuleHandleW(NULL);
#ifdef VVFP_TEST
    if (g_test_module != NULL) {
        module = g_test_module;
    }
#endif
    slot = bw_import(module, "SDL_CreateWindow");
    if (slot == NULL || *slot != (void *)GetProcAddress(sdl, "SDL_CreateWindow")) {
        return;   /* not SDL2.dll's own any more: the 4K filter (or someone else) sizes the window */
    }
    if (!bw_calls_slot(BW_GAMES[game - 1].call, slot)) {
        return;
    }
    g_frame_w = BW_GAMES[game - 1].w;
    g_frame_h = BW_GAMES[game - 1].h;
    g_create_window = (bw_create_window_fn)*slot;
    if (!VirtualProtect(slot, sizeof *slot, PAGE_READWRITE, &old)) {
        return;
    }
    *slot = (void *)bw_create_window;
    VirtualProtect(slot, sizeof *slot, old, &old);
    g_installed = 1;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
