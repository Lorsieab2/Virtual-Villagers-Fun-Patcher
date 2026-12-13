/* hd_debug.h -- DEBUG BUILDS ONLY (the TEST build, or VVFP_HD_DEBUG): never in the shipped DLL (hd_render.h includes
   it only when HD_DEBUG is set).  The owner's HD renderer spec, section 14: the 1x GPU reference.

   With HDScale=1 the renderer draws the original art at 1x, so its picture must equal the game's own CPU picture
   within rounding.  Every HDDiffEvery frames (ini, 30 when missing; 0 turns it off) the screen's render target is
   read back and compared with the game's picture (RGB, tolerance HDDiffTol, 2 when missing); "HD Debug.txt" beside
   the DLL gets one line per check (mismatched pixels, the largest difference, the frame's commands and uploads) and,
   for the worst 32x32 tiles, the last command that drew there (operation, the game's call site, picture, source
   and destination rectangles, color, blend): missing draws, wrong blends, clips and rectangles show up there.  With
   VVFP_HD_SHOTS set to a folder, each check also writes a picture: the CPU frame | the GPU frame | the differences
   (white: over the tolerance), 2400x600. */

typedef struct {
    int every, tol;
    unsigned int frames, checks, shots;
    int blits, ex, ex_scaled, tints, rects, lines, uploads, loads, font_variants;
    IDirect3DSurface9 *readback;
    wchar_t shots_dir[MAX_PATH];
    unsigned int *gpu;
    const void *seen_fmt[64];
    int seen_count[64];
} hd_dbg_state;
static hd_dbg_state hd_dbg;

#define HD_COUNT(what) (++hd_dbg.what)

/* The file stays open for the session: opening and closing it for each line cost 10-200 ms a line (the file is
   scanned on close), which the frame timings then counted as the renderer's. */
static HANDLE hd_dbg_file = INVALID_HANDLE_VALUE;
static void hd_dbg_write(const char *text, int len, int fresh) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    DWORD wrote;
    if (fresh && hd_dbg_file != INVALID_HANDLE_VALUE) {
        CloseHandle(hd_dbg_file);
        hd_dbg_file = INVALID_HANDLE_VALUE;
    }
    if (hd_dbg_file == INVALID_HANDLE_VALUE) {
        if (vvfp_patcher_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, "HD Debug.txt") == 0) return;
        hd_dbg_file = CreateFileW(path, FILE_APPEND_DATA | (fresh ? GENERIC_WRITE : 0), FILE_SHARE_READ | FILE_SHARE_DELETE,
                                  NULL, fresh ? CREATE_ALWAYS : OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        if (hd_dbg_file == INVALID_HANDLE_VALUE) return;
    }
    SetFilePointer(hd_dbg_file, 0, NULL, FILE_END);
    WriteFile(hd_dbg_file, text, (DWORD)len, &wrote, NULL);
}

/* A line in the log; each message (by its format) at most 40 times. */
static void hd_dbg_note(const char *fmt, ...) {
    char text[1024];
    int len, i;
    va_list args;
    for (i = 0; i < 64; ++i) {
        if (hd_dbg.seen_fmt[i] == fmt || hd_dbg.seen_fmt[i] == NULL) break;
    }
    if (i < 64) {
        hd_dbg.seen_fmt[i] = fmt;
        if (++hd_dbg.seen_count[i] > 40) return;
    }
    va_start(args, fmt);
    len = wvsprintfA(text, fmt, args);
    va_end(args);
    if (len < 0) return;
    if (len > (int)sizeof text - 3) len = (int)sizeof text - 3;
    text[len++] = '\r';
    text[len++] = '\n';
    hd_dbg_write(text, len, 0);
}
#define HD_NOTE(...) hd_dbg_note(__VA_ARGS__)

static void hd_dbg_settings(const wchar_t *ini) {
    wchar_t dir[MAX_PATH];
    DWORD n;
    hd_dbg.every = GetPrivateProfileIntW(L"Sharp Picture", L"HDDiffEvery", 30, ini);
    hd_dbg.tol = GetPrivateProfileIntW(L"Sharp Picture", L"HDDiffTol", 2, ini);
    n = GetEnvironmentVariableW(L"VVFP_HD_SHOTS", dir, MAX_PATH);
    if (n > 0 && n < MAX_PATH) {
        lstrcpynW(hd_dbg.shots_dir, dir, MAX_PATH);
        CreateDirectoryW(hd_dbg.shots_dir, NULL);
    }
}

