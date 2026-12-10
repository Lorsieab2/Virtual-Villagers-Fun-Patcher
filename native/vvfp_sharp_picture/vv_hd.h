/* vv_hd.h -- HD Art (LDW Ultimate HD Remaster, approach 2), all five games, OFF unless "Sharp Picture.ini" says HD=1.

   Included by vvfp_sharp_picture.c after the picture kit's sharp_picture.h.  The HD drawing is the picture kit v8's
   (native/common/upscaled_art.h and .hlsl, copied byte for byte from the Fish & Plant Tycoon Fix Patcher, which owns
   them; src/picture_kit/SHA256SUMS).  This file gives only what is Virtual Villagers' own: the games' hook addresses,
   and the one device and one present shared with the AI 4K Filter (the owner, 2026-12-10: "I also want it
   compatible with the 4k filter too").

   ONE DEVICE, ONE PRESENT.  With HD on, the kit makes the Direct3D 9Ex device (multithreaded: its worker thread
   uploads the art) and checks it can draw a 4x picture with shader model 3; the filter (sharp_picture.h) then draws
   with that same device.  Each frame the game presents:
     1. the filter draws the game's picture into the back buffer exactly as without HD (AI 4K Filter at its
        Strength, or Pixel-Sharp; sp_render);
     2. the kit follows the frame in its 4x picture: the frame's draws from 4x art, everything else made from the
        screen, every 4x4 block checked against the game's own pixel (ua_frame, "never wrong");
     3. a mask says where the 4x picture holds the game's art: pixels last drawn by a draw the kit followed from 4x
        art (this file notes them as the draws happen) whose block the check kept;
     4. the 4x picture is drawn over the filter's picture, fitted, weighted by the mask (sampled bilinearly: a soft
        edge one game pixel wide, so no seam) times HD Mix (0..100, "HDMix=", 100 when missing);
     5. the filter's present (PresentEx).
   Anything without 4x art -- text, fills, the tinted and line drawing, other companions' drawing, art not loaded
   yet -- shows the filter.  If the GPU cannot draw the 4x picture (texture size, shader model 3), or anything fails
   (device, memory, an exception), HD stops for the session and the filter goes on as before.

   THE HOOKS (in memory only; no byte on disk changes).  Each game's picture loader (which surface is which file:
   ua_loaded) and its alpha/scale blitter (ua_sync before, ua_drew after) get an entry jump, after their first bytes
   are checked; the game's SDL_UpperBlit import (the plain blit, the blitter at scale 1 and alpha 1, the text's glyphs)
   and SDL_FreeSurface import (ua_forget) are taken.  All or none, and only when "Upscaled Art\" is beside the DLL.
   The game's own code still draws every frame: its 800x600 (New Believers 1024x768) picture stays the stock one.

   No debug output; nothing is written. */

#define UA_SDL2 1
#include "../common/upscaled_art.h"
#include "../shared/install_sites.h"
#include "vv_hd_mask.h"
#include "vv_hd_compose.h"

/* Per game: the picture loader (thiscall: image object, name; ret 4) and the blitter (thiscall: surface, x, y, x1,
   y1, x2, y2, alpha, scale, centered; ret 0x28), with their first whole instructions (copied to the trampolines). */
static const struct {
    unsigned int loader, ex;
    unsigned char loader_len, ex_len;
    unsigned char loader_bytes[6], ex_bytes[10];
} HD_GAMES[5] = {
    {0x40A530, 0x403D70, 6, 10, {0x81, 0xEC, 0x38, 0x01, 0x00, 0x00},
     {0x83, 0xEC, 0x60, 0xD9, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00}},   /* A New Home */
    {0x40A730, 0x404000, 6, 10, {0x81, 0xEC, 0x38, 0x01, 0x00, 0x00},
     {0x83, 0xEC, 0x60, 0xD9, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00}},   /* The Lost Children */
    {0x40B3D0, 0x404620, 6, 10, {0x81, 0xEC, 0x38, 0x01, 0x00, 0x00},
     {0x83, 0xEC, 0x60, 0xD9, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00}},   /* The Secret City */
    {0x40B050, 0x404CB0, 6, 5, {0x81, 0xEC, 0x40, 0x01, 0x00, 0x00}, {0x83, 0xEC, 0x5C, 0xD9, 0xEE}},  /* Tree of Life */
    {0x40B550, 0x404C40, 6, 5, {0x81, 0xEC, 0x40, 0x01, 0x00, 0x00}, {0x83, 0xEC, 0x5C, 0xD9, 0xEE}},  /* New Believers */
};
#define HD_SCREEN 0x30             /* the window object's screen surface */

