/* sp_live_test.h -- TEST BUILD ONLY (included under VVFP_TEST by vvfp_sharp_picture.c; never in the shipped DLL).
   What a live run of the HD Art prototype on a fixture copy needs: the game's Documents redirected to a throwaway
   folder, the ini re-read while the game runs (so modes are compared at one spot), the GPU time of the filter and of
   HD, and a status file. */

/* A live test on a fixture copy: with VVFP_TEST_DOCUMENTS set, the game's "Documents" (its SHELL32
   SHGetSpecialFolderPathA, CSIDL_PERSONAL) is that folder, so the real Documents\LDW is never touched. */
static char g_test_docs[MAX_PATH];
static BOOL(WINAPI *g_test_special)(HWND, LPSTR, int, BOOL);

static BOOL WINAPI sp_test_special(HWND hwnd, LPSTR path, int csidl, BOOL create) {
    if ((csidl & 0xFF) == 5 /* CSIDL_PERSONAL */ && path != NULL) {
        lstrcpynA(path, g_test_docs, MAX_PATH);
        return TRUE;
    }
    return g_test_special(hwnd, path, csidl, create);
}

static void sp_test_documents(HMODULE module) {
    const unsigned char *base = (const unsigned char *)module;
    const IMAGE_NT_HEADERS *nt = (const IMAGE_NT_HEADERS *)(base + ((const IMAGE_DOS_HEADER *)base)->e_lfanew);
    const IMAGE_DATA_DIRECTORY *dir = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    const IMAGE_IMPORT_DESCRIPTOR *d;
    DWORD n = GetEnvironmentVariableA("VVFP_TEST_DOCUMENTS", g_test_docs, MAX_PATH);
    if (n == 0 || n >= MAX_PATH || dir->VirtualAddress == 0) return;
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
                g_test_special = (BOOL(WINAPI *)(HWND, LPSTR, int, BOOL))slots->u1.Function;
                sp_set((void **)&slots->u1.Function, (void *)sp_test_special);
            }
        }
    }
}

/* A live test measures the GPU time of the filter (sp_render) and of HD (hd_draw) with timestamp queries: four
   frames in flight, read without waiting; averages over the frames since the ini last changed. */
#define SP_TQ 4
static IDirect3DQuery9 *g_tq[SP_TQ][5];   /* disjoint, freq, start, after the filter, after HD */
static IDirect3DDevice9Ex *g_tq_dev;
static int g_tq_pending[SP_TQ], g_tq_next, g_tq_hd[SP_TQ];
static double g_tq_filter_ms, g_tq_hd_ms;
static unsigned int g_tq_frames, g_tq_hd_frames;

static void sp_test_time_poll(void) {
    int i;
    for (i = 0; i < SP_TQ; ++i) {
        BOOL disjoint = TRUE;
        UINT64 freq = 0, t0 = 0, t1 = 0, t2 = 0;
        if (!g_tq_pending[i]) continue;
        if (IDirect3DQuery9_GetData(g_tq[i][0], &disjoint, sizeof disjoint, 0) != S_OK ||
            IDirect3DQuery9_GetData(g_tq[i][1], &freq, sizeof freq, 0) != S_OK ||
            IDirect3DQuery9_GetData(g_tq[i][2], &t0, sizeof t0, 0) != S_OK ||
            IDirect3DQuery9_GetData(g_tq[i][3], &t1, sizeof t1, 0) != S_OK ||
            IDirect3DQuery9_GetData(g_tq[i][4], &t2, sizeof t2, 0) != S_OK) {
            continue;
        }
        g_tq_pending[i] = 0;
        if (disjoint || freq == 0) continue;
        g_tq_filter_ms += (double)(t1 - t0) * 1000.0 / (double)freq;
        ++g_tq_frames;
        if (g_tq_hd[i]) {
            g_tq_hd_ms += (double)(t2 - t1) * 1000.0 / (double)freq;
            ++g_tq_hd_frames;
        }
    }
}