static void hd_dbg_started(void) {
    char text[256];
    int len = wsprintfA(text, "HD renderer started: game %d, HDScale=%d, budget %u MB, diff every %d frames, "
                              "tolerance %d\r\n", hd_game, hd_scale, hd_budget_mb, hd_dbg.every, hd_dbg.tol);
    hd_dbg_write(text, len, 1);
}

static void hd_dbg_uploaded(const hd_surf *s) {
    static const char *const KINDS[] = {"?", "STATIC", "FONT_VARIANT", "SCREEN", "TEMP", "OFFSCREEN", "PLACEHOLDER"};
    if (s->kind == HD_KIND_TEMP && hd_dbg.checks > 2) return;   /* TEMPs upload every frame: noted early only */
    HD_NOTE("upload %s %s %dx%d (frame %u)", KINDS[s->kind >= 0 && s->kind <= 6 ? s->kind : 0],
            s->name[0] ? s->name : "-", s->w, s->h, hd_reg.frame);
}

static const char *hd_dbg_op(int op) {
    switch (op) {
    case HD_OP_DRAW: return "DRAW";
    case HD_OP_BOX: return "BOX";
    case HD_OP_FILL: return "FILL";
    case HD_OP_POINTS: return "LINE";
    case HD_OP_INIT: return "INIT";
    default: return "?";
    }
}

static void hd_dbg_shot(const unsigned char *cpu, int pitch, const unsigned int *gpu, int w, int h, int tol) {
    wchar_t path[MAX_PATH + 64];
    HANDLE f;
    DWORD wrote;
    BITMAPFILEHEADER bf;
    BITMAPINFOHEADER bi;
    int row = ((3 * w * 3) + 3) & ~3, y, x;
    unsigned char *line;
    if (hd_dbg.shots_dir[0] == 0 || hd_dbg.shots >= 400) return;
    wsprintfW(path, L"%s\\hd_%04u_f%06u.bmp", hd_dbg.shots_dir, hd_dbg.shots++, hd_dbg.frames);
    line = (unsigned char *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, (SIZE_T)row);
    if (line == NULL) return;
    f = CreateFileW(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) {
        HeapFree(GetProcessHeap(), 0, line);
        return;
    }
    memset(&bf, 0, sizeof bf);
    memset(&bi, 0, sizeof bi);
    bf.bfType = 0x4D42;
    bf.bfOffBits = sizeof bf + sizeof bi;
    bf.bfSize = bf.bfOffBits + (DWORD)row * h;
    bi.biSize = sizeof bi;
    bi.biWidth = 3 * w;
    bi.biHeight = h;
    bi.biPlanes = 1;
    bi.biBitCount = 24;
    WriteFile(f, &bf, sizeof bf, &wrote, NULL);
    WriteFile(f, &bi, sizeof bi, &wrote, NULL);
    for (y = h - 1; y >= 0; --y) {
        const unsigned int *c = (const unsigned int *)(cpu + (size_t)y * pitch);
        const unsigned int *g = gpu + (size_t)y * w;
        for (x = 0; x < w; ++x) {
            unsigned int a = c[x], b = g[x];
            int d = 0, k;
            for (k = 0; k < 24; k += 8) {
                int e = (int)((a >> k) & 0xFF) - (int)((b >> k) & 0xFF);
                if (e < 0) e = -e;
                if (e > d) d = e;
            }
            line[3 * x] = (unsigned char)a;
            line[3 * x + 1] = (unsigned char)(a >> 8);
            line[3 * x + 2] = (unsigned char)(a >> 16);
            line[3 * (w + x)] = (unsigned char)b;
            line[3 * (w + x) + 1] = (unsigned char)(b >> 8);
            line[3 * (w + x) + 2] = (unsigned char)(b >> 16);
            {
                unsigned char v = (unsigned char)(d > tol ? 255 : d * 40);
                line[3 * (2 * w + x)] = line[3 * (2 * w + x) + 1] = line[3 * (2 * w + x) + 2] = v;
            }
        }
        WriteFile(f, line, (DWORD)row, &wrote, NULL);
    }
    CloseHandle(f);
    HeapFree(GetProcessHeap(), 0, line);
}

