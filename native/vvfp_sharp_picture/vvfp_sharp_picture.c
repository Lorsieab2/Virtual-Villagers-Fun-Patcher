/* VVFP Sharp Picture -- Sharp Full Screen Picture (AI 4K Filter): the game's picture drawn sharp at the screen's own
   size (the owner, 2026-11-26: "I prefer a filter made by you. 4k please"; 2026-11-27: filter E, automatic step-down,
   bars or stretch, VV5's window size for every game, the row off by default).  Design and measurements:
   docs/4k-filter-design.md.  All five games (the owner, 2026-12-03: "in all games").

   THE PICTURE KIT.  The drawing itself is the picture kit's (native/common/sharp_picture.h and sharp_picture.hlsl,
   copied byte for byte from the Fish & Plant Tycoon Fix Patcher, which owns them; src/picture_kit/SHA256SUMS): the
   same Direct3D 9Ex device on the game's window in every patcher, and the Picture tab's styles (the owner,
   2026-12-08/09): "AI 4K Filter" (the default) and "Pixel-Sharp", and the AI 4K Filter's Strength (picture kit v5:
   lerp(Pixel-Sharp, AI 4K Filter, Strength / 100), 50 the default).  Upscaled Art is not used (the owner,
   2026-12-09: "cancel them. the filter is fine").  This file gives only what is Virtual Villagers' own: the game's
   SDL 2.0.3 imports, the window, the clicks on the bars.

   WHAT THE GAME DOES.  Each frame its frame routine (A New Home 0x403830 ... New Believers 0x404680) hands SDL 2.0.3
   its finished picture (800x600, or 1024x768 in New Believers) with SDL_UpdateTexture, then SDL_RenderClear,
   SDL_RenderCopy and SDL_RenderPresent, and SDL stretches it to the window nearest-neighbour; the games are not
   DPI aware, so with Windows scaling (150% on many laptops) Windows stretches that again, blurred.

   WHAT THIS COMPANION DOES.
     * The game becomes DPI aware (SetProcessDpiAwarenessContext, system aware; before WinMain), so its window and
       full screen are the screen's real pixels; the game's window opens at 1024x768 times the Windows scaling
       (its SDL_CreateWindow import; New Believers' own size, now for every game), as big on the screen as New
       Believers' window was.
     * Its SDL_UpdateTexture import keeps a copy of the finished picture; SDL_RenderClear and SDL_RenderCopy then
       do nothing and SDL_RenderPresent draws the picture with the kit (sp_ready, sp_render) and presents it.  The style, the Strength and the fit are the Picture tab's and the row's Settings window's, in
       "Sharp Picture.ini" beside this DLL ([Sharp Picture] Style=ai-4k|pixel-sharp, Stretch=0|1, Strength=0..100;
       read by the kit's sp_read_style; missing: the AI 4K Filter with black bars; a missing or bad Strength: 50).
     * A click on a black bar does nothing (SDL's event filter drops the press and its release).  Where the mouse
       is in the game's picture is "VVFP Fullscreen Mouse.dll"'s work (Fix Vanilla Bugs); it asks this companion
       for the picture's rectangle (VvfpSharpPictureRect) while the filter draws, so bars and stretch both map.
     * Any Direct3D failure: the filter stops for the session and SDL draws as before (its texture is given the
       game's latest picture first).
     * SPEED (the owner, 2026-12-10: lag with popups and changing screens; "for the final release, please optimize
       the game speed with the upscale work as much as possible").  The device, shaders, textures and targets are
       made once; a new window size (full screen on or off, a resize) only resizes the swap chain with ResetEx,
       which keeps them all (vv_resize; the device is made again only if ResetEx fails).  A picture the same as the
       last one, byte for byte, is neither uploaded nor drawn again: the window already shows it (drawn again after
       any SDL window event, a new window size, a present that did not show, and every VV_REDRAW_FRAMES frames).
       Title screens, menus and popups that stop the game's animation therefore cost almost nothing.  A changed
       picture reaches the kit's frame texture through system-memory copies used in turn (UpdateTexture), so the
       game's thread never waits for the GPU there.  SDL's own texture is not updated while the filter draws (SDL
       does not draw then; its upload took 2-6 ms a frame).  What is shown is the same, pixel for pixel.

   ALL OR NONE.  Installed only when SDL2.dll is loaded and reports 2.0.3, the game's frame routine calls its
   SDL_UpdateTexture, SDL_RenderClear, SDL_RenderCopy and SDL_RenderPresent imports in that order, those imports and
   SDL_CreateWindow still hold SDL2.dll's own addresses.  No byte of the game's code or of SDL2.dll is written; game
   files, art and saves are untouched.  No debug output. */

