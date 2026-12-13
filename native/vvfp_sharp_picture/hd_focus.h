/* hd_focus.h -- the HD shadow renderer's Focus Window (Virtual Villagers' own; The Tree of Life and New Believers):
   the magnifier lens, a picture the game makes FROM the screen (docs/wip/hd-renderer-vv4-vv5-hook-map.md).

   THE GAME (theMainScene's per-frame draw, slot 6: VV4 0x4424B0, VV5 0x4458C0), each frame the lens is shown:
     1. once, when the scene is built: a blank sprite (VV4 0x40B2A0, VV5 0x40B7A0: SDL_CreateRGBSurface of w x h,
        32 bits, ABGR8888, all zero; image[0] the surface, image[4] the flag argument);
     2. the screen grab (VV4 0x404640, VV5 0x4045D0): SDL_UpperBlit FROM gfx+0x30 (the screen) INTO the sprite's
        surface, src (r[0], r[1], w, h) to dst (x, y, w, h), w = min(r[2] - r[0], sprite w - x), h likewise;
     3. the mask alpha copy (VV4 0x40B3C0, VV5 0x40B8B0; VV5's sprite thunk 0x40AE80): when both images have
        image[4] set, every pixel's alpha byte of the sprite's (x, y, w, h) := the mask's (mx, my, w, h) alpha byte
        (mask focusWindowMask.png; the whole mask when the rectangle is NULL, else (r[0], r[1], r[2] - r[0],
        r[3] - r[1]); w and h cut to the image's right and bottom edges only); the color bytes are not touched;
     4. the sprite drawn back to the screen by the plain facade draw (H6 records it: an OFFSCREEN source).
   VV1's renderer refuses a draw whose source is the screen (hd_drawn_from) and never sees step 3 (a CPU write), so
   without this header the HD lens shows stale pixels.

   HD:
     * blank sprite: the surface's record becomes an OFFSCREEN render target at once (K x its size, transparent
       black: SDL's zero-filled pixels), so the HD side has a matching HD texture before anything draws into it;
     * screen grab: HD_OP_FOCUS_GRAB, drawn at replay from the HD screen's render target (the target that is
       presented: every command before it has been drawn into it) into the sprite's target, K texels a logical
       pixel, with SDL_UpperBlit's clip (hd_upper_blit_clip) and the screen surface's SDL blend (BLEND: ps_sdl, as
       H6 does), in command order; the inner SDL_UpperBlit is not recorded again;
     * mask alpha copy: HD_OP_FOCUS_ALPHA, the mask drawn into the sprite's target with only ALPHA written (no
       blending), so the target's alpha becomes the mask's.  The mask at K: its packaged HD art when it has some,
       else focusWindowMask scaled to K ONCE (hd_mask_upscale_alpha: bilinear, pixel centers, clamped edges) into a
       texture kept in a small cache (keyed by the mask's record and generation), never per frame.

   THE HOOKS (all or none with hd_render.h's own; hook-map rows):
     game  address                 entry bytes (whole instructions)   signature (thiscall)                    HD
     VV4   0x40B2A0 (file 0xB2A0)  8B 44 24 08 56 (5)                 image: w, h, flag; ret 0Ch -> image     OFFSCREEN target
     VV4   0x404640 (file 0x4640)  83 EC 24 53 8B 5C 24 30 (8)        gfx: sprite, int r[4], x, y; ret 10h    HD_OP_FOCUS_GRAB
     VV4   0x40B3C0 (file 0xB3C0)  83 EC 08 80 79 04 00 (7)           image: mask sprite, x, y, r or NULL;    HD_OP_FOCUS_ALPHA
                                                                      ret 10h
     VV5   0x40B7A0 (file 0xB7A0)  8B 44 24 08 56 (5)                 as VV4's                                OFFSCREEN target
     VV5   0x4045D0 (file 0x45D0)  83 EC 24 53 8B 5C 24 30 (8)        as VV4's                                HD_OP_FOCUS_GRAB
     VV5   0x40B8B0 (file 0xB8B0)  83 EC 08 80 79 04 00 (7)           as VV4's (thunk 0x40AE80 reaches it)    HD_OP_FOCUS_ALPHA
   (sprite+4: the image; image[0]: its surface; image[4]: its flag.)

   WIRING (hd_render.h, by the HD helper; this header changes nothing there by itself):
     1. #include "hd_focus.h" just before hd_draw_cmd (after hd_bind_target: it uses hd_push, hd_target,
        hd_upper_blit_clip, hd_set_blend, hd_set_source, hd_quad, hd_flush, hd_art_draw, ...).
     2. hd_start: for games 4 and 5, check and trampoline hd_focus_sites(game)'s HD_FOCUS_SITES rows with the other
        sites, branch each to HD_FOCUS_HOOKS[i], and call hd_focus_set_orig(i, trampoline) (all or none: the same
        vvfp_install_sites call as the others).
     3. hd_draw_cmd: `case HD_OP_FOCUS_GRAB: case HD_OP_FOCUS_ALPHA: hd_focus_draw(c); break;`.
     4. hd_stop: hd_focus_stop() first (declare `static void hd_focus_stop(void);` above it): the cached masks go with
        the device.
   The part above HD_GFX_TARGET's test needs no Windows: the unit harness includes this header alone. */
