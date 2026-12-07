/* save_data_path.h -- the path of a companion's per-save file:

       <Documents>\LDW\<exe base name>\Virtual Villagers Fun Patcher\Save <S>\Data\<folder>\<file, %d the slot>

   built and MEASURED.  The companions that keep a file per save used to guess the room with a fixed slack
   (`lstrlen(docs) + lstrlen(exe base) + 160 >= MAX_PATH - reserve`) and refused the path when the guess was over.
   The guess was far bigger than any real file name, so a long Documents folder (OneDrive's
   "C:\Users\<name>\OneDrive\Documents") with a long executable name ("Virtual Villagers - New Believers - Modded
   256") was refused although its real path is about 175 characters: New Believers' Shrine to the Ancestors, Heathen
   Aging and Heathen Life never wrote a file there, and every Heathen grave was gone at the next load (the owner,
   2026-12-07: "why is my shrine to the ancestors suddenly empty???").

   Here the whole path is built in a buffer with room to spare and its real length is checked: it is used only when
   it and `reserve` more characters (sidecar_io.h's ".tmp" and set-aside names) fit in MAX_PATH.  `make` creates the
   folders on the way.  1 = `out` (MAX_PATH chars) holds the path; 0 = it does not fit or a part is missing. */
#ifndef VV_SAVE_DATA_PATH_H
#define VV_SAVE_DATA_PATH_H

#include <windows.h>
#include <shlobj.h>

/* The room an atomic sidecar write needs past its file's name: "<path>.unreadable-<ticks>-<n>" (sidecar_io.h). */
#define VV_SAVE_DATA_RESERVE ((int)sizeof(".unreadable-4294967295-999"))

/* The path from its parts: `docs` the Documents folder, `exe` the game's full executable path (its base name, the
   extension dropped, is the game's save folder under LDW).  No file system access except `make`'s folders. */
static int vv_save_data_path_from(const char *docs, const char *exe, int slot, const char *folder,
                                  const char *file, int reserve, int make, char *out) {
    char path[3 * MAX_PATH];
    const char *base = exe, *p, *dot = NULL;
    int docs_len, base_len, at, i, levels;
    char part[128];
    if (docs == NULL || exe == NULL || folder == NULL || file == NULL || out == NULL || slot < 1 || slot > 5
        || reserve < 0) {
        return 0;
    }
    for (p = exe; *p != '\0'; ++p) {
        if (*p == '\\' || *p == '/') {
            base = p + 1;
            dot = NULL;
        } else if (*p == '.') {
            dot = p;
        }
    }
    base_len = dot != NULL ? (int)(dot - base) : lstrlenA(base);
    docs_len = lstrlenA(docs);
    if (base_len <= 0 || docs_len <= 0 || docs_len >= MAX_PATH || base_len >= MAX_PATH
        || lstrlenA(folder) >= MAX_PATH || lstrlenA(file) >= (int)sizeof part - 12) {
        return 0;
    }
    /* Every part fits `path` (3 x MAX_PATH): docs, "\LDW\", the base, the fixed levels, the folder, the file. */
    lstrcpyA(path, docs);
    lstrcatA(path, "\\LDW\\");
    at = lstrlenA(path);
    for (i = 0; i < base_len; ++i) {
        path[at + i] = base[i];
    }
    path[at + base_len] = '\0';
    levels = lstrlenA(path);
    lstrcatA(path, "\\Virtual Villagers Fun Patcher");
    wsprintfA(part, "\\Save %d", slot);
    lstrcatA(path, part);
    lstrcatA(path, "\\Data\\");
    lstrcatA(path, folder);
    lstrcatA(path, "\\");
    wsprintfA(part, file, slot);
    lstrcatA(path, part);
    if (lstrlenA(path) + reserve >= MAX_PATH) {
        return 0;
    }
    if (make) {
        /* Each folder from the save folder down: "<base>", "...\Virtual Villagers Fun Patcher", "...\Save <S>",
           "...\Data", "...\<folder>" (the game made the LDW folder; an existing one is left as it is). */
        char *q;
        for (q = path + levels; *q != '\0'; ++q) {
            if (*q == '\\') {
                *q = '\0';
                CreateDirectoryA(path, NULL);
                *q = '\\';
            }
        }
    }
    lstrcpyA(out, path);
    return 1;
}

/* The path for this game: Documents (CSIDL_PERSONAL, which follows OneDrive) and the running executable. */
static int vv_save_data_path(int slot, const char *folder, const char *file, int reserve, int make, char *out) {
    char docs[MAX_PATH], exe[MAX_PATH];
    DWORD n;
    if (slot < 1 || slot > 5 || !SHGetSpecialFolderPathA(NULL, docs, CSIDL_PERSONAL, FALSE)) {
        return 0;
    }
    n = GetModuleFileNameA(NULL, exe, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        return 0;
    }
    return vv_save_data_path_from(docs, exe, slot, folder, file, reserve, make, out);
}

#endif /* VV_SAVE_DATA_PATH_H */