/* The game's picture: its size is known at start (VvfpStartup), so the kit's frame size is these two. */
static int g_frame_w, g_frame_h;
#define SP_FRAME_W g_frame_w
#define SP_FRAME_H g_frame_h
#include "../common/sharp_picture.h"

#include "../shared/patcher_files.h"

#define SP_SETTINGS_FILE "Sharp Picture.ini"
#define SP_WINDOW_W 1024        /* New Believers' window, for every game */
#define SP_WINDOW_H 768

typedef struct {
    unsigned char major, minor, patch;
} sp_sdl_version;
typedef void(__cdecl *sp_get_version_fn)(sp_sdl_version *);
typedef void *(__cdecl *sp_create_window_fn)(const char *, int, int, int, int, unsigned int);
typedef int(__cdecl *sp_update_texture_fn)(void *, const void *, const void *, int);
typedef int(__cdecl *sp_renderer_fn)(void *);
typedef int(__cdecl *sp_copy_fn)(void *, void *, const void *, const void *);
typedef void(__cdecl *sp_present_fn)(void *);
typedef int(__cdecl *sp_wm_info_fn)(void *, void *);
typedef int(__cdecl *sp_event_filter_fn)(void *, void *);
typedef void(__cdecl *sp_set_filter_fn)(sp_event_filter_fn, void *);
typedef BOOL(WINAPI *sp_dpi_context_fn)(HANDLE);

/* Per game: the frame routine and the game's picture. */
static const struct {
    unsigned int frame;
    int w, h;
} SP_GAMES[5] = {
    {0x403830, 800, 600},   /* A New Home */
    {0x403AC0, 800, 600},   /* The Lost Children */
    {0x4040E0, 800, 600},   /* The Secret City */
    {0x4046F0, 800, 600},   /* The Tree of Life */
    {0x404680, 1024, 768},  /* New Believers */
};

static sp_create_window_fn g_create_window;
static sp_update_texture_fn g_update_texture;
static sp_renderer_fn g_render_clear;
static sp_copy_fn g_render_copy;
static sp_present_fn g_render_present;
static sp_wm_info_fn g_wm_info;
static sp_set_filter_fn g_set_filter;

static int g_installed;
static int g_dpi;               /* the system's DPI once the process is DPI aware */
static HWND g_hwnd;
static volatile LONG g_active;  /* 1 while our device draws the game's picture */
static unsigned char *g_picture;     /* the game's last finished picture (g_frame_w x g_frame_h, 32 bits a pixel) */
static int g_frame_ready;       /* g_picture holds a picture */
static unsigned char g_dropped[8];   /* a press on a bar was dropped: drop its release too (per button) */

/* An unchanged picture is not drawn again.  g_changed: g_picture differs from what the kit's frame texture holds;
   g_shown: the window shows the last drawing at g_shown_w x g_shown_h; g_since_drawn: frames since the last drawing;
   g_expose: set by any SDL window event (shown, exposed, moved, resized, restored ...). */
#define VV_REDRAW_FRAMES 60
static int g_changed, g_shown, g_shown_w, g_shown_h, g_since_drawn;
static volatile LONG g_expose;
/* SDL's own texture is not updated while our device draws: g_sdl_stale says g_picture is newer than it; vv_fail
   gives it g_picture before SDL draws again. */
static void *g_sdl_texture;
static int g_sdl_stale;
/* The picture goes to the kit's sp_frame through these system-memory textures, used in turn (UpdateTexture), made
   for g_staging_dev: writing one never waits for the GPU, as locking sp_frame did. */
#define VV_STAGING 3
static IDirect3DTexture9 *g_staging[VV_STAGING];
static IDirect3DDevice9Ex *g_staging_dev;
static int g_staging_next;
static IDirect3DDevice9Ex *g_frame_dev;   /* the device whose sp_frame holds g_picture (compared, never used) */

