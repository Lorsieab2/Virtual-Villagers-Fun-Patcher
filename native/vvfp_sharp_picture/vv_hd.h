/* vv_hd.h -- HD Art, PROTOTYPE (LDW Ultimate HD Remaster, approach 2; A New Home only; OFF unless "HD=1").

   Included by vvfp_sharp_picture.c after the kit, so it shares the kit's Direct3D 9Ex device (sp_dev), its frame
   texture (sp_frame) and its present: one device, one present.  VV-only code, meant to be replaced by the picture
   kit v8 renderer (FP's kit-v8-proposal.md; VV's needs in kit-proposal-approach2-vv.md).

   WHAT IT DOES, each frame the game presents:
     1. RECORD.  In-memory entry detours on A New Home's screen primitives (the exe on disk is never changed) note
        every draw while the game makes its frame, then call the game's own code, so the game's 800x600 frame stays
        exactly the stock one: the loader 0x40A530 (which surface is which file), the plain blit 0x403D00, the
        alpha/scale blitter 0x403D70 and the fill 0x403240.  Each site's first bytes are checked first; any
        mismatch and nothing is hooked (all or none).
     2. REPLAY.  The draws are replayed on the GPU into an HD canvas 4x the frame (3200x2400): from 4x art
        ("Upscaled Art\<name>.png" in the patcher's folder, made ahead of time) where it exists, else from the
        game's own 1x art.  The canvas's alpha keeps how much of each pixel came from 4x art.
     3. CHECK.  Per game pixel, the 4x4 block average of the canvas must match the game's real pixel within a
        tolerance, else that pixel is not HD (text, tinted buttons, anything drawn another way).
     4. COMPOSE.  The kit has already drawn the filter's picture (AI 4K at its Strength, or Pixel-Sharp) into the
        back buffer; the canvas is drawn over it, fitted, weighted by the check (bilinear: no seams) times HD Mix.
   Any failure: HD stops for the session, the filter goes on.  Settings: "Sharp Picture.ini" [Sharp Picture]
   HD=0|1 (0 by default), HDMix=0..100 (100). */

#define HD_RECORDS 16384
#define HD_SURFACES 4096           /* open-addressed table of the game's surfaces (power of two) */
#define HD_VRAM_BUDGET (256u << 20)  /* 4x art in video memory at most; least recently used evicted */
#define HD_TOLERANCE (24.0f / 255.0f)
#define HD_K 4                     /* the art: 4x */

typedef struct {
    void *surface;                 /* NULL: a fill */
    int dx, dy, x1, y1, x2, y2;    /* fill: x1..y2 the rectangle */
    float alpha, scale;
    float r, g, b;                 /* fill colour */
    int clip[4];                   /* x1, y1, x2, y2 */
} hd_record;

typedef struct {
    void *surface;                 /* key; (void *)1 = a deleted slot */
    char name[64];                 /* the loader's file name, without folder or extension; "" unknown */
    IDirect3DTexture9 *tex1, *tex4;
    int w, h;
    int tried4;                    /* the 4x file was looked for */
    unsigned int used;             /* the frame it was last drawn */
    unsigned int bytes4;
} hd_surface;

typedef struct {
    float x, y, z, rhw;
    DWORD color;
    float u, v;
} hd_vertex;
#define HD_FVF (D3DFVF_XYZRHW | D3DFVF_DIFFUSE | D3DFVF_TEX1)

static int hd_wanted;              /* HD=1 */
static int hd_mix = 100;
static int hd_failed;
static int hd_hooked;
static hd_record hd_rec[2][HD_RECORDS];
static int hd_count[2];
static int hd_cur;                 /* the list the game is filling */
static int hd_overflow;
static hd_surface hd_surf[HD_SURFACES];
static unsigned int hd_frame_no;
static unsigned int hd_vram4;
static IDirect3DDevice9Ex *hd_dev; /* the device our resources belong to */
static IDirect3DTexture9 *hd_canvas, *hd_mask;
static IDirect3DPixelShader9 *hd_ps_check, *hd_ps_compose;
static int hd_k = 4, hd_canvas_k;  /* the canvas: hd_k x the frame, from the picture's size on screen (2..4) */
static int hd_canvas_ok;           /* the canvas and check hold the last replayed frame */
static unsigned char *hd_last_frame;
static int hd_last_count = -1;
static int hd_allow_skip = 1;     /* the unchanged-frame skip (a test build can turn it off to measure it) */
static unsigned int hd_skipped;    /* frames the skip saved */
static wchar_t hd_art_dir[VVFP_PATCHER_FILES_PATH_CAP];

/* ---- surfaces ------------------------------------------------------------------------------------------------------ */

