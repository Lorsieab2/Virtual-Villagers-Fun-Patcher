#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shlobj.h>   /* SHGetSpecialFolderPathA for the mask-sidecar path */
#include <string.h>
#include "../shared/sidecar_io.h" /* atomic mask-sidecar publish; invalid files set aside */
#include "../shared/story_bridge.h" /* Story / Cheat Upgrades: free upgrades, Pick Island Event */
#include "../shared/vvfp_dialog_kit.h" /* resizable dialogs (min / max), v1.35.80 */
#include "../shared/equal_division.h" /* Equal Division of Labor: seats by skill progress */
#include "../shared/skill_repair.h" /* reset obviously corrupted (out-of-range) skills */
#include "../shared/cause_bridge.h"  /* Cause of Death: graves and the Deaths log */
#include "../shared/game_save_slot.h" /* the slot the game itself saves to */
#include "../shared/crosscheck_bridge.h" /* the cross-check: silent at load, asked only at the quit */
#include "../shared/appearance_log.h" /* "Appearance changed" records in the Births and Conceptions log */
#include "../shared/orphan_masks.h"  /* the cross-check's orphan mask entries */
#include "../shared/data_subfolder.h" /* each kind of data file in its own folder */
#include "../shared/head_look.h"      /* Change Appearance's head look: Auto, Young or Old */
#include "../shared/original_look.h"  /* Change Appearance's Reset to original */
#include "../shared/appearance_extras.h" /* Change Appearance's Undo, Reset and Random buttons */

/* Every box this companion shows may hold a translation (UTF-8 with a Unicode companion in): shown as
   UTF-16, never read in the ANSI code page (native/shared/vvfp_translate.h).  A test harness that stands its own
   MessageBoxA in keeps it. */
#ifndef MessageBoxA
#define MessageBoxA vvfp_message_box
#endif
#include "../shared/sex_change.h"    /* a villager's sex changed: the mask follows (VvfpVillagerSexChanged) */
#include "../shared/sex_change_ui.h" /* Change Appearance's "Change sex..." button */
#include "../shared/skin_tone_preview.h" /* Change Appearance's "Skin tone" row ("VVFP Skin Tones.dll") */

static HINSTANCE module_instance;

enum {
    IDD_ORIGINS_TECH = 201,
    IDD_ORIGINS_VILLAGER = 202,
    IDD_ORIGINS_FULL_MASTERY = 203,
    ID_BUY_FIRST = 1000,
    ID_BUY_LAST = 1016,
    ID_CHECK_FIRST = 1100,
    STATE_VILLAGER = 0x10000,
    STATE_VILLAGE_WIDE = 0x20000,
    STATE_RUNNING_ONLY = 0x40000,
    STATE_FULL_MASTERY_ONLY = 0x80000
};

/* Upgrade names and formatted costs, indexed by the Buy-button row (command -
   ID_BUY_FIRST).  Used to build the per-upgrade preview confirm and the
   "<Upgrade> completed." results, matching OFFICIAL Origins Upgrade Prompts. */
static const char *const tech_names[] = {
    "Time Warp", "Island Event", "Barrel of Babies", "Tech Point Doubler",
    "Food Point Doubler", "Full Heal / Cure All",
    "Grant Running to All Villagers", "Grant Full Mastery to All Villagers",
    "All Villagers are Exactly 18", "Complete All Collections",
    "Reset All Collections",
    "Equal Division of Labor (Includes Parenting)",
    "Equal Division of Labor (No Parenting)",
    "Change Appearance for All",
    "Clear All Skill Preferences",
    "Check Highest Skill (Includes Parenting)",
    "Check Highest Skill (No Parenting)"
};
static const char *const tech_costs[] = {
    "50,000", "30,000", "75,000", "500,000", "500,000", "30,000",
    "1,000,000", "1,000,000", "1,000,000", "1,000,000", "1,000,000",
    "1,000,000", "1,000,000", "450,000", "500,000", "1,000,000", "1,000,000"
};

/* Clear All Skill Preferences (Tech-screen button 1014, row 14) and Check
   Highest Skill (Includes Parenting / No Parenting; buttons 1015/1016, rows
   15/16).  The executable's payload has no room left to route more rows, so
   the companion runs these itself: the menu entry point catches the confirmed
   row and calls the export, then hands the executable -1, the same "close
   the menu" answer it gets after Equal Division of Labor. */
#define VV3_ROW_CLEAR_PREFS         14
#define VV3_ROW_HIGHEST_PARENTING   15
#define VV3_ROW_HIGHEST_NO_PARENTING 16
int __stdcall ClearAllSkillPreferences(void);
int __stdcall CheckHighestSkill(int includeParenting);
static const char *const detail_names[] = {
    "Grant Youth", "Grant Full Mastery", "Grant Running", "Set Age to 18",
    "Change Appearance"
};
static const char *const detail_costs[] = {
    "50,000", "100,000", "40,000", "50,000", "5,000"
};

/* Set at WM_INITDIALOG so WM_COMMAND knows whether this is the Tech (0) or
   Villager Details (1) menu, and the row state (owned bits) so an owned
   Doubler's "Remove" click is confirmed as a removal, not a purchase.  The
   menus are modal and shown one at a time. */
/* MIGRATE A SIDECAR LEFT BY AN OLDER BUILD.

   The data files moved into "Virtual Villagers Fun Patcher Data" under
   names that say what they hold. A player who upgrades still has the old
   loose file beside their saves, and the new loader would not find it --
   so their masks, doublers and recorded parents would silently vanish on
   the first load even though valid state was sitting on disk.

   Called only when the NEW path is absent. Copies the legacy file into
   place and removes the original, so the migration happens once and the
   old name stops shadowing anything afterwards. A failed copy leaves both
   files untouched and the caller simply finds nothing, which is exactly
   what it would have found without this.

   MoveFileA rather than CopyFile + Delete: it is atomic within a volume,
   so an interrupted migration cannot leave a half-written new file that
   the loader would then read as corrupt state. */
/* 1 to proceed, 0 when a legacy sidecar exists and could NOT be moved.

   The result used to be discarded. A move can fail transiently -- the
   file open without delete sharing, a scanner, a lock -- and the caller
   then reported success pointing at a file that does not exist. The
   loader read nothing, an empty table was eventually committed, and the
   next write published it at the new path; from then on the destination
   existed, migration was skipped forever, and the real records were gone.
   Found in review.

   Refusing is safe: every caller treats a failed path build as "do not
   persist this time", so the state stays on disk under its old name and
   the next launch retries. Losing one save's worth of persistence is a
   far smaller harm than losing the records permanently. */
static int vv_migrate_legacy_sidecar(const char *new_path,
                                      const char *legacy_name,
                                      const char *docs,
                                      const char *base,
                                      int slot) {
    char legacy[MAX_PATH];
    if (new_path == NULL || legacy_name == NULL || docs == NULL
        || base == NULL) {
        return 1;
    }
    /* THE BOUND BELOW ASSUMES ONE DIGIT, so the slot has to be one.
       Every caller validates the slot before reaching here, but this
       function checks four pointers and a length and would be trusting
       exactly one argument it does not own -- and that argument is the one
       formatted with %d into a buffer sized for a single character. A
       negative or multi-digit slot is not a real save slot in any of the
       five games, so refusing is both safe and correct. */
    if (slot < 0 || slot > 9) {
        return 1;
    }
    if (GetFileAttributesA(new_path) != INVALID_FILE_ATTRIBUTES) {
        return 1;               /* already migrated, or never needed it */
    }
    if ((size_t)lstrlenA(docs) + (size_t)lstrlenA(base)
        + sizeof("\\LDW\\\\vv1_doublers_0.dat") > sizeof(legacy)) {
        return 1;
    }
    wsprintfA(legacy, "%s\\LDW\\%s\\%s%d.dat", docs, base, legacy_name, slot);
    if (GetFileAttributesA(legacy) == INVALID_FILE_ATTRIBUTES) {
        return 1;               /* nothing of that vintage to migrate */
    }
    if (!MoveFileA(legacy, new_path)) {
        /* The records are still there under the old name. Say so,
           so the caller does not publish over them. */
        return 0;
    }
    return 1;
}

static int s_villager_menu;
static int s_dialog_state;

__declspec(dllexport) void __stdcall VV3WorldMaskDrawAt(void *record, int *args);
__declspec(dllexport) void __stdcall VV3RunningMaskBoundary(int after);

/* The exe caves read these fixed slots for our draw fns, so a per-frame cave needs no
   LoadLibrary/GetProcAddress -- we publish our exports here on load.
   ALL SLOTS LIVE IN THE PATCH-OWNED APPENDED SECTION .vv3md (R/W, VA 0x6E0000, 0x1000
   bytes), NOT in a borrowed gap.  They previously sat at 0x6C7A00+, which is past .data's
   VirtualSize (0x6C7518) -- i.e. in the slack between .data's vsize and the next section.
   That is a code cave and violates docs/head-mask-rendering.md Part 7, so the build now
   appends .vv3mc (R-X, trampolines) + .vv3md (R/W, these slots) and everything moved.
   Layout (the DLL publishes only +0x04 and +0x48; the rest is exe-side, defined by
   scripts/build_vv3_origins_feature.py): +0x00 MASK_DRAWFN (Detail cave), +0x04 world
   DrawAt, +0x08..+0x43 unused, +0x44 active save slot (captured by the exe
   save-builder trampoline), +0x48 Running-boundary fn, +0x4C barrel due, +0x50 island
   pending flag, +0x54 island due, +0x58 barrel pending flag.  Nothing debug-only is
   published into this page. */
#define VV3_WORLD_DRAWFN_PTR_SLOT  0x006E0004u
#define VV3_RUNNING_BOUNDARY_PTR_SLOT 0x006E0048u

/* The companion can be loaded by an unpatched executable (or inspected by a
   tool) before the patch-owned .vv3md section exists.  Do not let DllMain
   write the fixed slots in that case.  Require one committed writable region
   covering the complete 0x1000-byte data page before publishing any pointer. */
static BOOL vv3_mask_data_page_writable(void) {
    MEMORY_BASIC_INFORMATION info;
    UINT_PTR begin = (UINT_PTR)0x006E0000u;
    UINT_PTR end = begin + 0x1000u;
    UINT_PTR region_begin;
    UINT_PTR region_end;
    DWORD protection;
    SIZE_T queried = VirtualQuery(
        (LPCVOID)begin, &info, sizeof(info)
    );
    if (queried != sizeof(info) || info.State != MEM_COMMIT) return FALSE;
    region_begin = (UINT_PTR)info.BaseAddress;
    region_end = region_begin + info.RegionSize;
    if (region_begin > begin || region_end < end) return FALSE;
    protection = info.Protect;
    if ((protection & (PAGE_GUARD | PAGE_NOACCESS)) != 0) return FALSE;
    switch (protection & 0xFFu) {
    case PAGE_READWRITE:
    case PAGE_WRITECOPY:
    case PAGE_EXECUTE_READWRITE:
    case PAGE_EXECUTE_WRITECOPY:
        return TRUE;
    default:
        return FALSE;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        module_instance = instance;
        if (!vv3_mask_data_page_writable()) return TRUE;
        *(void **)(UINT_PTR)VV3_WORLD_DRAWFN_PTR_SLOT  = (void *)&VV3WorldMaskDrawAt;
        /* No cursor/held function pointer is published.  The stock calls at 0x434357 and
           0x4344B3 are both inside the same three-style timed UI/effect renderer: its
           selector is 0..2, entries are 24 bytes, elapsed time is compared with 0x12C and
           0x7080, and no villager record reaches either call.  Their bytes remain stock until
           a player trace proves the real grab and held-render boundaries. */
        *(void **)(UINT_PTR)VV3_RUNNING_BOUNDARY_PTR_SLOT = (void *)&VV3RunningMaskBoundary;
    }
    return TRUE;
}

/* ---- Heathen-mask overlay atlas (Detail-screen render support) ----
   The Detail head-draw hook draws the villager head, then (if the villager's
   mask byte record+0xED0 is 1..5) draws a mask cell on top from a DEDICATED mask
   atlas, Images/heathen_masks.png (8 directional cols x 5 mask rows).  Loading a
   game sprite atlas requires the game's own allocator + loader (the atlas object
   is a game-internal type), so this export builds it once through those exe
   routines and caches the result -- keeping the ~90 bytes of one-time load code
   (and the filename string) in the DLL so the exe render cave stays tiny.  It
   never touches save data.  These absolute addresses are fixed: the game exe is
   non-ASLR (image base 0x00400000) and loaded in this process.

     0x0046EC93  game allocator(size) -> ptr (cdecl, caller-cleaned)
     0x0040AF10  atlas loader(this=ecx, filename, cols, rows) -> atlas (ret 0xC)

   Returns the loaded atlas object pointer (NULL if the load fails, e.g. the PNG
   is missing -- the render cave then simply skips the mask, so a missing asset
   degrades to "no mask", never a crash).  Called lazily from the render hook, so
   the graphics subsystem is always up by the time this runs. */
static void *g_mask_atlas;

/* Compare an installed file with the exact embedded RCDATA.  A merely present PNG
   is not enough: the stock loader assumes the canonical 520x725 atlas and can
   dereference an incomplete/stale image while constructing its object. */
static BOOL vv3_file_matches_blob(const wchar_t *path, const void *data, DWORD size) {
    HANDLE fh;
    LARGE_INTEGER length;
    unsigned char buffer[4096];
    DWORD offset = 0, want, got;
    BOOL same = TRUE;
    fh = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                     FILE_ATTRIBUTE_NORMAL, NULL);
    if (fh == INVALID_HANDLE_VALUE) return FALSE;
    if (!GetFileSizeEx(fh, &length) || length.QuadPart != (LONGLONG)size) {
        CloseHandle(fh);
        return FALSE;
    }
    while (offset < size) {
        want = size - offset;
        if (want > (DWORD)sizeof(buffer)) want = (DWORD)sizeof(buffer);
        if (!ReadFile(fh, buffer, want, &got, NULL) || got != want
            || memcmp(buffer, (const unsigned char *)data + offset, got) != 0) {
            same = FALSE;
            break;
        }
        offset += got;
    }
    CloseHandle(fh);
    return same;
}

/* Self-deploy the canonical embedded atlas (RCDATA 5000) into
   <game>\Images\heathen_masks.png (the game's own sprite loader reads it there,
   so it stays in place, not in the patcher's folder).  Existing
   non-canonical/stale art is replaced through a sibling temp file and an atomic
   MoveFileExW publish.  Wide paths from the executable's own path
   (native/shared/patcher_files.h), so a game folder the ANSI code page cannot
   spell still gets its atlas.  The return value
   is deliberately part of the loader gate: no valid canonical file means the
   unsafe game atlas constructor is never called. */
static BOOL vv3_extract_mask_atlas(void) {
    wchar_t images[VVFP_PATCHER_FILES_PATH_CAP];
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    wchar_t tmp[VVFP_PATCHER_FILES_PATH_CAP];
    HRSRC res;
    HGLOBAL blob;
    const void *data;
    DWORD size, written;
    HANDLE fh;
    BOOL ok;
    /* All three names, or nothing is written. */
    if (vvfp_game_file_path_w(images, VVFP_PATCHER_FILES_PATH_CAP, "Images") == 0
        || vvfp_game_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, "Images\\heathen_masks.png") == 0
        || vvfp_game_file_path_w(tmp, VVFP_PATCHER_FILES_PATH_CAP, "Images\\heathen_masks.tmp") == 0) {
        return FALSE;
    }
    if (!CreateDirectoryW(images, NULL)
        && GetLastError() != ERROR_ALREADY_EXISTS) return FALSE;
    res = FindResourceA(module_instance, MAKEINTRESOURCEA(5000), RT_RCDATA);
    if (res == NULL) return FALSE;
    size = SizeofResource(module_instance, res);
    blob = LoadResource(module_instance, res);
    if (blob == NULL || size == 0) return FALSE;
    data = LockResource(blob);
    if (data == NULL) return FALSE;
    if (vv3_file_matches_blob(path, data, size)) return TRUE;
    /* Write to a sibling ".tmp" first, verify the FULL payload landed, then publish
       with MoveFileExA.  A short/interrupted write can never leave a truncated
       heathen_masks.png that the loader could consume. */
    fh = CreateFileW(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS,
                     FILE_ATTRIBUTE_NORMAL, NULL);
    if (fh == INVALID_HANDLE_VALUE) return FALSE;
    written = 0;
    ok = WriteFile(fh, data, size, &written, NULL);
    CloseHandle(fh);
    if (!ok || written != size) {                    /* short write -> discard staging */
        DeleteFileW(tmp);
        return FALSE;
    }
    if (!MoveFileExW(tmp, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileW(tmp);
        return FALSE;
    }
    return vv3_file_matches_blob(path, data, size);
}

static int g_mask_atlas_tried;

/* The VV3 atlas object shape is known from the stock loader contract.  Guard the
   object read and all required dimensions before caching it; a malformed loader
   result therefore degrades to no mask instead of reaching 0x42E5E0. */
static BOOL vv3_mask_atlas_shape_valid(void *atlas) {
    BOOL valid = FALSE;
    if (atlas == NULL) return FALSE;
    __try {
        valid = (*(void **)((unsigned char *)atlas + 0x04) != NULL
            && *(int *)((unsigned char *)atlas + 0x08) == 8
            && *(int *)((unsigned char *)atlas + 0x0C) == 5
            && *(int *)((unsigned char *)atlas + 0x10) == 65
            && *(int *)((unsigned char *)atlas + 0x14) == 145);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        valid = FALSE;
    }
    return valid;
}

