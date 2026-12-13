/* hd_test.h -- TEST BUILD ONLY (VVFP_TEST; never in the shipped DLL).  What a live run of the HD renderer on a copy
   of the game needs:
     * VVFP_TEST_DOCUMENTS: "Documents" is that folder for the WHOLE PROCESS -- the game's own lookups and every
       companion's -- so the real Documents\LDW is never touched (A New Home wraps GetModuleFileNameA: a renamed exe
       alone does not isolate its saves);
     * the harness's copy of the last picture drawn (sp_test_keep's, from the HD device), skipped in a live run.

   THE DOCUMENTS REDIRECT.  It once replaced only the game executable's own SHGetSpecialFolderPathA import, so a
   companion asking shell32 through its own imports still got the real Documents: on 2026-12-12 a live run with
   Story / Cheat Upgrades wrote its Story Purchases file (native/shared/paid_purchases.h, SHGetFolderPathA) into the
   real Documents\LDW.  Every companion asks shell32 itself (about twenty call sites, four of the lookups).  So the
   redirect is now the save folder companion's (native/vvfp_save_folder, "Full coverage"): shell32's eight Documents
   lookups are hot-patched for the whole process --
       SHGetSpecialFolderPathA/W, SHGetFolderPathA/W           (CSIDL_PERSONAL, any CSIDL_FLAG_*)
       SHGetKnownFolderPath, SHGetKnownFolderIDList            (FOLDERID_Documents)
       SHGetSpecialFolderLocation, SHGetFolderLocation         (CSIDL_PERSONAL, as an item ID list)
   -- all or none, the current user's Documents only (no token); every other folder goes to Windows.  It is put in
   first thing in VvfpStartup, before anything else this DLL does and whether or not the picture's hooks go in.  When
   VVFP_TEST_DOCUMENTS is set but the redirect cannot be put in, the process ends at once (exit code
   HD_TEST_DOCS_REFUSED) rather than run against the real Documents.  Without VVFP_TEST_DOCUMENTS nothing is
   patched.  tests/test_hd_test_documents.py runs it (native/vvfp_sharp_picture/hd_test_documents_harness.c). */

#define HD_TEST_DOCS_REFUSED 0xD0C5
#define HD_TEST_HOOKS 8

static char g_test_docs[MAX_PATH];
static wchar_t g_test_docs_w[MAX_PATH];
static int g_test_docs_on;              /* 1 once the eight lookups answer g_test_docs */

/* FOLDERID_Documents, {FDD39AD0-238F-46AF-ADB4-6C85480369C7} */
static const GUID hd_test_documents_id = {0xFDD39AD0, 0x238F, 0x46AF, {0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7}};

typedef HRESULT(WINAPI *hd_test_folder_a_fn)(HWND, int, HANDLE, DWORD, LPSTR);
typedef HRESULT(WINAPI *hd_test_folder_w_fn)(HWND, int, HANDLE, DWORD, LPWSTR);
typedef BOOL(WINAPI *hd_test_special_a_fn)(HWND, LPSTR, int, BOOL);
typedef BOOL(WINAPI *hd_test_special_w_fn)(HWND, LPWSTR, int, BOOL);
typedef HRESULT(WINAPI *hd_test_known_path_fn)(const GUID *, DWORD, HANDLE, PWSTR *);
typedef HRESULT(WINAPI *hd_test_known_list_fn)(const GUID *, DWORD, HANDLE, void **);
typedef HRESULT(WINAPI *hd_test_special_location_fn)(HWND, int, void **);
typedef HRESULT(WINAPI *hd_test_folder_location_fn)(HWND, int, HANDLE, DWORD, void **);
typedef void *(WINAPI *hd_test_id_list_fn)(PCWSTR);
typedef LPVOID(WINAPI *hd_test_task_alloc_fn)(SIZE_T);