static hd_surface *hd_find(void *surface, int add) {
    unsigned int i = ((unsigned int)(UINT_PTR)surface >> 4) * 2654435761u, n;
    hd_surface *tomb = NULL;
    for (n = 0; n < HD_SURFACES; ++n, ++i) {
        hd_surface *s = &hd_surf[i & (HD_SURFACES - 1)];
        if (s->surface == surface) return s;
        if (s->surface == (void *)1) {
            if (tomb == NULL) tomb = s;
            continue;
        }
        if (s->surface == NULL) {
            if (!add) return NULL;
            if (tomb != NULL) s = tomb;
            memset(s, 0, sizeof *s);
            s->surface = surface;
            return s;
        }
    }
    if (add && tomb != NULL) {
        memset(tomb, 0, sizeof *tomb);
        tomb->surface = surface;
        return tomb;
    }
    return NULL;
}

static void hd_drop_textures(hd_surface *s) {
    SP_RELEASE(s->tex1);
    if (s->tex4 != NULL) {
        SP_RELEASE(s->tex4);
        hd_vram4 -= s->bytes4;
        s->bytes4 = 0;
    }
    s->tried4 = 0;
}

static void hd_release_all(void) {
    int i;
    for (i = 0; i < HD_SURFACES; ++i) {
        if (hd_surf[i].surface != NULL && hd_surf[i].surface != (void *)1) hd_drop_textures(&hd_surf[i]);
    }
    SP_RELEASE(hd_canvas);
    SP_RELEASE(hd_mask);
    SP_RELEASE(hd_ps_check);
    SP_RELEASE(hd_ps_compose);
    hd_dev = NULL;
    hd_canvas_ok = 0;
    hd_last_count = -1;
}

static void hd_fail(void) {
    hd_failed = 1;
    hd_release_all();
}

/* ---- 4x art (WIC, loaded only when HD is on) ---------------------------------------------------------------------- */

typedef HRESULT(WINAPI *hd_co_init_fn)(LPVOID, DWORD);
typedef HRESULT(WINAPI *hd_co_create_fn)(REFCLSID, LPUNKNOWN, DWORD, REFIID, LPVOID *);
static const GUID HD_CLSID_WIC = {0xcacaf262, 0x9370, 0x4615, {0xa1, 0x3b, 0x9f, 0x55, 0x39, 0xda, 0x4c, 0x0a}};
static const GUID HD_IID_WIC = {0xec5ec8a9, 0xc395, 0x4314, {0x9c, 0x77, 0x54, 0xd7, 0xa9, 0x35, 0xff, 0x70}};
static const GUID HD_BGRA = {0x6fddc324, 0x4e03, 0x4bfe, {0xb1, 0x85, 0x3d, 0x77, 0x76, 0x8d, 0xc9, 0x0f}};
static IWICImagingFactory *hd_wic;
static int hd_wic_tried;

