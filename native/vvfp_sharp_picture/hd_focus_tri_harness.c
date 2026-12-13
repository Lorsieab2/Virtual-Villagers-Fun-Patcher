/* hd_focus_tri_harness.c -- unit checks of the pure parts of hd_focus.h (the Focus Window's rectangles, the mask
   scaled to K) and hd_tri.h (New Believers' filled triangle); run by tests/test_hd_focus_tri.py.  Prints
   "PASS <name>" or "FAIL <name>: why" per check, "ALL PASSED" at the end, and exits 1 when anything failed.

   With an argument it answers the test's questions about the game's own code (run there in Unicorn), one per line
   of standard input:
     spans   "x1 y1 x2 y2 x3 y3"                      -> "n y a b y a b ..." (hd_tri_spans' rows)
     grab    "r0 r1 r2 r3 x y sprite_w sprite_h"      -> "0" or "1 sx sy dx dy w h" (hd_focus_grab_rects)
     alpha   "mask_w mask_h has_r r0 r1 r2 r3 x y image_w image_h" -> "0" or "1 sx sy dx dy w h"
     raw     "x y w h skip pitch_bytes clip_x1 clip_y1 clip_x2 clip_y2" -> the row stride, 0: nothing copied
             (hd_raw_copy_stride, The Secret City's rule, checked against The Tree of Life's and New Believers') */

#define _CRT_SECURE_NO_WARNINGS
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hd_focus.h"
#include "hd_tri.h"

static int failures;

static void check(int ok, const char *name, const char *why) {
    if (ok) {
        printf("PASS %s\n", name);
    } else {
        printf("FAIL %s: %s\n", name, why);
        ++failures;
    }
}

/* ---- the triangle -------------------------------------------------------------------------------------------------- */

#define ROWS_CAP 4096
typedef struct {
    int n;
    int y[ROWS_CAP], a[ROWS_CAP], b[ROWS_CAP];
} rows;

static void put_row(void *ctx, int y, int a, int b) {
    rows *r = (rows *)ctx;
    if (r->n < ROWS_CAP) {
        r->y[r->n] = y;
        r->a[r->n] = a;
        r->b[r->n] = b;
    }
    ++r->n;
}

static int tri(int x1, int y1, int x2, int y2, int x3, int y3, rows *r) {
    int x[3], y[3];
    x[0] = x1, x[1] = x2, x[2] = x3;
    y[0] = y1, y[1] = y2, y[2] = y3;
    r->n = 0;
    return hd_tri_spans(x, y, put_row, r);
}

/* The rows New Believers' own 0x409350 fills (read from the stock executable run in Unicorn). */
static int same_rows(const rows *r, const int *expect, int n) {
    int i;
    if (r->n != n) return 0;
    for (i = 0; i < n; ++i) {
        if (r->y[i] != expect[3 * i] || r->a[i] != expect[3 * i + 1] || r->b[i] != expect[3 * i + 2]) return 0;
    }
    return 1;
}