typedef struct {
    float x, y, z, rhw;
    float u, v;
} hd_vertex;
#define HD_FVF (D3DFVF_XYZRHW | D3DFVF_TEX1)

static int hd_wanted;              /* HD=1 */
static int hd_mix = 100;           /* HDMix=0..100 */
static int hd_failed;              /* HD stopped for the session */
static int hd_hooked;
static int hd_shared;              /* the filter draws with the kit's device */
static int hd_framed;              /* this frame was followed (ua_frame) */
static int hd_in_ex;               /* inside the blitter: its own SDL_UpperBlit is not noted twice */
static const void *hd_screen_pixels;   /* the game's screen, as its frame routine hands it to SDL */
static unsigned char *hd_art;      /* W x H: 1 where the 4x picture holds the game's art */
static int hd_art_dirty;
static IDirect3DTexture9 *hd_art_tex, *hd_mask;
static IDirect3DPixelShader9 *hd_ps_mask, *hd_ps_compose;
static void hd_preload(void);
static void hd_preload_one(ua_entry *e);

/* ---- the game's primitives ----------------------------------------------------------------------------------------- */

typedef int(__fastcall *hd_load_fn)(void *, void *, const char *);
typedef int(__fastcall *hd_ex_fn)(void *, void *, void *, int, int, int, int, int, int, float, float, int);
typedef int(__cdecl *hd_blit_fn)(void *, int *, void *, int *);
typedef void(__cdecl *hd_free_fn)(void *);
typedef int(__cdecl *hd_fill_fn)(void *, const int *, unsigned int);
static hd_load_fn hd_load_orig;
static hd_ex_fn hd_ex_orig;
static hd_blit_fn hd_blit_next;
static hd_free_fn hd_free_next;
static hd_fill_fn hd_fill_next;

/* Following the screen now: the hooks note draws. */
static int hd_follow(void) {
    return hd_hooked && !hd_failed && ua_live && ua_dev != NULL;
}

static int hd_is_screen(const void *surface) {
    return surface != NULL && hd_screen_pixels != NULL && UA_PIXELS(surface) == hd_screen_pixels &&
           UA_SURF_W(surface) == g_frame_w && UA_SURF_H(surface) == g_frame_h;
}

static int hd_lock_screen(void *surface) {
    if (ua_fn.lock(surface) != 0) return 0;
    ua_screen = (const unsigned char *)UA_PIXELS(surface);
    ua_screen_pitch = UA_PITCH(surface);
    return 1;
}

/* The screen pixels the draw just noted (dx, dy, dw, dh) from the rectangle (sx, sy, sw, sh) of `src` (locked) now
   come from art, where the draw covers them (`copy`, or the picture's own alpha at least half, times the draw's). */
static void hd_mark(void *src, int copy, float alpha, int sx, int sy, int sw, int sh, int dx, int dy, int dw, int dh) {
    ua_format f;
    int x0 = dx < 0 ? 0 : dx, y0 = dy < 0 ? 0 : dy, x1 = dx + dw, y1 = dy + dh, x, y;
    const unsigned char *pixels = (const unsigned char *)UA_PIXELS(src);
    int pitch = UA_PITCH(src);
    unsigned int need;
    if (x1 > g_frame_w) x1 = g_frame_w;
    if (y1 > g_frame_h) y1 = g_frame_h;
    if (x1 <= x0 || y1 <= y0 || sw <= 0 || sh <= 0 || pixels == NULL || !ua_read_format(src, &f)) return;
    if (alpha < 0.5f) return;
    need = alpha >= 1.0f ? 128u : (unsigned int)(128.0f / alpha + 0.5f);
    if (copy || f.a < 0) {   /* every pixel of the rectangle */
        for (y = y0; y < y1; ++y) {
            unsigned char *art = hd_art + (size_t)y * g_frame_w;
            if (memchr(art + x0, 0, (size_t)(x1 - x0)) != NULL) {
                memset(art + x0, 1, (size_t)(x1 - x0));
                hd_art_dirty = 1;
            }
        }
        return;
    }
    for (y = y0; y < y1; ++y) {
        const unsigned int *row = (const unsigned int *)(pixels + (size_t)(sy + (int)((long long)(y - dy) * sh / dh)) * pitch);
        unsigned char *art = hd_art + (size_t)y * g_frame_w;
        if (sw == dw) {   /* unscaled (nearly every draw): no division */
            const unsigned int *p = row + sx - dx;
            for (x = x0; x < x1; ++x) {
                if (!art[x] && ((p[x] >> f.a) & 0xFFu) >= need) {
                    art[x] = 1;
                    hd_art_dirty = 1;
                }
            }
            continue;
        }
        for (x = x0; x < x1; ++x) {
            unsigned int p = row[sx + (int)((long long)(x - dx) * sw / dw)];
            if (!art[x] && ((p >> f.a) & 0xFFu) >= need) {
                art[x] = 1;
                hd_art_dirty = 1;
            }
        }
    }
}

