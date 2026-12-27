/* exe_stem.h -- the game's save folder name, cut from the executable's path exactly as the engine cuts it.

   Every game's SavePath (VV1 0x402930, VV2 0x402BC0, VV3 0x402CF0, VV4 0x403040, VV5 0x402FD0) takes
   GetModuleFileNameA, keeps what follows the LAST backslash, and ends it at the FIRST dot (strchr(name, '.')):
   "Virtual Villagers - Modded 1.5.exe" saves in Documents\LDW\"Virtual Villagers - Modded 1".  Companions used to
   cut at the last dot, so with a dot in the executable's name they looked in a folder the game never writes
   (docs/wip/custom-save-folder-plan.md, section 1).  Every companion and shared header that builds a path under
   LDW cuts the name here, and tests/test_exe_stem.py refuses any other cut.  src/vv_save_folder.py exe_stem is
   the same rule for the patcher.

   Header-only, file-static; no import. */
#ifndef VVFP_EXE_STEM_H
#define VVFP_EXE_STEM_H

#include <windows.h>

/* The file name in `path` (after its last backslash or slash), cut in place at its first dot.  Returns the name;
   `path` itself is shortened. */
static __inline char *vv_exe_stem_a(char *path) {
    char *name = path;
    char *p;
    for (p = path; *p != '\0'; ++p) {
        if (*p == '\\' || *p == '/') {
            name = p + 1;
        }
    }
    for (p = name; *p != '\0'; ++p) {
        if (*p == '.') {
            *p = '\0';
            break;
        }
    }
    return name;
}

static __inline wchar_t *vv_exe_stem_w(wchar_t *path) {
    wchar_t *name = path;
    wchar_t *p;
    for (p = path; *p != L'\0'; ++p) {
        if (*p == L'\\' || *p == L'/') {
            name = p + 1;
        }
    }
    for (p = name; *p != L'\0'; ++p) {
        if (*p == L'.') {
            *p = L'\0';
            break;
        }
    }
    return name;
}

/* The same without changing `path`: where the name starts, and its length up to the first dot. */
static __inline const char *vv_exe_stem_span_a(const char *path, int *length) {
    const char *name = path;
    const char *p;
    int n = 0;
    for (p = path; *p != '\0'; ++p) {
        if (*p == '\\' || *p == '/') {
            name = p + 1;
        }
    }
    while (name[n] != '\0' && name[n] != '.') {
        ++n;
    }
    *length = n;
    return name;
}

#endif /* VVFP_EXE_STEM_H */