static void tri_checks(void) {
    static const int down[] = {0, 5, 5, 1, 4, 5, 2, 4, 6, 3, 3, 6, 4, 3, 7, 5, 2, 7, 6, 2, 8, 7, 1, 8, 8, 1, 9, 9, 0, 9};
    rows r;
    int i, n;

    n = tri(5, 0, 0, 10, 10, 10, &r);
    check(n == 10 && same_rows(&r, down, 10), "tri_game_rows", "a flat-bottomed triangle's rows are not the game's");

    check(tri(0, 0, 10, 0, 5, 10, &r) == 0 && tri(5, 10, 0, 0, 10, 0, &r) == 0 && tri(3, 7, 3, 7, 3, 7, &r) == 0,
          "tri_shared_top_draws_nothing", "two vertices sharing the smallest y drew rows");

    /* the bottom row is never drawn, the top vertex's row always is (one pixel at its x) */
    n = tri(20, 5, 10, 9, 30, 12, &r);
    check(n > 0 && r.y[0] == 5 && r.a[0] == 20 && r.b[0] == 20 && r.y[r.n - 1] == 11, "tri_top_and_bottom_rows",
          "the first row is not the top vertex's or the last is the bottom's");

    /* every vertex order gives the same rows (the rule sorts them) */
    {
        rows a, b2;
        int same = 1, k;
        static const int p[6][3] = {{0, 1, 2}, {0, 2, 1}, {1, 0, 2}, {1, 2, 0}, {2, 0, 1}, {2, 1, 0}};
        int xs[3] = {13, 2, 40}, ys[3] = {1, 30, 22};
        tri(xs[0], ys[0], xs[1], ys[1], xs[2], ys[2], &a);
        for (k = 1; k < 6; ++k) {
            tri(xs[p[k][0]], ys[p[k][0]], xs[p[k][1]], ys[p[k][1]], xs[p[k][2]], ys[p[k][2]], &b2);
            if (b2.n != a.n) same = 0;
            for (i = 0; same && i < a.n; ++i) same = a.y[i] == b2.y[i] && a.a[i] == b2.a[i] && a.b[i] == b2.b[i];
        }
        check(same && a.n == 29, "tri_vertex_order", "the rows depend on the order the vertices are given in");
    }

    /* "left" and "right" are by x alone: the nearer vertex (101, 101) has the smaller x but lies right of the edge to
       (102, 140), so the game's "left" edge runs right of its "right" edge and rows 101-119 are not drawn (the
       game's own rows, from the stock executable) */
    n = tri(100, 100, 101, 101, 102, 140, &r);
    check(n == 21 && r.y[0] == 100 && r.a[0] == 100 && r.b[0] == 100 && r.y[1] == 120 && r.a[1] == 101 &&
              r.b[1] == 101 && r.y[20] == 139 && r.a[20] == 101 && r.b[20] == 101,
          "tri_left_right_by_x", "the rows where the game's left edge passes its right edge were drawn");

    /* rows are contiguous runs in increasing y, at most one each */
    n = tri(300, 10, -50, 400, 700, 500, &r);
    {
        int ok = n == r.n && n > 0;
        for (i = 1; ok && i < r.n; ++i) ok = r.y[i] > r.y[i - 1] && r.a[i] <= r.b[i];
        check(ok, "tri_rows_in_order", "rows out of order or empty rows reported");
    }
}

/* ---- the Focus Window's rectangles --------------------------------------------------------------------------------- */

static void rect_checks(void) {
    hd_rect s, d;
    int r1[4] = {100, 50, 300, 250};
    int r2[4] = {10, 20, 74, 84};
    check(hd_focus_grab_rects(r1, 0, 0, 200, 200, &s, &d) && s.x == 100 && s.y == 50 && s.w == 200 && s.h == 200 &&
              d.x == 0 && d.y == 0 && d.w == 200 && d.h == 200,
          "grab_rects_whole", "the screen grab's rectangles differ from the game's");
    check(hd_focus_grab_rects(r1, 50, 20, 200, 200, &s, &d) && s.w == 150 && s.h == 180 && d.x == 50 && d.y == 20,
          "grab_rects_cut", "the grab is not cut to the sprite's right and bottom edges");
    check(!hd_focus_grab_rects(r1, 200, 0, 200, 200, &s, &d) && !hd_focus_grab_rects(r1, 0, 0, 0, 0, &s, &d),
          "grab_rects_nothing", "a grab outside the sprite (or with no picture) blitted");
    check(hd_focus_alpha_rects(64, 48, NULL, 0, 0, 200, 200, &s, &d) && s.x == 0 && s.y == 0 && s.w == 64 &&
              s.h == 48 && d.x == 0 && d.y == 0,
          "alpha_rects_whole_mask", "the whole mask is not copied at (x, y)");
    check(hd_focus_alpha_rects(64, 48, r2, 30, 40, 80, 70, &s, &d) && s.x == 10 && s.y == 20 && s.w == 50 &&
              s.h == 30 && d.x == 30 && d.y == 40,
          "alpha_rects_cut", "the copy is not cut to the image's right and bottom edges");
    check(!hd_focus_alpha_rects(64, 48, NULL, 80, 0, 80, 70, &s, &d), "alpha_rects_nothing",
          "a copy starting at the image's right edge copied something");
}

/* ---- the mask at K ------------------------------------------------------------------------------------------------- */

