/* hd_no_memory_harness.c -- why HD art was not used, as hd_art.h finds it: a file the game had no memory left to read
   is not called missing or damaged, and a picture with no memory for its tile plan is not called uncuttable.  hd_art.h's
   own loading code, with malloc failing on request; no graphics card.  Built and run by tests/test_hd_no_memory_log.py:
   <exe> <folder with good.png, bad.png, good.dds>. */
#define COBJMACROS
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <d3d9.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int g_fail_from = -1;   /* the mallocs from this one on fail (-1: none) */
static void *test_malloc(size_t n) {
    if (g_fail_from == 0) return NULL;
    if (g_fail_from > 0) --g_fail_from;
    return malloc(n);
}

#include "hd_math.h"
#include "hd_registry.h"

static char g_log[2048];
static void hd_log(const char *format, ...) {
    va_list a;
    va_start(a, format);
    _vsnprintf(g_log, sizeof g_log - 1, format, a);
    va_end(a);
}
static UINT vvfp_patcher_file_path_w(wchar_t *out, DWORD cap, const char *leaf) {
    (void)out, (void)cap, (void)leaf;
    return 0;
}
static void *hd_dev;
static hd_registry hd_reg;
static unsigned int hd_max_tex = 8192, hd_budget_mb = 512;
static int hd_scale = 4;
#define HD_PERF_MARK(t)
#define HD_PERF_ADD(field, t)
#define HD_NOTE(...)
#define HD_COUNT(what)
#define malloc test_malloc
#include "hd_art_loading.h"   /* made by the test: hd_art.h up to its draws */
#undef malloc

static int g_bad;
static void check(int ok, const char *what) {
    printf("%s %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) g_bad = 1;
}

static void decode(const char *file, int fail_from, int want_picture, LONG want_flag, const char *what) {
    volatile LONG flag = 0;
    hd_pixels *p;
    g_fail_from = fail_from;
    p = hd_art_decode(file, &flag);
    g_fail_from = -1;
    check((p != NULL) == want_picture && flag == want_flag, what);
    free(p);
}

static void read_file(const char *file, int fail_from, int want_data, LONG want_flag, const char *what) {
    volatile LONG flag = 0;
    wchar_t path[MAX_PATH + 160];
    DWORD size = 0;
    char *d;
    hd_art_path(file, path);
    g_fail_from = fail_from;
    d = hd_art_read(path, &size, &flag);
    g_fail_from = -1;
    check((d != NULL) == want_data && flag == want_flag, what);
    free(d);
}

static void plan(int cw, int fail_from, const char *want, const char *not_want, const char *what) {
    static hd_art_entry e;
    hd_art_tiles *t;
    memset(&e, 0, sizeof e);
    lstrcpynA(e.file, "sheet.png", sizeof e.file);
    e.kind = 1;
    e.cw = cw;
    e.ch = 16;
    e.cols = 200;
    e.rows = 1;
    e.tw = cw * hd_scale * e.cols;
    e.th = 16 * hd_scale;
    g_log[0] = 0;
    g_fail_from = fail_from;
    t = hd_art_plan_tiles(&e, "sheet", hd_scale, 4096);
    g_fail_from = -1;
    if (want == NULL) check(t != NULL && g_log[0] == 0, what);
    else check(t == NULL && strstr(g_log, want) != NULL && strstr(g_log, not_want) == NULL, what);
    hd_art_tiles_free(t);
}

int main(int argc, char **argv) {
    if (argc < 2) return 3;
    MultiByteToWideChar(CP_ACP, 0, argv[1], -1, hd_art_dir, MAX_PATH);
    if (hd_wic_factory() == NULL) {
        printf("no WIC here\n");
        return 2;
    }
    decode("good.png", -1, 1, 0, "a good picture is decoded");
    decode("good.png", 0, 0, 1, "a good picture with no memory for it: no memory");
    decode("bad.png", -1, 0, 0, "a damaged picture: damaged");
    decode("none.png", -1, 0, 0, "a missing picture: missing");
    read_file("good.dds", -1, 1, 0, "a good .dds is read");
    read_file("good.dds", 0, 0, 1, "a good .dds with no memory for it: no memory");
    read_file("none.dds", 0, 0, 0, "a missing .dds: missing");
    plan(64, -1, NULL, NULL, "a sheet of small cells is cut");
    plan(64, 0, "out of memory", "bigger than a tile,", "no memory for the cut: says so");
    plan(2000, -1, "bigger than a tile,", "out of memory", "cells bigger than a tile: says so");
    printf("%s\n", g_bad ? "FAILED" : "ALL PASSED");
    return g_bad;
}
