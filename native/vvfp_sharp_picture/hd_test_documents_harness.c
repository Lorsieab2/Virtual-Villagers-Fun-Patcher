/* Harness for the TEST build's Documents redirect (hd_test.h): with VVFP_TEST_DOCUMENTS set, nothing a run writes
   lands outside the test Documents -- for the WHOLE process, not only the game's own imports.

   On 2026-12-12 a live run with Story / Cheat Upgrades wrote its Story Purchases file into the real Documents\LDW:
   the redirect then replaced only the game executable's SHGetSpecialFolderPathA import, and the Story Purchases
   path (native/shared/paid_purchases.h) asks shell32's SHGetFolderPathA through its own.

     hd_test_documents_harness.exe "<VVFP Sharp Picture.test.dll>" off
         VVFP_TEST_DOCUMENTS unset: VvfpStartup patches nothing; Documents is Windows' own.
     hd_test_documents_harness.exe "<VVFP Sharp Picture.test.dll>" on "<test Documents>"
         VVFP_TEST_DOCUMENTS set: after VvfpStartup, each of shell32's eight Documents lookups -- called through
         shell32 itself, and through this harness's own import as a companion calls it -- answers the test
         Documents; another folder is still Windows' own; the Story Purchases file that leaked is made by
         paid_purchases.h's own path code and lands inside the test Documents; and "<real Documents>\LDW\<this
         exe's name>" is never made.

   Writes nothing outside the test Documents.  Prints ALL PASSED and exits 0 when every check passes. */
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <string.h>
#include "../shared/paid_purchases.h"

typedef void(__stdcall *startup_fn)(int, unsigned int);
typedef int(__stdcall *state_fn)(void);
typedef HRESULT(WINAPI *folder_a_fn)(HWND, int, HANDLE, DWORD, LPSTR);
typedef HRESULT(WINAPI *folder_w_fn)(HWND, int, HANDLE, DWORD, LPWSTR);
typedef BOOL(WINAPI *special_a_fn)(HWND, LPSTR, int, BOOL);
typedef BOOL(WINAPI *special_w_fn)(HWND, LPWSTR, int, BOOL);
typedef HRESULT(WINAPI *known_path_fn)(const GUID *, DWORD, HANDLE, PWSTR *);
typedef HRESULT(WINAPI *known_list_fn)(const GUID *, DWORD, HANDLE, void **);
typedef HRESULT(WINAPI *special_location_fn)(HWND, int, void **);
typedef HRESULT(WINAPI *folder_location_fn)(HWND, int, HANDLE, DWORD, void **);
typedef BOOL(WINAPI *path_from_list_fn)(const void *, LPWSTR);

static const GUID documents_id = {0xFDD39AD0, 0x238F, 0x46AF, {0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7}};
static int failures;

static void check(int ok, const char *what) {
    printf("%s %s\n", ok ? "ok  " : "FAIL", what);
    if (!ok) {
        ++failures;
    }
}

static int same_w(const wchar_t *a, const wchar_t *b) {
    return lstrcmpiW(a, b) == 0;
}

/* "<real Documents>\LDW\<this exe's name>", read before anything is redirected. */
static void ldw_tree(const wchar_t *docs, wchar_t *out) {
    wchar_t exe[MAX_PATH];
    wchar_t *base, *dot;
    GetModuleFileNameW(NULL, exe, MAX_PATH);
    base = wcsrchr(exe, L'\\');
    base = base != NULL ? base + 1 : exe;
    dot = wcsrchr(base, L'.');
    if (dot != NULL) {
        *dot = L'\0';
    }
    _snwprintf(out, MAX_PATH, L"%ls\\LDW\\%ls", docs, base);
    out[MAX_PATH - 1] = 0;
}