static void upscale_checks(void) {
    enum { W = 23, H = 17 };
    static unsigned char src[H][W * 4];
    static unsigned char out[H * 4][W * 4];
    int x, y, k, ok;
    unsigned int seed = 12345;
    for (y = 0; y < H; ++y) {
        for (x = 0; x < W * 4; ++x) {
            seed = seed * 1103515245u + 12345u;
            src[y][x] = (unsigned char)(seed >> 16);
        }
    }
    hd_mask_upscale_alpha(&src[0][0], W * 4, W, H, 1, &out[0][0]);
    ok = 1;
    for (y = 0; y < H; ++y) {
        for (x = 0; x < W; ++x) ok &= out[0][y * W + x] == src[y][x * 4 + 3];
    }
    check(ok, "upscale_k1_is_the_alpha", "K = 1 does not give the mask's own alpha");

    for (k = 2; k <= 4; k += 2) {
        int worst = 0, inside = 1;
        for (y = 0; y < H; ++y) {
            for (x = 0; x < W; ++x) src[y][x * 4 + 3] = 200;
        }
        hd_mask_upscale_alpha(&src[0][0], W * 4, W, H, k, &out[0][0]);
        ok = 1;
        for (y = 0; y < H * k; ++y) {
            for (x = 0; x < W * k; ++x) ok &= out[0][y * W * k + x] == 200;
        }
        check(ok, k == 2 ? "upscale_constant_k2" : "upscale_constant_k4", "a constant mask is not constant at K");

        /* a ramp across x (alpha 10 x): each K x K block averages back to the pixel's own alpha (+-1) inside, and
           every value lies between its two neighbors' */
        for (y = 0; y < H; ++y) {
            for (x = 0; x < W; ++x) src[y][x * 4 + 3] = (unsigned char)(10 * x);
        }
        hd_mask_upscale_alpha(&src[0][0], W * 4, W, H, k, &out[0][0]);
        for (y = 0; y < H; ++y) {
            for (x = 1; x < W - 1; ++x) {
                int sum = 0, i, j, avg, d;
                for (j = 0; j < k; ++j) {
                    for (i = 0; i < k; ++i) {
                        int v = out[0][(y * k + j) * W * k + x * k + i];
                        sum += v;
                        if (v < 10 * (x - 1) || v > 10 * (x + 1)) inside = 0;
                    }
                }
                avg = (sum + k * k / 2) / (k * k);
                d = avg - 10 * x;
                if (d < 0) d = -d;
                if (d > worst) worst = d;
            }
        }
        check(worst <= 1 && inside, k == 2 ? "upscale_ramp_k2" : "upscale_ramp_k4",
              "a ramp's blocks do not average back to the mask's alpha");
    }
}

/* ---- answers for the test ------------------------------------------------------------------------------------------ */

static int answer(const char *mode) {
    char line[512];
    while (fgets(line, sizeof line, stdin) != NULL) {
        if (strcmp(mode, "spans") == 0) {
            rows r;
            int v[6], i;
            if (sscanf(line, "%d %d %d %d %d %d", &v[0], &v[1], &v[2], &v[3], &v[4], &v[5]) != 6) return 2;
            tri(v[0], v[1], v[2], v[3], v[4], v[5], &r);
            printf("%d", r.n);
            for (i = 0; i < r.n && i < ROWS_CAP; ++i) printf(" %d %d %d", r.y[i], r.a[i], r.b[i]);
            printf("\n");
        } else if (strcmp(mode, "grab") == 0) {
            int q[4], x, y, w, h;
            hd_rect s, d;
            if (sscanf(line, "%d %d %d %d %d %d %d %d", &q[0], &q[1], &q[2], &q[3], &x, &y, &w, &h) != 8) return 2;
            if (hd_focus_grab_rects(q, x, y, w, h, &s, &d)) printf("1 %d %d %d %d %d %d\n", s.x, s.y, d.x, d.y, s.w, s.h);
            else printf("0\n");
        } else if (strcmp(mode, "alpha") == 0) {
            int mw, mh, has, q[4], x, y, w, h;
            hd_rect s, d;
            if (sscanf(line, "%d %d %d %d %d %d %d %d %d %d %d", &mw, &mh, &has, &q[0], &q[1], &q[2], &q[3], &x, &y, &w,
                       &h) != 11) {
                return 2;
            }
            if (hd_focus_alpha_rects(mw, mh, has ? q : NULL, x, y, w, h, &s, &d)) {
                printf("1 %d %d %d %d %d %d\n", s.x, s.y, d.x, d.y, s.w, s.h);
            } else {
                printf("0\n");
            }
        } else if (strcmp(mode, "raw") == 0) {   /* the raw copy's rule (hd_math.h, The Secret City's H12) */
            int x, y, w, h, skip, pitch;
            hd_clip c;
            if (sscanf(line, "%d %d %d %d %d %d %d %d %d %d", &x, &y, &w, &h, &skip, &pitch, &c.x1, &c.y1, &c.x2,
                       &c.y2) != 10) {
                return 2;
            }
            printf("%d\n", hd_raw_copy_stride(x, y, w, h, skip, pitch, &c));
        } else {
            return 2;
        }
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1) return answer(argv[1]);
    tri_checks();
    rect_checks();
    upscale_checks();
    printf(failures == 0 ? "ALL PASSED\n" : "%d FAILED\n", failures);
    return failures == 0 ? 0 : 1;
}