#ifndef VVFP_HD_FOCUS_H
#define VVFP_HD_FOCUS_H

#include "hd_math.h"

/* ---- the game's rules (no Windows, no Direct3D) -------------------------------------------------------------------- */

/* The screen grab's SDL_UpperBlit rectangles (before SDL's own clip): r = (x1, y1, x2, y2) on the screen, drawn at
   (x, y) in a sprite of sprite_w x sprite_h (0 x 0 when it has no picture).  0: the game blits nothing. */
static int hd_focus_grab_rects(const int r[4], int x, int y, int sprite_w, int sprite_h, hd_rect *src, hd_rect *dst) {
    int w = r[2] - r[0], h = r[3] - r[1];
    if (w > sprite_w - x) w = sprite_w - x;
    if (h > sprite_h - y) h = sprite_h - y;
    if (w <= 0 || h <= 0) return 0;
    src->x = r[0];
    src->y = r[1];
    dst->x = x;
    dst->y = y;
    src->w = dst->w = w;
    src->h = dst->h = h;
    return 1;
}

/* The mask alpha copy's rectangles: the mask's (src) alpha into the image's (dst).  r NULL: the whole mask
   (mask_w x mask_h).  Cut to the image's right and bottom edges only, as the game does.  0: nothing copied. */
static int hd_focus_alpha_rects(int mask_w, int mask_h, const int *r, int x, int y, int image_w, int image_h,
                                hd_rect *src, hd_rect *dst) {
    int mx = 0, my = 0, w = mask_w, h = mask_h;
    if (r != NULL) {
        mx = r[0];
        my = r[1];
        w = r[2] - r[0];
        h = r[3] - r[1];
    }
    if (w > image_w - x) w = image_w - x;
    if (h > image_h - y) h = image_h - y;
    if (w <= 0 || h <= 0) return 0;
    src->x = mx;
    src->y = my;
    dst->x = x;
    dst->y = y;
    src->w = dst->w = w;
    src->h = dst->h = h;
    return 1;
}

/* floor(a / b) for b > 0. */
static int hd_floor_div(int a, int b) {
    return a >= 0 ? a / b : -((-a + b - 1) / b);
}

/* A mask's alpha at K (1, 2 or 4) for the HD lens: out (w K x h K, one byte a pixel) from the alpha bytes of the
   ARGB8888 picture (w x h, `pitch` bytes a row).  Bilinear on pixel centers (output pixel X samples source
   (X + 0.5) / K - 0.5), edges clamped, rounded to nearest; integers only, so every build gives the same bytes.
   K = 1 copies the alpha exactly. */
static void hd_mask_upscale_alpha(const unsigned char *argb, int pitch, int w, int h, int k, unsigned char *out) {
    int den = 2 * k, den2 = den * den, X, Y;
    for (Y = 0; Y < h * k; ++Y) {
        int ny = 2 * Y + 1 - k, y0 = hd_floor_div(ny, den), fy = ny - y0 * den, y1 = y0 + 1;
        const unsigned char *r0, *r1;
        if (y0 < 0) y0 = 0;
        if (y1 < 0) y1 = 0;
        if (y0 > h - 1) y0 = h - 1;
        if (y1 > h - 1) y1 = h - 1;
        r0 = argb + (size_t)y0 * pitch;
        r1 = argb + (size_t)y1 * pitch;
        for (X = 0; X < w * k; ++X) {
            int nx = 2 * X + 1 - k, x0 = hd_floor_div(nx, den), fx = nx - x0 * den, x1 = x0 + 1, v;
            if (x0 < 0) x0 = 0;
            if (x1 < 0) x1 = 0;
            if (x0 > w - 1) x0 = w - 1;
            if (x1 > w - 1) x1 = w - 1;
            v = r0[x0 * 4 + 3] * (den - fx) * (den - fy) + r0[x1 * 4 + 3] * fx * (den - fy) +
                r1[x0 * 4 + 3] * (den - fx) * fy + r1[x1 * 4 + 3] * fx * fy;
            out[(size_t)Y * w * k + X] = (unsigned char)((v + den2 / 2) / den2);
        }
    }
}