__declspec(dllexport) void *__stdcall VV3GetMaskAtlas(void) {
    static const char mask_atlas_name[] = "heathen_masks.png";
    void *atlas = NULL, *atlas_object = NULL;
    if (g_mask_atlas != NULL) return g_mask_atlas;
    if (g_mask_atlas_tried) return NULL;
    g_mask_atlas_tried = 1;
    if (!vv3_extract_mask_atlas()) return NULL;
    __try {
        __asm {
            push 0x34               /* atlas object size (matches the game's own) */
            mov  eax, 0x0046EC93
            call eax                /* eax = fresh atlas object                    */
            add  esp, 4
            mov  atlas_object, eax
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        atlas_object = NULL;
    }
    /* Never call the image loader with a null/invalid allocator result. */
    if (atlas_object == NULL) return NULL;
    __try {
        __asm {
            mov  ecx, atlas_object    /* this = the object                         */
            push 5                    /* rows (5 masks)                            */
            push 8                    /* cols (8 directional frames)               */
            lea  eax, mask_atlas_name
            push eax                  /* filename                                  */
            mov  eax, 0x0040AF10
            call eax                  /* loader(this, name, 8, 5) -> eax = atlas   */
            mov  atlas, eax
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        atlas = NULL;
    }
    if (!vv3_mask_atlas_shape_valid(atlas)) return NULL;
    g_mask_atlas = atlas;
    return g_mask_atlas;
}

/* These old SDL2 games run "fullscreen" as a WS_EX_TOPMOST borderless window,
   so a normal owned dialog is painted *behind* the game and can't be reached.
   Lift the dialog above the game and center it on the game's monitor.  Called
   at WM_INITDIALOG for every dialog the patch shows.  A no-op in windowed mode
   beyond re-centering, which is harmless. */
static void center_topmost_on_owner(HWND window) {
    HWND owner = GetWindow(window, GW_OWNER);
    HMONITOR monitor = MonitorFromWindow(owner ? owner : window,
                                         MONITOR_DEFAULTTONEAREST);
    MONITORINFO mi;
    RECT rc;
    int win_w, win_h, x, y;

    mi.cbSize = sizeof(mi);
    if (!GetMonitorInfoA(monitor, &mi)) {
        SetWindowPos(window, HWND_TOPMOST, 0, 0, 0, 0,
                     SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
        SetForegroundWindow(window);
        return;
    }
    GetWindowRect(window, &rc);
    win_w = rc.right - rc.left;
    win_h = rc.bottom - rc.top;
    x = mi.rcMonitor.left + (mi.rcMonitor.right - mi.rcMonitor.left - win_w) / 2;
    y = mi.rcMonitor.top + (mi.rcMonitor.bottom - mi.rcMonitor.top - win_h) / 2;
    SetWindowPos(window, HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_SHOWWINDOW);
    SetForegroundWindow(window);
}

/* Make the upgrade menus usable in fullscreen, exactly the way the other VV
   games' shipped patches do.  VV3 runs "fullscreen" as a topmost SDL2 window
   covering the monitor.  When our modal dialog takes the foreground, SDL's
   default behavior MINIMIZES that window (the SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS
   hint) -- and minimizing/restoring the SDL surface while a modal blocks the
   render loop is the hazardous transition that left the game black and hung
   behind the menu.  The fix (see native/vv2_origins_icons, vv4_origins_icons):
   turn that hint OFF so the game stays fullscreen and visible behind the
   dialog; the dialog is then lifted above the fullscreen surface and to the
   foreground at WM_INITDIALOG (center_topmost_on_owner).  SDL2.dll is already
   loaded by the game and re-reads the hint on focus loss, so setting it before
   we show any dialog / message box is enough.  We touch no window, engine, or
   render state -- so nothing can corrupt the surface or hang the loop. */
static void vv3_prep_fullscreen(void) {
    HMODULE sdl = GetModuleHandleA("SDL2.dll");
    if (sdl != NULL) {
        typedef int(__cdecl * set_hint_t)(const char *, const char *);
        set_hint_t set_hint = (set_hint_t)GetProcAddress(sdl, "SDL_SetHint");
        if (set_hint != NULL) {
            set_hint("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0");
        }
    }
}

/* Kept for call-site compatibility: prep fullscreen before a modal; there is
   nothing to restore afterward, so end_modal_over_game is a no-op. */
static HWND begin_modal_over_game(void) {
    vv3_prep_fullscreen();
    return NULL;
}

static void end_modal_over_game(HWND owner) {
    (void)owner;
}


/* Villager record array.  The population manager's address is read from the
   executable's own `mov ecx, MANAGER` at 0x4279B3 (the call that loads the
   villager sprites), and the records start 0x14 after it; the slot bound is
   the 0x42883A immediate the robe fan-out reads.  The stock build has the
   manager at 0x59E110 and 150 slots; 256 Villagers (Experimental) moves the
   manager to 0x800000 and has 256.  Reading both from the image lets this one
   DLL serve either build.

   A slot counts as OCCUPIED whenever its active field is set, whether or not
   the villager in it is alive. That is the whole point: an unburied skeleton
   still holds its record, and the game's own population counter skips it
   (health <= 0), so a village full of bodies reads as small while its slots
   are nearly all taken. The barrel then spawns fewer children than it charged
   for -- sometimes none. */
/* Both immediates lie inside the executable's code.  A harness that runs
   this source in a process of its own (native/shared/orphan_masks_game_harness.c)
   has its own code there, so it names other addresses before the include. */
#ifndef VV3_MANAGER_IMM_VA
#define VV3_MANAGER_IMM_VA   0x4279B4
#endif
static UINT_PTR vv3_population_manager(void) {
    return (UINT_PTR)*(volatile unsigned int *)(UINT_PTR)VV3_MANAGER_IMM_VA;
}
#define VV3_RECORD_BASE      (vv3_population_manager() + 0x14u)
#define VV3_RECORD_STRIDE    0x1F8C
#ifndef VV3_SLOT_BOUND_PTR
#define VV3_SLOT_BOUND_PTR   0x42883A
#endif
#define VV3_OFF_ACTIVE       0xF10
#define VV3_BARREL_CHILDREN  3

/* Whether `wanted` more villagers fit in the records: every record whose
   active BYTE is set (corpses keep theirs) and every baby a pregnant mother
   still owes (+0xE8C pregnant, +0xE90 the litter) is taken.  The active flag
   is one byte, as the allocator 0x45F0C0 tests it: read as a dword it took in
   +0xF11..+0xF13, which freed records keep (Tsunami clears only the byte,
   the record clear only +0xF10..+0xF12), and the babies already promised
   were not counted at all -- the barrel could then take their records and
   their pregnancies ended with no child. */
#define VV3_OFF_PREGNANT     0xE8C
#define VV3_OFF_LITTER       0xE90
static int vv3_has_free_villager_slots(int wanted) {
    unsigned int bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    const unsigned char *record = (const unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    unsigned int index;
    int demand = 0;

    if (bound == 0 || bound > 256) {
        return 1;               /* unrecognised bound -> do not block */
    }
    for (index = 0; index < bound; ++index) {
        if (*(volatile unsigned char *)(record + VV3_OFF_ACTIVE) != 0) {
            ++demand;
            if (*(volatile int *)(record + VV3_OFF_PREGNANT) != 0) {
                demand += *(volatile int *)(record + VV3_OFF_LITTER);
            }
        }
        record += VV3_RECORD_STRIDE;
    }
    return demand + wanted <= (int)bound;
}

/* Duplicate-purchase state for the Tech menu's Island Event and Barrel of
   Babies rows.

   Both are queued by writing a value that may already be there -- the Island
   countdown zeroed, the Barrel flag set -- so buying a second one while the
   first is still pending changes nothing and charges full price anyway.

   The other four games have their executable compute this and hand it over in
   the menu's state word. VV3's payload has no cave space left for that, which
   is exactly what this DLL is for: it runs inside the game's own process, so
   it can reach the world manager and read the two values itself. Nothing is
   asked of the executable.

   Both pending answers now come from flags the payload owns -- the Barrel's at
   0x6E0058 and the Island's at 0x6E0050 -- so the row predicate reads plain
   bytes and needs no manager at all. It deliberately does NOT call the getter
   at 0x428B60 that the executable's purchase path uses: that getter is a lazy
   constructor which allocates 0x12FD4 bytes and builds the manager when the
   pointer is null, and merely drawing a menu must not have that side effect.

   The capacity half still walks villager records, from the manager address
   and slot count the executable holds (see vv3_has_free_villager_slots). */
#define VV3_MANAGER_SINGLETON     0x4B309C
#define VV3_ISLAND_COUNTDOWN_OFF  0x12EF4
#define VV3_BARREL_PENDING_FLAG   0x6E0058
/* The purchased Island Event's pending flag, in the patch's own appended data
   page (SECTION_DATA_VA + 0x50), set when the purchase arms the queue and
   cleared once the island-event handler has actually consumed it.

   This must be READ, never re-derived. The countdown field above cannot answer
   the question: the purchase writes clock() + QUEUE_DELAY_SECONDS there, so it
   is non-zero throughout the queue window, and comparing it against a window
   was tried and removed on #249 for three separate reasons. The decisive one is
   that the handler runs only during village gameplay, so an event armed and
   then left overdue in the paused Tech menu is still outstanding while any
   timestamp comparison says otherwise -- which either refuses legitimate
   purchases or re-opens the double charge. The payload and this predicate must
   share one definition of "pending", and the flag is it. */
#define VV3_ISLAND_PENDING_FLAG   0x6E0050
#define VV3_IMMEDIATE_FIXED_PROBE 0x45FEA2
#define VV3_COLLECTION_BASE_PROBE 0x45FEE3
#define VV3_COLLECTION_ADD_SITE   0x45FEE1
#define VV3_POPULATION_MODE_COLLECTION 0x73

/* The scheduler's own clock, 0x403330: converts GetSystemTimeAsFileTime through
   10,000,000 and returns Unix epoch SECONDS -- the same units the purchase
   writes into [manager+0x12EF4]. Calling it is side-effect free (it constructs
   nothing), which is what makes it safe from a menu-draw path. */
#define VV3_SCHEDULER_CLOCK 0x403330

static unsigned int vv3_scheduler_now(void) {
    typedef unsigned int(__cdecl * clock_t_fn)(void);
    return ((clock_t_fn)(UINT_PTR)VV3_SCHEDULER_CLOCK)();
}

static int vv3_barrel_uses_physical_limit(void) {
    /* Immediate Fixed replaces the native bonus calculation at 0x45FEA2;
       Collection Progression raises the base byte at 0x45FEE3 -- or, with 256
       Villagers, whose base of 221 does not fit that byte, calls out of the
       `add esi, base` at 0x45FEE1.  In any of these the intended limit is the
       physical record table (150 slots, or 256 with 256 Villagers), not the
       stock 87/90 population tier. */
    return *(volatile unsigned char *)(UINT_PTR)VV3_IMMEDIATE_FIXED_PROBE == 0xBE
        || *(volatile unsigned char *)(UINT_PTR)VV3_COLLECTION_BASE_PROBE
            == VV3_POPULATION_MODE_COLLECTION
        || *(volatile unsigned char *)(UINT_PTR)VV3_COLLECTION_ADD_SITE == 0xE8;
}

enum {
    VV3_PENDING_ROW_ISLAND = 1,
    VV3_PENDING_ROW_BARREL = 2
};

/* Is this Tech-menu row blocked by an identical purchase already pending?
   Villager-menu rows are never affected. */
/* Why a Tech-menu row is blocked, or VV3_BLOCK_NONE.

   The two causes are distinguished rather than collapsed into a boolean,
   because they call for completely different things from the player: a queued
   event clears itself in seconds, while a full village needs them to act. The
   row used to be drawn as a disabled button reading "Unavailable", which said
   neither. */
enum {
    VV3_BLOCK_NONE = 0,
    VV3_BLOCK_ALREADY_PENDING = 1,
    VV3_BLOCK_NO_VILLAGER_SLOTS = 2
};

#define VV3_ROW_STATE_MAX 16
static int vv3_block_reasons[VV3_ROW_STATE_MAX];

static const char *vv3_block_reason_text(int reason, int row) {
    if (reason == VV3_BLOCK_NO_VILLAGER_SLOTS) {
        return "There is not enough room in the village for the three children "
               "a barrel brings.\n\nThree villager slots have to be free. A "
               "villager who has died still occupies a slot until they are "
               "buried, and a pregnancy holds one too, so burying any remains "
               "may be enough to free the space.";
    }
    if (row == VV3_PENDING_ROW_ISLAND) {
        return "An island event has already been bought and is on its way."
               "\n\nIt arrives a few seconds after this screen closes. Buying "
               "it again would charge you a second time for the same event, "
               "so close this screen and wait for it to arrive.";
    }
    return "A barrel of babies has already been bought and is on its way."
           "\n\nIt arrives a few seconds after this screen closes. Buying it "
           "again would charge you a second time for the same barrel, so "
           "close this screen and wait for it to arrive.";
}

/* Defined further down, next to the export that shares it. */
static int vv3_barrel_has_room_for_three(void);
/* island_timer_keep.h, included further down: a bought island event is on
   its way until the game's trigger delivers it. */
static int itk_on_its_way(void);

static int vv3_row_block_reason(int villager_menu, int row) {
    if (villager_menu) {
        return VV3_BLOCK_NONE;
    }
    if (row == VV3_PENDING_ROW_BARREL) {
        /* Capacity is checked FIRST, matching the other four games. The two
           causes are independent -- a queued barrel and a full village can hold
           at once -- and "no room" is the more actionable, since waiting clears
           a queue but not a village. Answering "already on its way" to a player
           whose village has since filled up tells them to wait for a barrel
           that will arrive short. */
        /* BOTH capacity questions, because they refuse independently and the
           purchase gate is subject to both. The record scan catches physical
           exhaustion -- skeletons and corpses still occupying slots -- while
           the live cap catches the ordinary case of a village at its current
           mode's population maximum with records to spare. Asking only the
           scan left the row reading "Buy" right up to the cap, and the
           preflight then refused the purchase the row had just offered. */
        if (!vv3_has_free_villager_slots(VV3_BARREL_CHILDREN)
            || !vv3_barrel_has_room_for_three()) {
            return VV3_BLOCK_NO_VILLAGER_SLOTS;
        }
        if (*(volatile unsigned char *)(UINT_PTR)VV3_BARREL_PENDING_FLAG != 0) {
            return VV3_BLOCK_ALREADY_PENDING;
        }
        return VV3_BLOCK_NONE;
    }
    if (row != VV3_PENDING_ROW_ISLAND) {
        return VV3_BLOCK_NONE;
    }
    /* A BOUGHT EVENT IS ON ITS WAY UNTIL THE GAME'S TRIGGER DELIVERS IT.
       Both releases of the flag below go by its due second -- this menu
       draw's, and the island handler's frame hook (0x468727 -> 0x47B3B1 ->
       0x6DF380) -- but the Tech screen pauses the game, so an event bought
       there is still due, undelivered, while the screen is open: a menu drawn
       again after its second (after another purchase) released it, and a
       second Island Event could be bought -- two charges, one event.  The
       keeper (native/shared/island_timer_keep.h) knows a bought event from
       its purchase until the trigger's own write for it, whatever the clock;
       while it says so the flag is not released either.  Without the keeper
       installed the flag decides alone, as before. */
    if (itk_on_its_way()) {
        return VV3_BLOCK_ALREADY_PENDING;
    }
    /* Read the payload's own pending flag rather than inferring pending-ness
       from the countdown. The old test was `countdown == 0`, but the purchase
       stores clock() + QUEUE_DELAY_SECONDS there, so the field is NON-zero for
       the whole queue window: the row stayed buyable, and the player could pay
       another 30,000 points to overwrite the same due stamp. See the comment on
       VV3_ISLAND_PENDING_FLAG for why no timestamp comparison can replace it. */
    if (*(volatile unsigned char *)(UINT_PTR)VV3_ISLAND_PENDING_FLAG == 0) {
        return VV3_BLOCK_NONE;
    }
    /* Retire a DELIVERED event before answering.

       The payload sets this flag when it arms the queue; the native handler
       then presents the event once the due stamp is reached. The payload's
       frame hook has no room left to clear the flag -- its slot is 47 bytes
       and the clearing sequence does not fit -- so the retirement lives here,
       in the DLL, which is where logic goes when cave space runs out.

       This is NOT the timestamp-window heuristic removed on #249. That one
       inferred pending-ness from how long ago the stamp was written, which is
       unanswerable while the game is paused. This compares the game's own
       scheduler clock against the due stamp the purchase wrote: strictly
       before it, the event is still queued; at or after it, the handler has
       had its chance to run and the flag is stale.

       The comparison is deliberately one-directional. [manager+0x12EF4] holds
       an epoch-SECONDS due time, and it is NOT known whether the native
       handler zeroes that field or rewrites it to the next natural event, so
       neither "== 0" nor "changed" can be relied on to mean consumed. "The due
       second has passed" is true under both, which is why it is the test used.

       Reading the singleton directly rather than the lazy getter at 0x428B60
       keeps drawing a menu free of side effects, and a null manager leaves the
       flag alone. */
    {
        unsigned char *manager =
            *(unsigned char **)(UINT_PTR)VV3_MANAGER_SINGLETON;
        if (manager != 0) {
            unsigned int due = *(volatile unsigned int *)
                (manager + VV3_ISLAND_COUNTDOWN_OFF);
            unsigned int now = vv3_scheduler_now();
            if (now != 0 && due != 0 && now >= due) {
                *(volatile unsigned char *)(UINT_PTR)VV3_ISLAND_PENDING_FLAG = 0;
                return VV3_BLOCK_NONE;
            }
        }
    }
    return VV3_BLOCK_ALREADY_PENDING;
}

/* Thin wrapper so callers that only need the yes/no answer are unchanged. */
static int vv3_row_purchase_pending(int villager_menu, int row) {
    return vv3_row_block_reason(villager_menu, row) != VV3_BLOCK_NONE;
}


/* Barrel of Babies is the one row whose result the village's current state can
   quietly reduce, so its confirmation says so before the player pays.

   Measured in play: with skeletons lying unburied the barrel delivered two
   children; once villagers had buried some, the same purchase delivered three.
   This is NOT the living-population count -- the games' own counters skip any
   record whose health field is <= 0, so the dead are already excluded there
   and the capacity gate that uses them passed. The reduction happens further
   in, where the spawn places each child, so an unburied body still costs a
   slot. */
#define BARREL_CAPACITY_NOTE \
    "\r\n\r\nNote: unburied villagers still take up room in the village, " \
    "so lying skeletons can reduce how many babies arrive. Bury them first " \
    "for the full three."


/* Story / Cheat Upgrades, The Secret City only: the Recharge Chief Powers
   button, above the Pick Island Event button, while the row is active, as
   The Lost Children's companion adds Pick Gong of Wonder Outcome.  It calls
   "VVFP Story Upgrades.dll"'s VvfpStoryRechargeChiefPowers (already loaded by
   vvfp_story_bridge, by full path), which refuses, charges and recharges; an
   older story companion without that export gets no button.  Not an island
   event, so not under the Island Event row's lock. */
#define VV3_STORY_RECHARGE_ID 4094

typedef int (__stdcall *vv3_story_recharge_fn)(int game, HWND owner);

static vv3_story_recharge_fn vv3_story_recharge(void) {
    HMODULE module;
    if (!vvfp_story_offered(3)) {
        return NULL;
    }
    module = GetModuleHandleA(VVFP_STORY_DLL);
    return module != NULL
        ? (vv3_story_recharge_fn)GetProcAddress(module, "VvfpStoryRechargeChiefPowers")
        : NULL;
}

static void vv3_story_add_recharge_button(HWND dialog) {
    static const int column[] = { VVFP_STORY_CUSTOM_ID, VVFP_STORY_TIME_SKIP_ID };   /* the Revive button comes after */
    HWND pick = GetDlgItem(dialog, VVFP_STORY_PICK_ID);
    RECT rc;
    RECT unit = { 0, 0, 4, 4 };
    int height;
    int i;
    char label[96];
    if (pick == NULL || vv3_story_recharge() == NULL
        || GetDlgItem(dialog, VV3_STORY_RECHARGE_ID) != NULL) {
        return;
    }
    vvfp_story_label(3, "Recharge Chief Powers", label, sizeof label);
    GetWindowRect(pick, &rc);
    MapWindowPoints(NULL, dialog, (POINT *)&rc, 2);
    MapDialogRect(dialog, &unit);
    height = rc.bottom - rc.top;
    /* Above whichever story button is highest in Pick Island Event's column. */
    for (i = 0; i < (int)(sizeof column / sizeof column[0]); ++i) {
        HWND other = GetDlgItem(dialog, column[i]);
        RECT cr;
        if (other != NULL) {
            GetWindowRect(other, &cr);
            MapWindowPoints(NULL, dialog, (POINT *)&cr, 2);
            if (cr.left == rc.left && cr.top < rc.top) {
                rc.top = cr.top;
            }
        }
    }
    vvfp_story_button(dialog, label, VV3_STORY_RECHARGE_ID,
                      rc.left, rc.top - height - unit.bottom, rc.right - rc.left, height);
}

static int vv3_story_recharge_clicked(HWND dialog) {
    vv3_story_recharge_fn fn = vv3_story_recharge();
    return fn != NULL && fn(3, dialog) == 1;
}


#include "../shared/village_change_log.h" /* what each Origins purchase changed, in the Births and Conceptions log */

/* ---- Everything an Origins purchase changes is logged (the owner, 2026-12-06: "everything is important and
   must be logged for everything in all vv and vf games") ----

   The villagers: vv_change_log_begin when the player has confirmed a row that changes them, and
   vv_change_log_end with the row's name once it has run; the Parentage Export writes the Age, Skills, Likes
   and dislikes, Health and Job records itself.  The village: one "Village changed" record per Island Event,
   Barrel of Babies, doubler bought or removed, and Complete / Reset All Collections.  Time Warp and each step
   of Choose Time Skip Amount: one "Time warp" record.

   The executable does most rows: this menu's dialog confirms the row and returns it, and the payload then
   makes the change.  So the begin is taken when the dialog has returned a confirmed purchase (before any of
   the payload's writes).  Some rows end in a result export of this companion (ShowOriginsUpgradeResult,
   ShowOriginsVillageWideResult); the others -- the Villager Details rows, Full Heal / Cure All and the two
   Collections rows -- show the payload's own result box with no call back here.  For those, a thread timer
   set at the confirmation fires in the first message loop after the payload's write (its result box, or the
   game's own loop): it looks at what the row changes and ends it only when that changed.

   ONLY WHOM THE ROW CHANGED.  The game goes on between the confirmation and the settle, so another villager's
   everyday change (a year older, health going up or down) must never be written as the row's.  A Villager
   Details row changes one villager, and the row itself says how (the payload's own writes): Grant Youth makes
   them younger, Set Age to 18 makes their age exactly 360, Grant Full Mastery leaves every skill 100, Grant
   Running changes their likes or dislikes -- by however little.  The one villager changed so is written alone
   (VillagerChangesEndSlot); when none, or several, were, nothing is.  The menu's next opening (the Details loop reopens it at once) settles a Details or
   Collections row the timer missed, the same way; a village-wide row it never settles: only its timer or
   result, right after the change, can tell what that row changed in everyone.

   The confirmed row is remembered until it is settled: a result for any other row never ends it, a refused
   or no-change purchase ends nothing.
   Without the Parentage Export every call does nothing. */
#define VV3_LOG_GAME 3
#define VV3_LOG_TECH 0x00582644u        /* the tech points the menus charge */
#define VV3_LOG_DOUBLERS 0x005824D0u    /* bit 0 the Tech Point Doubler, bit 1 the Food Point Doubler */
#define VV3_LOG_FOUND 0x0058F438u       /* collectible id's found count at +id*4 (the Collections rows, 52..99) */
#define VV3_LOG_AGE 0xDC4
#define VV3_LOG_HEALTH 0xE78
#define VV3_LOG_SICK 0xE89              /* byte */
#define VV3_LOG_SKILLS 0xEAC            /* 5 ints */
#define VV3_LOG_PREF 0xEC0
#define VV3_LOG_LIKES 0xFB4             /* 3 ints, then the 3 Dislikes at 0xFC0 */

static int vv3_log_ok;                  /* the dialog's Buy was confirmed (not a doubler's Remove) */
static int vv3_log_row = -1;            /* the confirmed row awaiting its result; -1 none */
static int vv3_log_detail;              /* 1: a Villager Details row, 0: a Tech row */
static int vv3_log_tech_before;         /* tech points when it was confirmed */
static int vv3_log_flag_before;         /* the doubler's bit when it was confirmed */
static int vv3_log_found_before;        /* collectibles found when it was confirmed */
static unsigned int vv3_log_sig_before; /* the villagers' changeable fields when it was confirmed */
static UINT_PTR vv3_log_timer;          /* the settle timer, 0 none */
/* Each record's age, skills, likes and dislikes when a Villager Details row was confirmed (vv3_log_target). */
static struct {
    int active;
    int age;
    int skills[5];
    int prefs[6];
} vv3_log_before[256];
static unsigned int vv3_log_before_bound;

/* The rows' names as the player sees them on the buttons (English). */
static const char *vv3_log_name(int is_detail, int row) {
    if (is_detail) {
        return row >= 0 && row < 4 ? detail_names[row] : NULL;
    }
    return row >= 0 && row < (int)(sizeof tech_names / sizeof tech_names[0]) ? tech_names[row] : NULL;
}

/* A fingerprint of every occupied record's fields the villager rows change (the Parentage Export's own:
   age, health, sickness, skills, job, likes and dislikes), to tell whether a row the payload runs changed
   anything. */
static unsigned int vv3_log_villager_sig(void) {
    unsigned int bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    const unsigned char *rec;
    unsigned int h = 2166136261u, i;
    int k;
    if (vv3_population_manager() == 0u || bound == 0u || bound > 256u) {
        return 0u;
    }
    rec = (const unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    for (i = 0; i < bound; ++i, rec += VV3_RECORD_STRIDE) {
        int fields[16];
        const unsigned char *p = (const unsigned char *)fields;
        if (rec[VV3_OFF_ACTIVE] == 0) {
            continue;
        }
        fields[0] = (int)i;
        fields[1] = *(const int *)(rec + VV3_LOG_AGE);
        fields[2] = *(const int *)(rec + VV3_LOG_HEALTH);
        fields[3] = rec[VV3_LOG_SICK];
        fields[4] = *(const int *)(rec + VV3_LOG_PREF);
        for (k = 0; k < 5; ++k) {
            fields[5 + k] = *(const int *)(rec + VV3_LOG_SKILLS + 4 * k);
        }
        for (k = 0; k < 6; ++k) {
            fields[10 + k] = *(const int *)(rec + VV3_LOG_LIKES + 4 * k);
        }
        for (k = 0; k < (int)sizeof fields; ++k) {
            h = (h ^ p[k]) * 16777619u;
        }
    }
    return h;
}

/* The fields a Villager Details row changes, of every record, as they are now. */
static void vv3_log_keep_records(void) {
    unsigned int bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    const unsigned char *rec = (const unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    unsigned int i;
    int k;
    vv3_log_before_bound = 0u;
    if (vv3_population_manager() == 0u || bound == 0u || bound > 256u) {
        return;
    }
    for (i = 0; i < bound; ++i, rec += VV3_RECORD_STRIDE) {
        vv3_log_before[i].active = rec[VV3_OFF_ACTIVE] != 0;
        vv3_log_before[i].age = *(const int *)(rec + VV3_LOG_AGE);
        for (k = 0; k < 5; ++k) {
            vv3_log_before[i].skills[k] = *(const int *)(rec + VV3_LOG_SKILLS + 4 * k);
        }
        for (k = 0; k < 6; ++k) {
            vv3_log_before[i].prefs[k] = *(const int *)(rec + VV3_LOG_LIKES + 4 * k);
        }
    }
    vv3_log_before_bound = bound;
}

/* The one record Villager Details row `row` changed, as the payload changes it (any amount): Grant Youth
   (0) younger; Grant Full Mastery (1) every skill 100 and one of them changed; Grant Running (2) its likes or
   dislikes changed; Set Age to 18 (3) its age now 360 and not before.  -1 when no record, or more than one,
   changed so. */
static int vv3_log_target(int row) {
    unsigned int bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    const unsigned char *rec = (const unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    unsigned int i;
    int k, found = -1;
    if (vv3_log_before_bound == 0u || bound != vv3_log_before_bound || vv3_population_manager() == 0u) {
        return -1;
    }
    for (i = 0; i < bound; ++i, rec += VV3_RECORD_STRIDE) {
        int age = *(const int *)(rec + VV3_LOG_AGE);
        int grew = age - vv3_log_before[i].age;
        int mastered = 1, raised = 0, prefs = 0;
        if (!vv3_log_before[i].active || rec[VV3_OFF_ACTIVE] == 0) {
            continue;
        }
        for (k = 0; k < 5; ++k) {
            int skill = *(const int *)(rec + VV3_LOG_SKILLS + 4 * k);
            mastered &= skill == 100;
            raised |= skill != vv3_log_before[i].skills[k];
        }
        for (k = 0; k < 6; ++k) {
            prefs |= *(const int *)(rec + VV3_LOG_LIKES + 4 * k) != vv3_log_before[i].prefs[k];
        }
        if (row == 0 ? grew < 0
            : row == 1 ? mastered && raised
            : row == 2 ? prefs
            : row == 3 && age == 360 && vv3_log_before[i].age != 360) {
            if (found >= 0) {
                return -1;                  /* two villagers: not one row's */
            }
            found = (int)i;
        }
    }
    return found;
}

/* End a confirmed row: a Villager Details row writes only the villager it changed (nothing when none is
   certain); a village-wide row, everyone. */
static void vv3_log_end(int is_detail, int row) {
    if (is_detail) {
        int target = vv3_log_target(row);
        if (target >= 0) {
            vv_change_log_end_slot(VV3_LOG_GAME, vv3_log_name(is_detail, row), target);
        } else {
            vv_change_log_end(VV3_LOG_GAME, NULL);          /* forgets the copy, writes nothing */
        }
        return;
    }
    vv_change_log_end(VV3_LOG_GAME, vv3_log_name(is_detail, row));
}

/* The collectibles found (ids 52..99, the ones the Collections rows set and clear). */
static int vv3_log_found(void) {
    int id, n = 0;
    for (id = 52; id < 100; ++id) {
        n += *(volatile int *)(UINT_PTR)(VV3_LOG_FOUND + 4u * (unsigned int)id) != 0;
    }
    return n;
}

/* 1 when (is_detail, row) is the confirmed row awaiting its result; it is forgotten either way. */
static int vv3_log_take(int is_detail, int row) {
    int match = vv3_log_row >= 0 && vv3_log_row == row && vv3_log_detail == is_detail;
    if (match) {
        vv3_log_row = -1;
        if (vv3_log_timer != 0) {
            KillTimer(NULL, vv3_log_timer);
            vv3_log_timer = 0;
        }
    }
    return match;
}

/* The confirmed row's result: it ran, so what it changed in the villagers is written. */
static void vv3_log_villagers_changed(int is_detail, int row) {
    if (vv3_log_take(is_detail, row)) {
        vv3_log_end(is_detail, row);
    }
}

/* One "Village changed" record: `what` (lines), the tech points spent when they changed, the row. */
static void vv3_log_village(int row, const char *what, int tech_before, int with_tech) {
    char lines[384];
    char line[128];
    int now = *(volatile int *)(UINT_PTR)VV3_LOG_TECH;
    lstrcpyA(lines, what);
    if (with_tech && now != tech_before) {
        wsprintfA(line, "  Tech points: %d -> %d\n", tech_before, now);
        lstrcatA(lines, line);
    }
    wsprintfA(line, "  Changed by: %s\n", vv3_log_name(0, row));
    lstrcatA(lines, line);
    vv_change_log_village(VV3_LOG_GAME, VV_KIND_VILLAGE, lines);
}

/* Island Event, Barrel of Babies or a doubler bought ("<row> completed."). */
static void vv3_log_village_bought(int row) {
    char what[128];
    int now;
    if (!vv3_log_take(0, row)) {
        return;
    }
    if (row == 1 || row == 2) {
        wsprintfA(what, "  %s: on its way\n", vv3_log_name(0, row));
    } else {
        now = (*(volatile int *)(UINT_PTR)VV3_LOG_DOUBLERS & (row == 3 ? 1 : 2)) != 0;
        wsprintfA(what, "  %s: %s -> %s\n", vv3_log_name(0, row), vv3_log_flag_before ? "on" : "off",
                  now ? "on" : "off");
    }
    vv3_log_village(row, what, vv3_log_tech_before, 1);
}

/* A doubler removed ("<row> was removed."): the payload cleared its bit (it is only reached for an owned
   doubler, with no confirmation and no charge). */
static void vv3_log_village_removed(int row) {
    char what[128];
    wsprintfA(what, "  %s: on -> off\n", vv3_log_name(0, row));
    vv3_log_village(row, what, 0, 0);
}

/* The rows whose result the payload shows itself: settled by what they change.  `reopened`: the menu's next
   opening, which never settles a village-wide row (see above). */
static void vv3_log_settle(int reopened) {
    int row = vv3_log_row;
    int is_detail = vv3_log_detail;
    if (vv3_log_timer != 0) {
        KillTimer(NULL, vv3_log_timer);
        vv3_log_timer = 0;
    }
    if (row < 0) {
        return;
    }
    vv3_log_row = -1;
    if (is_detail || (row >= 5 && row <= 8)) {
        if (reopened && !is_detail) {
            vv_change_log_end(VV3_LOG_GAME, NULL);          /* forgets the copy, writes nothing */
        } else if (vv3_log_villager_sig() != vv3_log_sig_before) {
            vv3_log_end(is_detail, row);
        } else {
            vv_change_log_end(VV3_LOG_GAME, NULL);
        }
    } else if (row == 9 || row == 10) {
        int found = vv3_log_found();
        if (found != vv3_log_found_before) {
            char what[96];
            wsprintfA(what, "  Collectibles found: %d -> %d\n", vv3_log_found_before, found);
            vv3_log_village(row, what, vv3_log_tech_before, 1);
        }
    }
    /* Island Event, Barrel of Babies and the doublers log only from their own result codes. */
}

static VOID CALLBACK vv3_log_timer_proc(HWND window, UINT message, UINT_PTR id, DWORD time) {
    (void)window;
    (void)message;
    (void)time;
    KillTimer(NULL, id);
    if (id == vv3_log_timer) {
        vv3_log_timer = 0;
        vv3_log_settle(0);
    }
}

/* The dialog returned a confirmed purchase of (is_detail, row): nothing has changed yet. */
static void vv3_log_confirmed(int is_detail, int row) {
    vv3_log_row = -1;
    if (vv3_log_name(is_detail, row) == NULL) {
        return;
    }
    if (!is_detail && (row == 0 || row > 10)) {
        return;     /* Time Warp, the Equal Division / skill preference rows (their own begin), Change Appearance for All */
    }
    vv3_log_detail = is_detail;
    vv3_log_row = row;
    vv3_log_tech_before = *(volatile int *)(UINT_PTR)VV3_LOG_TECH;
    vv3_log_flag_before = !is_detail && (row == 3 || row == 4)
        && (*(volatile int *)(UINT_PTR)VV3_LOG_DOUBLERS & (row == 3 ? 1 : 2)) != 0;
    vv3_log_found_before = !is_detail && (row == 9 || row == 10) ? vv3_log_found() : 0;
    vv3_log_sig_before = 0u;
    if (is_detail || (row >= 5 && row <= 8)) {
        vv3_log_sig_before = vv3_log_villager_sig();
        if (is_detail) {
            vv3_log_keep_records();
        }
        vv_change_log_begin(VV3_LOG_GAME);
    }
    /* Every row: a refusal the payload shows itself ("Not enough tech points.") is settled there too. */
    vv3_log_timer = SetTimer(NULL, 0, USER_TIMER_MINIMUM, vv3_log_timer_proc);
}


static INT_PTR CALLBACK upgrade_dialog(
    HWND window,
    UINT message,
    WPARAM wparam,
    LPARAM lparam
) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &vk_handled)) {
        return vk_handled;
    }
    if (message == WM_INITDIALOG) {
        int villager_menu = (lparam & STATE_VILLAGER) != 0;
        s_villager_menu = villager_menu;
        s_dialog_state = (int)lparam;
        vv3_log_ok = 0;
        int row_count = villager_menu
            ? 5
            : ((lparam & STATE_RUNNING_ONLY) != 0
                ? 7
                : ((lparam & STATE_FULL_MASTERY_ONLY) != 0
                    ? 8
                    : ((lparam & STATE_VILLAGE_WIDE) != 0 ? 9 : 6)));
        int row;
        int blocked;
        /* Hide EVERY badge the dialog can carry, not just the first nine.
           The tech menu runs to 17 rows (6 base + 3 village-wide grants +
           Complete/Reset Collections + two Equal Division rows + Change
           Appearance for All + Clear All Skill Preferences + two Check
           Highest Skill rows).  The resource creates those badges VISIBLE, so
           stopping at 9 left rows 9-13 showing a green checkmark permanently,
           whatever the player owned.  The show loop below re-shows only the
           rows whose owned bit is set, and the exe sets only bits 3 and 4 --
           the Tech and Food Point Doublers -- so those two rows are the only
           ones that can ever display a checkmark, and only while owned in the
           current save.  GetDlgItem returns NULL for a row this game does not
           declare and ShowWindow(NULL, ...) is a harmless no-op. */
        for (row = 0; row < VV3_ROW_STATE_MAX; ++row) {
            vv3_block_reasons[row] = VV3_BLOCK_NONE;
        }
        for (row = 0; row < 17; ++row) {
            ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_HIDE);
        }
        for (row = 0; row < row_count; ++row) {
            blocked = vv3_row_block_reason(villager_menu, row);
            if (blocked != VV3_BLOCK_NONE) {
                /* Enabled on purpose: a disabled button swallows the click,
                   so there would be nothing to explain the refusal with. */
                vv3_block_reasons[row] = blocked;
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Why not?");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
                continue;
            }
            if ((lparam & (1 << row)) != 0) {
                /* Only the two Doublers may ever show a green check, and only
                   while they are owned in the current save. Every other row --
                   including the Details menu's already-satisfied rows, whose
                   state bits 0-3 the callers deliberately set -- keeps its
                   badge hidden and conveys state through the button instead. */
                if (!villager_menu && (row == 3 || row == 4)) {
                    ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_SHOW);
                }
                if (villager_menu) {
                    EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), FALSE);
                } else if (row == 3 || row == 4) {
                    SetDlgItemTextA(window, ID_BUY_FIRST + row, "Remove");
                } else {
                    EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), FALSE);
                }
            } else if ((lparam & (1 << (8 + row))) != 0) {
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Unavailable");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), FALSE);
            }
        }
        /* Story / Cheat Upgrades: every price reads 0, and the Tech menu
           gains Pick Island Event. */
        vvfp_story_relabel(3, window);
        if (!villager_menu) {
            vvfp_story_add_pick_button(3, window);
            vv3_story_add_recharge_button(window);
            /* Revive Buried/Disappeared Villagers: last, its place found among every story button. */
            vvfp_story_add_revive_button(3, window);
        }
        center_topmost_on_owner(window);
        return TRUE;
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        if (command == VV3_STORY_RECHARGE_ID) {
            /* Recharge Chief Powers: not an island event, no lock. */
            if (vv3_story_recharge_clicked(window)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command == VVFP_STORY_REVIVE_ID) {
            /* Revive Buried/Disappeared Villagers: not an island event, no lock. */
            if (vvfp_story_revive_clicked(3, window)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command == VVFP_STORY_PICK_ID || command == VVFP_STORY_CUSTOM_ID
            || command == VVFP_STORY_TIME_SKIP_ID) {
            /* Pick Island Event and Custom Island Event share the Island
               Event row's lock (Choose Time Skip Amount ignores it). */
            int island = vv3_row_block_reason(0, VV3_PENDING_ROW_ISLAND);
            if (vvfp_story_pick_clicked(
                    3, window, (int)command,
                    island != VV3_BLOCK_NONE
                        ? vv3_block_reason_text(island, VV3_PENDING_ROW_ISLAND)
                        : NULL)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command >= ID_BUY_FIRST && command <= ID_BUY_LAST) {
            int row = (int)(command - ID_BUY_FIRST);
            const char *name;
            if (row >= 0 && row < VV3_ROW_STATE_MAX
                && vv3_block_reasons[row] != VV3_BLOCK_NONE) {
                /* Explain and stay open. Falling through would run the
                   purchase path and charge for it. */
                MessageBoxA(window,
                            vv3_block_reason_text(vv3_block_reasons[row], row),
                            "Not right now",
                            MB_OK | MB_ICONINFORMATION);
                return TRUE;
            }
            {
                /* the row's own name row (tech_names.<row> / detail_names.<row>) */
                char stem[96];
                wsprintfA(stem, s_villager_menu ? "vvfp.origins/vv3_full_mastery_candidate.detail_names.%d"
                                                : "vvfp.origins/vv3_full_mastery_candidate.tech_names.%d", row);
                name = vvfp_tr(stem, s_villager_menu ? detail_names[row] : tech_names[row], 0);
            }
            const char *cost = vvfp_story_price_text(
                3, s_villager_menu ? detail_costs[row] : tech_costs[row]);
            /* Owned Tech/Food Doublers (rows 3/4) show an explicit "Remove"
               button. Removal is not a purchase and therefore has no
               confirmation prompt; the caller reports the no-refund result
               after the action-specific removal path completes. */
            int is_remove = !s_villager_menu && (row == 3 || row == 4)
                && (s_dialog_state & (1 << row)) != 0;
            char prompt[1100];
            if (is_remove) {
                EndDialog(window, (INT_PTR)row);
                return TRUE;
            }
            wsprintfA(
                prompt,
                vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.upgrade_dialog.s4",
                        "Do you want to buy %s for %s tech points?\r\nPress OK to confirm, or Cancel.%s", 400),
                name, cost,
                (!s_villager_menu && row == VV3_PENDING_ROW_BARREL)
                    ? vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.BARREL_CAPACITY_NOTE", BARREL_CAPACITY_NOTE, 500) : "");
            if (MessageBoxA(
                    window,
                    prompt,
                    s_villager_menu ? "Villager Upgrades" : "Origins Upgrades",
                    MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST) == IDOK) {
                vv3_log_ok = 1;          /* a purchase, confirmed (show_upgrade_menu begins its log) */
                EndDialog(window, (INT_PTR)row);
            }
            return TRUE;
        }
        if (command == IDCANCEL) {
            EndDialog(window, -1);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, -1);
        return TRUE;
    }
    return FALSE;
}

static int show_upgrade_menu(int villager_menu, int dialog_state) {
    int resource = villager_menu
        ? IDD_ORIGINS_VILLAGER
        : (((dialog_state & STATE_FULL_MASTERY_ONLY) != 0)
            ? IDD_ORIGINS_FULL_MASTERY
            : IDD_ORIGINS_TECH);
    int result;
    /* A row confirmed at the last opening is settled before anything else
       (the Villager Details menu reopens right after its row ran). */
    vv3_log_settle(1);
    /* Story / Cheat Upgrades: this game has no per-frame companion tick, so
       the companion is installed here, before any price is shown or charged
       (every purchase and the Pick Island Event go through this menu). */
    vvfp_story_bridge(3);
    vvfp_cause_bridge(3);  /* cause of death companion: once, fail-open */
    if (villager_menu) {
        dialog_state |= STATE_VILLAGER;
    }
    /* Stop SDL minimizing the game when the dialog takes focus, then show the
       dialog owned by the game window and lift it above the fullscreen surface
       (center_topmost_on_owner at WM_INITDIALOG). */
    begin_modal_over_game();
    result = (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(resource),
        GetForegroundWindow(),
        upgrade_dialog,
        dialog_state
    );
    /* Before any of the payload's writes for this row: the villagers as they
       are, and the tech points, doubler and collectibles for the village's. */
    if (result >= 0 && vv3_log_ok) {
        vv3_log_confirmed(villager_menu, result);
    }
    vv3_log_ok = 0;
    /* Clear All Skill Preferences and Check Highest Skill: confirmed in the
       dialog, run here (the payload cannot route rows past 13), and the menu
       closes as it does after Equal Division of Labor. */
    if (!villager_menu && resource == IDD_ORIGINS_TECH) {
        if (result == VV3_ROW_CLEAR_PREFS) {
            ClearAllSkillPreferences();
            result = -1;
        } else if (result == VV3_ROW_HIGHEST_PARENTING
                   || result == VV3_ROW_HIGHEST_NO_PARENTING) {
            CheckHighestSkill(result == VV3_ROW_HIGHEST_PARENTING);
            result = -1;
        }
    }
    return result;
}

__declspec(dllexport) int __stdcall ShowOriginsUpgradeMenuState(
    int villager_menu,
    int dialog_state
) {
    return show_upgrade_menu(villager_menu, dialog_state);
}

/* The VV1-shaped ShowOriginsUpgradeMenu export that stood here (it read
   A New Home's skill offsets +0x3BC..+0x3CC with a >= 90 test) was removed
   in v1.35.70: The Secret City's executable resolves only
   ShowOriginsUpgradeMenuState, so it never ran. */

/* ---- VV3 village-wide count + VV5-Task9-style result ----
   The payload's village-wide applies don't report counts, so the DLL counts
   affected villagers directly (read-only) using VV3's record layout, before the
   payload applies the change.  Prepare stores the counts and returns whether the
   purchase would change anything (so the payload can refund/skip on a no-op);
   the result reader formats the message from the stored counts. */
#define VV3_REC_BASE   VV3_RECORD_BASE
#define VV3_SLOTS_PTR  VV3_SLOT_BOUND_PTR   /* 0x42883A: the save-state slot bound */
#define VV3_STRIDE     0x1F8Cu
#define VV3_ACTIVE     0xF10   /* byte: 0 = empty slot                */
#define VV3_HEALTH     0xE78   /* int:  <= 0 = not a living villager  */
#define VV3_AGE        0xDC4   /* int:  360 = 18 years                */
#define VV3_SKILL0     0xEAC   /* 5 ints, +4 each; 100 = mastered     */
#define VV3_LIKES      0xFB4   /* 3 ints; 38 = running; -1 = empty    */
#define VV3_DISLIKES   0xFC0   /* 3 ints; 38 = running                */
#define VV3_RUN_PREF   38
#define VV3_GENDER     0xDC8   /* byte: 0 = male, 1 = female          */
#define VV3_NAME       0xDD4   /* the villager's own name             */
/* 0x19, not 0x18: the game's own burial writer at 0x455032 copies this field
   with `push 0x19; lea ecx,[ebp+0xDD4]; call 0x46F780` (strncpy), so it holds
   25 characters.  Reading 24 made two villagers whose names differ only in the
   final character hash identically. */
#define VV3_NAME_LEN   0x19
#define VV3_HEAD_OFF   0xDF0   /* int: head sprite; the chooser REWRITES it  */
#define VV3_BODY_OFF   0xDF4   /* int: body sprite; the chooser REWRITES it  */
#define VV3_CHIEF      0xE80   /* byte: != 0 = Tribal Chief (no pref) */
#define VV3_PREF       0xEC0   /* int:  -1 none, 0..4 preferred skill */
#define VV3_TECH_POINTS 0x00582644u  /* int: the tech-point pool the Buy charges */
#define EDL_COST       1000000

/* ---- Cosmetic Heathen-mask store (SAFE: DLL-owned, never the record/save) ----
   The per-villager mask choice can NOT live in a record byte: VV3's record +0xED0
   read 0 statically but the running sim ZEROES it every frame (the same trap that
   killed VV2's +0x480), so a written mask vanishes within a frame.  So the choice
   lives in DLL memory the patch owns -- a 256-entry table keyed by villager slot
   index (index = (record - first record) / 0x1F8C, the id the game itself uses).  The
   villager record and the save file are NEVER written.

   A slot is reused when a villager dies and a newborn takes its place, so each
   stored mask is guarded by an identity fingerprint over gender + 3 Likes + 3
   Dislikes.  Ordinary reads require exactly one matching live villager and
   exactly one matching stored mask.  A whole-village appearance transaction
   may bind a collision group only when it covers every live owner and gives
   the entire group one mask; that intent is encoded as one identical stored
   copy per live owner, and reads require the live/stored counts to remain equal.
   Any incomplete, mixed-mask, or subsequently changed group fails closed.  The
   owned Grant Running writers bracket their exact preference transforms and
   refresh only unique live/stored preimages, so that upgrade cannot cross-tag
   indistinguishable villagers.  A sequential replacement with the same
   fingerprint remains unresolvable without a proven stable identity field.
   Persistence is kept in a sidecar next
   to the active save.  The executable's save-builder hook publishes the active
   positive save number in the patch-owned .vv3md slot below; a change of that
   number clears the in-memory table before the matching sidecar is loaded.
   Render reads via VV3_GetMaskForRecord; the individual chooser writes through
   VV3_SetMaskForRecord, while the village-wide dialog owns its shadow commit. */
#define VV3_MASK_SLOTS 256
#define VV3_MASK_MAX   5             /* 1..5 = Blue/Orange/Red/Purple/Chief; 0=none */

static unsigned char g_vv3_mask[VV3_MASK_SLOTS];
static unsigned int  g_vv3_mask_fp[VV3_MASK_SLOTS];
/* Grant Running changes the same preference arrays used by the slot-shift
   fingerprint.  The boundary export snapshots the pre-write live and stored
   identities, then refreshes only a preimage unique in both populations.  A
   stale or ambiguous entry therefore cannot be retagged merely because a
   village-wide write happened. */
static unsigned int g_vv3_running_before[VV3_MASK_SLOTS];
static unsigned int g_vv3_running_mask_before[VV3_MASK_SLOTS];
static int g_vv3_running_capture;

/* The Origins patch captures the save number at the exact stock save-builder
   entry (0x403290) into this .vv3md word.  Zero is deliberately invalid: no
   mask data is read or written until the game has identified a positive save.
   This is patch-owned memory, not a villager record or a save-file field. */
#define VV3_MASK_SLOT_PTR 0x006E0044u

/* FNV-1a/32 over the current identity fields; Grant Running's owned mutation
   is bracketed by VV3RunningMaskBoundary, so this raw fingerprint can continue
   to protect slot reuse and slot-shift recovery without assuming Likes/Dislikes
   are immutable.  0 -> 1 (0 reserved). */
/* Identity hash over BIRTH-FIXED fields only.
   Gender + Likes + Dislikes alone were not enough: a villager with no
   preferences hashes the same as every other same-gender villager with none,
   so the chooser refused the bind with "The appearance could not be safely
   matched to this villager" -- reported from VV3 against a villager whose
   Likes and Dislikes were both empty.

   The NAME is added because it is fixed for the villager's life, which is what
   the recovery search requires: the mask is found again after a reload by
   searching for this hash, so anything that changes during play would strand it.

   Head and body are deliberately NOT hashed even though they look like birth
   data: the appearance chooser rewrites both (see the head/body writes in the
   individual and village-wide appearance paths), so a head-only edit would
   change the fingerprint and orphan the mask that was stored under the old one.
   Review caught that on #280.  Age and the skills are excluded for the same
   reason -- one day of ageing or a single skill point would lose every mask.

   The name is hashed to its terminator rather than over the whole buffer, so
   uninitialised bytes past the string cannot make two identical names differ. */
static unsigned int vv3_mask_fingerprint(const unsigned char *rec) {
    unsigned int h = 2166136261u;
    const unsigned char *p;
    int i, b;
    h = (h ^ rec[VV3_GENDER]) * 16777619u;
    for (i = 0; i < 3; ++i) {
        p = rec + VV3_LIKES + i * 4;
        for (b = 0; b < 4; ++b) h = (h ^ p[b]) * 16777619u;
    }
    for (i = 0; i < 3; ++i) {
        p = rec + VV3_DISLIKES + i * 4;
        for (b = 0; b < 4; ++b) h = (h ^ p[b]) * 16777619u;
    }
    p = rec + VV3_NAME;
    for (i = 0; i < VV3_NAME_LEN && p[i]; ++i) {
        h = (h ^ p[i]) * 16777619u;
    }
    h = (h ^ 0xFFu) * 16777619u;   /* terminator, so "Lu"+"lli" != "Lulli" */
    return h ? h : 1u;
}

/* Slot index for a record pointer, or -1 if it is not a valid record base. */
static int vv3_mask_index(const void *record) {
    UINT_PTR base = (UINT_PTR)VV3_REC_BASE;
    UINT_PTR p = (UINT_PTR)record;
    UINT_PTR off, idx;
    int slots;
    if (record == NULL || p < base) return -1;
    off = p - base;
    if (off % VV3_STRIDE) return -1;
    idx = off / VV3_STRIDE;
    slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (slots < 0) return -1;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    if (idx >= (UINT_PTR)slots) return -1;
    return (int)idx;
}

/* A raw preference fingerprint is not an identity.  Resolve it only when one
   active/living record owns it; -1 means absent OR ambiguous.  Returning the
   unique slot lets the caller prove that the supplied record is that owner,
   rather than accepting an unrelated pointer with the same hash. */
static int vv3_mask_unique_live_index(unsigned int fp) {
    const unsigned char *rec = (const unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int found = -1;
    int i, slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (fp == 0) return -1;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        if (rec[VV3_ACTIVE] == 0 || *(const int *)(rec + VV3_HEALTH) <= 0)
            continue;
        if (vv3_mask_fingerprint(rec) != fp) continue;
        if (found >= 0) return -1;
        found = i;
    }
    return found;
}

/* Resolve a sidecar fingerprint only when exactly one nonzero mask owns it.
   This check deliberately precedes the same-slot fast path: after a reload or
   compaction, a duplicate live fingerprint could otherwise make the wrong
   stored index look valid. */
static int vv3_mask_unique_stored_index(unsigned int fp) {
    int found = -1;
    int i;
    if (fp == 0) return -1;
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        if (g_vv3_mask[i] == 0 || g_vv3_mask_fp[i] != fp) continue;
        if (found >= 0) return -1;
        found = i;
    }
    return found;
}