static IWICImagingFactory *hd_factory(void) {
    HMODULE ole;
    hd_co_init_fn co_init;
    hd_co_create_fn co_create;
    if (hd_wic != NULL || hd_wic_tried) return hd_wic;
    hd_wic_tried = 1;
    ole = LoadLibraryExW(L"ole32.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (ole == NULL) return NULL;
    co_init = (hd_co_init_fn)GetProcAddress(ole, "CoInitializeEx");
    co_create = (hd_co_create_fn)GetProcAddress(ole, "CoCreateInstance");
    if (co_init == NULL || co_create == NULL) return NULL;
    co_init(NULL, COINIT_APARTMENTTHREADED);   /* S_FALSE / RPC_E_CHANGED_MODE: already set up, fine */
    if (FAILED(co_create(&HD_CLSID_WIC, NULL, CLSCTX_INPROC_SERVER, &HD_IID_WIC, (void **)&hd_wic))) hd_wic = NULL;
    return hd_wic;
}

/* Art goes up through a system-memory copy into an ordinary (not dynamic) texture: the driver may lay that out for
   faster sampling, and it can have a mip chain. */
static IDirect3DTexture9 *hd_staging(int w, int h, D3DLOCKED_RECT *locked) {
    IDirect3DTexture9 *sys = NULL;
    if (FAILED(IDirect3DDevice9_CreateTexture((IDirect3DDevice9 *)sp_dev, w, h, 1, 0, D3DFMT_A8R8G8B8,
                                              D3DPOOL_SYSTEMMEM, &sys, NULL))) {
        return NULL;
    }
    if (FAILED(IDirect3DTexture9_LockRect(sys, 0, locked, NULL, 0))) {
        SP_RELEASE(sys);
        return NULL;
    }
    return sys;
}

/* mips: the 4x art gets a mip chain the GPU makes itself (AUTOGENMIPMAP), for a canvas under 4x. */
static int hd_autogen;
static IDirect3DTexture9 *hd_to_gpu(IDirect3DTexture9 *sys, int w, int h, int mips) {
    IDirect3DTexture9 *tex = NULL;
    mips = mips && hd_autogen;
    if (FAILED(IDirect3DDevice9_CreateTexture((IDirect3DDevice9 *)sp_dev, w, h, mips ? 0 : 1,
                                              mips ? D3DUSAGE_AUTOGENMIPMAP : 0, D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT,
                                              &tex, NULL)) ||
        FAILED(IDirect3DDevice9_UpdateTexture((IDirect3DDevice9 *)sp_dev, (IDirect3DBaseTexture9 *)sys,
                                              (IDirect3DBaseTexture9 *)tex))) {
        SP_RELEASE(tex);
    }
    SP_RELEASE(sys);
    return tex;
}

/* The 4x art of `s` (exactly 4w x 4h), or NULL. */
static IDirect3DTexture9 *hd_load4(hd_surface *s) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    IWICImagingFactory *f;
    IWICBitmapDecoder *dec = NULL;
    IWICBitmapFrameDecode *frame = NULL;
    IWICFormatConverter *conv = NULL;
    IDirect3DTexture9 *tex = NULL;
    D3DLOCKED_RECT locked;
    UINT w = 0, h = 0;
    int ok = 0, n, m;
    if (s->name[0] == 0 || hd_art_dir[0] == 0) return NULL;
    n = lstrlenW(hd_art_dir);
    if (n + 70 >= VVFP_PATCHER_FILES_PATH_CAP) return NULL;
    lstrcpyW(path, hd_art_dir);
    path[n++] = L'\\';
    m = MultiByteToWideChar(CP_ACP, 0, s->name, -1, path + n, 66);
    if (m <= 0) return NULL;
    lstrcpyW(path + n + m - 1, L".png");
    if (GetFileAttributesW(path) == INVALID_FILE_ATTRIBUTES || (f = hd_factory()) == NULL) return NULL;
    if (SUCCEEDED(f->lpVtbl->CreateDecoderFromFilename(f, path, NULL, GENERIC_READ, WICDecodeMetadataCacheOnDemand,
                                                       &dec)) &&
        SUCCEEDED(dec->lpVtbl->GetFrame(dec, 0, &frame)) &&
        SUCCEEDED(frame->lpVtbl->GetSize(frame, &w, &h)) && (int)w == HD_K * s->w && (int)h == HD_K * s->h &&
        SUCCEEDED(f->lpVtbl->CreateFormatConverter(f, &conv)) &&
        SUCCEEDED(conv->lpVtbl->Initialize(conv, (IWICBitmapSource *)frame, &HD_BGRA, WICBitmapDitherTypeNone, NULL,
                                           0.0, WICBitmapPaletteTypeCustom)) &&
        (tex = hd_staging((int)w, (int)h, &locked)) != NULL) {
        ok = SUCCEEDED(conv->lpVtbl->CopyPixels(conv, NULL, (UINT)locked.Pitch, (UINT)locked.Pitch * h,
                                                (BYTE *)locked.pBits));
        IDirect3DTexture9_UnlockRect(tex, 0);
    }
    sp_release(conv);
    sp_release(frame);
    sp_release(dec);
    if (!ok) {
        SP_RELEASE(tex);
        return NULL;
    }
    if ((tex = hd_to_gpu(tex, (int)w, (int)h, 1)) == NULL) return NULL;
    s->bytes4 = w * h * 4;
    return tex;
}

/* Least recently drawn 4x art goes until `need` more bytes fit the budget; 0 when it cannot. */
static int hd_make_room(unsigned int need) {
    while (hd_vram4 + need > HD_VRAM_BUDGET) {
        hd_surface *oldest = NULL;
        int i;
        for (i = 0; i < HD_SURFACES; ++i) {
            hd_surface *s = &hd_surf[i];
            if (s->surface != NULL && s->surface != (void *)1 && s->tex4 != NULL && s->used != hd_frame_no &&
                (oldest == NULL || s->used < oldest->used)) {
                oldest = s;
            }
        }
        if (oldest == NULL) return 0;
        SP_RELEASE(oldest->tex4);
        hd_vram4 -= oldest->bytes4;
        oldest->bytes4 = 0;
        oldest->tried4 = 0;
    }
    return 1;
}