/* The last screen command whose destination covers (x, y, x + 32, y + 32), or NULL. */
static const hd_cmd *hd_dbg_last_at(int x, int y) {
    int i;
    for (i = hd_ncmds - 1; i >= 0; --i) {
        const hd_cmd *c = &hd_cmds[i];
        if (c->target != hd_screen) continue;
        if (c->op == HD_OP_POINTS) continue;
        if (c->dst.x < x + 32 && c->dst.x + c->dst.w > x && c->dst.y < y + 32 && c->dst.y + c->dst.h > y) return c;
    }
    return NULL;
}

/* With VVFP_HD_TRACE set: every 200th frame (40 at most) every command of the frame, one line each, in
   "HD Trace.txt" beside the DLL (what drew where, from which picture, at which scale). */
static void hd_dbg_trace(void) {
    static int on = -1, dumps;
    static const char *const KINDS[] = {"?", "STATIC", "FONT_VARIANT", "SCREEN", "TEMP", "OFFSCREEN", "PLACEHOLDER"};
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    char text[512];
    HANDLE f;
    DWORD wrote;
    int i, len;
    if (on < 0) on = GetEnvironmentVariableW(L"VVFP_HD_TRACE", NULL, 0) > 0;
    if (!on || dumps >= 40 || hd_dbg.frames % 200 != 0) return;
    if (vvfp_patcher_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, "HD Trace.txt") == 0) return;
    f = CreateFileW(path, FILE_APPEND_DATA, FILE_SHARE_READ, NULL, dumps == 0 ? CREATE_ALWAYS : OPEN_ALWAYS,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (f == INVALID_HANDLE_VALUE) return;
    ++dumps;
    len = wsprintfA(text, "frame %u: %d commands\r\n", hd_dbg.frames, hd_ncmds);
    WriteFile(f, text, (DWORD)len, &wrote, NULL);
    for (i = 0; i < hd_ncmds; ++i) {
        const hd_cmd *c = &hd_cmds[i];
        const hd_surf *s = c->src, *t = c->target;
        len = wsprintfA(text, "%d %s %p into %s k%d %dx%d from %s %s k%d art%d ps%d blend %d src %d,%d %dx%d "
                              "dst %d,%d %dx%d mod %08X\r\n",
                        i, hd_dbg_op(c->op), c->site, t != NULL ? KINDS[t->kind >= 0 && t->kind <= 6 ? t->kind : 0] : "-",
                        t != NULL ? t->tex_k : 0, t != NULL ? t->w : 0, t != NULL ? t->h : 0,
                        s != NULL ? KINDS[s->kind >= 0 && s->kind <= 6 ? s->kind : 0] : "-",
                        s != NULL && s->name[0] ? s->name : "-", s != NULL ? s->tex_k : 0, s != NULL ? s->art : 0,
                        c->ps, c->blend, c->srect.x, c->srect.y, c->srect.w, c->srect.h, c->dst.x, c->dst.y, c->dst.w,
                        c->dst.h, c->mod);
        WriteFile(f, text, (DWORD)len, &wrote, NULL);
    }
    CloseHandle(f);
}