/* ---- checks ----------------------------------------------------------------------------------------------------- */

static HMODULE sp_sdl(void) {
    HMODULE sdl = GetModuleHandleA("SDL2.dll");
    sp_get_version_fn get_version;
    sp_sdl_version version;
    if (sdl == NULL) {
        return NULL;
    }
    get_version = (sp_get_version_fn)GetProcAddress(sdl, "SDL_GetVersion");
    if (get_version == NULL) {
        return NULL;
    }
    version.major = version.minor = version.patch = 0;
    get_version(&version);
    return version.major == 2 && version.minor == 0 && version.patch == 3 ? sdl : NULL;
}

/* The game's import table entry for SDL2.dll's `name`, or NULL. */
static void **sp_import(HMODULE module, const char *name) {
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

/* 1 when the frame routine's first 0x48 bytes call the thunks of the four imports, in this order. */
static int sp_frame_calls(unsigned int frame, void **const slots[4]) {
    const unsigned char *s = (const unsigned char *)(UINT_PTR)frame;
    int i, found = 0;
    for (i = 0; i < 0x48 && found < 4; ++i) {
        const unsigned char *thunk;
        if (s[i] != 0xE8) {
            continue;
        }
        thunk = s + i + 5 + *(const int *)(s + i + 1);
        if (thunk[0] == 0xFF && thunk[1] == 0x25 && *(void *const *)(thunk + 2) == (void *)slots[found]) {
            ++found;
            i += 4;
        }
    }
    return found == 4;
}

static void sp_set(void **slot, void *value) {
    DWORD old;
    if (VirtualProtect(slot, sizeof *slot, PAGE_READWRITE, &old)) {
        *slot = value;
        VirtualProtect(slot, sizeof *slot, old, &old);
    }
}

/* ---- the picture's place in the window ---------------------------------------------------------------------------- */

static int sp_client(int *w, int *h) {
    RECT r;
    if (g_hwnd == NULL || !GetClientRect(g_hwnd, &r) || r.right <= 0 || r.bottom <= 0) {
        return 0;
    }
    *w = r.right;
    *h = r.bottom;
    return 1;
}

/* For VVFP Fullscreen Mouse.dll: the game's picture in the window's pixels while this filter draws it; 0 when SDL
   draws (then SDL's own viewport is the picture's place). */
int __stdcall VvfpSharpPictureRect(int *x, int *y, int *w, int *h) {
    int cw, ch;
    if (!g_active || !sp_client(&cw, &ch)) {
        return 0;
    }
    sp_fit(cw, ch, x, y, w, h);
    return 1;
}

/* A press on a black bar does nothing (and nor does its release). */
static int __cdecl sp_filter(void *userdata, void *event) {
    unsigned int type = *(const unsigned int *)event;
    (void)userdata;
    if (type == 0x200u) {   /* SDL_WINDOWEVENT: the next picture is drawn even if unchanged */
        InterlockedExchange(&g_expose, 1);
    }
    if (g_active && !sp_stretch && (type == 0x401u || type == 0x402u)) {   /* SDL_MOUSEBUTTONDOWN / UP */
        unsigned char button = ((const unsigned char *)event)[16] & 7;
        int ex = *(const int *)((const unsigned char *)event + 20), ey = *(const int *)((const unsigned char *)event + 24);
        int cw, ch, x, y, w, h;
        if (type == 0x402u && g_dropped[button]) {
            g_dropped[button] = 0;
            return 0;
        }
        if (type == 0x401u && sp_client(&cw, &ch)) {
            sp_fit(cw, ch, &x, &y, &w, &h);
            if (ex < x || ey < y || ex >= x + w || ey >= y + h) {
                g_dropped[button] = 1;
                return 0;
            }
        }
    }
    return 1;
}

/* ---- drawing (the kit's) ------------------------------------------------------------------------------------------ */

static void vv_free_staging(void) {
    int i;
    for (i = 0; i < VV_STAGING; ++i) {
        SP_RELEASE(g_staging[i]);
    }
    g_staging_dev = NULL;
    g_frame_dev = NULL;
}

/* The filter stops for the session: SDL draws, its texture first given the game's latest picture. */
static void vv_fail(void) {
    InterlockedExchange(&g_active, 0);
    vv_free_staging();
    sp_fail();
    if (g_sdl_stale && g_sdl_texture != NULL && g_picture != NULL) {
        g_update_texture(g_sdl_texture, NULL, g_picture, g_frame_w * 4);
    }
    g_sdl_stale = 0;
}

/* A new window size (full screen on or off, a resize): only the swap chain changes size.  Direct3D 9Ex keeps the
   shaders, textures and render targets across ResetEx, so the kit's sp_ready finds the device ready at the new size
   and makes nothing again; if ResetEx fails, the device goes and sp_ready makes one of the new size, as before. */
#ifdef VVFP_TEST
static int g_test_makes, g_test_resets, g_test_rebuilds;   /* devices made, ResetEx done, devices made again */
#endif

static void vv_resize(int cw, int ch) {
    D3DPRESENT_PARAMETERS pp;
    int i;
    if (sp_dev == NULL || sp_hwnd != g_hwnd ||
        ((int)sp_pp.BackBufferWidth == cw && (int)sp_pp.BackBufferHeight == ch)) {
        return;
    }
    /* ResetEx gets a copy: it may write the parameters back (a zero size becomes the window's, Codex on PR #990),
       and sp_pp must hold exactly the size asked for, or the kit's sp_ready would see a mismatch and make the
       device again. */
    pp = sp_pp;
    pp.BackBufferWidth = cw;
    pp.BackBufferHeight = ch;
    if (SUCCEEDED(IDirect3DDevice9Ex_ResetEx(sp_dev, &pp, NULL))) {
        sp_pp.BackBufferWidth = cw;
        sp_pp.BackBufferHeight = ch;
#ifdef VVFP_TEST
        ++g_test_resets;
#endif
    } else {
        vv_free_staging();
        sp_free_device();
    }
    for (i = 0; i < SP_QUERIES; ++i) {
        sp_q_pending[i] = 0;   /* queries issued before the reset never finish */
    }
    g_changed = 1;   /* the picture is uploaded again */
}

/* Copies g_picture into the kit's frame texture: through a system-memory texture (one of VV_STAGING, in turn) and
   UpdateTexture, so the game's thread does not wait for the GPU; the kit's sp_upload if those cannot be made. */
static int vv_upload(void) {
    IDirect3DTexture9 *staging;
    D3DLOCKED_RECT locked;
    size_t row = (size_t)g_frame_w * 4;
    int i, y;
    if (g_staging_dev != sp_dev) {
        vv_free_staging();
        for (i = 0; i < VV_STAGING; ++i) {
            if (FAILED(IDirect3DDevice9_CreateTexture((IDirect3DDevice9 *)sp_dev, g_frame_w, g_frame_h, 1, 0,
                                                      D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &g_staging[i], NULL))) {
                vv_free_staging();
                break;
            }
        }
        if (g_staging[0] != NULL) {
            g_staging_dev = sp_dev;
        }
    }
    if (g_staging_dev == NULL) {
        return sp_upload(g_picture, g_frame_w * 4);
    }
    staging = g_staging[g_staging_next];
    g_staging_next = (g_staging_next + 1) % VV_STAGING;
    if (FAILED(IDirect3DTexture9_LockRect(staging, 0, &locked, NULL, 0))) {
        return 0;
    }
    for (y = 0; y < g_frame_h; ++y) {
        memcpy((unsigned char *)locked.pBits + (size_t)y * locked.Pitch, g_picture + (size_t)y * row, row);
    }
    IDirect3DTexture9_UnlockRect(staging, 0);
    return SUCCEEDED(IDirect3DDevice9_UpdateTexture((IDirect3DDevice9 *)sp_dev, (IDirect3DBaseTexture9 *)staging,
                                                    (IDirect3DBaseTexture9 *)sp_frame));
}

#ifdef VVFP_TEST
/* The test build keeps a copy of the last picture drawn (before it is presented), for the harness. */
static unsigned int *g_test_picture;
static int g_test_w, g_test_h, g_test_stages;

static void sp_test_keep(int w, int h, int stages) {
    IDirect3DSurface9 *back = NULL, *copy = NULL;
    D3DLOCKED_RECT locked;
    int y;
    if (FAILED(IDirect3DDevice9_GetBackBuffer((IDirect3DDevice9 *)sp_dev, 0, 0, D3DBACKBUFFER_TYPE_MONO, &back))) {
        return;
    }
    if (SUCCEEDED(IDirect3DDevice9_CreateOffscreenPlainSurface((IDirect3DDevice9 *)sp_dev, w, h, D3DFMT_X8R8G8B8,
                                                               D3DPOOL_SYSTEMMEM, &copy, NULL))) {
        if (SUCCEEDED(IDirect3DDevice9_GetRenderTargetData((IDirect3DDevice9 *)sp_dev, back, copy)) &&
            SUCCEEDED(IDirect3DSurface9_LockRect(copy, &locked, NULL, D3DLOCK_READONLY))) {
            if (g_test_w != w || g_test_h != h) {
                HeapFree(GetProcessHeap(), 0, g_test_picture);
                g_test_picture = (unsigned int *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)w * h * 4);
                g_test_w = w;
                g_test_h = h;
            }
            if (g_test_picture != NULL) {
                for (y = 0; y < h; ++y) {
                    memcpy(g_test_picture + (size_t)y * w,
                           (const unsigned char *)locked.pBits + (size_t)y * locked.Pitch, (size_t)w * 4);
                }
            }
            g_test_stages = stages;
            IDirect3DSurface9_UnlockRect(copy);
        }
        IDirect3DSurface9_Release(copy);
    }
    IDirect3DSurface9_Release(back);
}