/* The game's own 1x surface as a texture (SDL 2.0.3 SDL_Surface: w +8, h +0xC, pitch +0x10, pixels +0x14). */
static IDirect3DTexture9 *hd_load1(hd_surface *s) {
    const unsigned char *surf = (const unsigned char *)s->surface;
    const unsigned char *pixels = *(const unsigned char *const *)(surf + 0x14);
    int pitch = *(const int *)(surf + 0x10), y;
    IDirect3DTexture9 *tex = NULL;
    D3DLOCKED_RECT locked;
    if (pixels == NULL || s->w <= 0 || s->h <= 0 || (tex = hd_staging(s->w, s->h, &locked)) == NULL) return NULL;
    for (y = 0; y < s->h; ++y) {
        memcpy((unsigned char *)locked.pBits + (size_t)y * locked.Pitch, pixels + (size_t)y * pitch, (size_t)s->w * 4);
    }
    IDirect3DTexture9_UnlockRect(tex, 0);
    return hd_to_gpu(tex, s->w, s->h, 0);
}

/* ---- the game's primitives (A New Home) --------------------------------------------------------------------------- */

typedef int(__fastcall *hd_load_fn)(void *, void *, const char *);
typedef int(__fastcall *hd_plain_fn)(void *, void *, void *, int, int, int, int, int, int);
typedef int(__fastcall *hd_blit_fn)(void *, void *, void *, int, int, int, int, int, int, float, float, int);
typedef int(__fastcall *hd_fill_fn)(void *, void *, int *, float, float, float, float);
typedef void(__cdecl *hd_free_fn)(void *);
typedef BOOL(WINAPI *hd_special_fn)(HWND, LPSTR, int, BOOL);
static hd_load_fn hd_load_orig;
static hd_plain_fn hd_plain_orig;
static hd_blit_fn hd_blit_orig;
static hd_fill_fn hd_fill_orig;
static hd_free_fn hd_free_orig;

/* The clip a draw lands in: the engine's (window +0x60..+0x6C) within the screen surface's own (+0x24). */
static void hd_clip(void *window, int clip[4]) {
    const unsigned char *w = (const unsigned char *)window;
    const int *engine = (const int *)(w + 0x60);
    const int *sdl = (const int *)(*(const unsigned char *const *)(w + 0x30) + 0x24);
    clip[0] = max(engine[0], sdl[0]);
    clip[1] = max(engine[1], sdl[1]);
    clip[2] = min(engine[2], sdl[0] + sdl[2]);
    clip[3] = min(engine[3], sdl[1] + sdl[3]);
}

static hd_record *hd_next(void) {
    if (hd_count[hd_cur] >= HD_RECORDS) {
        hd_overflow = 1;
        return NULL;
    }
    return &hd_rec[hd_cur][hd_count[hd_cur]++];
}

static void hd_note_blit(void *window, void *surface, int dx, int dy, int x1, int y1, int x2, int y2, float alpha,
                         float scale) {
    hd_record *r;
    if (surface == NULL || (r = hd_next()) == NULL) return;
    r->surface = surface;
    r->dx = dx;
    r->dy = dy;
    r->x1 = x1;
    r->y1 = y1;
    r->x2 = x2;
    r->y2 = y2;
    r->alpha = alpha;
    r->scale = scale;
    r->r = r->g = r->b = 0.0f;
    hd_clip(window, r->clip);
}