/* Count active/living owners for the unique and batch-group proof paths. */
static int vv3_mask_live_fingerprint_count(unsigned int fp) {
    const unsigned char *rec = (const unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int found = 0;
    int i, slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (fp == 0) return 0;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        if (rec[VV3_ACTIVE] == 0 || *(const int *)(rec + VV3_HEALTH) <= 0)
            continue;
        if (vv3_mask_fingerprint(rec) != fp) continue;
        ++found;
    }
    return found;
}

static int vv3_mask_has_duplicate_live_fingerprint(unsigned int fp) {
    return vv3_mask_live_fingerprint_count(fp) >= 2;
}

/* Only a nonzero stored mask is able to reappear through the guarded getter.
   A zero mask/fingerprint pair is already empty and must not make an explicit
   None batch look applicable. */
static int vv3_mask_has_stored_fingerprint(unsigned int fp) {
    int i;
    if (fp == 0) return 0;
    for (i = 0; i < VV3_MASK_SLOTS; ++i)
        if (g_vv3_mask[i] != 0 && g_vv3_mask_fp[i] == fp) return 1;
    return 0;
}

/* ---- The live identities, re-read but not re-hashed (v1.35.71) ----------
   With every villager masked, the render getter asked vv3_mask_unique_live_index
   for every villager drawn: a fingerprint of every record, 256 x 256 FNV
   hashes a frame (about 1.4 ms at 256 villagers).  The hashing, not the
   reading, was the cost.

   This table keeps each record's fingerprint beside a copy of exactly the
   bytes it was hashed from (gender, the 3 Likes + 3 Dislikes, the 25-byte
   name field) and the record's living state.  Every call re-reads EVERY
   record's living state and those bytes, as the old scan did, and hashes again
   only a record whose bytes differ from its copy.  vv3_mask_fingerprint is a
   pure function of those bytes (it reads the name only up to its terminator,
   inside the 25 compared), so after the refresh fp[i] is exactly
   (living ? vv3_mask_fingerprint(record i) : 0) for every slot in the bound:
   nothing is carried across a call unchecked -- not a birth into a freed slot,
   a death, a reload that packs the records, a rename, a Likes change, a
   moved bound or record base -- and namesakes and identical twins hash to
   equal values exactly as before, so the unique-owner and group counts below
   are the old scan's, slot for slot. */
typedef struct {
    unsigned int  prefs[6];        /* VV3_LIKES..VV3_DISLIKES+12, as hashed */
    unsigned char name[VV3_NAME_LEN];
    unsigned char gender;
    unsigned char live;            /* active and health > 0 */
} vv3_live_copy;
static vv3_live_copy g_vv3_live_copy[VV3_MASK_SLOTS];
static unsigned int  g_vv3_live_fp[VV3_MASK_SLOTS];   /* 0 = not a living villager */
static int           g_vv3_live_slots = -1;            /* the bound the table covers */
static UINT_PTR      g_vv3_live_base;
#ifdef VV3_MASK_LIVE_COUNT
static int g_vv3_live_rehashed;                        /* how many records were hashed again */
#endif

/* Brings g_vv3_live_fp up to the records as they are now; returns the bound. */
static int vv3_mask_live_refresh(void) {
    UINT_PTR base = (UINT_PTR)VV3_REC_BASE;
    const unsigned char *rec = (const unsigned char *)base;
    int i, slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    if (slots != g_vv3_live_slots || base != g_vv3_live_base) {
        /* Another bound or record array: no copy is trusted. */
        ZeroMemory(g_vv3_live_copy, sizeof(g_vv3_live_copy));
        ZeroMemory(g_vv3_live_fp, sizeof(g_vv3_live_fp));
        g_vv3_live_slots = slots;
        g_vv3_live_base = base;
    }
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        vv3_live_copy *c = &g_vv3_live_copy[i];
        const unsigned int *prefs = (const unsigned int *)(rec + VV3_LIKES);
        unsigned int differs;
        if (rec[VV3_ACTIVE] == 0 || *(const int *)(rec + VV3_HEALTH) <= 0) {
            c->live = 0;
            g_vv3_live_fp[i] = 0;
            continue;
        }
        /* Every byte the fingerprint can read is compared, the whole
           25-byte name field included. */
        differs = !c->live
            | (c->gender != rec[VV3_GENDER])
            | (c->prefs[0] != prefs[0]) | (c->prefs[1] != prefs[1])
            | (c->prefs[2] != prefs[2]) | (c->prefs[3] != prefs[3])
            | (c->prefs[4] != prefs[4]) | (c->prefs[5] != prefs[5]);
        if (differs || memcmp(c->name, rec + VV3_NAME, VV3_NAME_LEN) != 0) {
            CopyMemory(c->prefs, prefs, sizeof(c->prefs));
            CopyMemory(c->name, rec + VV3_NAME, VV3_NAME_LEN);
            c->gender = rec[VV3_GENDER];
            c->live = 1;
            g_vv3_live_fp[i] = vv3_mask_fingerprint(rec);
#ifdef VV3_MASK_LIVE_COUNT
            ++g_vv3_live_rehashed;
#endif
        }
    }
    return slots;
}

/* vv3_mask_unique_live_index and vv3_mask_live_fingerprint_count over the
   refreshed table (the caller refreshes first, in the same call). */
static int vv3_mask_unique_live_index_in(unsigned int fp, int slots) {
    int i, found = -1;
    if (fp == 0) return -1;
    for (i = 0; i < slots; ++i) {
        if (g_vv3_live_fp[i] != fp) continue;
        if (found >= 0) return -1;
        found = i;
    }
    return found;
}

static int vv3_mask_live_fingerprint_count_in(unsigned int fp, int slots) {
    int i, found = 0;
    if (fp == 0) return 0;
    for (i = 0; i < slots; ++i)
        found += g_vv3_live_fp[i] == fp;
    return found;
}

/* A batch-owned collision group is renderable only while its sidecar still has
   exactly one identical nonzero copy for every active/living owner.  This is a
   positive group proof, not a relaxation of the ordinary uniqueness gate.
   live_count is vv3_mask_live_fingerprint_count(fp), however it was counted. */
static int vv3_mask_stored_group_value_of(unsigned int fp, int live_count) {
    int i, stored_count = 0, value = 0;
    if (fp == 0) return 0;
    if (live_count < 2) return 0;
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        if (g_vv3_mask[i] == 0 || g_vv3_mask_fp[i] != fp) continue;
        if (value == 0)
            value = g_vv3_mask[i];
        else if (value != g_vv3_mask[i])
            return 0;
        ++stored_count;
    }
    return stored_count == live_count ? value : 0;
}


/* A nonempty current slot may be reused only when it is already owned by the
   target fingerprint or when its fingerprint has no active/living owner.  A
   unique or duplicate live owner is foreign state and must be preserved. */
static int vv3_mask_current_slot_writable(int idx, unsigned int target_fp) {
    unsigned int current_fp;
    if (idx < 0 || idx >= VV3_MASK_SLOTS) return 0;
    if (g_vv3_mask[idx] == 0) return 1;
    current_fp = g_vv3_mask_fp[idx];
    if (current_fp == 0 || current_fp == target_fp) return 1;
    if (vv3_mask_unique_live_index(current_fp) >= 0) return 0;
    if (vv3_mask_has_duplicate_live_fingerprint(current_fp)) return 0;
    return 1;
}

static int vv3_mask_current_slot_foreign_live(int idx, unsigned int target_fp) {
    if (idx < 0 || idx >= VV3_MASK_SLOTS || g_vv3_mask[idx] == 0)
        return 0;
    return !vv3_mask_current_slot_writable(idx, target_fp)
        && g_vv3_mask_fp[idx] != target_fp;
}

/* The caller must have prepared the active save slot.  Zero does not claim
   fingerprint ownership and may clear stale/current target state; the apply
   helper preserves a foreign live-owned current slot.  A nonzero bind requires
   the addressed record to be the sole live owner. */
static int vv3_mask_can_set_prepared(const void *record, int mask) {
    const unsigned char *rec = (const unsigned char *)record;
    unsigned int fpv;
    int idx = vv3_mask_index(record);
    if (idx < 0) return 0;
    fpv = vv3_mask_fingerprint(rec);
    /* An individual clear cannot name one member of a collision group.  The
       village-wide shadow transaction owns the only group clear/bind path. */
    if (mask == 0)
        return !vv3_mask_has_duplicate_live_fingerprint(fpv);
    if (vv3_mask_unique_live_index(fpv) != idx) return 0;
    return vv3_mask_current_slot_writable(idx, fpv);
}

/* ---- Sidecar persistence (a file next to the save; never the save itself) ----
   The table is DLL memory, so without this masks would reset on quit.  Each
   active save owns its own sidecar, Documents\LDW\<exe-basename>\
   vvfp_masks_<slot>.dat, holding the mask + fingerprint arrays.  Written on
   every chooser commit (write-through) and read once after the executable
   publishes that save's slot.  All file I/O is in these normal functions,
   never DllMain (loader-lock safe).  A missing/short file leaves the table
   zeroed.  There is intentionally no legacy unsuffixed-file migration. */
/* "MSK4" little-endian.  Was "MSK3" until VV3_NAME_LEN was corrected from 0x18
   to 0x19: every fingerprint written under the old length was computed over 24
   of the field's 25 characters, so a stored sidecar cannot be matched against
   fingerprints computed the new way.  Changing the magic makes those files fail
   the check and leave the table zeroed -- the save restores all-unmasked --
   rather than silently resolving a stale fingerprint onto the wrong villager. */
#define VV3_MASK_MAGIC 0x344B534Du
static int g_vv3_mask_loaded;
static int g_vv3_mask_slot;
/* Set by each load of a slot's file: the slot's "Sex Changes" log is read once, at the first look that finds
   no mask stored (vv3_mask_sex_log_settle, native/shared/sex_change.h). */
static int g_vv3_sex_log_pending;

static void vv3_mask_clear_tables(void) {
    ZeroMemory(g_vv3_mask, sizeof(g_vv3_mask));
    ZeroMemory(g_vv3_mask_fp, sizeof(g_vv3_mask_fp));
    ZeroMemory(g_vv3_running_before, sizeof(g_vv3_running_before));
    ZeroMemory(g_vv3_running_mask_before, sizeof(g_vv3_running_mask_before));
    g_vv3_running_capture = 0;
    g_vv3_sex_log_pending = 0;
}

/* Sidecars are user-writable files, so never publish an unchecked byte as an
   atlas row.  The current MSK3 format is magic + mask[256] + fingerprint[256]
   (the historical unslotted and current per-save files use the same payload),
   and the fingerprint is only meaningful when its paired mask is 1..5.  Drop
   both fields for every invalid mask so reads fail closed to "no mask" and a
   bogus value can never reach (mask - 1) * 8 atlas indexing. */
static void vv3_mask_sanitize_loaded_table(void) {
    int i;
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        if (g_vv3_mask[i] > VV3_MASK_MAX) {
            g_vv3_mask[i] = 0;
            g_vv3_mask_fp[i] = 0;
        }
    }
}

static int vv3_mask_captured_slot(void) {
    int slot = *(int *)(UINT_PTR)VV3_MASK_SLOT_PTR;
    /* The game's own current slot first (its save manager,
       native/shared/game_save_slot.h), then the stub's capture, which can lag
       behind a village made or switched to in this session. */
    return vv_current_save_slot(3, (slot >= 1 && slot <= 5) ? slot : 0);
}

static int vv3_mask_sidecar_path(char *out, int cap, int slot) {
    char docs[MAX_PATH], exe[MAX_PATH], dir[MAX_PATH];
    char *base, *dot, *p;
    DWORD n;
    if (slot < 1 || slot > 5) return 0;
    if (!SHGetSpecialFolderPathA(NULL, docs, CSIDL_PERSONAL, FALSE)) return 0;
    n = GetModuleFileNameA(NULL, exe, MAX_PATH);           /* the GAME exe */
    if (n == 0 || n >= MAX_PATH) return 0;
    base = exe;
    for (p = exe; *p; ++p) if (*p == '\\' || *p == '/') base = p + 1;
    dot = NULL;
    for (p = base; *p; ++p) if (*p == '.') dot = p;
    if (dot) *dot = '\0';                                  /* strip extension */
    if (lstrlenA(docs) + lstrlenA(base) + (int)sizeof("\\" VV_DATA_FOLDER "\\Village Masks - Save 00.dat") + 8 >= cap) return 0;
    wsprintfA(dir, "%s\\LDW", docs);                       CreateDirectoryA(dir, NULL);
    wsprintfA(dir, "%s\\LDW\\%s", docs, base);             CreateDirectoryA(dir, NULL);
    wsprintfA(dir, "%s\\LDW\\%s\\" VV_DATA_FOLDER, docs, base); CreateDirectoryA(dir, NULL);
    /* The masks have a folder of their own inside it, "Village Masks". A
       file an older build left loose in the Data folder is moved in on the
       way (native/shared/data_subfolder.h); if it will not move, the loose
       file is the one read and written, so nothing is shadowed. */
    {
        char name[64];
        lstrcpyA(out, dir);
        wsprintfA(name, "Village Masks - Save %d.dat", slot);
        if (!vv_data_file_path(out, cap, VV_DATA_SUB_MASKS, name, VV_DATA_RESERVE)) {
            return 0;
        }
    }
    /* A player upgrading from a build that wrote the loose name still
       has their masks under it; move them into place. */
    /* A legacy file that exists and will not move means the masks
       are still under the old name. Refuse rather than hand back a
       path to a file that does not exist: an empty table published
       there would overwrite them for good. Found in review. */
    if (!vv_migrate_legacy_sidecar(out, "vvfp_masks_", docs, base, slot)) {
        return 0;
    }
    return 1;
}

/* The load/publish gate for the mask sidecar (native/shared/sidecar_io.h),
   keyed by save slot: a write is refused until this slot's file has loaded,
   been found missing, or -- present but invalid -- been moved aside intact. */
static vv_sidecar_gate g_vv3_mask_gate;

#define VV3_MASK_SIDECAR_BYTES \
    (sizeof(unsigned int) + sizeof(g_vv3_mask) + sizeof(g_vv3_mask_fp))

static int vv3_mask_sidecar_valid(const unsigned char *data, DWORD len,
                                  void *ctx) {
    unsigned int magic;
    (void)ctx;
    if (len < VV3_MASK_SIDECAR_BYTES) return 0;
    memcpy(&magic, data, sizeof(magic));
    return magic == VV3_MASK_MAGIC;
}

static int vv3_mask_write_sidecar_tables(const unsigned char *mask_table,
                                         const unsigned int *fp_table) {
    char path[MAX_PATH];
    unsigned int magic = VV3_MASK_MAGIC;
    const void *parts[3];
    DWORD sizes[3];
    if (g_vv3_mask_slot <= 0) return 0;
    /* NEVER BEFORE THE LOAD SETTLED.  A present file that could not be
       opened, or failed the magic/length check, used to load as an empty
       table which the next write then published over it.  Checked before
       the path is built, so a blocked slot costs no file I/O. */
    if (!vv_sidecar_gate_ready(&g_vv3_mask_gate, g_vv3_mask_slot)) return 0;
    if (!vv3_mask_sidecar_path(path, sizeof(path), g_vv3_mask_slot)) return 0;
    /* Keep the published sidecar intact until the complete payload is durable:
       "<path>.tmp", every write checked, flushed, then moved over it. */
    parts[0] = &magic;      sizes[0] = sizeof(magic);
    parts[1] = mask_table;  sizes[1] = sizeof(g_vv3_mask);
    parts[2] = fp_table;    sizes[2] = sizeof(g_vv3_mask_fp);
    return vv_sidecar_publish(&g_vv3_mask_gate, path, parts, sizes, 3);
}

static int vv3_mask_write_sidecar(void) {
    return vv3_mask_write_sidecar_tables(g_vv3_mask, g_vv3_mask_fp);
}

static void vv3_mask_read_sidecar(int slot) {
    char path[MAX_PATH];
    DWORD got = 0;
    unsigned char file[VV3_MASK_SIDECAR_BYTES];
    /* BUILD THE PATH BEFORE COMMITTING TO THE LOAD.

       This used to latch the one-shot AND clear the tables first, so a
       refused path -- the migration declining because a legacy sidecar
       is locked -- left an empty table marked loaded with no retry.
       When the lock cleared, the next write migrated the real file and
       truncated it with that empty table. Found in review.

       An absent file is different: a fresh slot legitimately has none,
       and that IS settled, or every frame would repeat a read that
       cannot succeed. */
    /* FAIL CLOSED: clear before any exit, so a load that does not complete
       cannot leave the PREVIOUS village's masks on screen. The one-shot is
       latched only once the path is known, so a refused migration is
       retried rather than being recorded as a finished load. */
    vv3_mask_clear_tables();
    vv_sidecar_gate_bind(&g_vv3_mask_gate, slot);
    if (vv_sidecar_gate_throttled(&g_vv3_mask_gate)) return; /* retry window: no I/O */
    if (!vv3_mask_sidecar_path(path, sizeof(path), slot)) {
        vv_sidecar_gate_block(&g_vv3_mask_gate);
        return;
    }
    /* Only a genuinely missing file is settled-and-empty.  A present file
       that cannot be opened leaves the one-shot UNLATCHED -- neither read nor
       written until a later retry opens it -- and one that fails the magic or
       is short is moved aside intact before any write may replace it.  Both
       used to latch an empty table that the next write published over them. */
    switch (vv_sidecar_load(&g_vv3_mask_gate, path, file, sizeof(file), &got,
                            vv3_mask_sidecar_valid, NULL)) {
    case VV_SIDECAR_LOAD_BLOCKED:
        return;
    case VV_SIDECAR_LOAD_VALID:
        memcpy(g_vv3_mask, file + sizeof(unsigned int), sizeof(g_vv3_mask));
        memcpy(g_vv3_mask_fp, file + sizeof(unsigned int) + sizeof(g_vv3_mask),
               sizeof(g_vv3_mask_fp));
        vv3_mask_sanitize_loaded_table();
        g_vv3_sex_log_pending = 1;    /* the slot's "Sex Changes" log, at the first look (vv3_mask_sex_log_settle) */
        break;
    default:
        break;                                             /* missing or set aside */
    }
    g_vv3_mask_loaded = 1;                                 /* one-shot */
}