/* The last picture drawn: its size and stages (2 = 4x, 1 = 2x, 0 = Pixel-Sharp); copied into `out` when it holds
   w x h. */
int __stdcall VvfpSharpPictureTestPicture(unsigned int *out, int capacity, int *w, int *h, int *stages) {
    *w = g_test_w;
    *h = g_test_h;
    *stages = g_test_stages;
    if (g_test_picture == NULL || out == NULL || capacity < g_test_w * g_test_h) {
        return 0;
    }
    memcpy(out, g_test_picture, (size_t)g_test_w * g_test_h * 4);
    return 1;
}

/* Devices made, window sizes taken by ResetEx, and devices made again because the size did not match. */
void __stdcall VvfpSharpPictureTestDevices(int *makes, int *resets, int *rebuilds) {
    *makes = g_test_makes;
    *resets = g_test_resets;
    *rebuilds = g_test_rebuilds;
}

/* The harness runs a copy of the game's code mapped into its own process: look at that copy's imports. */
static HMODULE g_test_module;
void __stdcall VvfpSharpPictureTestUseModule(HMODULE module) {
    g_test_module = module;
}
#endif

/* Draws the game's last picture into the window with the kit and presents it (the kit's sp_show, with the test
   build's copy taken between drawing and presenting); an unchanged picture already shown is not drawn again.
   0: our device failed. */