static int __fastcall hd_load(void *image, void *edx, const char *name) {
    int result = hd_load_orig(image, edx, name);
    __try {
        void *surface = *(void **)image;
        hd_surface *s;
        if (surface != NULL && name != NULL && (s = hd_find(surface, 1)) != NULL) {
            const char *base = name, *p;
            size_t n;
            for (p = name; *p; ++p) {
                if (*p == '/' || *p == '\\') base = p + 1;
            }
            for (n = 0; base[n] && base[n] != '.' && n < sizeof s->name - 1; ++n) s->name[n] = base[n];
            s->name[n] = 0;
            s->w = *(const int *)((const unsigned char *)surface + 8);
            s->h = *(const int *)((const unsigned char *)surface + 0xC);
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return result;
}

static int __fastcall hd_plain(void *window, void *edx, void *surface, int dx, int dy, int x1, int y1, int x2,
                               int y2) {
    __try {
        hd_note_blit(window, surface, dx, dy, x1, y1, x2, y2, 1.0f, 1.0f);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return hd_plain_orig(window, edx, surface, dx, dy, x1, y1, x2, y2);
}

static int __fastcall hd_blit(void *window, void *edx, void *surface, int dx, int dy, int x1, int y1, int x2, int y2,
                              float alpha, float scale, int centered) {
    __try {
        hd_note_blit(window, surface, dx, dy, x1, y1, x2, y2, alpha, scale);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return hd_blit_orig(window, edx, surface, dx, dy, x1, y1, x2, y2, alpha, scale, centered);
}

static int __fastcall hd_fill(void *window, void *edx, int *rect, float r, float g, float b, float a) {
    __try {
        hd_record *rec;
        if (rect != NULL && (rec = hd_next()) != NULL) {
            rec->surface = NULL;
            rec->x1 = rect[0];
            rec->y1 = rect[1];
            rec->x2 = rect[2];
            rec->y2 = rect[3];
            rec->alpha = a;
            rec->scale = 1.0f;
            rec->r = r;
            rec->g = g;
            rec->b = b;
            hd_clip(window, rec->clip);
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return hd_fill_orig(window, edx, rect, r, g, b, a);
}

static void __cdecl hd_free(void *surface) {
    hd_surface *s = surface != NULL ? hd_find(surface, 0) : NULL;
    if (s != NULL) {
        hd_drop_textures(s);
        s->surface = (void *)1;
    }
    hd_free_orig(surface);
}

/* One entry detour: `len` whole instructions copied to a trampoline that jumps back; the entry jumps to `stub`. */
typedef struct {
    unsigned int at;
    unsigned char len;
    unsigned char bytes[10];
    void *stub;
    void **orig;
} hd_site;

static int hd_detour(const hd_site *site, unsigned char *tramp) {
    unsigned char *at = (unsigned char *)(UINT_PTR)site->at;
    DWORD old;
    memcpy(tramp, at, site->len);
    tramp[site->len] = 0xE9;
    *(int *)(tramp + site->len + 1) = (int)((at + site->len) - (tramp + site->len + 5));
    *site->orig = tramp;
    if (!VirtualProtect(at, site->len, PAGE_EXECUTE_READWRITE, &old)) return 0;
    at[0] = 0xE9;
    *(int *)(at + 1) = (int)((unsigned char *)site->stub - (at + 5));
    memset(at + 5, 0x90, site->len - 5);
    VirtualProtect(at, site->len, old, &old);
    FlushInstructionCache(GetCurrentProcess(), at, site->len);
    return 1;
}

/* All or none: A New Home's four sites, each checked byte for byte first. */
static int hd_hook_vv1(void) {
    static const hd_site SITES[4] = {
        {0x40A530, 6, {0x81, 0xEC, 0x38, 0x01, 0x00, 0x00}, (void *)hd_load, (void **)&hd_load_orig},
        {0x403D00, 7, {0x83, 0xEC, 0x20, 0x8B, 0x44, 0x24, 0x38}, (void *)hd_plain, (void **)&hd_plain_orig},
        {0x403D70, 10, {0x83, 0xEC, 0x60, 0xD9, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00}, (void *)hd_blit,
         (void **)&hd_blit_orig},
        {0x403240, 5, {0x83, 0xEC, 0x14, 0x53, 0x56}, (void *)hd_fill, (void **)&hd_fill_orig},
    };
    unsigned char *tramps;
    int i;
    for (i = 0; i < 4; ++i) {
        if (memcmp((const void *)(UINT_PTR)SITES[i].at, SITES[i].bytes, SITES[i].len) != 0) return 0;
    }
    tramps = (unsigned char *)VirtualAlloc(NULL, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (tramps == NULL) return 0;
    for (i = 0; i < 4; ++i) {
        if (!hd_detour(&SITES[i], tramps + i * 32)) return 0;
    }
    return 1;
}

/* Called from VvfpStartup when HD=1 (A New Home only in this prototype). */
static void hd_start(int game, HMODULE module) {
    void **free_slot;
    if (!hd_wanted || game != 1) return;
    if (vvfp_patcher_file_path_w(hd_art_dir, VVFP_PATCHER_FILES_PATH_CAP, "Upscaled Art") == 0) hd_art_dir[0] = 0;
    free_slot = sp_import(module, "SDL_FreeSurface");
    if (free_slot == NULL) return;
    if (!hd_hook_vv1()) return;
    hd_free_orig = (hd_free_fn)*free_slot;
    sp_set(free_slot, (void *)hd_free);
    hd_hooked = 1;
}

/* ---- the GPU ------------------------------------------------------------------------------------------------------- */

static int hd_resources(void) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)sp_dev;
    D3DCAPS9 caps;
    if (hd_dev == sp_dev && hd_canvas != NULL && hd_canvas_k == hd_k) return 1;
    hd_release_all();
    if (FAILED(IDirect3DDevice9_GetDeviceCaps(dev, &caps)) || caps.MaxTextureWidth < (DWORD)(hd_k * g_frame_w) ||
        caps.MaxTextureHeight < (DWORD)(hd_k * g_frame_h) || caps.PixelShaderVersion < D3DPS_VERSION(2, 0) ||
        !(caps.PrimitiveMiscCaps & D3DPMISCCAPS_SEPARATEALPHABLEND) || !(caps.SrcBlendCaps & D3DPBLENDCAPS_BLENDFACTOR) ||
        !(caps.RasterCaps & D3DPRASTERCAPS_SCISSORTEST)) {
        return 0;
    }
    hd_autogen = (caps.Caps2 & D3DCAPS2_CANAUTOGENMIPMAP) != 0;
    if (!sp_target(hd_k * g_frame_w, hd_k * g_frame_h, D3DFMT_A8R8G8B8, &hd_canvas) ||
        !sp_target(g_frame_w, g_frame_h, D3DFMT_A8R8G8B8, &hd_mask) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_hd_check, &hd_ps_check)) ||
        FAILED(IDirect3DDevice9_CreatePixelShader(dev, (const DWORD *)g_sp_hd_compose, &hd_ps_compose))) {
        hd_release_all();
        return 0;
    }
    hd_dev = sp_dev;
    hd_canvas_k = hd_k;
    return 1;
}

static void hd_quad(float x, float y, float w, float h, float u0, float v0, float u1, float v1, DWORD color) {
    hd_vertex q[4];
    int i;
    for (i = 0; i < 4; ++i) {
        q[i].x = (i & 1 ? x + w : x) - 0.5f;
        q[i].y = (i & 2 ? y + h : y) - 0.5f;
        q[i].z = 0.0f;
        q[i].rhw = 1.0f;
        q[i].color = color;
        q[i].u = i & 1 ? u1 : u0;
        q[i].v = i & 2 ? v1 : v0;
    }
    IDirect3DDevice9_DrawPrimitiveUP((IDirect3DDevice9 *)sp_dev, D3DPT_TRIANGLESTRIP, 2, q, sizeof q[0]);
}

static void hd_sampler_mip(int stage, DWORD filter, DWORD mip) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)sp_dev;
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_MINFILTER, filter);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_MAGFILTER, filter);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_MIPFILTER, mip);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP);
    IDirect3DDevice9_SetSamplerState(dev, stage, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);
}

