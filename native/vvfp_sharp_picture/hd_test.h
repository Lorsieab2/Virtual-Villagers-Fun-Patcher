/* hd_test.h -- TEST BUILD ONLY (VVFP_TEST; never in the shipped DLL).  What a live run of the HD renderer on a copy
   of the game needs:
     * VVFP_TEST_DOCUMENTS: the game's "Documents" (its SHELL32 SHGetSpecialFolderPathA, CSIDL_PERSONAL) is that
       folder, so the real Documents\LDW is never touched (A New Home wraps GetModuleFileNameA: a renamed exe alone
       does not isolate its saves);
     * the harness's copy of the last picture drawn (sp_test_keep's, from the HD device), skipped in a live run. */

static char g_test_docs[MAX_PATH];
static BOOL(WINAPI *g_test_special)(HWND, LPSTR, int, BOOL);

static BOOL WINAPI hd_test_special(HWND hwnd, LPSTR path, int csidl, BOOL create) {
    if ((csidl & 0xFF) == 5 /* CSIDL_PERSONAL */ && path != NULL) {
        lstrcpynA(path, g_test_docs, MAX_PATH);
        return TRUE;
    }
    return g_test_special(hwnd, path, csidl, create);
}

static void hd_test_documents(HMODULE module) {
    void **slot;
    DWORD n = GetEnvironmentVariableA("VVFP_TEST_DOCUMENTS", g_test_docs, MAX_PATH);
    const unsigned char *base = (const unsigned char *)module;
    const IMAGE_NT_HEADERS *nt = (const IMAGE_NT_HEADERS *)(base + ((const IMAGE_DOS_HEADER *)base)->e_lfanew);
    const IMAGE_DATA_DIRECTORY *dir = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    const IMAGE_IMPORT_DESCRIPTOR *d;
    if (n == 0 || n >= MAX_PATH || dir->VirtualAddress == 0) {
        g_test_docs[0] = 0;
        return;
    }
    for (d = (const IMAGE_IMPORT_DESCRIPTOR *)(base + dir->VirtualAddress); d->Name != 0; ++d) {
        const IMAGE_THUNK_DATA *names;
        IMAGE_THUNK_DATA *slots;
        if (lstrcmpiA((const char *)(base + d->Name), "SHELL32.dll") != 0 || d->OriginalFirstThunk == 0) continue;
        names = (const IMAGE_THUNK_DATA *)(base + d->OriginalFirstThunk);
        slots = (IMAGE_THUNK_DATA *)(base + d->FirstThunk);
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            if (!IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) &&
                lstrcmpA((const char *)((const IMAGE_IMPORT_BY_NAME *)(base + names->u1.AddressOfData))->Name,
                         "SHGetSpecialFolderPathA") == 0) {
                slot = (void **)&slots->u1.Function;
                g_test_special = (BOOL(WINAPI *)(HWND, LPSTR, int, BOOL))*slot;
                sp_set(slot, (void *)hd_test_special);
            }
        }
    }
}

/* The harness's copy of the picture drawn by the HD device (as sp_test_keep does for the filter's). */
static void sp_test_keep_hd(int w, int h) {
    IDirect3DSurface9 *back = NULL, *copy = NULL;
    D3DLOCKED_RECT locked;
    int y;
    if (g_test_docs[0] != 0) return;   /* a live run is not slowed by a copy each frame */
    if (FAILED(IDirect3DDevice9_GetBackBuffer((IDirect3DDevice9 *)hd_dev, 0, 0, D3DBACKBUFFER_TYPE_MONO, &back))) {
        return;
    }
    if (SUCCEEDED(IDirect3DDevice9_CreateOffscreenPlainSurface((IDirect3DDevice9 *)hd_dev, w, h, D3DFMT_X8R8G8B8,
                                                               D3DPOOL_SYSTEMMEM, &copy, NULL))) {
        if (SUCCEEDED(IDirect3DDevice9_GetRenderTargetData((IDirect3DDevice9 *)hd_dev, back, copy)) &&
            SUCCEEDED(IDirect3DSurface9_LockRect(copy, &locked, NULL, D3DLOCK_READONLY))) {
            if (g_test_w != w || g_test_h != h) {
                HeapFree(GetProcessHeap(), 0, g_test_picture);
                g_test_picture = (unsigned int *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)w * h * 4);
                g_test_w = w;
                g_test_h = h;
            }
            if (g_test_picture != NULL) {
                for (y = 0; y < h; ++y) {
                    memcpy(g_test_picture + (size_t)y * w,
                           (const unsigned char *)locked.pBits + (size_t)y * locked.Pitch, (size_t)w * 4);
                }
            }
            g_test_stages = -1;   /* HD */
            IDirect3DSurface9_UnlockRect(copy);
        }
        IDirect3DSurface9_Release(copy);
    }
    IDirect3DSurface9_Release(back);
}

/* HD for the harness: hooked | failed << 1 | scale << 4, and the bytes of textures on the GPU. */
int __stdcall VvfpSharpPictureTestHd(int *tex_bytes) {
    if (tex_bytes != NULL) *tex_bytes = (int)hd_reg.tex_bytes;
    return hd_hooked | (hd_failed << 1) | (hd_scale << 4);
}