static int sp_draw(void) {
    int cw, ch, stages = 0, q = -1;
    HRESULT hr;
    if (IsIconic(g_hwnd) || !sp_client(&cw, &ch) || !g_frame_ready) {
        g_shown = 0;
        return 1;   /* nothing to show yet */
    }
    if (InterlockedExchange(&g_expose, 0) != 0 || cw != g_shown_w || ch != g_shown_h) {
        g_shown = 0;
    }
    if (!g_changed && g_shown && sp_dev != NULL && ++g_since_drawn < VV_REDRAW_FRAMES) {
        return 1;   /* the window already shows this picture */
    }
    g_since_drawn = 0;
    vv_resize(cw, ch);
#ifdef VVFP_TEST
    if (sp_dev == NULL) {
        ++g_test_makes;
    } else if ((int)sp_pp.BackBufferWidth != cw || (int)sp_pp.BackBufferHeight != ch) {
        ++g_test_rebuilds;   /* the kit's sp_ready is about to make the device again */
    }
#endif
    if (!sp_ready(g_hwnd, cw, ch)) {
        return 0;
    }
    if (g_frame_dev != sp_dev) {
        g_changed = 1;   /* a new device: its frame texture is empty */
    }
    if (g_changed) {
        if (!vv_upload()) {
            return 0;
        }
        g_changed = 0;
        g_frame_dev = sp_dev;
    }
    if (!sp_render(cw, ch, &stages, &q)) {
        return 0;
    }
#ifdef VVFP_TEST
    sp_test_keep(cw, ch, stages);
#endif
    if (q >= 0) {
        IDirect3DQuery9_Issue(sp_q_end[q], D3DISSUE_END);
        IDirect3DQuery9_Issue(sp_q_disjoint[q], D3DISSUE_END);
        IDirect3DQuery9_Issue(sp_q_freq[q], D3DISSUE_END);
        sp_q_pending[q] = 1;
    }
    hr = IDirect3DDevice9Ex_PresentEx(sp_dev, NULL, NULL, NULL, NULL, 0);
    if (hr == D3DERR_DEVICELOST || hr == D3DERR_DEVICEHUNG || hr == D3DERR_DEVICEREMOVED || hr == D3DERR_OUTOFVIDEOMEMORY) {
        return 0;
    }
    /* S_OK: the window shows it.  Not S_PRESENT_OCCLUDED or S_PRESENT_MODE_CHANGED: then the next frame is drawn. */
    g_shown = hr == S_OK;
    g_shown_w = cw;
    g_shown_h = ch;
    sp_timing();
    return 1;
}