static int exists_w(const wchar_t *path) {
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

/* The path of an item ID list (freed here). */
static int list_path(HMODULE shell, void *list, wchar_t *out) {
    path_from_list_fn from = (path_from_list_fn)(void *)GetProcAddress(shell, "SHGetPathFromIDListW");
    int ok = list != NULL && from != NULL && from(list, out);
    if (list != NULL) {
        CoTaskMemFree(list);
    }
    return ok;
}

int main(int argc, char **argv) {
    wchar_t real_docs[MAX_PATH], real_tree[MAX_PATH], test_w[MAX_PATH], got[MAX_PATH];
    char got_a[MAX_PATH], path[MAX_PATH];
    HMODULE shell, dll;
    startup_fn startup;
    state_fn state;
    int on, tree_before;
    if (argc < 3 || (strcmp(argv[2], "on") == 0 && argc < 4)) {
        printf("usage: hd_test_documents_harness <test dll> off | on <test Documents>\n");
        return 2;
    }
    on = strcmp(argv[2], "on") == 0;
    shell = LoadLibraryW(L"shell32.dll");
    if (shell == NULL || FAILED(SHGetFolderPathW(NULL, CSIDL_PERSONAL, NULL, 0, real_docs))) {
        printf("FAIL: the real Documents could not be read\n");
        return 1;
    }
    ldw_tree(real_docs, real_tree);
    tree_before = exists_w(real_tree);
    if (on) {
        SetEnvironmentVariableA("VVFP_TEST_DOCUMENTS", argv[3]);
        MultiByteToWideChar(CP_ACP, 0, argv[3], -1, test_w, MAX_PATH);
    } else {
        SetEnvironmentVariableA("VVFP_TEST_DOCUMENTS", NULL);
        lstrcpynW(test_w, real_docs, MAX_PATH);
    }
    dll = LoadLibraryA(argv[1]);
    startup = dll != NULL ? (startup_fn)(void *)GetProcAddress(dll, "VvfpStartup") : NULL;
    state = dll != NULL ? (state_fn)(void *)GetProcAddress(dll, "VvfpSharpPictureTestDocuments") : NULL;
    if (startup == NULL || state == NULL) {
        printf("FAIL: the test DLL or its exports could not be loaded\n");
        return 1;
    }
    startup(0, 0);      /* game 0: the picture's hooks are not put in; the redirect is, first */
    check(state() == on, on ? "the redirect is on" : "the redirect is off");
    if (!on) {
        const unsigned char *f = (const unsigned char *)(void *)GetProcAddress(shell, "SHGetFolderPathA");
        check(f != NULL && f[0] == 0x8B && f[1] == 0xFF, "shell32 untouched without VVFP_TEST_DOCUMENTS");
        check(SUCCEEDED(SHGetFolderPathW(NULL, CSIDL_PERSONAL, NULL, 0, got)) && same_w(got, real_docs),
              "Documents is Windows' own");
    } else {
        folder_a_fn folder_a = (folder_a_fn)(void *)GetProcAddress(shell, "SHGetFolderPathA");
        folder_w_fn folder_w = (folder_w_fn)(void *)GetProcAddress(shell, "SHGetFolderPathW");
        special_a_fn special_a = (special_a_fn)(void *)GetProcAddress(shell, "SHGetSpecialFolderPathA");
        special_w_fn special_w = (special_w_fn)(void *)GetProcAddress(shell, "SHGetSpecialFolderPathW");
        known_path_fn known_path = (known_path_fn)(void *)GetProcAddress(shell, "SHGetKnownFolderPath");
        known_list_fn known_list = (known_list_fn)(void *)GetProcAddress(shell, "SHGetKnownFolderIDList");
        special_location_fn special_location =
            (special_location_fn)(void *)GetProcAddress(shell, "SHGetSpecialFolderLocation");
        folder_location_fn folder_location = (folder_location_fn)(void *)GetProcAddress(shell, "SHGetFolderLocation");
        PWSTR known = NULL;
        void *list = NULL;
        HANDLE file;
        DWORD written;
        char test_a[MAX_PATH];
        lstrcpynA(test_a, argv[3], MAX_PATH);
        check(folder_a != NULL && SUCCEEDED(folder_a(NULL, CSIDL_PERSONAL, NULL, 0, got_a))
              && lstrcmpiA(got_a, test_a) == 0, "SHGetFolderPathA");
        check(folder_w != NULL && SUCCEEDED(folder_w(NULL, CSIDL_PERSONAL | CSIDL_FLAG_CREATE, NULL, 0, got))
              && same_w(got, test_w), "SHGetFolderPathW (with CSIDL_FLAG_CREATE)");
        check(special_a != NULL && special_a(NULL, got_a, CSIDL_PERSONAL, FALSE) && lstrcmpiA(got_a, test_a) == 0,
              "SHGetSpecialFolderPathA");
        check(special_w != NULL && special_w(NULL, got, CSIDL_PERSONAL, TRUE) && same_w(got, test_w),
              "SHGetSpecialFolderPathW");
        check(known_path != NULL && SUCCEEDED(known_path(&documents_id, 0, NULL, &known)) && known != NULL
              && same_w(known, test_w), "SHGetKnownFolderPath");
        if (known != NULL) {
            CoTaskMemFree(known);
        }
        check(known_list != NULL && SUCCEEDED(known_list(&documents_id, 0, NULL, &list)) && list_path(shell, list, got)
              && same_w(got, test_w), "SHGetKnownFolderIDList");
        list = NULL;
        check(special_location != NULL && SUCCEEDED(special_location(NULL, CSIDL_PERSONAL, &list))
              && list_path(shell, list, got) && same_w(got, test_w), "SHGetSpecialFolderLocation");
        list = NULL;
        check(folder_location != NULL && SUCCEEDED(folder_location(NULL, CSIDL_PERSONAL, NULL, 0, &list))
              && list_path(shell, list, got) && same_w(got, test_w), "SHGetFolderLocation");
        check(SUCCEEDED(SHGetFolderPathW(NULL, CSIDL_APPDATA, NULL, 0, got)) && !same_w(got, test_w),
              "another folder is still Windows' own");
        /* As a companion asks: through this module's own import, not the executable's. */
        check(SUCCEEDED(SHGetFolderPathA(NULL, CSIDL_PERSONAL, NULL, 0, got_a)) && lstrcmpiA(got_a, test_a) == 0,
              "a companion's own SHGetFolderPathA import");
        /* The file that leaked, made by paid_purchases.h's own path code. */
        check(vv_paid_named_path(5, 1, "Story Purchases", path, 1)
              && CompareStringA(LOCALE_INVARIANT, NORM_IGNORECASE, path, lstrlenA(test_a), test_a, lstrlenA(test_a))
                 == CSTR_EQUAL,
              "the Story Purchases path is inside the test Documents");
        file = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        check(file != INVALID_HANDLE_VALUE && WriteFile(file, "VVFP harness 16b", 16, &written, NULL) && written == 16,
              "the Story Purchases file is written");
        if (file != INVALID_HANDLE_VALUE) {
            CloseHandle(file);
        }
        printf("PATH %s\n", path);
    }
    check(tree_before || !exists_w(real_tree), "nothing was made under the real Documents\\LDW");
    if (failures == 0) {
        printf("ALL PASSED\n");
        return 0;
    }
    printf("%d failure(s)\n", failures);
    return 1;
}