/* After the game's draw: the same draw noted by the kit (plain: c from ua_clip_blit; else r from ua_ex_rect). */
static void hd_after(void *src, void *dst, int plain, const int *c, const int *r, int sx, int sy, int sw, int sh,
                     float alpha) {
    if (ua_fn.lock(src) != 0) return;
    if (hd_lock_screen(dst)) {
        __try {
            int before = ua_ndraws;
            if (plain) {
                ua_format f;
                int copy = ua_read_format(src, &f) && ua_blit_mode(src, &f) == 0;
                ua_after_blit(src, c);
                if (ua_ndraws > before) hd_mark(src, copy, 1.0f, c[0], c[1], c[2], c[3], c[4], c[5], c[2], c[3]);
            } else {
                ua_after_ex(src, sx, sy, sw, sh, r, alpha);
                if (ua_ndraws > before) hd_mark(src, 0, alpha, sx, sy, sw, sh, r[0], r[1], r[2], r[3]);
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            hd_failed = 1;   /* (let go at the next present) */
            ua_stop();
        }
        ua_fn.unlock(dst);
    }
    ua_fn.unlock(src);
}

static int __fastcall hd_load(void *image, void *edx, const char *name) {
    int result = hd_load_orig(image, edx, name);
    __try {
        if (image != NULL && *(void **)image != NULL && name != NULL) {
            ua_loaded(*(void **)image, name);
            if (hd_follow()) {   /* loaded while HD runs: its art to the worker now */
                ua_entry *e = ua_find(*(void **)image);
                if (e != NULL) hd_preload_one(e);
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return result;
}

static int __fastcall hd_ex(void *self, void *edx, void *src, int x, int y, int sx1, int sy1, int sx2, int sy2,
                            float alpha, float scale, int centered) {
    int mirror = 0, plain = 0, c[6], r[4], result;
    void *dst = NULL;
    if (hd_follow() && src != NULL && self != NULL) {
        __try {
            dst = *(void **)((char *)self + HD_SCREEN);
            if (hd_is_screen(dst) && src != dst && scale > 0.0f && alpha > 0.0f && hd_lock_screen(dst)) {
                plain = scale == 1.0f && alpha == 1.0f;
                if (plain) {
                    int sr[4];
                    sr[0] = sx1;
                    sr[1] = sy1;
                    sr[2] = sx2 - sx1;
                    sr[3] = sy2 - sy1;
                    mirror = ua_clip_blit(src, sr, dst, x, y, c);
                    if (mirror) ua_before(src, c);
                } else {
                    mirror = ua_ex_rect(x, y, sx2 - sx1, sy2 - sy1, scale, centered & 0xFF, r);
                    if (mirror) ua_sync(r[0] - 1, r[1] - 1, r[2] + 2, r[3] + 2);
                }
                ua_fn.unlock(dst);
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            mirror = 0;
        }
    }
    ++hd_in_ex;
    result = hd_ex_orig(self, edx, src, x, y, sx1, sy1, sx2, sy2, alpha, scale, centered);
    --hd_in_ex;
    if (mirror && hd_follow()) hd_after(src, dst, plain, c, r, sx1, sy1, sx2 - sx1, sy2 - sy1, alpha);
    return result;
}

static int __cdecl hd_upper_blit(void *src, int *sr, void *dst, int *dr) {
    int mirror = 0, c[6], result;
    if (hd_follow() && !hd_in_ex && src != NULL && src != dst) {
        __try {
            if (hd_is_screen(dst) && hd_lock_screen(dst)) {
                mirror = ua_clip_blit(src, sr, dst, dr != NULL ? dr[0] : 0, dr != NULL ? dr[1] : 0, c);
                if (mirror) ua_before(src, c);
                ua_fn.unlock(dst);
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            mirror = 0;
        }
    }
    result = hd_blit_next(src, sr, dst, dr);
    if (mirror && result == 0 && hd_follow()) hd_after(src, dst, 1, c, NULL, 0, 0, 0, 0, 1.0f);
    return result;
}

/* SDL_FillRect (the games' only fill; it replaces, never blends): the same fill in the 4x picture, and the art map
   cleared under it. */
static int __cdecl hd_fill_rect(void *dst, const int *rect, unsigned int color) {
    int result = hd_fill_next(dst, rect, color);
    if (result == 0 && hd_follow()) {
        __try {
            if (hd_is_screen(dst)) {
                int x = 0, y = 0, w = g_frame_w, h = g_frame_h, j;
                if (rect != NULL) {
                    x = rect[0] < 0 ? 0 : rect[0];
                    y = rect[1] < 0 ? 0 : rect[1];
                    w = (rect[0] + rect[2] > g_frame_w ? g_frame_w : rect[0] + rect[2]) - x;
                    h = (rect[1] + rect[3] > g_frame_h ? g_frame_h : rect[1] + rect[3]) - y;
                }
                if (w > 0 && h > 0) {
                    ua_filled(x, y, w, h, color | 0xFF000000u, 0);
                    for (j = 0; j < h; ++j) memset(hd_art + (size_t)(y + j) * g_frame_w + x, 0, (size_t)w);
                    hd_art_dirty = 1;
                }
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            hd_failed = 1;
        }
    }
    return result;
}

static void __cdecl hd_free(void *surface) {
    if (surface != NULL) {
        __try {
            ua_forget(surface);
        } __except (EXCEPTION_EXECUTE_HANDLER) {
        }
    }
    hd_free_next(surface);
}

/* One entry's trampoline (in the companion's own code page, before it is sealed): the `len` whole instructions the
   entry starts with, then a jump back to the rest. */
static void hd_trampoline(unsigned int va, int len, unsigned char *tramp) {
    unsigned char *at = (unsigned char *)(UINT_PTR)va;
    memcpy(tramp, at, (size_t)len);
    tramp[len] = 0xE9;
    *(int *)(tramp + len + 1) = (int)((at + len) - (tramp + len + 5));
}

/* Called from VvfpStartup when HD=1: the hooks, all or none. */
static void hd_start(int game, HMODULE module, HMODULE sdl) {
    void **blit_slot, **free_slot, **fill_slot;
    unsigned char *tramps;
    size_t n;
    if (!hd_wanted || game < 1 || game > 5 || !ua_size(g_frame_w, g_frame_h)) return;
    /* the art: "Upscaled Art\" beside this DLL (none there: HD has nothing to draw, nothing is hooked) */
    if (vvfp_patcher_file_path_w(ua_dir, 1000, "Upscaled Art") == 0) return;
    n = wcslen(ua_dir);
    if (GetFileAttributesW(ua_dir) == INVALID_FILE_ATTRIBUTES || n + 2 >= 1000) {
        ua_dir[0] = 0;
        return;
    }
    ua_dir[n] = L'\\';
    ua_dir[n + 1] = 0;
    ua_fn.lock = (int(__cdecl *)(void *))GetProcAddress(sdl, "SDL_LockSurface");
    ua_fn.unlock = (void(__cdecl *)(void *))GetProcAddress(sdl, "SDL_UnlockSurface");
    ua_fn.get_blend = (int(__cdecl *)(void *, int *))GetProcAddress(sdl, "SDL_GetSurfaceBlendMode");
    ua_fn.get_color_key = (int(__cdecl *)(void *, unsigned int *))GetProcAddress(sdl, "SDL_GetColorKey");
    ua_fn.get_alpha_mod = (int(__cdecl *)(void *, unsigned char *))GetProcAddress(sdl, "SDL_GetSurfaceAlphaMod");
    ua_fn.get_color_mod = (int(__cdecl *)(void *, unsigned char *, unsigned char *, unsigned char *))GetProcAddress(
        sdl, "SDL_GetSurfaceColorMod");
    blit_slot = sp_import(module, "SDL_UpperBlit");
    free_slot = sp_import(module, "SDL_FreeSurface");
    fill_slot = sp_import(module, "SDL_FillRect");
    if (ua_fn.lock == NULL || ua_fn.unlock == NULL || ua_fn.get_blend == NULL || ua_fn.get_color_key == NULL ||
        ua_fn.get_alpha_mod == NULL || ua_fn.get_color_mod == NULL || blit_slot == NULL || free_slot == NULL ||
        fill_slot == NULL || *blit_slot == NULL || *free_slot == NULL || *fill_slot == NULL) {
        return;
    }
    if (memcmp((const void *)(UINT_PTR)HD_GAMES[game - 1].loader, HD_GAMES[game - 1].loader_bytes,
               HD_GAMES[game - 1].loader_len) != 0 ||
        memcmp((const void *)(UINT_PTR)HD_GAMES[game - 1].ex, HD_GAMES[game - 1].ex_bytes, HD_GAMES[game - 1].ex_len) !=
            0) {
        return;
    }
    hd_art = (unsigned char *)calloc((size_t)g_frame_w * g_frame_h, 1);
    tramps = vvfp_code_page_alloc(4096);
    if (hd_art == NULL || tramps == NULL) return;
    hd_trampoline(HD_GAMES[game - 1].loader, HD_GAMES[game - 1].loader_len, tramps);
    hd_trampoline(HD_GAMES[game - 1].ex, HD_GAMES[game - 1].ex_len, tramps + 32);
    if (!vvfp_code_page_seal(tramps, 4096)) return;
    hd_load_orig = (hd_load_fn)(void *)tramps;
    hd_ex_orig = (hd_ex_fn)(void *)(tramps + 32);
    {   /* both entries, or neither (native/shared/install_sites.h) */
        vvfp_site_write sites[2];
        vvfp_site_branch(&sites[0], HD_GAMES[game - 1].loader, HD_GAMES[game - 1].loader_len,
                         HD_GAMES[game - 1].loader_bytes, 0xE9, (void *)hd_load);
        vvfp_site_branch(&sites[1], HD_GAMES[game - 1].ex, HD_GAMES[game - 1].ex_len, HD_GAMES[game - 1].ex_bytes,
                         0xE9, (void *)hd_ex);
        hd_blit_next = (hd_blit_fn)*blit_slot;
        hd_free_next = (hd_free_fn)*free_slot;
        hd_fill_next = (hd_fill_fn)*fill_slot;
        if (!vvfp_install_sites(sites, 2)) return;
    }
    sp_set(blit_slot, (void *)hd_upper_blit);
    sp_set(free_slot, (void *)hd_free);
    sp_set(fill_slot, (void *)hd_fill_rect);
    hd_hooked = 1;
}

/* The game's frame routine hands SDL its screen: the screen the hooks follow. */
static void hd_saw_frame(const void *pixels) {
    if (!hd_hooked) return;
    if (pixels != hd_screen_pixels && ua_live) {
        ua_drop_draws();
        ua_reset = 1;   /* another screen: start again from its pixels */
    }
    hd_screen_pixels = pixels;
}

/* ---- the GPU ------------------------------------------------------------------------------------------------------- */

static void hd_release(void) {
    SP_RELEASE(hd_art_tex);
    SP_RELEASE(hd_mask);
    SP_RELEASE(hd_ps_mask);
    SP_RELEASE(hd_ps_compose);
}

/* HD stops for the session.  The filter keeps the device it draws with (the kit's, when they shared it). */
static void hd_shutdown(void) {
    hd_failed = 1;
    hd_shared = 0;
    hd_release();
    ua_fail();
}

/* The filter's own resources (sharp_picture.h's sp_make_device, after its device is made) on the kit's device. */
static int hd_adopt(HWND hwnd) {
    IDirect3DDevice9 *dev;
    int i;
    sp_free_device();
    sp_d3d = ua_d3d;
    IDirect3D9Ex_AddRef(sp_d3d);
    sp_dev = ua_dev;
    IDirect3DDevice9Ex_AddRef(sp_dev);
    sp_pp = ua_pp;
    sp_hwnd = hwnd;
    dev = (IDirect3DDevice9 *)sp_dev;
    if (FAILED(IDirect3DDevice9_CreateVertexShader(dev, (const DWORD *)g_sp_vs_quad, &sp_vs)) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_ed_step1, &sp_step1)) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_ed_step2, &sp_step2)) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_fit_rows, &sp_rows)) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_fit_columns, &sp_columns)) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_pixel_sharp, &sp_pixel_sharp)) ||
        FAILED(IDirect3DDevice9_CreateTexture(dev, SP_FRAME_W, SP_FRAME_H, 1, D3DUSAGE_DYNAMIC, D3DFMT_A8R8G8B8,
                                              D3DPOOL_DEFAULT, &sp_frame, NULL)) ||
        !sp_target(2 * SP_FRAME_W, 2 * SP_FRAME_H, D3DFMT_A8R8G8B8, &sp_lattice2) ||
        !sp_target(2 * SP_FRAME_W, 2 * SP_FRAME_H, D3DFMT_A8R8G8B8, &sp_doubled2)) {
        sp_free_device();
        return 0;
    }
    if (sp_stages == 2 && (!sp_target(4 * SP_FRAME_W, 4 * SP_FRAME_H, D3DFMT_A8R8G8B8, &sp_lattice4) ||
                           !sp_target(4 * SP_FRAME_W, 4 * SP_FRAME_H, D3DFMT_A8R8G8B8, &sp_doubled4))) {
        sp_free_device();
        return 0;
    }
    for (i = 0; i < SP_QUERIES; ++i) {   /* the step-down's timing: optional */
        if (FAILED(IDirect3DDevice9_CreateQuery(dev, D3DQUERYTYPE_TIMESTAMP, &sp_q_begin[i])) ||
            FAILED(IDirect3DDevice9_CreateQuery(dev, D3DQUERYTYPE_TIMESTAMP, &sp_q_end[i])) ||
            FAILED(IDirect3DDevice9_CreateQuery(dev, D3DQUERYTYPE_TIMESTAMPDISJOINT, &sp_q_disjoint[i])) ||
            FAILED(IDirect3DDevice9_CreateQuery(dev, D3DQUERYTYPE_TIMESTAMPFREQ, &sp_q_freq[i]))) {
            SP_RELEASE(sp_q_begin[i]);
            SP_RELEASE(sp_q_end[i]);
            SP_RELEASE(sp_q_disjoint[i]);
            SP_RELEASE(sp_q_freq[i]);
        }
    }
    return 1;
}