/* After the replay (before the present): the 1x reference check. */
static void hd_dbg_frame(void) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)hd_dev;
    IDirect3DSurface9 *level = NULL;
    D3DLOCKED_RECT locked;
    int w, h, x, y, bad = 0, worst = 0, hist[5] = {0, 0, 0, 0, 0}, tiles_w, tiles_h, t, shown;
    static int tile_bad[(1024 / 32 + 1) * (768 / 32 + 1)];
    static int last_bad = -1;
    char text[1024];
    int len;
    ++hd_dbg.frames;
    hd_dbg_trace();
    if (hd_scale != 1 || hd_dbg.every <= 0 || hd_screen == NULL || hd_screen->tex == NULL || hd_frame_pixels == NULL ||
        hd_dbg.frames % (unsigned int)hd_dbg.every != 0) {
        hd_dbg.blits = hd_dbg.ex = hd_dbg.ex_scaled = hd_dbg.tints = hd_dbg.rects = hd_dbg.lines = 0;
        hd_dbg.uploads = hd_dbg.loads = hd_dbg.font_variants = 0;
        return;
    }
    w = hd_screen->tex_w;
    h = hd_screen->tex_h;
    if (w != g_frame_w || h != g_frame_h) return;
    if (hd_dbg.readback == NULL &&
        FAILED(IDirect3DDevice9_CreateOffscreenPlainSurface(dev, w, h, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM,
                                                            &hd_dbg.readback, NULL))) {
        return;
    }
    if (hd_dbg.gpu == NULL) hd_dbg.gpu = (unsigned int *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)w * h * 4);
    if (hd_dbg.gpu == NULL) return;
    if (FAILED(IDirect3DTexture9_GetSurfaceLevel((IDirect3DTexture9 *)hd_screen->tex, 0, &level))) return;
    if (FAILED(IDirect3DDevice9_GetRenderTargetData(dev, level, hd_dbg.readback)) ||
        FAILED(IDirect3DSurface9_LockRect(hd_dbg.readback, &locked, NULL, D3DLOCK_READONLY))) {
        IDirect3DSurface9_Release(level);
        return;
    }
    for (y = 0; y < h; ++y) {
        memcpy(hd_dbg.gpu + (size_t)y * w, (const unsigned char *)locked.pBits + (size_t)y * locked.Pitch, (size_t)w * 4);
    }
    IDirect3DSurface9_UnlockRect(hd_dbg.readback);
    IDirect3DSurface9_Release(level);
    ++hd_dbg.checks;
    tiles_w = (w + 31) / 32;
    tiles_h = (h + 31) / 32;
    memset(tile_bad, 0, sizeof tile_bad);
    for (y = 0; y < h; ++y) {
        const unsigned int *c = (const unsigned int *)((const unsigned char *)hd_frame_pixels + (size_t)y * hd_frame_pitch);
        const unsigned int *g = hd_dbg.gpu + (size_t)y * w;
        for (x = 0; x < w; ++x) {
            unsigned int a = c[x], b = g[x];
            int d = 0, k;
            for (k = 0; k < 24; k += 8) {
                int e = (int)((a >> k) & 0xFF) - (int)((b >> k) & 0xFF);
                if (e < 0) e = -e;
                if (e > d) d = e;
            }
            hist[d == 0 ? 0 : d == 1 ? 1 : d == 2 ? 2 : d <= 8 ? 3 : 4]++;
            if (d > worst) worst = d;
            if (d > hd_dbg.tol) {
                ++bad;
                ++tile_bad[(y / 32) * tiles_w + x / 32];
            }
        }
    }
    len = wsprintfA(text, "check %u (frame %u): %d pixels over %d (largest %d; exact %d, 1: %d, 2: %d, 3-8: %d, 9+: %d); "
                          "%d commands (blit %d, ex %d, ex scaled %d, tint %d, rect %d, line %d), %d uploads, "
                          "%d records, %d textures, %u MB\r\n",
                    hd_dbg.checks, hd_dbg.frames, bad, hd_dbg.tol, worst, hist[0], hist[1], hist[2], hist[3], hist[4],
                    hd_ncmds, hd_dbg.blits, hd_dbg.ex, hd_dbg.ex_scaled, hd_dbg.tints, hd_dbg.rects, hd_dbg.lines,
                    hd_uploads, hd_reg.live, hd_reg.with_tex, (unsigned int)(hd_reg.tex_bytes >> 20));
    hd_dbg_write(text, len, 0);
    /* the worst tiles (up to 6) and what drew there last */
    for (shown = 0; shown < 6 && bad > 0; ++shown) {
        int best = -1, most = 0, tx, ty, fx = -1, fy = -1;
        const hd_cmd *c;
        for (t = 0; t < tiles_w * tiles_h; ++t) {
            if (tile_bad[t] > most) {
                most = tile_bad[t];
                best = t;
            }
        }
        if (best < 0) break;
        tile_bad[best] = 0;
        tx = (best % tiles_w) * 32;
        ty = (best / tiles_w) * 32;
        for (y = ty; y < ty + 32 && y < h && fx < 0; ++y) {
            const unsigned int *cr = (const unsigned int *)((const unsigned char *)hd_frame_pixels + (size_t)y * hd_frame_pitch);
            for (x = tx; x < tx + 32 && x < w; ++x) {
                unsigned int a = cr[x], b = hd_dbg.gpu[(size_t)y * w + x];
                int k, d = 0;
                for (k = 0; k < 24; k += 8) {
                    int e = (int)((a >> k) & 0xFF) - (int)((b >> k) & 0xFF);
                    if (e < 0) e = -e;
                    if (e > d) d = e;
                }
                if (d > hd_dbg.tol) {
                    fx = x;
                    fy = y;
                    break;
                }
            }
        }
        c = hd_dbg_last_at(tx, ty);
        if (fx >= 0) {
            unsigned int a = ((const unsigned int *)((const unsigned char *)hd_frame_pixels + (size_t)fy * hd_frame_pitch))[fx];
            unsigned int b = hd_dbg.gpu[(size_t)fy * w + fx];
            len = wsprintfA(text, "  tile %d,%d: %d pixels; first %d,%d cpu %06X gpu %06X", tx, ty, most, fx, fy,
                            a & 0xFFFFFF, b & 0xFFFFFF);
        } else {
            len = wsprintfA(text, "  tile %d,%d: %d pixels", tx, ty, most);
        }
        if (c != NULL) {
            len += wsprintfA(text + len, "; last %s from %p %s src %d,%d %dx%d dst %d,%d %dx%d mod %08X tint %08X blend %d",
                             hd_dbg_op(c->op), c->site,
                             c->src != NULL && c->src->name[0] ? c->src->name : (c->src != NULL ? "(unnamed)" : "-"),
                             c->srect.x, c->srect.y, c->srect.w, c->srect.h, c->dst.x, c->dst.y, c->dst.w, c->dst.h,
                             c->mod, c->tint, c->blend);
        } else {
            len += wsprintfA(text + len, "; no recorded draw covers it (a missing draw)");
        }
        text[len++] = '\r';
        text[len++] = '\n';
        hd_dbg_write(text, len, 0);
    }
    if (hd_dbg.shots_dir[0] != 0 && (bad != last_bad || hd_dbg.checks % 10 == 1)) {
        hd_dbg_shot((const unsigned char *)hd_frame_pixels, hd_frame_pitch, hd_dbg.gpu, w, h, hd_dbg.tol);
    }
    last_bad = bad;
    hd_dbg.blits = hd_dbg.ex = hd_dbg.ex_scaled = hd_dbg.tints = hd_dbg.rects = hd_dbg.lines = 0;
    hd_dbg.uploads = hd_dbg.loads = hd_dbg.font_variants = 0;
}

