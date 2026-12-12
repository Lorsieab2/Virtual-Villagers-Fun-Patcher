/* "VVFP Save Folder.dll": the player's save root stands in for Documents (docs/wip/custom-save-folder-plan.md).

   The owner, 2026-12-11: "Custom Save Folder Location for each of the games or all of them.  The default location =
   Documents\LDW\(Game Name) but I would like players to have the ability to select their own locations."  Option (a):
   the player picks a folder for a patched copy, and the game keeps making LDW\<exe name> inside it.

   WHAT.  VvfpStartup, called first by "VVFP Startup.dll" before every other companion and before WinMain, reads
   "VVFP Save Folder.txt" (native/shared/save_root.h).  With a save root set it hot-patches shell32's
   SHGetFolderPathA/W and SHGetSpecialFolderPathA/W for the whole process, so every Documents lookup -- the game's
   own SavePath (SHGetSpecialFolderPathA(NULL, buffer, CSIDL_PERSONAL, TRUE) in all five games) and every
   companion's -- answers the save root.  Everything else (another CSIDL, another user's token) goes to Windows.
   With no file, an empty folder=, or an unusable file, nothing is patched: the stock behavior, byte for byte.

   ONE ANSWER FOR EVERY CALLER.  The game asks with the ANSI API and companions mostly with the wide one; both must
   name the same folder, or the game's saves and the companions' logs would part.  So each lookup first decides
   whether the root can be used at all:
     * the folder exists, or is made now with its missing parents (the stock game re-makes a missing save folder;
       the owner: "it remakes the folder with new saves in it like the stock game does now"), and
     * the ANSI API can spell it: exactly in the ANSI code page (no best-fit letters), or as its 8.3 short name.
   When it can, the wide API answers the root as picked and the ANSI API its ANSI spelling; when it cannot (a
   missing drive, a folder that cannot be made, a non-ANSI name on a volume without short names), both go to
   Windows and the game saves in Documents, exactly as the stock game would, with no notice.  Only when Windows
   cannot report Documents either (the stock game would then save in its install folder) is the player told once.

   HOW.  32-bit system functions begin with the hot-patch point "mov edi, edi" after five bytes of padding: the
   padding becomes "jmp handler" and the two bytes "jmp $-5"; the original is entered past them (the same technique
   as native/shared/harness_redirect_documents.h).  All four are checked first and patched only all together;
   anything else at an entry leaves all four alone.  Nothing is ever written to the executable.

   Kernel32 only, besides shell32's own functions found with GetProcAddress. */
#include <windows.h>
#include "../shared/patcher_files.h"
#include "../shared/save_root.h"

#define CSIDL_PERSONAL_ID 0x0005
#define CSIDL_FLAG_MASK_ID 0xFF00

typedef HRESULT(WINAPI *folder_a_fn)(HWND, int, HANDLE, DWORD, LPSTR);
typedef HRESULT(WINAPI *folder_w_fn)(HWND, int, HANDLE, DWORD, LPWSTR);
typedef BOOL(WINAPI *special_a_fn)(HWND, LPSTR, int, BOOL);
typedef BOOL(WINAPI *special_w_fn)(HWND, LPWSTR, int, BOOL);

static folder_a_fn real_folder_a;
static folder_w_fn real_folder_w;
static special_a_fn real_special_a;
static special_w_fn real_special_w;

static wchar_t save_root[MAX_PATH];
static int installed;