static hd_test_folder_a_fn hd_test_real_folder_a;
static hd_test_folder_w_fn hd_test_real_folder_w;
static hd_test_special_a_fn hd_test_real_special_a;
static hd_test_special_w_fn hd_test_real_special_w;
static hd_test_known_path_fn hd_test_real_known_path;
static hd_test_known_list_fn hd_test_real_known_list;
static hd_test_special_location_fn hd_test_real_special_location;
static hd_test_folder_location_fn hd_test_real_folder_location;
static hd_test_id_list_fn hd_test_id_list;
static hd_test_task_alloc_fn hd_test_task_alloc;

static int hd_test_is_documents(int csidl, HANDLE token) {
    return (csidl & ~0xFF00) == 0x0005 /* CSIDL_PERSONAL */ && token == NULL;
}

static int hd_test_is_documents_id(const GUID *id, HANDLE token) {
    return id != NULL && token == NULL && memcmp(id, &hd_test_documents_id, sizeof(GUID)) == 0;
}

static HRESULT WINAPI hd_test_folder_a(HWND window, int csidl, HANDLE token, DWORD flags, LPSTR out) {
    if (out != NULL && hd_test_is_documents(csidl, token)) {
        CreateDirectoryA(g_test_docs, NULL);
        lstrcpynA(out, g_test_docs, MAX_PATH);
        return S_OK;
    }
    return hd_test_real_folder_a(window, csidl, token, flags, out);
}

static HRESULT WINAPI hd_test_folder_w(HWND window, int csidl, HANDLE token, DWORD flags, LPWSTR out) {
    if (out != NULL && hd_test_is_documents(csidl, token)) {
        CreateDirectoryW(g_test_docs_w, NULL);
        lstrcpynW(out, g_test_docs_w, MAX_PATH);
        return S_OK;
    }
    return hd_test_real_folder_w(window, csidl, token, flags, out);
}

static BOOL WINAPI hd_test_special_a(HWND window, LPSTR out, int csidl, BOOL create) {
    if (out != NULL && hd_test_is_documents(csidl, NULL)) {
        CreateDirectoryA(g_test_docs, NULL);
        lstrcpynA(out, g_test_docs, MAX_PATH);
        return TRUE;
    }
    return hd_test_real_special_a(window, out, csidl, create);
}

static BOOL WINAPI hd_test_special_w(HWND window, LPWSTR out, int csidl, BOOL create) {
    if (out != NULL && hd_test_is_documents(csidl, NULL)) {
        CreateDirectoryW(g_test_docs_w, NULL);
        lstrcpynW(out, g_test_docs_w, MAX_PATH);
        return TRUE;
    }
    return hd_test_real_special_w(window, out, csidl, create);
}

static HRESULT WINAPI hd_test_known_path(const GUID *id, DWORD flags, HANDLE token, PWSTR *out) {
    if (out != NULL && hd_test_is_documents_id(id, token)) {
        int length = lstrlenW(g_test_docs_w) + 1;
        PWSTR copy = (PWSTR)hd_test_task_alloc((SIZE_T)length * sizeof(wchar_t));
        *out = copy;
        if (copy == NULL) {
            return E_OUTOFMEMORY;
        }
        CreateDirectoryW(g_test_docs_w, NULL);
        lstrcpynW(copy, g_test_docs_w, length);
        return S_OK;
    }
    return hd_test_real_known_path(id, flags, token, out);
}

static HRESULT hd_test_root_list(void **out) {
    CreateDirectoryW(g_test_docs_w, NULL);
    *out = hd_test_id_list(g_test_docs_w);
    return *out != NULL ? S_OK : E_FAIL;
}

static HRESULT WINAPI hd_test_known_list(const GUID *id, DWORD flags, HANDLE token, void **out) {
    if (out != NULL && hd_test_is_documents_id(id, token)) {
        return hd_test_root_list(out);
    }
    return hd_test_real_known_list(id, flags, token, out);
}

static HRESULT WINAPI hd_test_special_location(HWND window, int csidl, void **out) {
    if (out != NULL && hd_test_is_documents(csidl, NULL)) {
        return hd_test_root_list(out);
    }
    return hd_test_real_special_location(window, csidl, out);
}