/* The kit's device for the window (cw x ch), shared with the filter.  0: HD cannot draw here. */
static int hd_ready(int cw, int ch) {
    IDirect3DDevice9 *dev;
    if (ua_dev != NULL && ua_hwnd != g_hwnd) return 0;
    if (ua_dev == NULL) {
        if (!ua_make_device(g_hwnd, cw, ch) || !hd_adopt(g_hwnd)) return 0;
        hd_shared = 1;
        dev = (IDirect3DDevice9 *)ua_dev;
        if (FAILED(IDirect3DDevice9_CreateTexture(dev, g_frame_w, g_frame_h, 1, D3DUSAGE_DYNAMIC, D3DFMT_L8,
                                                  D3DPOOL_DEFAULT, &hd_art_tex, NULL)) ||
            !sp_target(g_frame_w, g_frame_h, D3DFMT_A8R8G8B8, &hd_mask) ||
            FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_hd_mask, &hd_ps_mask)) ||
            FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_hd_compose, &hd_ps_compose))) {
            return 0;
        }
        if (!ua_live && !ua_start()) return 0;
        ua_reset = 1;
        hd_preload();
    } else if ((int)ua_pp.BackBufferWidth != cw || (int)ua_pp.BackBufferHeight != ch) {
        ua_pp.BackBufferWidth = cw;   /* a new window size: the same device, its back buffer that size */
        ua_pp.BackBufferHeight = ch;
        if (FAILED(IDirect3DDevice9Ex_ResetEx(ua_dev, &ua_pp, NULL))) return 0;
        sp_pp = ua_pp;
    }
    return 1;
}