/* Frame pacing (the HD Remaster performance standards: measure).  The time from one present to the next, the frames
   over 33 / 50 / 100 ms, the worst one and the HD art loading inside it, and the process's free address space (32-bit:
   2-4 GB in all).  "perf" lines every 10 seconds (the run so far); a "freeze" line for each frame over 100 ms (the first
   40). */
static struct {
    LARGE_INTEGER freq, last, window;
    unsigned long long art_ticks;                   /* HD art loading since the last present */
    unsigned long long create_ticks, copy_ticks, evict_ticks, start_ticks, plan_ticks, reg_ticks, free_ticks,
        wanted_ticks;   /* of it: texture creates, row copies,
                                                                            evictions, loads started by draws, checks and tile plans,
                                                                            the registry's bookkeeping */
    unsigned int frames, over33, over50, over100, worst_ms, worst_art_ms, worst_frame;
    unsigned int min_free_va_mb, max_tex_mb, max_set_mb, max_set_art_mb, max_set_frame;
} hd_perf;

#define HD_PERF_T0 LARGE_INTEGER hd_perf_t0; QueryPerformanceCounter(&hd_perf_t0)
#define HD_PERF_T1 do { LARGE_INTEGER t1_; QueryPerformanceCounter(&t1_); \
                        hd_perf.art_ticks += (unsigned long long)(t1_.QuadPart - hd_perf_t0.QuadPart); } while (0)
#define HD_PERF_MARK(v) LARGE_INTEGER v; QueryPerformanceCounter(&v)
#define HD_PERF_ADD(field, v) do { LARGE_INTEGER t1_; QueryPerformanceCounter(&t1_); \
                                   hd_perf.field += (unsigned long long)(t1_.QuadPart - (v).QuadPart); } while (0)

static unsigned int hd_perf_free_va_mb(void) {
    MEMORYSTATUSEX m;
    m.dwLength = sizeof m;
    return GlobalMemoryStatusEx(&m) ? (unsigned int)(m.ullAvailVirtual >> 20) : 0;
}