/* ---- the game's imports ------------------------------------------------------------------------------------------- */

static void *__cdecl sp_create_window(const char *title, int x, int y, int w, int h, unsigned int flags) {
    void *window;
    unsigned char info[64];
    (void)w;
    (void)h;
    /* New Believers' window for every game, as big on the screen as it was before the game was DPI aware. */
    w = MulDiv(SP_WINDOW_W, g_dpi, 96);
    h = MulDiv(SP_WINDOW_H, g_dpi, 96);
    window = g_create_window(title, x, y, w, h, flags);
    if (window != NULL && g_hwnd == NULL) {
        memset(info, 0, sizeof info);
        info[0] = 2;   /* SDL_VERSION 2.0.3 */
        info[2] = 3;
        if (g_wm_info(window, info) && *(HWND *)(info + 8) != NULL) {
            g_hwnd = *(HWND *)(info + 8);
            g_set_filter(sp_filter, NULL);
            InterlockedExchange(&g_active, 1);
        }
    }
    return window;
}

static int __cdecl sp_update_texture(void *texture, const void *rect, const void *pixels, int pitch) {
    if (g_active && rect == NULL && pixels != NULL) {
        size_t row = (size_t)g_frame_w * 4;
        int y, same;
        if (g_picture == NULL) {
            g_picture = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)g_frame_w * g_frame_h * 4);
        }
        if (g_picture != NULL) {
            /* g_picture: the game's latest picture; only rows that differ are copied, and an unchanged picture is
               not drawn again (sp_draw).  SDL's own texture is not updated while the filter draws (SDL does not
               draw then); vv_fail gives it this picture the moment the filter stops. */
            same = g_frame_ready;
            for (y = 0; y < g_frame_h; ++y) {
                unsigned char *to = g_picture + (size_t)y * row;
                const unsigned char *from = (const unsigned char *)pixels + (size_t)y * pitch;
                if (!same || memcmp(to, from, row) != 0) {
                    memcpy(to, from, row);
                    same = 0;
                }
            }
            if (!same) {
                g_changed = 1;
            }
            g_frame_ready = 1;
            g_sdl_texture = texture;
            g_sdl_stale = 1;
            return 0;
        }
        /* No room for the picture: stop for the session, so SDL draws its own current picture rather than an old
           frame, or none (Codex, PR #901). */
        vv_fail();
    }
    return g_update_texture(texture, rect, pixels, pitch);
}

static int __cdecl sp_render_clear(void *renderer) {
    return g_active ? 0 : g_render_clear(renderer);
}

static int __cdecl sp_render_copy(void *renderer, void *texture, const void *from, const void *to) {
    return g_active ? 0 : g_render_copy(renderer, texture, from, to);
}

static void __cdecl sp_render_present(void *renderer) {
    if (g_active) {
        int ok = 0;
        __try {
            ok = sp_draw();
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            ok = 0;
        }
        if (ok) {
            return;
        }
        vv_fail();   /* from now on SDL draws; this frame's picture is SDL's next one */
    }
    g_render_present(renderer);
}

/* ---- start -------------------------------------------------------------------------------------------------------- */