static void hd_sampler(int stage, DWORD filter) {
    hd_sampler_mip(stage, filter, D3DTEXF_NONE);
}

static int hd_clamp255(float v) {
    int i = (int)(v * 255.0f + 0.5f);
    return i < 0 ? 0 : (i > 255 ? 255 : i);
}

/* Replays the frame's draws into the canvas (4x art where there is some, else the game's 1x art). */
static int hd_replay(const hd_record *recs, int count) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)sp_dev;
    IDirect3DSurface9 *target = NULL;
    int i;
    if (FAILED(IDirect3DTexture9_GetSurfaceLevel(hd_canvas, 0, &target))) return 0;
    IDirect3DDevice9_SetRenderTarget(dev, 0, target);
    IDirect3DSurface9_Release(target);
    IDirect3DDevice9_Clear(dev, 0, NULL, D3DCLEAR_TARGET, 0, 1.0f, 0);
    IDirect3DDevice9_SetVertexShader(dev, NULL);
    IDirect3DDevice9_SetPixelShader(dev, NULL);
    IDirect3DDevice9_SetFVF(dev, HD_FVF);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_LIGHTING, FALSE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, TRUE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SEPARATEALPHABLENDENABLE, TRUE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SRCBLENDALPHA, D3DBLEND_BLENDFACTOR);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_DESTBLENDALPHA, D3DBLEND_INVSRCALPHA);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SCISSORTESTENABLE, TRUE);
    IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_COLORARG1, D3DTA_TEXTURE);
    IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_COLORARG2, D3DTA_DIFFUSE);
    IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_ALPHAARG1, D3DTA_TEXTURE);
    IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_ALPHAARG2, D3DTA_DIFFUSE);
    IDirect3DDevice9_SetTextureStageState(dev, 1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    IDirect3DDevice9_SetTextureStageState(dev, 1, D3DTSS_ALPHAOP, D3DTOP_DISABLE);
    for (i = 0; i < count; ++i) {
        const hd_record *r = &recs[i];
        RECT clip;
        float x, y, w, h;
        clip.left = hd_k * max(r->clip[0], 0);
        clip.top = hd_k * max(r->clip[1], 0);
        clip.right = hd_k * min(r->clip[2], g_frame_w);
        clip.bottom = hd_k * min(r->clip[3], g_frame_h);
        if (clip.right <= clip.left || clip.bottom <= clip.top) continue;
        IDirect3DDevice9_SetScissorRect(dev, &clip);
        if (r->surface == NULL) {   /* a fill: exact, and it keeps whatever HD share lies under it */
            DWORD color = D3DCOLOR_ARGB(hd_clamp255(r->alpha), hd_clamp255(r->r), hd_clamp255(r->g), hd_clamp255(r->b));
            IDirect3DDevice9_SetTexture(dev, 0, NULL);
            IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_COLOROP, D3DTOP_SELECTARG2);
            IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_ALPHAOP, D3DTOP_SELECTARG2);
            IDirect3DDevice9_SetRenderState(dev, D3DRS_BLENDFACTOR, 0xFFFFFFFF);
            hd_quad((float)(hd_k * r->x1), (float)(hd_k * r->y1), (float)(hd_k * (r->x2 - r->x1)),
                    (float)(hd_k * (r->y2 - r->y1)), 0, 0, 1, 1, color);
        } else {
            hd_surface *s = hd_find(r->surface, 1);
            IDirect3DTexture9 *tex;
            int hd;
            float sw, sh, inset;
            if (s == NULL) continue;
            if (s->w <= 0) {   /* not from the loader (a font's coloured copy, ...): its size from the surface */
                s->w = *(const int *)((const unsigned char *)s->surface + 8);
                s->h = *(const int *)((const unsigned char *)s->surface + 0xC);
            }
            s->used = hd_frame_no;
            if (s->tex4 == NULL && !s->tried4) {
                s->tried4 = 1;
                if (hd_make_room((unsigned int)(HD_K * s->w) * (unsigned int)(HD_K * s->h) * 4u)) {
                    s->tex4 = hd_load4(s);
                    if (s->tex4 != NULL) hd_vram4 += s->bytes4;
                }
            }
            if (s->tex4 == NULL && s->tex1 == NULL) s->tex1 = hd_load1(s);
            hd = s->tex4 != NULL;
            tex = hd ? s->tex4 : s->tex1;
            if (tex == NULL) continue;
            IDirect3DDevice9_SetTexture(dev, 0, (IDirect3DBaseTexture9 *)tex);
            IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_COLOROP, D3DTOP_MODULATE);
            IDirect3DDevice9_SetTextureStageState(dev, 0, D3DTSS_ALPHAOP, D3DTOP_MODULATE);
            IDirect3DDevice9_SetRenderState(dev, D3DRS_BLENDFACTOR, hd ? 0xFFFFFFFF : 0);
            if (hd) {
                hd_sampler_mip(0, D3DTEXF_LINEAR, hd_k < HD_K ? D3DTEXF_LINEAR : D3DTEXF_NONE);
            } else {
                hd_sampler(0, D3DTEXF_POINT);
            }
            w = (float)(r->x2 - r->x1);
            h = (float)(r->y2 - r->y1);
            if (r->scale != 1.0f) {
                w = (float)(int)(w * r->scale);
                h = (float)(int)(h * r->scale);
            }
            x = (float)(hd_k * r->dx);
            y = (float)(hd_k * r->dy);
            sw = (float)s->w;
            sh = (float)s->h;
            inset = hd ? 0.5f / HD_K : 0.0f;   /* 4x art: half a 4x texel inside the cell, so no neighbour bleeds */
            hd_quad(x, y, hd_k * w, hd_k * h, (r->x1 + inset) / sw, (r->y1 + inset) / sh, (r->x2 - inset) / sw,
                    (r->y2 - inset) / sh, D3DCOLOR_ARGB(hd_clamp255(r->alpha), 255, 255, 255));
        }
    }
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SCISSORTESTENABLE, FALSE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SEPARATEALPHABLENDENABLE, FALSE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, FALSE);
    IDirect3DDevice9_SetTexture(dev, 0, NULL);
    return 1;
}

