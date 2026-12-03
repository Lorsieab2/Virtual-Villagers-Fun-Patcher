/* skin_tone_preview.h -- the Change Appearance preview of a villager in a skin tone, for the windows whose own
   preview art is not the game's sheets (native/shared/skin_tone.h).  One cell of the tone's copy of a sheet
   ("Images\vvfp_skin_NN_<sheet>", made at patch time from the player's own art) is drawn into an owner-drawn
   control, scaled to fit and centred like the window's own cells.  GDI+ (gdiplus.dll, part of Windows) is an
   ordinary import of the DLL that includes this, as in The Tree of Life's Origins companion: no library is
   loaded by name at run time (tests/test_patcher_files_folder.py).  Started the first time it is needed,
   never from DllMain. */
#ifndef VVFP_SKIN_TONE_PREVIEW_H
#define VVFP_SKIN_TONE_PREVIEW_H

#include "skin_tone.h"

#pragma comment(lib, "gdiplus.lib")

typedef struct {
    UINT32 version;
    void *callback;
    BOOL no_thread, no_codecs;
} vvfp_stp_input;
__declspec(dllimport) int __stdcall GdiplusStartup(ULONG_PTR *token, const vvfp_stp_input *input, void *output);
__declspec(dllimport) int __stdcall GdipCreateBitmapFromFile(const WCHAR *path, void **bitmap);
__declspec(dllimport) int __stdcall GdipCreateFromHDC(HDC hdc, void **graphics);
__declspec(dllimport) int __stdcall GdipDrawImageRectRectI(void *graphics, void *image, int dx, int dy, int dw, int dh,
                                                           int sx, int sy, int sw, int sh, int unit, void *attributes,
                                                           void *callback, void *data);
__declspec(dllimport) int __stdcall GdipDisposeImage(void *image);
__declspec(dllimport) int __stdcall GdipDeleteGraphics(void *graphics);

/* Draw cell (col, row) of `cell_w` x `cell_h` from the picture at `path` into `rc`.  1 when drawn; 0 (nothing
   drawn) when the picture or GDI+ is not there -- the window then draws its own art. */
static int vvfp_skin_preview_cell(HDC hdc, RECT rc, const WCHAR *path, int col, int row, int cell_w, int cell_h) {
    static int tried, started;
    static ULONG_PTR token;
    void *bitmap = NULL, *graphics = NULL;
    int width = rc.right - rc.left, height = rc.bottom - rc.top, ok = 0;
    double sx, sy, s;
    if (!tried) {
        vvfp_stp_input input = { 1, NULL, FALSE, FALSE };
        tried = 1;
        started = GdiplusStartup(&token, &input, NULL) == 0;
    }
    if (!started || cell_w <= 0 || cell_h <= 0 || width <= 0 || height <= 0) {
        return 0;
    }
    if (GdipCreateBitmapFromFile(path, &bitmap) != 0 || bitmap == NULL) {
        return 0;
    }
    if (GdipCreateFromHDC(hdc, &graphics) == 0 && graphics != NULL) {
        sx = (double)width / cell_w;
        sy = (double)height / cell_h;
        s = sx < sy ? sx : sy;
        ok = GdipDrawImageRectRectI(graphics, bitmap, rc.left + (width - (int)(cell_w * s)) / 2,
                  rc.top + (height - (int)(cell_h * s)) / 2, (int)(cell_w * s), (int)(cell_h * s),
                  col * cell_w, row * cell_h, cell_w, cell_h, 2 /* UnitPixel */, NULL, NULL, NULL) == 0;
        GdipDeleteGraphics(graphics);
    }
    GdipDisposeImage(bitmap);
    return ok;
}

/* A villager's standing frame in `tone` (1..COUNT) from the tone's copy of `game`'s own sheet: head `value` (front-
   facing column 5, the row the head) or body `value` (the standing column 8 of the first sheet across, ten rows a
   sheet down), `female`, `old` head.  The sheets: The Lost Children and The Secret City "<sex>_heads.png" /
   "<sex>_heads_old.png"; The Tree of Life and New Believers "<sex>_heads00.png" / "<sex>_heads10.png"; bodies
   "<sex>_bodies0<page>.png" in all three.  1 when drawn from the tone's copy. */
static int vvfp_skin_preview_sheet(HDC hdc, RECT rc, int game, int tone, int is_head, int female, int old, int value) {
    WCHAR own[MAX_PATH], toned[MAX_PATH];
    const WCHAR *sex = female ? L"female" : L"male";
    if (tone < 1 || tone > VVFP_SKIN_TONE_COUNT || value < 0 || game < 2 || game > 5) {
        return 0;
    }
    if (is_head && game <= 3) {
        wsprintfW(own, L"Images\\%ls_heads%ls.png", sex, old ? L"_old" : L"");
    } else if (is_head) {
        wsprintfW(own, L"Images\\%ls_heads%d0.png", sex, old ? 1 : 0);
    } else {
        wsprintfW(own, L"Images\\%ls_bodies0%d.png", sex, value / 10);
    }
    if (!vvfp_skin_preview_path(toned, own, tone)) {
        return 0;
    }
    return vvfp_skin_preview_cell(hdc, rc, toned, is_head ? 5 : 8, is_head ? value : value % 10, 40, 65);
}
#endif /* VVFP_SKIN_TONE_PREVIEW_H */