/* ---- the hooks and their commands (with hd_render.h) --------------------------------------------------------------- */
#ifdef HD_GFX_TARGET

#define HD_OP_FOCUS_GRAB 16          /* src: the screen's record (a render target); srect on it, dst on the sprite */
#define HD_OP_FOCUS_ALPHA 17         /* src: the mask's record; target alpha (dst) := the mask's alpha (srect) */

enum { HD_FOCUS_BLANK, HD_FOCUS_GRAB, HD_FOCUS_ALPHA, HD_FOCUS_SITES };
static const hd_site HD_FOCUS_VV4[HD_FOCUS_SITES] = {
    {0x40B2A0, 5, {0x8B, 0x44, 0x24, 0x08, 0x56}},                         /* mov eax,[esp+8]; push esi */
    {0x404640, 8, {0x83, 0xEC, 0x24, 0x53, 0x8B, 0x5C, 0x24, 0x30}},       /* sub esp,24h; push ebx; mov ebx,[esp+30h] */
    {0x40B3C0, 7, {0x83, 0xEC, 0x08, 0x80, 0x79, 0x04, 0x00}},             /* sub esp,8; cmp byte [ecx+4],0 */
};
static const hd_site HD_FOCUS_VV5[HD_FOCUS_SITES] = {
    {0x40B7A0, 5, {0x8B, 0x44, 0x24, 0x08, 0x56}},
    {0x4045D0, 8, {0x83, 0xEC, 0x24, 0x53, 0x8B, 0x5C, 0x24, 0x30}},
    {0x40B8B0, 7, {0x83, 0xEC, 0x08, 0x80, 0x79, 0x04, 0x00}},
};

typedef void *(__fastcall *hd_focus_blank_fn)(void *, void *, int, int, int);
typedef void(__fastcall *hd_focus_grab_fn)(void *, void *, void *, const int *, int, int);
typedef void(__fastcall *hd_focus_alpha_fn)(void *, void *, void *, int, int, const int *);
static hd_focus_blank_fn hd_focus_blank_orig;
static hd_focus_grab_fn hd_focus_grab_orig;
static hd_focus_alpha_fn hd_focus_alpha_orig;

/* The rows to hook in this game (HD_FOCUS_SITES of them), or NULL. */
static const hd_site *hd_focus_sites(int game) {
    return game == 4 ? HD_FOCUS_VV4 : (game == 5 ? HD_FOCUS_VV5 : NULL);
}

/* A sprite's or an image's picture: sprite+4 the image, image[0] its surface, image[4] its flag. */
static void *hd_focus_image_of(const void *sprite) {
    return sprite != NULL ? *(void *const *)((const unsigned char *)sprite + 4) : NULL;
}

static void *hd_focus_surface_of(const void *image) {
    return image != NULL ? *(void *const *)image : NULL;
}

/* ---- the masks at K, made once ------------------------------------------------------------------------------------- */

#define HD_FOCUS_MASKS 4
static struct {
    const hd_surf *rec;
    unsigned int generation;
    int k, w, h;
    IDirect3DTexture9 *tex;
    unsigned int used;
} hd_focus_masks[HD_FOCUS_MASKS];
static unsigned int hd_focus_clock;

static void hd_focus_stop(void) {
    int i;
    for (i = 0; i < HD_FOCUS_MASKS; ++i) {
        if (hd_focus_masks[i].tex != NULL) IDirect3DTexture9_Release(hd_focus_masks[i].tex);
        memset(&hd_focus_masks[i], 0, sizeof hd_focus_masks[i]);
    }
}