/* Make `path` and its missing parents (a drive root or a share is never made).  1 when it is a folder now. */
static int make_folder(const wchar_t *path) {
    wchar_t part[MAX_PATH];
    int n = lstrlenW(path);
    int i;
    int start;
    DWORD attributes = GetFileAttributesW(path);
    if (attributes != INVALID_FILE_ATTRIBUTES) {
        return (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
    }
    if (n >= MAX_PATH) {
        return 0;
    }
    lstrcpynW(part, path, MAX_PATH);
    if (part[0] == L'\\' && part[1] == L'\\') {
        /* \\server\share\ is never made: start after the share's name */
        int slashes = 0;
        for (start = 2; start < n; ++start) {
            if (part[start] == L'\\' && ++slashes == 2) {
                break;
            }
        }
        ++start;
    } else {
        start = 3;                 /* after "X:\" */
    }
    for (i = start; i <= n; ++i) {
        if (i == n || part[i] == L'\\') {
            wchar_t saved = part[i];
            part[i] = L'\0';
            if (!CreateDirectoryW(part, NULL) && GetLastError() != ERROR_ALREADY_EXISTS) {
                part[i] = saved;
                break;
            }
            part[i] = saved;
        }
    }
    attributes = GetFileAttributesW(path);
    return attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

/* The root's ANSI spelling: exact, else its 8.3 short name spelled exactly.  1 when there is one. */
static int ansi_spelling(const wchar_t *root, char *out) {
    wchar_t short_name[MAX_PATH];
    BOOL lost = FALSE;
    DWORD n;
    if (WideCharToMultiByte(CP_ACP, WC_NO_BEST_FIT_CHARS, root, -1, out, MAX_PATH, NULL, &lost) > 0 && !lost) {
        return 1;
    }
    n = GetShortPathNameW(root, short_name, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        return 0;
    }
    lost = FALSE;
    return WideCharToMultiByte(CP_ACP, WC_NO_BEST_FIT_CHARS, short_name, -1, out, MAX_PATH, NULL, &lost) > 0
        && !lost;
}

/* Whether this lookup is answered with the root: the player's Documents (no other user's token), and a root that
   exists (or was just made) and that the ANSI API can spell.  `ansi` receives that spelling. */
static int use_root(int csidl, HANDLE token, char *ansi) {
    if ((csidl & ~CSIDL_FLAG_MASK_ID) != CSIDL_PERSONAL_ID || (token != NULL && token != (HANDLE)-1)) {
        return 0;
    }
    return make_folder(save_root) && ansi_spelling(save_root, ansi);
}

static HRESULT WINAPI folder_a(HWND window, int csidl, HANDLE token, DWORD flags, LPSTR out) {
    char ansi[MAX_PATH];
    if (out != NULL && use_root(csidl, token, ansi)) {
        lstrcpynA(out, ansi, MAX_PATH);
        return S_OK;
    }
    return real_folder_a(window, csidl, token, flags, out);
}

static HRESULT WINAPI folder_w(HWND window, int csidl, HANDLE token, DWORD flags, LPWSTR out) {
    char ansi[MAX_PATH];
    if (out != NULL && use_root(csidl, token, ansi)) {
        lstrcpynW(out, save_root, MAX_PATH);
        return S_OK;
    }
    return real_folder_w(window, csidl, token, flags, out);
}

static BOOL WINAPI special_a(HWND window, LPSTR out, int csidl, BOOL create) {
    char ansi[MAX_PATH];
    if (out != NULL && use_root(csidl, NULL, ansi)) {
        lstrcpynA(out, ansi, MAX_PATH);
        return TRUE;
    }
    return real_special_a(window, out, csidl, create);
}

static BOOL WINAPI special_w(HWND window, LPWSTR out, int csidl, BOOL create) {
    char ansi[MAX_PATH];
    if (out != NULL && use_root(csidl, NULL, ansi)) {
        lstrcpynW(out, save_root, MAX_PATH);
        return TRUE;
    }
    return real_special_w(window, out, csidl, create);
}

/* The entry of shell32's `name` when it can be hot-patched (or already was, to this handler); NULL otherwise. */
static unsigned char *patch_point(HMODULE shell, const char *name, void *handler) {
    unsigned char *f = (unsigned char *)GetProcAddress(shell, name);
    int k;
    if (f == NULL) {
        return NULL;
    }
    if (f[0] == 0xEB && f[1] == 0xF9 && f[-5] == 0xE9
        && f + *(LONG *)(f - 4) == (unsigned char *)handler) {
        return f;                  /* this companion patched it already */
    }
    if (f[0] != 0x8B || f[1] != 0xFF) {
        return NULL;
    }
    for (k = 1; k <= 5; ++k) {
        if (f[-k] != 0xCC && f[-k] != 0x90) {
            return NULL;
        }
    }
    return f;
}

static void patch(unsigned char *f, void *handler) {
    DWORD old;
    if (f[0] == 0xEB) {
        return;
    }
    if (!VirtualProtect(f - 5, 7, PAGE_EXECUTE_READWRITE, &old)) {
        return;
    }
    f[-5] = 0xE9;
    *(LONG *)(f - 4) = (LONG)((unsigned char *)handler - f);
    *(volatile WORD *)f = 0xF9EB;
    VirtualProtect(f - 5, 7, old, &old);
    FlushInstructionCache(GetCurrentProcess(), f - 5, 7);
}

/* Read the choice; with a save root, patch all four functions or none.  1 when the root is in effect. */
static int install(void) {
    static const char *const names[4] = {
        "SHGetFolderPathA", "SHGetFolderPathW", "SHGetSpecialFolderPathA", "SHGetSpecialFolderPathW",
    };
    void *const handlers[4] = {(void *)folder_a, (void *)folder_w, (void *)special_a, (void *)special_w};
    unsigned char *points[4];
    wchar_t choice[VVFP_PATCHER_FILES_PATH_CAP];
    HMODULE shell;
    int i;
    if (installed) {
        return 1;
    }
    if (vvfp_patcher_file_path_w(choice, VVFP_PATCHER_FILES_PATH_CAP, VV_SAVE_ROOT_FILE) == 0
        || vv_save_root_read(choice, save_root) != VV_SAVE_ROOT_SET) {
        return 0;
    }
    shell = LoadLibraryExW(L"shell32.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (shell == NULL) {
        shell = LoadLibraryW(L"shell32.dll");     /* before the KB2533623 search flags */
    }
    if (shell == NULL) {
        return 0;
    }
    for (i = 0; i < 4; ++i) {
        points[i] = patch_point(shell, names[i], handlers[i]);
        if (points[i] == NULL) {
            return 0;
        }
    }
    /* The originals are entered past the two patched bytes. */
    real_folder_a = (folder_a_fn)(points[0] + 2);
    real_folder_w = (folder_w_fn)(points[1] + 2);
    real_special_a = (special_a_fn)(points[2] + 2);
    real_special_w = (special_w_fn)(points[3] + 2);
    for (i = 0; i < 4; ++i) {
        patch(points[i], handlers[i]);
    }
    installed = 1;
    return 1;
}

typedef int(WINAPI *message_box_fn)(HWND, LPCWSTR, LPCWSTR, UINT);

/* The one notice (the main VV chat, 2026-12-11): a save root that cannot be reached is handled like the stock game,
   silently, by saving in Documents.  Only when Windows cannot report Documents either -- so the stock game would
   quietly save in its own install folder -- is the player told, once, at start. */
static void notice_if_install_folder(void) {
    char ansi[MAX_PATH];
    wchar_t documents[MAX_PATH];
    wchar_t text[MAX_PATH + 320];
    HMODULE user;
    message_box_fn message_box;
    if (use_root(CSIDL_PERSONAL_ID, NULL, ansi)) {
        return;
    }
    documents[0] = L'\0';
    if (real_special_w(NULL, documents, CSIDL_PERSONAL_ID, FALSE) && documents[0] != L'\0') {
        return;
    }
    user = LoadLibraryExW(L"user32.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (user == NULL) {
        user = LoadLibraryW(L"user32.dll");
    }
    message_box = user != NULL ? (message_box_fn)GetProcAddress(user, "MessageBoxW") : NULL;
    if (message_box == NULL) {
        return;
    }
    lstrcpyW(text, L"The save folder chosen for this game cannot be reached:\n\n");
    lstrcatW(text, save_root);
    lstrcatW(text, L"\n\nWindows did not report a Documents folder either, so this time the game saves in its own "
                   L"folder, as the unpatched game would. Connect the drive, or choose another save folder in the "
                   L"Virtual Villagers Fun Patcher.");
    message_box(NULL, text, L"Save Folder", MB_OK | MB_ICONWARNING | MB_SETFOREGROUND);
}

/* Called by VVFP Startup.dll first, before every other companion and before WinMain. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)game;
    (void)shipped;
    __try {
        if (install()) {
            notice_if_install_folder();
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