/* "Sharp Picture.ini" beside this DLL (the patcher's folder): the Picture tab's style and Strength (the kit's
   sp_read_style reads both) and the fit ("Stretch=1": stretch to fill, else black bars).  Missing or unreadable: the
   AI 4K Filter with black bars. */
static void sp_read_settings(void) {
    wchar_t ini[VVFP_PATCHER_FILES_PATH_CAP];
    sp_style = SP_STYLE_AI_4K;
    sp_stretch = 0;
    if (vvfp_patcher_file_path_w(ini, VVFP_PATCHER_FILES_PATH_CAP, SP_SETTINGS_FILE) == 0) {
        return;
    }
    sp_style = sp_read_style(ini);
    sp_stretch = GetPrivateProfileIntW(L"Sharp Picture", L"Stretch", 0, ini) == 1;
}

static void sp_dpi_aware(void) {
    HMODULE user32 = GetModuleHandleA("user32.dll");
    sp_dpi_context_fn context = user32 ? (sp_dpi_context_fn)GetProcAddress(user32, "SetProcessDpiAwarenessContext")
                                       : NULL;
    HDC screen;
    /* system aware (DPI_AWARENESS_CONTEXT_SYSTEM_AWARE is (HANDLE)-2) */
    if (context == NULL || !context((HANDLE)(INT_PTR)-2)) {
        SetProcessDPIAware();
    }
    screen = GetDC(NULL);
    g_dpi = screen != NULL ? GetDeviceCaps(screen, LOGPIXELSX) : 96;
    if (screen != NULL) {
        ReleaseDC(NULL, screen);
    }
    if (g_dpi < 96) {
        g_dpi = 96;
    }
}

/* 1 when the hooks are installed (for the tests), else 0. */
int __stdcall VvfpSharpPictureInstalled(void) {
    return g_installed;
}

/* Called by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    HMODULE sdl, module;
    void **window_slot, **frame_slots[4];
    static const char *const FRAME_NAMES[4] = {"SDL_UpdateTexture", "SDL_RenderClear", "SDL_RenderCopy",
                                               "SDL_RenderPresent"};
    int i;
    (void)shipped;
    if (g_installed || game < 1 || game > 5) {
        return;
    }
    sdl = sp_sdl();
    if (sdl == NULL) {
        return;
    }
    module = GetModuleHandleW(NULL);
#ifdef VVFP_TEST
    if (g_test_module != NULL) {
        module = g_test_module;
    }
#endif
    window_slot = sp_import(module, "SDL_CreateWindow");
    if (window_slot == NULL || *window_slot != (void *)GetProcAddress(sdl, "SDL_CreateWindow")) {
        return;
    }
    for (i = 0; i < 4; ++i) {
        frame_slots[i] = sp_import(module, FRAME_NAMES[i]);
        if (frame_slots[i] == NULL || *frame_slots[i] != (void *)GetProcAddress(sdl, FRAME_NAMES[i])) {
            return;
        }
    }
    if (!sp_frame_calls(SP_GAMES[game - 1].frame, frame_slots)) {
        return;
    }
    g_wm_info = (sp_wm_info_fn)GetProcAddress(sdl, "SDL_GetWindowWMInfo");
    g_set_filter = (sp_set_filter_fn)GetProcAddress(sdl, "SDL_SetEventFilter");
    if (g_wm_info == NULL || g_set_filter == NULL) {
        return;
    }
    g_frame_w = SP_GAMES[game - 1].w;
    g_frame_h = SP_GAMES[game - 1].h;
    sp_read_settings();
    sp_dpi_aware();
    g_create_window = (sp_create_window_fn)*window_slot;
    g_update_texture = (sp_update_texture_fn)*frame_slots[0];
    g_render_clear = (sp_renderer_fn)*frame_slots[1];
    g_render_copy = (sp_copy_fn)*frame_slots[2];
    g_render_present = (sp_present_fn)*frame_slots[3];
    sp_set(window_slot, (void *)sp_create_window);
    sp_set(frame_slots[0], (void *)sp_update_texture);
    sp_set(frame_slots[1], (void *)sp_render_clear);
    sp_set(frame_slots[2], (void *)sp_render_copy);
    sp_set(frame_slots[3], (void *)sp_render_present);
    g_installed = 1;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