/* Observe the active save number before every read/write.  On a save switch,
   discard the previous table and reload only the new save's sidecar.  Save 0
   (including the interval before the stock builder first captures a slot) is
   fail-closed and cannot expose or persist stale mask data. */
static int vv3_mask_prepare_slot(void) {
    int slot = vv3_mask_captured_slot();
    if (slot <= 0) {
        if (g_vv3_mask_slot != 0) {
            vv3_mask_clear_tables();
            g_vv3_mask_slot = 0;
        }
        g_vv3_mask_loaded = 1;
        return 0;
    }
    if (g_vv3_mask_slot != slot) {
        vv3_mask_clear_tables();
        g_vv3_mask_slot = slot;
        g_vv3_mask_loaded = 0;
    }
    if (!g_vv3_mask_loaded) vv3_mask_read_sidecar(slot);
    return 1;
}

/* ---- A villager's sex changed (native/shared/sex_change.h) ----------------
   The fingerprint holds the gender and the mask is found by its fingerprint,
   so the mask stored under the identity a villager had is stored again under
   the one they have now.  NEVER A GUESS: only one mask stored under the old
   fingerprint, nobody living still carrying it, one living villager carrying
   the new one, and nothing stored under that yet. */
static int vv3_sex_slots(void) {
    int slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    return slots;
}

static const unsigned char *vv3_sex_record(int index) {
    return index >= 0 && index < vv3_sex_slots()
        ? (const unsigned char *)(UINT_PTR)(VV3_REC_BASE + (UINT_PTR)index * VV3_STRIDE) : NULL;
}

static int vv3_sex_present(const unsigned char *rec) {
    return rec[VV3_ACTIVE] != 0 && *(const int *)(rec + VV3_HEALTH) > 0;
}

/* The mask stored under `from` now under `to`.  1 when moved (the caller writes the file). */
static int vv3_mask_retag(unsigned int from, unsigned int to) {
    int stored;
    if (from == 0 || to == 0 || from == to) return 0;
    stored = vv3_mask_unique_stored_index(from);
    if (stored < 0 || vv3_mask_live_fingerprint_count(from) != 0
        || vv3_mask_has_stored_fingerprint(to) || vv3_mask_unique_live_index(to) < 0)
        return 0;
    g_vv3_mask_fp[stored] = to;
    return 1;
}

/* ---- A Likes or Dislikes change in place keeps the mask -------------------
   The owner (2026-11-25): "island events should keep masks on the villager if
   they have them".  The fingerprint holds the Likes and Dislikes, and many of
   The Secret City's own island events change them on the villager they are
   about -- "the villager now likes laundry", "... now likes running", "...
   now dislikes crowds": the outcomes' calls of the likes adder 0x454890 and the
   dislikes remover 0x454780 (0x415B95, 0x415BA2, 0x416B4A, ...) -- as do a
   Custom Island Event's likes and the Story / Cheat Upgrades' branching events.
   The mask stayed stored under the fingerprint the villager no longer had, so
   it was drawn on nobody (and the first-load cross-check offered to remove it
   as an orphan).

   So every look (throttled to VV3_PLACE_MS) compares each record with the copy
   kept at the last look.  A record that was a living villager then and is one
   now, with the same name, gender, head and body and an age no lower -- the
   same villager, only the Likes or Dislikes changed -- has the mask stored
   under its old fingerprint moved to the new one (vv3_mask_retag: never a
   guess -- one mask stored under the old fingerprint, nobody living still
   carrying it, the new one carried by this villager alone and nothing stored
   under it yet).  Looks more than VV3_PLACE_GAP_MS apart (a load, the menus),
   another record array or bound, or another save slot compare nothing: the
   copies are taken afresh.  Nothing on a villager record is written. */
#define VV3_PLACE_MS     100u
#define VV3_PLACE_GAP_MS 2000u
typedef struct {
    unsigned int  prefs[6];        /* VV3_LIKES..VV3_DISLIKES+12 */
    unsigned char name[VV3_NAME_LEN];
    unsigned char gender;
    unsigned char live;            /* active and health > 0 */
    int           age, head, body;
    unsigned int  fp;
} vv3_place_copy;
static vv3_place_copy g_vv3_place[VV3_MASK_SLOTS];
static int      g_vv3_place_known;
static DWORD    g_vv3_place_tick;
static int      g_vv3_place_slots = -1;
static UINT_PTR g_vv3_place_base;
static int      g_vv3_place_slot;
#ifdef VV3_MASK_LIVE_COUNT
static int g_vv3_place_moved;      /* masks moved by a Likes change (the harness reads it) */
#endif

static void vv3_mask_follow_in_place(void) {
    UINT_PTR base = (UINT_PTR)VV3_REC_BASE;
    const unsigned char *rec = (const unsigned char *)base;
    DWORD now = GetTickCount();
    int i, slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR, compare, moved = 0;
    if (g_vv3_running_capture) return;         /* inside a bracket: it moves the masks itself */
    if (g_vv3_place_known && (DWORD)(now - g_vv3_place_tick) < VV3_PLACE_MS) return;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    compare = g_vv3_place_known && (DWORD)(now - g_vv3_place_tick) <= VV3_PLACE_GAP_MS
        && slots == g_vv3_place_slots && base == g_vv3_place_base && g_vv3_mask_slot == g_vv3_place_slot;
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        vv3_place_copy *c = &g_vv3_place[i];
        const unsigned int *prefs = (const unsigned int *)(rec + VV3_LIKES);
        int live = rec[VV3_ACTIVE] != 0 && *(const int *)(rec + VV3_HEALTH) > 0;
        int same, prefs_same;
        if (!live) {
            c->live = 0;
            continue;
        }
        same = compare && c->live && c->gender == rec[VV3_GENDER]
            && memcmp(c->name, rec + VV3_NAME, VV3_NAME_LEN) == 0
            && c->head == *(const int *)(rec + VV3_HEAD_OFF) && c->body == *(const int *)(rec + VV3_BODY_OFF)
            && *(const int *)(rec + VV3_AGE) >= c->age;
        prefs_same = c->live && memcmp(c->prefs, prefs, sizeof c->prefs) == 0;
        if (!c->live || !prefs_same || c->gender != rec[VV3_GENDER]
            || memcmp(c->name, rec + VV3_NAME, VV3_NAME_LEN) != 0) {
            unsigned int was = c->fp;
            unsigned int fp = vv3_mask_fingerprint(rec);
            if (same && !prefs_same && was != 0 && was != fp && vv3_mask_retag(was, fp)) {
                ++moved;
            }
            CopyMemory(c->prefs, prefs, sizeof c->prefs);
            CopyMemory(c->name, rec + VV3_NAME, VV3_NAME_LEN);
            c->gender = rec[VV3_GENDER];
            c->fp = fp;
        }
        c->live = 1;
        c->age = *(const int *)(rec + VV3_AGE);
        c->head = *(const int *)(rec + VV3_HEAD_OFF);
        c->body = *(const int *)(rec + VV3_BODY_OFF);
    }
    for (; i < VV3_MASK_SLOTS; ++i) {
        g_vv3_place[i].live = 0;
    }
    g_vv3_place_known = 1;
    g_vv3_place_tick = now;
    g_vv3_place_slots = slots;
    g_vv3_place_base = base;
    g_vv3_place_slot = g_vv3_mask_slot;
    if (moved > 0) {
#ifdef VV3_MASK_LIVE_COUNT
        g_vv3_place_moved += moved;
#endif
        vv3_mask_write_sidecar();
    }
}

/* The save may not hold a change the file was written after (the owner
   Alt-F4s and restores backups): once per load of the slot's file, for each
   living villager the slot's log names (a name nobody else living has), the
   mask stored under their fingerprint with the other sex is theirs. */
static void vv3_mask_sex_log_settle(void) {
    static unsigned int from[VV3_MASK_SLOTS], to[VV3_MASK_SLOTS];
    int i, n, moved = 0, slots = vv3_sex_slots(), anyone = 0;
    if (!g_vv3_sex_log_pending || g_vv3_mask_slot <= 0) return;
    for (i = 0; i < slots && !anyone; ++i)
        anyone = vv3_sex_present(vv3_sex_record(i));
    if (!anyone) return;                       /* no village in the records yet: asked again */
    g_vv3_sex_log_pending = 0;
    n = vv_sex_log_pairs(3, g_vv3_mask_slot, slots, vv3_sex_record, vv3_sex_present,
                         vv3_mask_fingerprint, from, to, VV3_MASK_SLOTS);
    for (i = 0; i < n; ++i)
        moved += vv3_mask_retag(from[i], to[i]);
    if (moved) vv3_mask_write_sidecar();
}

/* `record` live with the new sex, `before` a copy as it was.  1 when the mask was carried. */
int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    unsigned int to;
    int idx;
    if (game != 3 || record == NULL || before == NULL || !vv3_mask_prepare_slot()
        || (slot > 0 && slot != g_vv3_mask_slot)) {
        return 0;
    }
    idx = vv3_mask_index(record);
    to = vv3_mask_fingerprint((const unsigned char *)record);
    if (idx < 0 || vv3_mask_unique_live_index(to) != idx
        || !vv3_mask_retag(vv3_mask_fingerprint((const unsigned char *)before), to)) {
        return 0;
    }
    vv3_mask_write_sidecar();
    return 1;
}

/* ---- The cross-check's orphan mask entries (orphan_masks.h) ---------------
   The Secret City finds each mask by the fingerprint stored with it,
   wherever its villager is (VV3_GetMaskForRecord), so the record an entry
   sits at says nothing: an orphan is a mask whose fingerprint no villager
   carries.  Every occupied record counts -- a body awaiting burial (health
   0) as much as the living, since the save still holds it -- and one
   fingerprint shared by several villagers (a collision group) is kept. */
static vv_om_list g_vv3_om_asked;

static void vv3_om_put(int index, unsigned char value, unsigned int id) {
    g_vv3_mask[index] = value;
    g_vv3_mask_fp[index] = id;
}

/* -1 until this slot's masks are loaded and its village is in the records. */
static int vv3_om_scan(int slot, vv_om_list *out) {
    static unsigned int ids[VV3_MASK_SLOTS];
    const unsigned char *rec = (const unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int i, slots, anyone = 0;
    out->count = 0;
    if (slot < 1 || !vv3_mask_prepare_slot() || slot != g_vv3_mask_slot || !g_vv3_mask_loaded
        || !vv_sidecar_gate_ready(&g_vv3_mask_gate, g_vv3_mask_slot)) {
        return -1;
    }
    slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        ids[i] = 0;
        if (i < slots && rec[(size_t)i * VV3_STRIDE + VV3_ACTIVE] != 0) {
            ids[i] = vv3_mask_fingerprint(rec + (size_t)i * VV3_STRIDE);
            anyone = 1;
        }
    }
    if (!anyone) {
        return -1;                    /* no village in the records yet */
    }
    vv3_mask_sex_log_settle();        /* a mask a sex change keeps is no orphan */
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        if (vv_om_orphan(g_vv3_mask[i], 0, g_vv3_mask_fp[i], ids, VV3_MASK_SLOTS)) {
            vv_om_add(out, i, g_vv3_mask[i], g_vv3_mask_fp[i]);
        }
    }
    return out->count;
}

static int vvfp_xc_masks_scan(int game, int slot) {
    return game == 3 ? vv3_om_scan(slot, &g_vv3_om_asked) : 0;
}

/* 1 when nothing the scan noted is left undone: removed, or no longer an
   orphan; 0 when the masks cannot be told now or the change could not be
   made (the next scan finds them again). */
static int vvfp_xc_masks_repair(int game, int slot) {
    static vv_om_list now, gone;
    static const vv_om_table table = { vv3_om_put, vv3_mask_write_sidecar, 0 };
    char path[MAX_PATH];
    int done = 1;
    if (game == 3 && g_vv3_om_asked.count > 0) {
        done = 0;
        if (vv3_om_scan(slot, &now) >= 0) {
            vv_om_still(&g_vv3_om_asked, &now, &gone);
            done = gone.count == 0
                   || (vv3_mask_sidecar_path(path, sizeof(path), g_vv3_mask_slot) && vv_om_commit(3, slot, path, &gone, &table));
        }
    }
    g_vv3_om_asked.count = 0;
    return done;
}

/* Resolve a captured live preimage only when one record owned it at the exact
   before-boundary.  The after-boundary runs immediately around patch-owned
   preference stores, so the returned slot is the record to fingerprint again. */
static int vv3_running_unique_live_preimage_index(unsigned int fp, int slots) {
    int found = -1;
    int i;
    if (fp == 0) return -1;
    for (i = 0; i < slots; ++i) {
        if (g_vv3_running_before[i] != fp) continue;
        if (found >= 0) return -1;
        found = i;
    }
    return found;
}

/* Use the immutable before-snapshot rather than the table being retagged, so
   one entry's new fingerprint cannot change another entry's uniqueness result
   partway through the transaction. */
static int vv3_running_unique_stored_preimage_index(unsigned int fp) {
    int found = -1;
    int i;
    if (fp == 0) return -1;
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        if (g_vv3_running_mask_before[i] != fp) continue;
        if (found >= 0) return -1;
        found = i;
    }
    return found;
}

/* Bracket every VV3 Grant Running preference write owned by this composition.
   `after == 0` captures both the live fingerprints and the stored-mask
   fingerprints.  `after != 0` retags an entry only when its old fingerprint
   had exactly one live owner and exactly one stored owner in that immutable
   preimage.  This preserves unique slot-shift recovery while a collision fails
   closed instead of cross-tagging masks.  No unproved name/ID field is
   substituted, and no villager record byte is touched by this refresh. */
__declspec(dllexport) void __stdcall VV3RunningMaskBoundary(int after) {
    unsigned char *rec = (unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int i, j, slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (slots < 0) slots = 0;
    if (slots > VV3_MASK_SLOTS) slots = VV3_MASK_SLOTS;
    if (!vv3_mask_prepare_slot()) {
        g_vv3_running_capture = 0;
        return;
    }
    if (!after) {
        for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
            if (rec[VV3_ACTIVE] != 0 && *(int *)(rec + VV3_HEALTH) > 0)
                g_vv3_running_before[i] = vv3_mask_fingerprint(rec);
            else
                g_vv3_running_before[i] = 0;
        }
        for (; i < VV3_MASK_SLOTS; ++i) g_vv3_running_before[i] = 0;
        for (i = 0; i < VV3_MASK_SLOTS; ++i)
            g_vv3_running_mask_before[i] =
                g_vv3_mask[i] ? g_vv3_mask_fp[i] : 0u;
        g_vv3_running_capture = 1;
        return;
    }
    if (!g_vv3_running_capture) return;
    for (i = 0; i < VV3_MASK_SLOTS; ++i) {
        unsigned int old_fp = g_vv3_running_mask_before[i];
        if (g_vv3_mask[i] == 0 || old_fp == 0 || g_vv3_mask_fp[i] != old_fp)
            continue;
        if (vv3_running_unique_stored_preimage_index(old_fp) != i) continue;
        j = vv3_running_unique_live_preimage_index(old_fp, slots);
        if (j < 0) continue;
        rec = (unsigned char *)(UINT_PTR)(VV3_REC_BASE + j * VV3_STRIDE);
        if (rec[VV3_ACTIVE] != 0 && *(int *)(rec + VV3_HEALTH) > 0)
            g_vv3_mask_fp[i] = vv3_mask_fingerprint(rec);
    }
    g_vv3_running_capture = 0;
    vv3_mask_write_sidecar();
}

/* Render hook: mask (1..5) to draw over this villager's head, or 0 for none /
   empty slot / a reused slot whose fingerprint no longer matches. */
__declspec(dllexport) int __stdcall VV3_GetMaskForRecord(void *record) {
    const unsigned char *rec = (const unsigned char *)record;
    unsigned int fpv;
    int idx, live_idx, stored_idx, group_value, slots;
    if (record == NULL) return 0;
    if (!vv3_mask_prepare_slot()) return 0;
    /* A Likes or Dislikes change since the last look: the mask moved to the
       new fingerprint first (vv3_mask_follow_in_place). */
    vv3_mask_follow_in_place();
    idx = vv3_mask_index(record);
    if (idx < 0) return 0;
    if (rec[VV3_ACTIVE] == 0 || *(const int *)(rec + VV3_HEALTH) <= 0)
        return 0;
    fpv = vv3_mask_fingerprint(rec);
    /* NO MASK IS STORED UNDER THIS IDENTITY: none (v1.35.70, the owner's
       lag at 256 villagers).  Every answer below is a stored entry with this
       fingerprint -- the group's value, the unique stored owner's -- so
       without one the answer is 0 whatever the live records say.  Asked
       first, it spares the live scan (a fingerprint of every record) that
       this getter ran for every villager drawn, masked or not: 256 x 256
       fingerprints a frame. */
    if (!vv3_mask_has_stored_fingerprint(fpv)) {
        /* Once per load: a villager whose sex changed after the save (sex_change.h's log). */
        if (!g_vv3_sex_log_pending) return 0;
        vv3_mask_sex_log_settle();
        if (!vv3_mask_has_stored_fingerprint(fpv)) return 0;
    }
    /* The live scan, over every record as it is now, hashing again only a
       record whose identity bytes changed (vv3_mask_live_refresh, v1.35.71):
       the same unique owner and the same owner count as hashing them all. */
    slots = vv3_mask_live_refresh();
    live_idx = vv3_mask_unique_live_index_in(fpv, slots);
    if (live_idx != idx) {
        /* The only duplicate exception is the count-matched, same-value group
           representation emitted atomically by Change Appearance for All. */
        group_value = vv3_mask_stored_group_value_of(
            fpv, vv3_mask_live_fingerprint_count_in(fpv, slots));
        return group_value;
    }
    /* A unique live owner still requires exactly one stored owner before the
       same-slot or slot-shift path may return a value. */
    stored_idx = vv3_mask_unique_stored_index(fpv);
    if (stored_idx < 0) return 0;
    /* FAST PATH: villager still at its sole stored slot (common within a session). */
    if (stored_idx == idx) {
        return g_vv3_mask[idx];
    }
    /* SLOT-SHIFT RECOVERY: villager slot indices are NOT stable -- deaths, births and
       save reloads renumber them, so the per-index table goes stale and the fast-path
       fingerprint check fails for almost everyone (observed: ~97/100 villagers read as
       no-mask after a reload).  The mask is stored WITH the villager's birth-fixed genetic
       fingerprint, so recover it by SEARCHING the table for that fingerprint regardless of
       the current slot -- the mask follows the VILLAGER, not the index.  This is what makes
       saved masks reappear after a reload.  Recovery is allowed only after the
        identity gates above.  (Fingerprint = gender + 3 Likes + 3 Dislikes;
       the owned Grant Running mutation refreshes unique identities at its exact
       write boundary.) */
    return g_vv3_mask[stored_idx];
}

static int g_vv3_mask_last_persist_failed;

/* Apply an individual mask-table change without touching a villager record.
   This path retains the unique-owner and shifted-copy gates; the village-wide
   group transaction uses its separate, fully preflighted shadow table.  Build
   and durably publish an individual shadow before changing the live table so a
   persistence failure cannot report success or permit the native charge. */
static int vv3_mask_apply_prepared(const void *record, int mask, int persist) {
    const unsigned char *rec = (const unsigned char *)record;
    unsigned char shadow_mask[VV3_MASK_SLOTS];
    unsigned int shadow_fp[VV3_MASK_SLOTS];
    unsigned int fpv;
    int idx = vv3_mask_index(record);
    int i, live_idx, current_foreign_live;
    g_vv3_mask_last_persist_failed = 0;
    if (!vv3_mask_prepare_slot()) return 0;
    if (idx < 0) return 0;
    if (mask < 0 || mask > VV3_MASK_MAX) mask = 0;
    fpv = vv3_mask_fingerprint(rec);
    current_foreign_live = vv3_mask_current_slot_foreign_live(idx, fpv);
    if (mask != 0 && current_foreign_live) return 0;
    if (!vv3_mask_can_set_prepared(record, mask)) return 0;
    CopyMemory(shadow_mask, g_vv3_mask, sizeof(g_vv3_mask));
    CopyMemory(shadow_fp, g_vv3_mask_fp, sizeof(g_vv3_mask_fp));
    live_idx = vv3_mask_unique_live_index(fpv);
    if (live_idx == idx) {
        for (i = 0; i < VV3_MASK_SLOTS; ++i) {
            if (i != idx && shadow_mask[i] != 0 && shadow_fp[i] == fpv) {
                shadow_mask[i] = 0;
                shadow_fp[i] = 0;
            }
        }
    }
    if (!(mask == 0 && current_foreign_live)) {
        shadow_mask[idx] = (unsigned char)mask;
        shadow_fp[idx] = mask ? fpv : 0u;
    }
    if (persist && !vv3_mask_write_sidecar_tables(shadow_mask, shadow_fp)) {
        g_vv3_mask_last_persist_failed = 1;
        return 0;
    }
    CopyMemory(g_vv3_mask, shadow_mask, sizeof(g_vv3_mask));
    CopyMemory(g_vv3_mask_fp, shadow_fp, sizeof(g_vv3_mask_fp));
    return 1;
}

/* Chooser commit: bind the chosen mask (0..5) to this villager.  A nonzero mask
   requires the supplied record to be the one unique active/living owner of its
   fingerprint; an inactive/stale pointer therefore cannot seed a mask that a
   different live villager later recovers.  An explicit zero may clear a unique
   owner's addressed stale slot, but cannot target one member of a collision
   group.  When the live owner is unique, clear every
   older shifted copy of its fingerprint before writing the current slot, so an
   explicit chooser commit also resolves stored-table duplication.  Never writes
   the record.  Returns 1 only when the requested table commit is accepted. */
__declspec(dllexport) int __stdcall VV3_SetMaskForRecord(void *record, int mask) {
    return vv3_mask_apply_prepared(record, mask, 1);
}

/* ---- Mask draw (called from the exe Detail head-draw hook) ----
   The exe cave draws the villager head normally, then calls this once with the
   record, the sprite/draw object ([record+0x1F7C]), and a pointer to the 7 head-
   draw args it just used.  We look up the villager's mask (fingerprint-guarded
   DLL table), and if set, draw the mask cell ON TOP from the dedicated atlas via
   the game's own draw routine 0x004093A0 -- reusing the head's x / frame / scale,
   with the atlas swapped to the mask atlas, the row set to (mask-1), and the y
   lifted so the tall masks seat on the head.  Doing the draw here keeps the exe
   cave tiny (just "draw head, call this") and all the tunable mask logic in C.

   Head-draw args (as the exe pushed them, param1..param7):
     args[0]=head atlas  args[1]=x  args[2]=y  args[3]=head row
     args[4]=frame/param5  args[5]=scaled-Y  args[6]=flag(1)
   0x004093A0 is __thiscall (ecx = *(sprite_obj)), 7 stack args, callee-cleaned
   (ret 0x1C).  A missing atlas / no-mask / bad record degrades to drawing nothing
   -- never a crash.  Writes NO villager state. */
#define VV3_MASK_LIFT_MUL 18          /* y_mask = y - ((scaledY*MUL)>>7).  With the
                                         stock Details scaledY=0xC8 this candidate moves
                                         the adult mask down 25px relative to multiplier
                                         34 (200*18>>7 = 28; 200*34>>7 = 53).  Visual
                                         placement remains pending player acceptance. */
#define VV3_MASK_DRAW_FN  0x004093A0u
/* Player-tuned Details registration, on the same pattern VV1 and VV2 use, so
   all three games expose one reviewable number per axis.  Screen X grows
   rightward and screen Y grows downward, so a negative value seats the mask
   further left and higher on the portrait.  The X value carries the earlier
   art-registration correction (-8) plus a further 3 px left; the Y nudge is
   applied on top of the scale-aware lift so the lift stays scale-correct.
   The Y value was -5 and is now -1: a reviewed 4 px DOWNWARD move, requested
   after looking at the portrait.  This is INDEPENDENT of the village-view
   registration below -- the two screens draw through different engine
   functions in different coordinate spaces and must be tuned separately. */
#define VV3_DETAILS_MASK_X_NUDGE_PX (-11)
#define VV3_DETAILS_MASK_Y_NUDGE_PX (-1)

/* ---- Story / Cheat Upgrades host (Custom Island Event) -----------------
   The save slot the mask sidecar is keyed by; one villager's mask through
   the same commit the Change Appearance chooser uses; and the Grant Running
   bracket around a likes/dislikes write, because this game's mask
   fingerprint includes both lists. */
static int __stdcall vv3_story_slot(void) {
    return vv_current_save_slot(3, vv3_mask_captured_slot());
}

static int __stdcall vv3_story_mask_get(void *record) {
    return VV3_GetMaskForRecord(record);
}

static int __stdcall vv3_story_mask_set(void *record, int mask) {
    if (mask < 0 || mask > VV3_MASK_MAX) {
        return 0;
    }
    return VV3_SetMaskForRecord(record, mask);
}

#include "../shared/island_timer_keep.h"   /* bought island events keep the natural timer */
#include "../shared/island_timer_vv3.inc"

/* Choose Time Skip Amount: defined with the Time Warp below. */
static int __stdcall vv3_story_time_skip_step(int years);
static int __stdcall vv3_story_time_skip_settled(void);
static int __stdcall vv3_story_time_skip_running(void);

static const vvfp_story_host *vvfp_story_host_table(void) {
    static const vvfp_story_host host = {
        sizeof(vvfp_story_host), vv3_story_slot, vv3_story_mask_get, vv3_story_mask_set,
        VV3RunningMaskBoundary, vv3_story_time_skip_step, vv3_story_time_skip_settled, vv3_story_time_skip_running,
        itk_story_arming, itk_story_on_its_way
    };
    return &host;
}

/* Bought island events do not change when the game's own island events come
   (native/shared/island_timer_keep.h): the Origins Island Event's helper
   (0x6DF34A, which the Story / Cheat Upgrades' arms call too) and the
   trigger's own (0x468732 and its four writes).  The roster is the one the
   Barrel's file keeps (vv3_paid_tick below). */
static int vv3_itk_roster(unsigned int *out) {
    unsigned int bound, i;
    int n = 0;
    const unsigned char *base;
    if (vv3_population_manager() == 0u) {
        return 0;
    }
    bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    base = (const unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    if (bound == 0u || bound > ITK_ROSTER) {
        return 0;
    }
    for (i = 0; i < bound; ++i) {
        const unsigned char *rec = base + (size_t)i * VV3_RECORD_STRIDE;
        if (rec[VV3_OFF_ACTIVE] != 0) {
            out[i] = vv3_mask_fingerprint(rec);
            n += out[i] != 0u;
        }
    }
    return n;
}
static const itk_game VV3_ITK = {
    3, ITK_VV3_SITES, sizeof ITK_VV3_SITES / sizeof ITK_VV3_SITES[0], vv3_story_slot, vv3_itk_roster,
    "Virtual Villagers - The Secret City"
};

/* GAME START.  "VVFP Startup.dll" calls this from the executable's call of
   WinMain -- the game's own thread, outside the loader lock, before the
   game has a window, a village or a save slot.  The Secret City used to
   install these two only when a villager was first drawn (VV3WorldMaskDrawAt)
   or the Origins menu opened, both AFTER the load-time catch-up, so the
   deaths, disappearances and arrivals of that catch-up never reached the
   live hooks.  Now they are in place before the title screen.  Only loads
   and installs: nothing here reads or writes the game's data or calls a
   game routine.  The ticks stay on the world draw; both bridges are
   install-once.  `game` is the executable's own number (3); `shipped` is
   this build's companion bits (native/shared/startup_companions.h). */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)game;
    vvfp_startup_note_shipped(shipped);   /* every bridge loads only what this build ships */
    VVFP_STARTUP_GUARDED(itk_install(&VV3_ITK));     /* bought island events keep the natural timer */
    VVFP_STARTUP_GUARDED(vvfp_story_startup(3));
    VVFP_STARTUP_GUARDED(vvfp_cause_install_once(3));
    VVFP_STARTUP_GUARDED(vvfp_crosscheck_startup(3));   /* the quit check's hook, after the quit save (crosscheck_bridge.h) */
}

__declspec(dllexport) void __stdcall VV3DrawMaskOnHead(
    void *record, void *sprite_obj, const int *args)
{
    int mask = VV3_GetMaskForRecord(record);
    void *atlas, *draw_this;
    int row, ymask, x, scaledY, frame, flag;
    if (mask <= 0 || sprite_obj == NULL || args == NULL) {
        return;
    }
    atlas = VV3GetMaskAtlas();
    if (atlas == NULL) {
        return;
    }
    /* The VV2 portrait registration is face-centered; VV3's mask atlas has a
       rightward art registration at this scaled head tuple.  Keep the
       authoritative head x and apply only the reviewed visual correction. */
    x       = args[1] + VV3_DETAILS_MASK_X_NUDGE_PX;
    frame   = args[4];
    scaledY = args[5];
    flag    = args[6];
    row     = mask - 1;
    ymask   = args[2] - ((scaledY * VV3_MASK_LIFT_MUL) >> 7)
              + VV3_DETAILS_MASK_Y_NUDGE_PX;
    draw_this = *(void **)sprite_obj;   /* the game's own "mov ecx,[ecx]" deref */
    __asm {
        push flag
        push scaledY
        push frame
        push row
        push ymask
        push x
        push atlas
        mov  ecx, draw_this
        mov  eax, VV3_MASK_DRAW_FN
        call eax                        /* draws the mask cell; ret 0x1C */
    }
}

/* ---- World / village mask draw (inline at the stock head painter) ---------------
   The stock appearance head call at 0x460C7F supplies six authoritative arguments
   to 0x42E5E0: atlas, x, y, head row, facing, scale.  The patched cave replays that
   call unchanged, then invokes VV3WorldMaskDrawAt while the original arguments are
   still present.  This callback changes only atlas and row and calls 0x42E5E0 again,
   so camera, coordinates, facing, scale, and alpha remain stock.  No post-handler
   draw or action reconstruction is used.  The stock held (`+0xF12`) branch rejoins this same
   body/head sequence, so held masks inherit the true tuple; cursor ownership and
   visual follow remain player-trace gates. */
