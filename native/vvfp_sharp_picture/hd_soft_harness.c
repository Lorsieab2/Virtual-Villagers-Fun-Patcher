/* hd_soft_harness.c -- a 1x picture enlarged on the real graphics card, in a hidden window: hd_shaders.hlsl's soft
   draws (ps_soft_*) beside the card's own linear filter, which they replaced; run by tests/test_hd_soft_draws.py.
   Prints "PASS <name>" or "FAIL <name>: why" per check, "ALL PASSED" at the end; exits 1 when anything failed, 2 when
   this PC has no Direct3D 9Ex device to run on. */

#define COBJMACROS
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <d3d9.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hd_vs_draw.h"
#include "hd_ps_tex.h"
#include "hd_ps_tint.h"
#include "hd_ps_sdl.h"
#include "hd_ps_ex.h"
#include "hd_ps_soft_tex.h"
#include "hd_ps_soft_tint.h"
#include "hd_ps_soft_sdl.h"
#include "hd_ps_soft_ex.h"

#define TW 16                /* the sheet: two 8 x 8 cells */
#define TH 8
#define K 4
#define RT (8 * K)

typedef struct {
    float x, y, u, v;
    D3DCOLOR mod, tint;
    float box[4], dk[4];
} vertex;

static IDirect3DDevice9 *dev;
static IDirect3DTexture9 *sheet;
static IDirect3DSurface9 *target, *back;
static DWORD out[RT][RT];
static int failures;

static void check(int ok, const char *name, const char *why) {
    if (ok) {
        printf("PASS %s\n", name);
    } else {
        printf("FAIL %s: %s\n", name, why);
        ++failures;
    }
}

static void fail_setup(const char *what) {
    printf("NO DEVICE: %s\n", what);
    exit(2);
}

static void put_sheet(const DWORD px[TH][TW]) {
    D3DLOCKED_RECT l;
    int y;
    if (FAILED(IDirect3DTexture9_LockRect(sheet, 0, &l, NULL, D3DLOCK_DISCARD))) fail_setup("lock");
    for (y = 0; y < TH; ++y) memcpy((char *)l.pBits + y * l.Pitch, px[y], TW * 4);
    IDirect3DTexture9_UnlockRect(sheet, 0);
}

enum { COPY, ALPHA, ONE };

/* The sheet's cell at (cell * 8, 0) drawn over `under`, K times as large; the picture is read into out. */
static void draw(const DWORD *code, int linear, int blend, int cell, DWORD under) {
    static const unsigned char corner[6] = {0, 1, 2, 2, 1, 3};
    float xf[4] = {2.0f / RT, -2.0f / RT, -1.0f, 1.0f};
    IDirect3DPixelShader9 *ps = NULL;
    D3DLOCKED_RECT l;
    vertex v[6];
    int i, y;
    if (FAILED(IDirect3DDevice9_CreatePixelShader(dev, code, &ps))) fail_setup("pixel shader");
    xf[2] -= 1.0f / RT;       /* Direct3D 9: a pixel's centre is at +0.5 (hd_render.h sets the same) */
    xf[3] += 1.0f / RT;
    IDirect3DDevice9_SetVertexShaderConstantF(dev, 0, xf, 1);
    IDirect3DDevice9_SetPixelShader(dev, ps);
    IDirect3DDevice9_SetTexture(dev, 0, (IDirect3DBaseTexture9 *)sheet);
    IDirect3DDevice9_SetSamplerState(dev, 0, D3DSAMP_MINFILTER, linear ? D3DTEXF_LINEAR : D3DTEXF_POINT);
    IDirect3DDevice9_SetSamplerState(dev, 0, D3DSAMP_MAGFILTER, linear ? D3DTEXF_LINEAR : D3DTEXF_POINT);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ALPHABLENDENABLE, blend != COPY);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_SRCBLEND, blend == ONE ? D3DBLEND_ONE : D3DBLEND_SRCALPHA);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    memset(v, 0, sizeof v);
    for (i = 0; i < 6; ++i) {
        int c = corner[i];
        v[i].x = c & 1 ? (float)RT : 0.0f;
        v[i].y = c & 2 ? (float)RT : 0.0f;
        v[i].u = (float)(cell * 8 + (c & 1 ? 8 : 0)) / TW;
        v[i].v = c & 2 ? 1.0f : 0.0f;
        v[i].mod = 0xFFFFFFFFu;
        v[i].box[0] = (float)(cell * 8);
        v[i].box[2] = v[i].box[3] = 8.0f;
        v[i].dk[0] = (float)TW;
        v[i].dk[1] = (float)TH;
    }
    IDirect3DDevice9_Clear(dev, 0, NULL, D3DCLEAR_TARGET, under, 1.0f, 0);
    IDirect3DDevice9_BeginScene(dev);
    IDirect3DDevice9_DrawPrimitiveUP(dev, D3DPT_TRIANGLELIST, 2, v, sizeof v[0]);
    IDirect3DDevice9_EndScene(dev);
    if (FAILED(IDirect3DDevice9_GetRenderTargetData(dev, target, back)) ||
        FAILED(IDirect3DSurface9_LockRect(back, &l, NULL, D3DLOCK_READONLY))) {
        fail_setup("read back");
    }
    for (y = 0; y < RT; ++y) memcpy(out[y], (char *)l.pBits + y * l.Pitch, RT * 4);
    IDirect3DSurface9_UnlockRect(back);
    IDirect3DPixelShader9_Release(ps);
}