static void hd_perf_frame(void) {
    LARGE_INTEGER now;
    unsigned int ms, art_ms, tex_mb = (unsigned int)(hd_reg.tex_bytes >> 20);
    char text[512];
    int len;
    QueryPerformanceCounter(&now);
    if (hd_perf.freq.QuadPart == 0) {
        QueryPerformanceFrequency(&hd_perf.freq);
        hd_perf.last = hd_perf.window = now;
        hd_perf.min_free_va_mb = hd_perf_free_va_mb();
        hd_perf.art_ticks = 0;
        return;
    }
    ms = (unsigned int)((now.QuadPart - hd_perf.last.QuadPart) * 1000 / hd_perf.freq.QuadPart);
    art_ms = (unsigned int)(hd_perf.art_ticks * 1000 / (unsigned long long)hd_perf.freq.QuadPart);
    hd_perf.last = now;
    hd_perf.art_ticks = 0;
    ++hd_perf.frames;
    if (ms > 33) ++hd_perf.over33;
    if (ms > 50) ++hd_perf.over50;
    if (ms > 100) ++hd_perf.over100;
    if (ms > 50 || art_ms > 20) {
        unsigned long long f = (unsigned long long)hd_perf.freq.QuadPart;
        HD_NOTE("freeze %u ms before frame %u: %u ms of it loading HD art (texture creates %u ms, row copies %u ms, "
                "evictions %u ms, loads started %u ms, plans %u ms, registry %u ms, frees %u ms, queue %u ms); %u MB of textures", ms, hd_reg.frame, art_ms,
                (unsigned int)(hd_perf.create_ticks * 1000 / f), (unsigned int)(hd_perf.copy_ticks * 1000 / f),
                (unsigned int)(hd_perf.evict_ticks * 1000 / f), (unsigned int)(hd_perf.start_ticks * 1000 / f),
                (unsigned int)(hd_perf.plan_ticks * 1000 / f), (unsigned int)(hd_perf.reg_ticks * 1000 / f),
                (unsigned int)(hd_perf.free_ticks * 1000 / f), (unsigned int)(hd_perf.wanted_ticks * 1000 / f), tex_mb);
    }
    hd_perf.create_ticks = hd_perf.copy_ticks = hd_perf.evict_ticks = hd_perf.start_ticks = hd_perf.plan_ticks =
        hd_perf.reg_ticks = hd_perf.free_ticks = hd_perf.wanted_ticks = 0;
    if (ms > hd_perf.worst_ms) {
        hd_perf.worst_ms = ms;
        hd_perf.worst_art_ms = art_ms;
        hd_perf.worst_frame = hd_reg.frame;
    }
    if (tex_mb > hd_perf.max_tex_mb) hd_perf.max_tex_mb = tex_mb;
    {   /* the frame's working set: the textures its commands use (the most recently used, first in the list) */
        const hd_surf *u;
        unsigned long long set = 0, art = 0;
        for (u = hd_reg.lru_head; u != NULL && u->used_frame == hd_reg.frame; u = u->lru_next) {
            set += u->tex_bytes;
            if (u->kind == HD_KIND_STATIC && u->tex_k > 1) art += u->tex_bytes;
        }
        if ((unsigned int)(set >> 20) > hd_perf.max_set_mb) {
            hd_perf.max_set_mb = (unsigned int)(set >> 20);
            hd_perf.max_set_art_mb = (unsigned int)(art >> 20);
            hd_perf.max_set_frame = hd_reg.frame;
        }
    }
    if ((now.QuadPart - hd_perf.window.QuadPart) / hd_perf.freq.QuadPart >= 10) {
        unsigned int va = hd_perf_free_va_mb();
        hd_perf.window = now;
        if (va < hd_perf.min_free_va_mb) hd_perf.min_free_va_mb = va;
        len = wsprintfA(text, "perf: %u frames, over 33 ms %u, over 50 ms %u, over 100 ms %u; worst %u ms (frame %u, %u ms "
                              "loading HD art); textures %u MB now, %u MB most; one frame's largest set %u MB (%u MB "
                              "HD art, frame %u); free address space %u MB now, %u MB least\r\n",
                        hd_perf.frames, hd_perf.over33, hd_perf.over50, hd_perf.over100, hd_perf.worst_ms,
                        hd_perf.worst_frame, hd_perf.worst_art_ms, tex_mb, hd_perf.max_tex_mb, hd_perf.max_set_mb,
                        hd_perf.max_set_art_mb, hd_perf.max_set_frame, va, hd_perf.min_free_va_mb);
        hd_dbg_write(text, len, 0);
    }
}