static int hd_focus_mask_find(const hd_surf *m) {
    int i;
    for (i = 0; i < HD_FOCUS_MASKS; ++i) {
        if (hd_focus_masks[i].tex != NULL && hd_focus_masks[i].rec == m && hd_focus_masks[i].generation == m->generation &&
            hd_focus_masks[i].k == hd_scale) {
            hd_focus_masks[i].used = ++hd_focus_clock;
            return i;
        }
    }
    return -1;
}

/* The mask's alpha at K in the cache (made now from its 1x pixels, the first time only).  -1: none (drawn from its
   own texture instead). */
static int hd_focus_mask_make(const hd_surf *m) {
    const void *surface = m->surface;
    const unsigned int *format;
    const unsigned char *px;
    unsigned char *alpha;
    IDirect3DTexture9 *t = NULL;
    D3DLOCKED_RECT locked;
    int i, slot = 0, k = hd_scale, w, h, x, y;
    if ((i = hd_focus_mask_find(m)) >= 0) return i;
    if (surface == NULL || k < 2) return -1;
    format = HD_S_FORMAT(surface);
    px = (const unsigned char *)HD_S_PIXELS(surface);
    w = HD_S_W(surface);
    h = HD_S_H(surface);
    if (format == NULL || *format != HD_PIXELFORMAT_ARGB8888 || px == NULL || w <= 0 || h <= 0 ||
        (unsigned int)(w * k) > hd_max_tex || (unsigned int)(h * k) > hd_max_tex) {
        return -1;
    }
    alpha = (unsigned char *)malloc((size_t)w * k * h * k);
    if (alpha == NULL) return -1;
    hd_mask_upscale_alpha(px, HD_S_PITCH(surface), w, h, k, alpha);
    if (FAILED(IDirect3DDevice9_CreateTexture((IDirect3DDevice9 *)hd_dev, w * k, h * k, 1, D3DUSAGE_DYNAMIC,
                                              D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, &t, NULL)) ||
        FAILED(IDirect3DTexture9_LockRect(t, 0, &locked, NULL, D3DLOCK_DISCARD))) {
        if (t != NULL) IDirect3DTexture9_Release(t);
        free(alpha);
        return -1;
    }
    for (y = 0; y < h * k; ++y) {
        unsigned int *row = (unsigned int *)((unsigned char *)locked.pBits + (size_t)y * locked.Pitch);
        for (x = 0; x < w * k; ++x) row[x] = ((unsigned int)alpha[(size_t)y * w * k + x] << 24) | 0x00FFFFFFu;
    }
    IDirect3DTexture9_UnlockRect(t, 0);
    free(alpha);
    for (i = 1; i < HD_FOCUS_MASKS; ++i) {   /* a free slot, else the least recently used */
        if (hd_focus_masks[slot].tex == NULL) break;
        if (hd_focus_masks[i].tex == NULL || hd_focus_masks[i].used < hd_focus_masks[slot].used) slot = i;
    }
    if (hd_focus_masks[slot].tex != NULL) IDirect3DTexture9_Release(hd_focus_masks[slot].tex);
    hd_focus_masks[slot].rec = m;
    hd_focus_masks[slot].generation = m->generation;
    hd_focus_masks[slot].k = k;
    hd_focus_masks[slot].w = w * k;
    hd_focus_masks[slot].h = h * k;
    hd_focus_masks[slot].tex = t;
    hd_focus_masks[slot].used = ++hd_focus_clock;
    return slot;
}

/* ---- the hooks ----------------------------------------------------------------------------------------------------- */

/* The blank-sprite creator (thiscall: image, w, h, flag; ret 0Ch; returns the image): its zero-filled surface is an
   OFFSCREEN render target from the start. */