/* Draws HD over the filter's picture already in the back buffer (cw x ch).  0: HD failed (the filter goes on). */
static int hd_draw(int cw, int ch) {
    IDirect3DDevice9 *dev = (IDirect3DDevice9 *)sp_dev;
    IDirect3DSurface9 *target = NULL, *back = NULL;
    const hd_record *recs = hd_rec[hd_cur];
    int count = hd_count[hd_cur], same, fx, fy, fw, fh;
    float c[4];
    ++hd_frame_no;
    sp_fit(cw, ch, &fx, &fy, &fw, &fh);
    /* the canvas only as big as the picture on screen needs (a 1992-wide picture: 3x; 4K: 4x) */
    hd_k = (fw + g_frame_w - 1) / g_frame_w;
    if ((fh + g_frame_h - 1) / g_frame_h > hd_k) hd_k = (fh + g_frame_h - 1) / g_frame_h;
    hd_k = hd_k < 2 ? 2 : (hd_k > HD_K ? HD_K : hd_k);
    if (!hd_resources()) return 0;
    /* an unchanged frame (same draws, same picture): the canvas and check are kept */
    same = hd_allow_skip && hd_canvas_ok && !hd_overflow && hd_last_frame != NULL && count == hd_last_count &&
           memcmp(hd_rec[hd_cur ^ 1], recs, (size_t)count * sizeof *recs) == 0 &&
           memcmp(hd_last_frame, g_picture, (size_t)g_frame_w * g_frame_h * 4) == 0;
    if (same) ++hd_skipped;
    IDirect3DDevice9_BeginScene(dev);
    if (!same) {
        if (!hd_replay(recs, count)) {
            IDirect3DDevice9_EndScene(dev);
            return 0;
        }
        /* the check */
        if (FAILED(IDirect3DTexture9_GetSurfaceLevel(hd_mask, 0, &target))) {
            IDirect3DDevice9_EndScene(dev);
            return 0;
        }
        IDirect3DDevice9_SetRenderTarget(dev, 0, target);
        IDirect3DSurface9_Release(target);
        IDirect3DDevice9_SetPixelShader(dev, hd_ps_check);
        IDirect3DDevice9_SetTexture(dev, 0, (IDirect3DBaseTexture9 *)hd_canvas);
        IDirect3DDevice9_SetTexture(dev, 1, (IDirect3DBaseTexture9 *)sp_frame);
        hd_sampler(0, D3DTEXF_LINEAR);
        hd_sampler(1, D3DTEXF_POINT);
        c[0] = 0.25f / g_frame_w;   /* four taps a quarter game pixel out: the k x k block's average */
        c[1] = 0.25f / g_frame_h;
        c[2] = HD_TOLERANCE;
        c[3] = 0.0f;
        IDirect3DDevice9_SetPixelShaderConstantF(dev, 0, c, 1);
        hd_quad(0, 0, (float)g_frame_w, (float)g_frame_h, 0, 0, 1, 1, 0xFFFFFFFF);
        hd_canvas_ok = 1;
    }
    /* the compose, over the filter's picture */
    if (FAILED(IDirect3DDevice9_GetBackBuffer(dev, 0, 0, D3DBACKBUFFER_TYPE_MONO, &back))) {
        IDirect3DDevice9_EndScene(dev);
        return 0;
    }
    IDirect3DDevice9_SetRenderTarget(dev, 0, back);
    IDirect3DSurface9_Release(back);
    IDirect3DDevice9_SetVertexShader(dev, NULL);
    IDirect3DDevice9_SetFVF(dev, HD_FVF);
    IDirect3DDevice9_SetPixelShader(dev, hd_ps_compose);
    IDirect3DDevice9_SetTexture(dev, 0, (IDirect3DBaseTexture9 *)hd_canvas);
    IDirect3DDevice9_SetTexture(dev, 1, (IDirect3DBaseTexture9 *)hd_mask);
    hd_sampler(0, D3DTEXF_LINEAR);
    hd_sampler(1, D3DTEXF_LINEAR);
    c[0] = 0.25f / fw;
    c[1] = 0.25f / fh;
    c[2] = (float)hd_mix / 100.0f;
    c[3] = 0.0f;
    IDirect3DDevice9_SetPixelShaderConstantF(dev, 0, c, 1);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, TRUE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    hd_quad((float)fx, (float)fy, (float)fw, (float)fh, 0, 0, 1, 1, 0xFFFFFFFF);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, FALSE);
    IDirect3DDevice9_SetTexture(dev, 0, NULL);
    IDirect3DDevice9_SetTexture(dev, 1, NULL);
    IDirect3DDevice9_SetPixelShader(dev, NULL);
    IDirect3DDevice9_EndScene(dev);
    /* keep this frame for the unchanged-frame test; the other list starts empty */
    if (!same) {
        if (hd_last_frame == NULL) hd_last_frame = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)g_frame_w * g_frame_h * 4);
        if (hd_last_frame != NULL) memcpy(hd_last_frame, g_picture, (size_t)g_frame_w * g_frame_h * 4);
        hd_last_count = count;
    }
    return 1;
}

/* The frame is done (presented or not): the game's next draws go to the other list. */
static void hd_frame_done(void) {
    hd_cur ^= 1;
    hd_count[hd_cur] = 0;
    hd_overflow = 0;
}

static void hd_read_settings(const wchar_t *ini) {
    int mix;
    hd_wanted = GetPrivateProfileIntW(L"Sharp Picture", L"HD", 0, ini) == 1;
    mix = GetPrivateProfileIntW(L"Sharp Picture", L"HDMix", 100, ini);
    hd_mix = mix < 0 ? 0 : (mix > 100 ? 100 : mix);
}