/* 1 when the picture `name` has a 4x art file (the kit's names: as given, without "images\", in "images\"). */
static int hd_has_art(const char *name) {
    wchar_t path[1024];
    const char *bare = name;
    while (*bare == '/' || *bare == '\\' || *bare == '.') ++bare;
    if (_strnicmp(bare, "images", 6) == 0 && (bare[6] == '/' || bare[6] == '\\')) bare += 7;
    return (ua_art_path(path, "", name) && GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) ||
           (ua_art_path(path, "", bare) && GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) ||
           (ua_art_path(path, "images\\", bare) && GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES);
}

/* A picture with 4x art goes to the kit's worker now, not at its first draw (the owner, 2026-12-10: "cache all the
   graphics once and load once"): decoded, checked and uploaded off the game's thread, then kept on the GPU. */
static void hd_preload_one(ua_entry *e) {
    ua_format f;
    unsigned int tint;
    if (e->name == NULL || e->parent != NULL || e->state != UA_NEW || !hd_has_art(e->name)) return;
    if (ua_fn.lock(e->surface) != 0) return;
    if (ua_read_format(e->surface, &f)) ua_art_for(e->surface, &f, 0, 0, 1, 1, &tint);
    ua_fn.unlock(e->surface);
}

static void hd_preload(void) {
    int b;
    ua_entry *e;
    for (b = 0; b < UA_BUCKETS; ++b) {
        for (e = ua_table[b]; e != NULL; e = e->next) hd_preload_one(e);
    }
}

