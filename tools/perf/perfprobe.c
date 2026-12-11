/* perfprobe.dll -- MEASUREMENT ONLY, never shipped (tools/perf/README.md).  Loaded into a running test copy of a
   game by inject.exe, it wraps the game's SDL_UpdateTexture and SDL_RenderPresent import slots (whatever they hold:
   SDL2.dll itself or VVFP Sharp Picture.dll's hooks) and records, per frame, the time inside each, whether the
   picture is byte-identical to the previous one, the rows that changed and the window's client size, into shared
   memory ("Local\vvperfprobe_<pid>") that measure.py reads.  It writes no file. */
#include <windows.h>
#include <string.h>

typedef int(__cdecl *update_fn)(void *, const void *, const void *, int);
typedef void(__cdecl *present_fn)(void *);

typedef struct {
    double t_update;      /* QPC milliseconds at SDL_UpdateTexture entry */
    double update_ms;     /* time inside the (wrapped) SDL_UpdateTexture */
    double t_present;
    double present_ms;    /* time inside the (wrapped) SDL_RenderPresent */
    int identical;        /* the picture is byte-identical to the previous one */
    int dirty_first, dirty_last;  /* the rows that changed (-1: none) */
    int cw, ch;           /* the window's client size */
} rec_t;                  /* 56 bytes: measure.py reads this layout */

#define NREC 65536
typedef struct {
    volatile LONG count;
    int frame_w, frame_h;
    rec_t rec[NREC];      /* at offset 16 (8-byte aligned) */
} shm_t;

static shm_t *g_shm;
static update_fn g_update;
static present_fn g_present;
static LARGE_INTEGER g_freq;
static unsigned char *g_prev;
static int g_w, g_h;
static rec_t g_cur;
static HWND g_hwnd;
static int g_stage;

static double now_ms(void) {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return 1000.0 * (double)t.QuadPart / (double)g_freq.QuadPart;   /* absolute, so measure.py can line up events */
}

static int __cdecl probe_update(void *tex, const void *rect, const void *pixels, int pitch) {
    int r, y;
    g_cur.t_update = now_ms();
    if (pixels != NULL && rect == NULL && g_prev != NULL) {
        int first = -1, last = -1;
        for (y = 0; y < g_h; ++y) {
            const unsigned char *row = (const unsigned char *)pixels + (size_t)y * pitch;
            if (memcmp(g_prev + (size_t)y * g_w * 4, row, (size_t)g_w * 4) != 0) {
                if (first < 0) first = y;
                last = y;
                memcpy(g_prev + (size_t)y * g_w * 4, row, (size_t)g_w * 4);
            }
        }
        g_cur.identical = first < 0;
        g_cur.dirty_first = first;
        g_cur.dirty_last = last;
    }
    {
        double a = now_ms();
        r = g_update(tex, rect, pixels, pitch);
        g_cur.update_ms = now_ms() - a;
    }
    return r;
}

static BOOL CALLBACK find_window(HWND hwnd, LPARAM lp) {
    DWORD pid;
    (void)lp;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid == GetCurrentProcessId() && IsWindowVisible(hwnd)) {
        char cls[64];
        GetClassNameA(hwnd, cls, sizeof cls);
        if (lstrcmpiA(cls, "IME") != 0 && cls[0] != 'M') {
            g_hwnd = hwnd;
            return FALSE;
        }
    }
    return TRUE;
}

static void __cdecl probe_present(void *renderer) {
    RECT rc = {0, 0, 0, 0};
    LONG i;
    g_cur.t_present = now_ms();
    g_present(renderer);
    g_cur.present_ms = now_ms() - g_cur.t_present;
    if (g_hwnd == NULL) EnumWindows(find_window, 0);
    if (g_hwnd != NULL) GetClientRect(g_hwnd, &rc);
    g_cur.cw = rc.right;
    g_cur.ch = rc.bottom;
    i = g_shm->count;
    g_shm->rec[i % NREC] = g_cur;
    InterlockedIncrement(&g_shm->count);
    memset(&g_cur, 0, sizeof g_cur);
}

static void **find_import(HMODULE module, const char *name) {
    unsigned char *base = (unsigned char *)module;
    IMAGE_NT_HEADERS *nt = (IMAGE_NT_HEADERS *)(base + ((IMAGE_DOS_HEADER *)base)->e_lfanew);
    IMAGE_IMPORT_DESCRIPTOR *d =
        (IMAGE_IMPORT_DESCRIPTOR *)(base + nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    for (; d->Name != 0; ++d) {
        IMAGE_THUNK_DATA *names, *slots;
        if (lstrcmpiA((char *)(base + d->Name), "SDL2.dll") != 0 || d->OriginalFirstThunk == 0) continue;
        names = (IMAGE_THUNK_DATA *)(base + d->OriginalFirstThunk);
        slots = (IMAGE_THUNK_DATA *)(base + d->FirstThunk);
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            if (!IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) &&
                lstrcmpA((char *)((IMAGE_IMPORT_BY_NAME *)(base + names->u1.AddressOfData))->Name, name) == 0)
                return (void **)&slots->u1.Function;
        }
    }
    return NULL;
}

static void set_slot(void **slot, void *value) {
    DWORD old;
    VirtualProtect(slot, sizeof *slot, PAGE_READWRITE, &old);
    *slot = value;
    VirtualProtect(slot, sizeof *slot, old, &old);
}

static DWORD probe_init(LPVOID param) {
    HMODULE exe = GetModuleHandleW(NULL);
    void **us, **ps;
    char name[64];
    HANDLE map;
    int w = (int)(INT_PTR)param, h = w == 1024 ? 768 : 600;   /* New Believers 1024x768, the others 800x600 */
    g_stage = 1;
    us = find_import(exe, "SDL_UpdateTexture");
    ps = find_import(exe, "SDL_RenderPresent");
    g_stage = 2;
    if (us == NULL || ps == NULL) return 1;
    wsprintfA(name, "Local\\vvperfprobe_%lu", GetCurrentProcessId());
    map = CreateFileMappingA(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, sizeof(shm_t), name);
    if (map == NULL) return 2;
    g_shm = (shm_t *)MapViewOfFile(map, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(shm_t));
    if (g_shm == NULL) return 3;
    g_stage = 4;
    g_w = w;
    g_h = h;
    g_shm->frame_w = w;
    g_shm->frame_h = h;
    g_prev = (unsigned char *)VirtualAlloc(NULL, (SIZE_T)w * h * 4, MEM_COMMIT, PAGE_READWRITE);
    QueryPerformanceFrequency(&g_freq);
    g_update = (update_fn)*us;
    g_present = (present_fn)*ps;
    set_slot(us, (void *)probe_update);
    set_slot(ps, (void *)probe_present);
    return 0;
}

/* Run by inject.exe in the game's process (CreateRemoteThread); the parameter is the picture's width. */
#pragma comment(linker, "/EXPORT:ProbeInit=_ProbeInit@4")
DWORD WINAPI ProbeInit(LPVOID param) {
    __try {
        return probe_init(param);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 100 + g_stage;
    }
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID p) {
    (void)h;
    (void)r;
    (void)p;
    return TRUE;
}
