/* skin_tone_preview.h -- the Change Appearance preview of a villager in a skin tone, for the windows whose own
   preview art is not the game's sheets (native/shared/skin_tone.h).  One cell of the tone's copy of a sheet
   ("Images\vvfp_skin_NN_<sheet>", made at patch time from the player's own art) is drawn into an owner-drawn
   control, scaled to fit and centred like the window's own cells.  GDI+ is found at run time (gdiplus.dll is
   part of Windows), so nothing new is linked; started the first time it is needed, never from DllMain. */
#ifndef VVFP_SKIN_TONE_PREVIEW_H
#define VVFP_SKIN_TONE_PREVIEW_H

#include "skin_tone.h"

typedef struct {
    UINT32 version;
    void *callback;
    BOOL no_thread, no_codecs;
} vvfp_stp_input;
typedef int (WINAPI *vvfp_stp_startup_fn)(ULONG_PTR *, const vvfp_stp_input *, void *);
typedef int (WINAPI *vvfp_stp_from_file_fn)(const WCHAR *, void **);
typedef int (WINAPI *vvfp_stp_from_hdc_fn)(HDC, void **);
typedef int (WINAPI *vvfp_stp_draw_fn)(void *, void *, int, int, int, int, int, int, int, int, int, void *, void *,
                                       void *);
typedef int (WINAPI *vvfp_stp_free_fn)(void *);

/* Draw cell (col, row) of `cell_w` x `cell_h` from the picture at `path` into `rc`.  1 when drawn; 0 (nothing
   drawn) when the picture or GDI+ is not there -- the window then draws its own art. */
static int vvfp_skin_preview_cell(HDC hdc, RECT rc, const WCHAR *path, int col, int row, int cell_w, int cell_h) {
    static int tried;
    static ULONG_PTR token;
    static vvfp_stp_from_file_fn from_file;
    static vvfp_stp_from_hdc_fn from_hdc;
    static vvfp_stp_draw_fn draw;
    static vvfp_stp_free_fn dispose, delete_graphics;
    void *bitmap = NULL, *graphics = NULL;
    int width = rc.right - rc.left, height = rc.bottom - rc.top, ok = 0;
    double sx, sy, s;
    if (!tried) {
        HMODULE dll = LoadLibraryA("gdiplus.dll");
        vvfp_stp_startup_fn startup = dll ? (vvfp_stp_startup_fn)(void *)GetProcAddress(dll, "GdiplusStartup") : NULL;
        vvfp_stp_input input = { 1, NULL, FALSE, FALSE };
        tried = 1;
        if (startup != NULL && startup(&token, &input, NULL) == 0) {
            from_file = (vvfp_stp_from_file_fn)(void *)GetProcAddress(dll, "GdipCreateBitmapFromFile");
            from_hdc = (vvfp_stp_from_hdc_fn)(void *)GetProcAddress(dll, "GdipCreateFromHDC");
            draw = (vvfp_stp_draw_fn)(void *)GetProcAddress(dll, "GdipDrawImageRectRectI");
            dispose = (vvfp_stp_free_fn)(void *)GetProcAddress(dll, "GdipDisposeImage");
            delete_graphics = (vvfp_stp_free_fn)(void *)GetProcAddress(dll, "GdipDeleteGraphics");
        }
    }
    if (from_file == NULL || from_hdc == NULL || draw == NULL || dispose == NULL || delete_graphics == NULL
        || cell_w <= 0 || cell_h <= 0 || width <= 0 || height <= 0) {
        return 0;
    }
    if (from_file(path, &bitmap) != 0 || bitmap == NULL) {
        return 0;
    }
    if (from_hdc(hdc, &graphics) == 0 && graphics != NULL) {
        sx = (double)width / cell_w;
        sy = (double)height / cell_h;
        s = sx < sy ? sx : sy;
        ok = draw(graphics, bitmap, rc.left + (width - (int)(cell_w * s)) / 2,
                  rc.top + (height - (int)(cell_h * s)) / 2, (int)(cell_w * s), (int)(cell_h * s),
                  col * cell_w, row * cell_h, cell_w, cell_h, 2 /* UnitPixel */, NULL, NULL, NULL) == 0;
        delete_graphics(graphics);
    }
    dispose(bitmap);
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