/* HD is to draw this frame. */
static int hd_on(void) {
    return hd_hooked && !hd_failed && hd_wanted;
}

/* Where the screen changed without a draw from art (or the kit makes its block from the screen), the 4x picture no
   longer holds art. */
static void hd_unmark(void) {
    int y, x;
    if (ua_reset) {
        memset(hd_art, 0, (size_t)g_frame_w * g_frame_h);
        hd_art_dirty = 1;
        return;
    }
    for (y = 0; y < g_frame_h; ++y) {
        const unsigned int *s = (const unsigned int *)(ua_screen + (size_t)y * ua_screen_pitch);
        const unsigned int *r = ua_ref + (size_t)y * g_frame_w;
        const unsigned char *redo = ua_redo + (size_t)y * g_frame_w;
        unsigned char *art = hd_art + (size_t)y * g_frame_w;
        if (memcmp(s, r, (size_t)g_frame_w * 4) == 0 && memchr(redo, 1, (size_t)g_frame_w) == NULL) continue;
        for (x = 0; x < g_frame_w; ++x) {
            if (art[x] && (s[x] != r[x] || redo[x])) {
                art[x] = 0;
                hd_art_dirty = 1;
            }
        }
    }
}

static void hd_quad(float x, float y, float w, float h) {
    hd_vertex q[4];
    int i;
    for (i = 0; i < 4; ++i) {
        q[i].x = (i & 1 ? x + w : x) - 0.5f;
        q[i].y = (i & 2 ? y + h : y) - 0.5f;
        q[i].z = 0.0f;
        q[i].rhw = 1.0f;
        q[i].u = i & 1 ? 1.0f : 0.0f;
        q[i].v = i & 2 ? 1.0f : 0.0f;
    }
    IDirect3DDevice9_DrawPrimitiveUP((IDirect3DDevice9 *)ua_dev, D3DPT_TRIANGLESTRIP, 2, q, sizeof q[0]);
}