static int channel(DWORD p, int c) { return (int)((p >> (8 * c)) & 0xFF); }

static int darkest(void) {       /* the lowest color channel anywhere */
    int x, y, c, m = 255;
    for (y = 0; y < RT; ++y)
        for (x = 0; x < RT; ++x)
            for (c = 0; c < 3; ++c)
                if (channel(out[y][x], c) < m) m = channel(out[y][x], c);
    return m;
}

int main(void) {
    static const D3DVERTEXELEMENT9 decl[] = {
        {0, 0, D3DDECLTYPE_FLOAT2, 0, D3DDECLUSAGE_POSITION, 0}, {0, 8, D3DDECLTYPE_FLOAT2, 0, D3DDECLUSAGE_TEXCOORD, 0},
        {0, 16, D3DDECLTYPE_D3DCOLOR, 0, D3DDECLUSAGE_COLOR, 0}, {0, 20, D3DDECLTYPE_D3DCOLOR, 0, D3DDECLUSAGE_COLOR, 1},
        {0, 24, D3DDECLTYPE_FLOAT4, 0, D3DDECLUSAGE_TEXCOORD, 1}, {0, 40, D3DDECLTYPE_FLOAT4, 0, D3DDECLUSAGE_TEXCOORD, 2},
        D3DDECL_END()};
    static const struct {
        const char *name;
        const DWORD *hard, *soft;
        int blend;
    } kinds[] = {{"tex", (const DWORD *)g_hd_ps_tex, (const DWORD *)g_hd_ps_soft_tex, ALPHA},
                 {"sdl", (const DWORD *)g_hd_ps_sdl, (const DWORD *)g_hd_ps_soft_sdl, ONE},
                 {"ex", (const DWORD *)g_hd_ps_ex, (const DWORD *)g_hd_ps_soft_ex, ONE},
                 {"tint", (const DWORD *)g_hd_ps_tint, (const DWORD *)g_hd_ps_soft_tint, ONE}};
    IDirect3DVertexDeclaration9 *vd = NULL;
    IDirect3DVertexShader9 *vs = NULL;
    IDirect3DDevice9Ex *ex = NULL;
    IDirect3D9Ex *d3d = NULL;
    D3DPRESENT_PARAMETERS pp;
    DWORD px[TH][TW], kept[RT][RT];
    char why[120], name[60];
    int i, x, y, c, before, after, worst;
    HWND w = CreateWindowExA(0, "STATIC", "", WS_POPUP, 0, 0, 16, 16, NULL, NULL, NULL, NULL);   /* never shown */
    if (w == NULL || FAILED(Direct3DCreate9Ex(D3D_SDK_VERSION, &d3d))) fail_setup("Direct3D 9Ex");
    memset(&pp, 0, sizeof pp);
    pp.Windowed = TRUE;
    pp.SwapEffect = D3DSWAPEFFECT_DISCARD;
    pp.BackBufferFormat = D3DFMT_X8R8G8B8;
    pp.BackBufferWidth = pp.BackBufferHeight = 16;
    pp.hDeviceWindow = w;
    if (FAILED(IDirect3D9Ex_CreateDeviceEx(d3d, D3DADAPTER_DEFAULT, D3DDEVTYPE_HAL, w,
                                           D3DCREATE_HARDWARE_VERTEXPROCESSING, &pp, NULL, &ex))) {
        fail_setup("device");
    }
    dev = (IDirect3DDevice9 *)ex;
    if (FAILED(IDirect3DDevice9_CreateTexture(dev, TW, TH, 1, D3DUSAGE_DYNAMIC, D3DFMT_A8R8G8B8, D3DPOOL_DEFAULT, &sheet,
                                              NULL)) ||
        FAILED(IDirect3DDevice9_CreateRenderTarget(dev, RT, RT, D3DFMT_A8R8G8B8, D3DMULTISAMPLE_NONE, 0, FALSE, &target,
                                                   NULL)) ||
        FAILED(IDirect3DDevice9_CreateOffscreenPlainSurface(dev, RT, RT, D3DFMT_A8R8G8B8, D3DPOOL_SYSTEMMEM, &back,
                                                            NULL)) ||
        FAILED(IDirect3DDevice9_CreateVertexShader(dev, (const DWORD *)g_hd_vs_draw, &vs)) ||
        FAILED(IDirect3DDevice9_CreateVertexDeclaration(dev, decl, &vd))) {
        fail_setup("the shaders and surfaces");
    }
    IDirect3DDevice9_SetRenderTarget(dev, 0, target);
    IDirect3DDevice9_SetVertexShader(dev, vs);
    IDirect3DDevice9_SetVertexDeclaration(dev, vd);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_ZENABLE, D3DZB_FALSE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_CULLMODE, D3DCULL_NONE);
    IDirect3DDevice9_SetRenderState(dev, D3DRS_LIGHTING, FALSE);
    IDirect3DDevice9_SetSamplerState(dev, 0, D3DSAMP_ADDRESSU, D3DTADDRESS_CLAMP);
    IDirect3DDevice9_SetSamplerState(dev, 0, D3DSAMP_ADDRESSV, D3DTADDRESS_CLAMP);

    for (i = 0; i < 4; ++i) {
        /* a white tile beside a black one: nothing of the black one may show */
        for (y = 0; y < TH; ++y)
            for (x = 0; x < TW; ++x) px[y][x] = x < 8 ? 0xFFFFFFFFu : 0xFF000000u;
        put_sheet(px);
        draw(kinds[i].hard, 1, kinds[i].blend, 0, 0xFFFFFFFFu);
        before = darkest();
        draw(kinds[i].soft, 0, kinds[i].blend, 0, 0xFFFFFFFFu);
        after = darkest();
        sprintf(why, "the darkest channel: linear filter %d, soft %d", before, after);
        sprintf(name, "%s_no_line_from_the_next_cell", kinds[i].name);
        check(before < 200 && after >= 250, name, why);

        /* a white icon whose hidden texels are black, over white: no outline */
        for (y = 0; y < TH; ++y)
            for (x = 0; x < TW; ++x)
                px[y][x] = x > 1 && x < 6 && y > 1 && y < 6 ? 0xFFFFFFFFu : 0x00000000u;
        put_sheet(px);
        draw(kinds[i].hard, 1, kinds[i].blend, 0, 0xFFFFFFFFu);
        before = darkest();
        draw(kinds[i].soft, 0, kinds[i].blend, 0, 0xFFFFFFFFu);
        after = darkest();
        sprintf(why, "the darkest channel: linear filter %d, soft %d", before, after);
        sprintf(name, "%s_no_outline_around_a_white_icon", kinds[i].name);
        check(before < 210 && after >= 250, name, why);
    }

    /* an opaque picture, away from the cell's edges: the linear filter's picture, as it was */
    srand(7);
    for (y = 0; y < TH; ++y)
        for (x = 0; x < TW; ++x) px[y][x] = 0xFF000000u | ((DWORD)(rand() & 0xFFF) << 12) | (DWORD)(rand() & 0xFFF);
    put_sheet(px);
    draw(kinds[0].hard, 1, COPY, 0, 0);
    memcpy(kept, out, sizeof kept);
    draw(kinds[0].soft, 0, COPY, 0, 0);
    for (worst = 0, y = 0; y < RT; ++y)
        for (x = 0; x < RT - K; ++x)
            for (c = 0; c < 4; ++c) {
                int d = abs(channel(kept[y][x], c) - channel(out[y][x], c));
                if (d > worst) worst = d;
            }
    sprintf(why, "a channel is %d off", worst);
    check(worst <= 2, "an_opaque_picture_is_as_smooth_as_before", why);

    /* a COPY of texels with alpha 0 keeps their color */
    for (y = 0; y < TH; ++y)
        for (x = 0; x < TW; ++x) px[y][x] = 0x00204060u;
    put_sheet(px);
    draw(kinds[0].soft, 0, COPY, 0, 0xFFFFFFFFu);
    for (worst = 0, y = 0; y < RT; ++y)
        for (x = 0; x < RT; ++x) worst |= out[y][x] != 0x00204060u;
    sprintf(why, "%08lX", out[0][0]);
    check(!worst, "a_copy_keeps_a_hidden_texels_color", why);

    if (failures) return 1;
    printf("ALL PASSED\n");
    return 0;
}
