/* Runtime harness for the Deaths and Unaccounted Villagers logs.  32-bit only.

   Drives the real "VVFP Parentage Export.dll" (WriteVillageRecord, and the
   EnsureParentageLogForVillage the population exporter calls after every
   save) in all five games' record geometry, against real files under
   Documents\LDW\<this exe's basename>\Virtual Villagers Fun Patcher Logs\,
   which harness_ldw_tree_begin() guarantees did not exist before the run
   and which the harness removes afterwards:

     1. With "VVFP Cause of Death.dll" in the patcher's folder, a village's
        first save creates its Deaths and Unaccounted Villagers logs, headed
        with the village, empty.
     2. A Death record is written in the same format in all five games: the
        numbered heading, the name, the caller's lines (age at death, cause,
        grave, epitaph), then head, body, likes and dislikes.  The Births and
        Conceptions log gets nothing.
     3. "Disappeared" and "Epitaph changed" go to the Deaths log unnumbered
        (an Epitaph changed record names a villager whose record is gone, so
        it is checked only for being readable); "Unaccounted <n>" goes to
        its own log, numbered, with the skills block.
     4. A record outside the game's villager table, or a kind out of range,
        is refused; an "Appearance changed" record goes to the Births and
        Conceptions log, unnumbered.
     5. A record before the village is known (no save yet) is held, then
        written under the village's header at the save.
     6. 256 Death records per file (Disappeared records not counted): the
        257th starts file 2, numbered on.
     7. Start Over (native/shared/save_reset.c, linked in) deletes that
        village's Deaths and Unaccounted Villagers logs and no other
        village's.
     8. Without "VVFP Cause of Death.dll" neither log is created.

   The statistics companion and the cause-of-death companion are detected by
   their files in "Virtual Villagers Fun Patcher Files" beside the
   executable, so the harness creates empty stand-ins there and removes them
   (and the folder) when done.

   Usage:  death_log_harness.exe "<path to VVFP Parentage Export.dll>"
   Exit code 0 when every check passes. */
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#include "village_identity.h"
#include "save_reset.h"
#include "../shared/harness_ldw_tree.h"
#include "../shared/custom_titles.h"
#include "../shared/village_changes_logged.h"   /* VillagerChangesLogged, for the Daily changes */

/* Each game's likes, dislikes and preference slot count, as the export DLL's
   layout table has them: a custom title's identity hashes them. */
static const struct { unsigned int likes, dislikes, slots; } PREFS[5] = {
    { 0x398, 0x3A8, 4 }, { 0x5F0, 0x6E8, 62 }, { 0xFB4, 0xFC0, 3 }, { 0x1E60, 0x1E6C, 3 },
    { 0x1F5C, 0x1F68, 3 },
};

/* Each game's sex field and skills (offset, count, float), the fields a
   custom title's looks are kept by (native/shared/custom_titles.h): the Story
   companion's adapters' off_sex, off_skills, skill_count and skills_float
   (story_c1.inc .. story_c5.inc), as the export DLL's layout table has them. */
static const struct { unsigned int sex, skills, skill_count; int skills_float; } LOOKS[5] = {
    { 0x350, 0x3BC, 5, 0 }, { 0x538, 0x7E4, 5, 0 }, { 0xDC8, 0xEAC, 5, 0 }, { 0x1B90, 0x1C5C, 5, 1 },
    { 0x1B90, 0x1C5C, 6, 1 },
};

static int failures;
#define CHECK(cond, ...) do { if (cond) { printf("  ok   " __VA_ARGS__); printf("\n"); } \
                              else { printf("  FAIL " __VA_ARGS__); printf("\n"); failures++; } } while (0)

typedef int (__stdcall *record_t)(int, int, const void *, int, const char *, const char *, int);
typedef int (__stdcall *ensure_village_t)(int, const char *, const void *);

enum { DEATH = 2, DISAPPEARED = 3, EPITAPH = 4, UNACCOUNTED = 5 };

/* Each game's record geometry, as the export DLL's own layout table has it. */
struct layout {
    int game;
    unsigned int stride, slots, base, active, age, head, body, name, name_cap;
};
static const struct layout LAYOUTS[5] = {
    { 1, 0x3D8,  256, 0,    0x28,   0x348,  0x360,  0x364,  0x370,  0x1C },
    { 2, 0xE48C, 256, 0,    0x30,   0x530,  0x548,  0x54C,  0x564,  0x18 },
    { 3, 0x1F8C, 150, 0x14, 0xF10,  0xDC4,  0xDF0,  0xDF4,  0xDD4,  0x19 },
    { 4, 0x2E3C, 150, 0x44, 0x1CC4, 0x1B8C, 0x1BB8, 0x1BBC, 0x1B9C, 0x19 },
    { 5, 0x2F44, 150, 0x48, 0x1CD4, 0x1B8C, 0x1BB8, 0x1BBC, 0x1B9C, 0x19 },
};

/* Where each game keeps its table, from the executable's base -- the DLL
   reads it there (parentage_export.c VILLAGER_TABLE), so the harness, linked
   at a fixed base with free memory above it (scripts/build_death_log_harness.ps1),
   puts its table at the same offset from its own base: VV1 and VV2 hold a
   pointer to it, VV3-VV5 the table itself. */
static const struct { unsigned int rva; int is_pointer; } TABLE[5] = {
    { 0x8B614u, 1 }, { 0x99F24u, 1 }, { 0x19E110u, 0 }, { 0x10E568u, 0 }, { 0x154148u, 0 },
};

static const struct layout *g;
static unsigned char *records;
static void *pointer_page;

/* WHERE EACH GAME KEEPS ITS SAVE MANAGER (native/shared/game_save_slot.h VV_GAME_SAVE_MANAGER): the DLL
   reads the loaded slot through the pointer at that fixed address (game_slot_now, village_files_slot).
   In this harness nothing put a game there, so the DLL read whatever this process happened to have at
   that address -- a heap block, a table page -- and on some runs took a stray value for the slot: the
   custom title checks (3b) then read another slot's titles file and five checks failed, depending only
   on where the process's allocations landed (seen under a parallel pytest run).  So each address is
   given its 64 KB region before anything else is allocated, holding NULL: "no save manager", the
   village named by its header, as in a game before its save manager exists. */
static const unsigned int SAVE_MANAGER_AT[6] = {
    0, 0x0048AEDCu, 0x004997BCu, 0x004B309Cu, 0x004CB51Cu, 0x004DACE0u
};
static int keep_save_managers_null(void) {
    int game;
    for (game = 1; game <= 5; ++game) {
        void *page = (void *)(uintptr_t)(SAVE_MANAGER_AT[game] & ~0xFFFFu);   /* its whole 64 KB region */
        MEMORY_BASIC_INFORMATION info;
        if (VirtualQuery(page, &info, sizeof info) == 0) return 0;
        if (info.State == MEM_FREE
            && VirtualAlloc(page, 0x10000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE) == NULL) {
            return 0;
        }
        if (VirtualQuery((void *)(uintptr_t)SAVE_MANAGER_AT[game], &info, sizeof info) == 0
            || info.State != MEM_COMMIT || info.AllocationBase != page || info.Protect != PAGE_READWRITE) {
            return 0;                     /* someone else's memory: never written */
        }
        *(void **)(uintptr_t)SAVE_MANAGER_AT[game] = NULL;
    }
    return 1;
}

/* A save manager's page `at` is in: kept for the whole run (keep_save_managers_null). */
static int is_manager_page(const void *at) {
    int game;
    for (game = 1; game <= 5; ++game) {
        if (((uintptr_t)at & ~0xFFFFu) == (SAVE_MANAGER_AT[game] & ~0xFFFFu)) return 1;
    }
    return 0;
}

