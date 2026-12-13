/* hd_tri.h -- the HD shadow renderer's filled triangle (Virtual Villagers' own; New Believers only): the CPU screen
   writer 0x409350, recorded as a command so the HD screen shows it (docs/wip/hd-renderer-vv4-vv5-hook-map.md).

   THE GAME (New Believers 0x409350, file 0x9350; thiscall on the gfx: x1, y1, x2, y2, x3, y3, color 0x00BBGGRR;
   ret 1Ch).  Reached only through the facade 0x409E70, from 0x41E980 (a three-point pointer rotated with sin and
   cos beside goldBall.png; theVillagerScene and theMainScene draw it).  It locks gfx+0x30, takes SDL_MapRGB of the
   color, and fills whole rows with `rep stosd`: opaque, alpha 255 on the ARGB8888 screen, and NO clip test (its
   caller keeps the points on screen).  Its rule, hd_tri_spans below, step for step:
     * the top vertex is the one with the strictly smallest y; when two share the smallest y there is none, and
       nothing is drawn (its registers stay 0 and the row loop never runs);
     * the other two are "left" and "right" by x alone (the smaller x is left; on a tie, VV5's own order), not by
       which side of the triangle they are on;
     * both edges start at the top x; each edge's step is (dx / dy) as int / int in the x87 at 53 bits, stored as
       a float;
     * rows y = top .. max(left y, right y) - 1 (the bottom row is never drawn): each fills trunc(xl) .. trunc(xr)
       inclusive when trunc(xl) <= trunc(xr), then on the row of the nearer vertex the edge that reached it turns
       toward the other vertex; then xl += step left, xr += step right, each a float sum.
   The unit harness (hd_focus_tri_harness.c) and tests/test_hd_focus_tri.py check this rule against the game's own
   code run in Unicorn.

   HD.  The 1x rows are recorded (the game's geometry exactly, as H5 records a diagonal line) and drawn at the HD
   scale as K-pixel-tall bars of the color, COPY (opaque, alpha 255).  The GPU clips to the target; nothing else is
   clipped, as in the game.

   THE HOOK (all or none with hd_render.h's own; hook-map row):
     game  address                 entry bytes (whole instructions)   signature                          HD
     VV5   0x409350 (file 0x9350)  83 EC 2C 8B 44 24 34 (7)            gfx: x1,y1,x2,y2,x3,y3,color; 1Ch  HD_OP_TRI
   The Tree of Life has no such routine.

   WIRING (hd_render.h, by the HD helper; this header changes nothing there by itself):
     1. #include "hd_tri.h" just before hd_draw_cmd (after hd_bind_target: it uses hd_push, hd_target,
        hd_put_point, hd_set_blend, hd_set_source, hd_quad, ...).
     2. hd_start: for game 5, check and trampoline HD_TRI_VV5 with the other sites (hd_tri_site(game) gives the row,
        NULL in other games), branch it to hd_tri_hook, and set hd_tri_orig to its trampoline (all or none: the same
        vvfp_install_sites call as the others).
     3. hd_draw_cmd: `case HD_OP_TRI: hd_tri_draw(c); break;` (an unknown op is skipped, so an unwired build only
        misses the triangle).
   The part above HD_GFX_TARGET's test needs no Windows: the unit harness includes this header alone. */
#ifndef VVFP_HD_TRI_H
#define VVFP_HD_TRI_H

/* ---- the game's rule (no Windows, no Direct3D) --------------------------------------------------------------------- */

typedef void (*hd_row_fn)(void *ctx, int y, int x1, int x2);

/* The game's float edge step: (int) dx / (int) dy in the x87 at 53 bits, rounded to a float when stored. */
static float hd_tri_step(int dx, int dy) {
    return (float)((double)dx / (double)dy);
}

/* The rows the game fills for the triangle (x[i], y[i]): put(ctx, y, a, b) for each row it writes (a <= b,
   inclusive), in its order.  Returns the rows written; 0 when nothing is drawn. */
static int hd_tri_spans(const int x[3], const int y[3], hd_row_fn put, void *ctx) {
    int tx, ty, lx, ly, rx, ry, mid, bottom, row, n = 0;
    float xl, xr, sl, sr;
    if (y[0] < y[1] && y[0] < y[2]) {
        tx = x[0], ty = y[0];
        if (x[1] > x[2]) lx = x[2], ly = y[2], rx = x[1], ry = y[1];
        else lx = x[1], ly = y[1], rx = x[2], ry = y[2];
    } else if (y[1] < y[0] && y[1] < y[2]) {
        tx = x[1], ty = y[1];
        if (x[0] > x[2]) lx = x[2], ly = y[2], rx = x[0], ry = y[0];
        else lx = x[0], ly = y[0], rx = x[2], ry = y[2];
    } else if (y[2] < y[0] && y[2] < y[1]) {
        tx = x[2], ty = y[2];
        if (x[1] > x[0]) lx = x[0], ly = y[0], rx = x[1], ry = y[1];
        else lx = x[1], ly = y[1], rx = x[0], ry = y[0];
    } else {
        return 0;   /* no single top vertex: the game's loop runs no row */
    }
    xl = xr = (float)tx;
    sl = hd_tri_step(lx - tx, ly - ty);
    sr = hd_tri_step(rx - tx, ry - ty);
    if (ry > ly) {
        mid = ly;
        bottom = ry;
    } else {
        mid = ry;
        bottom = ly;
    }
    for (row = ty; row < bottom; ++row) {
        int a = (int)xl, b = (int)xr;   /* _ftol2_sse: truncated */
        if (a <= b) {
            put(ctx, row, a, b);
            ++n;
        }
        if (row == mid) {               /* the nearer vertex: the edge that reached it turns to the other */
            if (mid == ly) sl = hd_tri_step(rx - lx, ry - ly);
            else sr = hd_tri_step(lx - rx, ly - ry);
        }
        xl = xl + sl;
        xr = xr + sr;
    }
    return n;
}