static void *__fastcall hd_focus_blank_hook(void *image, void *edx, int w, int h, int flag) {
    void *result = hd_focus_blank_orig(image, edx, w, h, flag);
    if (hd_hooked && !hd_failed && hd_scale > 0 && image != NULL) {
        __try {
            void *surface = hd_focus_surface_of(image);
            hd_surf *s = surface != NULL ? hd_reg_find(&hd_reg, surface) : NULL;
            if (s == NULL && surface != NULL) s = hd_reg_add(&hd_reg, surface, HD_KIND_TEMP, HD_S_W(surface), HD_S_H(surface));
            if (s != NULL && !s->is_target && hd_device()) {
                hd_reg_drop_tex(&hd_reg, s);
                s->kind = HD_KIND_OFFSCREEN;
                if (!hd_make_target(s)) hd_stop("a render target could not be made");
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            hd_stop("an exception while making a blank sprite's render target");
        }
    }
    return result;
}

/* The screen grab (thiscall: gfx; sprite, int r[4], x, y; ret 10h). */
static void __fastcall hd_focus_grab_hook(void *gfx, void *edx, void *sprite, const int *r, int x, int y) {
    int own = 0;
    if (hd_recording() && gfx != NULL && sprite != NULL && r != NULL) {
        __try {
            void *src = hd_gfx_target(gfx), *dst = hd_focus_surface_of(hd_focus_image_of(sprite));
            hd_rect sr, dr, clip, s_out, d_out;
            if (src != NULL && dst != NULL && src != dst &&
                hd_focus_grab_rects(r, x, y, HD_S_W(dst), HD_S_H(dst), &sr, &dr)) {
                own = 1;   /* its SDL_UpperBlit is this command: not recorded again by H6 */
                memcpy(&clip, HD_S_CLIP(dst), sizeof clip);
                if (hd_upper_blit_clip(HD_S_W(src), HD_S_H(src), &sr, dr.x, dr.y, &clip, &s_out, &d_out)) {
                    hd_surf *t = hd_target(dst, _ReturnAddress()), *s;
                    hd_cmd *c;
                    D3DCOLOR mod;
                    int blend;
                    s = hd_screen != NULL && src == hd_screen->surface ? hd_screen : hd_reg_find(&hd_reg, src);
                    if (t != NULL && s != NULL && s != t && s->is_target && s->tex != NULL &&
                        (c = hd_push(HD_OP_FOCUS_GRAB, t, _ReturnAddress())) != NULL) {
                        blend = hd_sdl_blend(src, &mod);
                        c->src = s;
                        c->srect = s_out;
                        c->dst = d_out;
                        c->blend = (unsigned char)(blend == HD_BLEND_SDL && mod == 0xFFFFFFFFu ? HD_BLEND_SDL_PIXEL : blend);
                        c->mod = mod;
                        hd_reg_touch(&hd_reg, s);
                    }
                }
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            hd_stop("an exception while recording the screen grab");
        }
    }
    if (own) ++hd_suppress;
    hd_focus_grab_orig(gfx, edx, sprite, r, x, y);
    if (own) --hd_suppress;
}

/* The mask alpha copy (thiscall: image; mask sprite, x, y, int r[4] or NULL; ret 10h). */
static void __fastcall hd_focus_alpha_hook(void *image, void *edx, void *mask, int x, int y, const int *r) {
    if (hd_recording() && image != NULL && mask != NULL) {
        __try {
            const unsigned char *mi = (const unsigned char *)hd_focus_image_of(mask);
            void *dst = hd_focus_surface_of(image), *src = hd_focus_surface_of(mi);
            hd_rect sr, dr;
            if (((const unsigned char *)image)[4] != 0 && mi != NULL && mi[4] != 0 && dst != NULL && src != NULL &&
                hd_focus_alpha_rects(HD_S_W(src), HD_S_H(src), r, x, y, HD_S_W(dst), HD_S_H(dst), &sr, &dr)) {
                hd_surf *t = hd_target(dst, _ReturnAddress()), *s;
                D3DCOLOR mod = 0xFFFFFFFFu;
                hd_cmd *c;
                if (t != NULL && (s = hd_source(src)) != NULL && (s = hd_drawn_from(s, t, &mod)) != NULL &&
                    (c = hd_push(HD_OP_FOCUS_ALPHA, t, _ReturnAddress())) != NULL) {
                    c->src = s;
                    c->srect = sr;
                    c->dst = dr;
                    c->blend = HD_BLEND_COPY;
                    if (s->art <= 0) hd_focus_mask_make(s);   /* once: the cache keeps it */
                }
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            hd_stop("an exception while recording the mask alpha copy");
        }
    }
    hd_focus_alpha_orig(image, edx, mask, x, y, r);
}

static void *const HD_FOCUS_HOOKS[HD_FOCUS_SITES] = {(void *)hd_focus_blank_hook, (void *)hd_focus_grab_hook,
                                                     (void *)hd_focus_alpha_hook};

static void hd_focus_set_orig(int i, void *trampoline) {
    if (i == HD_FOCUS_BLANK) hd_focus_blank_orig = (hd_focus_blank_fn)trampoline;
    else if (i == HD_FOCUS_GRAB) hd_focus_grab_orig = (hd_focus_grab_fn)trampoline;
    else if (i == HD_FOCUS_ALPHA) hd_focus_alpha_orig = (hd_focus_alpha_fn)trampoline;
}

/* ---- replay -------------------------------------------------------------------------------------------------------- */

/* HD_OP_FOCUS_GRAB: the screen's target (as drawn so far this frame) into the sprite's, K texels a logical pixel;
   the screen's texture is unbound afterwards (it is drawn into next). */
static void hd_focus_draw_grab(const hd_cmd *c) {
    static const float none[4] = {0, 0, 0, 0};
    const hd_surf *s = c->src;
    IDirect3DPixelShader9 *ps = c->blend == HD_BLEND_SDL_PIXEL ? hd_ps_sdl : hd_ps_tex;
    hd_texels t;
    int k, filter;
    if (s == NULL || s->tex == NULL || s == c->target || !hd_bind_target(c->target)) return;
    k = c->target->tex_k;
    filter = s->tex_k == k ? D3DTEXF_POINT : D3DTEXF_LINEAR;
    hd_set_blend(c->blend);
    hd_src_texels(&c->srect, s->tex_k, s->tex_w, s->tex_h, &t);
    hd_set_source(ps, (IDirect3DTexture9 *)s->tex, s->tex_w, s->tex_h, filter);
    hd_quad((float)(c->dst.x * k), (float)(c->dst.y * k), (float)((c->dst.x + c->dst.w) * k),
            (float)((c->dst.y + c->dst.h) * k), t.u0, t.v0, t.u1, t.v1, c->mod, 0, none, none);
    hd_flush();
    hd_set_source(ps, NULL, 1, 1, filter);
}

/* HD_OP_FOCUS_ALPHA: the mask into the target with only ALPHA written and no blending (the color stays). */
static void hd_focus_draw_alpha(const hd_cmd *c) {
    static const float none[4] = {0, 0, 0, 0};
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)hd_dev;
    const hd_surf *s = c->src;
    int k, slot;
    if (s == NULL || s->tex == NULL || !hd_bind_target(c->target)) return;
    k = c->target->tex_k;
    hd_set_blend(HD_BLEND_COPY);
    hd_flush();
    IDirect3DDevice9_SetRenderState(dev, D3DRS_COLORWRITEENABLE, D3DCOLORWRITEENABLE_ALPHA);
    if (s->art > 0) {   /* its packaged HD art, cell by cell */
        hd_art_draw(c, s, k, hd_ps_tex);
    } else {
        hd_texels t;
        IDirect3DTexture9 *tex = (IDirect3DTexture9 *)s->tex;
        int tk = s->tex_k, tw = s->tex_w, th = s->tex_h;
        if ((slot = hd_focus_mask_find(s)) >= 0) {   /* the mask at K, made once */
            tex = hd_focus_masks[slot].tex;
            tk = hd_focus_masks[slot].k;
            tw = hd_focus_masks[slot].w;
            th = hd_focus_masks[slot].h;
        }
        hd_src_texels(&c->srect, tk, tw, th, &t);
        hd_set_source(hd_ps_tex, tex, tw, th, tk == k ? D3DTEXF_POINT : D3DTEXF_LINEAR);
        hd_quad((float)(c->dst.x * k), (float)(c->dst.y * k), (float)((c->dst.x + c->dst.w) * k),
                (float)((c->dst.y + c->dst.h) * k), t.u0, t.v0, t.u1, t.v1, 0xFFFFFFFFu, 0, none, none);
    }
    hd_flush();
    IDirect3DDevice9_SetRenderState(dev, D3DRS_COLORWRITEENABLE, 0xF);   /* COPY's own state again */
}

static void hd_focus_draw(const hd_cmd *c) {
    if (c->op == HD_OP_FOCUS_GRAB) hd_focus_draw_grab(c);
    else if (c->op == HD_OP_FOCUS_ALPHA) hd_focus_draw_alpha(c);
}

#endif /* HD_GFX_TARGET */
#endif /* VVFP_HD_FOCUS_H */