static unsigned char *alloc_table(int game) {
    size_t size = g->base + (size_t)g->slots * g->stride;
    unsigned char *at = (unsigned char *)((uintptr_t)GetModuleHandleW(NULL) + TABLE[game - 1].rva);
    unsigned char *table;
    if (TABLE[game - 1].is_pointer) {
        /* The pointer's page first: a table allocated anywhere could land on it.  A New Home's and
           The Lost Children's pointers share a 64 KB region with their save managers', already committed:
           used as it is, never freed. */
        if (is_manager_page(at)) {
            pointer_page = NULL;
        } else {
            pointer_page = VirtualAlloc((void *)((uintptr_t)at & ~0xFFFu), 0x1000, MEM_RESERVE | MEM_COMMIT,
                                        PAGE_READWRITE);
        }
        table = (unsigned char *)VirtualAlloc(NULL, size, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
        if (table == NULL || (pointer_page == NULL && !is_manager_page(at))) return NULL;
        *(unsigned char **)at = table;
        return table;
    }
    table = (unsigned char *)VirtualAlloc((void *)((uintptr_t)at & ~0xFFFFu),
                                          size + ((uintptr_t)at & 0xFFFFu),
                                          MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    return table == NULL ? NULL : at;
}

static void free_table(int game) {
    if (TABLE[game - 1].is_pointer) {
        VirtualFree(*(unsigned char **)((uintptr_t)GetModuleHandleW(NULL) + TABLE[game - 1].rva), 0, MEM_RELEASE);
        if (pointer_page != NULL) VirtualFree(pointer_page, 0, MEM_RELEASE);
    } else {
        VirtualFree((void *)((uintptr_t)records & ~0xFFFFu), 0, MEM_RELEASE);
    }
}
static unsigned char *rec(int i) { return records + g->base + i * g->stride; }

static void villager(int i, const char *name, int age, int head, int body) {
    memset(rec(i), 0, g->stride);
    rec(i)[g->active] = 1;
    *(int *)(rec(i) + g->age) = age;
    *(int *)(rec(i) + g->head) = head;
    *(int *)(rec(i) + g->body) = body;
    strncpy((char *)rec(i) + g->name, name, g->name_cap - 1);
}

static char logs[MAX_PATH];   /* the older layout's "...\Virtual Villagers Fun Patcher Logs" */
static char own[MAX_PATH];    /* "...\Virtual Villagers Fun Patcher", each save's own folder */
static char exe_dir[MAX_PATH];
/* "<exe_dir>\Virtual Villagers Fun Patcher Files": where the companions are
   looked for, as in a patched game (native/shared/patcher_files.h). */
static char files_dir[MAX_PATH];
static HMODULE dll;
static HMODULE g_skin_stub;   /* argv[2]: a stand-in "VVFP Skin Tones.dll" (section 3d), or NULL */

/* Whether `needle` is in the record that starts at `at` (up to its blank line), not in a later one. */
static int in_record(const char *at, const char *needle) {
    const char *end = at != NULL ? strstr(at, "\r\n\r\n") : NULL;
    const char *found = at != NULL ? strstr(at, needle) : NULL;
    return found != NULL && (end == NULL || found < end);
}
static record_t write_record;
static ensure_village_t ensure_village;
static const char *dll_path;

static int locate(void) {
    char docs[MAX_PATH], exe[MAX_PATH], *base, *dot;
    if (!SHGetSpecialFolderPathA(NULL, docs, CSIDL_PERSONAL, FALSE)) return 0;
    if (GetModuleFileNameA(NULL, exe, MAX_PATH) == 0) return 0;
    base = strrchr(exe, '\\');
    if (base == NULL) return 0;
    lstrcpynA(exe_dir, exe, (int)(base - exe) + 1);
    _snprintf(files_dir, MAX_PATH, "%s\\Virtual Villagers Fun Patcher Files", exe_dir);
    files_dir[MAX_PATH - 1] = 0;
    ++base;
    dot = strrchr(base, '.');
    if (dot) *dot = 0;
    _snprintf(logs, MAX_PATH, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher Logs", docs, base);
    logs[MAX_PATH - 1] = 0;
    _snprintf(own, MAX_PATH, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher", docs, base);
    own[MAX_PATH - 1] = 0;
    return 1;
}

/* A slot's log folder: the save's own "...\Virtual Villagers Fun Patcher\Save <S>\Logs\<folder>"
   (native/shared/per_save.h) -- where a fresh village's logs are written.  Slot 0 is the shared
   folder older builds wrote ("...Logs\<folder>"). */
static void slot_folder(char *out, int slot, const char *folder) {
    if (slot == 0) {
        _snprintf(out, MAX_PATH, "%s\\%s", logs, folder);
    } else {
        _snprintf(out, MAX_PATH, "%s\\Save %d\\Logs\\%s", own, slot, folder);
    }
    out[MAX_PATH - 1] = 0;
}

static void empty_folder(const char *folder) {
    char pattern[MAX_PATH], path[MAX_PATH];
    WIN32_FIND_DATAA f;
    HANDLE h;
    _snprintf(pattern, MAX_PATH, "%s\\*.txt", folder);
    h = FindFirstFileA(pattern, &f);
    if (h != INVALID_HANDLE_VALUE) {
        do { _snprintf(path, MAX_PATH, "%s\\%s", folder, f.cFileName); DeleteFileA(path); }
        while (FindNextFileA(h, &f));
        FindClose(h);
    }
}

static void wipe(int remove_dirs) {
    static const char *const FOLDERS[4] = { "Deaths and Disappearances", "Unaccounted Villagers", "Births and Conceptions",
                                             "Deaths" /* the folder's older name (save_layout.h) */ };
    char sub[MAX_PATH], parent[MAX_PATH], *cut;
    int k, slot;
    /* The shared folders, then each slot's in the older layout ("...Logs\Save <S>\",
       native/shared/log_slot.h) and in the save's own folder ("...\Save <S>\Logs\", per_save.h). */
    for (slot = 0; slot <= 5; ++slot) {
        for (k = 0; k < 4; ++k) {
            if (slot == 0) {
                _snprintf(sub, MAX_PATH, "%s\\%s", logs, FOLDERS[k]);
            } else {
                _snprintf(sub, MAX_PATH, "%s\\Save %d\\%s", logs, slot, FOLDERS[k]);
            }
            empty_folder(sub);
            if (remove_dirs) RemoveDirectoryA(sub);
            if (slot > 0) {
                slot_folder(sub, slot, FOLDERS[k]);
                empty_folder(sub);
                if (remove_dirs) RemoveDirectoryA(sub);
            }
        }
        if (remove_dirs && slot > 0) {
            _snprintf(sub, MAX_PATH, "%s\\Save %d", logs, slot);
            RemoveDirectoryA(sub);
            _snprintf(sub, MAX_PATH, "%s\\Save %d\\Logs", own, slot);
            RemoveDirectoryA(sub);
            _snprintf(sub, MAX_PATH, "%s\\Save %d", own, slot);
            RemoveDirectoryA(sub);   /* only when empty: its Data folder is the companions' */
        }
    }
    if (remove_dirs) {
        RemoveDirectoryA(own);
        RemoveDirectoryA(logs);
        lstrcpyA(parent, logs);
        cut = strrchr(parent, '\\');
        if (cut) { *cut = 0; RemoveDirectoryA(parent); }
    }
}

static void stand_in(const char *name, int present) {
    char path[MAX_PATH];
    _snprintf(path, MAX_PATH, "%s\\%s", files_dir, name);
    path[MAX_PATH - 1] = 0;
    if (present) {
        HANDLE h;
        CreateDirectoryA(files_dir, NULL);
        h = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
        if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
    } else {
        DeleteFileA(path);
    }
}

static void load(void) {
    dll = LoadLibraryA(dll_path);
    if (dll == NULL) { printf("cannot load %s\n", dll_path); exit(2); }
    write_record = (record_t)GetProcAddress(dll, "WriteVillageRecord");
    ensure_village = (ensure_village_t)GetProcAddress(dll, "EnsureParentageLogForVillage");
    if (write_record == NULL || ensure_village == NULL) { printf("missing exports\n"); exit(2); }
}

static char text[1 << 17];
/* One folder per save slot (native/shared/per_save.h): the village "(Save <S>)" is logged in
   "...\Virtual Villagers Fun Patcher\Save <S>\Logs\<folder>"; slot 0 reads the shared folder older
   builds wrote.  `cur_slot` is the slot read_log looks in: the harness village is "(Save 1)". */
static int cur_slot = 1;
static int read_log_in(int slot, const char *folder, const char *stem, int game, int number) {
    char path[MAX_PATH], dir[MAX_PATH];
    FILE *f;
    size_t n;
    slot_folder(dir, slot, folder);
    _snprintf(path, MAX_PATH, "%s\\Virtual Villagers %d %s %d.txt", dir, game, stem, number);
    path[MAX_PATH - 1] = 0;
    f = fopen(path, "rb");
    if (f == NULL) { text[0] = 0; return 0; }
    n = fread(text, 1, sizeof text - 1, f);
    text[n] = 0;
    fclose(f);
    return 1;
}
static int read_log(const char *folder, const char *stem, int game, int number) {
    return read_log_in(cur_slot, folder, stem, game, number);
}
static int read_deaths(int game, int number) { return read_log("Deaths and Disappearances", "Deaths Log", game, number); }
static int read_unaccounted(int game, int number) {
    return read_log("Unaccounted Villagers", "Unaccounted Villagers Log", game, number);
}

static int births_mention_death(int game) {
    char path[MAX_PATH], dir[MAX_PATH], buf[4096];
    FILE *f;
    size_t n;
    slot_folder(dir, 1, "Births and Conceptions");
    _snprintf(path, MAX_PATH, "%s\\Virtual Villagers %d Births and Conceptions Log 1.txt", dir, game);
    f = fopen(path, "rb");
    if (f == NULL) return 0;
    n = fread(buf, 1, sizeof buf - 1, f);
    buf[n] = 0;
    fclose(f);
    return strstr(buf, "Death") != NULL || strstr(buf, "Unaccounted") != NULL;
}

/* The text of a record up to (not including) its "  Likes:" line. */
static void head_of(const char *at, char *out, int size) {
    const char *end = strstr(at, "  Likes:");
    int n = end != NULL ? (int)(end - at) : (int)strlen(at);
    if (n >= size) n = size - 1;
    memcpy(out, at, (size_t)n);
    out[n] = 0;
}

/* Replace the titles file with `count` entries; 1 when it was written whole. */
static int put_titles(const char *path, int game, const vv_custom_title *entries, int count) {
    static unsigned char blob[VV_TITLES_FILE_MAX];
    DWORD size = vv_titles_serialise(game, entries, count, blob), put = 0;
    HANDLE h = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    if (h != INVALID_HANDLE_VALUE) { WriteFile(h, blob, size, &put, NULL); CloseHandle(h); }
    return put == size;
}

/* One skill of record `i` (or of stored looks), as the game keeps it: an int, or a float. */
static unsigned int skill_raw(int game, int value) {
    if (LOOKS[game - 1].skills_float) {
        float f = (float)value;
        unsigned int raw;
        memcpy(&raw, &f, sizeof raw);
        return raw;
    }
    return (unsigned int)value;
}

/* A bound entry for record `index` whose looks are known: the record's head,
   body and sex now, an age and every skill no higher than `age` / `skill`. */
static vv_custom_title known_entry(int game, unsigned int index, unsigned int fingerprint, int age,
                                   int head, int body, int skill, const char *title) {
    vv_custom_title e;
    unsigned int k;
    memset(&e, 0, sizeof e);
    e.index = index;
    e.fingerprint = fingerprint;
    e.flags = VV_TITLE_KNOWN;
    e.looks.age = age;
    e.looks.head = head;
    e.looks.body = body;
    e.looks.sex = 0;
    for (k = 0; k < LOOKS[game - 1].skill_count; ++k) {
        e.looks.skills[k] = skill_raw(game, skill);
    }
    lstrcpynA(e.title, title, VV_TITLE_BYTES);
    return e;
}

#define VILLAGE "Village: Harness Tribe (Save 1)\n"
#define OTHER   "Village: Other Tribe (Save 2)\n"
#define BURIED "  Age at death: 1234\n  Cause of death: Old age\n  Grave: Master Builder\n  Epitaph: Inspired Architect\n"
#define UNBURIED "  Age at death: 300\n  Cause of death: Unknown causes\n  Grave: no grave (never buried: the game removed the body)\n  Epitaph: (none)\n"

/* The save managers' addresses lie where this process's own heap is made (its low addresses; the
   harness is linked at 0x30000000 to keep them free for the tables, but the loader's heap takes them),
   so their pages are taken in a child: this harness starts itself again suspended -- before the
   loader has made any heap -- gives each address its zeroed page there, and lets it run.  The parent
   only waits and passes the child's exit code on.  -1: the child could not be made. */
#define HARNESS_CHILD_FLAG "VVFP_DEATH_LOG_HARNESS_CHILD"
static int run_as_child(void) {
    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    DWORD code = 2;
    int game;
    char *line = GetCommandLineA();
    char *copy;
    if (GetEnvironmentVariableA(HARNESS_CHILD_FLAG, NULL, 0) > 0) {
        return 0;                                       /* this is the child */
    }
    SetEnvironmentVariableA(HARNESS_CHILD_FLAG, "1");
    fflush(stdout);                                     /* nothing buffered is printed twice */
    copy = _strdup(line);
    memset(&si, 0, sizeof si);
    si.cb = sizeof si;
    if (copy == NULL || !CreateProcessA(NULL, copy, NULL, NULL, TRUE, CREATE_SUSPENDED, NULL, NULL, &si, &pi)) {
        return -1;
    }
    for (game = 1; game <= 5; ++game) {
        void *page = (void *)(uintptr_t)(SAVE_MANAGER_AT[game] & ~0xFFFFu);
        MEMORY_BASIC_INFORMATION info;
        if (VirtualQueryEx(pi.hProcess, page, &info, sizeof info) != 0 && info.State == MEM_FREE) {
            VirtualAllocEx(pi.hProcess, page, 0x10000, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);   /* zeroed */
        }
    }
    ResumeThread(pi.hThread);
    WaitForSingleObject(pi.hProcess, INFINITE);
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    free(copy);
    exit((int)code);
}

int main(int argc, char **argv) {
    harness_ldw_tree_begin();   /* a throwaway Documents of this process's own; leaves its LDW as it found it */
    /* The parent and the child each have their own throwaway Documents (and so their own harness lock,
       which is keyed to it): the child runs while the parent waits. */
    if (run_as_child() < 0) {
        printf("cannot start the harness again with the save-manager pages; not running\n");
        return 2;
    }
    if (!keep_save_managers_null()) {   /* the child: each address holds NULL in a page of its own */
        printf("cannot give the games' save-manager addresses a page of their own; not running\n");
        return 2;
    }
    char expected[512];
    char record_text[5][512];
    int game;

    if (argc < 2) { printf("usage: death_log_harness <dll>\n"); return 2; }
    dll_path = argv[1];
    if (!locate()) return 2;
    if (argc >= 3) {
        g_skin_stub = LoadLibraryA(argv[2]);
        CHECK(g_skin_stub != NULL, "the stand-in skin tones companion is loaded");
    }
    stand_in("VVFP Statistics Export.dll", 1);
    stand_in("VVFP Cause of Death.dll", 1);

    for (game = 1; game <= 5; ++game) {
        g = &LAYOUTS[game - 1];
        printf("Virtual Villagers %d\n", game);
        records = alloc_table(game);
        if (records == NULL) {
            MEMORY_BASIC_INFORMATION info;
            VirtualQuery((void *)((uintptr_t)GetModuleHandleW(NULL) + TABLE[game - 1].rva), &info, sizeof info);
            printf("cannot place the table at the game's address (error %lu; region %p state %lx)\n",
                   GetLastError(), info.AllocationBase, info.State);
            return 2;
        }
        villager(0, "Ana", 600, 3, 4);
        villager(1, "Bonedry", 1234, 7, 9);
        villager(2, "Cala", 300, 1, 2);
        load();

        /* 5 first: a record before any save is held. */
        CHECK(write_record(game, DEATH, rec(2), 1, UNBURIED, NULL, 1) == 1,
              "a death before the first save is accepted");
        CHECK(!read_deaths(game, 1), "...and held: nothing on disk yet");

        /* 1: the first save creates both logs and files the held record. */
        vv_village_publish(VILLAGE);
        CHECK(ensure_village(game, VILLAGE, records) == 1, "the save ensures the logs");
        CHECK(read_unaccounted(game, 1) && strcmp(text, "Village: Harness Tribe (Save 1)\r\n") == 0,
              "the Unaccounted Villagers log exists after the save, headed and empty");
        CHECK(read_deaths(game, 1), "the Deaths log exists after the save");
        _snprintf(expected, sizeof expected,
                  "Village: Harness Tribe (Save 1)\r\n"
                  "Death 1\r\n  Name: Cala\r\n  Age at death: 300\r\n  Cause of death: Unknown causes\r\n"
                  "  Grave: no grave (never buried: the game removed the body)\r\n  Epitaph: (none)\r\n"
                  "  Head: 1\r\n  Body: 2\r\n  Likes: ");
        CHECK(strncmp(text, expected, strlen(expected)) == 0, "the held death is written under the village header");

        /* 2: a death once the village is known. */
        CHECK(write_record(game, DEATH, rec(1), 1, BURIED, NULL, 1) == 1, "a death is written");
        read_deaths(game, 1);
        {
            const char *at = strstr(text, "Death 2\r\n");
            CHECK(at != NULL, "numbered on: Death 2");
            if (at != NULL) {
                head_of(at, record_text[game - 1], 512);
                CHECK(strcmp(record_text[game - 1],
                             "Death 2\r\n  Name: Bonedry\r\n  Age at death: 1234\r\n  Cause of death: Old age\r\n"
                             "  Grave: Master Builder\r\n  Epitaph: Inspired Architect\r\n"
                             "  Head: 7\r\n  Body: 9\r\n") == 0,
                      "name, age in the game's units, cause, grave, epitaph, head, body");
                CHECK(strstr(at, "  Dislikes: ") != NULL && strstr(at, "  Skills:") == NULL,
                      "likes and dislikes, no skills block");
            }
        }
        CHECK(!births_mention_death(game), "the Births and Conceptions log has none of these records");

        /* 3: the unnumbered kinds and the Unaccounted log. */
        CHECK(write_record(game, DISAPPEARED, rec(0), 1, "  Age: 600\n  What happened: Swept away by The Tsunami\n",
                           NULL, 1) == 1, "a Disappeared record is written");
        {
            /* A whole record's worth, as the companion's own copy is. */
            unsigned char *scratch = (unsigned char *)VirtualAlloc(NULL, g->stride, MEM_RESERVE | MEM_COMMIT,
                                                                   PAGE_READWRITE);
            strncpy((char *)scratch + g->name, "Ancestor", g->name_cap - 1);
            CHECK(write_record(game, EPITAPH, scratch, 0,
                               "  Age at death: 1300\n  Grave: Untrained\n  Old epitaph: Respected Citizen\n"
                               "  New epitaph: Loved\n", NULL, 0) == 1,
                  "an Epitaph changed record from a rebuilt copy is written");
            CHECK(write_record(game, UNACCOUNTED, scratch, 0, "  What: Left the village with no Death or Disappeared record\n",
                               "  Record: 4\n", 2) == 1, "an Unaccounted record is written");
            VirtualFree(scratch, 0, MEM_RELEASE);
        }
        read_deaths(game, 1);
        CHECK(strstr(text, "\r\nDisappeared\r\n  Name: Ana\r\n  Age: 600\r\n  What happened: Swept away by The Tsunami\r\n"
                           "  Head: 3\r\n") != NULL, "Disappeared: unnumbered, name, age, what happened, identity");
        CHECK(strstr(text, "\r\nEpitaph changed\r\n  Name: Ancestor\r\n  Age at death: 1300\r\n  Grave: Untrained\r\n"
                           "  Old epitaph: Respected Citizen\r\n  New epitaph: Loved\r\n\r\n") != NULL,
              "Epitaph changed: unnumbered, the name and both texts only");
        CHECK(strstr(text, "Death 3") == NULL, "neither is numbered as a death");
        CHECK(read_unaccounted(game, 1)
              && strstr(text, "Unaccounted 1\r\n  Name: Ancestor\r\n  What: Left the village with no Death or Disappeared record\r\n"
                              "  Head: 0\r\n") != NULL
              && strstr(text, "  Skills:\r\n") != NULL && strstr(text, "  Record: 4\r\n\r\n") != NULL,
              "Unaccounted 1 in its own log, with the skills block and the caller's lines");

        /* 3a: a villager who passes away or disappears keeps their parents in the record (the owner,
               2026-10-20: "make room for their parents in all 5 games"): The Lost Children to New
               Believers read them from the record the game frees afterwards, name, head and body, as
               the Village History prints them for the living.  A New Home's come from the Show Parents
               companion, which this harness does not load: nothing is made up without it. */
        {
            static const unsigned int PARENT[5][6] = {
                { 0, 0, 0, 0, 0, 0 },
                { 0x57D, 0x596, 0x5B0, 0x5B4, 0x5B8, 0x5BC },
                { 0xDF8, 0xE11, 0xE2C, 0xE30, 0xE34, 0xE38 },
                { 0x1BC0, 0x1BD9, 0x1BF4, 0x1BF8, 0x1BFC, 0x1C00 },
                { 0x1BC0, 0x1BD9, 0x1BF4, 0x1BF8, 0x1BFC, 0x1C00 },
            };
            const unsigned int *p = PARENT[game - 1];
            villager(4, "Pita", 200, 5, 6);
            if (game >= 2) {
                strcpy((char *)rec(4) + p[0], "Tane");
                strcpy((char *)rec(4) + p[1], "Rua");
                *(int *)(rec(4) + p[2]) = 11;
                *(int *)(rec(4) + p[3]) = 0;
                *(int *)(rec(4) + p[4]) = 13;
                *(int *)(rec(4) + p[5]) = 14;
            }
            CHECK(write_record(game, DISAPPEARED, rec(4), 1, "  Age: 200\n", NULL, 1) == 1,
                  "a Disappeared record of a villager with parents is written");
            read_deaths(game, 1);
            if (game >= 2) {
                CHECK(strstr(text, "\r\nDisappeared\r\n  Name: Pita\r\n") != NULL
                      && strstr(text, "  Parents:\r\n    Father: Tane\r\n      Head: 11\r\n      Body: 0\r\n"
                                      "    Mother: Rua\r\n      Head: 13\r\n      Body: 14\r\n\r\n") != NULL,
                      "...with the parents the game kept on the record, their heads and bodies");
                memset(rec(4) + p[1], 0, 8);
                villager(5, "Ruru", 220, 5, 6);
                strcpy((char *)rec(5) + p[0], "Tane");
                *(int *)(rec(5) + p[2]) = 11;
                *(int *)(rec(5) + p[3]) = 0;
                CHECK(write_record(game, DISAPPEARED, rec(5), 1, "  Age: 220\n", NULL, 1) == 1
                      && read_deaths(game, 1)
                      && strstr(text, "\r\nDisappeared\r\n  Name: Ruru\r\n") != NULL
                      && strstr(strstr(text, "  Name: Ruru\r\n"),
                                "  Parents:\r\n    Father: Tane\r\n      Head: 11\r\n      Body: 0\r\n\r\n") != NULL,
                      "...a parent the game never recorded is left out, never made up");
            } else {
                CHECK(strstr(strstr(text, "  Name: Pita\r\n") ? strstr(text, "  Name: Pita\r\n") : text,
                             "  Parents:") == NULL,
                      "...and A New Home without its Show Parents companion names none");
            }
            villager(6, "Founder", 900, 5, 6);
            CHECK(write_record(game, DISAPPEARED, rec(6), 1, "  Age: 900\n", NULL, 1) == 1
                  && read_deaths(game, 1) && strstr(text, "  Name: Founder\r\n") != NULL
                  && strstr(strstr(text, "  Name: Founder\r\n"), "  Parents:") == NULL,
                  "a villager with no recorded parents (a founder) gets no Parents block");
            memset(rec(4), 0, g->stride);
            memset(rec(5), 0, g->stride);
            memset(rec(6), 0, g->stride);
        }

        /* 3b: a custom title (Custom Titles - Save 1.dat, the village's slot)
           is printed under the name, for the one villager it belongs to. */
        {
            char titles_dir[MAX_PATH], titles_path[MAX_PATH], data_dir[MAX_PATH], *cut;
            static unsigned char blob[VV_TITLES_FILE_MAX];
            vv_custom_title entry;
            DWORD size, put = 0;
            HANDLE h;
            int game_index = game - 1;
            villager(3, "Hoani", 900, 5, 6);
            *(int *)(rec(3) + PREFS[game_index].likes) = 2;
            *(int *)(rec(3) + PREFS[game_index].dislikes) = 1;
            memset(&entry, 0, sizeof entry);
            entry.index = 3;
            entry.fingerprint = vv_title_identity(rec(3), g->name, g->name_cap, PREFS[game_index].likes,
                                                  PREFS[game_index].dislikes, PREFS[game_index].slots);
            lstrcpynA(entry.title, "Helpful Spirit", VV_TITLE_BYTES);
            size = vv_titles_serialise(game, &entry, 1, blob);
            lstrcpyA(data_dir, logs);
            cut = strrchr(data_dir, '\\');
            if (cut) *cut = 0;
            lstrcatA(data_dir, "\\Virtual Villagers Fun Patcher Data");
            CreateDirectoryA(data_dir, NULL);
            _snprintf(titles_dir, MAX_PATH, "%s\\Custom Titles", data_dir);
            CreateDirectoryA(titles_dir, NULL);
            vv_titles_file_name(titles_path, MAX_PATH, titles_dir, 1);
            h = CreateFileA(titles_path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
            if (h != INVALID_HANDLE_VALUE) { WriteFile(h, blob, size, &put, NULL); CloseHandle(h); }
            CHECK(put == size, "the titles file is written");
            CHECK(write_record(game, DISAPPEARED, rec(3), 1, "  Age: 900\n  What happened: Test\n", NULL, 1) == 1,
                  "a titled villager's Disappeared record is written");
            read_deaths(game, 1);
            CHECK(strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Custom title: Helpful Spirit\r\n  Age: 900\r\n")
                  != NULL, "the custom title follows the name");
            villager(4, "Hoani", 100, 1, 1);           /* the same name, likes and dislikes: two carriers */
            *(int *)(rec(4) + PREFS[game_index].likes) = 2;
            *(int *)(rec(4) + PREFS[game_index].dislikes) = 1;
            CHECK(write_record(game, DISAPPEARED, rec(3), 1, "  Age: 901\n", NULL, 1) == 1,
                  "the record is written while two villagers share the identity");
            read_deaths(game, 1);
            /* The entry's looks are not known (flags 0, as a version 2 file's): the
               fingerprint is all it has, and two carry it. */
            CHECK(strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 901\r\n") != NULL,
                  "...an entry whose looks are not known (version 2) is shown on neither of two carriers");
            rec(4)[g->active] = 0;
            /* A PENDING title (v1.35.70: kept, shown on nobody, until the
               Story companion binds it again) prints no line either. */
            entry.index = VV_TITLE_PENDING;
            size = vv_titles_serialise(game, &entry, 1, blob);
            h = CreateFileA(titles_path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
            put = 0;
            if (h != INVALID_HANDLE_VALUE) { WriteFile(h, blob, size, &put, NULL); CloseHandle(h); }
            CHECK(put == size && write_record(game, DISAPPEARED, rec(3), 1, "  Age: 903\n", NULL, 1) == 1
                  && read_deaths(game, 1)
                  && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 903\r\n") != NULL,
                  "A PENDING CUSTOM TITLE IS PRINTED FOR NOBODY");

            /* 3b2: TWINS (v1.35.71's Story companion, story_titles.inc titles_could_be):
               two villagers with one name, likes and dislikes, told apart by the looks
               each entry keeps -- each is shown their own title, as the game shows it. */
            {
                typedef int (__stdcall *custom_title_t)(int, const void *, char *, int);
                custom_title_t custom_title = (custom_title_t)GetProcAddress(dll, "VillageCustomTitle");
                vv_custom_title twins[2];
                char got[64];
                unsigned int fp = entry.fingerprint;
                int k;
                villager(4, "Hoani", 900, 7, 8);       /* Hoani's twin: same name, likes, dislikes */
                *(int *)(rec(4) + PREFS[game_index].likes) = 2;
                *(int *)(rec(4) + PREFS[game_index].dislikes) = 1;
                CHECK(custom_title != NULL
                      && vv_title_identity(rec(4), g->name, g->name_cap, PREFS[game_index].likes,
                                           PREFS[game_index].dislikes, PREFS[game_index].slots) == fp,
                      "setup: twin Hoanis [3] (5/6) and [4] (7/8) share one fingerprint");
                twins[0] = known_entry(game, 3, fp, 800, 5, 6, 0, "Elder Twin");
                twins[1] = known_entry(game, 4, fp, 800, 7, 8, 0, "Younger Twin");
                CHECK(put_titles(titles_path, game, twins, 2)
                      && write_record(game, DISAPPEARED, rec(3), 1, "  Age: 911\n", NULL, 1) == 1
                      && write_record(game, DISAPPEARED, rec(4), 1, "  Age: 912\n", NULL, 1) == 1
                      && read_deaths(game, 1)
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Custom title: Elder Twin\r\n  Age: 911\r\n")
                         != NULL
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Custom title: Younger Twin\r\n  Age: 912\r\n")
                         != NULL,
                      "TWINS WITH ONE FINGERPRINT AND DIFFERENT LOOKS EACH SHOW THEIR OWN BOUND TITLE");
                CHECK(custom_title != NULL
                      && custom_title(game, rec(3), got, sizeof got) == 1 && strcmp(got, "Elder Twin") == 0
                      && custom_title(game, rec(4), got, sizeof got) == 1 && strcmp(got, "Younger Twin") == 0,
                      "...and VillageCustomTitle (the Island Events log) gives each twin their own");
                /* Identical twins: both could be the entry's villager -- never a guess. */
                *(int *)(rec(4) + g->head) = 5;
                *(int *)(rec(4) + g->body) = 6;
                CHECK(put_titles(titles_path, game, twins, 1)
                      && write_record(game, DISAPPEARED, rec(3), 1, "  Age: 913\n", NULL, 1) == 1
                      && read_deaths(game, 1)
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 913\r\n") != NULL
                      && custom_title(game, rec(3), got, sizeof got) == 1 && got[0] == 0,
                      "IDENTICAL TWINS (the same looks too) SHOW NO TITLE");
                /* A stale file: the entry's index holds the other twin (whose looks are
                   not the entry's); its villager is in another record.  Nobody. */
                *(int *)(rec(4) + g->head) = 7;
                *(int *)(rec(4) + g->body) = 8;
                twins[0] = known_entry(game, 3, fp, 800, 7, 8, 0, "Stale Twin");
                CHECK(put_titles(titles_path, game, twins, 1)
                      && write_record(game, DISAPPEARED, rec(3), 1, "  Age: 914\n", NULL, 1) == 1
                      && write_record(game, DISAPPEARED, rec(4), 1, "  Age: 915\n", NULL, 1) == 1
                      && read_deaths(game, 1)
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 914\r\n") != NULL
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 915\r\n") != NULL
                      && strstr(text, "Stale Twin") == NULL,
                      "THE RECORD AT THE ENTRY'S INDEX HOLDING THE OTHER TWIN (A STALE FILE) SHOWS NONE");
                /* The same looks, told apart by the skills: no skill lower than stored. */
                *(int *)(rec(4) + g->head) = 5;
                *(int *)(rec(4) + g->body) = 6;
                for (k = 0; k < (int)LOOKS[game_index].skill_count; ++k) {
                    *(unsigned int *)(rec(3) + LOOKS[game_index].skills + 4u * (unsigned int)k) = skill_raw(game, 60);
                    *(unsigned int *)(rec(4) + LOOKS[game_index].skills + 4u * (unsigned int)k) = skill_raw(game, 10);
                }
                twins[0] = known_entry(game, 3, fp, 800, 5, 6, 50, "Skilled Twin");
                twins[1] = known_entry(game, 4, fp, 800, 5, 6, 0, "Either Twin");
                CHECK(put_titles(titles_path, game, twins, 2)
                      && write_record(game, DISAPPEARED, rec(3), 1, "  Age: 916\n", NULL, 1) == 1
                      && write_record(game, DISAPPEARED, rec(4), 1, "  Age: 917\n", NULL, 1) == 1
                      && read_deaths(game, 1)
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Custom title: Skilled Twin\r\n  Age: 916\r\n")
                         != NULL
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 917\r\n") != NULL,
                      "the same looks told apart by a skill: the twin who could be the entry's has it; "
                      "an entry both could be is nobody's");
                for (k = 0; k < (int)LOOKS[game_index].skill_count; ++k) {
                    *(unsigned int *)(rec(3) + LOOKS[game_index].skills + 4u * (unsigned int)k) = 0;
                }
                rec(4)[g->active] = 0;
            }
            DeleteFileA(titles_path);
            RemoveDirectoryA(titles_dir);
            RemoveDirectoryA(data_dir);
            CHECK(write_record(game, DISAPPEARED, rec(3), 1, "  Age: 902\n", NULL, 1) == 1
                  && read_deaths(game, 1)
                  && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Age: 902\r\n") != NULL,
                  "no titles file: no line");
            /* The titles file in the save's own folder ("...\Save 1\Data\Custom Titles\", per_save.h)
               is read the same way. */
            {
                char own_dir[MAX_PATH];
                entry.index = 3;
                _snprintf(own_dir, MAX_PATH, "%s\\Save 1", own);
                CreateDirectoryA(own, NULL);
                CreateDirectoryA(own_dir, NULL);
                lstrcatA(own_dir, "\\Data");
                CreateDirectoryA(own_dir, NULL);
                lstrcatA(own_dir, "\\Custom Titles");
                CreateDirectoryA(own_dir, NULL);
                vv_titles_file_name(titles_path, MAX_PATH, own_dir, 1);
                CHECK(put_titles(titles_path, game, &entry, 1)
                      && write_record(game, DISAPPEARED, rec(3), 1, "  Age: 904\n", NULL, 1) == 1
                      && read_deaths(game, 1)
                      && strstr(text, "\r\nDisappeared\r\n  Name: Hoani\r\n  Custom title: Helpful Spirit\r\n  Age: 904\r\n")
                         != NULL,
                      "a titles file in the save's own folder is read");
                DeleteFileA(titles_path);
                RemoveDirectoryA(own_dir);
            }
            rec(3)[g->active] = 0;
        }

        /* 3c: a Birth record says how many babies the delivery held: The Lost
           Children to New Believers read the mother's litter field at the
           creation; A New Home's companion passes it. */
        {
            typedef int (__stdcall *birth_t)(int, const char *, int, int, const char *, int, int,
                                             const char *, int, int, const void *);
            typedef int (__stdcall *birth_litter_t)(int, const char *, int, int, const char *, int, int,
                                                    const char *, int, int, const void *, int);
            static const struct { unsigned int sex; int female; unsigned int litter; } MOM[5] = {
                { 0x350, 2, 0x35C }, { 0x538, 2, 0x544 }, { 0xDC8, 1, 0xE90 }, { 0x1B90, 1, 0x1C50 },
                { 0x1B90, 1, 0x1C50 },
            };
            birth_t birth = (birth_t)GetProcAddress(dll, "WriteParentageBirth");
            birth_litter_t birth_litter = (birth_litter_t)GetProcAddress(dll, "WriteParentageBirthLitter");
            int game_index = game - 1;
            CHECK(birth != NULL && birth_litter != NULL, "both birth exports are there");
            villager(5, "Mama", 900, 8, 8);
            *(int *)(rec(5) + MOM[game_index].sex) = MOM[game_index].female;
            *(int *)(rec(5) + MOM[game_index].litter) = 2;
            *(int *)(rec(5) + MOM[game_index].litter - 4u) = 500;   /* carrying: conceived at age 500 */
            villager(6, "Babe", 0, 2, 2);
            if (birth != NULL && birth_litter != NULL) {
                birth(game, "Babe", 2, 2, "Mama", 8, 8, "Papa", 1, 1, rec(6));
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                if (game == 1) {
                    CHECK(strstr(text, "Born as") == NULL,
                          "A New Home through WriteParentageBirth: no line (its companion passes the count)");
                } else {
                    CHECK(strstr(text, "    Body: 1\r\n  Born as: Twin\r\n") != NULL,
                          "the mother's litter of 2: Born as: Twin");
                }
                birth_litter(game, "Babe", 2, 2, "Mama", 8, 8, "Papa", 1, 1, rec(6), 3);
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                CHECK(strstr(text, "  Born as: Triplet\r\n") != NULL, "a count of 3 given: Born as: Triplet");
                if (game != 1) {
                    villager(7, "Mama", 100, 8, 8);           /* a second mother who looks the same */
                    *(int *)(rec(7) + MOM[game_index].sex) = MOM[game_index].female;
                    *(int *)(rec(7) + MOM[game_index].litter) = 3;
                    *(int *)(rec(7) + MOM[game_index].litter - 4u) = 450;
                    birth(game, "Babe2", 2, 2, "Mama", 8, 8, "Papa", 1, 1, rec(6));
                    read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                    {
                        const char *at = strstr(text, "  Child: Babe2\r\n");
                        CHECK(at != NULL && strstr(at, "Born as") == NULL,
                              "two mothers it could be: no line");
                    }
                    /* The look-alike not carrying is not the mother: the carrier's litter again. */
                    *(int *)(rec(7) + MOM[game_index].litter - 4u) = 0;
                    birth(game, "Babe3", 2, 2, "Mama", 8, 8, "Papa", 1, 1, rec(6));
                    read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                    {
                        const char *at = strstr(text, "  Child: Babe3\r\n");
                        CHECK(at != NULL && strstr(at, "  Born as: Twin\r\n") != NULL,
                              "a look-alike who is not carrying is never the mother");
                    }
                    rec(7)[g->active] = 0;
                    /* The carrier is male now (a sex changed mid-pregnancy, or a man made to carry): still the
                       carrying parent, the litter read off his record (the owner, 2026-11-15). */
                    *(int *)(rec(5) + MOM[game_index].sex) = MOM[game_index].female - 1;
                    birth(game, "Babe4", 2, 2, "Mama", 8, 8, "Papa", 1, 1, rec(6));
                    read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                    {
                        const char *at = strstr(text, "  Child: Babe4\r\n");
                        CHECK(at != NULL && strstr(at, "  Born as: Twin\r\n") != NULL,
                              "a male carrier: Born as: Twin");
                    }
                    *(int *)(rec(5) + MOM[game_index].sex) = MOM[game_index].female;
                }
            }
            rec(5)[g->active] = 0;
            rec(6)[g->active] = 0;
        }

        /* 3d: the skin tone (the owner, 2026-12-03: "record skin tone in all logs").  With a stand-in "VVFP Skin
           Tones.dll" (population_export/kept_values_stub.c, KEPT_SKIN: Kiwi Copper, Budi Default/Base Game) the
           records of a live villager say "Skin tone:" under Head and Body, and a Birth under the child's; a
           rebuilt copy (check 0) and a villager with no tone kept say nothing. */
        if (g_skin_stub != NULL) {
            typedef int (__stdcall *birth_litter_t)(int, const char *, int, int, const char *, int, int,
                                                    const char *, int, int, const void *, int);
            birth_litter_t birth_litter = (birth_litter_t)GetProcAddress(dll, "WriteParentageBirthLitter");
            unsigned char *scratch = (unsigned char *)VirtualAlloc(NULL, g->stride, MEM_RESERVE | MEM_COMMIT,
                                                                   PAGE_READWRITE);
            const char *at;
            villager(8, "Kiwi", 710, 4, 5);
            villager(9, "Budi", 711, 6, 7);
            CHECK(write_record(game, DISAPPEARED, rec(8), 1, "  Age: 710\n", NULL, 1) == 1
                  && write_record(game, DISAPPEARED, rec(9), 1, "  Age: 711\n", NULL, 1) == 1
                  && read_deaths(game, 1), "(two Disappeared records with a kept tone)");
            at = strstr(text, "\r\nDisappeared\r\n  Name: Kiwi\r\n  Age: 710\r\n");
            CHECK(at != NULL && strncmp(strstr(at, "  Head: "), "  Head: 4\r\n  Body: 5\r\n  Skin tone: Copper\r\n  Likes: ",
                                        strlen("  Head: 4\r\n  Body: 5\r\n  Skin tone: Copper\r\n  Likes: ")) == 0,
                  "a live villager's record: \"Skin tone: Copper\" under Head and Body");
            at = strstr(text, "\r\nDisappeared\r\n  Name: Budi\r\n  Age: 711\r\n");
            CHECK(at != NULL && strstr(at, "  Body: 7\r\n  Skin tone: Default/Base Game\r\n") != NULL,
                  "Default/Base Game is named as the patcher shows it");
            at = strstr(text, "\r\nDisappeared\r\n  Name: Ana\r\n");
            CHECK(at != NULL && (strstr(at, "Skin tone") == NULL || strstr(at, "Skin tone") > strstr(at + 2, "\r\n\r\n")),
                  "no tone kept: no line");
            if (scratch != NULL) {
                strncpy((char *)scratch + g->name, "Kiwi", g->name_cap - 1);
                CHECK(write_record(game, UNACCOUNTED, scratch, 0, "  What: Harness copy\n", NULL, 2) == 1
                      && read_unaccounted(game, 1) && (at = strstr(text, "  What: Harness copy\r\n")) != NULL
                      && (strstr(at, "Skin tone") == NULL || strstr(at, "Skin tone") > strstr(at, "\r\n\r\n")),
                      "a rebuilt copy names no tone, even of a villager who has one: never a guess");
                VirtualFree(scratch, 0, MEM_RELEASE);
            }
            if (birth_litter != NULL) {
                birth_litter(game, "Kiwi", 4, 5, "Mama", 8, 8, "Papa", 1, 1, rec(8), 1);
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                at = strstr(text, "  Child: Kiwi\r\n");
                CHECK(in_record(at, "    Body: 5\r\n    Skin tone: Copper\r\n    Likes: "),
                      "a Birth record: the child's tone under its Head and Body");
                /* Self-review of #916: a birth written as it happens whose count of babies is not known (A New
                   Home's companion passes -1) still names the tone; only a birth recorded afterwards does not. */
                birth_litter(game, "KiwiOdd", 4, 5, "Mama", 8, 8, "Papa", 1, 1, rec(8), -1);
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                at = strstr(text, "  Child: KiwiOdd\r\n");
                CHECK(in_record(at, "    Body: 5\r\n    Skin tone: Copper\r\n    Likes: "),
                      "a Birth with no count of babies, written as it happens: the child's tone all the same");
                /* Twins and triplets (the owner, 2026-12-08; everything is logged): the outcome the delivery rolled,
                   under the tone -- for a delivery's first baby only when it was twins or triplets (Kiwi above, a
                   single birth and one not counted, names none), for a second or third baby always (Budi). */
                birth_litter(game, "KiwiTwin", 4, 5, "Mama", 8, 8, "Papa", 1, 1, rec(8), 2);
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                at = strstr(text, "  Child: KiwiTwin\r\n");
                CHECK(in_record(at, "    Skin tone: Copper\r\n    Twins and triplets skin tone: Each random\r\n"
                                    "    Likes: "),
                      "a twin's Birth record: the delivery's Twins and triplets outcome under the tone");
                birth_litter(game, "BudiTriplet", 6, 7, "Mama", 8, 8, "Papa", 1, 1, rec(9), 3);
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                at = strstr(text, "  Child: BudiTriplet\r\n");
                CHECK(in_record(at, "    Skin tone: Default/Base Game\r\n    Twins and triplets skin tone: Each "
                                    "inherits from the parents\r\n    Likes: "),
                      "a second baby's Birth record names the outcome its tone came from");
                at = strstr(text, "  Child: Kiwi\r\n");
                CHECK(at != NULL && !in_record(at, "Twins and triplets"),
                      "a single birth's first baby names no Twins and triplets outcome");
            }
            {
                typedef int (__stdcall *afterwards_t)(int, const char *, int, int, const char *, int, int,
                                                      const char *, int, int, const void *);
                afterwards_t afterwards = (afterwards_t)GetProcAddress(dll, "WriteParentageBirthAfterwards");
                CHECK(afterwards != NULL, "WriteParentageBirthAfterwards is exported");
                if (afterwards != NULL) {
                    afterwards(game, "KiwiLate", 4, 5, "Mama", 8, 8, "Papa", 1, 1, rec(8));
                    read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                    at = strstr(text, "  Child: KiwiLate\r\n");
                    CHECK(at != NULL && in_record(at, "Recorded afterwards") && !in_record(at, "Skin tone"),
                          "a Birth recorded afterwards names no tone, whatever the villager's is now");
                }
            }
            if (game == 5) {
                /* Self-review of #916: New Believers' "Couple formed" names each Heathen's looks, so their tones. */
                typedef int (__stdcall *couple_t)(int, const void *, const void *, const void *);
                couple_t couple = (couple_t)GetProcAddress(dll, "WriteParentageHeathenCouple");
                rec(8)[0x1CEC] = 1;
                rec(9)[0x1CEC] = 1;
                CHECK(couple != NULL && couple(5, records, rec(8), rec(9)) == 1, "(a Couple formed record)");
                read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                at = strstr(text, "Couple formed\r\n  First: Kiwi\r\n");
                CHECK(in_record(at, "    Body: 5\r\n    Skin tone: Copper\r\n    Likes: ")
                      && in_record(at, "  Second: Budi\r\n")
                      && in_record(at != NULL ? strstr(at, "  Second: Budi\r\n") : NULL,
                                   "    Body: 7\r\n    Skin tone: Default/Base Game\r\n    Likes: "),
                      "a Couple formed record: each Heathen's tone under their Head and Body");
                rec(8)[0x1CEC] = 0;
                rec(9)[0x1CEC] = 0;
            }
            {
                typedef int (__stdcall *conceive_t)(int, const void *, const void *, const void *);
                conceive_t conceive = (conceive_t)GetProcAddress(dll, "WriteParentageRecordWithFather");
                if (conceive != NULL && conceive(game, records, rec(8), rec(9)) == 1) {
                    read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
                    at = strstr(text, "  Mother: Kiwi\r\n");
                    CHECK(in_record(at, "    Body: 5\r\n    Skin tone: Copper\r\n    Likes: "),
                          "a Conception record: the mother's tone under her Head and Body");
                    at = at != NULL ? strstr(at, "  Father: ") : NULL;
                    CHECK(at != NULL && (strncmp(at, "  Father: Budi\r\n", 16) != 0
                                         || in_record(at, "    Body: 7\r\n    Skin tone: Default/Base Game\r\n")),
                          "and the father's, when his record is known");
                } else {
                    CHECK(0, "a Conception record is written for the tone check");
                }
            }
            rec(8)[g->active] = 0;
            rec(9)[g->active] = 0;
        }

        /* 3e: every like and dislike, as the game's Details panel lists them (v1.35.68: the
           records printed only the first filled slot).  Dado likes slots 0 and the last (an
           empty slot between) and dislikes slots 0 and 1; Kele likes nothing and dislikes only
           the last slot -- in every record that names a villager: Disappeared (as Death),
           Arrived and Birth. */
        {
            typedef int (__stdcall *birth_t)(int, const char *, int, int, const char *, int, int,
                                             const char *, int, int, const void *);
            birth_t birth = (birth_t)GetProcAddress(dll, "WriteParentageBirth");
            unsigned int slots = PREFS[game - 1].slots, s;
            unsigned int likes = PREFS[game - 1].likes, dislikes = PREFS[game - 1].dislikes;
            const char *at;
            villager(8, "Dado", 700, 4, 5);
            villager(9, "Kele", 701, 6, 7);
            for (s = 0; s < slots; ++s) {
                *(int *)(rec(8) + likes + 4 * s) = -1;
                *(int *)(rec(8) + dislikes + 4 * s) = -1;
                *(int *)(rec(9) + likes + 4 * s) = s == 1 ? 500 : -1;      /* past the end: empty */
                *(int *)(rec(9) + dislikes + 4 * s) = -1;
            }
            *(int *)(rec(8) + likes) = 11;                                 /* herbs */
            *(int *)(rec(8) + likes + 4 * (slots - 1)) = 1;                /* crowds */
            *(int *)(rec(8) + dislikes) = 21;                              /* green */
            *(int *)(rec(8) + dislikes + 4) = 1;                           /* crowds */
            *(int *)(rec(9) + dislikes + 4 * (slots - 1)) = 12;            /* berries */
            CHECK(write_record(game, DISAPPEARED, rec(8), 1, "  Age: 700\n", NULL, 1) == 1
                  && write_record(game, DISAPPEARED, rec(9), 1, "  Age: 701\n", NULL, 1) == 1
                  && read_deaths(game, 1)
                  && strstr(text, "  Name: Dado\r\n  Age: 700\r\n  Head: 4\r\n  Body: 5\r\n"
                                  "  Likes: herbs, crowds\r\n  Dislikes: green, crowds\r\n") != NULL,
                  "Deaths log: every like and every dislike, \", \" between");
            CHECK(strstr(text, "  Name: Kele\r\n  Age: 701\r\n  Head: 6\r\n  Body: 7\r\n"
                               "  Likes: (none)\r\n  Dislikes: berries\r\n") != NULL,
                  "Deaths log: none is \"(none)\"; one, in the last slot, is that word alone");
            CHECK(write_record(game, 6, rec(8), 1, "  Age at arrival: 700\n", NULL, 2) == 1
                  && read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                  && (at = strstr(text, "  Name: Dado\r\n")) != NULL
                  && strstr(at, "  Likes: herbs, crowds\r\n  Dislikes: green, crowds\r\n") != NULL,
                  "Arrived record: every like and every dislike");
            if (birth != NULL) {
                birth(game, "Dado", 4, 5, "Mama", 8, 8, "Papa", 1, 1, rec(8));
            }
            CHECK(birth != NULL
                  && read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                  && (at = strstr(text, "  Child: Dado\r\n")) != NULL
                  && strstr(at, "    Likes: herbs, crowds\r\n    Dislikes: green, crowds\r\n") != NULL,
                  "Birth record: the child's every like and every dislike");
            rec(8)[g->active] = 0;
            rec(9)[g->active] = 0;
        }

        /* 3e: New Believers' Heathens (the owner, 2026-11-22: "do the logs log heathens too? they should"):
           every record of a Heathen says "  Faction: Heathen" -- "Isolan" with Guardians of Isola's words in
           the game's string 0x48 -- from the faction byte (+0x1CEC); a believer's never has the line; the
           Unaccounted record keeps its own one line; "Left the tribe: became a Heathen" (a villager leaving)
           is not marked. */
        if (game == 5) {
            typedef int (__stdcall *birth5_t)(int, const char *, int, int, const char *, int, int,
                                              const char *, int, int, const void *);
            birth5_t birth5 = (birth5_t)GetProcAddress(dll, "WriteParentageBirth");
            const char *at, *end;
            villager(10, "Oru", 1200, 3, 3);
            rec(10)[0x1CEC] = 1;
            CHECK(write_record(game, DEATH, rec(10), 1, "  Age at death: 1200\n  Grave: Untrained\n", NULL, 1) == 1
                  && read_deaths(game, 1) && (at = strstr(text, "  Name: Oru\r\n")) != NULL
                  && (end = strstr(at, "\r\n\r\n")) != NULL && strstr(at, "  Faction: Heathen\r\n") != NULL
                  && strstr(at, "  Faction: Heathen\r\n") < end
                  && strstr(at, "  Faction: Heathen\r\n") < strstr(at, "  Age at death: 1200\r\n"),
                  "a Heathen's Death record: Faction: Heathen, under the name, before the caller's lines");
            CHECK(write_record(game, DISAPPEARED, rec(10), 1,
                               "  Age: 1201\n  What happened: Left the tribe: became a Heathen\n", NULL, 1) == 1
                  && read_deaths(game, 1) && (at = strstr(text, "\r\nDisappeared\r\n  Name: Oru\r\n")) != NULL
                  && (end = strstr(at + 2, "\r\n\r\n")) != NULL
                  && (strstr(at, "  Faction: ") == NULL || strstr(at, "  Faction: ") > end),
                  "\"Left the tribe: became a Heathen\" (a villager leaving the tribe) is not marked");
            CHECK(write_record(game, DISAPPEARED, rec(10), 1, "  Age: 1202\n  What happened: Test\n", NULL, 1) == 1
                  && read_deaths(game, 1) && (at = strstr(text, "  Age: 1202\r\n")) != NULL
                  && strstr(text, "  Faction: Heathen\r\n  Age: 1202\r\n") != NULL,
                  "a Heathen's own Disappeared record is marked");
            CHECK(write_record(game, UNACCOUNTED, rec(10), 1, "  What: Test\n  Age: 1203\n  Faction: Heathen\n",
                               "  Record: 10\n", 2) == 1
                  && read_unaccounted(game, 1) && (at = strstr(text, "  What: Test\r\n  Age: 1203\r\n")) != NULL
                  && (end = strstr(at, "\r\n\r\n")) != NULL && strstr(at, "  Faction: Heathen\r\n") < end
                  && (strstr(strstr(at, "  Faction: Heathen\r\n") + 1, "  Faction: ") == NULL
                      || strstr(strstr(at, "  Faction: Heathen\r\n") + 1, "  Faction: ") > end)
                  && strstr(text, "  Faction: Heathen\r\n  What: Test\r\n") == NULL,
                  "the Unaccounted record keeps its own Faction line, never a second");
            CHECK(write_record(game, 6, rec(10), 1, "  Age at arrival: 1204\n", "  How: Founder\n", 2) == 1
                  && read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                  && strstr(text, "  Faction: Heathen\r\n  Age at arrival: 1204\r\n") != NULL,
                  "a Heathen's Arrived record is marked");
            CHECK(birth5 != NULL && birth5(game, "Oru", 3, 3, "Mama", 8, 8, "Papa", 1, 1, rec(10)) == 1
                  && read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                  && (at = strstr(text, "  Child: Oru\r\n")) != NULL && (end = strstr(at, "\r\n\r\n")) != NULL
                  && strstr(at, "  Faction: Heathen\r\n") != NULL && strstr(at, "  Faction: Heathen\r\n") < end,
                  "a Heathen baby's Birth record is marked");
            {
                /* A Heathen carrier's conception (Abandoned Infants takes every woman; "VVFP Heathen Aging.dll"'s
                   Heathen babies): the Conception record is marked after its babies. */
                typedef int (__stdcall *conceived_t)(int, const void *, const void *, const void *);
                conceived_t conceived = (conceived_t)GetProcAddress(dll, "WriteParentageRecordWithFather");
                CHECK(conceived != NULL && conceived(game, records, rec(10), NULL) == 1
                      && read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                      && (at = strstr(text, "  Mother: Oru\r\n")) != NULL && (end = strstr(at, "\r\n\r\n")) != NULL
                      && strstr(at, "  Babies nursing: 1\r\n") != NULL
                      && strstr(at, "  Faction: Heathen\r\n") != NULL && strstr(at, "  Faction: Heathen\r\n") < end,
                      "a Heathen carrier's Conception record is marked");
            }
            {
                /* Guardians of Isola: string 0x48 says "left the tribe" (the table at the executable's base +
                   0x1240A8, as in the game at 0x5240A8). */
                unsigned char *base = (unsigned char *)GetModuleHandleW(NULL);
                unsigned char *page = (unsigned char *)VirtualAlloc(base + 0x124000, 0x1000,
                                                                    MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
                CHECK(page != NULL, "the string table's page is placed");
                if (page != NULL) {
                    unsigned int *entry = (unsigned int *)(page + 0x800);
                    static const char words[] = "%s has left the tribe to join the Isolans.";
                    memcpy(page + 0x900, words, sizeof words);
                    entry[0] = 0x48;
                    entry[1] = 0;
                    entry[2] = (unsigned int)(UINT_PTR)(page + 0x900);
                    entry[3] = 0;
                    *(unsigned int **)(base + 0x1240A8 + 4 * 0x48) = entry;
                    CHECK(write_record(game, DEATH, rec(10), 1, "  Age at death: 1205\n  Grave: Untrained\n",
                                       NULL, 1) == 1
                          && read_deaths(game, 1) && strstr(text, "  Faction: Isolan\r\n  Age at death: 1205\r\n") != NULL,
                          "with Guardians of Isola's words: Faction: Isolan");
                    VirtualFree(page, 0, MEM_RELEASE);
                }
            }
            CHECK(write_record(game, DEATH, rec(10), 1, "  Age at death: 1206\n  Grave: Untrained\n", NULL, 1) == 1
                  && read_deaths(game, 1) && strstr(text, "  Faction: Heathen\r\n  Age at death: 1206\r\n") != NULL,
                  "...and Faction: Heathen again without them");
            rec(10)[0x1CEC] = 0;
            CHECK(write_record(game, DEATH, rec(10), 1, "  Age at death: 1207\n  Grave: Untrained\n", NULL, 1) == 1
                  && read_deaths(game, 1) && (at = strstr(text, "  Age at death: 1207\r\n")) != NULL
                  && (end = strstr(at, "\r\n\r\n")) != NULL
                  && strstr(text, "  Faction: Heathen\r\n  Age at death: 1207") == NULL
                  && strstr(text, "  Faction: Believer\r\n  Age at death: 1207") == NULL,
                  "a believer's record has no Faction line");
            rec(10)[g->active] = 0;
        }

        /* 3d: "Lost before birth" (kind 9, "VVFP Cause of Death.dll"'s cod_lost.inc): the
           Births and Conceptions log, unnumbered, every line the caller's. */
        CHECK(write_record(game, 9, rec(1), 1,
                           "  Mother: Bonedry\n    Head: 0\n    Body: 0\n  Father: (unknown)\n    Head: (unknown)\n"
                           "    Body: (unknown)\n  Babies nursing: 2\n", NULL, 0) == 1,
              "a Lost before birth record is written");
        CHECK(read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
              && strstr(text, "\r\nLost before birth\r\n  Mother: Bonedry\r\n    Head: 0\r\n    Body: 0\r\n"
                              "  Father: (unknown)\r\n    Head: (unknown)\r\n    Body: (unknown)\r\n"
                              "  Babies nursing: 2\r\n\r\n") != NULL,
              "Lost before birth: in the Births and Conceptions log, unnumbered, the caller's lines only");
        CHECK(write_record(game, 9, rec(1), 1, "", NULL, 0) == 0, "...and refused with no lines");
        CHECK(read_deaths(game, 1) && strstr(text, "Lost before birth") == NULL, "...never in the Deaths log");

        /* 3f: "Daily changes" (kind 26, "VVFP Cause of Death.dll"'s cod_daily.inc; the owner, 2026-12-06): the Births
           and Conceptions log, unnumbered, written at once; the name and looks, the caller's period above the looks
           and its changes below, each "Skill <n>" in this game's own word, the same layout in every game. */
        {
            static const char *const FIRST[5] = { "Breeding", "Parenting", "Farming", "Farming", "Farming" };
            static const char *const FIFTH[5] = { "Research", "Research", "Building", "Building", "Building" };
            char want[512];
            CHECK(write_record(game, 26, rec(0), 1, "  From: 2026-12-05 09:00:00\n  To: 2026-12-06 09:10:00\n",
                               "  Skill 0: 10 -> 12\n  Skill 4: 50 -> 51\n  Skill 7: 1 -> 2\n"
                               "  Health: 80 -> 70\n  Became sick: 2026-12-05 14:00:00\n  Changed by: Everyday life\n", 1) == 1,
                  "a Daily changes record is written");
            _snprintf(want, sizeof want,
                      "\r\nDaily changes\r\n  Name: Ana\r\n  From: 2026-12-05 09:00:00\r\n  To: 2026-12-06 09:10:00\r\n"
                      "  Head: 3\r\n  Body: 4\r\n");
            CHECK(read_log("Births and Conceptions", "Births and Conceptions Log", game, 1) && strstr(text, want) != NULL,
                  "Daily changes: in the Births and Conceptions log, unnumbered, the name, the period, the looks");
            _snprintf(want, sizeof want,
                      "  %s: 10 -> 12\r\n  %s: 50 -> 51\r\n  Skill 7: 1 -> 2\r\n"
                      "  Health: 80 -> 70\r\n  Became sick: 2026-12-05 14:00:00\r\n  Changed by: Everyday life\r\n\r\n", FIRST[game - 1],
                      FIFTH[game - 1]);
            CHECK(strstr(text, want) != NULL, "...each skill in the game's own word (%s, %s), health, sickness",
                  FIRST[game - 1], FIFTH[game - 1]);
            CHECK(write_record(game, 26, rec(0), 1, "  From: x\n", "", 1) == 0, "...and refused with no changes");
            CHECK(read_deaths(game, 1) && strstr(text, "Daily changes") == NULL, "...never in the Deaths log");
        }

        /* 4: not a villager record; not a kind. */
        {
            unsigned char stray[0x4000];
            memset(stray, 0, sizeof stray);
            CHECK(write_record(game, DEATH, stray + 0x10, 1, BURIED, NULL, 1) == 0, "a record outside the table is refused");
            CHECK(write_record(game, DEATH, rec(1) + 4, 1, BURIED, NULL, 1) == 0, "a pointer inside a record is refused");
            CHECK(write_record(game, 11, rec(1), 1, BURIED, NULL, 1) == 0
                  && write_record(game, 1, rec(1), 1, BURIED, NULL, 1) == 0, "a kind out of range is refused");
        }
        /* "Appearance changed" (kind 7): the Births and Conceptions log, unnumbered, the name and the
           old and the new look only (native/shared/appearance_log.h) -- held until the next save even
           in a known village, and a later record does not release it (Codex, #558: the game saves
           the new look only then). */
        CHECK(write_record(game, 7, rec(1), 1, "  Old head: 3\n  Old body: 4\n  New head: 7\n  New body: 8\n",
                           NULL, 0) == 1, "an Appearance changed record is accepted");
        CHECK(write_record(game, DEATH, rec(2), 1, BURIED, NULL, 1) == 1, "...and a death after it");
        CHECK(!read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
              || strstr(text, "\r\nAppearance changed\r\n") == NULL,
              "Appearance changed: held, not on disk before the save, though a record came after it");
        CHECK(ensure_village(game, VILLAGE, records) == 1, "...the save");
        CHECK(read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
              && strstr(text, "\r\nAppearance changed\r\n  Name: ") != NULL
              && strstr(text, "  Old head: 3\r\n  Old body: 4\r\n  New head: 7\r\n  New body: 8\r\n\r\n") != NULL,
              "Appearance changed: in the Births and Conceptions log at the save, unnumbered, both looks");
        /* "Name changed" (kind 10): a name that changed in play, recorded so it is never hidden (the
           owner, 2026-10-11: "Iruwa Okelani" became a second "Tiki Alosaka" with no record).  The
           Births and Conceptions log, unnumbered, held until the next save like Appearance changed. */
        CHECK(write_record(game, 10, rec(1), 1, "  Old name: Iruwa Okelani\n  Age: 600\n", NULL, 1) == 1,
              "a Name changed record is accepted");
        CHECK(!read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
              || strstr(text, "\r\nName changed\r\n") == NULL,
              "Name changed: held, not on disk before the save");
        CHECK(ensure_village(game, VILLAGE, records) == 1, "...the save");
        CHECK(read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
              && strstr(text, "\r\nName changed\r\n  Name: ") != NULL
              && strstr(text, "  Old name: Iruwa Okelani\r\n  Age: 600\r\n  Head: ") != NULL,
              "Name changed: in the Births and Conceptions log at the save, unnumbered, the old name and the looks");

        /* EVERYTHING IS LOGGED (the owner, 2026-12-06): the change kinds 15..23 through WriteVillageRecord and
           VillagerChangesBegin / End, the village's own 24 and 25 through WriteVillageWideRecord -- one format
           in all five games, held until the next save. */
        {
            /* Each game's health, sick (byte or i32) and preferred-job fields, as the export's CHANGE_FIELDS. */
            static const struct { unsigned int health, sick; int sick_byte; unsigned int job; int farming_job; }
                CF[5] = { { 0x344, 0x354, 0, 0x3D0, 1 }, { 0x52C, 0x53C, 0, 0x7F8, 1 }, { 0xE78, 0xE89, 1, 0xEC0, 0 },
                          { 0x1C40, 0x1C48, 1, 0x1C70, 0 }, { 0x1C40, 0x1C48, 1, 0x1C74, 0 } };
            /* The first skill each game lists (the export's SKILL_NAMES_VV<n>[0]). */
            static const char *const FIRST_SKILL[5] = { "Breeding", "Parenting", "Farming", "Farming", "Farming" };
            typedef int (__stdcall *wide_t)(int, int, const char *);
            typedef int (__stdcall *begin_t)(int);
            typedef int (__stdcall *end_t)(int, const char *);
            wide_t wide = (wide_t)GetProcAddress(dll, "WriteVillageWideRecord");
            begin_t begin = (begin_t)GetProcAddress(dll, "VillagerChangesBegin");
            end_t end = (end_t)GetProcAddress(dll, "VillagerChangesEnd");
            char want[512];
            const char *at;
            CHECK(wide != NULL && begin != NULL && end != NULL, "the change exports are there");
            CHECK(write_record(game, 16, rec(1), 1, "  Title: Esteemed Elder\n  Changed by: Esteemed Elder\n",
                               NULL, 1) == 1, "a Title earned record is accepted");
            CHECK(write_record(game, 15, rec(1), 1, "  Partner: Ana\n  How: Ana died\n  Changed by: the game\n",
                               NULL, 1) == 1, "a Couple ended record is accepted");
            CHECK(write_record(game, 18, rec(1), 1, "  Faith: 10 -> 60\n  Changed by: Devotion Faith\n", NULL, 1) == 1,
                  "a Faith changed record is accepted (any game)");
            CHECK(write_record(game, 17, rec(1), 1, "  Grave: Master Builder\n  Changed by: Revive from Graves\n",
                               NULL, 1) == 1, "a Grave removed record is accepted");
            CHECK(write_record(game, 24, rec(1), 1, "  Food: 1 -> 2\n", NULL, 1) == 0
                  && write_record(game, 27, rec(1), 1, "  Food: 1 -> 2\n", NULL, 1) == 0,
                  "...a village's kind, or none, is refused for a villager");
            CHECK(!read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                  || strstr(text, "\r\nTitle earned\r\n") == NULL, "Title earned: held until the save");
            CHECK(ensure_village(game, VILLAGE, records) == 1, "...the save");
            read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
            _snprintf(want, sizeof want, "\r\nTitle earned\r\n  Name: Bonedry\r\n  Age: 1234\r\n  Sex: ");
            at = strstr(text, want);
            CHECK(at != NULL && in_record(at + 2, "  Title: Esteemed Elder\r\n  Changed by: Esteemed Elder\r\n  Head: 7\r\n"
                                                  "  Body: 9\r\n"),
                  "Title earned: the name, age and sex, the caller's lines, then the looks");
            CHECK((at = strstr(text, "\r\nCouple ended\r\n  Name: Bonedry\r\n  Age: 1234\r\n")) != NULL
                  && in_record(at + 2, "  Partner: Ana\r\n  How: Ana died\r\n  Changed by: the game\r\n  Head: 7\r\n"),
                  "Couple ended: in the Births and Conceptions log");
            CHECK((at = strstr(text, "\r\nFaith changed\r\n  Name: Bonedry\r\n")) != NULL
                  && in_record(at + 2, "  Faith: 10 -> 60\r\n  Changed by: Devotion Faith\r\n"),
                  "Faith changed: in the Births and Conceptions log");
            CHECK(strstr(text, "Grave removed") == NULL, "Grave removed: never in the Births and Conceptions log");
            CHECK(read_deaths(game, 1) && (at = strstr(text, "\r\nGrave removed\r\n  Name: Bonedry\r\n")) != NULL
                  && in_record(at + 2, "  Grave: Master Builder\r\n  Changed by: Revive from Graves\r\n  Head: 7\r\n"),
                  "Grave removed: in the Deaths log, unnumbered");

            /* VillagerChangesBegin / End: what changed in each villager, the exporter's own lines. */
            CHECK(end(game, "Grant Youth") == 0, "VillagerChangesEnd with nothing kept writes nothing");
            *(int *)(rec(1) + CF[game - 1].health) = 40;
            if (CF[game - 1].sick_byte) rec(1)[CF[game - 1].sick] = 1; else *(int *)(rec(1) + CF[game - 1].sick) = 1;
            *(int *)(rec(1) + CF[game - 1].job) = CF[game - 1].farming_job ? 0 : -1;
            CHECK(begin(game) == 1, "VillagerChangesBegin keeps the table");
            *(int *)(rec(1) + g->age) = 648;
            *(unsigned int *)(rec(1) + LOOKS[game - 1].skills) = skill_raw(game, 100);
            *(int *)(rec(1) + CF[game - 1].health) = 100;
            if (CF[game - 1].sick_byte) rec(1)[CF[game - 1].sick] = 0; else *(int *)(rec(1) + CF[game - 1].sick) = 0;
            *(int *)(rec(1) + CF[game - 1].job) = CF[game - 1].farming_job;        /* Farming */
            CHECK(end(game, "Grant Youth") == 4, "VillagerChangesEnd: four records (age, skills, health, job)");
            CHECK(end(game, "Grant Youth") == 0, "...once: the copy is spent");
            {
                /* ...and what the Skills changed and Health changed records told, for the Daily changes
                   ("VVFP Cause of Death.dll" cod_daily.inc), so they never tell it again. */
                vv_changes_logged_fn logged = (vv_changes_logged_fn)GetProcAddress(dll, "VillagerChangesLogged");
                struct vv_logged_change told[4];
                int n = logged != NULL ? logged(game, 0u, told, 4) : -1;
                CHECK(n == 1 && told[0].slot == 1u && told[0].what == (VV_LOGGED_SKILLS | VV_LOGGED_HEALTH)
                      && told[0].skills_now[0] == skill_raw(game, 100) && told[0].health_was == 40
                      && told[0].health_now == 100 && told[0].sick_was == 1 && told[0].sick_now == 0,
                      "VillagerChangesLogged: the villager's skills and health before and after, once (%d)", n);
                CHECK(logged != NULL && logged(game, told[0].serial, told, 4) == 0, "...and nothing after it");
            }
            CHECK(!read_log("Births and Conceptions", "Births and Conceptions Log", game, 1)
                  || strstr(text, "\r\nAge changed\r\n") == NULL, "Age changed: held until the save");
            CHECK(ensure_village(game, VILLAGE, records) == 1, "...the save");
            read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
            CHECK((at = strstr(text, "\r\nAge changed\r\n  Name: Bonedry\r\n  Sex: ")) != NULL
                  && in_record(at + 2, "  Age: 1234 -> 648\r\n  Changed by: Grant Youth\r\n  Head: 7\r\n"),
                  "Age changed: old -> new, no second Age line, Changed by");
            _snprintf(want, sizeof want, "  %s: 0 -> 100\r\n  Changed by: Grant Youth\r\n", FIRST_SKILL[game - 1]);
            CHECK((at = strstr(text, "\r\nSkills changed\r\n  Name: Bonedry\r\n  Age: 648\r\n")) != NULL
                  && in_record(at + 2, want), "Skills changed: the skill by the game's own name, old -> new");
            CHECK((at = strstr(text, "\r\nHealth changed\r\n  Name: Bonedry\r\n")) != NULL
                  && in_record(at + 2, "  Health: 40 -> 100\r\n  Sick: Yes -> No\r\n  Changed by: Grant Youth\r\n"),
                  "Health changed: health and sickness");
            CHECK((at = strstr(text, "\r\nJob changed\r\n  Name: Bonedry\r\n")) != NULL
                  && in_record(at + 2, "  Job: (none) -> Farming\r\n  Changed by: Grant Youth\r\n"),
                  "Job changed: no preference -> Farming");
            CHECK(strstr(text, "Likes and dislikes changed") == NULL && strstr(text, "  Name: Ana\r\n  Age: 600\r\n  Sex")
                  == NULL, "...nothing for what did not change, nor for a villager who did not change");
            /* A slot another villager took meanwhile is never one villager's record. */
            CHECK(begin(game) == 1, "kept again");
            villager(2, "Dov", 300, 1, 2);
            CHECK(end(game, "Grant Youth") == 0, "a slot another villager took: no record");

            /* WriteVillageWideRecord: the whole village, the caller's lines only. */
            CHECK(wide(game, 24, "  Food: 100 -> 200\n  Changed by: Food Point Doubler\n") == 1,
                  "a Village changed record is accepted");
            CHECK(wide(game, 25, "  Time: 3 days\n  World clock: 100 -> 300\n  Changed by: Time Warp\n") == 1,
                  "a Time warp record is accepted");
            CHECK(wide(game, 27, "  Faction: Heathen\n  Led by: Mele\n  Kind: Dance\n  Joined: Ana, Kai\n"
                                 "  Changed by: Heathen Tribe Expansion and Evolution\n") == 1,
                  "a Tribe gathering record is accepted");
            CHECK(wide(game, 28, "  Faction: Heathen\n  Told by: Pua\n  Listened: Ana\n"
                                 "  Changed by: Heathen Tribe Expansion and Evolution\n") == 1,
                  "a Story told record is accepted");
            CHECK(wide(game, 29, "  Faction: Heathen\n  With: Mele\n  Joined: Ana, Kai\n"
                                 "  Changed by: Heathen Tribe Expansion and Evolution\n") == 1,
                  "a Family time record is accepted");
            CHECK(wide(game, 30, "  Faction: Heathen\n  Child: Kai\n  Parent: Mele\n  Skill: Farming\n"
                                 "  Changed by: Heathen Tribe Expansion and Evolution\n") == 1,
                  "a Learned from a parent record is accepted");
            CHECK(wide(game, 31, "  Faction: Heathen\n  Mourner: Ana\n  For: Mele\n"
                                 "  Changed by: Heathen Tribe Expansion and Evolution\n") == 1,
                  "a Mourned record is accepted");
            CHECK(wide(game, 16, "  Title: x\n") == 0 && wide(game, 24, "") == 0,
                  "...a villager's kind, or no lines, is refused");
            CHECK(ensure_village(game, VILLAGE, records) == 1, "...the save");
            read_log("Births and Conceptions", "Births and Conceptions Log", game, 1);
            CHECK(strstr(text, "\r\nVillage changed\r\n  Food: 100 -> 200\r\n  Changed by: Food Point Doubler\r\n\r\n")
                  != NULL, "Village changed: the heading and the caller's lines");
            CHECK(strstr(text, "\r\nTime warp\r\n  Time: 3 days\r\n  World clock: 100 -> 300\r\n"
                               "  Changed by: Time Warp\r\n\r\n") != NULL, "Time warp: the heading and the caller's lines");
            CHECK(strstr(text, "\r\nTribe gathering\r\n  Faction: Heathen\r\n  Led by: Mele\r\n  Kind: Dance\r\n"
                               "  Joined: Ana, Kai\r\n  Changed by: Heathen Tribe Expansion and Evolution\r\n\r\n") != NULL,
                  "Tribe gathering: the heading and the caller's lines");
            CHECK(strstr(text, "\r\nStory told\r\n  Faction: Heathen\r\n  Told by: Pua\r\n  Listened: Ana\r\n"
                               "  Changed by: Heathen Tribe Expansion and Evolution\r\n\r\n") != NULL,
                  "Story told: the heading and the caller's lines");
            CHECK(strstr(text, "\r\nFamily time\r\n  Faction: Heathen\r\n  With: Mele\r\n  Joined: Ana, Kai\r\n"
                               "  Changed by: Heathen Tribe Expansion and Evolution\r\n\r\n") != NULL,
                  "Family time: the heading and the caller's lines");
            CHECK(strstr(text, "\r\nLearned from a parent\r\n  Faction: Heathen\r\n  Child: Kai\r\n  Parent: Mele\r\n"
                               "  Skill: Farming\r\n  Changed by: Heathen Tribe Expansion and Evolution\r\n\r\n") != NULL,
                  "Learned from a parent: the heading and the caller's lines");
            CHECK(strstr(text, "\r\nMourned\r\n  Faction: Heathen\r\n  Mourner: Ana\r\n  For: Mele\r\n"
                               "  Changed by: Heathen Tribe Expansion and Evolution\r\n\r\n") != NULL,
                  "Mourned: the heading and the caller's lines");
            villager(2, "Cala", 300, 1, 2);
        }

        /* 6: the roll (VV1 only; the code is shared). */
        if (game == 1) {
            int k;
            for (k = 0; k < 254; ++k) {
                write_record(game, DEATH, rec(0), 1, UNBURIED, NULL, 1);
            }
            read_deaths(game, 1);
            CHECK(strstr(text, "Death 256\r\n") != NULL && strstr(text, "Death 257") == NULL,
                  "file 1 ends at Death 256 (the Disappeared and Epitaph changed records not counted)");
            write_record(game, DEATH, rec(0), 1, UNBURIED, NULL, 1);
            CHECK(read_deaths(game, 2) && strncmp(text, "Village: Harness Tribe (Save 1)\r\nDeath 257\r\n", 44) == 0,
                  "Death 257 starts file 2 under the same header");
        }

        /* 7: Start Over deletes this village's logs, not another's. */
        vv_village_publish(OTHER);
        ensure_village(game, OTHER, records);
        write_record(game, DEATH, rec(1), 1, BURIED, NULL, 1);
        {
            /* The other village is "(Save 2)": its logs are in Save 2's own folder, numbered on
               from the game's highest (Death 256/257 in A New Home's Save 1 file above). */
            CHECK(read_log_in(2, "Deaths and Disappearances", "Deaths Log", game, 1)
                  && strstr(text, "Other Tribe") != NULL,
                  "another village gets its own Deaths log, in its own slot's folder");
            CHECK(strstr(text, "Death ") != NULL && atoi(strstr(text, "Death ") + 6) > (game == 1 ? 257 : 1),
                  "...numbered on from the game's highest Death in any folder");
            CHECK(read_log_in(2, "Unaccounted Villagers", "Unaccounted Villagers Log", game, 1)
                  && strstr(text, "Other Tribe") != NULL,
                  "and its own Unaccounted Villagers log");
            CHECK(!read_log_in(1, "Deaths and Disappearances", "Deaths Log", game, game == 1 ? 3 : 2),
                  "...nothing of it in Save 1's folder");
            vv_reset_slot_state(game, 1, VILLAGE);
            CHECK(!read_deaths(game, 1), "Start Over deleted the village's Deaths log");
            if (game == 1) CHECK(!read_deaths(game, 2), "...all of them");
            CHECK(!read_unaccounted(game, 1), "...and its Unaccounted Villagers log");
            CHECK(read_log_in(2, "Deaths and Disappearances", "Deaths Log", game, 1)
                  && read_log_in(2, "Unaccounted Villagers", "Unaccounted Villagers Log", game, 1),
                  "the other village's logs are kept");
        }
        FreeLibrary(dll);
        free_table(game);
        wipe(0);
    }

    for (game = 2; game <= 5; ++game) {
        CHECK(strcmp(record_text[game - 1], record_text[0]) == 0,
              "Virtual Villagers %d writes the same record as Virtual Villagers 1", game);
    }

    /* 9: an older build's "Deaths" beside "Deaths and Disappearances" (both played the village;
       native/shared/save_layout.h): the new record is written in the new folder, numbered after
       the highest in EITHER -- Death 1-5 in the old, 1-3 in the new: Death 6. */
    printf("both Deaths folders\n");
    {
        char folder[MAX_PATH], path[MAX_PATH], body[2048], old_before[2048];
        const char *const names[2] = { "Deaths", "Deaths and Disappearances" };
        const int counts[2] = { 5, 3 };
        int which, k, n;
        FILE *f;
        g = &LAYOUTS[2];
        records = alloc_table(3);
        villager(0, "Ana", 600, 3, 4);
        load();
        vv_village_publish(VILLAGE);
        ensure_village(3, VILLAGE, records);
        for (which = 0; which < 2; ++which) {
            _snprintf(folder, MAX_PATH, "%s\\%s", logs, names[which]);
            CreateDirectoryA(logs, NULL);   /* the older layout: a fresh save no longer makes it */
            CreateDirectoryA(folder, NULL);
            n = _snprintf(body, sizeof body, "Village: Harness Tribe (Save 1)\r\n");
            for (k = 1; k <= counts[which]; ++k) {
                n += _snprintf(body + n, sizeof body - n, "Death %d\r\n  Name: %s%d\r\n\r\n", k,
                               which == 0 ? "Old" : "New", k);
            }
            _snprintf(path, MAX_PATH, "%s\\Virtual Villagers 3 Deaths Log 1.txt", folder);
            f = fopen(path, "wb");
            if (f != NULL) { fwrite(body, 1, strlen(body), f); fclose(f); }
            if (which == 0) lstrcpyA(old_before, body);
        }
        CHECK(write_record(3, DEATH, rec(0), 1, UNBURIED, NULL, 1) == 1, "a death with both folders there");
        CHECK(read_deaths(3, 1) && strstr(text, "Death 6\r\n  Name: Ana\r\n") != NULL
              && strstr(text, "Death 4\r\n") == NULL,
              "written in Save 1's own Deaths and Disappearances as Death 6, after the shared folders' Death 5");
        CHECK(read_log_in(0, "Deaths", "Deaths Log", 3, 1) && strcmp(text, old_before) == 0,
              "the older folder's log is untouched");
        CHECK(!read_log_in(0, "Deaths", "Deaths Log", 3, 2), "...and nothing new is made there");
        CHECK(read_log_in(0, "Deaths and Disappearances", "Deaths Log", 3, 1) && strstr(text, "Name: Ana") == NULL
              && !read_log_in(0, "Deaths and Disappearances", "Deaths Log", 3, 2),
              "...nor in the shared Deaths and Disappearances an older build wrote");
        FreeLibrary(dll);
        free_table(3);
        wipe(0);
    }

    /* 9b: the owner's A New Home (v1.35.66): the older "Deaths" holds Death 1-5 and the new
       folder only its header; two deaths in a row are Death 6 and Death 7 -- never two "Death 6"
       (the count of the new folder's records, 1, is below the older folder's 5). */
    printf("both Deaths folders, two deaths in a row\n");
    {
        char folder[MAX_PATH], path[MAX_PATH], body[2048];
        const char *const names[2] = { "Deaths", "Deaths and Disappearances" };
        int which, k, n;
        FILE *f;
        g = &LAYOUTS[2];
        records = alloc_table(3);
        villager(0, "Ana", 600, 3, 4);
        villager(1, "Bo", 700, 5, 6);
        load();
        vv_village_publish(VILLAGE);
        ensure_village(3, VILLAGE, records);
        for (which = 0; which < 2; ++which) {
            _snprintf(folder, MAX_PATH, "%s\\%s", logs, names[which]);
            CreateDirectoryA(logs, NULL);   /* the older layout: a fresh save no longer makes it */
            CreateDirectoryA(folder, NULL);
            n = _snprintf(body, sizeof body, "Village: Harness Tribe (Save 1)\r\n");
            for (k = 1; which == 0 && k <= 5; ++k) {
                n += _snprintf(body + n, sizeof body - n, "Death %d\r\n  Name: Old%d\r\n\r\n", k, k);
            }
            _snprintf(path, MAX_PATH, "%s\\Virtual Villagers 3 Deaths Log 1.txt", folder);
            f = fopen(path, "wb");
            if (f != NULL) { fwrite(body, 1, strlen(body), f); fclose(f); }
        }
        CHECK(write_record(3, DEATH, rec(0), 1, UNBURIED, NULL, 1) == 1
              && write_record(3, DEATH, rec(1), 1, UNBURIED, NULL, 1) == 1, "two deaths with both folders there");
        CHECK(read_deaths(3, 1) && strstr(text, "Death 6\r\n  Name: Ana\r\n") != NULL
              && strstr(text, "Death 7\r\n  Name: Bo\r\n") != NULL,
              "numbered Death 6 and Death 7 after the older folder's Death 5, never Death 6 twice");
        CHECK(write_record(3, DEATH, rec(0), 1, UNBURIED, NULL, 1) == 1
              && read_deaths(3, 1) && strstr(text, "Death 8\r\n") != NULL,
              "the next continues at Death 8 from the slot folder's own highest");
        FreeLibrary(dll);
        free_table(3);
        wipe(0);
    }

    /* 9c: the OLDER layout's slot folder ("...Logs\Save 1\Deaths and Disappearances") holding a log
       and no save's own folder for it: the record is appended there, numbered on, and the save's own
       folder is not made (native/shared/per_save.h: a log's unit is the slot's log folder). */
    printf("an older slot folder still in use\n");
    {
        char folder[MAX_PATH], path[MAX_PATH], body[512];
        FILE *f;
        g = &LAYOUTS[2];
        records = alloc_table(3);
        villager(0, "Ana", 600, 3, 4);
        load();
        vv_village_publish(VILLAGE);
        ensure_village(3, VILLAGE, records);
        wipe(1);   /* every log and folder made by the save: only the seeded one below exists */
        _snprintf(folder, MAX_PATH, "%s\\Save 1", logs);
        CreateDirectoryA(logs, NULL);
        CreateDirectoryA(folder, NULL);
        lstrcatA(folder, "\\Deaths and Disappearances");
        CreateDirectoryA(folder, NULL);
        _snprintf(body, sizeof body, "Village: Harness Tribe (Save 1)\r\nDeath 1\r\n  Name: Old1\r\n\r\n"
                                     "Death 2\r\n  Name: Old2\r\n\r\n");
        _snprintf(path, MAX_PATH, "%s\\Virtual Villagers 3 Deaths Log 1.txt", folder);
        f = fopen(path, "wb");
        if (f != NULL) { fwrite(body, 1, strlen(body), f); fclose(f); }
        CHECK(write_record(3, DEATH, rec(0), 1, UNBURIED, NULL, 1) == 1, "a death with the older slot folder there");
        f = fopen(path, "rb");
        text[0] = 0;
        if (f != NULL) { size_t n = fread(text, 1, sizeof text - 1, f); text[n] = 0; fclose(f); }
        CHECK(strncmp(text, body, strlen(body)) == 0 && strstr(text, "Death 3\r\n  Name: Ana\r\n") != NULL,
              "appended to the older slot folder's log as Death 3");
        CHECK(!read_deaths(3, 1), "...and nothing written in the save's own folder");
        FreeLibrary(dll);
        free_table(3);
        wipe(1);
    }

    /* 8: no cause-of-death companion, no Deaths or Unaccounted log. */
    printf("without VVFP Cause of Death.dll\n");
    stand_in("VVFP Cause of Death.dll", 0);
    g = &LAYOUTS[2];
    records = alloc_table(3);
    villager(0, "Ana", 600, 3, 4);
    load();
    vv_village_publish(VILLAGE);
    ensure_village(3, VILLAGE, records);
    CHECK(!read_deaths(3, 1) && !read_unaccounted(3, 1), "the save creates neither log");
    FreeLibrary(dll);
    free_table(3);

    stand_in("VVFP Statistics Export.dll", 0);
    RemoveDirectoryA(files_dir);   /* only when empty */
    wipe(1);
    printf("== %d failure(s) ==\n", failures);
    return failures ? 1 : 0;
}