#define VV3_WORLD_MGR      0x0058F6F8u   /* the world appearance manager object   */
#define VV3_WORLD_HEAD_DRAW_FN 0x0042E5E0u /* __thiscall(mgr, atlas, x, y, row, facing, scale) */

/* ---- Village-view mask registration --------------------------------------
   Screen X grows rightward and screen Y grows downward, so both negatives seat
   the mask further left and higher on the villager.  Tuned from a village
   screenshot in which the masks floated low and to the right of the faces.

   These are deliberately SEPARATE numbers from VV3_DETAILS_MASK_*_NUDGE_PX.
   The Details portrait draws through 0x004093A0 with an INTEGER scaled-Y; the
   village draws through 0x0042E5E0, whose sixth argument is an IEEE-754 FLOAT.
   Different function, different coordinate space -- retuning one screen must
   never move the other. */
#define VV3_WORLD_MASK_X_NUDGE_PX (-10)
#define VV3_WORLD_MASK_Y_NUDGE_PX (-33)

/* An extra horizontal nudge for the right-facing frames only, on top of the
   nudge above that every frame gets.  The right-facing mask art sits further
   into its cell than the left-facing art does, so one shared X nudge cannot
   centre both.

   Indexed by the villager's 8-way facing -- the low three bits of the head
   draw's fifth argument, which is also the column the mask atlas is sampled
   from.  Columns 4-6 are the front-facing poses (a full symmetric face) and
   0-3 are mirrored profiles; of those, 0 and 1 are the pair whose art is
   biased toward the right of its 65px cell, which makes them the right-facing
   ones.  Facing 7 is very nearly centred and is left alone.

   A table rather than a condition so that retuning any single direction is a
   one-number change and cannot disturb the others. */
static const int VV3_WORLD_MASK_X_NUDGE_BY_FACING[8] = {
    -4, -4, 0, 0, 0, 0, 0, 0
};

/* The sixth village head-draw argument is a float, not an int.  0x0042E5E0
   does `fild [arg]; fmul [cam+0x300c]` for the two coordinates but
   `fild [cam+0x3010]; fmul [esp+arg5]` for the size -- arg5 is consumed as a
   float directly, so it must be reinterpreted, never used as an integer.

   The stock caller pins its range exactly.  At 0x00460913 the renderer
   compares the villager's age (+0xDC4) with 0x118 and then either stores
   0x3F800000 -- literally 1.0f -- for an adult (0x0046093A), or computes
   (age * 1/14 + 80) * 0.01 for a child (0x0046091E..0x00460934), which runs
   from 0.80 at birth up to 1.00 at adulthood.

   So the nudges above are written for a full-size adult and multiplied by this
   live scale.  That is what "scale with height / child size" means here: the
   adult registration is 33 px up and 10 px left (14 on the two right-facing
   frames, which add VV3_WORLD_MASK_X_NUDGE_BY_FACING), so a newborn at 0.80
   moves 26 px up and 8 px left -- 11 px left when right-facing.

   The coordinates themselves are plain screen pixels.  Every village caller of
   the camera setter 0x0042E250 (0x0042E49C, 0x00464BF1, 0x0046A1DA,
   0x0046A843) pushes 0x3F800000 for the zoom stored at +0x300c, so the
   coordinate fmul is by 1.0 and one unit of args[1]/args[2] is one pixel. */
static float vv3_world_scale(int raw)
{
    float scale;
    memcpy(&scale, &raw, sizeof(scale));
    /* Written as negated comparisons so a NaN -- which fails every ordered
       test -- also lands on the fallback.  A garbage scale must degrade to the
       stock adult 1.0, never fling the mask off the villager. */
    if (!(scale > 0.05f) || !(scale < 8.0f)) {
        return 1.0f;
    }
    return scale;
}

/* Round half away from zero, so a nudge never collapses to 0 by truncation. */
static int vv3_scaled_nudge(int px, float scale)
{
    float value = (float)px * scale;
    return (int)(value >= 0.0f ? value + 0.5f : value - 0.5f);
}

/* Inline world/head mask draw.  This callback is invoked immediately after the
   stock 0x42E5E0 call at 0x460C7F, while its untouched six arguments remain on
   the stack.  The mask reuses those exact x/y/facing/scale values and changes
   only the atlas and row.  No post-handler reconstruction or action hook exists. */
/* The Barrel of Babies bought and not delivered yet (native/shared/paid_purchases.h):
   the payload's pending flag 0x6E0058 (1 until barrel_present delivers it) and
   its due time 0x6E004C, both in the process-only .vv3md page -- the charge
   is in the save (0x582644), the barrel was not.  Re-armed as pending and due
   at once after a relaunch. */
#include "../shared/paid_purchases.h"
static const vv_paid_game VV3_PAID = {
    (volatile unsigned char *)0x006E0058, (volatile unsigned int *)0x006E004C, 1,
    "Virtual Villagers - The Secret City", NULL
};

/* START OVER, OR THE TRIBE DELETED, IN THE SLOT OF THE VILLAGE IN MEMORY:
   called by "VVFP Save Reset.dll" (ResetDeletedTribe) before the game erases
   the village.  The Barrel's flag 0x6E0058 and due second 0x6E004C, and the
   bought Island Event's flag 0x6E0050 and due second 0x6E0054, are in the
   payload's process-only page, which only a change of slot cleared (the
   executable's slot stub): a purchase not yet delivered came to the new
   village started in the same slot.  They go with the village that paid for
   them -- no refund: its tech points go with it, and the new village never
   paid (native/shared/paid_purchases.h vv_paid_village_reset); the keeper
   forgets its bought island event.  Another slot's tribe deleted from the
   menu leaves the village in memory as it is. */
void __stdcall VvfpOriginsVillageReset(int game, int slot) {
    if (game != 3 || slot < 1 || slot > 5 || slot != vv3_story_slot() || !vv_paid_mapped(&VV3_PAID)) {
        return;
    }
    vv_paid_village_reset(&VV3_PAID);
    *(volatile unsigned char *)(UINT_PTR)VV3_ISLAND_PENDING_FLAG = 0;
    *(volatile unsigned int *)(UINT_PTR)0x006E0054u = 0u;
    itk_village_reset(slot);
}

/* Once a quarter second at most: the world draw runs for every villager. */
static void vv3_paid_tick(void) {
    static unsigned int ids[VV_PAID_RECORDS];
    static DWORD last;
    unsigned int bound, i;
    const unsigned char *base;
    DWORD now = GetTickCount();
    if (now - last < 250u) {
        return;
    }
    last = now;
    if (vv3_population_manager() == 0u) {
        return;
    }
    bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    base = (const unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    if (bound == 0u || bound > VV_PAID_RECORDS) {
        return;
    }
    memset(ids, 0, sizeof ids);
    for (i = 0; i < bound; ++i) {
        const unsigned char *rec = base + (size_t)i * VV3_RECORD_STRIDE;
        if (rec[VV3_OFF_ACTIVE] != 0) {
            ids[i] = vv3_mask_fingerprint(rec);
        }
    }
    vv_paid_tick(3, vv3_mask_captured_slot(), ids, &VV3_PAID);
}

__declspec(dllexport) void __stdcall VV3WorldMaskDrawAt(void *record, int *args)
{
    void *atlas;
    int mask, facing, mask_args[6], i;
    int arg0, arg1, arg2, arg3, arg4, arg5;
    float scale;
    /* Story / Cheat Upgrades: the world draw is The Secret City's per-frame
       path, so the story companion is installed (custom titles shown, Custom
       Island Event delivered) without waiting for the Origins menu. */
    vvfp_story_bridge(3);
    vvfp_cause_bridge(3);  /* cause of death companion: once, fail-open */
    vvfp_crosscheck_bridge(3, record != NULL);  /* the cross-check, silent while played: a villager is drawn */
    vv3_paid_tick();             /* a bought Barrel not delivered yet survives a quit */
    itk_install(&VV3_ITK);       /* bought island events keep the natural timer: once (game start made it) */
    if (record == NULL || args == NULL) return;
    mask = VV3_GetMaskForRecord(record);
    if (mask <= 0) return;
    atlas = VV3GetMaskAtlas();
    if (atlas == NULL) return;
    for (i = 0; i < 6; ++i) mask_args[i] = args[i];
    mask_args[0] = (int)(UINT_PTR)atlas;
    mask_args[3] = mask - 1;
    facing = mask_args[4] & 7;
    /* Select the mask COLUMN explicitly, never reuse the head's frame index --
       docs/head-mask-rendering.md Part 6 rule 3.  VV1 may replay args[4]
       directly because its mask atlas shares its head atlas' column layout;
       VV3's does not.  heathen_masks.png is 520x725 = 8 facing columns x 5
       colour rows of 65x145, so the column is the villager's 8-way facing,
       while the head's args[4] is a composite whose facing is only the low
       three bits -- which is exactly why `facing` is masked out below.
       Passing the raw composite indexed past column 7 and drew the wrong
       cell.  When args[4] already holds a bare facing this is a no-op. */
    mask_args[4] = facing;
    /* Seat the mask on the face.  Applied before the arg0..arg5 copy so the
       renderer receives the nudged coordinates. */
    scale = vv3_world_scale(mask_args[5]);
    mask_args[1] += vv3_scaled_nudge(
        VV3_WORLD_MASK_X_NUDGE_PX + VV3_WORLD_MASK_X_NUDGE_BY_FACING[facing & 7],
        scale);
    mask_args[2] += vv3_scaled_nudge(VV3_WORLD_MASK_Y_NUDGE_PX, scale);
    /* MSVC inline assembly treats `arr[N]` as a BYTE displacement, not an
       element index.  `push mask_args[4]` therefore pushed base+4 -- element 1,
       the x coordinate -- and four of the six pushes were UNALIGNED reads
       straddling two elements, so the renderer received garbage for x, y, row,
       column and scale (only element 0, the atlas, was right by coincidence).
       The shipped DLL showed it plainly: the six pushes came out at
       [ebp-0x24]..[ebp-0x1f], one byte apart instead of four.
       Copying the tuple into scalars first removes the ambiguity entirely --
       do NOT fold these back into indexed pushes. */
    arg0 = mask_args[0];
    arg1 = mask_args[1];
    arg2 = mask_args[2];
    arg3 = mask_args[3];
    arg4 = mask_args[4];
    arg5 = mask_args[5];
    __asm {
        push arg5
        push arg4
        push arg3
        push arg2
        push arg1
        push arg0
        mov  ecx, VV3_WORLD_MGR
        mov  edx, VV3_WORLD_HEAD_DRAW_FN
        call edx                     /* 0x42E5E0 -> 0x409FB0, exact tuple */
    }
}

/* ================= Change Appearance for All (village-wide) ================
   Mirrors VV2's design: EVERYTHING is DLL-side, so the exe stays a thin one-call
   bridge (low risk).  vv3_apply_for_all iterates the villager record array and
   applies the dialog's choices: Head/Body are INDEPENDENT per-sex (a >=0 value
   overwrites +0xDF0/+0xDF4 for that sex; -1 = leave alone), and the MASK is one
   mutually-exclusive choice (mask_mode) committed through a preflighted shadow
   of the fingerprint-guarded table + sidecar -- never the record/save.
     mask_mode: 0 = OFF (use the per-sex mask cyclers mask_m/mask_f)
                1 = VV5-style
                2 = Random, All 5 + No Mask   (% 6, so None can be drawn)
                3 = Random, All 5             (% 5 + 1, never None)
                4 = Equal
                5..10 = a single mask for everyone (5=None .. 10=Chief -> byte 0..5)

     Mode 3 was added so VV3 offers the same five distributions as the other
     four games; its absence meant a player could not ask for every villager to
     be masked at random. Inserting it shifted Equal and the colour block up by
     one, which is why several index comparisons below read 4/5/10 rather than
     3/4/9. */

/* A DISTRIBUTION mode spreads different masks across the village, so two
   villagers sharing a fingerprint may legitimately end up different; a single
   colour mode gives everyone the same mask, where they must agree.

   Named rather than written as `mask_mode >= 1 && mask_mode <= 3`, which is
   how it read before Random (All 5) was inserted. That literal silently
   excluded Equal once the modes shifted -- a wrong answer with no crash. */
#define CAF_MODE_IS_DISTRIBUTION(m) ((m) >= 1 && (m) <= 4)

static unsigned int caf_rng;                 /* xorshift32, seeded from GetTickCount */
/* Why a mask batch refused to apply.  Four unrelated conditions used to share
   one "could not be safely matched to unique villagers" message, which made a
   failure impossible to act on: a village with no captured save slot reported a
   fingerprint problem it did not have.  Each cause now names itself.  Zero is
   "no mask failure"; the values are only ever read by the result message. */
#define VV3_CAF_MASK_OK          0
#define VV3_CAF_MASK_NO_SLOT     1   /* no active numbered save slot available */
#define VV3_CAF_MASK_BAD_MODE    2   /* selector emitted an unsupported mode */
#define VV3_CAF_MASK_AMBIGUOUS   3   /* villagers share a fingerprint group */
#define VV3_CAF_MASK_NO_ROOM     4   /* sidecar shadow could not seat the plan */
static int g_vv3_caf_mask_fail;
static int g_vv3_caf_mask_persist_failed;
static unsigned int caf_rand(void) {
    unsigned int x = caf_rng ? caf_rng : (caf_rng = GetTickCount() | 1u);
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    caf_rng = x;
    return x;
}

static int vv3_mask_plan_has_selected_fp(unsigned int target_fp,
                                         const unsigned int *plan_fp,
                                         const int *selected, int n) {
    int i;
    for (i = 0; i < n; ++i)
        if (selected[i] && plan_fp[i] == target_fp) return 1;
    return 0;
}

/* The village-wide dialog covers every active/living record.  Turn each raw
   per-record dynamic result into one result per collision group, then prove
   that the plan contains every live owner.  Fixed/per-sex modes must already
   agree naturally (gender is part of the fingerprint); a hash collision that
   crosses selections therefore still fails closed.  VV5 Chief takes priority
   when the Chief shares a fingerprint with another planned villager. */
static int vv3_mask_make_plan_group_coherent(const unsigned int *plan_fp,
                                              const int *selected,
                                              int *desired, int n,
                                              int mask_mode) {
    int i, j, count, canonical, seen;
    for (i = 0; i < n; ++i) {
        seen = 0;
        for (j = 0; j < i; ++j)
            if (plan_fp[j] == plan_fp[i]) { seen = 1; break; }
        if (seen) continue;
        count = 0;
        canonical = desired[i];
        for (j = i; j < n; ++j) {
            if (plan_fp[j] != plan_fp[i]) continue;
            ++count;
            if (selected[j] != selected[i]) return 0;
            if (!selected[i]) continue;
            if (desired[j] < 0 || desired[j] > VV3_MASK_MAX) return 0;
            if (CAF_MODE_IS_DISTRIBUTION(mask_mode)) {
                if (mask_mode == 1 && desired[j] == VV3_MASK_MAX)
                    canonical = VV3_MASK_MAX;
            } else if (desired[j] != canonical) {
                return 0;
            }
        }
        if (count != vv3_mask_live_fingerprint_count(plan_fp[i])) return 0;
        if (selected[i] && CAF_MODE_IS_DISTRIBUTION(mask_mode))
            for (j = i; j < n; ++j)
                if (plan_fp[j] == plan_fp[i]) desired[j] = canonical;
    }
    return 1;
}

static int vv3_mask_shadow_slot_available(unsigned char mask, unsigned int fp) {
    if (mask == 0 || fp == 0) return 1;
    return vv3_mask_live_fingerprint_count(fp) == 0;
}

/* Build the complete sidecar result in scratch memory.  Selected fingerprints
   are removed first, while entries owned by an unselected live group are never
   overwritten.  A nonzero selected group receives exactly one identical copy
   per live owner, which is the proof consumed by the guarded render getter.
   Nothing in the live table changes unless this entire allocation succeeds. */
static int vv3_mask_build_batch_shadow(const int *idx,
                                        const unsigned int *plan_fp,
                                        const int *selected,
                                        const int *desired, int n,
                                        unsigned char *out_mask,
                                        unsigned int *out_fp) {
    int i, j, pos, seen, needed, placed;
    CopyMemory(out_mask, g_vv3_mask, sizeof(g_vv3_mask));
    CopyMemory(out_fp, g_vv3_mask_fp, sizeof(g_vv3_mask_fp));

    for (pos = 0; pos < VV3_MASK_SLOTS; ++pos) {
        if (out_fp[pos] != 0
            && vv3_mask_plan_has_selected_fp(out_fp[pos], plan_fp, selected, n)) {
            out_mask[pos] = 0;
            out_fp[pos] = 0;
        }
    }

    for (i = 0; i < n; ++i) {
        if (!selected[i]) continue;
        seen = 0;
        for (j = 0; j < i; ++j)
            if (selected[j] && plan_fp[j] == plan_fp[i]) { seen = 1; break; }
        if (seen || desired[i] == 0) continue;
        needed = vv3_mask_live_fingerprint_count(plan_fp[i]);
        placed = 0;

        /* Prefer the group's current record indices, but never evict a slot
           whose fingerprint still belongs to an unselected live owner. */
        for (j = i; j < n && placed < needed; ++j) {
            if (!selected[j] || plan_fp[j] != plan_fp[i]) continue;
            pos = idx[j];
            if (!vv3_mask_shadow_slot_available(out_mask[pos], out_fp[pos]))
                continue;
            out_mask[pos] = (unsigned char)desired[i];
            out_fp[pos] = plan_fp[i];
            ++placed;
        }
        for (pos = 0; pos < VV3_MASK_SLOTS && placed < needed; ++pos) {
            if (!vv3_mask_shadow_slot_available(out_mask[pos], out_fp[pos]))
                continue;
            out_mask[pos] = (unsigned char)desired[i];
            out_fp[pos] = plan_fp[i];
            ++placed;
        }
        if (placed != needed) return 0;
    }
    return 1;
}

/* Head/body variant counts and the generated hair-colour buckets, declared
   here rather than beside the Change Appearance cyclers further down
   because vv3_apply_for_all plans the village-wide overrides and needs
   both before that point. */
#define VV3_HEAD_COUNT 30
#define VV3_BODY_COUNT 30
#include "vv3_head_buckets.h"

/* A villager's original look for Reset to original, when known and in this window's ranges. */
static int vv3_caf_original(const unsigned char *rec, int *head, int *body, int *mask) {
    return vvfp_original_look(3, rec, head, body, mask) && *head >= 0 && *head < VV3_HEAD_COUNT
        && *body >= 0 && *body < VV3_BODY_COUNT && *mask >= 0 && *mask <= VV3_MASK_MAX;
}

/* `reset`: Reset to original first -- each villager whose original look is known gets its original head,
   body and mask -- and every other choice over it. */
static int vv3_apply_for_all(int head_m, int body_m, int mask_m,
                             int head_f, int body_f, int mask_f, int mask_mode,
                             int head_mode, int body_mode, int reset) {
    unsigned char *rec = (unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    int idx[256], sex[256], order[256], desired_mask[256], mask_changed[256];
    int plan_head[256], plan_body[256];
    unsigned int head_rng = GetTickCount() ^ 0x5BD1E995u;
    int mask_selected[256];
    unsigned int plan_fp[256], shadow_fp[256];
    unsigned char shadow_mask[256];
    int orig_known[256], orig_head[256], orig_body[256], orig_mask[256];
    int n = 0, chief = -1, affected = 0, mask_changed_any = 0, i, s;
    int mask_requested = (mask_mode != 0 || mask_m >= 0 || mask_f >= 0 || reset);
    g_vv3_caf_mask_fail = VV3_CAF_MASK_OK;
    g_vv3_caf_mask_persist_failed = 0;
    if (slots < 0) slots = 0;
    if (slots > 256) slots = 256;
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        if (rec[VV3_ACTIVE] == 0) continue;
        if (*(int *)(rec + VV3_HEALTH) <= 0) continue;
        idx[n] = i;
        sex[n] = rec[VV3_GENDER] != 0;           /* 1 = female */
        plan_fp[n] = vv3_mask_fingerprint(rec);
        if (rec[VV3_CHIEF] != 0) chief = n;       /* the robe-wearing Tribal Chief */
        orig_known[n] = reset && vv3_caf_original(rec, &orig_head[n], &orig_body[n], &orig_mask[n]);
        ++n;
    }
    /* Prepare the sidecar before planning; this may load but never writes it. */
    if (mask_requested) {
        if (!vv3_mask_prepare_slot()) {
            g_vv3_caf_mask_fail = VV3_CAF_MASK_NO_SLOT;
            return 0;
        }
        if (mask_mode < 0 || mask_mode > 10) {
            g_vv3_caf_mask_fail = VV3_CAF_MASK_BAD_MODE;
            return 0;
        }
        for (i = 0; i < n; ++i)
            mask_selected[i] =
                (mask_mode != 0 || (sex[i] ? mask_f : mask_m) >= 0 || orig_known[i]);
    }
    /* Plan the village-wide Head/Body result BEFORE counting, for exactly the
       reason the mask plan below exists: Random and the hair buckets must be
       decided once and then reused by the apply pass, or the preflight could
       count a different random draw than the one written, and charge for it.
       Mode 0 keeps the per-sex selector, so the planned value is just it. */
    for (i = 0; i < n; ++i) {
        if (head_mode <= 0) {
            plan_head[i] = sex[i] ? head_f : head_m;
            if (plan_head[i] < 0 && orig_known[i]) plan_head[i] = orig_head[i];
        } else if (head_mode == 1) {
            head_rng = (head_rng * 1103515245u) + 12345u;
            plan_head[i] = (int)((head_rng >> 16) % (unsigned int)VV3_HEAD_COUNT);
        } else {
            /* vv3_head_pick takes 1 = male; sex[] here is 1 = female. */
            plan_head[i] = vv3_head_pick(!sex[i], head_mode - 2, &head_rng);
        }
        if (body_mode <= 0) {
            plan_body[i] = sex[i] ? body_f : body_m;
            if (plan_body[i] < 0 && orig_known[i]) plan_body[i] = orig_body[i];
        } else {
            head_rng = (head_rng * 1103515245u) + 12345u;
            plan_body[i] = (int)((head_rng >> 16) % (unsigned int)VV3_BODY_COUNT);
        }
    }
    /* Build the exact mask result before counting.  Random, proportional, and
       equal modes must be planned once and then reused by the apply pass;
       otherwise a preflight comparison could charge for a different random
       result than the one eventually written.  Planning only consumes DLL RNG
       state and does not touch a villager, the mask table, or the sidecar. */
    if (mask_requested) {
        if (mask_mode == 0) {
            for (i = 0; i < n; ++i) {
                desired_mask[i] = sex[i] ? mask_f : mask_m;
                if (desired_mask[i] < 0 && orig_known[i]) desired_mask[i] = orig_mask[i];
            }
        } else if (mask_mode >= 5) {
            for (i = 0; i < n; ++i)
                desired_mask[i] = mask_mode - 5;
        } else if (mask_mode == 2) {                /* Random (All 5 + No Mask) */
            for (i = 0; i < n; ++i)
                desired_mask[i] = (int)(caf_rand() % 6u);
        } else if (mask_mode == 3) {                /* Random (All 5), never None */
            for (i = 0; i < n; ++i)
                desired_mask[i] = (int)(caf_rand() % 5u) + 1;
        } else if (mask_mode == 1) {                /* VV5-style proportions */
            static const int quota[3] = {4, 7, 10};
            static const int mval[3]  = {4, 3, 2};
            int qi, got, p = 0;
            for (i = 0; i < n; ++i) { order[i] = i; desired_mask[i] = 1; }
            for (i = n - 1; i > 0; --i) {
                int j = (int)(caf_rand() % (unsigned)(i + 1));
                int t = order[i]; order[i] = order[j]; order[j] = t;
            }
            /* Chief mask -> the robe-wearing Tribal Chief (+0xE80); if there
               is NO Tribal Chief, give the Chief mask to a random villager. */
            if (chief < 0 && n > 0) chief = (int)(caf_rand() % (unsigned)n);
            if (chief >= 0) desired_mask[chief] = 5;
            for (qi = 0; qi < 3; ++qi) {
                for (got = 0; got < quota[qi] && p < n; ) {
                    int a = order[p++];
                    if (a == chief) continue;
                    if (desired_mask[a] != 1) continue;
                    desired_mask[a] = mval[qi];
                    ++got;
                }
            }
        } else if (mask_mode == 4) {                /* Equal, balanced M/F */
            int males[256], females[256], nm = 0, nf = 0, k = 0, mi = 0, fi = 0;
            for (i = 0; i < n; ++i) {
                desired_mask[i] = 0;
                if (sex[i]) females[nf++] = i; else males[nm++] = i;
            }
            for (i = nm - 1; i > 0; --i) {
                int j = (int)(caf_rand() % (unsigned)(i + 1));
                int t = males[i]; males[i] = males[j]; males[j] = t;
            }
            for (i = nf - 1; i > 0; --i) {
                int j = (int)(caf_rand() % (unsigned)(i + 1));
                int t = females[i]; females[i] = females[j]; females[j] = t;
            }
            while (mi < nm || fi < nf) {
                if (mi < nm) desired_mask[males[mi++]] = (k++ % 5) + 1;
                if (fi < nf) desired_mask[females[fi++]] = (k++ % 5) + 1;
            }
        } else {
            /* The dialog does not emit other modes; fail closed if one is
               ever supplied so it cannot charge for an unapplied selection. */
            for (i = 0; i < n; ++i) desired_mask[i] = 0;
        }
        /* Only the completed, one-shot plan may authorize a collision group.
           Build the exact shadow sidecar before any villager or mask mutation. */
        if (!vv3_mask_make_plan_group_coherent(
                plan_fp, mask_selected, desired_mask, n, mask_mode)) {
            g_vv3_caf_mask_fail = VV3_CAF_MASK_AMBIGUOUS;
            return 0;
        }
        if (!vv3_mask_build_batch_shadow(
                idx, plan_fp, mask_selected, desired_mask, n,
                shadow_mask, shadow_fp)) {
            g_vv3_caf_mask_fail = VV3_CAF_MASK_NO_ROOM;
            return 0;
        }
    }
    /* Count each eligible record once, and only when at least one selected
       value would differ from the current value for that record.  A selected
       female field in an all-male village (or vice versa) is therefore a
       no-op, and an already-matching fixed mask is also a no-op. */
    for (i = 0; i < n; ++i) {
        unsigned char *r =
            (unsigned char *)(UINT_PTR)(VV3_REC_BASE + idx[i] * VV3_STRIDE);
        int h = plan_head[i];
        int b = plan_body[i];
        mask_changed[i] = 0;
        if (mask_requested && mask_selected[i]) {
            /* VV3_GetMaskForRecord is the guarded logical lookup: it recovers
               both a unique shifted mask and a count-matched collision-group
               mask.  None also removes every stored copy for its selected
               fingerprint through the already-built shadow table. */
            {
                int recovered_mask = VV3_GetMaskForRecord(r);
                if (desired_mask[i] == 0)
                    mask_changed[i] =
                        (recovered_mask != 0
                         || vv3_mask_has_stored_fingerprint(plan_fp[i]));
                else
                    mask_changed[i] = desired_mask[i] != recovered_mask;
            }
            if (mask_changed[i]) mask_changed_any = 1;
        }
        if ((h >= 0 && *(int *)(r + VV3_HEAD_OFF) != h)
            || (b >= 0 && *(int *)(r + VV3_BODY_OFF) != b)
            || mask_changed[i])
            ++affected;
    }
    if (affected == 0)
        return 0;
    /* Durably publish the already-proven mask result before any villager or
       live-table mutation.  A failed path/create/write/flush/close/rename
       therefore returns without changing appearance or charging tech points.
       Head/body-only batches do not need a sidecar publication. */
    if (mask_requested && mask_changed_any
        && !vv3_mask_write_sidecar_tables(shadow_mask, shadow_fp)) {
        g_vv3_caf_mask_persist_failed = 1;
        return 0;
    }
    /* Head/Body: independent per-sex, applied in the one mutation pass. */
    for (i = 0; i < n; ++i) {
        unsigned char *r = (unsigned char *)(UINT_PTR)(VV3_REC_BASE + idx[i] * VV3_STRIDE);
        int h = plan_head[i];
        int b = plan_body[i];
        int old_head = *(int *)(r + VV3_HEAD_OFF);
        int old_body = *(int *)(r + VV3_BODY_OFF);
        int old_mask = VV3_GetMaskForRecord(r);   /* the live table is committed after this pass */
        if (h >= 0 && *(int *)(r + VV3_HEAD_OFF) != h) *(int *)(r + VV3_HEAD_OFF) = h;
        if (b >= 0 && *(int *)(r + VV3_BODY_OFF) != b) *(int *)(r + VV3_BODY_OFF) = b;
        /* Change Appearance for All is logged too (Codex, #558), with the masks. */
        vv_log_appearance_mask(3, r, old_head, old_body, old_mask, *(int *)(r + VV3_HEAD_OFF),
                               *(int *)(r + VV3_BODY_OFF), mask_changed[i] ? desired_mask[i] : old_mask);
    }
    /* Publish the already-proven, already-persisted scratch table as one
       in-memory commit.  Individual setters are intentionally not used here. */
    if (mask_requested && mask_changed_any) {
        CopyMemory(g_vv3_mask, shadow_mask, sizeof(g_vv3_mask));
        CopyMemory(g_vv3_mask_fp, shadow_fp, sizeof(g_vv3_mask_fp));
    }
    (void)s;
    return affected;
}

#define VW_RUNNING 6
#define VW_MASTERY 7
#define VW_AGE     8

static unsigned int vw_granted, vw_already, vw_noslot, vw_removed;

static void vv3_count_village_wide(int command) {
    unsigned char *rec = (unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    int i, s;
    vw_granted = vw_already = vw_noslot = vw_removed = 0;
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        if (rec[VV3_ACTIVE] == 0) continue;
        if (*(int *)(rec + VV3_HEALTH) <= 0) continue;
        if (command == VW_MASTERY) {
            int mastered = 1;
            for (s = 0; s < 5; ++s)
                if (*(int *)(rec + VV3_SKILL0 + s * 4) != 100) { mastered = 0; break; }
            if (mastered) vw_already++; else vw_granted++;
        } else if (command == VW_AGE) {
            /* Set-to-18 forces age to exactly 360 for everyone (older villagers
               are set back down), so only an already-exactly-18 villager is a
               no-change. */
            if (*(int *)(rec + VV3_AGE) == 360) vw_already++; else vw_granted++;
        } else if (command == VW_RUNNING) {
            int has_like = 0, has_free = 0, has_dislike = 0, v;
            for (s = 0; s < 3; ++s) {
                v = *(int *)(rec + VV3_LIKES + s * 4);
                if (v == VV3_RUN_PREF) has_like = 1;
                else if (v == -1) has_free = 1;
            }
            for (s = 0; s < 3; ++s)
                if (*(int *)(rec + VV3_DISLIKES + s * 4) == VV3_RUN_PREF) has_dislike = 1;
            if (has_like) vw_already++;
            else if (has_free) vw_granted++;
            else vw_noslot++;
            if (has_dislike) vw_removed++;
        }
    }
}

/* Count affected villagers and store the result.  Returns nonzero if the
   purchase would change anything, so the payload can refund and skip on a
   no-op. */
__declspec(dllexport) int __stdcall PrepareOriginsVillageWide(int command) {
    vv3_count_village_wide(command);
    if (command == VW_RUNNING)
        return (int)(vw_granted + vw_removed);
    return (int)vw_granted;
}

/* ---- Barrel-of-Babies capacity check (mode-aware) ----
   The village maximum population is base + population-tech bonuses + a
   nature-level bonus.  The base is the byte the patcher rewrites per population
   mode at 0x0045FEE3 (90 for the stock max, 115 for Collection Progression, and
   so on), so we read it live instead of hardcoding the base-game 90 -- that is
   what keeps this check dynamic across the patcher's population modes.  The
   bonus math mirrors the game's own barrel eligibility 0x0045FE30 by calling its
   routines: +5 per owned population tech (0x0042DE40 on manager 0x0058F428,
   flags 0x34/0x40/0x4C/0x58, all four rounding up to 25), and +10 once the
   nature level (0x00426FC0 on 0x00582618) reaches 3.  Returns 1 when the village
   can hold three more villagers (current + 3 <= max), else 0, so the payload's
   Barrel preflight can refuse before charging.  These absolute addresses are
   fixed: the game exe is non-ASLR (image base 0x00400000) and loaded in this
   process. */
/* The body is a plain static so the row predicate can ask the SAME question the
   purchase gate asks. It used to be reachable only through the export, and the
   row predicate answered a different one -- vv3_has_free_villager_slots counts
   free physical RECORDS, while this computes the live population CAP. At the
   cap with records still free (90 living villagers in stock mode with no
   bonuses, say) the row read "Buy" and the preflight below then refused it, so
   the capacity explanation only ever appeared for record exhaustion, never for
   the boundary players actually hit. Codex found this on #254. Keeping one
   implementation means the two answers cannot drift apart again. */
static int vv3_barrel_has_room_for_three(void) {
    unsigned int current = 0;
    unsigned int maxpop = 0;
    unsigned int manager = (unsigned int)vv3_population_manager();

    if (vv3_barrel_uses_physical_limit()) {
        return vv3_has_free_villager_slots(VV3_BARREL_CHILDREN);
    }

    /* The game's routines are __thiscall (this in ecx, stack args callee-cleaned
       via ret 4), so drive them with inline asm; esi accumulates the bonus
       exactly as 0x0045FE30 does.  ebx/esi/edi are preserved for the caller. */
    __asm {
        push ebx
        push esi
        push edi
        mov ecx, manager        /* population manager */
        mov eax, 0x45E8F0
        call eax                /* current living population */
        mov current, eax
        xor esi, esi            /* bonus */
        mov edi, 0x34           /* population-tech flag id */
    pbb_tech:
        push edi
        mov ecx, 0x58F428
        mov eax, 0x42DE40
        call eax                /* tech owned? (ret 4) */
        test al, al
        je pbb_tech_next
        add esi, 5
    pbb_tech_next:
        add edi, 0x0C
        cmp edi, 0x64
        jl pbb_tech
        cmp esi, 0x14
        jne pbb_level
        mov esi, 0x19           /* all four techs -> 25, not 20 */
    pbb_level:
        push 6
        mov ecx, 0x582618
        mov eax, 0x426FC0
        call eax                /* nature level (ret 4) */
        cmp eax, 3
        jl pbb_base
        add esi, 0x0A
    pbb_base:
        mov eax, 0x45FEE3       /* live per-mode base-population byte */
        movzx eax, byte ptr [eax]
        add eax, esi
        mov maxpop, eax
        pop edi
        pop esi
        pop ebx
    }
    return (current + 3u <= maxpop) ? 1 : 0;
}

__declspec(dllexport) int __stdcall PrepareBarrelBabies(void) {
    return vv3_barrel_has_room_for_three();
}

/* ---- Tech-screen one-shot / guard result boxes ----
   The payload's Tech one-shots and the Barrel guard have no room left for their
   result strings, so the DLL owns the exact OFFICIAL-sheet wording and the
   payload just calls this by code.  Titled "Origins Upgrades" like the other
   Tech results, topmost so it surfaces over the game. */
__declspec(dllexport) int __stdcall ShowOriginsUpgradeResult(int code) {
    const char *message;
    const char *title = "Origins Upgrades";
    switch (code) {
    case 1:
        message = "Island Event completed.";
        break;
    case 2:
        message = "Tech Point Doubler completed.";
        break;
    case 3:
        message = "Food Point Doubler completed.";
        break;
    case 4:
        message = "Tech Point Doubler was removed. No refund was issued.";
        break;
    case 5:
        message = "Food Point Doubler was removed. No refund was issued.";
        break;
    case 6:
        message = "Village population is close to its maximum. "
                  "The Barrel of Babies needs room for 3 children. "
                  "No tech points have been deducted.";
        break;
    case 7:
        message = "Barrel of Babies completed.";
        break;
    case 8:
        message = "All collectibles are already found. "
                  "No tech points have been deducted.";
        break;
    case 9:
        message = "The collections are already cleared. "
                  "No tech points have been deducted.";
        break;
    case 10:
        /* An Island Event is queued by zeroing its countdown, so buying a
           second one while the first is still pending changes nothing and the
           player pays twice for one event.  The refusal lives here rather than
           as an executable string because the exe's string block is full. */
        message = "An Island Event is already on its way. "
                  "No tech points have been deducted.";
        break;
    /* Details-screen (Villager Upgrades) Grant Running no-change cases. */
    case 20:
        title = "Villager Upgrades";
        message = "This villager already likes Running. "
                  "No tech points have been deducted.";
        break;
    case 21:
        title = "Villager Upgrades";
        message = "This villager's Likes are full, so Running could not be "
                  "added, but its Running dislike was removed. "
                  "No tech points have been deducted.";
        break;
    case 22:
        title = "Villager Upgrades";
        message = "This villager already has full Likes slots. "
                  "Running can not be added.";
        break;
    default:
        return 0;
    }
    /* What the row changed is logged (vv3_log_confirmed): the village's rows
       bought, a doubler removed, and Grant Running's free Running dislike
       clear.  A refusal or no-change result ends its row with nothing. */
    switch (code) {
    case 1: vv3_log_village_bought(1); break;              /* Island Event */
    case 7: vv3_log_village_bought(2); break;              /* Barrel of Babies */
    case 2: vv3_log_village_bought(3); break;              /* Tech Point Doubler */
    case 3: vv3_log_village_bought(4); break;              /* Food Point Doubler */
    case 4: vv3_log_village_removed(3); break;
    case 5: vv3_log_village_removed(4); break;
    case 6: vv3_log_take(0, 2); break;
    case 8: vv3_log_take(0, 9); break;
    case 9: vv3_log_take(0, 10); break;
    case 10: vv3_log_take(0, 1); break;
    case 21: vv3_log_villagers_changed(1, 2); break;      /* its Running dislike was removed */
    default: vv3_log_take(1, 2); break;                    /* 20, 22: nothing changed */
    }
    MessageBoxA(GetForegroundWindow(), message, title,
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return 0;
}

/* "Villager" for a count of 1, "Villagers" otherwise -- the sheet requires
   correct singular/plural in the counted results. */
static const char *villagers_word(unsigned int n) {
    return n == 1 ? "Villager" : "Villagers";
}

__declspec(dllexport) int __stdcall ShowOriginsVillageWideResult(int command) {
    char message[512];
    char line[160];
    /* The payload's village-wide walker has run when PrepareOriginsVillageWide
       counted a change (else it refunded and skipped it). */
    if (command == VW_RUNNING ? vw_granted + vw_removed != 0
        : (command == VW_MASTERY || command == VW_AGE) && vw_granted != 0) {
        vv3_log_villagers_changed(0, command);
    } else {
        vv3_log_take(0, command);
    }
    if (command == VW_RUNNING) {
        if (vw_granted == 0 && vw_removed == 0) {
            lstrcpyA(message, "Everyone already likes running, or has full Likes slots. "
                              "No tech points have been deducted.");
        } else {
            wsprintfA(message, "Granted Running to %u %s.",
                      vw_granted, villagers_word(vw_granted));
            wsprintfA(line, "\r\n\r\nRemoved a Running dislike from %u %s.",
                      vw_removed, villagers_word(vw_removed));
            lstrcatA(message, line);
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already like Running.",
                      vw_already, villagers_word(vw_already));
            lstrcatA(message, line);
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already have 3 likes.",
                      vw_noslot, villagers_word(vw_noslot));
            lstrcatA(message, line);
        }
    } else if (command == VW_MASTERY) {
        if (vw_granted == 0) {
            lstrcpyA(message, "Everyone has already mastered their skills. "
                              "No tech points have been deducted.");
        } else {
            wsprintfA(message, "Granted Full Mastery to %u %s.",
                      vw_granted, villagers_word(vw_granted));
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already fully mastered.",
                      vw_already, villagers_word(vw_already));
            lstrcatA(message, line);
        }
    } else if (command == VW_AGE) {
        if (vw_granted == 0) {
            lstrcpyA(message, "Everyone is already exactly 18. No tech points have been deducted.");
        } else {
            wsprintfA(message, "Set %u %s to Age 18.",
                      vw_granted, villagers_word(vw_granted));
            wsprintfA(line, "\r\n\r\nSkipped %u %s: already exactly 18.",
                      vw_already, villagers_word(vw_already));
            lstrcatA(message, line);
        }
    } else {
        return 0;
    }
    MessageBoxA(GetForegroundWindow(), message, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return 0;
}