/* ---- the hook and its command (with hd_render.h) ------------------------------------------------------------------- */
#ifdef HD_GFX_TARGET

#define HD_OP_TRI 18                 /* hd_pts: (a, b) for each row from dst.y, count rows; a > b: an empty row */

static const hd_site HD_TRI_VV5 = {0x409350, 7, {0x83, 0xEC, 0x2C, 0x8B, 0x44, 0x24, 0x34}};   /* sub esp,2Ch; mov eax,[esp+34h] */

typedef void(__fastcall *hd_tri_fn)(void *, void *, int, int, int, int, int, int, unsigned int);
static hd_tri_fn hd_tri_orig;

/* The row to hook in this game, or NULL. */
static const hd_site *hd_tri_site(int game) {
    return game == 5 ? &HD_TRI_VV5 : NULL;
}

typedef struct {
    int first_y, next_y, ok;
} hd_tri_rows;

/* Rows come in order, one each from the top down (an unwritten row in between is stored empty). */
static void hd_tri_put_row(void *ctx, int y, int a, int b) {
    hd_tri_rows *r = (hd_tri_rows *)ctx;
    if (!r->ok) return;
    if (r->next_y == 0x7FFFFFFF) {
        r->first_y = r->next_y = y;
    }
    while (r->next_y < y) {
        int before = hd_npts;
        hd_put_point(NULL, 1, 0);
        if (hd_npts != before + 2) {
            r->ok = 0;
            return;
        }
        ++r->next_y;
    }
    {
        int before = hd_npts;
        hd_put_point(NULL, a, b);
        if (hd_npts != before + 2) {
            r->ok = 0;
            return;
        }
    }
    ++r->next_y;
}

/* 0x409350 (thiscall on the gfx: x1, y1, x2, y2, x3, y3, color 0x00BBGGRR; ret 1Ch). */
static void __fastcall hd_tri_hook(void *gfx, void *edx, int x1, int y1, int x2, int y2, int x3, int y3,
                                   unsigned int color) {
    if (hd_recording() && gfx != NULL) {
        __try {
            int xs[3], ys[3], first = hd_npts;
            hd_tri_rows rows;
            hd_surf *t;
            hd_cmd *c;
            xs[0] = x1, xs[1] = x2, xs[2] = x3;
            ys[0] = y1, ys[1] = y2, ys[2] = y3;
            rows.first_y = 0;
            rows.next_y = 0x7FFFFFFF;
            rows.ok = 1;
            if (hd_tri_spans(xs, ys, hd_tri_put_row, &rows) > 0 && rows.ok &&
                (t = hd_target(hd_gfx_target(gfx), _ReturnAddress())) != NULL &&
                (c = hd_push(HD_OP_TRI, t, _ReturnAddress())) != NULL) {
                c->first = first;
                c->count = (hd_npts - first) / 2;
                c->dst.y = rows.first_y;
                c->blend = HD_BLEND_COPY;
                c->mod = D3DCOLOR_ARGB(255, color & 0xFF, (color >> 8) & 0xFF, (color >> 16) & 0xFF);
            } else {
                hd_npts = first;
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            hd_stop("an exception while recording a triangle");
        }
    }
    hd_tri_orig(gfx, edx, x1, y1, x2, y2, x3, y3, color);
}

/* HD_OP_TRI at replay: each row a bar K pixels tall (rows alike in a run are one bar). */
static void hd_tri_draw(const hd_cmd *c) {
    static const float none[4] = {0, 0, 0, 0};
    int k, i = 0;
    if (c->op != HD_OP_TRI || !hd_bind_target(c->target)) return;
    k = c->target->tex_k;
    hd_set_blend(c->blend);
    hd_set_source(hd_ps_color, NULL, 1, 1, D3DTEXF_POINT);
    while (i < c->count) {
        int a = hd_pts[c->first + 2 * i], b = hd_pts[c->first + 2 * i + 1], j = i + 1;
        while (j < c->count && hd_pts[c->first + 2 * j] == a && hd_pts[c->first + 2 * j + 1] == b) ++j;
        if (a <= b) {
            hd_quad((float)(a * k), (float)((c->dst.y + i) * k), (float)((b + 1) * k), (float)((c->dst.y + j) * k), 0, 0,
                    0, 0, c->mod, 0, none, none);
        }
        i = j;
    }
}

#endif /* HD_GFX_TARGET */
#endif /* VVFP_HD_TRI_H */