static void hd_sampler(int stage, DWORD filter) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)ua_dev;
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_MINFILTER, filter);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_MAGFILTER, filter);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_MIPFILTER, D3DTEXF_NONE);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_SRGBTEXTURE, FALSE);
}

/* After the filter drew the game's picture into the back buffer (cw x ch): the kit follows the frame, and its 4x
   picture is drawn over the filter's where it holds the game's art.  0: HD failed (the filter's picture stays). */
static int hd_frame(int cw, int ch) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)ua_dev;
    IDirect3DSurface9 *target = NULL;
    D3DLOCKED_RECT locked;
    float c[4];
    int fx, fy, fw, fh, y;
    ua_screen = g_picture;
    ua_screen_pitch = g_frame_w * 4;
    hd_unmark();
    if (!ua_frame()) return 0;
    hd_framed = 1;
    if (hd_art_dirty || ua_fit_n > 0) {   /* the mask, where it may have changed */
        if (hd_art_dirty) {
            if (FAILED(IDirect3DTexture9_LockRect(hd_art_tex, 0, &locked, NULL, D3DLOCK_DISCARD))) return 0;
            for (y = 0; y < g_frame_h; ++y) {
                memcpy((unsigned char *)locked.pBits + (size_t)y * locked.Pitch, hd_art + (size_t)y * g_frame_w,
                       (size_t)g_frame_w);
            }
            IDirect3DTexture9_UnlockRect(hd_art_tex, 0);
            hd_art_dirty = 0;
        }
        if (FAILED(IDirect3DTexture9_GetSurfaceLevel(hd_mask, 0, &target))) return 0;
        if (FAILED(IDirect3DDevice9_BeginScene(dev))) {
            IDirect3DSurface9_Release(target);
            return 0;
        }
        ua_states();
        IDirect3DDevice9_SetRenderTarget(dev, 0, target);
        IDirect3DSurface9_Release(target);
        IDirect3DDevice9_SetVertexShader(dev, NULL);
        IDirect3DDevice9_SetFVF(dev, HD_FVF);
        IDirect3DDevice9_SetPixelShader(dev, hd_ps_mask);
        IDirect3DDevice9_SetTexture(dev, 0, (IDirect3DBaseTexture9 *)hd_art_tex);
        IDirect3DDevice9_SetTexture(dev, 1, (IDirect3DBaseTexture9 *)ua_D.tex);
        hd_quad(0.0f, 0.0f, (float)g_frame_w, (float)g_frame_h);
        ua_unbind();
        IDirect3DDevice9_EndScene(dev);
    }
    ua_fit_n = 0;
    if (hd_mix <= 0) return 1;
    /* the 4x picture over the filter's, fitted (four bilinear taps a window pixel), weighted by the mask x HD Mix */
    sp_fit(cw, ch, &fx, &fy, &fw, &fh);
    if (FAILED(IDirect3DDevice9_GetBackBuffer(dev, 0, 0, D3DBACKBUFFER_TYPE_MONO, &target))) return 0;
    if (FAILED(IDirect3DDevice9_BeginScene(dev))) {
        IDirect3DSurface9_Release(target);
        return 0;
    }
    ua_states();
    IDirect3DDevice9_SetRenderTarget(dev, 0, target);
    IDirect3DSurface9_Release(target);
    IDirect3DDevice9_SetVertexShader(dev, NULL);
    IDirect3DDevice9_SetFVF(dev, HD_FVF);
    IDirect3DDevice9_SetPixelShader(dev, hd_ps_compose);
    IDirect3DDevice9_SetTexture(dev, 0, (IDirect3DBaseTexture9 *)ua_S.tex);
    IDirect3DDevice9_SetTexture(dev, 1, (IDirect3DBaseTexture9 *)hd_mask);
    hd_sampler(0, D3DTEXF_LINEAR);
    hd_sampler(1, D3DTEXF_LINEAR);
    c[0] = 0.25f / (float)fw;
    c[1] = 0.25f / (float)fh;
    c[2] = (float)hd_mix / 100.0f;
    c[3] = 0.0f;
    IDirect3DDevice9_SetPixelShaderConstantF(dev, 0, c, 1);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, TRUE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    hd_quad((float)fx, (float)fy, (float)fw, (float)fh);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, FALSE);
    ua_unbind();
    IDirect3DDevice9_SetPixelShader(dev, NULL);
    IDirect3DDevice9_EndScene(dev);
    return 1;
}