static HRESULT WINAPI hd_test_folder_location(HWND window, int csidl, HANDLE token, DWORD flags, void **out) {
    if (out != NULL && hd_test_is_documents(csidl, token)) {
        return hd_test_root_list(out);
    }
    return hd_test_real_folder_location(window, csidl, token, flags, out);
}

static HMODULE hd_test_system_dll(const wchar_t *name) {
    HMODULE module = LoadLibraryExW(name, NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    return module != NULL ? module : LoadLibraryW(name);
}

/* Where a call to the lookup at `f` goes on to once our jump is in, or NULL when `f` is neither an untouched
   hot-patch point ("mov edi, edi" after five bytes of padding: on past it) nor one already hot-patched by another
   module of this process (the save folder companion, a harness: "jmp $-5" after "jmp handler": on to that
   handler, so that a lookup ours does not answer gets the answer it got before). */
static void *hd_test_onward(const unsigned char *f) {
    int k;
    if (f[0] == 0x8B && f[1] == 0xFF) {
        for (k = 1; k <= 5; ++k) {
            if (f[-k] != 0xCC && f[-k] != 0x90) {
                return NULL;
            }
        }
        return (void *)(f + 2);
    }
    if (f[0] == 0xEB && f[1] == 0xF9 && f[-5] == 0xE9) {
        return (void *)(f + *(const LONG *)(f - 4));
    }
    return NULL;
}

/* All eight or none: 1 when every lookup this Windows has answers the test folder.  The seven bytes of each entry
   are written by native/shared/install_sites.h, after every one is checked to hold what was read here. */
static int hd_test_install(void) {
    static const char *const names[HD_TEST_HOOKS] = {
        "SHGetFolderPathA", "SHGetFolderPathW", "SHGetSpecialFolderPathA", "SHGetSpecialFolderPathW",
        "SHGetKnownFolderPath", "SHGetKnownFolderIDList", "SHGetSpecialFolderLocation", "SHGetFolderLocation",
    };
    static unsigned char expect[HD_TEST_HOOKS][7];
    static vvfp_site_write sites[HD_TEST_HOOKS];
    void *handlers[HD_TEST_HOOKS];
    void *onward[HD_TEST_HOOKS];
    unsigned char *points[HD_TEST_HOOKS];
    HMODULE shell = hd_test_system_dll(L"shell32.dll");
    HMODULE ole = hd_test_system_dll(L"ole32.dll");
    int i, j, count = 0;
    handlers[0] = (void *)hd_test_folder_a;
    handlers[1] = (void *)hd_test_folder_w;
    handlers[2] = (void *)hd_test_special_a;
    handlers[3] = (void *)hd_test_special_w;
    handlers[4] = (void *)hd_test_known_path;
    handlers[5] = (void *)hd_test_known_list;
    handlers[6] = (void *)hd_test_special_location;
    handlers[7] = (void *)hd_test_folder_location;
    if (shell == NULL || ole == NULL) {
        return 0;
    }
    hd_test_id_list = (hd_test_id_list_fn)(void *)GetProcAddress(shell, "ILCreateFromPathW");
    hd_test_task_alloc = (hd_test_task_alloc_fn)(void *)GetProcAddress(ole, "CoTaskMemAlloc");
    if (hd_test_id_list == NULL || hd_test_task_alloc == NULL) {
        return 0;
    }
    for (i = 0; i < HD_TEST_HOOKS; ++i) {
        onward[i] = NULL;
        points[i] = (unsigned char *)(void *)GetProcAddress(shell, names[i]);
        if (points[i] == NULL) {
            continue;              /* not on this Windows: nothing can call it */
        }
        onward[i] = hd_test_onward(points[i]);
        if (onward[i] == NULL) {
            return 0;
        }
        for (j = 0; j < i; ++j) {
            if (points[j] == points[i]) {
                return 0;
            }
        }
        /* "jmp handler" in the padding, "jmp $-5" over the two-byte point */
        memcpy(expect[count], points[i] - 5, 7);
        vvfp_site_branch(&sites[count], (unsigned int)(UINT_PTR)(points[i] - 5), 7, expect[count], 0xE9, handlers[i]);
        sites[count].bytes[5] = 0xEB;
        sites[count].bytes[6] = 0xF9;
        ++count;
    }
    hd_test_real_folder_a = (hd_test_folder_a_fn)onward[0];
    hd_test_real_folder_w = (hd_test_folder_w_fn)onward[1];
    hd_test_real_special_a = (hd_test_special_a_fn)onward[2];
    hd_test_real_special_w = (hd_test_special_w_fn)onward[3];
    hd_test_real_known_path = (hd_test_known_path_fn)onward[4];
    hd_test_real_known_list = (hd_test_known_list_fn)onward[5];
    hd_test_real_special_location = (hd_test_special_location_fn)onward[6];
    hd_test_real_folder_location = (hd_test_folder_location_fn)onward[7];
    return count > 0 && vvfp_install_sites(sites, count);
}

/* First thing in VvfpStartup: with VVFP_TEST_DOCUMENTS set, every Documents lookup of the process answers it, or
   the process ends; without it, nothing. */
static void hd_test_documents(void) {
    static int done;
    DWORD n;
    if (done) {
        return;
    }
    done = 1;
    n = GetEnvironmentVariableA("VVFP_TEST_DOCUMENTS", g_test_docs, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        g_test_docs[0] = 0;
        return;
    }
    if (MultiByteToWideChar(CP_ACP, 0, g_test_docs, -1, g_test_docs_w, MAX_PATH) <= 0) {
        ExitProcess(HD_TEST_DOCS_REFUSED);
    }
    CreateDirectoryA(g_test_docs, NULL);
    if (!hd_test_install()) {
        ExitProcess(HD_TEST_DOCS_REFUSED);
    }
    g_test_docs_on = 1;
}

/* Live runs only (VVFP_TEST_DOCUMENTS and VVFP_TEST_FOCUS set): the game's USER32 GetFocus answers the game's own
   window, so a game that takes mouse input only while its window has the keyboard focus (The Tree of Life) takes the
   run's posted clicks while another window is in front.  Nothing else changes. */
static HWND(WINAPI *hd_test_real_get_focus)(void);
static HWND WINAPI hd_test_get_focus(void) {
    return g_hwnd != NULL ? g_hwnd : hd_test_real_get_focus();
}

static void hd_test_focus(HMODULE module) {
    const unsigned char *base = (const unsigned char *)module;
    const IMAGE_NT_HEADERS *nt = (const IMAGE_NT_HEADERS *)(base + ((const IMAGE_DOS_HEADER *)base)->e_lfanew);
    const IMAGE_DATA_DIRECTORY *dir = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    const IMAGE_IMPORT_DESCRIPTOR *d;
    char v[8];
    if (g_test_docs[0] == 0 || GetEnvironmentVariableA("VVFP_TEST_FOCUS", v, sizeof v) == 0 || dir->VirtualAddress == 0) {
        return;
    }
    for (d = (const IMAGE_IMPORT_DESCRIPTOR *)(base + dir->VirtualAddress); d->Name != 0; ++d) {
        const IMAGE_THUNK_DATA *names;
        IMAGE_THUNK_DATA *slots;
        if (lstrcmpiA((const char *)(base + d->Name), "USER32.dll") != 0 || d->OriginalFirstThunk == 0) continue;
        names = (const IMAGE_THUNK_DATA *)(base + d->OriginalFirstThunk);
        slots = (IMAGE_THUNK_DATA *)(base + d->FirstThunk);
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            if (!IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) &&
                lstrcmpA((const char *)((const IMAGE_IMPORT_BY_NAME *)(base + names->u1.AddressOfData))->Name,
                         "GetFocus") == 0) {
                hd_test_real_get_focus = (HWND(WINAPI *)(void))slots->u1.Function;
                sp_set((void **)&slots->u1.Function, (void *)hd_test_get_focus);
                return;
            }
        }
    }
}

/* For the harness: 1 when the eight lookups answer VVFP_TEST_DOCUMENTS. */
int __stdcall VvfpSharpPictureTestDocuments(void) {
    return g_test_docs_on;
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