/* ---- Equal Division of Labor (Tech-screen buttons 1011/1012) ----
   Scans the whole population and cyclically assigns each eligible villager's
   job-preference checkmark (record +0xEC0, an index: 0=Farming, 1=Parenting,
   2=Healing, 3=Research, 4=Building) in the order Farmer, Builder, Researcher,
   Healer[, Parenting] -- indices [0,4,3,2(,1)] -- repeating.  Males and females
   cycle on independent counters so each profession gets a balanced M/F split as
   well as a balanced count.  Eligible = every active villager EXCEPT the Tribal
   Chief (+0xE80 != 0), who cannot hold a preference; children of any age and
   nursing mothers are included.  Each eligible villager's existing preference is
   overwritten unconditionally (no "already correct" state), so N is simply how
   many were eligible.  The DLL owns the whole transaction (the exe payload is
   nearly full): it verifies funds and deducts the 1,000,000 cost from the tech
   pool 0x00582644 itself, then shows the OFFICIAL-sheet result.  Returns N. */
__declspec(dllexport) int __stdcall EqualDivisionOfLabor(int includeParenting) {
    /* Farmer, Builder, Researcher, Healer, Parenting -> +0xEC0 index values. */
    static const int cycle[5] = {0, 4, 3, 2, 1};
    const char *names[5] = {"Farming", "Building", "Research", "Healing", "Breeding"};
    unsigned char *rec = (unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    int cyclen = includeParenting ? 5 : 4;
    int *tech = (int *)(UINT_PTR)VV3_TECH_POINTS;
    unsigned int per_m[5] = {0, 0, 0, 0, 0};
    unsigned int per_f[5] = {0, 0, 0, 0, 0};
    unsigned int total = 0, skipped = 0, eligible = 0;
    int male_ctr = 0, female_ctr = 0;
    static unsigned char *ed_who[VVED_MAX_VILLAGERS];
    static int ed_group[VVED_MAX_VILLAGERS];
    static float ed_skill[VVED_MAX_VILLAGERS * VVED_MAX_SEATS];
    static int ed_seat[VVED_MAX_VILLAGERS];
    int ed_quota[2 * VVED_MAX_SEATS];
    unsigned int ed_rng;
    int repaired = 0;
    char message[512];
    char line[160];
    int i, k;
    unsigned char *r;

    /* First pass: how many villagers could be assigned (everyone active but the
       Chief).  Refuse before charging if there is nobody. */
    for (i = 0, r = rec; i < slots; ++i, r += VV3_STRIDE) {
        if (r[VV3_ACTIVE] == 0) continue;
        if (r[VV3_CHIEF] != 0) continue;
        eligible++;
    }
    if (eligible == 0) {
        MessageBoxA(GetForegroundWindow(),
                    "No villagers were eligible. No tech points have been deducted.",
                    "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if ((unsigned int)*tech < (unsigned int)vvfp_story_price(3, EDL_COST)) {
        MessageBoxA(GetForegroundWindow(), "Not enough tech points.",
                    "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* Confirmed and affordable: the villagers as they are now, for the
       records of what this changes (its skill resets included). */
    vv_change_log_begin(VV3_LOG_GAME);
    *tech -= vvfp_story_price(3, EDL_COST);

    /* Second pass: the seats per profession are the per-sex round-robin's
       (males and females on separate counters); who sits where follows skill
       progress (native/shared/equal_division.h -- most-progressed job first,
       random for ties and anyone left; v1.35.70).  The skill a seat rates is
       the int skill at +0xEAC indexed by the preference value (stock
       0x459866 `mov esi,[ebx+edi*4+0xEAC]`, edi = [ebx+0xEC0]). */
    for (i = 0; i < slots && total < VVED_MAX_VILLAGERS; ++i, rec += VV3_STRIDE) {
        int female;
        if (rec[VV3_ACTIVE] == 0) continue;
        if (rec[VV3_CHIEF] != 0) { skipped++; continue; }
        female = rec[VV3_GENDER] != 0;
        if (female) female_ctr++; else male_ctr++;
        ed_who[total] = rec;
        /* Out-of-range skills are reset before they are ranked
           (native/shared/skill_repair.h). */
        repaired += vv_repair_int_skills(rec, VV3_SKILL0, 5);
        ed_group[total] = female;
        for (k = 0; k < VVED_MAX_SEATS; ++k) {
            ed_skill[total * VVED_MAX_SEATS + k] = k < cyclen
                ? (float)*(const int *)(rec + VV3_SKILL0 + 4 * cycle[k]) : 0.0f;
        }
        total++;
    }
    vved_cycle_quota(male_ctr, cyclen, 0, ed_quota);
    vved_cycle_quota(female_ctr, cyclen, 0, ed_quota + VVED_MAX_SEATS);
    ed_rng = GetTickCount() ^ (unsigned int)slots ^ 0x5EED0003u;
    vved_assign((int)total, cyclen, ed_group, ed_skill, ed_quota, ed_seat, &ed_rng);
    for (i = 0; i < (int)total; ++i) {
        int skill;
        if (ed_seat[i] < 0) continue;
        skill = cycle[ed_seat[i]];
        *(int *)(ed_who[i] + VV3_PREF) = skill;
        if (ed_group[i]) per_f[skill]++; else per_m[skill]++;
    }
    vv_change_log_end(VV3_LOG_GAME, vv3_log_name(0, includeParenting ? 11 : 12));

    /* Build the OFFICIAL-sheet success message.  Professions print in the sheet's
       order Farming, Building, Research, Healing[, Breeding]; their +0xEC0 indices
       are 0, 4, 3, 2, 1. */
    {
        static const int order[5] = {0, 4, 3, 2, 1};
        wsprintfA(message, "Set %u %s' Job Preferences.",
                  total, villagers_word(total));
        for (k = 0; k < cyclen; ++k) {
            int idx = order[k];
            unsigned int m = per_m[idx], f = per_f[idx];
            wsprintfA(line, "\r\n\r\n%s: %u %s (%u Male, %u Female).",
                      names[k], m + f, villagers_word(m + f), m, f);
            lstrcatA(message, line);
        }
        wsprintfA(line, "\r\n\r\nSkipped %u %s: is Tribal Chief.",
                  skipped, villagers_word(skipped));
        lstrcatA(message, line);
        vv_append_skill_repairs(message, repaired);
    }
    MessageBoxA(GetForegroundWindow(), message, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return (int)total;
}

/* ---- Clear All Skill Preferences (Tech-screen button 1014, row 14) ----
   The owner, 2026-10-11: "add an option to uncheck all skill preferences
   too! ... Should cost half the equal division of labor cost."  Unchecks the
   job-preference checkmark (record +0xEC0) of every villager Equal Division
   of Labor would set -- every active villager but the Tribal Chief
   (+0xE80 != 0), who cannot hold one -- by writing -1, the game's own "no
   preference" value: villager creation stores `mov dword ptr [esi+0xEC0],
   0xFFFFFFFF` (0x456769) and its readers test `cmp eax, -1; je` (0x468DE9).
   The skills themselves are not touched.  The DLL owns the whole
   transaction, as Equal Division does: nobody eligible, or nothing to clear,
   charges nothing; otherwise it checks and deducts the price (half of Equal
   Division's 1,000,000; 0 under Story / Cheat free upgrades) from the tech
   pool 0x00582644 once, then reports.  Returns how many were cleared. */
#define CSP_COST       500000
#define VV3_PREF_NONE  (-1)

static const char *villagers_possessive(unsigned int n) {
    return n == 1 ? "Villager's" : "Villagers'";
}

/* A no-change outcome of Clear All Skill Preferences / Check Highest Skill,
   with the "Reset N corrupted skill values." line when the purchase reset any
   (native/shared/skill_repair.h); still nothing is charged. */
static void vv3_skill_rows_no_change(const char *text, int repaired) {
    char message[256];
    lstrcpynA(message, text, 160);
    vv_append_skill_repairs(message, repaired);
    MessageBoxA(GetForegroundWindow(), message, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
}

int __stdcall ClearAllSkillPreferences(void) {
    unsigned char *rec = (unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    int *tech = (int *)(UINT_PTR)VV3_TECH_POINTS;
    unsigned int eligible = 0, to_clear = 0, cleared = 0, skipped = 0;
    char message[256];
    char line[96];
    int i;
    unsigned char *r;
    int repaired = 0;

    if (slots <= 0 || slots > 256) {
        slots = 0;              /* unrecognised bound: touch nothing */
    }
    /* The tech points first, as A New Home and The Lost Children check them:
       a refused purchase changes nothing, not even a corrupted skill (review
       of #585: the first v1.35.70 build reset them before the refusal). */
    if ((unsigned int)*tech < (unsigned int)vvfp_story_price(3, CSP_COST)) {
        MessageBoxA(GetForegroundWindow(), "Not enough tech points.",
                    "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* Confirmed and affordable: the villagers as they are now, for the
       records of what this changes (its skill resets included). */
    vv_change_log_begin(VV3_LOG_GAME);
    for (i = 0, r = rec; i < slots; ++i, r += VV3_STRIDE) {
        if (r[VV3_ACTIVE] == 0) continue;
        if (r[VV3_CHIEF] != 0) continue;
        eligible++;
        /* Confirmed and affordable: reset out-of-range skills first. */
        repaired += vv_repair_int_skills(r, VV3_SKILL0, 5);
        if (*(int *)(r + VV3_PREF) != VV3_PREF_NONE) to_clear++;
    }
    if (eligible == 0) {
        MessageBoxA(GetForegroundWindow(),
                    "No villagers were eligible. No tech points have been deducted.",
                    "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (to_clear == 0) {
        if (repaired > 0) {
            vv_change_log_end(VV3_LOG_GAME, vv3_log_name(0, VV3_ROW_CLEAR_PREFS));   /* the skill resets stay */
        }
        vv3_skill_rows_no_change(
            "Every villager's skill preference is already cleared. "
            "No tech points have been deducted.", repaired);
        return 0;
    }
    *tech -= vvfp_story_price(3, CSP_COST);

    for (i = 0, r = rec; i < slots; ++i, r += VV3_STRIDE) {
        if (r[VV3_ACTIVE] == 0) continue;
        if (r[VV3_CHIEF] != 0) { skipped++; continue; }
        if (*(int *)(r + VV3_PREF) != VV3_PREF_NONE) {
            *(int *)(r + VV3_PREF) = VV3_PREF_NONE;
            cleared++;
        }
    }
    vv_change_log_end(VV3_LOG_GAME, vv3_log_name(0, VV3_ROW_CLEAR_PREFS));

    wsprintfA(message, "Cleared %u %s Skill Preferences.",
              cleared, villagers_possessive(cleared));
    wsprintfA(line, "\r\n\r\nSkipped %u %s: is Tribal Chief.",
              skipped, villagers_word(skipped));
    lstrcatA(message, line);
    vv_append_skill_repairs(message, repaired);
    MessageBoxA(GetForegroundWindow(), message, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return (int)cleared;
}

/* ---- Check Highest Skill (Tech-screen buttons 1015/1016, rows 15/16) ----
   The owner, 2026-10-11.  Sets the job-preference checkmark (+0xEC0) of
   every villager Equal Division of Labor would set (active, not the Tribal
   Chief) to the skill that villager has the most progress in.  The five
   skills sit at +0xEAC indexed BY the preference value (stock 0x459866 reads
   `mov esi, [ebx+edi*4+0xEAC]` with edi = [ebx+0xEC0]): 0 Farming,
   1 Parenting, 2 Healing, 3 Research, 4 Building.  "(No Parenting)" never
   considers index 1.  Ties go to the first in the Skills list's on-screen
   order Farming, Building, Research, Healing, Parenting (0, 4, 3, 2, 1).  A
   villager with no progress in any considered skill keeps their preference
   and is reported as skipped.  The preference is one value, so setting it
   replaces any other checkmark, exactly as Equal Division does.  Charged
   (1,000,000, or 0 under Story / Cheat free upgrades) only when at least one
   preference changes.  Returns how many villagers were set (every one given
   their highest skill, already checked or not). */
#define CHS_COST       1000000

int __stdcall CheckHighestSkill(int includeParenting) {
    static const int order[5] = {0, 4, 3, 2, 1};
    static const char *const names[5] = {
        "Farming", "Building", "Research", "Healing", "Breeding"
    };
    unsigned char *rec = (unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    int *tech = (int *)(UINT_PTR)VV3_TECH_POINTS;
    int considered = includeParenting ? 5 : 4;   /* order[4] is Parenting */
    unsigned int per_m[5] = {0, 0, 0, 0, 0};
    unsigned int per_f[5] = {0, 0, 0, 0, 0};
    unsigned int eligible = 0, changes = 0, changed = 0;
    unsigned int chief = 0, no_progress = 0;
    char message[768];
    char line[160];
    int i, k;
    unsigned char *r;
    int repaired = 0;

    if (slots <= 0 || slots > 256) {
        slots = 0;              /* unrecognised bound: touch nothing */
    }
    /* The highest skill of one record, or -1 when it has no progress. */
#define VV3_HIGHEST_SKILL(rp, out) do {                                     \
        int best_ = -1, best_value_ = 0, k_;                                \
        for (k_ = 0; k_ < considered; ++k_) {                               \
            int v_ = *(int *)((rp) + VV3_SKILL0 + order[k_] * 4);           \
            if (v_ > best_value_) { best_value_ = v_; best_ = order[k_]; }  \
        }                                                                   \
        (out) = best_;                                                      \
    } while (0)

    /* The tech points first: a refused purchase changes nothing, not even a
       corrupted skill (as in ClearAllSkillPreferences above). */
    if ((unsigned int)*tech < (unsigned int)vvfp_story_price(3, CHS_COST)) {
        MessageBoxA(GetForegroundWindow(), "Not enough tech points.",
                    "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* Confirmed and affordable: the villagers as they are now (as above). */
    vv_change_log_begin(VV3_LOG_GAME);
    for (i = 0, r = rec; i < slots; ++i, r += VV3_STRIDE) {
        int best;
        if (r[VV3_ACTIVE] == 0) continue;
        if (r[VV3_CHIEF] != 0) continue;
        eligible++;
        /* Confirmed and affordable: reset out-of-range skills first. */
        repaired += vv_repair_int_skills(r, VV3_SKILL0, 5);
        VV3_HIGHEST_SKILL(r, best);
        if (best >= 0 && *(int *)(r + VV3_PREF) != best) changes++;
    }
    if (eligible == 0) {
        MessageBoxA(GetForegroundWindow(),
                    "No villagers were eligible. No tech points have been deducted.",
                    "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (changes == 0) {
        if (repaired > 0) {
            vv_change_log_end(VV3_LOG_GAME, vv3_log_name(0, includeParenting ? VV3_ROW_HIGHEST_PARENTING
                                                                             : VV3_ROW_HIGHEST_NO_PARENTING));
        }
        vv3_skill_rows_no_change(
            "Every villager already has their highest skill checked. "
            "No tech points have been deducted.", repaired);
        return 0;
    }
    *tech -= vvfp_story_price(3, CHS_COST);

    for (i = 0, r = rec; i < slots; ++i, r += VV3_STRIDE) {
        int best;
        if (r[VV3_ACTIVE] == 0) continue;
        if (r[VV3_CHIEF] != 0) { chief++; continue; }
        VV3_HIGHEST_SKILL(r, best);
        if (best < 0) { no_progress++; continue; }
        /* Counted whether or not the checkmark was already there, as the
           other four games count it: the result describes the village's
           checkmarks after the purchase. */
        *(int *)(r + VV3_PREF) = best;
        if (r[VV3_GENDER] != 0) per_f[best]++; else per_m[best]++;
        changed++;
    }
#undef VV3_HIGHEST_SKILL
    vv_change_log_end(VV3_LOG_GAME, vv3_log_name(0, includeParenting ? VV3_ROW_HIGHEST_PARENTING
                                                                     : VV3_ROW_HIGHEST_NO_PARENTING));

    wsprintfA(message, "Set %u %s Job Preferences.",
              changed, villagers_possessive(changed));
    for (k = 0; k < considered; ++k) {
        int idx = order[k];
        unsigned int m = per_m[idx], f = per_f[idx];
        wsprintfA(line, "\r\n\r\n%s: %u %s (%u Male, %u Female).",
                  names[k], m + f, villagers_word(m + f), m, f);
        lstrcatA(message, line);
    }
    if (no_progress > 0) {
        wsprintfA(line, "\r\n\r\nSkipped %u %s: no skill progress yet.",
                  no_progress, villagers_word(no_progress));
        lstrcatA(message, line);
    }
    wsprintfA(line, "\r\n\r\nSkipped %u %s: is Tribal Chief.",
              chief, villagers_word(chief));
    lstrcatA(message, line);
    vv_append_skill_repairs(message, repaired);
    MessageBoxA(GetForegroundWindow(), message, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return (int)changed;
}

__declspec(dllexport) int __stdcall ShowOriginsFullMasteryResult(
    unsigned int status,
    unsigned int changed
) {
    char message[256];
    if (status == 0) {
        lstrcpyA(
            message,
            "Everyone is already fully mastered.\r\n"
            "No tech points have been deducted."
        );
    } else if (status == 2) {
        lstrcpyA(
            message,
            "Not enough tech points.\r\n"
            "No tech points have been deducted."
        );
    } else if (status == 3) {
        lstrcpyA(
            message,
            "Full Mastery cannot be applied because an eligible villager has "
            "an out-of-range skill.\r\n"
            "No tech points have been deducted."
        );
    } else {
        wsprintfA(message, "Fully mastered %u %s.", changed, villagers_word(changed));
    }
    MessageBoxA(
        GetForegroundWindow(),
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}

/* ---- Change Appearance chooser (dialog 213) ----
   The DLL owns only the preview UI: it renders the extracted head/body atlas
   strips (one 40x65 cell per index) and cycles head/body with the arrows.  The
   payload owns eligibility, the 5,000-tech charge, and writing the villager
   record; this code never touches save data.  head is +0xDF0 (0..29), body is
   +0xDF4 (0..28). */
#define IDD_VV3_APPEARANCE 213
#define IDB_HEAD_M_YOUNG 3001
#define IDB_HEAD_M_OLD   3002
#define IDB_HEAD_F_YOUNG 3003
#define IDB_HEAD_F_OLD   3004
#define IDB_BODY_M       3011
#define IDB_BODY_F       3012
#define IDC_BODY_PREVIEW 3101
#define IDC_HEAD_PREVIEW 3102
#define IDC_BODY_PREV    3103
#define IDC_BODY_NEXT    3104
#define IDC_HEAD_PREV    3105
#define IDC_HEAD_NEXT    3106
#define IDC_MASK_NAME    3107
#define IDC_MASK_PREV    3108
#define IDC_MASK_NEXT    3109
#define IDC_MASK_PREVIEW 3110
#define IDB_MASK_STRIP   3021
#define VV3_MASK_COUNT   6   /* 0=(None), 1..5 = Blue/Orange/Red/Purple/Chief */

static const char *const vv3_mask_names[VV3_MASK_COUNT] = {
    "(None)", "Blue Mask", "Orange Mask", "Red Mask", "Purple Mask",
    "Tribal Chief Mask"
};
#define VV3_APPEARANCE_CELL_W 40
#define VV3_APPEARANCE_CELL_H 65
/* Both counts are the ranges VV3 itself uses, not a copy of another game's.
   Heads: the male_heads/female_heads atlases are 320x1950, i.e. 30 rows of 65.
   Bodies: villager creation assigns `rand(30)` at 0x41751D and 0x417536, so the
   game hands out body indices 0..29 and every one of them has art. VV4 and VV5
   really are 29 -- their creation uses `rand(29)` -- so this count must not be
   made "consistent" with theirs. */
/* The mask preview uses the same 40x65 head/body cell (each mask scaled to fit
   + centred), matching the VV5 New Believers chooser so the chooser sprites are
   the same size across games. */
#define VV3_MASK_CELL_W 40
#define VV3_MASK_CELL_H 65

static int vv3_appearance_sex;
static int vv3_appearance_old;
static int vv3_appearance_head;
static int vv3_appearance_body;
static int vv3_appearance_mask;   /* 0..VV3_MASK_COUNT-1 */

static int vv3_appearance_head_bitmap(void) {
    if (vv3_appearance_sex) {
        return vv3_appearance_old ? IDB_HEAD_F_OLD : IDB_HEAD_F_YOUNG;
    }
    return vv3_appearance_old ? IDB_HEAD_M_OLD : IDB_HEAD_M_YOUNG;
}

static int vv3_appearance_body_bitmap(void) {
    return vv3_appearance_sex ? IDB_BODY_F : IDB_BODY_M;
}

static void vv3_appearance_draw(DRAWITEMSTRUCT *item, int bitmap_id, int index,
                                int cell_w, int cell_h) {
    /* The None entry has no artwork, so blitting its cell leaves an empty
       grey box beside Body and Head, which print words. Name it: a blank
       cell reads as a broken preview rather than a deliberate choice. */
    if (bitmap_id == IDB_MASK_STRIP && index == 0) {
        RECT none_rc = item->rcItem;
        HBRUSH none_bg = CreateSolidBrush(RGB(236, 236, 236));
        FillRect(item->hDC, &none_rc, none_bg);
        DeleteObject(none_bg);
        SetBkMode(item->hDC, TRANSPARENT);
        DrawTextA(item->hDC, "(None)", -1, &none_rc,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }

    RECT rc = item->rcItem;
    int width = rc.right - rc.left;
    int height = rc.bottom - rc.top;
    HBRUSH background = CreateSolidBrush(RGB(236, 236, 236));
    HBITMAP bitmap;
    HDC source;
    HBITMAP previous;
    double scale_x, scale_y, scale;
    int draw_w, draw_h, draw_x, draw_y;

    FillRect(item->hDC, &rc, background);
    DeleteObject(background);

    bitmap = LoadBitmapA(module_instance, MAKEINTRESOURCEA(bitmap_id));
    if (bitmap == NULL) {
        return;
    }
    source = CreateCompatibleDC(item->hDC);
    previous = (HBITMAP)SelectObject(source, bitmap);

    scale_x = (double)width / cell_w;
    scale_y = (double)height / cell_h;
    scale = scale_x < scale_y ? scale_x : scale_y;
    draw_w = (int)(cell_w * scale);
    draw_h = (int)(cell_h * scale);
    draw_x = rc.left + (width - draw_w) / 2;
    draw_y = rc.top + (height - draw_h) / 2;

    SetStretchBltMode(item->hDC, COLORONCOLOR);
    StretchBlt(
        item->hDC, draw_x, draw_y, draw_w, draw_h,
        source, index * cell_w, 0,
        cell_w, cell_h, SRCCOPY
    );

    SelectObject(source, previous);
    DeleteDC(source);
    DeleteObject(bitmap);
}

static void vv3_appearance_repaint(HWND window, int control) {
    InvalidateRect(GetDlgItem(window, control), NULL, TRUE);
}

/* THE HEAD LOOK (native/shared/head_look.h): Auto, Young or Old, kept by "VVFP Head Look.dll" for the
   villager, never in the record.  Offered (dialog 208) when that DLL is in the game; kept on OK with the head, body
   and mask, and charged like any change -- a look chosen alone too. */
#define IDD_VV3_APPEARANCE_LOOK 208
#define IDC_LOOK_AUTO  3120
#define IDC_LOOK_OLD   3122
static vvfp_head_look_api vv3_appearance_look_api;
static int vv3_appearance_look_offered;
static int vv3_appearance_look;      /* 0 Auto, 1 Young, 2 Old */
static int vv3_appearance_age;
/* Undo changes, Reset to original and the randoms (native/shared/appearance_extras.h): the villager, what
   it looks like as the window opens, and the window's dice. */
static const void *vv3_appearance_record;
static int vv3_appearance_open_head, vv3_appearance_open_body, vv3_appearance_open_mask;
static int vv3_appearance_open_look;
static unsigned int vv3_appearance_rng;
/* "Change sex..." (native/shared/sex_change_ui.h) was made while the window is open: done at once, so an OK
   with nothing else changed is no change to report or charge. */
static int vv3_appearance_sex_changed;
/* Gender presentation (native/shared/gender_presentation.h): the other sex's look, kept on OK, free.  The
   preview's vv3_appearance_sex is the drawn sex. */
static vvfp_gp_window vv3_appearance_gp;
/* The skin tone (native/shared/skin_tone.h): kept on OK, free, logged by the DLL; the preview's head and body are
   drawn from the tone's copy of the game's sheets (skin_tone_preview.h). */
static vvfp_skin_window vv3_appearance_skin;

/* Every control as the chosen values say: the window's start, and after Undo changes or Reset to
   original. */
static void vv3_appearance_show(HWND window) {
    vv3_appearance_old = vvfp_head_look_old(vv3_appearance_look, vv3_appearance_age);
    if (vv3_appearance_record != NULL) {
        vv3_appearance_sex = vvfp_gp_window_sex(&vv3_appearance_gp, 3, vv3_appearance_record) ? 1 : 0;
    }
    vvfp_gp_window_show(window, &vv3_appearance_gp, 3, vv3_appearance_record);
    vvfp_skin_window_show(window, &vv3_appearance_skin, 3, vv3_appearance_record);
    SetDlgItemTextA(window, IDC_MASK_NAME, vv3_mask_names[vv3_appearance_mask]);
    if (vv3_appearance_look_offered) {
        CheckRadioButton(window, IDC_LOOK_AUTO, IDC_LOOK_OLD, IDC_LOOK_AUTO + vv3_appearance_look);
    }
    vv3_appearance_repaint(window, IDC_BODY_PREVIEW);
    vv3_appearance_repaint(window, IDC_HEAD_PREVIEW);
    vv3_appearance_repaint(window, IDC_MASK_PREVIEW);
}

/* The window's extra buttons; 1 when `command` was one. */
static int vv3_appearance_extra(HWND window, unsigned int command) {
    int male = !vv3_appearance_sex;
    if (command == VVFP_AX_UNDO) {
        vv3_appearance_head = vv3_appearance_open_head;
        vv3_appearance_body = vv3_appearance_open_body;
        vv3_appearance_mask = vv3_appearance_open_mask;
        vv3_appearance_look = vv3_appearance_open_look;
        vv3_appearance_gp.on = vv3_appearance_gp.was;
        vvfp_skin_window_undo(&vv3_appearance_skin);
    } else if (command == VVFP_AX_PRESENTATION) {
        if (vv3_appearance_record == NULL
            || !vvfp_gp_window_toggle(window, &vv3_appearance_gp, 3, vv3_appearance_record)) {
            return 1;
        }
    } else if (command == VVFP_AX_RESET) {
        int h, b, m;
        if (!vvfp_original_look(3, vv3_appearance_record, &h, &b, &m) || h < 0 || h >= VV3_HEAD_COUNT
            || b < 0 || b >= VV3_BODY_COUNT || m < 0 || m >= VV3_MASK_COUNT) {
            MessageBoxA(window, VVFP_ORIGINAL_LOOK_UNKNOWN ". Nothing was changed.", "Villager Upgrades",
                        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
            return 1;
        }
        vv3_appearance_head = h;
        vv3_appearance_body = b;
        vv3_appearance_mask = m;
        if (vv3_appearance_look_offered) {
            vv3_appearance_look = VVFP_HEAD_LOOK_AUTO;
        }
        (void)vvfp_skin_window_reset(window, &vv3_appearance_skin, 3, vv3_appearance_record);   /* the birth tone */
    } else if (command == VVFP_AX_RANDOM_HEAD) {
        vv3_appearance_head = vvfp_ax_pick_other(&vv3_appearance_rng, VV3_HEAD_COUNT, vv3_appearance_head);
    } else if (command >= VVFP_AX_HAIR_FIRST && command <= VVFP_AX_HAIR_LAST) {
        int c = (int)(command - VVFP_AX_HAIR_FIRST);
        vv3_appearance_head = vvfp_ax_pick_from(&vv3_appearance_rng,
            male ? vv3_head_bucket_m[c] : vv3_head_bucket_f[c],
            male ? vv3_head_bucket_m_count[c] : vv3_head_bucket_f_count[c], vv3_appearance_head);
    } else if (command == VVFP_AX_RANDOM_BODY) {
        vv3_appearance_body = vvfp_ax_pick_other(&vv3_appearance_rng, VV3_BODY_COUNT, vv3_appearance_body);
    } else if (command == VVFP_AX_RANDOM_MASK) {
        vv3_appearance_mask = vvfp_ax_pick_other(&vv3_appearance_rng, VV3_MASK_COUNT, vv3_appearance_mask);
    } else if (command == VVFP_AX_RANDOM_LOOK && vv3_appearance_look_offered) {
        vv3_appearance_look = vvfp_ax_random_look(&vv3_appearance_rng, vv3_appearance_look);
    } else if (command == VVFP_AX_CHANGE_SEX) {
        /* Made at once on Yes, on the villager's own record (the exe writes only the head and body back);
           the preview then draws the other sex's sheets with the same rows.  Undo changes and Cancel leave it. */
        unsigned char *villager = (unsigned char *)vv3_appearance_record;
        if (villager == NULL) {
            MessageBoxA(window, "This villager's sex could not be changed.", VVFP_AX_CHANGE_SEX_TITLE,
                        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
            return 1;
        }
        if (!vvfp_ax_change_sex(window, 3, villager, -1)) {   /* the record index matters to A New Home only */
            return 1;
        }
        vv3_appearance_sex = *(const int *)(villager + VV3_GENDER) ? 1 : 0;
        vv3_appearance_sex_changed = 1;
    } else {
        return 0;
    }
    vv3_appearance_show(window);
    return 1;
}

static INT_PTR CALLBACK vv3_appearance_dialog(
    HWND window, UINT message, WPARAM wparam, LPARAM lparam
) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &vk_handled)) {
        return vk_handled;
    }
    (void)lparam;
    if (message == WM_INITDIALOG) {
        vvfp_story_relabel(3, window);   /* "OK deducts 0 tech points" */
        center_topmost_on_owner(window);
        vv3_appearance_show(window);
        return TRUE;
    } else if (message == WM_DRAWITEM) {
        DRAWITEMSTRUCT *item = (DRAWITEMSTRUCT *)lparam;
        if (item->CtlID == IDC_BODY_PREVIEW || item->CtlID == IDC_HEAD_PREVIEW) {
            int is_head = item->CtlID == IDC_HEAD_PREVIEW;
            int tone = vvfp_skin_window_drawn(&vv3_appearance_skin);
            if (tone != 0) {                    /* the tone's copy of the sheet, on the window's own grey */
                HBRUSH background = CreateSolidBrush(RGB(236, 236, 236));
                FillRect(item->hDC, &item->rcItem, background);
                DeleteObject(background);
            }
            if (tone == 0 || !vvfp_skin_preview_sheet(item->hDC, item->rcItem, 3, tone, is_head, vv3_appearance_sex,
                                                      vv3_appearance_old,
                                                      is_head ? vv3_appearance_head : vv3_appearance_body)) {
                vv3_appearance_draw(item, is_head ? vv3_appearance_head_bitmap() : vv3_appearance_body_bitmap(),
                                    is_head ? vv3_appearance_head : vv3_appearance_body,
                                    VV3_APPEARANCE_CELL_W, VV3_APPEARANCE_CELL_H);
            }
            return TRUE;
        }
        if (item->CtlID == IDC_MASK_PREVIEW) {
            vv3_appearance_draw(item, IDB_MASK_STRIP, vv3_appearance_mask,
                                VV3_MASK_CELL_W, VV3_MASK_CELL_H);
            return TRUE;
        }
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        if (vv3_appearance_look_offered && command >= IDC_LOOK_AUTO && command <= IDC_LOOK_OLD) {
            /* The preview shows the head the village will draw with the chosen look. */
            vv3_appearance_look = (int)(command - IDC_LOOK_AUTO);
            vv3_appearance_old = vvfp_head_look_old(vv3_appearance_look, vv3_appearance_age);
            vv3_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == VVFP_AX_SKIN_LIST || command == VVFP_AX_SKIN_RESET) {
            if (vvfp_skin_window_command(window, &vv3_appearance_skin, 3, vv3_appearance_record, command,
                                         HIWORD(wparam))) {
                vv3_appearance_repaint(window, IDC_HEAD_PREVIEW);
                vv3_appearance_repaint(window, IDC_BODY_PREVIEW);
            }
            return TRUE;
        }
        if (vv3_appearance_extra(window, command)) {
            return TRUE;
        }
        if (command == IDC_BODY_PREV) {
            vv3_appearance_body = (vv3_appearance_body + VV3_BODY_COUNT - 1) % VV3_BODY_COUNT;
            vv3_appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == IDC_BODY_NEXT) {
            vv3_appearance_body = (vv3_appearance_body + 1) % VV3_BODY_COUNT;
            vv3_appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == IDC_HEAD_PREV) {
            vv3_appearance_head = (vv3_appearance_head + VV3_HEAD_COUNT - 1) % VV3_HEAD_COUNT;
            vv3_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == IDC_HEAD_NEXT) {
            vv3_appearance_head = (vv3_appearance_head + 1) % VV3_HEAD_COUNT;
            vv3_appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == IDC_MASK_PREV) {
            vv3_appearance_mask =
                (vv3_appearance_mask + VV3_MASK_COUNT - 1) % VV3_MASK_COUNT;
            SetDlgItemTextA(window, IDC_MASK_NAME, vv3_mask_names[vv3_appearance_mask]);
            vv3_appearance_repaint(window, IDC_MASK_PREVIEW);
            return TRUE;
        }
        if (command == IDC_MASK_NEXT) {
            vv3_appearance_mask = (vv3_appearance_mask + 1) % VV3_MASK_COUNT;
            SetDlgItemTextA(window, IDC_MASK_NAME, vv3_mask_names[vv3_appearance_mask]);
            vv3_appearance_repaint(window, IDC_MASK_PREVIEW);
            return TRUE;
        }
        if (command == IDOK) {
            if (vv3_appearance_record != NULL) {
                (void)vvfp_gp_window_keep(window, &vv3_appearance_gp, 3, vv3_appearance_record);
                (void)vvfp_skin_window_keep(window, &vv3_appearance_skin, 3, vv3_appearance_record);
            }
            EndDialog(window, 1);
            return TRUE;
        }
        if (command == IDCANCEL) {
            EndDialog(window, 0);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, 0);
        return TRUE;
    }
    return FALSE;
}

/* ------------------------------------------------------------------ *
 *  Time Warp                                                         *
 * ------------------------------------------------------------------ *
 *
 * The aging mechanism is the same in all five games, but VV3 differs from VV1
 * and VV2 in two ways that matter, both read off this exact build rather than
 * carried over:
 *
 *   * the record layout is NOT the VV1/VV2 shape.  There the pending slice and
 *     the marker sit just below the age field; here the age is at +0xDC4 while
 *     the pending slice is at +0xE6C and the marker at +0xE70, ABOVE it.  The
 *     aging loop walks esi = record + 0xF10, so its [esi-0x14C] is the age and
 *     its [esi-0xA0] the marker -- confirmed twice over, because the same base
 *     puts the health field it tests at [esi-0x98] = record + 0xE78, which is
 *     the offset the rest of this project already uses.
 *
 *   * the age is NOT a plain add.  0x0045C640 adds the units and then, if the
 *     total reaches 0x640 (1600 units = 80 years), tail-calls 0x00412CD0 --
 *     the old-age notification.  Writing the field directly would skip that,
 *     so this calls the game's own routine instead.  VV1 and VV2 really do
 *     just `add`, which is why they can write theirs.
 *
 * How the engine ages a villager here:
 *
 *   [0x004A4210] is a time_t epoch.  sub_403330 returns "real seconds since
 *   that epoch".  The difference accumulates at +0xE6C and is then CLAMPED at
 *   0x0045F51D:
 *
 *       > 86400                                   -> forced to 86400
 *       > 23800 slow / 31000 normal / 38200 fast  -> forced to 31000
 *
 *   before converting with  units += (pending / 60) / speed_code, at 20 units
 *   per villager year.
 *
 * That clamp is why simply moving the epoch cannot work.  The advance the
 * targets need -- 36000 s at slow, 43200 s at normal and fast -- is over the
 * threshold at every speed, so all three collapse to 31000 and yield
 * 2.55 / 4.3 / 8.6 years instead of 3 / 6 / 12.  Pushing a LARGER number in
 * makes the warp smaller, which is exactly the reported bug.
 *
 * So the advance is applied in two halves: the epoch moves by the true delta
 * so every other time-based system sees a real jump, and each villager is
 * credited the exact units through the game's own routine, with its marker
 * moved by the same delta so its own tick does not process -- and clamp -- the
 * same jump a second time.
 */
#define VV3_TW_SPEED_OFFSET        0x12F20  /* off the manager, arch-adjusted   */
#define VV3_TW_SPEED_PAUSED           999
#define VV3_TW_TIME_EPOCH_VA         0x004A4210u
#define VV3_TW_TECH_POINTS_VA   0x00582644u
#define VV3_TW_AGE_OFFSET          0xDC4    /* age units; 20 == 1 villager year */
#define VV3_TW_LAST_SEEN_OFFSET    0xE70    /* elapsed value this record saw    */
#define VV3_TW_HEALTH_OFFSET       0xE78
#define VV3_TW_TICK_GATE_OFFSET    0xE94    /* engine ages only while this is 0 */
#define VV3_TW_UNITS_PER_YEAR   20
#define VV3_TW_ADD_AGE_FN       0x0045C640u

/* Speed codes are the engine's own divisors, written by the speed menu at
   0x0041DB13 / 0x0041DB65 / 0x0041DBB4.  A year is 20 * 60 * code seconds:
   2 hours at normal and 1 at fast exactly, and 3h20m at slow -- slow is NOT
   the 4 hours it is often quoted as, which is why the years are targeted
   directly here instead of derived from an hours-per-year figure. */
#define VV3_TW_SPEED_SLOW       10
#define VV3_TW_SPEED_NORMAL     6
#define VV3_TW_SPEED_FAST       3

/* 0x0045C640: adds `units` to the age field addressed by ECX, and fires the
   80-year notification if the total crosses 1600.  ret 4.

   That is __thiscall, which MSVC does not accept on a function pointer in C.
   __fastcall is the exact equivalent here: it puts the first argument in ECX
   and the second in EDX, and passes the rest on the stack for the callee to
   clean -- so declaring a dead EDX parameter reproduces the target's ABI
   byte for byte (ECX = this, one stack argument, ret 4). */
typedef void(__fastcall *vv3_add_age_fn)(void *age_field, int unused_edx,
                                         int units);

#define VV3_TW_CANCELLED 0
#define VV3_TW_APPLIED   1
#define VV3_TW_REFUSED   2

static int vv3_time_warp_years(int speed) {
    switch (speed) {
    case VV3_TW_SPEED_SLOW:   return 3;
    case VV3_TW_SPEED_NORMAL: return 6;
    case VV3_TW_SPEED_FAST:   return 12;
    default:                  return 0;   /* paused, or a code we don't know */
    }
}

static const char *vv3_speed_name(int speed) {
    switch (speed) {
    case VV3_TW_SPEED_SLOW:   return vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.vv3_speed_name.s0", "slow", 0);
    case VV3_TW_SPEED_NORMAL: return vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.vv3_speed_name.s1", "normal", 0);
    case VV3_TW_SPEED_FAST:   return vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.vv3_speed_name.s2", "fast", 0);
    default:                  return vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.vv3_speed_name.s3", "unknown", 0);
    }
}

/* The speed's English name for the "Time warp" record (vv3_speed_name above is the player's language). */
static const char *vv3_log_speed(int speed) {
    switch (speed) {
    case VV3_TW_SPEED_SLOW:   return "slow";
    case VV3_TW_SPEED_NORMAL: return "normal";
    case VV3_TW_SPEED_FAST:   return "fast";
    default:                  return "unknown";
    }
}

/* The moment the game's world clock is read at, in the game's own time() count: seconds since
   1970-01-01 UTC (the C library's time(), which this system time is). */
static int vv3_log_now(void) {
    FILETIME ft;
    ULARGE_INTEGER t;
    GetSystemTimeAsFileTime(&ft);
    t.LowPart = ft.dwLowDateTime;
    t.HighPart = ft.dwHighDateTime;
    return (int)((t.QuadPart - 116444736000000000ULL) / 10000000ULL);
}

/* The world clock in seconds, as the game computes it: its clock routine 0x403330 calls time() (0x403336 ->
   0x46ECAA) and returns difftime(now, [0x004A4210]) (0x40336D -> 0x46F48E, a plain subtraction) truncated
   to an int (0x46EF58) -- `now` less the epoch the Time Warp moves.  Read at one `now` before and after the
   move, so the two differ by exactly what the warp moved the epoch. */
static int vv3_log_world_clock(int now) {
    return now - *(int *)(UINT_PTR)VV3_TW_TIME_EPOCH_VA;
}

/* One "Time warp" record: `years` at `speed`, the world clock `before` -> `after` seconds. */
static void vv3_log_time_warp(int years, int speed, int before, int after, const char *changed_by) {
    char lines[256];
    wsprintfA(lines, "  Time: %d years (%s speed)\n  World clock: %d -> %d (seconds)\n  Changed by: %s\n",
              years, vv3_log_speed(speed), before, after, changed_by);
    vv_change_log_village(VV3_LOG_GAME, VV_KIND_TIME_WARP, lines);
}

/* The manager, and the speed field on it.  Reads the singleton POINTER rather
   than calling the lazy getter at 0x428B60, for the same reason the pending-row
   probe above does: the getter constructs a manager when there is none, and a
   null pointer already answers the question.  The field never moves: 256
   Villagers (Experimental) keeps every game-object field where it is. */
static int *vv3_speed_field(void) {
    unsigned char *manager =
        *(unsigned char **)(UINT_PTR)VV3_MANAGER_SINGLETON;
    if (manager == 0) {
        return 0;
    }
    return (int *)(manager + VV3_TW_SPEED_OFFSET);
}

/* Returns how many records were carried, 0 when the village is empty -- the
   caller treats that as "nothing happened" and charges nothing. */
static int vv3_time_warp_apply(int speed, int years) {
    unsigned int bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    unsigned char *base = (unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    vv3_add_age_fn add_age = (vv3_add_age_fn)(UINT_PTR)VV3_TW_ADD_AGE_FN;
    int units = years * VV3_TW_UNITS_PER_YEAR;
    int delta = units * 60 * speed;
    unsigned int i;
    int occupied = 0;

    if (bound == 0 || bound > 256) {
        return 0;               /* unrecognised bound -> do nothing */
    }
    /* Count BEFORE touching anything: an empty village must not move the world
       clock, because the caller charges nothing when this returns zero. Any
       occupied record counts, whether or not the age credit will reach it. */
    for (i = 0; i < bound; ++i) {
        if (*(volatile int *)(base + i * VV3_RECORD_STRIDE + VV3_OFF_ACTIVE)) {
            ++occupied;
        }
    }
    if (occupied == 0) {
        return 0;
    }

    *(int *)(UINT_PTR)VV3_TW_TIME_EPOCH_VA -= delta;

    for (i = 0; i < bound; ++i) {
        unsigned char *rec = base + i * VV3_RECORD_STRIDE;
        if (*(volatile int *)(rec + VV3_OFF_ACTIVE) == 0) {
            continue;
        }
        /* The marker moves for EVERY occupied record, including ones the age
           credit skips.  It is what stops that villager's own tick from
           putting this jump through the clamp -- skipping it would not hold
           the record's age, it would advance it by the clamped amount. */
        *(int *)(rec + VV3_TW_LAST_SEEN_OFFSET) += delta;
        /* Credit only what the engine's own loop would age: it requires the
           tick gate clear and health above zero (0x0045F4A6 / 0x0045F4AF).
           A skeleton holds a record but does not get older. */
        if (*(unsigned char *)(rec + VV3_TW_TICK_GATE_OFFSET) != 0) {
            continue;
        }
        if (*(int *)(rec + VV3_TW_HEALTH_OFFSET) <= 0) {
            continue;
        }
        add_age(rec + VV3_TW_AGE_OFFSET, 0, units);
    }
    return occupied;
}

/* Choose Time Skip Amount (the Story DLL drives it): one step of the Time
   Warp above, at most the years one Time Warp buys at the current speed.
   The villager tick (whose catch-up replays the new age units) rewrites
   every living record's marker (+0xE70) each time it runs, so a marker that
   moved off the value the step left is the sign it has replayed the step. */
static int vv3_skip_watch = -1;
static int vv3_skip_mark;

static int vv3_skip_living(const unsigned char *rec) {
    return *(const volatile int *)(rec + VV3_OFF_ACTIVE) != 0
        && *(const unsigned char *)(rec + VV3_TW_TICK_GATE_OFFSET) == 0
        && *(const int *)(rec + VV3_TW_HEALTH_OFFSET) > 0;
}

static int __stdcall vv3_story_time_skip_step(int years) {
    int *speed_field = vv3_speed_field();
    unsigned int bound = *(volatile unsigned int *)(UINT_PTR)VV3_SLOT_BOUND_PTR;
    unsigned char *base = (unsigned char *)(UINT_PTR)VV3_RECORD_BASE;
    int speed, step;
    int now, clock_before;
    unsigned int i;
    if (speed_field == 0 || years <= 0) {
        return 0;
    }
    speed = *speed_field;
    step = vv3_time_warp_years(speed);
    if (step <= 0) {
        return -1;                     /* paused, or a speed we do not know */
    }
    if (step > years) {
        step = years;
    }
    now = vv3_log_now();
    clock_before = vv3_log_world_clock(now);
    if (vv3_time_warp_apply(speed, step) <= 0) {
        return 0;
    }
    /* Each step is one Time Warp: one "Time warp" record. */
    vv3_log_time_warp(step, speed, clock_before, vv3_log_world_clock(now), "Choose Time Skip Amount");
    vv3_skip_watch = -1;
    for (i = 0; i < bound; ++i) {      /* bound is 1-256: the apply refused any other */
        unsigned char *rec = base + i * VV3_RECORD_STRIDE;
        if (vv3_skip_living(rec)) {
            vv3_skip_watch = (int)i;
            vv3_skip_mark = *(int *)(rec + VV3_TW_LAST_SEEN_OFFSET);
            break;
        }
    }
    return step;
}

static int __stdcall vv3_story_time_skip_settled(void) {
    unsigned char *rec;
    if (vv3_skip_watch < 0) {
        return 1;
    }
    rec = (unsigned char *)(UINT_PTR)VV3_RECORD_BASE + (unsigned int)vv3_skip_watch * VV3_RECORD_STRIDE;
    return !vv3_skip_living(rec) || *(int *)(rec + VV3_TW_LAST_SEEN_OFFSET) != vv3_skip_mark;
}

/* Whether the game's clock runs (a known speed, not paused): only that time
   counts toward the time skip's replay wait (native/shared/story_bridge.h). */
static int __stdcall vv3_story_time_skip_running(void) {
    int *speed_field = vv3_speed_field();
    return speed_field != 0 && vv3_time_warp_years(*speed_field) > 0;
}

/* Tech-menu row 0.  Owns its own confirmation, afford check, charge and
   result, because what it advances and what it says both depend on the game
   speed at the moment of purchase.

   Return value, which the caller branches on:
     0  the player pressed Cancel -- nothing was said and nothing was done, so
        the Tech menu reopens, exactly as Cancel does on every other row;
     1  applied and charged;
     2  refused, with the reason already shown -- the menu closes afterwards,
        which is what every other refusal in this menu does. */
/* Group a cost with thousands separators, matching every other purchase box in
   this menu: those read their price from a pre-formatted table ("50,000"), but
   Time Warp receives its cost as an argument, so it has to format the value it
   was actually given rather than substitute a fixed string. Mirrors VV1's
   vv1_format_cost. `out` must be at least 16 bytes; the largest upgrade cost is
   7 digits (1,000,000). */
static void vv3_format_cost(int value, char *out) {
    char digits[16];
    int count = 0;
    int position;
    int written = 0;
    if (value < 0) {
        value = 0;
    }
    do {
        digits[count++] = (char)('0' + (value % 10));
        value /= 10;
    } while (value > 0 && count < (int)sizeof(digits));
    for (position = count - 1; position >= 0; --position) {
        out[written++] = digits[position];
        if (position > 0 && (position % 3) == 0) {
            out[written++] = ',';
        }
    }
    out[written] = '\0';
}

/* Exported through the .def alias only, like the rest of this file: adding
   __declspec(dllexport) as well publishes the decorated _ShowVV3TimeWarp@4
   alongside it, which would grow the export table by two. */
int __stdcall ShowVV3TimeWarp(int cost) {
    static const char *const TITLE = "Origins Upgrades";
    char message[1100];
    HWND owner = GetForegroundWindow();
    int *speed_field = vv3_speed_field();
    int *tech = (int *)(UINT_PTR)VV3_TW_TECH_POINTS_VA;
    char cost_text[16];
    int speed, years;
    int now, clock_before;

    if (speed_field == 0) {
        MessageBoxA(owner,
                    "Time Warp could not reach the village. No tech points "
                    "have been deducted.",
                    TITLE, MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV3_TW_REFUSED;
    }
    speed = *speed_field;
    years = vv3_time_warp_years(speed);
    if (years <= 0) {
        /* Paused advances nothing at all, so it must refuse BEFORE any charge
           rather than bill for a no-op. */
        MessageBoxA(owner,
                    speed >= VV3_TW_SPEED_PAUSED
                        ? "Time Warp is unavailable while the game is paused."
                        : "Time Warp could not read the game speed. No tech "
                          "points have been deducted.",
                    TITLE, MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV3_TW_REFUSED;
    }
    vv3_format_cost(cost, cost_text);
    wsprintfA(message,
              vvfp_tr("vvfp.origins/vv3_full_mastery_candidate.ShowVV3TimeWarp.s4",
                      "Do you want to buy Time Warp for %s tech points?\r\nOn %s game speed, this will advance %d villager years.\r\nPress OK to confirm, or Cancel.", 700),
              cost_text, vv3_speed_name(speed), years);
    if (MessageBoxA(owner, message, TITLE,
                    MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND)
        != IDOK) {
        return VV3_TW_CANCELLED;
    }
    if (*tech < cost) {
        MessageBoxA(owner, "Not enough tech points.", TITLE,
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV3_TW_REFUSED;
    }
    now = vv3_log_now();
    clock_before = vv3_log_world_clock(now);
    if (vv3_time_warp_apply(speed, years) <= 0) {
        MessageBoxA(owner,
                    "Time Warp could not reach the village records. No tech "
                    "points have been deducted.",
                    TITLE, MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV3_TW_REFUSED;
    }
    *tech -= cost;
    /* One "Time warp" record; its aging is the warp itself, not a villager record. */
    vv3_log_time_warp(years, speed, clock_before, vv3_log_world_clock(now), "Time Warp");
    wsprintfA(message, "Advanced %d years.", years);
    MessageBoxA(owner, message, TITLE,
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return VV3_TW_APPLIED;
}

__declspec(dllexport) int __stdcall ShowVV3AppearanceChooser(
    int sex,
    int age,
    int *head,
    int *body,
    void *record
) {
    INT_PTR result;
    HWND owner;
    int orig_head;
    int orig_body;
    int orig_mask;
    int cur_mask;
    int look_was;
    int look_changed;
    int gp_open;
    vv3_appearance_sex = sex ? 1 : 0;
    vv3_appearance_age = age;
    vv3_appearance_look_offered = record != NULL && vvfp_head_look_find(3, &vv3_appearance_look_api);
    vv3_appearance_look = look_was = vv3_appearance_look_offered
        ? vv3_appearance_look_api.get(3, record) : VVFP_HEAD_LOOK_AUTO;
    vv3_appearance_old = vvfp_head_look_old(vv3_appearance_look, age);
    vv3_appearance_head = (head && *head >= 0 && *head < VV3_HEAD_COUNT) ? *head : 0;
    vv3_appearance_body = (body && *body >= 0 && *body < VV3_BODY_COUNT) ? *body : 0;
    /* The mask choice comes from the DLL-owned table (never a record byte). */
    cur_mask = VV3_GetMaskForRecord(record);
    vv3_appearance_mask = (cur_mask >= 0 && cur_mask < VV3_MASK_COUNT) ? cur_mask : 0;
    orig_head = vv3_appearance_open_head = vv3_appearance_head;
    orig_body = vv3_appearance_open_body = vv3_appearance_body;
    orig_mask = vv3_appearance_open_mask = vv3_appearance_mask;
    vv3_appearance_open_look = vv3_appearance_look;
    vv3_appearance_record = record;
    vv3_appearance_rng = GetTickCount() | 1u;
    vv3_appearance_sex_changed = 0;
    vvfp_gp_window_open(&vv3_appearance_gp, 3, (const unsigned char *)record);
    vvfp_skin_window_open(&vv3_appearance_skin, 3, record);
    gp_open = vv3_appearance_gp.was;

    owner = begin_modal_over_game();
    result = DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(vv3_appearance_look_offered ? IDD_VV3_APPEARANCE_LOOK : IDD_VV3_APPEARANCE),
        GetForegroundWindow(),
        vv3_appearance_dialog,
        0
    );
    end_modal_over_game(owner);

    /* Cancel / close: no change, no charge, no message. */
    if (result != 1) {
        return 0;
    }
    look_changed = vv3_appearance_look_offered && vv3_appearance_look != look_was;
    /* OK with nothing changed: report it and do not charge. */
    if (vv3_appearance_head == orig_head && vv3_appearance_body == orig_body &&
        vv3_appearance_mask == orig_mask && !look_changed) {
        if (vv3_appearance_sex_changed || vv3_appearance_gp.was != gp_open) {
            return 0;   /* only the sex (made at once) or the gender presentation (kept on OK): free */
        }
        MessageBoxA(GetForegroundWindow(),
            "The appearance is unchanged. No tech points have been deducted.",
            "Villager Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* The head field is hereditary, so changing it warns first; Cancel backs
       out with no write and no charge.  The mask is purely cosmetic (no warning). */
    if (vv3_appearance_head != orig_head) {
        if (MessageBoxA(GetForegroundWindow(),
                "Warning: This will change the villager's head genetics.",
                "Villager Upgrades",
                MB_OKCANCEL | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND)
            != IDOK) {
            return 0;
        }
    }
    /* Commit a changed mask first.  An unchanged mask must not be rebound:
       the getter can fail closed to 0 during a simultaneous live/stored
       ambiguity even when a stored mask exists, and rebinding that value
       would incorrectly clear the stored mask.  If a changed mask cannot be
       bound to exactly one live villager, abort before changing the staged
       head/body values; the exe sees return 0 and therefore performs no
       writes and no 5,000-point charge. */
    if (vv3_appearance_mask != orig_mask &&
        !VV3_SetMaskForRecord(record, vv3_appearance_mask)) {
        MessageBoxA(GetForegroundWindow(),
            g_vv3_mask_last_persist_failed
                ? "The mask choice could not be saved beside the active save. "
                  "No appearance was changed and no tech points have been deducted."
                : "The appearance could not be safely matched to this villager. "
                  "No tech points have been deducted.",
            "Villager Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* The head look (VVFP Head Look.dll's own file), after the mask: a look that cannot be kept puts the
       mask back and keeps nothing.  It is charged like any change -- alone too: the exe charges on 1. */
    if (look_changed && !vv3_appearance_look_api.set(3, record, vv3_appearance_look)) {
        if (vv3_appearance_mask != orig_mask) {
            (void)VV3_SetMaskForRecord(record, orig_mask);
        }
        MessageBoxA(GetForegroundWindow(),
            "The head look could not be kept: the patcher's file for this save could not be written. "
            "Nothing was changed and no tech points have been deducted.",
            "Villager Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (head) {
        *head = vv3_appearance_head;
    }
    if (body) {
        *body = vv3_appearance_body;
    }
    /* The exe writes the new look into the record and charges for it as this returns 1. */
    vv_log_appearance_mask(3, record, orig_head, orig_body, orig_mask, vv3_appearance_head, vv3_appearance_body,
                           vv3_appearance_mask);
    return 1;
}

/* ================= Change Appearance for All dialog (214) =================
   Two panels (Male / Female), each with Body/Head/Mask cyclers whose "-1" state
   = "no change" (leave that field alone).  A single mutually-exclusive mask-mode
   group (Off / VV5-style / Random / Equal / None / Blue / Orange / Red / Purple /
   Chief) overrides the per-sex Mask cyclers for EVERYONE; when any mode but Off is
   chosen, the per-sex Mask cyclers are greyed.  Head/Body stay independent per-sex.
   All logic is DLL-side (vv3_apply_for_all); the exe just calls the export. */
#define IDD_VV3_APPEARANCE_ALL 214
#define IDC_CAF_M_BODY   3201
#define IDC_CAF_M_BODY_P 3202
#define IDC_CAF_M_BODY_N 3203
#define IDC_CAF_M_HEAD   3204
#define IDC_CAF_M_HEAD_P 3205
#define IDC_CAF_M_HEAD_N 3206
#define IDC_CAF_M_MASK   3207
#define IDC_CAF_M_MASK_P 3208
#define IDC_CAF_M_MASK_N 3209
#define IDC_CAF_M_MASK_T 3210
#define IDC_CAF_F_BODY   3221
#define IDC_CAF_F_BODY_P 3222
#define IDC_CAF_F_BODY_N 3223
#define IDC_CAF_F_HEAD   3224
#define IDC_CAF_F_HEAD_P 3225
#define IDC_CAF_F_HEAD_N 3226
#define IDC_CAF_F_MASK   3227
#define IDC_CAF_F_MASK_P 3228
#define IDC_CAF_F_MASK_N 3229
#define IDC_CAF_F_MASK_T 3230
/* 3301..3311 = Off, VV5-style, Random(+None), Random(All 5), Equal,
   then the six single-colour choices None,Blue,Orange,Red,Purple,Chief.

   Random was ONE option here while the other four games offered two.
   VV3's existing "Random" was already the "+ No Mask" variant (% 6, so
   None can be drawn); the never-None variant (% 5 + 1) was missing, so
   VV3 was the only game where a player could not ask for every villager
   to be masked at random. The new mode is inserted at index 3 and the
   colours shift up by one, which keeps this contiguous block rather than
   restructuring VV3 into the separate ID ranges the other games use. */
#define IDC_CAF_MODE_FIRST 3301
#define IDC_CAF_MODE_COUNT 11

static int caf_m_head, caf_m_body, caf_m_mask;   /* -1 = no change */
static int caf_f_head, caf_f_body, caf_f_mask;
static int caf_mask_mode;                          /* 0..10 (radio id - 3301) */
/* Village-wide Head/Body overrides.  The other four games number these
   3220..3226 / 3240..3241, which VV3 cannot reuse because 3220..3229 is
   already its FEMALE panel -- hence the 3400 block. */
#define IDC_CAF_HEAD_FIRST 3400
#define IDC_CAF_HEAD_LAST  3406
#define IDC_CAF_BODY_FIRST 3410
#define IDC_CAF_BODY_LAST  3411
static int caf_head_mode;   /* 0 = off, 1 = random, 2..6 = hair colour + 2 */
static int caf_body_mode;   /* 0 = off, 1 = random */
/* The Head look rows ([0] men, [1] women) and Reset to original (native/shared/appearance_extras.h). */
static int caf_look[2];
static int caf_reset;
static vvfp_head_look_api caf_look_api;
static int caf_look_offered;

/* The "Skin tone:" list (native/shared/skin_tone.h).  1: a change of skin tone ALONE is free, like the
   per-villager row (the owner, 2026-11-28: "Skin tones and gender should be free"; 0 would make it cost 450,000).  With anything else that changes,
   the window's full price either way. */
#define SKIN_TONE_FOR_ALL_FREE 1
static vvfp_skin_all caf_skin;

/* Every living active villager -- the ones vv3_apply_for_all covers -- calls `visit`. */
static void caf_each_covered(void (*visit)(const unsigned char *rec, void *ctx), void *ctx) {
    const unsigned char *rec = (const unsigned char *)(UINT_PTR)VV3_REC_BASE;
    int i, slots = *(int *)(UINT_PTR)VV3_SLOTS_PTR;
    if (slots > 256) slots = 256;
    for (i = 0; i < slots; ++i, rec += VV3_STRIDE) {
        if (rec[VV3_ACTIVE] == 0 || *(const int *)(rec + VV3_HEALTH) <= 0) continue;
        visit(rec, ctx);
    }
}

static void caf_count_one(const unsigned char *rec, void *ctx) {
    int h, b, m;
    ++((int *)ctx)[vv3_caf_original(rec, &h, &b, &m) ? 0 : 1];
}

static void caf_plan_one(const unsigned char *rec, void *ctx) {
    int h, b, m;
    vvfp_ax_look_plan_add((vvfp_ax_look_plan *)ctx, &caf_look_api, 3, rec, caf_look[rec[VV3_GENDER] != 0 ? 1 : 0],
                          caf_reset && vv3_caf_original(rec, &h, &b, &m), &caf_rng);
}

/* The Skin tone list's tone, and Reset to original's birth tone, for one covered villager. */
static void caf_plan_skin(const unsigned char *rec, void *ctx) {
    int h, b, m;
    vvfp_skin_all_plan_reset((vvfp_skin_all *)ctx, 3, rec, &caf_rng, caf_reset && vv3_caf_original(rec, &h, &b, &m));
}

/* Every control to its start: the window opening, and Undo changes. */
static void caf_start(HWND w) {
    int r;
    caf_m_head = caf_m_body = caf_m_mask = -1;
    caf_f_head = caf_f_body = caf_f_mask = -1;
    caf_mask_mode = 0;
    caf_head_mode = caf_body_mode = 0;
    caf_reset = 0;
    for (r = 0; r < IDC_CAF_MODE_COUNT; ++r)
        CheckDlgButton(w, IDC_CAF_MODE_FIRST + r, r == caf_mask_mode ? BST_CHECKED : BST_UNCHECKED);
    SetDlgItemTextA(w, IDC_CAF_M_MASK_T, "No change");
    SetDlgItemTextA(w, IDC_CAF_F_MASK_T, "No change");
    for (r = IDC_CAF_HEAD_FIRST; r <= IDC_CAF_HEAD_LAST; ++r)
        CheckDlgButton(w, r, r == IDC_CAF_HEAD_FIRST ? BST_CHECKED : BST_UNCHECKED);
    for (r = IDC_CAF_BODY_FIRST; r <= IDC_CAF_BODY_LAST; ++r)
        CheckDlgButton(w, r, r == IDC_CAF_BODY_FIRST ? BST_CHECKED : BST_UNCHECKED);
    vvfp_ax_look_rows_init(w, caf_look_offered, caf_look);
    vvfp_skin_all_start(w, &caf_skin);
    for (r = IDC_CAF_M_BODY; r <= IDC_CAF_F_MASK_T; ++r) InvalidateRect(GetDlgItem(w, r), NULL, TRUE);
}

static const char *const caf_mode_names[10] = {
    "Off (use per-sex)", "VV5-style", "Random", "Equal",
    "None", "Blue", "Orange", "Red", "Purple", "Chief"
};

/* Cycle a selector through -1 (no change) then 0..count-1 and back to -1. */
static int caf_cycle(int v, int count, int dir) {
    v += dir;
    if (v < -1) return count - 1;
    if (v >= count) return -1;
    return v;
}

static const char *caf_mask_text(int v) {
    if (v < 0) return "No change";
    return vv3_mask_names[v];
}

/* Draw a preview cell, or a blank "no change" panel when index < 0. */
static void caf_draw(DRAWITEMSTRUCT *item, int bitmap_id, int index,
                     int cell_w, int cell_h) {
    /* The None entry has no artwork, so blitting its cell leaves an empty
       grey box beside Body and Head, which print words. Name it: a blank
       cell reads as a broken preview rather than a deliberate choice. */
    if (bitmap_id == IDB_MASK_STRIP && index == 0) {
        RECT none_rc = item->rcItem;
        HBRUSH none_bg = CreateSolidBrush(RGB(236, 236, 236));
        FillRect(item->hDC, &none_rc, none_bg);
        DeleteObject(none_bg);
        SetBkMode(item->hDC, TRANSPARENT);
        DrawTextA(item->hDC, "(None)", -1, &none_rc,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }

    if (index < 0) {
        HBRUSH bg = CreateSolidBrush(RGB(236, 236, 236));
        FillRect(item->hDC, &item->rcItem, bg);
        DeleteObject(bg);
        DrawTextA(item->hDC, "(no change)", -1, &item->rcItem,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }
    vv3_appearance_draw(item, bitmap_id, index, cell_w, cell_h);
}

static void caf_set_mask_enable(HWND w) {
    BOOL off = (caf_mask_mode == 0);
    EnableWindow(GetDlgItem(w, IDC_CAF_M_MASK_P), off);
    EnableWindow(GetDlgItem(w, IDC_CAF_M_MASK_N), off);
    EnableWindow(GetDlgItem(w, IDC_CAF_F_MASK_P), off);
    EnableWindow(GetDlgItem(w, IDC_CAF_F_MASK_N), off);
}

/* A village-wide Head/Body choice supersedes the matching per-sex cyclers, so
   grey them rather than leaving two controls that disagree about the result. */
static void caf_set_head_body_enable(HWND w) {
    BOOL head_off = (caf_head_mode == 0);
    BOOL body_off = (caf_body_mode == 0);
    EnableWindow(GetDlgItem(w, IDC_CAF_M_HEAD_P), head_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_M_HEAD_N), head_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_F_HEAD_P), head_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_F_HEAD_N), head_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_M_BODY_P), body_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_M_BODY_N), body_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_F_BODY_P), body_off);
    EnableWindow(GetDlgItem(w, IDC_CAF_F_BODY_N), body_off);
}

static INT_PTR CALLBACK vv3_caf_dialog(HWND w, UINT msg, WPARAM wp, LPARAM lp) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(w, msg, wp, lp, &vk_handled)) {
        return vk_handled;
    }
    (void)lp;
    if (msg == WM_INITDIALOG) {
        vvfp_story_relabel(3, w);   /* "OK deducts 0 tech points" */
        center_topmost_on_owner(w);
        caf_start(w);
        caf_set_mask_enable(w);
        caf_set_head_body_enable(w);
        return TRUE;
    } else if (msg == WM_DRAWITEM) {
        DRAWITEMSTRUCT *it = (DRAWITEMSTRUCT *)lp;
        switch (it->CtlID) {
        case IDC_CAF_M_BODY: caf_draw(it, IDB_BODY_M, caf_m_body, VV3_APPEARANCE_CELL_W, VV3_APPEARANCE_CELL_H); return TRUE;
        case IDC_CAF_M_HEAD: caf_draw(it, IDB_HEAD_M_YOUNG, caf_m_head, VV3_APPEARANCE_CELL_W, VV3_APPEARANCE_CELL_H); return TRUE;
        case IDC_CAF_M_MASK: caf_draw(it, IDB_MASK_STRIP, caf_m_mask, VV3_MASK_CELL_W, VV3_MASK_CELL_H); return TRUE;
        case IDC_CAF_F_BODY: caf_draw(it, IDB_BODY_F, caf_f_body, VV3_APPEARANCE_CELL_W, VV3_APPEARANCE_CELL_H); return TRUE;
        case IDC_CAF_F_HEAD: caf_draw(it, IDB_HEAD_F_YOUNG, caf_f_head, VV3_APPEARANCE_CELL_W, VV3_APPEARANCE_CELL_H); return TRUE;
        case IDC_CAF_F_MASK: caf_draw(it, IDB_MASK_STRIP, caf_f_mask, VV3_MASK_CELL_W, VV3_MASK_CELL_H); return TRUE;
        default: break;
        }
    } else if (msg == WM_COMMAND) {
        unsigned int id = LOWORD(wp);
        /* These two run BEFORE the mask branch, not inside it.  3400..3411 can
           never satisfy the 3301..3310 test, so nesting them there left both
           modes stuck at zero: the radio looked selected through the control's
           own behaviour while OK saw no override at all. */
        if (vvfp_ax_look_rows_command(id, caf_look)) return TRUE;
        if (vvfp_skin_all_command(w, &caf_skin, id, HIWORD(wp))) return TRUE;
        if (id == VVFP_AX_UNDO) {
            caf_start(w);
            caf_set_mask_enable(w);
            caf_set_head_body_enable(w);
            return TRUE;
        }
        if (id == VVFP_AX_RESET) {
            int counts[2] = { 0, 0 };
            caf_each_covered(caf_count_one, counts);
            if (vvfp_ax_reset_all_ask(w, "Change Appearance for All", counts[0], counts[1], caf_skin.offered)) caf_reset = 1;
            return TRUE;
        }
        if (id >= IDC_CAF_HEAD_FIRST && id <= IDC_CAF_HEAD_LAST) {
            caf_head_mode = (int)(id - IDC_CAF_HEAD_FIRST);
            caf_set_head_body_enable(w);
            return TRUE;
        }
        if (id >= IDC_CAF_BODY_FIRST && id <= IDC_CAF_BODY_LAST) {
            caf_body_mode = (int)(id - IDC_CAF_BODY_FIRST);
            caf_set_head_body_enable(w);
            return TRUE;
        }
        if (id >= IDC_CAF_MODE_FIRST
            && id <= IDC_CAF_MODE_FIRST + IDC_CAF_MODE_COUNT - 1) {
            int r;
            caf_mask_mode = (int)(id - IDC_CAF_MODE_FIRST);
            for (r = 0; r < IDC_CAF_MODE_COUNT; ++r)
                CheckDlgButton(w, IDC_CAF_MODE_FIRST + r, r == caf_mask_mode ? BST_CHECKED : BST_UNCHECKED);
            caf_set_mask_enable(w);
            return TRUE;
        }
        switch (id) {
        case IDC_CAF_M_BODY_P: caf_m_body = caf_cycle(caf_m_body, VV3_BODY_COUNT, -1); vv3_appearance_repaint(w, IDC_CAF_M_BODY); return TRUE;
        case IDC_CAF_M_BODY_N: caf_m_body = caf_cycle(caf_m_body, VV3_BODY_COUNT,  1); vv3_appearance_repaint(w, IDC_CAF_M_BODY); return TRUE;
        case IDC_CAF_M_HEAD_P: caf_m_head = caf_cycle(caf_m_head, VV3_HEAD_COUNT, -1); vv3_appearance_repaint(w, IDC_CAF_M_HEAD); return TRUE;
        case IDC_CAF_M_HEAD_N: caf_m_head = caf_cycle(caf_m_head, VV3_HEAD_COUNT,  1); vv3_appearance_repaint(w, IDC_CAF_M_HEAD); return TRUE;
        case IDC_CAF_M_MASK_P: caf_m_mask = caf_cycle(caf_m_mask, VV3_MASK_COUNT, -1); SetDlgItemTextA(w, IDC_CAF_M_MASK_T, caf_mask_text(caf_m_mask)); vv3_appearance_repaint(w, IDC_CAF_M_MASK); return TRUE;
        case IDC_CAF_M_MASK_N: caf_m_mask = caf_cycle(caf_m_mask, VV3_MASK_COUNT,  1); SetDlgItemTextA(w, IDC_CAF_M_MASK_T, caf_mask_text(caf_m_mask)); vv3_appearance_repaint(w, IDC_CAF_M_MASK); return TRUE;
        case IDC_CAF_F_BODY_P: caf_f_body = caf_cycle(caf_f_body, VV3_BODY_COUNT, -1); vv3_appearance_repaint(w, IDC_CAF_F_BODY); return TRUE;
        case IDC_CAF_F_BODY_N: caf_f_body = caf_cycle(caf_f_body, VV3_BODY_COUNT,  1); vv3_appearance_repaint(w, IDC_CAF_F_BODY); return TRUE;
        case IDC_CAF_F_HEAD_P: caf_f_head = caf_cycle(caf_f_head, VV3_HEAD_COUNT, -1); vv3_appearance_repaint(w, IDC_CAF_F_HEAD); return TRUE;
        case IDC_CAF_F_HEAD_N: caf_f_head = caf_cycle(caf_f_head, VV3_HEAD_COUNT,  1); vv3_appearance_repaint(w, IDC_CAF_F_HEAD); return TRUE;
        case IDC_CAF_F_MASK_P: caf_f_mask = caf_cycle(caf_f_mask, VV3_MASK_COUNT, -1); SetDlgItemTextA(w, IDC_CAF_F_MASK_T, caf_mask_text(caf_f_mask)); vv3_appearance_repaint(w, IDC_CAF_F_MASK); return TRUE;
        case IDC_CAF_F_MASK_N: caf_f_mask = caf_cycle(caf_f_mask, VV3_MASK_COUNT,  1); SetDlgItemTextA(w, IDC_CAF_F_MASK_T, caf_mask_text(caf_f_mask)); vv3_appearance_repaint(w, IDC_CAF_F_MASK); return TRUE;
        case IDOK: EndDialog(w, 1); return TRUE;
        case IDCANCEL: EndDialog(w, 0); return TRUE;
        default: break;
        }
    } else if (msg == WM_CLOSE) {
        EndDialog(w, 0);
        return TRUE;
    }
    return FALSE;
}

/* Village-wide "Change Appearance for All" (Tech menu, 450,000).  Owns the whole
   transaction DLL-side: show the dialog, and on OK-with-a-change deduct 450k from
   the tech pool 0x00582644 and apply to every active villager.  Returns 1 when it
   charged + applied, else 0 (cancel / nothing changed / insufficient funds). */
#define VV3_CAF_COST 450000
__declspec(dllexport) int __stdcall ShowVV3AppearanceForAll(void) {
    int *tech = (int *)(UINT_PTR)VV3_TECH_POINTS;
    INT_PTR result;
    int changed, affected, charged, skin_only;
    int counts[2] = { 0, 0 };
    static vvfp_ax_look_plan looks;
    char done[320];
    caf_look_offered = vvfp_head_look_find(3, &caf_look_api);
    vvfp_skin_all_open(&caf_skin, 3);

    begin_modal_over_game();
    result = DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_VV3_APPEARANCE_ALL),
                             GetForegroundWindow(), vv3_caf_dialog, 0);
    if (result != 1) {
        return 0;
    }
    changed = (caf_m_head >= 0 || caf_m_body >= 0 || caf_f_head >= 0 || caf_f_body >= 0
               || caf_mask_mode != 0 || caf_m_mask >= 0 || caf_f_mask >= 0
               || caf_head_mode != 0 || caf_body_mode != 0 || caf_reset
               || caf_look[0] != VVFP_AX_LEAVE || caf_look[1] != VVFP_AX_LEAVE);
    skin_only = !changed && vvfp_skin_all_chosen(&caf_skin);
    if (!changed && !skin_only) {
        MessageBoxA(GetForegroundWindow(),
            "Nothing was selected to change. No tech points have been deducted.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (!(skin_only && SKIN_TONE_FOR_ALL_FREE)
        && (unsigned int)*tech < (unsigned int)vvfp_story_price(3, VV3_CAF_COST)) {
        MessageBoxA(GetForegroundWindow(), "Not enough tech points.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* Head is hereditary -> one genetics warning at village scale; Cancel = no charge. */
    if (caf_m_head >= 0 || caf_f_head >= 0 || caf_head_mode != 0 || caf_reset) {
        if (MessageBoxA(GetForegroundWindow(),
                "Warning: This will change the head genetics of every villager "
                "of the selected sex, affecting their descendants.\r\n\r\n"
                "Proceed?",
                "Change Appearance for All",
                MB_OKCANCEL | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND)
            != IDOK) {
            return 0;
        }
    }
    /* The looks first, in one write; put back when the rest of the same OK cannot be kept. */
    caf_each_covered(caf_count_one, counts);
    looks.count = 0;
    if (caf_look_offered) caf_each_covered(caf_plan_one, &looks);
    if (!vvfp_ax_look_plan_commit(&looks, &caf_look_api, 3)) {
        MessageBoxA(GetForegroundWindow(),
            "The head looks could not be kept: the patcher's file for this save could not be written. "
            "Nothing was changed and no tech points have been deducted.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    /* The tones right after the looks, in one write; a failure puts the looks back. */
    caf_skin.count = 0;
    if (caf_skin.offered) caf_each_covered(caf_plan_skin, &caf_skin);
    if (!vvfp_skin_all_commit(&caf_skin, 3)) {
        vvfp_ax_look_plan_undo(&looks, &caf_look_api, 3);
        MessageBoxA(GetForegroundWindow(), VVFP_SKIN_ALL_FAILED_TEXT,
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    affected = vv3_apply_for_all(caf_m_head, caf_m_body, caf_m_mask,
                                 caf_f_head, caf_f_body, caf_f_mask, caf_mask_mode,
                                 caf_head_mode, caf_body_mode, caf_reset);
    if (g_vv3_caf_mask_persist_failed || g_vv3_caf_mask_fail != VV3_CAF_MASK_OK) {
        vvfp_ax_look_plan_undo(&looks, &caf_look_api, 3);
        vvfp_skin_all_undo(&caf_skin, 3);
        affected = 0;
        caf_skin.count = 0;
    } else {
        affected += looks.count;
    }
    charged = affected;                 /* everything but the tones: what the price is for */
    affected += caf_skin.count;
    if (affected == 0) {
        const char *why;
        if (g_vv3_caf_mask_persist_failed) {
            why = "The selected masks could not be saved beside the active save. "
                  "No appearance was changed and no tech points have been deducted.";
        } else if (g_vv3_caf_mask_fail == VV3_CAF_MASK_NO_SLOT) {
            why = "No active save slot is available yet, so masks cannot be "
                  "stored beside the save file. Load or save this village, "
                  "then try again. "
                  "No tech points have been deducted.";
        } else if (g_vv3_caf_mask_fail == VV3_CAF_MASK_BAD_MODE) {
            why = "That mask option was not recognized, so nothing was changed. "
                  "No tech points have been deducted.";
        } else if (g_vv3_caf_mask_fail == VV3_CAF_MASK_AMBIGUOUS) {
            why = "Some villagers cannot be told apart, so their masks could not "
                  "be assigned individually. "
                  "No tech points have been deducted.";
        } else if (g_vv3_caf_mask_fail == VV3_CAF_MASK_NO_ROOM) {
            why = "There was no room to record the selected masks for every "
                  "villager. "
                  "No tech points have been deducted.";
        } else {
            why = "No eligible villagers matched the selected appearance options. "
                  "No tech points have been deducted.";
        }
        MessageBoxA(GetForegroundWindow(), why,
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (vvfp_skin_all_charges(charged, &caf_skin, SKIN_TONE_FOR_ALL_FREE)) {
        *tech -= vvfp_story_price(3, VV3_CAF_COST);
    }
    vvfp_ax_applied_text(done, charged == 0 && SKIN_TONE_FOR_ALL_FREE ? VVFP_SKIN_ALL_FREE_TEXT
                         : "Change Appearance for All applied.", caf_reset, counts[1]);
    MessageBoxA(GetForegroundWindow(), done,
        "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return 1;
}