/* The frame is done (shown or not): a frame not followed is not half-noted into the next one. */
#define HD_BUDGET_FRAMES 90        /* frames averaged ... */
#define HD_BUDGET_MS 40.0          /* ... whose time apart must stay under this (the game's tick is 33 ms) */
static void hd_frame_done(void) {
    static LARGE_INTEGER last, freq;
    static double total;
    static int frames, bad;
    LARGE_INTEGER now;
    if (!hd_framed && ua_live) {
        ua_drop_draws();
        ua_reset = 1;
    }
    if (hd_framed) {   /* over budget: HD stops for the session, the filter goes on */
        QueryPerformanceCounter(&now);
        if (freq.QuadPart == 0) QueryPerformanceFrequency(&freq);
        if (last.QuadPart != 0 && freq.QuadPart != 0) {
            total += 1000.0 * (double)(now.QuadPart - last.QuadPart) / (double)freq.QuadPart;
            if (++frames >= HD_BUDGET_FRAMES) {
                /* three windows in a row (a picture loading in one is not enough) */
                bad = total / frames > HD_BUDGET_MS ? bad + 1 : 0;
                if (bad >= 3) hd_failed = 1;
                total = 0.0;
                frames = 0;
            }
        }
        last = now;
    } else {
        last.QuadPart = 0;
        total = 0.0;
        frames = 0;
    }
    hd_framed = 0;
    if (hd_failed && (ua_dev != NULL || hd_art_tex != NULL)) hd_shutdown();
}

static void hd_read_settings(const wchar_t *ini) {
    int mix;
    hd_wanted = GetPrivateProfileIntW(L"Sharp Picture", L"HD", 0, ini) == 1;
    mix = GetPrivateProfileIntW(L"Sharp Picture", L"HDMix", 100, ini);
    hd_mix = mix < 0 ? 0 : (mix > 100 ? 100 : mix);
    /* "Compressed art (for weak computers)": the kit keeps the art as DXT5/DXT1 (its ua_chosen reads the same key) */
    ua_compressed = GetPrivateProfileIntW(L"Sharp Picture", L"HDCompressed", 0, ini) != 0;
}