/* where: 0 before the filter, 1 after it, 2 after HD.  Returns the slot in use, or -1. */
static int g_tq_slot = -1;
static void sp_test_time(int where, int hd) {
    int i, k;
    if (sp_dev == NULL) return;
    if (g_tq_dev != sp_dev) {
        for (i = 0; i < SP_TQ; ++i) {
            for (k = 0; k < 5; ++k) SP_RELEASE(g_tq[i][k]);
            g_tq_pending[i] = 0;
        }
        g_tq_dev = sp_dev;
        for (i = 0; i < SP_TQ; ++i) {
            if (FAILED(IDirect3DDevice9_CreateQuery((IDirect3DDevice9 *)sp_dev, D3DQUERYTYPE_TIMESTAMPDISJOINT, &g_tq[i][0])) ||
                FAILED(IDirect3DDevice9_CreateQuery((IDirect3DDevice9 *)sp_dev, D3DQUERYTYPE_TIMESTAMPFREQ, &g_tq[i][1]))) {
                return;
            }
            for (k = 2; k < 5; ++k) {
                if (FAILED(IDirect3DDevice9_CreateQuery((IDirect3DDevice9 *)sp_dev, D3DQUERYTYPE_TIMESTAMP, &g_tq[i][k]))) return;
            }
        }
    }
    if (g_tq[SP_TQ - 1][4] == NULL) return;
    if (where == 0) {
        sp_test_time_poll();
        g_tq_slot = g_tq_pending[g_tq_next] ? -1 : g_tq_next;
        if (g_tq_slot < 0) return;
        g_tq_next = (g_tq_next + 1) % SP_TQ;
        IDirect3DQuery9_Issue(g_tq[g_tq_slot][0], D3DISSUE_BEGIN);
        IDirect3DQuery9_Issue(g_tq[g_tq_slot][2], D3DISSUE_END);
    } else if (g_tq_slot >= 0) {
        IDirect3DQuery9_Issue(g_tq[g_tq_slot][where + 2], D3DISSUE_END);
        if (where == 2) {
            IDirect3DQuery9_Issue(g_tq[g_tq_slot][0], D3DISSUE_END);
            IDirect3DQuery9_Issue(g_tq[g_tq_slot][1], D3DISSUE_END);
            g_tq_pending[g_tq_slot] = 1;
            g_tq_hd[g_tq_slot] = hd;
            g_tq_slot = -1;
        }
    }
}

/* A live test compares modes at one spot in one session: every 15 frames the test build re-reads "Sharp Picture.ini"
   when it changed (style, Strength, HD, HD Mix) and writes "HD Status.txt" beside it. */
static void sp_read_settings(void);
static void sp_test_reload(void) {
    static unsigned int tick;
    static FILETIME seen;
    wchar_t ini[VVFP_PATCHER_FILES_PATH_CAP], status[VVFP_PATCHER_FILES_PATH_CAP];
    WIN32_FILE_ATTRIBUTE_DATA a;
    HANDLE f;
    char text[512];
    int i, n4 = 0, n1 = 0, len;
    DWORD wrote;
    if (++tick % 15 != 0 || vvfp_patcher_file_path_w(ini, VVFP_PATCHER_FILES_PATH_CAP, SP_SETTINGS_FILE) == 0 ||
        !GetFileAttributesExW(ini, GetFileExInfoStandard, &a)) {
        return;
    }
    if (CompareFileTime(&a.ftLastWriteTime, &seen) != 0) {
        seen = a.ftLastWriteTime;
        sp_read_settings();
        hd_allow_skip = GetPrivateProfileIntW(L"Sharp Picture", L"HDTestSkip", 1, ini) == 1;
        g_tq_filter_ms = g_tq_hd_ms = 0.0;
        g_tq_frames = g_tq_hd_frames = 0;
    }
    for (i = 0; i < HD_SURFACES; ++i) {
        if (hd_surf[i].surface != NULL && hd_surf[i].surface != (void *)1) {
            n4 += hd_surf[i].tex4 != NULL;
            n1 += hd_surf[i].tex1 != NULL;
        }
    }
    len = wsprintfA(text, "hooked=%d wanted=%d failed=%d mix=%d style=%d strength=%d records=%d tex4=%d tex1=%d "
                    "vram4_mb=%u frame=%u skipped=%u skip=%d\r\n", hd_hooked, hd_wanted, hd_failed, hd_mix, sp_style,
                    sp_strength, hd_last_count, n4, n1, hd_vram4 >> 20, hd_frame_no, hd_skipped, hd_allow_skip);
    if (vvfp_patcher_file_path_w(status, VVFP_PATCHER_FILES_PATH_CAP, "HD Status.txt") == 0) return;
    len += wsprintfA(text + len, "gpu_us filter=%d hd=%d over %u / %u frames\r\n",
                     g_tq_frames ? (int)(g_tq_filter_ms * 1000.0 / g_tq_frames) : -1,
                     g_tq_hd_frames ? (int)(g_tq_hd_ms * 1000.0 / g_tq_hd_frames) : -1, g_tq_frames, g_tq_hd_frames);
    f = CreateFileW(status, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (f != INVALID_HANDLE_VALUE) {
        WriteFile(f, text, (DWORD)len, &wrote, NULL);
        for (i = 0; i < HD_SURFACES; ++i) {   /* the surfaces drawn lately: name, size, 4x or 1x */
            const hd_surface *s = &hd_surf[i];
            if (s->surface != NULL && s->surface != (void *)1 && (s->tex4 != NULL || s->tex1 != NULL)) {
                len = wsprintfA(text, "  %s %dx%d %s\r\n", s->name[0] ? s->name : "(no name)", s->w, s->h,
                                s->tex4 != NULL ? "4x" : "1x");
                WriteFile(f, text, (DWORD)len, &wrote, NULL);
            }
        }
        CloseHandle(f);
    }
}
