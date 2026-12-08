#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "../shared/sidecar_io.h" /* atomic mask-sidecar publish; invalid files set aside */
#include "../shared/story_bridge.h" /* Story / Cheat Upgrades: free upgrades, Pick Island Event */
#include "../shared/vvfp_dialog_kit.h" /* resizable dialogs (min / max), v1.35.80 */
#include "../shared/equal_division.h" /* Equal Division of Labor: seats by skill progress */
#include "../shared/cause_bridge.h"  /* Cause of Death: graves and the Deaths log */
#include "../shared/game_save_slot.h" /* the slot the game itself saves to */
#include "../shared/crosscheck_bridge.h" /* the cross-check: silent at load, asked only at the quit */
#include "../shared/orphan_masks.h"  /* the cross-check's orphan mask entries */
#include "../shared/appearance_log.h" /* "Appearance changed" records in the Births and Conceptions log */
#include "../shared/mask_follow.h"   /* masks follow their villagers through a reload */
#include "../shared/foreign_sidecar.h" /* another village's file is never replaced */
#include "../shared/data_subfolder.h" /* each kind of data file in its own folder */
#include "../shared/head_look.h"      /* Change Appearance's head look: Auto, Young or Old */
#include "../shared/original_look.h"  /* Change Appearance's Reset to original */
#include "../shared/appearance_extras.h" /* Change Appearance's Undo, Reset and Random buttons */
#include "../shared/vvfp_translate.h" /* the drawn labels in the player's language, by key */

/* Every box this companion shows may hold a translation (UTF-8 with a Unicode companion in): shown as
   UTF-16, never read in the ANSI code page (native/shared/vvfp_translate.h).  A test harness that stands its own
   MessageBoxA in keeps it. */
#ifndef MessageBoxA
#define MessageBoxA vvfp_message_box
#endif
#include "../shared/sex_change.h"    /* a villager's sex changed: the mask follows (VvfpVillagerSexChanged) */
#include "../shared/sex_change_ui.h" /* Change Appearance's "Change sex..." button */
#include "../shared/skin_tone.h"     /* Change Appearance's "Skin tone" row ("VVFP Skin Tones.dll") */

/* Sidecar persistence lives next to the game's own saves. CSIDL_PERSONAL
   follows OneDrive redirection (Documents may be C:\Users\<u>\OneDrive\Documents),
   which is exactly where the live .ldw saves are, so declare just the one
   shell32 entry point we need instead of pulling in <shlobj.h>. */
#ifndef CSIDL_PERSONAL
#define CSIDL_PERSONAL 0x0005
#endif
__declspec(dllimport) BOOL __stdcall SHGetSpecialFolderPathA(HWND, LPSTR, int, BOOL);

/* Villager sex flag drives the male/female sprite atlas (render path
   0x45F5CF: cmp [record+0x1B90],0 / setne). Displayed age >= 1100 (55
   displayed years) uses the old-frame atlas page. */
#ifndef VV_SEX_OFFSET
#define VV_SEX_OFFSET 0x1B90
#endif
#ifndef VV_DISPLAY_AGE_OFFSET
#define VV_DISPLAY_AGE_OFFSET 0x1B8C
#endif
/* Atlas geometry: each sprite sheet is a grid of 40x65 cells. Heads have 8
   columns (directional frames); bodies have 16 columns and 10 outfits per
   page, split across pages 0..2 (male_bodies00/01/02 etc.). The picker shows
   one fixed viewing frame per field (playtest-chosen). */
#ifndef VV_CELL_W
#define VV_CELL_W 40
#endif
#ifndef VV_CELL_H
#define VV_CELL_H 65
#endif
#ifndef VV_HEAD_FRAME_COL
#define VV_HEAD_FRAME_COL 5
#endif
#ifndef VV_BODY_FRAME_COL
/* Bodies use a 16-column atlas (vs the head's 8), and its column order differs
   from the head's: col 5 faces the wrong way. The front-facing (camera-on)
   frame is the 9th column counting from 1 at the left = 0-based col 8
   (owner-selected; sits in the symmetric front hemisphere cols 8-14 per an
   L-R silhouette-symmetry scan of the atlas). */
#define VV_BODY_FRAME_COL 8
#endif
#ifndef VV_BODY_ROWS_PER_PAGE
#define VV_BODY_ROWS_PER_PAGE 10
#endif

/* Minimal GDI+ flat-API surface (declared here to stay in C). Linked against
   gdiplus.lib; used only to load the PNG atlases and blit one cell. */
typedef INT GpStatus;
typedef void GpImage;
typedef void GpBitmap;
typedef void GpGraphics;
struct GdiplusStartupInputC {
    UINT32 GdiplusVersion;
    void *DebugEventCallback;
    BOOL SuppressBackgroundThread;
    BOOL SuppressExternalCodecs;
};
__declspec(dllimport) GpStatus __stdcall GdiplusStartup(
    ULONG_PTR *token, const struct GdiplusStartupInputC *input, void *output);
__declspec(dllimport) void __stdcall GdiplusShutdown(ULONG_PTR token);
__declspec(dllimport) GpStatus __stdcall GdipCreateBitmapFromFile(
    const WCHAR *filename, GpBitmap **bitmap);
__declspec(dllimport) GpStatus __stdcall GdipCreateFromHDC(
    HDC hdc, GpGraphics **graphics);
__declspec(dllimport) GpStatus __stdcall GdipDrawImageRectRectI(
    GpGraphics *graphics, GpImage *image,
    INT dstx, INT dsty, INT dstw, INT dsth,
    INT srcx, INT srcy, INT srcw, INT srch,
    INT srcUnit, void *imageAttributes, void *callback, void *callbackData);
__declspec(dllimport) GpStatus __stdcall GdipDeleteGraphics(GpGraphics *graphics);
__declspec(dllimport) GpStatus __stdcall GdipDisposeImage(GpImage *image);

static ULONG_PTR gdiplus_token = 0;

#ifndef VV_HEAD_OFFSET
#define VV_HEAD_OFFSET 0x1BB8
#endif
#ifndef VV_CLOTHING_OFFSET
#define VV_CLOTHING_OFFSET 0x1BBC
#endif
/* VV4 head/body catalogs are gender-independent, unlike VV1's RNG(19)/RNG(20):
   the native clothing chooser (sub_419590) cycles the body field 0..28 for
   every villager (29 values), and both the male_heads and female_heads atlases
   carry exactly 30 rows (head 0..29). So no gender read is needed. */
#ifndef VV_HEAD_COUNT
#define VV_HEAD_COUNT 30
#endif
#ifndef VV_BODY_COUNT
#define VV_BODY_COUNT 30
#endif
/* Cosmetic Heathen-mask overlay. Each villager's mask selection is held in the
   DLL-owned side-table below (never in a villager record); the render caves
   draw the chosen mask cell through the game's own ldwImageGrid, built from
   Images\vvfp_mask_atlas00.png (vv_ensure_mask_atlas), on top of the drawn head
   when the selection is non-zero.
   0 = none, 1..5 = Blue/Orange/Red/Purple/Tribal Chief. */
#ifndef VV_MASK_COUNT
#define VV_MASK_COUNT 6   /* (None) + 5 masks */
#endif
static const char *const g_mask_names[VV_MASK_COUNT] = {
    "(None)", "Blue Mask", "Orange Mask", "Red Mask", "Purple Mask",
    "Tribal Chief Mask"
};

/* SAFE STORAGE (never touches the villager record or the game save): the mask
   selection lives in a DLL-owned side-table keyed by villager INDEX. The
   villager record array is fixed at 0x5101EC with stride 0x2E3C (RE'd:
   game-ctx global 0x50E568 + 0x1C84, iterator FUN_00467490), so
   index = (record - 0x5101EC) / 0x2E3C, valid 0..149. A non-record pointer
   yields a non-multiple offset -> index -1 -> treated as (None), never a write.
   The table lives in the DLL's writable data (never an executable section, so
   no W^X / self-modifying-code concern), and its address is published to the
   render cave via a fixed .shr slot at init (see vv4_publish_mask_table).
   Persistence rides a sidecar file next to the save (see the sidecar helpers). */
/* Villager record array base. The game's own accessors are authoritative:
   the Details menu gets a record via FUN_00466040(this=0x50E568, idx) which
   returns this + 0x44 + idx*0x2E3C = 0x50E5AC + idx*0x2E3C, and the Full
   Mastery walker passes 0x50E5AC as the array base. (An earlier derivation
   used 0x5101EC = ctx+0x1C84, which is wrong -- it left vv_villager_index
   returning -1 for every real record, so masks never stored or rendered.) */
/* With 256 Villagers (Experimental) the manager is at 0x800000 and has 256
   slots; both are read from the executable (native/shared/vv4_villager_table.h),
   so this one DLL serves either build.  VV_MAX_VILLAGERS sizes the side tables
   for the larger build; every walk over records stops at vv_slots(). */
#include "../shared/vv4_villager_table.h"

static unsigned int g_vv_rec_base;
static int g_vv_slots;

static void vv_locate(void) {
    unsigned int rva, slots;
    if (g_vv_rec_base != 0) {
        return;
    }
    vv4_villager_table((const unsigned char *)(UINT_PTR)0x400000u, &rva, &slots);
    g_vv_slots = (int)slots;
    g_vv_rec_base = 0x400000u + rva + 0x44u;
}

static unsigned int vv_rec_base(void) {
    vv_locate();
    return g_vv_rec_base;
}

static int vv_slots(void) {
    vv_locate();
    return g_vv_slots;
}

#define VV_REC_ARRAY_BASE vv_rec_base()
#define VV_REC_STRIDE     0x2E3Cu
#define VV_MAX_VILLAGERS  256
/* The villager's OWN name, 25 bytes, read here as identity only (never written).
   Proven three ways: the burial writer 0x45D4B4 copies it into the grave record
   (push 0x19; lea eax,[edi+0x1B9C]; call strncpy), the birth routine at
   0x460A1E hands it to the conception function, and the display formatter at
   0x416F88 renders it in the "son of X and Y" line.  It matches VV5's +0x1B9C
   and sits in the sibling cluster (age 0x1B8C, gender 0x1B90, name 0x1B9C)
   that both games share.

   This was previously 0x1BC0.  That address is also a real 24-byte villager
   string, which is why the mistake survived, but 0x45F3B3 fills it by copying
   an INCOMING string argument from [esp+0x16c], and the block after it copies a
   second incoming string from [esp+0x170] -- two externally supplied names
   written onto the villager, not the villager's own.  Hashing it meant two
   villagers sharing those names and sex produced the same fingerprint, so a
   restored mask could attach to the wrong villager: the same collision this
   fingerprint exists to prevent. */
#define VV_NAME_OFFSET    0x1B9Cu
/* Occupied/free flag (byte). The game's villager-creation routine
   (FUN_00466270) scans slots 0..149 for the FIRST record whose +0x1CC4 byte is
   0 and reuses it for a newborn, so a dead villager's index gets reallocated.
   0 = free/dead, nonzero = occupied. Read-only; the sweep below uses it. */
#define VV_OCCUPIED_OFFSET 0x1CC4
static unsigned char g_mask_by_index[VV_MAX_VILLAGERS];
/* Slot-reuse guard. PRIMARY defence is the per-frame clear-on-death sweep
   (vv_mask_sweep, run from Vv4MaskCacheSurface): the instant a masked slot goes
   free (+0x1CC4 == 0) its mask is cleared, so a reused slot starts mask-less and
   index-keying stays correct with no record writes. SECONDARY is a fingerprint
   of STABLE fields (gender + name — NOT likes/dislikes/head/body/age, which all
   mutate during play and would false-invalidate a living villager's mask) that
   backstops the ~1-frame death-then-reuse race the sweep could miss. */
static unsigned int g_mask_fp[VV_MAX_VILLAGERS];
/* Per-slot "has ever held a live villager this session" latch. It lets the
   sweep tell "slot freed by a death" (clear the mask) apart from "slot not
   populated yet" (a village hasn't loaded, e.g. at the main menu) -- so a mask
   restored from the sidecar before its villager exists is NOT wiped. */
static unsigned char g_slot_seen_alive[VV_MAX_VILLAGERS];
/* A separate generation gate for fingerprint invalidation.  The sweep may
   discover an occupied record in the same callback that first exposes a
   partially initialized load frame; only a later completed sweep may promote
   that observation to identity-ready and authorize clearing/persisting a
   fingerprint mismatch. */
static unsigned char g_slot_identity_ready[VV_MAX_VILLAGERS];

/* The identity the fingerprints in g_mask_fp were taken with: 3, or 2 while
   a version-2 file (gender and name only) waits for its first follow, which
   rewrites every entry it can place with the version-3 identity. */
static unsigned int g_fp_version = 3u;
/* The identity of EVERY occupied record (0 = empty) when the table was keyed:
   it decides whether the villagers moved at all, which an ambiguous identity
   needs (native/shared/mask_follow.h).  Stored in a version-3 file; a
   version-2 file has none, which counts as "moved". */
static unsigned int g_mask_roster[VV_MAX_VILLAGERS];
static int g_mask_roster_known;
/* The part of each record's identity a rename does not change (gender and
   the parents' names), taken with g_mask_roster on the last follow; memory
   only, 0 for an empty record.  How a rename is told from a new occupant
   (vv_roster_renamed, native/shared/mask_follow.h).  Unknown again whenever
   the roster is replaced from a file or reset. */
static unsigned int g_mask_stable[VV_MAX_VILLAGERS];
static int g_mask_stable_known;
/* ANOTHER VILLAGE IN THE ARRAY (native/shared/foreign_sidecar.h).  The
   present hook that runs the sweep also runs at the menus, and since
   v1.35.66 the slot comes from the game's own field, which names a slot
   before its village is in the records.  When nobody on screen is in the
   table's roster, the table is not this array's: it is kept aside here,
   untouched, and the live table starts empty; the file is never replaced
   (an empty table is not written over it, a first mask moves it aside).
   The moment the table's own villagers are on screen again it comes back. */
static unsigned char g_stash_mask[VV_MAX_VILLAGERS];
static unsigned int g_stash_fp[VV_MAX_VILLAGERS];
static unsigned int g_stash_roster[VV_MAX_VILLAGERS];
static int g_stash_active;
static int g_mask_foreign;

/* The save builder cave records the game's selected save number here. This is
   patch-owned .shr storage, not a villager field or a save byte. The builder
   passes the slot as its first stack argument and is entered for every save;
   zero means that no usable save slot is selected. */
#define VV4_MASK_SAVE_SLOT_VA 0x728FCCu
static int g_current_slot = 0;
static int g_sidecar_loaded = 0;

static int vv_write_mask_sidecar(void);
/* 1 when the load is settled (read, or legitimately absent), 0 when the
   path could not be built and the load must stay pending. */
static int vv_read_mask_sidecar(void);

static void vv_clear_mask_state(void) {
    int i;
    for (i = 0; i < VV_MAX_VILLAGERS; i++) {
        g_mask_by_index[i] = 0;
        g_mask_fp[i] = 0;
        g_slot_seen_alive[i] = 0;
        g_slot_identity_ready[i] = 0;
        g_mask_roster[i] = 0;
    }
    g_fp_version = 3u;
    g_mask_roster_known = 0;
    g_mask_stable_known = 0;
    g_stash_active = 0;
    g_mask_foreign = 0;
}

static int vv_captured_save_slot(void) {
    int slot = *(volatile int *)(UINT_PTR)VV4_MASK_SAVE_SLOT_VA;
    /* The game's own current slot first (its save manager,
       native/shared/game_save_slot.h), then the stub's capture, which can lag
       behind a village made or switched to in this session. */
    return vv_current_save_slot(4, (slot >= 1 && slot <= 5) ? slot : 0);
}

/* Switch the sidecar namespace before any render or UI path can consume the
   table. Missing/invalid slot 0 is deliberately fail-closed. */
static void vv_sync_save_slot(void) {
    int slot = vv_captured_save_slot();
    if (slot != g_current_slot) {
        vv_clear_mask_state();
        g_current_slot = slot;
        g_sidecar_loaded = (slot == 0) ? 1 : 0;
    }
}

/* Every mask table access goes through this gate, including the Details/raw
   draw exports and UI writes. Present is normally the first caller, but it is
   not a safe synchronization boundary when the game changes saves between two
   draw calls. */
static void vv_prepare_mask_state(void) {
    vv_sync_save_slot();
    if (g_current_slot > 0 && !g_sidecar_loaded) {
        /* LATCH ONLY WHEN THE LOAD SETTLED. This used to set the flag
           first, so a read that could not build its path -- a locked
           legacy sidecar -- left an empty table marked loaded with no
           retry. The next write then migrated the real file and
           overwrote it. Found in review. */
        g_sidecar_loaded = vv_read_mask_sidecar();
    }
}

/* Clear masks whose slot has been freed/reused by the game. Read-only over the
   villager array; called once per frame from the present-path surface cache. */
static unsigned int vv_identity(const unsigned char *villager);
static unsigned int vv_fingerprint(const unsigned char *villager);
static unsigned int vv_stable_identity(const unsigned char *villager);
static int vv_mask_follow_table(void);
static int vv_mask_sex_log_apply(int slots);


static int vv_mask_sweep(void) {
    int idx;
    int changed = 0;
    int slots = vv_slots();
    for (idx = 0; idx < slots; idx++) {
        const unsigned char *rec =
            (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)idx * VV_REC_STRIDE);
        if (rec[VV_OCCUPIED_OFFSET] != 0) {
            if (g_slot_seen_alive[idx]) {
                g_slot_identity_ready[idx] = 1;
            }
            g_slot_seen_alive[idx] = 1;              /* slot currently holds a villager */
        }
    }
    /* FOLLOW BEFORE CLEARING (Codex, #516).  After a reload in the same
       process the seen-alive latches still describe the old layout, so the
       records the repack emptied at the top read "was alive, now free".
       Cleared first, their masks were lost before they could be moved to the
       villagers who now sit lower; moved first, what is left on an empty
       record really belonged to a villager who is gone. */
    changed |= vv_mask_follow_table();
    for (idx = 0; idx < slots; idx++) {
        const unsigned char *rec =
            (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)idx * VV_REC_STRIDE);
        if (rec[VV_OCCUPIED_OFFSET] == 0 && g_slot_seen_alive[idx] && g_mask_by_index[idx] != 0) {
            g_mask_by_index[idx] = 0;                /* was alive, now freed -> drop mask */
            g_mask_fp[idx] = 0;
            g_slot_identity_ready[idx] = 0;
            changed = 1;
        }
    }
    return changed;
}

/* MASKS FOLLOW THEIR VILLAGERS.  Every game loads a save packed into records
   0, 1, 2, ..., so after a death and a reload everyone behind the dead
   villager is in a lower record.  Once every occupied record has been seen
   on two sweeps (its identity readable: the same gate the old mismatch
   clear used), each mask is moved to the record of the one villager who
   carries its stored identity (native/shared/mask_follow.h).  A version-2
   table (gender and name) is then rewritten with version-3 identities,
   taken from the villager now holding each mask; an entry with nobody to
   take one from cannot be carried into the new file and is dropped.
   Returns 1 when the table changed (the caller persists it). */
static int vv_mask_follow_table(void) {
    static unsigned int live[VV_MAX_VILLAGERS];
    static unsigned int live_stable[VV_MAX_VILLAGERS];
    static unsigned char moved_mask[VV_MAX_VILLAGERS];
    static unsigned int moved_fp[VV_MAX_VILLAGERS];
    int slots = vv_slots();
    int idx;
    int anyone = 0;
    int any_mask = 0;
    int roster_delta = 0;
    int sex_logged = 0;
    int changed;
    for (idx = 0; idx < slots; idx++) {
        const unsigned char *rec =
            (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)idx * VV_REC_STRIDE);
        live[idx] = 0;
        live_stable[idx] = 0;
        if (rec[VV_OCCUPIED_OFFSET] == 0) {
            continue;
        }
        if (!g_slot_identity_ready[idx]) {
            return 0;                   /* still loading: nothing is concluded yet */
        }
        anyone = 1;
        live[idx] = vv_identity(rec);
        live_stable[idx] = vv_stable_identity(rec);
    }
    if (!anyone) {
        return 0;
    }
    if (g_stash_active && vv_roster_shares(slots, g_stash_roster, live) == 1) {
        /* The table's own village is back on screen: its masks return, as
           they were, and are followed onto it below. */
        for (idx = 0; idx < slots; idx++) {
            g_mask_by_index[idx] = g_stash_mask[idx];
            g_mask_fp[idx] = g_stash_fp[idx];
            g_mask_roster[idx] = g_stash_roster[idx];
            if (live[idx] == 0) {
                g_slot_seen_alive[idx] = 0;      /* the other array's latches say nothing here */
                g_slot_identity_ready[idx] = 0;
            }
        }
        g_mask_roster_known = 1;
        g_mask_stable_known = 0;
        g_stash_active = 0;
        g_mask_foreign = 0;
    } else if (!g_stash_active && g_mask_roster_known && g_fp_version == 3u
               && vv_table_any(g_mask_by_index, slots)
               && vv_roster_shares(slots, g_mask_roster, live) == 0) {
        /* Nobody on screen is in the table: another array (the menus' state,
           another village).  Followed now, every mask would be dropped and
           the empty table written over the file. */
        for (idx = 0; idx < slots; idx++) {
            g_stash_mask[idx] = g_mask_by_index[idx];
            g_stash_fp[idx] = g_mask_fp[idx];
            g_stash_roster[idx] = g_mask_roster[idx];
            g_mask_by_index[idx] = 0;
            g_mask_fp[idx] = 0;
            g_mask_roster[idx] = 0;
        }
        g_mask_roster_known = 0;
        g_mask_stable_known = 0;
        g_stash_active = 1;
        g_mask_foreign = 1;
    }
    /* A SEX CHANGE the save may not hold (native/shared/sex_change.h): the first follow after a load reads
       the slot's "Sex Changes" log, and each identity the table keeps for a villager it names, with the
       other sex, reads as the one they have now. */
    if (!g_mask_stable_known && vv_mask_sex_log_apply(slots) > 0) {
        sex_logged = 1;              /* the file is written under the identities they have now */
    }
    /* A RENAME (Codex, #516).  The identity hashes the name, so a villager
       the player renames read as a new occupant and lost the mask.  One
       record changed since the last look, its gender and parents unchanged:
       the same villager -- the mask stays and takes the new identity. */
    if (g_mask_roster_known && g_mask_stable_known) {
        int renamed = vv_roster_renamed_in_play(slots, g_mask_roster, g_mask_stable, live, live_stable);
        if (renamed >= 0) {
            if (g_mask_by_index[renamed] != 0 && g_mask_fp[renamed] == g_mask_roster[renamed]) {
                g_mask_fp[renamed] = live[renamed];
            }
            g_mask_roster[renamed] = live[renamed];
            roster_delta = 1;
        }
    }
    /* IN PLAY (the identity audit): the last look was taken in this village, with no load since
       (a load, a slot change or the village coming back from the menus clears g_mask_stable_known):
       nobody moves in play, so one of two villagers of one identity dying is no repack. */
    changed = g_mask_roster_known && g_mask_stable_known
        ? vv_mask_follow_in_play(slots, g_mask_by_index, g_mask_fp, g_mask_roster, live, 0, moved_mask, moved_fp)
        : vv_mask_follow(slots, g_mask_by_index, g_mask_fp,
                         g_mask_roster_known ? g_mask_roster : NULL, live, 0, moved_mask, moved_fp);
    changed |= sex_logged;
    if (g_fp_version == 2u) {
        for (idx = 0; idx < slots; idx++) {
            if (moved_mask[idx] != 0) {
                if (live[idx] != 0) {
                    moved_fp[idx] = vv_fingerprint(
                        (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)idx * VV_REC_STRIDE));
                } else {
                    moved_mask[idx] = 0;
                    moved_fp[idx] = 0;
                }
            }
        }
        g_fp_version = 3u;
        changed = 1;
    }
    for (idx = 0; idx < slots; idx++) {
        g_mask_by_index[idx] = moved_mask[idx];
        g_mask_fp[idx] = moved_fp[idx];
        any_mask |= moved_mask[idx] != 0;
        if (g_mask_roster[idx] != live[idx]) {
            g_mask_roster[idx] = live[idx];   /* the table is keyed to the villagers here now */
            roster_delta = 1;
        }
        g_mask_stable[idx] = live_stable[idx];
    }
    g_mask_stable_known = 1;
    /* ANY ROSTER CHANGE IS WRITTEN (Codex, #516), not only one on a masked
       record: the whole roster decides on the next load whether anybody
       moved, so an unmasked death and birth left out of the file would read
       as a repack there and drop an ambiguous identity's mask.  A table with
       no masks has nothing a stale roster could cost. */
    if (roster_delta && any_mask) {
        changed = 1;
    }
    if (!g_mask_roster_known) {
        g_mask_roster_known = 1;
        changed = 1;
    }
    return changed;
}

/* The villager's parents' names, 25 bytes each, set at birth and never
   changed: the "two externally supplied names written onto the villager" by
   0x45F3B3 (see VV_NAME_OFFSET above), read by the statistics companion and
   the population exporter as father +0x1BC0 and mother +0x1BD9.  Empty for
   founders and arrivals. */
#define VV_FATHER_NAME_OFFSET 0x1BC0u
#define VV_MOTHER_NAME_OFFSET 0x1BD9u

/* Version 2 identity: gender and name. */
static unsigned int vv_fingerprint_v2(const unsigned char *villager) {
    unsigned int h = 2166136261u;               /* FNV-1a */
    unsigned int sex = *(const unsigned int *)(villager + VV_SEX_OFFSET);
    const unsigned char *name = villager + VV_NAME_OFFSET;
    int i;
    for (i = 0; i < 4; i++) { h = (h ^ ((unsigned char *)&sex)[i]) * 16777619u; }
    /* 25, not 24: the game's burial writer at 0x45D4B2 copies this field with
       `push 0x19`, so it holds 25 characters and stopping at 24 made two names
       differing only in the last character hash identically. */
    for (i = 0; i < 25 && name[i]; i++) { h = (h ^ name[i]) * 16777619u; }
    /* Mix a terminator so a short name is not a prefix of a longer one --
       "Lu" and "Lulli" would otherwise differ only by the bytes the loop
       never reaches.  VV3's fingerprint already does this. */
    h = (h ^ 0xFFu) * 16777619u;
    return h ? h : 1u;                           /* reserve 0 = "no fp stored" */
}

/* Version 3 identity: gender, name AND the parents' names.  A reload
   renumbers the villagers (every game loads a save packed into records 0,
   1, 2, ...), so a mask is now moved to wherever its villager is
   (vv_mask_follow_table) -- and gender plus name alone would let a dead
   masked villager's mask move to a living namesake.  With the parents in it
   only a sibling of the same name and gender could share it, and a shared
   identity is never guessed at. */
static unsigned int vv_fingerprint(const unsigned char *villager) {
    unsigned int h = vv_fingerprint_v2(villager);
    int i;
    for (i = 0; i < 25 && villager[VV_FATHER_NAME_OFFSET + i]; i++) {
        h = (h ^ villager[VV_FATHER_NAME_OFFSET + i]) * 16777619u;
    }
    h = (h ^ 0xFEu) * 16777619u;
    for (i = 0; i < 25 && villager[VV_MOTHER_NAME_OFFSET + i]; i++) {
        h = (h ^ villager[VV_MOTHER_NAME_OFFSET + i]) * 16777619u;
    }
    h = (h ^ 0xFDu) * 16777619u;
    return h ? h : 1u;
}

/* What a rename leaves alone: gender and the parents' names.  Never 0. */
static unsigned int vv_stable_identity(const unsigned char *villager) {
    unsigned int h = 2166136261u;
    unsigned int sex = *(const unsigned int *)(villager + VV_SEX_OFFSET);
    int i;
    for (i = 0; i < 4; i++) { h = (h ^ ((unsigned char *)&sex)[i]) * 16777619u; }
    for (i = 0; i < 25 && villager[VV_FATHER_NAME_OFFSET + i]; i++) {
        h = (h ^ villager[VV_FATHER_NAME_OFFSET + i]) * 16777619u;
    }
    h = (h ^ 0xFEu) * 16777619u;
    for (i = 0; i < 25 && villager[VV_MOTHER_NAME_OFFSET + i]; i++) {
        h = (h ^ villager[VV_MOTHER_NAME_OFFSET + i]) * 16777619u;
    }
    h = (h ^ 0xFDu) * 16777619u;
    return h ? h : 1u;
}

static unsigned int vv_identity(const unsigned char *villager) {
    return g_fp_version == 2u ? vv_fingerprint_v2(villager) : vv_fingerprint(villager);
}

static int vv_villager_index(const unsigned char *villager) {
    unsigned int off;
    unsigned int idx;
    if (villager == NULL) {
        return -1;
    }
    off = (unsigned int)villager - VV_REC_ARRAY_BASE;
    if (off % VV_REC_STRIDE != 0) {          /* not a real record slot */
        return -1;
    }
    idx = off / VV_REC_STRIDE;
    return idx < (unsigned int)vv_slots() ? (int)idx : -1;
}

/* ---- A villager's sex changed (native/shared/sex_change.h) -----------------
   The identity holds the sex, so the mask, the roster and the stable part
   kept for them are carried to the identity they have now. */
static const unsigned char *vv_sex_record(int index) {
    return index >= 0 && index < vv_slots()
        ? (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)index * VV_REC_STRIDE) : NULL;
}

static int vv_sex_present(const unsigned char *record) {
    return record[VV_OCCUPIED_OFFSET] != 0;
}

/* Every stored identity `from` (the masks' and the roster's) reads as `to`; only record `only`'s when it is
   not -1.  Returns how many changed. */
static int vv_mask_rekey(unsigned int from, unsigned int to, int only) {
    int i, n = 0, slots = vv_slots();
    for (i = 0; i < slots; ++i) {
        if (only >= 0 && i != only) {
            continue;
        }
        if (g_mask_fp[i] == from) {
            g_mask_fp[i] = to;
            ++n;
        }
        if (g_mask_roster[i] == from) {
            g_mask_roster[i] = to;
            ++n;
        }
    }
    return n;
}

/* The slot's "Sex Changes" log at a load: for each living villager it names (a name nobody else living
   has), the identity with the other sex reads as the one they have now.  Returns how many changed. */
static int vv_mask_sex_log_apply(int slots) {
    static unsigned int from[VV_MAX_VILLAGERS], to[VV_MAX_VILLAGERS];
    int n, k, changed = 0;
    if (g_current_slot <= 0) {
        return 0;
    }
    n = vv_sex_log_pairs(4, g_current_slot, slots, vv_sex_record, vv_sex_present, vv_identity, from, to,
                         VV_MAX_VILLAGERS);
    for (k = 0; k < n; ++k) {
        changed += vv_mask_rekey(from[k], to[k], -1);
    }
    return changed;
}

/* `record` live with the new sex, `before` a copy as it was.  1 when anything was carried. */
int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    const unsigned char *r = (const unsigned char *)record;
    unsigned int from, to;
    int idx, i, slots, carried;
    if (game != 4 || r == NULL || before == NULL) {
        return 0;
    }
    vv_prepare_mask_state();
    if (g_current_slot <= 0 || (slot > 0 && slot != g_current_slot) || g_stash_active) {
        return 0;                    /* not this table's village */
    }
    idx = vv_villager_index(r);
    if (idx < 0) {
        return 0;
    }
    from = vv_identity((const unsigned char *)before);
    to = vv_identity(r);
    if (from == to) {
        return 0;
    }
    /* Somebody else who still carries the old identity may own what is kept under it: then only this
       record's own entry moves. */
    slots = vv_slots();
    for (i = 0; i < slots; ++i) {
        const unsigned char *o = vv_sex_record(i);
        if (i != idx && vv_sex_present(o) && vv_identity(o) == from) {
            break;
        }
    }
    carried = vv_mask_rekey(from, to, i < slots ? idx : -1);
    g_mask_stable[idx] = vv_stable_identity(r);   /* a later rename is still told as one */
    if (carried > 0 && vv_table_any(g_mask_by_index, slots)) {
        (void)vv_write_mask_sidecar();
    }
    return carried > 0;
}

static int vv_get_mask(const unsigned char *villager) {
    int idx;
    unsigned char m;
    unsigned int fp;
    vv_prepare_mask_state();
    idx = vv_villager_index(villager);
    if (idx < 0) {
        return 0;
    }
    m = g_mask_by_index[idx];
    if (m == 0 || m >= VV_MASK_COUNT) {
        return 0;
    }
    /* Position is stable across the bulk set and across save/reload (VV5's
       proven approach), but it is not sufficient by itself: a newborn can
       replace a masked villager between two present callbacks while the slot
       remains occupied on both sweeps.  Validate the stable identity before
       returning a restored/session mask.  During the first load frame the
       sidecar may be available before the game's record/name initialization;
       leave that entry alone until a completed sweep has observed the slot
       alive and the following sweep has promoted that observation, so
       load ordering cannot erase a valid restored mask.  On the next lookup a
       real identity mismatch is stale state: clear it and write the current
       save's sidecar immediately, preventing a later frame/process from
       resurrecting the deceased villager's mask. */
    if (g_mask_fp[idx] != 0) {
        fp = vv_identity(villager);
        if (g_mask_fp[idx] != fp) {
            /* Not this villager's mask -- but not necessarily stale: after a
               reload its villager is in another record, and the sweep's
               vv_mask_follow_table moves it there (or drops it once nobody
               carries it).  Clearing it here, before that, lost the mask of
               everyone behind a death. */
            return 0;
        }
    } else {
        /* A nonzero mask without an identity is malformed/incomplete sidecar
           state.  Never expose it as an index-only mask. */
        g_mask_by_index[idx] = 0;
        g_mask_fp[idx] = 0;
        if (g_current_slot > 0) {
            vv_write_mask_sidecar();
        }
        return 0;
    }
    return (int)m;
}

/* Read-only counterpart for bulk-operation preflight.  Unlike vv_get_mask,
   this deliberately does not repair stale side-table entries or persist them:
   a true no-op must not mutate or save anything before its zero-result gate.
   The same slot, range, and fingerprint checks still prevent a reused record
   from inheriting another villager's mask. */
static int vv_peek_mask(const unsigned char *villager) {
    int idx;
    unsigned char m;
    vv_prepare_mask_state();
    idx = vv_villager_index(villager);
    if (idx < 0) return 0;
    m = g_mask_by_index[idx];
    if (m == 0 || m >= VV_MASK_COUNT || g_mask_fp[idx] == 0) return 0;
    if (g_mask_fp[idx] != vv_identity(villager)) return 0;
    return (int)m;
}

/* Compare a planned mask against both the logical, fingerprint-checked value
   and the exact raw slot state.  A desired None must clear malformed/stale
   bytes too; vv_peek_mask intentionally reports those as logical None. */
static int vv4_mask_plan_changes(int desired, int current,
                                 unsigned char raw_mask,
                                 unsigned int raw_fp) {
    if (desired == 0) {
        return raw_mask != 0 || raw_fp != 0;
    }
    return desired != current;
}

static void vv_set_mask(unsigned char *villager, int mask) {
    int idx;
    vv_prepare_mask_state();
    idx = vv_villager_index(villager);
    if (idx < 0) {
        return;
    }
    if (mask > 0 && mask < VV_MASK_COUNT) {
        g_mask_by_index[idx] = (unsigned char)mask;
        g_mask_fp[idx] = vv_identity(villager);
    } else {
        g_mask_by_index[idx] = 0;
        g_mask_fp[idx] = 0;
    }
}

/* --- Mask atlas as a game sprite (for the thunk-reuse render) ---------------
   Instead of a raw SDL blit (which ignored the game's per-draw scroll/scale
   transform -> masks absent in-world / too tiny on the scaled portrait), the
   head-draw caves draw the mask THROUGH the game's own head-draw thunk
   (0x409A70) with the head's x/y/facing/transform. That needs the mask atlas as
   a drawable game sprite object.

   Build it via the game's MULTI-FILE ldwImageGrid ctor FUN_0040ABA0 -- the SAME
   ctor the head atlases use -- so the object layout is byte-identical to what the
   draw path (FUN_00408c40 -> FUN_0040a990) reads. Critically, that draw resolves
   the SURFACE from the surface-ARRAY at this[0xc]; the single-file loader leaves
   this[0xc]=0 so the draw finds no surface and blits nothing. The multi-file ctor
   populates this[0xc]. (Confirmed by the VV2 + VV5 chats; VV5 renders masks the
   same way on this engine.)

     void __thiscall FUN_0040ABA0(this, name, ext, cols, rows, subcols, subrows):
         this[0xc] = surface array (cols*rows entries), loads "<name><c><r><ext>"
         this[8]=cols this[9]=rows this[2]=subcols this[3]=subrows
         this[4]=totalW/subcols (=cellW) this[5]=totalH/subrows (=cellH)
         this[0xa]=fileW/cellW this[0xb]=fileH/cellH

   With cols=1, rows=1, subcols=8, subrows=5 on one 320x325 file it yields
   cellW=40, cellH=65, one surface at this[0xc][0], and FUN_0040a990 selects the
   cell as (facing-col x mask-row). The ctor sprintf's "%s%d%d%s" -> "<name>00.png"
   so we ship Images\vvfp_mask_atlas00.png; the name is passed BARE (no "Images\\"
   -- the loader resolves relative to a working dir that already contains Images).

   Over-allocated to 0x70 and zeroed so the scaled-view clip path (FUN_00407f80
   reads this+0x60..0x6c when transform!=100) sees sane zero bounds instead of
   reading past a 0x34 object (the two hooked twins pass transform==100, which
   skips that path, but the over-alloc is cheap insurance). The object ptr is
   published to a fixed .shr slot the head cave reads; a failed load leaves
   cellW 0 and the cave draws no mask (no crash). */
#define VV_ALLOC_FN      0x470C5Cu     /* game allocator: void*(unsigned size) */
#define VV_LDWGRID_CTOR  0x40ABA0u     /* ldwImageGrid multi-file __thiscall ctor */
#define VV_MASK_ATLAS_SLOT_VA 0x728D70u /* .shr slot: published atlas obj ptr */
#define VV_BIGHEAD_ATLAS_SLOT_VA 0x728A3Cu /* .shr: Details-only 3-facing atlas */
static void *g_mask_atlas_obj = NULL;
static int g_mask_atlas_tried = 0;
static void *g_bighead_atlas_obj = NULL;
static int g_bighead_atlas_tried = 0;

static void vv_ensure_mask_atlas(void) {
    void *obj;
    /* BARE name -- the game names its own atlases bare ("male_heads"), and the
       ctor sprintf's "%s%d%d%s" -> "vvfp_mask_atlas00.png", fopen'd relative to a
       working dir that resolves into Images\. A leading "Images\\" would double
       to Images\Images\... and fail to load. */
    static const char atlas_name[] = "vvfp_mask_atlas";
    static const char atlas_ext[] = ".png";
    const char *namep = atlas_name;
    const char *extp = atlas_ext;
    if (g_mask_atlas_tried) {
        return;                        /* one-shot: never retry (no crash loop) */
    }
    g_mask_atlas_tried = 1;
    obj = ((void *(__cdecl *)(unsigned int))(UINT_PTR)VV_ALLOC_FN)(0x70u);
    if (obj == NULL) {
        return;
    }
    {   /* zero the over-alloc so the clip path reads sane bounds */
        unsigned int *z = (unsigned int *)obj;
        int i;
        for (i = 0; i < 0x70 / 4; i++) z[i] = 0;
    }
    /* FUN_0040ABA0(this=obj, name, ext, cols=1, rows=1, subcols=8, subrows=5),
       __thiscall, callee-cleans the 6 stack args (ret 0x18). */
    __asm {
        push 5
        push 8
        push 1
        push 1
        mov  eax, extp
        push eax
        mov  eax, namep
        push eax
        mov  ecx, obj
        mov  eax, VV_LDWGRID_CTOR
        call eax
    }
    /* CLIP BOUNDS (this+0x60..0x6c = left/top/right/bottom). The draw's clip
       stage FUN_00407f80 reads these whenever the transform != 100 (walking
       villagers pass ~93, NOT 100), and rejects the sprite when they're 0 --
       which is why masks never drew in the scrolled village while the details
       path (which happened to pass) did. Set a viewport wider than any on-screen
       coord so masks always pass the clip and draw at the head's own scale. */
    {
        int *o = (int *)obj;
        o[0x18] = -30000;      /* byte 0x60: left   */
        o[0x19] = -30000;      /* byte 0x64: top    */
        o[0x1a] =  30000;      /* byte 0x68: right  */
        o[0x1b] =  30000;      /* byte 0x6c: bottom */
    }
    /* Reject a failed/empty load (cellW at obj[4] == 0) so the cave never draws
       a garbage cell. */
    if (((unsigned int *)obj)[4] == 0) {
        return;
    }
    g_mask_atlas_obj = obj;
    *(void **)(UINT_PTR)VV_MASK_ATLAS_SLOT_VA = obj;   /* publish to the head cave */
}

/* VV5 renders its Details portrait through a dedicated 3-facing x 5-mask
   atlas instead of enlarging the eight-facing village sheet.  VV4's Details
   compositor is instruction-for-instruction equivalent at the head draw, so
   use the same atlas geometry here.  The deterministic VV4 asset is generated
   from VV5's approved bighead atlas and ships as
   Images\vvfp_bighead_mask_atlas00.png. */
static void vv_ensure_bighead_atlas(void) {
    void *obj;
    static const char atlas_name[] = "vvfp_bighead_mask_atlas";
    static const char atlas_ext[] = ".png";
    const char *namep = atlas_name;
    const char *extp = atlas_ext;
    if (g_bighead_atlas_tried) {
        return;
    }
    g_bighead_atlas_tried = 1;
    obj = ((void *(__cdecl *)(unsigned int))(UINT_PTR)VV_ALLOC_FN)(0x70u);
    if (obj == NULL) {
        return;
    }
    {
        unsigned int *z = (unsigned int *)obj;
        int i;
        for (i = 0; i < 0x70 / 4; i++) z[i] = 0;
    }
    /* FUN_0040ABA0(this, name, ext, cols=1, rows=1, subcols=3, subrows=5). */
    __asm {
        push 5
        push 3
        push 1
        push 1
        mov  eax, extp
        push eax
        mov  eax, namep
        push eax
        mov  ecx, obj
        mov  eax, VV_LDWGRID_CTOR
        call eax
    }
    {
        int *o = (int *)obj;
        o[0x18] = -30000;
        o[0x19] = -30000;
        o[0x1a] =  30000;
        o[0x1b] =  30000;
    }
    if (((unsigned int *)obj)[4] == 0) {
        return;
    }
    g_bighead_atlas_obj = obj;
    *(void **)(UINT_PTR)VV_BIGHEAD_ATLAS_SLOT_VA = obj;
}

/* Head-draw caves call this: ensure the atlas is built + published, validate
   the live stable identity, and return its mask (0 = none). */
int __stdcall Vv4MaskGetForRecord(unsigned char *villager) {
    int mask;
    /* The cross-check (silent while played), from the head-draw caves (world and
       Details): only a village draws heads -- the present hook also runs at
       the menus -- and this is the export those caves call. */
    vvfp_crosscheck_bridge(4, villager != NULL);
    vv_prepare_mask_state();
    vv_ensure_mask_atlas();
    vv_ensure_bighead_atlas();
    mask = vv_get_mask(villager);
    /* Skip the mask on non-living villagers: the mausoleum-collection bonus
       spawns GHOSTS from dead villager records that still carry a mask in the
       index-keyed side-table and render through the same world compositor. Gate
       on the game's own liveness fields (matching vv_eligible): dead flag +0x1CC7
       set, or health +0x1C40 <= 0. Render-only -- the stored mask is untouched,
       so a revived villager gets it back. */
    if (mask > 0 && (villager[0x1CC7] != 0 ||
                     *(const int *)(villager + 0x1C40) <= 0)) {
        mask = 0;
    }
    return mask;
}

/* --- Sidecar persistence ---------------------------------------------------
   The mask side-table is snapshotted to a small file that lives NEXT TO the
   game's own saves (never inside the .ldw, so a save can never be corrupted):
   <Documents>\LDW\<exe-basename>\vvfp_masks_<slot>.dat, where <Documents> comes from
   SHGetSpecialFolderPathA(CSIDL_PERSONAL) so it follows OneDrive redirection to
   wherever the live .ldw saves actually are. Written on chooser OK; read once,
   lazily, on the first present frame for the captured save slot. The stored fingerprints guard identity on
   reload, and the sweep's seen-alive latch keeps a restored mask until its
   villager appears. Format: "VVMK" + u32 version + u32 count (150, or 256 from
   the 256 Villagers build) + count mask bytes + count u32 fingerprints
   (magic/version added per VV3/VV5 advice so the
   entry shape can evolve without silently misreading an old file). There is no
   legacy global sidecar migration: slot 0 and malformed/missing files remain
   all-unmasked. */
/* Bumped to 2 when VV_NAME_OFFSET was corrected from 0x1BC0 to 0x1B9C.  Every
   fingerprint in a version-1 file was computed over the wrong string, so those
   files must not be read: the version gate makes them ignored outright, which
   restores a save as all-unmasked, rather than silently matching stale
   fingerprints and putting masks on the wrong villagers. */
#define VV_SIDECAR_VERSION 3u
/* Version 3 (this build) stores the version-3 identity (gender, name and
   the parents' names); a version-2 file is still read, its gender-and-name
   fingerprints kept until the first follow rewrites them (vv_identity). */
#define VV_SIDECAR_VERSION_V2 2u

/* Move a sidecar left by an older build into the name this one reads.

   The data files moved into "Virtual Villagers Fun Patcher Data" when the
   folders were spelled out. A player upgrading still has valid persisted
   masks under the loose pre-move name, and a loader that looks only at the
   new path clears them -- the village comes back unmasked even though the
   state is sitting right there. The other five games already migrate; VV4
   was missed. Found in review.

   Every failure is silent and harmless: the worst case is the old file
   staying where it is and the village loading unmasked, which is exactly
   what happens today. */
/* 1 to proceed, 0 when a legacy sidecar exists and could NOT be moved.
   The result used to be discarded, so a transient failure left the
   caller reporting success while pointing at a file that does not
   exist -- after which an empty table could be published over the
   real records. Found in review. */
static int vv4_migrate_legacy_sidecar(const char *new_path,
                                       const char *docs,
                                       const char *base,
                                       int slot) {
    char legacy[MAX_PATH];
    if (new_path == NULL || docs == NULL || base == NULL) {
        return 1;
    }
    /* THE BOUND BELOW ASSUMES ONE DIGIT, so the slot has to be one. The
       caller validates it, but this formats %d into a buffer sized for a
       single character, and a multi-digit slot is not a real save slot. */
    if (slot < 0 || slot > 9) {
        return 1;
    }
    if (GetFileAttributesA(new_path) != INVALID_FILE_ATTRIBUTES) {
        return 1;               /* already migrated, or never needed it */
    }
    if ((size_t)lstrlenA(docs) + (size_t)lstrlenA(base)
        + sizeof("\\LDW\\\\vvfp_masks_0.dat") > sizeof(legacy)) {
        return 1;
    }
    wsprintfA(legacy, "%s\\LDW\\%s\\vvfp_masks_%d.dat", docs, base, slot);
    if (GetFileAttributesA(legacy) == INVALID_FILE_ATTRIBUTES) {
        return 1;               /* nothing of that vintage to migrate */
    }
    if (!MoveFileA(legacy, new_path)) {
        /* The masks are still there under the old name. */
        return 0;
    }
    return 1;
}

static int vv_build_sidecar_path(char *out, int slot) {
    char exe[MAX_PATH];
    char base[MAX_PATH];
    char docs[MAX_PATH];
    DWORD n;
    int i, start, end, j;
    if (slot < 1 || slot > 5 ||
        !SHGetSpecialFolderPathA(NULL, out, CSIDL_PERSONAL, TRUE)) {
        return 0;
    }
    /* `out` is appended to below, so keep the bare Documents path for the
       legacy migration, which needs it after the appends have happened. */
    if (lstrlenA(out) >= (int)sizeof(docs)) {
        return 0;
    }
    lstrcpyA(docs, out);
    n = GetModuleFileNameA(NULL, exe, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        return 0;
    }
    start = 0;
    for (i = (int)n - 1; i >= 0; i--) {
        if (exe[i] == '\\' || exe[i] == '/') { start = i + 1; break; }
    }
    end = (int)n;
    for (i = (int)n - 1; i > start; i--) {
        if (exe[i] == '.') { end = i; break; }    /* strip the extension */
    }
    j = 0;
    for (i = start; i < end && j < MAX_PATH - 1; i++) {
        base[j++] = exe[i];
    }
    base[j] = '\0';
    /* lstrcatA has no destination bound. Validate the COMPLETE final path
       before the first append so a redirected Documents folder plus a long
       renamed executable fails open instead of overrunning path[MAX_PATH].
       The data file now lives in a clearly named folder rather than loose
       beside the saves, so the bound covers that component too. */
    if (lstrlenA(out) + (int)(sizeof("\\LDW\\") - 1) + lstrlenA(base) +
        (int)sizeof("\\" VV_DATA_FOLDER "\\Village Masks - Save 0.dat") > MAX_PATH) {
        return 0;
    }
    lstrcatA(out, "\\LDW");
    CreateDirectoryA(out, NULL);                 /* harmless if it already exists */
    lstrcatA(out, "\\");
    lstrcatA(out, base);
    CreateDirectoryA(out, NULL);
    lstrcatA(out, "\\" VV_DATA_FOLDER);
    CreateDirectoryA(out, NULL);
    /* The masks have a folder of their own inside it, "Village Masks". A
       file an older build left loose in the Data folder is moved in on the
       way (native/shared/data_subfolder.h); if it will not move, the loose
       file is the one read and written, so nothing is shadowed. */
    {
        char name[32];
        lstrcpyA(name, "Village Masks - Save 0.dat");
        name[sizeof("Village Masks - Save ") - 1] = (char)('0' + slot);
        if (!vv_data_file_path(out, MAX_PATH, VV_DATA_SUB_MASKS, name, VV_DATA_RESERVE)) {
            return 0;
        }
    }
    /* A player upgrading from a build that wrote the loose name still has
       their masks under it; move it into place so it is not lost. */
    /* A legacy file that exists and will not move means the masks
       are still under the old name. Refuse rather than hand back a
       path to a file that does not exist: an empty table published
       there would overwrite them for good. Found in review. */
    if (!vv4_migrate_legacy_sidecar(out, docs, base, slot)) {
        return 0;
    }
    return 1;
}

/* The load/publish gate for the mask sidecar (native/shared/sidecar_io.h),
   keyed by save slot: a write is refused until this slot's file has loaded,
   been found missing, or -- present but invalid -- been moved aside intact. */
static vv_sidecar_gate g_mask_gate;

/* A file holds `count` entries: the slot count of the build that wrote it,
   150 (the stock table) or 256 (256 Villagers).  Both are read by either
   build, so a village copied from a 150-slot build into the 256 build keeps
   its masks; a build writes its own count, so a 150-slot build's files are
   byte-for-byte what they always were. */
#define VV4_MASK_SIDECAR_BYTES_FOR(count) \
    (4 + 2 * sizeof(unsigned int) + (count) + 2 * (count) * sizeof(unsigned int))
/* A version-2 file stops after the fingerprints; version 3 adds the roster. */
#define VV4_MASK_SIDECAR_V2_BYTES_FOR(count) \
    (4 + 2 * sizeof(unsigned int) + (count) + (count) * sizeof(unsigned int))
#define VV4_MASK_SIDECAR_BYTES VV4_MASK_SIDECAR_BYTES_FOR(VV_MAX_VILLAGERS)

static unsigned int vv_sidecar_u32(const unsigned char *p) {
    return (unsigned int)p[0] | ((unsigned int)p[1] << 8)
         | ((unsigned int)p[2] << 16) | ((unsigned int)p[3] << 24);
}

static int vv_mask_sidecar_count_ok(unsigned int count) {
    return count == 150u || count == 256u;
}

static int vv_mask_sidecar_valid(const unsigned char *data, DWORD len,
                                 void *ctx) {
    (void)ctx;
    return len >= 12
        && data[0] == 'V' && data[1] == 'V' && data[2] == 'M' && data[3] == 'K'
        && (vv_sidecar_u32(data + 4) == VV_SIDECAR_VERSION
            || vv_sidecar_u32(data + 4) == VV_SIDECAR_VERSION_V2)
        && vv_mask_sidecar_count_ok(vv_sidecar_u32(data + 8))
        && len >= (vv_sidecar_u32(data + 4) == VV_SIDECAR_VERSION
                   ? VV4_MASK_SIDECAR_BYTES_FOR(vv_sidecar_u32(data + 8))
                   : VV4_MASK_SIDECAR_V2_BYTES_FOR(vv_sidecar_u32(data + 8)));
}

/* 1 when the table is on disk (the orphan repair needs to know). */
static int vv_write_mask_sidecar(void) {
    char path[MAX_PATH];
    unsigned int header[2];
    const void *parts[5];
    DWORD sizes[5];
    vv_prepare_mask_state();
    /* NEVER BEFORE THE LOAD SETTLED.  This used to write whatever the load
       had left: a present file that could not be opened, or one that failed
       the magic/version check, was read as an empty table and then replaced
       by it.  Checked before the path is built, so a blocked slot costs no
       file I/O. */
    if (!g_sidecar_loaded || !vv_sidecar_gate_ready(&g_mask_gate, g_current_slot)) {
        return 0;
    }
    if (!vv_build_sidecar_path(path, g_current_slot)) {
        return 0;
    }
    header[0] = g_fp_version;       /* the identity the fingerprints were taken with */
    header[1] = (unsigned int)vv_slots();
    /* Written to "<path>.tmp", every write checked, flushed, then moved over
       the published file, which stays byte-for-byte intact on any failure. */
    parts[0] = "VVMK";            sizes[0] = 4;
    parts[1] = header;            sizes[1] = sizeof(header);
    parts[2] = g_mask_by_index;   sizes[2] = header[1];
    parts[3] = g_mask_fp;         sizes[3] = header[1] * (DWORD)sizeof(unsigned int);
    /* Version 3 adds who held each record when the table was keyed; a table
       still in version-2 fingerprints (not yet followed) has no roster, and
       is written back in its own version-2 shape. */
    parts[4] = g_mask_roster;     sizes[4] = header[1] * (DWORD)sizeof(unsigned int);
    if (g_mask_foreign) {
        /* The file is the stashed village's (vv_mask_follow_table): an empty
           table is never written over it; a table the player has put a mask
           in moves it aside first, and that village's masks stay in the copy. */
        int nothing;
        if (!vv_foreign_before_write(&g_mask_foreign, path, vv_table_any(g_mask_by_index, vv_slots()), &nothing)) {
            return nothing;
        }
        g_stash_active = 0;
    }
    return vv_sidecar_publish(&g_mask_gate, path, parts, sizes, g_fp_version == 2u ? 4 : 5);
}

static int vv_read_mask_sidecar(void) {
    char path[MAX_PATH];
    DWORD rd;
    unsigned char file[VV4_MASK_SIDECAR_BYTES];
    const unsigned char *masks = file + 12;
    const unsigned char *fps;
    int count;
    int i;
    int status;
    vv_sidecar_gate_bind(&g_mask_gate, g_current_slot);
    if (vv_sidecar_gate_throttled(&g_mask_gate)) {
        return 0;                  /* blocked a moment ago: no I/O until the retry */
    }
    if (!vv_build_sidecar_path(path, g_current_slot)) {
        /* THE LOAD IS NOT SETTLED. The path builder refuses when a legacy
           sidecar exists and will not move, so the masks are still on disk
           under the old name. Latching here would leave an empty table
           marked as loaded, and the next write would migrate the real file
           and overwrite it. Found in review. */
        vv_sidecar_gate_block(&g_mask_gate);
        return 0;
    }
    /* Only a genuinely missing file is settled-and-empty (a fresh slot has
       none).  A present file that cannot be opened keeps the load PENDING --
       it is neither read nor written until a later retry opens it.  A present
       file that fails the magic, version or length check is moved aside
       intact before any write may replace it. */
    status = vv_sidecar_load(&g_mask_gate, path, file, sizeof(file), &rd,
                             vv_mask_sidecar_valid, NULL);
    if (status == VV_SIDECAR_LOAD_BLOCKED) {
        return 0;
    }
    if (status == VV_SIDECAR_LOAD_VALID) {
        /* The file's own count (150 or 256, validated above); entries past
           this build's slots are not loaded, and slots past the file's
           count stay unmasked. */
        count = (int)vv_sidecar_u32(file + 8);
        fps = file + 12 + count;
        g_fp_version = vv_sidecar_u32(file + 4);
        g_mask_roster_known = g_fp_version == VV_SIDECAR_VERSION;
        g_mask_stable_known = 0;
        if (count > vv_slots()) {
            count = vv_slots();
        }
        for (i = 0; i < count; i++) {
            g_mask_by_index[i] = (masks[i] < VV_MASK_COUNT) ? masks[i] : 0;
            g_mask_fp[i] = vv_sidecar_u32(fps + i * 4);
            g_mask_roster[i] = g_mask_roster_known
                ? vv_sidecar_u32(file + 12 + (size_t)vv_sidecar_u32(file + 8) * 5u + (size_t)i * 4u) : 0u;
        }
    }
    return 1;
}

/* ---- The cross-check's orphan mask entries (orphan_masks.h) ---------------
   The table is kept by record, and each entry keeps the identity of the
   villager it is for (g_mask_fp, the version-3 identity once the follow has
   run).  An orphan: a mask on a record nobody holds whose identity no
   villager carries -- the occupied records count, a body awaiting burial
   (dead flag, health 0) as much as the living: the save still holds it. */
static vv_om_list g_om_asked;

static void vv4_om_put(int index, unsigned char value, unsigned int id) {
    g_mask_by_index[index] = value;
    g_mask_fp[index] = id;
}

/* -1 until this slot's masks are loaded and followed onto the village. */
static int vv4_om_scan(int slot, vv_om_list *out) {
    static unsigned int ids[VV_MAX_VILLAGERS];
    int slots, i;
    out->count = 0;
    vv_prepare_mask_state();
    if (slot < 1 || slot != g_current_slot || !g_sidecar_loaded
        || !vv_sidecar_gate_ready(&g_mask_gate, g_current_slot) || !g_mask_stable_known || g_fp_version != 3u) {
        return -1;
    }
    slots = vv_slots();
    for (i = 0; i < slots; i++) {
        const unsigned char *rec =
            (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)i * VV_REC_STRIDE);
        ids[i] = rec[VV_OCCUPIED_OFFSET] != 0 ? vv_identity(rec) : 0u;
    }
    for (i = 0; i < slots; i++) {
        if (vv_om_orphan(g_mask_by_index[i], ids[i] != 0, g_mask_fp[i], ids, slots)) {
            vv_om_add(out, i, g_mask_by_index[i], g_mask_fp[i]);
        }
    }
    return out->count;
}

static int vvfp_xc_masks_scan(int game, int slot) {
    return game == 4 ? vv4_om_scan(slot, &g_om_asked) : 0;
}

/* 1 when nothing the scan noted is left undone: removed, or no longer an
   orphan; 0 when the masks cannot be told now or the change could not be
   made (the next scan finds them again). */
static int vvfp_xc_masks_repair(int game, int slot) {
    static vv_om_list now, gone;
    static const vv_om_table table = { vv4_om_put, vv_write_mask_sidecar, 1 };
    char path[MAX_PATH];
    int done = 1;
    if (game == 4 && g_om_asked.count > 0) {
        done = 0;
        if (vv4_om_scan(slot, &now) >= 0) {
            vv_om_still(&g_om_asked, &now, &gone);
            done = gone.count == 0
                   || (vv_build_sidecar_path(path, g_current_slot) && vv_om_commit(4, slot, path, &gone, &table));
        }
    }
    g_om_asked.count = 0;
    return done;
}

/* Called from the present-path hook every frame with the live render-target
   surface ([screen_obj+0x30]); read at the real site, never a guessed global. */
/* "VVFP Fix Huts.dll" (Builders Fix Huts When Idle,: loaded by
   full path and asked to install its detour for this game, once, from this
   per-frame entry -- outside DllMain.  Not shipped (the row is off): nothing
   is installed, the stock scheduler runs. */
static int vvfp_fix_huts_state;   /* 0 = not tried, 1 = installed, -1 = unavailable */

static void vvfp_fix_huts_bridge(void) {
    HMODULE companion;
    int (__stdcall *install)(int game_id);
    if (vvfp_fix_huts_state != 0) {
        return;
    }
    vvfp_fix_huts_state = -1;
    companion = vvfp_startup_ships("VVFP Fix Huts.dll") ? vvfp_load_patcher_dll("VVFP Fix Huts.dll") : NULL;
    if (companion == NULL) {
        return;                   /* not shipped: the row is off */
    }
    install = (int (__stdcall *)(int))GetProcAddress(companion, "VvfpFixHutsInstall");
    if (install != NULL && install(4)) {
        vvfp_fix_huts_state = 1;
    }
}

/* ---- Story / Cheat Upgrades host (Custom Island Event) -----------------
   The save slot the mask sidecar is keyed by, and one villager's mask, set
   exactly as the Change Appearance picker commits one. */
static int __stdcall vv4_story_slot(void) {
    return vv_current_save_slot(4, vv_captured_save_slot());
}

static int __stdcall vv4_story_mask_get(void *record) {
    return vv_peek_mask((const unsigned char *)record);
}

static int __stdcall vv4_story_mask_set(void *record, int mask) {
    if (mask < 0 || mask >= VV_MASK_COUNT || vv_villager_index((const unsigned char *)record) < 0) {
        return 0;
    }
    vv_set_mask((unsigned char *)record, mask);
    vv_write_mask_sidecar();
    return 1;
}

/* Bought island events do not change when the game's own island events come
   (native/shared/island_timer_keep.h): the Origins Island Event's write
   (0x4897B8), the Barrel of Babies' (0x4897E6), the re-arm of an Island
   Event a barrel went ahead of (0x728A6B), the Barrel's own re-arm after a
   relaunch (vv4_paid_rearm below), the Story / Cheat Upgrades' arms (the
   host table below) and the trigger's own (0x43FA3D and its four writes).
   The roster is the one the Barrel's file keeps (vv4_paid_tick below). */
#include "../shared/island_timer_keep.h"
#include "../shared/island_timer_vv4.inc"
static int vv4_itk_roster(unsigned int *out) {
    int slots = vv_slots(), i, n = 0;
    if (VV_REC_ARRAY_BASE == 0u || slots <= 0 || slots > ITK_ROSTER) {
        return 0;
    }
    for (i = 0; i < slots; ++i) {
        const unsigned char *rec = (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)i * VV_REC_STRIDE);
        if (rec[VV_OCCUPIED_OFFSET] != 0) {
            out[i] = vv_fingerprint(rec);
            n += out[i] != 0u;
        }
    }
    return n;
}
static const itk_game VV4_ITK = {
    4, ITK_VV4_SITES, sizeof ITK_VV4_SITES / sizeof ITK_VV4_SITES[0], vv4_story_slot, vv4_itk_roster,
    "Virtual Villagers - The Tree of Life"
};

/* A bought Island Event on its way, for the Tech menu's Island Event row
   (row_block_reason): the keeper's answer (island_timer_keep.h
   itk_on_its_way) -- except that a Barrel bought on its own writes the same
   timer (0) and is the keeper's too.  While the Barrel is armed with no
   Island Event token (0x728B08), what the keeper holds is the Barrel's, and
   the Island Event row stays as the executable leaves it. */
static int vv4_island_on_its_way(void) {
    if (*(volatile unsigned char *)(UINT_PTR)0x00728B04u != 0
        && *(volatile unsigned char *)(UINT_PTR)0x00728B08u == 0) {
        return 0;
    }
    return itk_on_its_way();
}

/* The Story / Cheat Upgrades' "a bought island event is on its way" (the host table's island_on_its_way) is
   the same answer: a Barrel bought on its own is never an island event for a Custom Island Event to put back
   after itself (Codex, #745: Barrel only, then a custom event, armed a random island event for free). */
static int __stdcall vv4_story_island_on_its_way(void) {
    return vv4_island_on_its_way();
}

/* Choose Time Skip Amount: defined with the Time Warp below. */
static int __stdcall vv4_story_time_skip_step(int years);
static int __stdcall vv4_story_time_skip_settled(void);
static int __stdcall vv4_story_time_skip_running(void);

static const vvfp_story_host *vvfp_story_host_table(void) {
    static const vvfp_story_host host = {
        sizeof(vvfp_story_host), vv4_story_slot, vv4_story_mask_get, vv4_story_mask_set, NULL,
        vv4_story_time_skip_step, vv4_story_time_skip_settled, vv4_story_time_skip_running,
        itk_story_arming, vv4_story_island_on_its_way
    };
    return &host;
}

/* GAME START.  "VVFP Startup.dll" calls this from the executable's call of
   WinMain -- the game's own thread, outside the loader lock, before the
   game has a window, a village or a save slot -- so the runtime companions
   are loaded and their detours written before the title screen, the slot
   menu and the first load-time catch-up.  Only loads and installs: nothing
   here reads or writes the game's data or calls a game routine.  The ticks
   stay on Vv4MaskCacheSurface; every bridge is install-once.  `game` is the
   executable's own number (4); `shipped` is
   this build's companion bits (native/shared/startup_companions.h). */
static void vv4_barrel_refund_install(void);   /* with the Barrel's file, below */

void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)game;
    vvfp_startup_note_shipped(shipped);   /* every bridge loads only what this build ships */
    VVFP_STARTUP_GUARDED(itk_install(&VV4_ITK));     /* bought island events keep the natural timer */
    VVFP_STARTUP_GUARDED(vv4_barrel_refund_install());   /* a Barrel that can never arrive is refunded */
    VVFP_STARTUP_GUARDED(vvfp_fix_huts_bridge());          /* loads and installs Builders and Healers Work First too */
    VVFP_STARTUP_GUARDED(vvfp_story_startup(4));
    VVFP_STARTUP_GUARDED(vvfp_cause_install_once(4));
    VVFP_STARTUP_GUARDED(vvfp_crosscheck_startup(4));   /* the quit check's hook, after the quit save (crosscheck_bridge.h) */
}

/* The Barrel of Babies bought and not delivered yet (native/shared/paid_purchases.h).
   The purchase charges (saved), arms 0x728B04, sets the three-children flag
   0x728B00, clears the barrel's cooldown 0x4CCA0D and zeroes the island
   timer [world+0x170E0] (saved) so the next scheduler tick presents it; the
   two flags are process-only, so after a relaunch the saved zero timer gave
   a random event instead and the barrel was gone.  Re-armed exactly as the
   purchase arms it, without the charge. */
#include "../shared/paid_purchases.h"
static void vv4_paid_rearm(void) {
    unsigned char *world = *(unsigned char *volatile *)(UINT_PTR)0x004CB51Cu;
    *(volatile unsigned char *)(UINT_PTR)0x00728B00u = 1;      /* three children */
    *(volatile unsigned char *)(UINT_PTR)0x004CCA0Du = 0;      /* no cooldown */
    if (world != NULL) {
        if (itk_state == 1) {
            itk_note((unsigned int *)(world + 0x170E0u), 0u);  /* the game's own next event keeps its time */
        }
        *(volatile unsigned int *)(world + 0x170E0u) = 0u;     /* due now */
    }
}
/* AN ISLAND EVENT BOUGHT BEFORE THE BARREL WAITS BEHIND IT ACROSS A QUIT.
   The Barrel's zero takes the shared timer; the Island Event bought before
   it is put back on the timer by the Barrel's cue (0x728A50) when the Barrel
   is presented -- only while its token 0x728B08 is set, and that token is
   process memory.  So a quit with both pending brought the Barrel back
   (above) and lost the Island Event: a Pick or Custom Island Event put back
   from its own file waited for the next natural event, an Origins Island
   Event never came.  The token is kept in the Barrel's file (bit 0) and set
   again with it; its stamp is the timer the re-arm leaves (0), so it counts
   as on its way until the cue puts it back with a fresh one. */
static unsigned int vv4_paid_held(void) {
    return *(volatile unsigned char *)(UINT_PTR)0x00728B08u != 0 ? 1u : 0u;
}
static void vv4_paid_restore_held(unsigned int bits) {
    if ((bits & 1u) != 0) {
        *(volatile unsigned char *)(UINT_PTR)0x00728B08u = 1;     /* the Island Event bought */
        *(volatile unsigned int *)(UINT_PTR)0x00728B0Cu = 0u;     /* its stamp: the timer re-armed above */
    }
}
static const vv_paid_game VV4_PAID = {
    (volatile unsigned char *)0x00728B04, NULL, 1, "Virtual Villagers - The Tree of Life", vv4_paid_rearm,
    vv4_paid_held, vv4_paid_restore_held
};

/* START OVER, OR THE TRIBE DELETED, IN THE SLOT OF THE VILLAGE IN MEMORY:
   called by "VVFP Save Reset.dll" (ResetDeletedTribe) before the game erases
   the village.  The Barrel (0x728B04, its three-children flag 0x728B00) and
   the Island Event token and stamp (0x728B08 / 0x728B0C) are process memory
   that only a change of slot cleared (the executable's slot stub), so a
   purchase not yet delivered came to the new village started in the same
   slot.  They go with the village that paid for them -- no refund: its tech
   points go with it, and the new village never paid (native/shared/
   paid_purchases.h vv_paid_village_reset).  Another slot's tribe deleted
   from the menu leaves the village in memory as it is. */
void __stdcall VvfpOriginsVillageReset(int game, int slot) {
    if (game != 4 || slot < 1 || slot > 5 || slot != vv_captured_save_slot() || !vv_paid_mapped(&VV4_PAID)) {
        return;
    }
    vv_paid_village_reset(&VV4_PAID);
    *(volatile unsigned char *)(UINT_PTR)0x00728B00u = 0;
    *(volatile unsigned char *)(UINT_PTR)0x00728B08u = 0;
    *(volatile unsigned int *)(UINT_PTR)0x00728B0Cu = 0u;
    itk_village_reset(slot);
}

/* A Barrel of Babies that can never arrive is refunded (native/shared/barrel_refund.h): the
   trigger at 0x43FA3D asks the game's own count (0x467610 on the manager its `mov ecx` at 0x43FA49
   loads) and runs nothing while it is 0; the Barrel rides that trigger (its cue at 0x43FBE5).  Its
   price is the Tech menu's own row 2 (75,000), or 0 when the Origins upgrades are free. */
#include "../shared/barrel_refund.h"
#define VV4_BARREL_PRICE 75000
static int vv4_br_pending(void) {
    return *(volatile unsigned char *)(UINT_PTR)0x00728B04u != 0;
}
static int vv4_br_island_waiting(void) {
    return *(volatile unsigned char *)(UINT_PTR)0x00728B08u != 0;
}
static void vv4_br_cancel(void) {
    *(volatile unsigned char *)(UINT_PTR)0x00728B04u = 0;
    *(volatile unsigned char *)(UINT_PTR)0x00728B00u = 0;
}
static int vv4_br_price(void) {
    return vvfp_story_price(4, VV4_BARREL_PRICE);
}
static void vv4_log_barrel_refunded(int price);   /* with the Origins records, below */
static void vv4_br_withdrawn(void) {
    int price = vv4_br_price();
    vv_paid_withdrawn(4, vv_captured_save_slot());
    /* vv_br_due has just canceled the Barrel and given its price back: one "Village changed" record. */
    vv4_log_barrel_refunded(price > 0 ? price : 0);
}
static const vv_barrel_refund_game VV4_BARREL_REFUND = {
    4, 0x467610u, 0x43FA4Au, (volatile int *)(UINT_PTR)0x004D6F88u,
    vv4_br_pending, vv4_br_island_waiting, vv4_br_cancel, vv4_br_price, vv4_br_withdrawn
};
static void vv4_barrel_refund_install(void) {
    if (vv_paid_mapped(&VV4_PAID)) {
        vv_br_install(&VV4_BARREL_REFUND);
    }
}

static void vv4_paid_tick(void) {
    static unsigned int ids[VV_PAID_RECORDS];
    int slots = vv_slots(), i;
    if (VV_REC_ARRAY_BASE == 0u || slots <= 0 || slots > VV_PAID_RECORDS) {
        return;
    }
    memset(ids, 0, sizeof ids);
    for (i = 0; i < slots; ++i) {
        const unsigned char *rec = (const unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)i * VV_REC_STRIDE);
        if (rec[VV_OCCUPIED_OFFSET] != 0) {
            ids[i] = vv_fingerprint(rec);
        }
    }
    vv_paid_tick(4, vv_captured_save_slot(), ids, &VV4_PAID);
}

void __stdcall Vv4MaskCacheSurface(void *surface) {
    int cleared;
    vvfp_fix_huts_bridge();     /* fix-huts companion: once, fail-open */
    vvfp_story_bridge(4);       /* story / cheat upgrades companion: once, fail-open */
    vvfp_cause_bridge(4);  /* cause of death companion: once, fail-open */
    (void)surface;   /* the hook still passes the render target; nothing here draws */
    itk_install(&VV4_ITK);      /* bought island events keep the natural timer: once (game start made it) */
    vv4_barrel_refund_install(); /* a Barrel that can never arrive is refunded */
    vv4_paid_tick();            /* a bought Barrel not delivered yet survives a quit */
    vv_prepare_mask_state();
    cleared = vv_mask_sweep();  /* clear masks on slots the game freed/reused */
    if (cleared && g_current_slot > 0) {
        /* A death/reuse clear is state, not merely a render decision. Keep the
           exact slot's sidecar in sync so a later process cannot resurrect it. */
        vv_write_mask_sidecar();
    }
}

static HINSTANCE module_instance;

enum {
    IDD_ORIGINS_TECH = 201,
    IDD_ORIGINS_VILLAGER = 202,
    IDD_ORIGINS_APPEARANCE = 203,
    IDD_ORIGINS_FORALL = 214,
    ID_BUY_FIRST = 1000,
    ID_BUY_LAST = 1016,          /* 17 tech rows (row 16 = Change Appearance for All) */
    ID_CHECK_FIRST = 1100,
    ID_HEAD_LABEL = 2000,
    ID_HEAD_PREV = 2001,
    ID_HEAD_NEXT = 2002,
    ID_HEAD_PIC = 2003,
    ID_BODY_LABEL = 2010,
    ID_BODY_PREV = 2011,
    ID_BODY_NEXT = 2012,
    ID_BODY_PIC = 2013,
    ID_MASK_LABEL = 2020,
    ID_MASK_PREV = 2021,
    ID_MASK_NEXT = 2022,
    ID_MASK_PIC = 2023,
    STATE_VILLAGER = 0x10000,
    STATE_VILLAGE_WIDE = 0x20000,
    STATE_RUNNING_ONLY = 0x40000,
    STATE_VILLAGE_WIDE_BUY = 0x80000
};

/* Only one appearance picker can be open at a time (it is a modal dialog),
   so a single file-scope slot for its working state is sufficient -- this
   mirrors module_instance above, which is the same kind of single-instance
   global already used in this file. The tech-point balance check and
   charge live in the caller (the same reused code path every other
   Villager Upgrades row already charges through), not here: this dialog
   only ever previews and either keeps or reverts the head/body fields.

   VV4's head and body catalogs differ from each other and, unlike VV1, do
   NOT depend on gender: the native clothing chooser (sub_419590) cycles the
   body field over 0..28 for every villager (29 values; special value 29 is
   the chief outfit, outside the cycle), and both the male_heads and
   female_heads atlases carry exactly 30 rows (head 0..29). So head_count is
   30 and body_count is 29 for all villagers -- see VV_HEAD_COUNT/VV_BODY_COUNT
   above. Each field is stored as the 0-based atlas row index directly. */
static struct {
    unsigned char *villager;
    int original_head;
    int original_body;
    int original_mask;
    int head_count;
    int body_count;
    int sex;      /* 0 / non-zero -> female / male sprite atlas */
    int is_old;   /* the old head atlas: the head look, else displayed age >= 1,100 (head_look.h) */
} appearance_state;

/* The skin tone (native/shared/skin_tone.h): kept on OK, free, logged by the DLL.  The tone the per-villager
   window's preview draws its cells with (0: the game's own art; set only around those draws). */
static vvfp_skin_window appearance_skin;
static int appearance_preview_tone;

/* GDI+ must NOT be started from DllMain: GdiplusStartup is unsupported under the
   loader lock and can deadlock while loading its dependencies. Initialize it
   lazily the first time the appearance picker (the only GDI+ user) runs. The
   process-exit teardown is likewise left to the OS rather than GdiplusShutdown
   from DllMain. */
static void vv4_ensure_gdiplus(void) {
    if (gdiplus_token == 0) {
        struct GdiplusStartupInputC input;
        input.GdiplusVersion = 1;
        input.DebugEventCallback = NULL;
        input.SuppressBackgroundThread = FALSE;
        input.SuppressExternalCodecs = FALSE;
        GdiplusStartup(&gdiplus_token, &input, NULL);
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        module_instance = instance;
    }
    return TRUE;
}

/* Blit one 40x65 atlas cell for the given head/body value into an
   owner-drawn control. head==1 selects the head sheet + column, otherwise
   the body sheet + column (and its per-page split). The atlas PNGs live in
   the game's Images folder; the villager re-renders live behind this dialog
   regardless, so a failed load simply shows nothing here. */
static void appearance_draw_cell(HDC hdc, RECT rc, int is_head, int value, int clear) {
    WCHAR path[MAX_PATH];
    /* LDW engine convention (matches the VV2 companion): a non-zero sex field
       is female, zero is male. */
    const WCHAR *sex = appearance_state.sex ? L"female" : L"male";
    int age = appearance_state.is_old ? 1 : 0;
    int col, row, page;
    GpBitmap *bitmap = NULL;
    int dstw = rc.right - rc.left;
    int dsth = rc.bottom - rc.top;

    if (clear) {
        FillRect(hdc, &rc, (HBRUSH)(COLOR_BTNFACE + 1));
    }
    /* Every GDI+ user must start GDI+ itself.  ShowOriginsAppearancePicker
       does it on entry, but "Change Appearance for All" is a separate dialog
       that never goes through that path, so opening it first left
       GdiplusStartup uncalled, every GdipCreateBitmapFromFile failing, and all
       the Head and Body cells blank.  It is idempotent: it returns immediately
       once the token exists. */
    vv4_ensure_gdiplus();
    if (is_head) {
        col = VV_HEAD_FRAME_COL;
        row = value;
        wsprintfW(path, L"Images\\%ls_heads%d0.png", sex, age);
    } else {
        /* The body does not change with the head look or the age: the game draws every body from the
           same sheets.  A body sheet's FIRST digit is its place across the body atlas' 2 x 3 grid of
           sheets (0: columns 0-15, directions 0-1, which hold column VV_BODY_FRAME_COL; 1: columns
           16-31), the second its page of rows -- never an age.  Before v1.35.86 the head look's age digit
           went in the first place, so with the head look Old the preview showed column 24 of the next
           sheet (another direction's frame) instead of the body the village draws. */
        col = VV_BODY_FRAME_COL;
        page = value / VV_BODY_ROWS_PER_PAGE;
        row = value % VV_BODY_ROWS_PER_PAGE;
        wsprintfW(path, L"Images\\%ls_bodies0%d.png", sex, page);
    }
    {
        WCHAR toned[MAX_PATH];         /* the villager's skin tone's copy of the sheet, when it is there */
        if (vvfp_skin_preview_path(toned, path, appearance_preview_tone)) {
            lstrcpyW(path, toned);
        }
    }
    if (GdipCreateBitmapFromFile(path, &bitmap) == 0 && bitmap != NULL) {
        GpGraphics *graphics = NULL;
        if (GdipCreateFromHDC(hdc, &graphics) == 0 && graphics != NULL) {
            /* Preserve the 40x65 cell aspect ratio: scale by the smaller of the
               two axis ratios and centre the result, so the sprite is never
               squashed to fill a differently-proportioned control. */
            double scale_x = (double)dstw / VV_CELL_W;
            double scale_y = (double)dsth / VV_CELL_H;
            double scale = scale_x < scale_y ? scale_x : scale_y;
            int draw_w = (int)(VV_CELL_W * scale);
            int draw_h = (int)(VV_CELL_H * scale);
            int draw_x = rc.left + (dstw - draw_w) / 2;
            int draw_y = rc.top + (dsth - draw_h) / 2;
            /* UnitPixel == 2 */
            GdipDrawImageRectRectI(
                graphics, bitmap,
                draw_x, draw_y, draw_w, draw_h,
                col * VV_CELL_W, row * VV_CELL_H, VV_CELL_W, VV_CELL_H,
                2, NULL, NULL, NULL);
            GdipDeleteGraphics(graphics);
        }
        GdipDisposeImage(bitmap);
    }
}

/* Isolated Heathen-mask preview, matching VV5's Change Appearance: show the
   selected mask on its own (not overlaid on the head), front-facing. The mask
   sheet ships beside the head atlases as Images/vvfp_masks.png -- an 8x5 grid
   of 65x145 cells; the front-facing view is column 5, and mask value 1..5 maps
   to rows 0..4. (None) leaves the cell blank. */
/* Preview strip = VV2's shared mask_preview sprites (pixel-identical pickers
   across all 5 games): 240x65 = SIX 40x65 cells, cell index == mask value
   (0 = none/blank, 1..5 = Blue/Orange/Red/Purple/Chief), front frame, ~90% fill.
   scale-to-fit the control preserving aspect, centred; cell 0 draws "(none)". */
/* Only this companion reads the sheet, so it ships in the patcher's folder
   ("Virtual Villagers Fun Patcher Files\\Images\\vvfp_mask_preview.png") and
   is opened by its full path from the executable's own path -- never from the
   current directory, and with the wide API (native/shared/patcher_files.h). */
#define VV_MASK_SHEET "Images\\vvfp_mask_preview.png"
#define VV_MASK_CELL_W 40
#define VV_MASK_CELL_H 65
static void appearance_draw_mask_cell(HDC hdc, RECT rc, int mask) {
    GpBitmap *bitmap = NULL;
    wchar_t sheet[VVFP_PATCHER_FILES_PATH_CAP];
    int dstw = rc.right - rc.left;
    int dsth = rc.bottom - rc.top;
    FillRect(hdc, &rc, (HBRUSH)(COLOR_BTNFACE + 1));
    if (mask <= 0 || mask >= VV_MASK_COUNT) {
        /* (None) has no artwork. The box used to be left blank on the grounds
           that ID_MASK_LABEL underneath already says "(None)", but in the
           Change Appearance for All dialog the mask cell sits beside Body and
           Head, which print "No change" inside the cell itself -- so an empty
           box there reads as a broken preview rather than a choice. Name it
           in the cell too. */
        SetBkMode(hdc, TRANSPARENT);
        vvfp_draw_text(hdc, vvfp_tr("vvfp.origins/vv4_origins_icons.appearance_draw_mask_cell.s0","(None)",0), &rc,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }
    vv4_ensure_gdiplus();
    if (vvfp_patcher_file_path_w(sheet, VVFP_PATCHER_FILES_PATH_CAP, VV_MASK_SHEET) != 0
        && GdipCreateBitmapFromFile(sheet, &bitmap) == 0 && bitmap != NULL) {
        GpGraphics *graphics = NULL;
        if (GdipCreateFromHDC(hdc, &graphics) == 0 && graphics != NULL) {
            double scale_x = (double)dstw / VV_MASK_CELL_W;
            double scale_y = (double)dsth / VV_MASK_CELL_H;
            double scale = scale_x < scale_y ? scale_x : scale_y;
            int draw_w = (int)(VV_MASK_CELL_W * scale);
            int draw_h = (int)(VV_MASK_CELL_H * scale);
            int draw_x = rc.left + (dstw - draw_w) / 2;
            int draw_y = rc.top + (dsth - draw_h) / 2;
            GdipDrawImageRectRectI(
                graphics, bitmap,
                draw_x, draw_y, draw_w, draw_h,
                mask * VV_MASK_CELL_W, 0, VV_MASK_CELL_W, VV_MASK_CELL_H,
                2, NULL, NULL, NULL);
            GdipDeleteGraphics(graphics);
        }
        GdipDisposeImage(bitmap);
    }
}

/* Full-screen support ports VV2's player-confirmed approach (its PR #13). Three
   pieces work together; the plain-dialog attempt without them left the menus
   hidden in full-screen. */

/* 1) The game is SDL2-based; in full-screen SDL minimizes its window the instant
      it loses focus to our modal dialog, dropping the player to the desktop and
      hiding the menu. Turn off SDL's minimize-on-focus-loss so the game stays
      full-screen behind the dialog. SDL2.dll is already loaded by the game and
      re-reads the hint on focus loss, so setting it before we create any dialog
      or message box is enough. (Left set for the session, as VV2 does, so it
      also covers the result pop-ups shown after the menu closes.) */
static void vv4_prep_fullscreen(void) {
    HMODULE sdl = GetModuleHandleA("SDL2.dll");
    if (sdl != NULL) {
        typedef int(__cdecl * set_hint_t)(const char *, const char *);
        set_hint_t set_hint = (set_hint_t)GetProcAddress(sdl, "SDL_SetHint");
        if (set_hint != NULL) {
            set_hint("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0");
        }
    }
}

/* 2) The dialogs use DS_CENTER so Windows centers them on the display; this also
      lifts them above the full-screen surface and to the foreground so they are
      visible and clickable. Called from each dialog's WM_INITDIALOG. */
static void vv4_surface_dialog(HWND window) {
    SetWindowPos(window, HWND_TOPMOST, 0, 0, 0, 0,
                 SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
    SetForegroundWindow(window);
}

/* 3) Message boxes must also come topmost/foreground over the full-screen game. */
#define VV_MB_FRONT (MB_SETFOREGROUND | MB_TOPMOST)

/* OFFICIAL per-row purchase-confirm names + costs. Tech rows 6-8 (village-wide)
   use the payload's own OFFICIAL confirm and are skipped here. */
static const char *const g_tech_names[17] = {
    "Time Warp", "Island Event", "Barrel of Babies",
    "Tech Point Doubler", "Food Point Doubler", "Full Heal / Cure All",
    "", "", "", "Complete All Collections", "Reset All Collections",
    "Equal Division of Labor (Includes Parenting)",
    "Equal Division of Labor (No Parenting)",
    "Clear All Skill Preferences",
    "Check Highest Skill (Includes Parenting)",
    "Check Highest Skill (No Parenting)",
    "Change Appearance for All"
};
static const char *const g_tech_costs[17] = {
    "50,000", "30,000", "75,000", "500,000", "500,000", "30,000", "", "", "",
    "1,000,000", "1,000,000", "1,000,000", "1,000,000",
    "500,000", "1,000,000", "1,000,000", "450,000"
};
static const char *const g_villager_names[5] = {
    "Grant Youth", "Grant Full Mastery", "Grant Running",
    "Set Age to 18", "Change Appearance"
};
static const char *const g_villager_costs[5] = {
    "50,000", "100,000", "40,000", "50,000", "5,000"
};

/* Row lookups go through these, never by raw subscript.


   The villager tables hold 5 entries and the tech tables 14, so indexing the
   villager tables with a tech row walks off the end and yields whatever
   follows in .rdata. That is not hypothetical: a player hit it, and the crash
   dump shows user32 dereferencing 0x1C131105 with EDI = ID_BUY_FIRST, i.e.
   while setting a row button's caption from the resulting garbage pointer.

   Returning "" instead is safe for every caller here -- SetDlgItemTextA and
   wsprintfA %s both accept an empty string -- so a mode mix-up degrades to a
   blank label rather than killing the process. */
#define VV4_ARRAY_LEN(a) ((int)(sizeof(a) / sizeof((a)[0])))

static const char *vv4_row_name(int villager_menu, int row) {
    if (row < 0) {
        return "";
    }
    {
        /* the row's own name row (g_villager_names.<row> / g_tech_names.<row>) */
        char stem[96];
        if (villager_menu) {
            if (row >= VV4_ARRAY_LEN(g_villager_names)) {
                return "";
            }
            wsprintfA(stem, "vvfp.origins/vv4_origins_icons.g_villager_names.%d", row);
            return vvfp_tr(stem, g_villager_names[row], 0);
        }
        if (row >= VV4_ARRAY_LEN(g_tech_names)) {
            return "";
        }
        wsprintfA(stem, "vvfp.origins/vv4_origins_icons.g_tech_names.%d", row);
        return vvfp_tr(stem, g_tech_names[row], 0);
    }
}

/* The row's English name, as the logs give it (never translated); NULL past the end of the table or for an
   empty row. */
static const char *vv4_row_english(int villager_menu, int row) {
    const char *name;
    if (row < 0 || row >= (villager_menu ? VV4_ARRAY_LEN(g_villager_names) : VV4_ARRAY_LEN(g_tech_names))) {
        return NULL;
    }
    name = villager_menu ? g_villager_names[row] : g_tech_names[row];
    return name[0] != '\0' ? name : NULL;
}

#include "../shared/village_change_log.h" /* what each Origins purchase changed, in the Births and Conceptions log */

/* ---- Everything an Origins purchase changes is logged (the owner, 2026-12-06: "everything is important and
   must be logged for everything in all vv and vf games") ----

   The villagers: vv_change_log_begin when the player has confirmed a row that changes them, and
   vv_change_log_end with the row's name once its result says it ran; the Parentage Export writes the Age,
   Skills, Likes and dislikes, Health and Job records itself.  The executable does most of these rows (its
   menu code, build_vv4_origins_feature.py), so the begin is taken where this companion confirms the row --
   the menu's standard prompt (upgrade_dialog) or the village-wide prompt (ConfirmOriginsVillageWide), before
   any write -- and the end in the row's result: ShowOriginsUpgradeMessage ("Purchased."),
   ShowOriginsCureResult, ShowOriginsVillageWideResult, the Equal Division apply.  The village: one "Village
   changed" record per Island Event, Barrel of Babies, doubler bought or removed, Complete / Reset All
   Collections and Barrel refunded.  Time Warp and each step of Choose Time Skip Amount: one "Time warp"
   record.

   The confirmed row is remembered until its own result arrives: a result for any other row, or one that
   says nothing ran ("Not enough tech points.", nothing to change), never ends it, and the next confirmation
   replaces it.  Without the Parentage Export every call does nothing. */
#define VV4_LOG_GAME 4
#define VV4_LOG_TECH_VA 0x4D6F88u        /* the village's tech points (the menus' own afford checks) */
#define VV4_LOG_DOUBLERS_VA 0x4D6E10u    /* bit 0 Tech Point Doubler, bit 1 Food Point Doubler (the payload's) */

static int vv4_log_row = -1;             /* the confirmed row awaiting its result; -1 none */
static int vv4_log_detail;               /* 1: a Villager Details row, 0: a Tech row */
static int vv4_log_tech_before;          /* tech points when it was confirmed */
static int vv4_log_flag_before;          /* the doubler's flag when it was confirmed */

static int vv4_log_tech(void) {
    return *(volatile int *)(UINT_PTR)VV4_LOG_TECH_VA;
}

static int vv4_log_doubler(int row) {
    return (*(volatile unsigned int *)(UINT_PTR)VV4_LOG_DOUBLERS_VA & (row == 3 ? 1u : 2u)) != 0;
}

/* The rows' names as the player sees them on the buttons (English). */
static const char *vv4_log_name(int is_detail, int row) {
    static const char *const wide[3] = {
        "Grant Running to All Villagers", "Grant Full Mastery to All Villagers", "All Villagers are Exactly 18"
    };
    if (is_detail) {
        return row < 4 ? vv4_row_english(1, row) : NULL;
    }
    if (row >= 6 && row <= 8) {
        return wide[row - 6];
    }
    return vv4_row_english(0, row);
}

/* The player confirmed (is_detail, row): nothing has changed yet. */
static void vv4_log_confirmed(int is_detail, int row) {
    vv4_log_row = -1;
    if (vv4_log_name(is_detail, row) == NULL
        || (!is_detail && (row == 0 || row >= 13))) {
        return;          /* Time Warp (its own record), the skill-preference rows (their own), Change Appearance */
    }
    vv4_log_detail = is_detail;
    vv4_log_row = row;
    vv4_log_tech_before = vv4_log_tech();
    vv4_log_flag_before = !is_detail && (row == 3 || row == 4) ? vv4_log_doubler(row) : 0;
    if (!is_detail && ((row >= 1 && row <= 4) || row == 9 || row == 10)) {
        return;                          /* the village's own rows: no villager changes */
    }
    vv_change_log_begin(VV4_LOG_GAME);
}

/* 1 when (is_detail, row) is the confirmed row awaiting its result; it is forgotten either way. */
static int vv4_log_take(int is_detail, int row) {
    int match = vv4_log_row >= 0 && vv4_log_row == row && vv4_log_detail == is_detail;
    if (match) {
        vv4_log_row = -1;
    }
    return match;
}

/* The confirmed row's result: it ran, so what it changed in the villagers is written. */
static void vv4_log_villagers_changed(int is_detail, int row) {
    if (vv4_log_take(is_detail, row)) {
        vv_change_log_end(VV4_LOG_GAME, vv4_log_name(is_detail, row));
    }
}

/* A change made with no purchase (a corrupted skill reset, a Running dislike cleared, both free): the
   villagers as they are now (vv4_log_free_begin), the change, then what it changed (vv4_log_free_end),
   "Changed by: <the row's name>".  Nothing confirmed before it awaits a result any more. */
static void vv4_log_free_begin(void) {
    vv4_log_row = -1;
    vv_change_log_begin(VV4_LOG_GAME);
}

static void vv4_log_free_end(int is_detail, int row) {
    vv_change_log_end(VV4_LOG_GAME, vv4_log_name(is_detail, row));
}

/* One "Village changed" record: `what` (lines), the tech points when they changed, the row's name. */
static void vv4_log_village(const char *name, const char *what, int tech_before, int with_tech) {
    char lines[384];
    char line[128];
    lstrcpyA(lines, what);
    if (with_tech && vv4_log_tech() != tech_before) {
        wsprintfA(line, "  Tech points: %d -> %d\n", tech_before, vv4_log_tech());
        lstrcatA(lines, line);
    }
    wsprintfA(line, "  Changed by: %s\n", name);
    lstrcatA(lines, line);
    vv_change_log_village(VV4_LOG_GAME, VV_KIND_VILLAGE, lines);
}

/* Island Event, Barrel of Babies or a doubler bought ("Purchased."). */
static void vv4_log_village_bought(int row) {
    char what[128];
    if (!vv4_log_take(0, row)) {
        return;
    }
    if (row == 1 || row == 2) {
        wsprintfA(what, "  %s: on its way\n", vv4_log_name(0, row));
    } else {
        wsprintfA(what, "  %s: %s -> %s\n", vv4_log_name(0, row), vv4_log_flag_before ? "on" : "off",
                  vv4_log_doubler(row) ? "on" : "off");
    }
    vv4_log_village(vv4_log_name(0, row), what, vv4_log_tech_before, 1);
}

/* A doubler removed ("Removed."): the payload cleared its bit (it is only reached for an owned doubler,
   with no confirmation and no charge). */
static void vv4_log_village_removed(int row) {
    char what[128];
    wsprintfA(what, "  %s: on -> off\n", vv4_log_name(0, row));
    vv4_log_village(vv4_log_name(0, row), what, 0, 0);
}

/* Complete / Reset All Collections (rows 9 / 10) changed the collectibles found `before` -> `after`; the
   payload charged before the apply, so the tech points are read against the confirmation's. */
static void vv4_log_collections(int row, int before, int after) {
    char what[96];
    int confirmed = vv4_log_take(0, row);
    wsprintfA(what, "  Collectibles found: %d -> %d\n", before, after);
    vv4_log_village(vv4_log_name(0, row), what, vv4_log_tech_before, confirmed);
}

/* A Barrel of Babies that could never arrive was canceled and its `price` given back
   (native/shared/barrel_refund.h: the tech points already hold the refund). */
static void vv4_log_barrel_refunded(int price) {
    vv4_log_village("Barrel of Babies", "  Barrel of Babies: on its way -> canceled (nobody left to receive it)\n",
                    vv4_log_tech() - price, 1);
}

/* What a skill-preference row changed in the villagers, "Changed by: <the row's English name>". */
static void vv4_log_prefs(int kind) {
    /* kind 0 / 1 / 2 (SP_CLEAR / SP_HIGHEST_P / SP_HIGHEST_NP below) is row 13 / 14 / 15 */
    vv_change_log_end(VV4_LOG_GAME, vv4_row_english(0, 13 + (kind >= 0 && kind <= 2 ? kind : 2)));
}

/* A buy prompt for `name` (already its own row's translation) at `price` (shown as 0 while Story / Cheat Upgrades are free): the name and the
   prompt each their own row's translation. */
static int vv4_buy_prompt(HWND owner, const char *name, const char *price, const char *caption) {
    char msg[1100];
    wsprintfA(msg, vvfp_tr("vvfp.origins/vv4_origins_icons.upgrade_dialog.s12",
                           "Do you want to buy %s for %s tech points?\r\nPress OK to confirm, or Cancel.%s", 400),
              name, vvfp_story_price_text(4, price), "");
    return vvfp_message_box(owner, msg, caption, MB_OKCANCEL | MB_ICONQUESTION | VV_MB_FRONT);
}

static const char *vv4_row_cost(int villager_menu, int row) {
    if (row < 0) {
        return "";
    }
    if (villager_menu) {
        return row < VV4_ARRAY_LEN(g_villager_costs)
            ? vvfp_story_price_text(4, g_villager_costs[row]) : "";
    }
    return row < VV4_ARRAY_LEN(g_tech_costs)
        ? vvfp_story_price_text(4, g_tech_costs[row]) : "";
}
static int g_villager_menu;  /* set at WM_INITDIALOG; menus are modal/one-at-a-time */
/* The full state bitmask handed to the villager menu at open time (low bits:
   0=youth already youngest, 1=already fully mastered, 2=already likes Running,
   3=already 18, 10=no free Like slot). Used by WM_COMMAND to report the
   OFFICIAL no-change line when a would-do-nothing row is clicked. */
static int g_villager_mask;
/* The row/menu the player last acted on, captured at click time so the result
   popup (shown after the menu closes) can name the upgrade. */
static int g_last_row = -1;
static int g_last_villager;

/* Remove a Running dislike from the villager whose record the payload stored in
   the detail-menu scratch slot (.shr 0x728D40), via the game's managed
   remove-from-array helper 0x45D1C0 (thiscall: ECX = the dislikes array, one
   stack arg = the preference id, callee-cleaned ret 4). Used by the "Likes are
   full but a Running dislike was cleared" no-change case. */
static void vv4_remove_detail_running_dislike(void) {
    unsigned char *rec = *(unsigned char **)(UINT_PTR)0x728D40u;
    void *dislikes;
    if (rec == NULL) { return; }
    dislikes = rec + 0x1E6C;   /* dislikes array */
    __asm {
        push 38                /* RUNNING preference id */
        mov  ecx, dislikes
        mov  eax, 0x45D1C0
        call eax
    }
}

/* ---- Corrupted skill values (v1.35.70) ----
   The five skills are floats at +0x1C5C..+0x1C6C. The stock writer 0x46AD80
   (the only thing the game uses to change one) keeps them in 0..100: it stores
   current + delta, then an ordered result above the double 100.0 at 0x48A7C0
   is replaced by the float 100.0 at 0x48CF04, and one below 0 by fldz. So a
   NaN, an infinity, a negative value or one above 100 can only come from
   outside the game (Cheat Engine, a damaged save) -- and the writer cannot
   master it (NaN stays NaN). Every skill upgrade therefore repairs such a
   value first, on the villagers it acts on: NaN or +-infinity -> 0, below 0
   -> 0, above 100 -> 100. -0.0 is a valid zero and is never touched.

   The repair is a direct store, NOT the writer: 0x46AD80 also awards the
   skill-mastery trophies (0x412F90 ids 0x1B-0x22) when a value crosses 88,
   and a repair is not progress the villager earned. Full Mastery itself still
   goes through the writer afterwards, exactly as before. */
#define VV4_SKILL_MAX_BITS 0x42C80000u   /* 100.0f, the writer's clamp */
static int vv4_skill_repair_bits(unsigned int bits, unsigned int *fixed) {
    *fixed = bits;
    if ((bits & 0x7FFFFFFFu) >= 0x7F800000u) {
        *fixed = 0;                        /* NaN, +-infinity */
        return 1;
    }
    if ((bits & 0x80000000u) != 0 && bits != 0x80000000u) {
        *fixed = 0;                        /* below 0 (-0.0 is valid) */
        return 1;
    }
    if (bits > VV4_SKILL_MAX_BITS && (bits & 0x80000000u) == 0) {
        *fixed = VV4_SKILL_MAX_BITS;       /* above the game's 100 */
        return 1;
    }
    return 0;
}

/* Count (write = 0) or repair (write = 1) one villager's corrupted skills. */
static int vv4_repair_skills(unsigned char *rec, int write) {
    int s, count = 0;
    for (s = 0; s < 5; ++s) {
        unsigned int *slot = (unsigned int *)(rec + 0x1C5C + 4 * s);
        unsigned int fixed;
        if (vv4_skill_repair_bits(*slot, &fixed)) {
            ++count;
            if (write) {
                *slot = fixed;
            }
        }
    }
    return count;
}

/* Is every skill exactly 100.0 once repaired? */
static int vv4_skills_full_after_repair(const unsigned char *rec) {
    int s;
    for (s = 0; s < 5; ++s) {
        unsigned int fixed;
        vv4_skill_repair_bits(*(const unsigned int *)(rec + 0x1C5C + 4 * s), &fixed);
        if (fixed != VV4_SKILL_MAX_BITS) {
            return 0;
        }
    }
    return 1;
}

/* "\r\n\r\nReset N corrupted skill value(s)." when N > 0; appended to every
   skill upgrade's result. */
static char *vv4_reset_line(char *p, int repaired) {
    if (repaired > 0) {
        p += wsprintfA(p, "\r\n\r\nReset %d corrupted skill %s.", repaired,
                       repaired == 1 ? "value" : "values");
    }
    return p;
}

/* Whether the tech pool (0x4D6F88) holds `price`, the payload's own test.
   A corrupted skill is reset only by a purchase that goes through: after the
   player confirms AND this passes; a purchase refused with "Not enough tech
   points." changes nothing at all (review of #585: the first v1.35.70 build
   reset them before the refusal). */
static int vv4_can_afford(int price) {
    return *(volatile unsigned int *)(UINT_PTR)0x4D6F88u >= (unsigned int)price;
}

/* Values repaired after the player confirmed a Full Mastery purchase whose
   result the PAYLOAD shows ("Purchased.", "Not enough tech points.", ...)
   through ShowOriginsUpgradeMessage, or the village-wide result through
   ShowOriginsVillageWideResult. Whichever shows next appends the Reset line
   and consumes it; each menu opening clears it. */
static int g_reset_note;

/* A Details villager the payload will serve (it refuses health <= 0 and the
   +0x1CC7 ghost flag before any charge, so those are never repaired). */
static int vv4_detail_living(const unsigned char *rec) {
    return rec != NULL && *(const int *)(rec + 0x1C40) > 0 && rec[0x1CC7] == 0;
}

/* Change Appearance for All (row 13 of the village-wide tech menu) is fully
   self-contained -- it runs its own dialog, charge and apply -- so the menu
   invokes it directly rather than returning a row for the payload to dispatch.
   Defined further down; forward-declared here. */
static int __stdcall ShowVv4AppearanceForAll(void);
#define ID_FORALL_ROW 16

/* The three skill-preference rows (13 Clear All Skill Preferences, 14/15
   Check Highest Skill with/without Parenting) sit right after the two Equal
   Division of Labor rows. Each is confirmed by the menu's standard prompt and
   then bought entirely here (afford check, apply, charge, result) -- the
   payload never sees these rows, so its fixed 1,000,000 charge cannot apply
   and the price goes through vvfp_story_price (0 under Story / Cheat
   Upgrades). Defined further down; forward-declared here. */
#define ID_CLEAR_PREFS_ROW     13
#define ID_HIGHEST_P_ROW       14
#define ID_HIGHEST_NP_ROW      15
static int vv4_skill_pref_purchase(int row);

/* A pending Island Event or Barrel of Babies must not be sold again: both
   are queued by writing a value that may already be there -- the countdown
   zeroed, the barrel flag set -- so the second purchase changes nothing
   while still charging full price. That is the reported bug.

   The executable sets these bits while it builds the menu's state word, and
   the row is then drawn as a disabled "Unavailable" button. Refusing the
   click outright, rather than after it, is what makes this free: a refusal
   message would need a string, and these executables' string blocks are
   full.

   Dedicated bits, deliberately above every row bit (0-13), every (8 + row)
   unavailable bit (8-21) and every STATE_* flag (16-22). Reusing the
   (8 + row) scheme is not safe for these two rows: in a 14-row tech menu
   bit 9 means both "row 9 satisfied" and "row 1 unavailable". */
enum {
    STATE_ISLAND_PENDING = 0x800000,
    STATE_BARREL_PENDING = 0x1000000,
    /* Set when the barrel cannot be delivered because the village has no room
       for the children, as distinct from one already being queued.

       These shared a bit until Codex caught it on #254: the payload set
       STATE_BARREL_PENDING for BOTH causes, so a player whose village was full
       was told a barrel had already been bought -- a plainly false statement
       about their own save. VV4 was worse still, setting the barrel bit while
       only an Island Event was pending. */
    STATE_BARREL_NO_ROOM = 0x2000000
};

enum {
    PENDING_ROW_ISLAND = 1,   /* Island Event */
    PENDING_ROW_BARREL = 2    /* Barrel of Babies */
};

/* Is this tech-menu row blocked by an identical purchase already pending?
   Villager-menu rows are never affected. */
/* Why a Tech-menu row is blocked, or BLOCK_NONE.

   The two causes are kept distinct rather than collapsed into a boolean,
   because they ask completely different things of the player: a queued event
   clears itself in a few seconds, while a full village needs them to act. The
   row used to be drawn as a disabled button reading "Unavailable", which
   conveyed neither -- and a disabled button also swallows the click, so there
   was nowhere to put an explanation even if one existed. */
enum {
    BLOCK_NONE = 0,
    BLOCK_ALREADY_PENDING = 1,
    BLOCK_NO_VILLAGER_SLOTS = 2
};

#define ROW_STATE_MAX 20
static int block_reasons[ROW_STATE_MAX];

static const char *block_reason_text(int reason, int row) {
    if (reason == BLOCK_NO_VILLAGER_SLOTS) {
        return "There is not enough room in the village for the three children "
               "a barrel brings.\n\nThree villager slots have to be free. A "
               "villager who has died still occupies a slot until they are "
               "buried, and a pregnancy holds one too, so burying any remains "
               "may be enough to free the space.";
    }
    if (row == PENDING_ROW_ISLAND) {
        return "An island event is already queued and on its way."
               "\n\nIt arrives shortly. Buying one now would charge you again "
               "without producing a second event, so close this screen and "
               "wait for it to arrive.";
    }
    return "A barrel of babies has already been bought and is on its way."
           "\n\nIt arrives a few seconds after this screen closes. Buying it "
           "again would charge you a second time for the same barrel, so "
           "close this screen and wait for it to arrive.";
}

static int row_block_reason(int villager_menu, int row, long state) {
    if (villager_menu) {
        return BLOCK_NONE;
    }
    /* The executable's bit reads the purchase's token and stamp, or -- with
       no token -- the timer "due within five seconds".  The keeper says "on
       its way" until the game's trigger has delivered a bought event,
       however long the paused Tech screen keeps it due (island_timer_keep.h
       itk_on_its_way), so a second one is never sold for one delivery.  A
       Barrel bought on its own writes the same timer (0) and is the
       keeper's too; it is not an island event, and the row stays as the
       executable leaves it then (vv4_island_on_its_way). */
    if (row == PENDING_ROW_ISLAND && ((state & STATE_ISLAND_PENDING) != 0 || vv4_island_on_its_way())) {
        return BLOCK_ALREADY_PENDING;
    }
    if (row != PENDING_ROW_BARREL) {
        return BLOCK_NONE;
    }
    if ((state & STATE_BARREL_NO_ROOM) != 0) {
        return BLOCK_NO_VILLAGER_SLOTS;
    }
    if ((state & STATE_BARREL_PENDING) != 0) {
        return BLOCK_ALREADY_PENDING;
    }
    return BLOCK_NONE;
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
#define BARREL_ROW 2
#define BARREL_CAPACITY_NOTE \
    "\r\n\r\nNote: unburied villagers still take up room in the village, " \
    "so lying skeletons can reduce how many babies arrive. Bury them first " \
    "for the full three."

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
        g_villager_menu = villager_menu;
        g_villager_mask = (int)lparam;
        int village_wide_buy = (lparam & STATE_VILLAGE_WIDE_BUY) != 0;
        /* Village-wide tech menu carries 17 rows: the 6 base upgrades, the 3
           village-wide grants (rows 6-8), Complete/Reset All Collections
           (rows 9-10), the two Equal Division of Labor rows (11-12), Clear
           All Skill Preferences (13), the two Check Highest Skill rows
           (14-15), and Change Appearance for All (row 16). */
        int row_count = villager_menu
            ? 5
            : ((lparam & STATE_RUNNING_ONLY) != 0
                ? 7
                : ((lparam & STATE_VILLAGE_WIDE) != 0 ? 17 : 6));
        int row;
        int blocked;
        for (row = 0; row < ROW_STATE_MAX; ++row) {
            block_reasons[row] = BLOCK_NONE;
        }
        for (row = 0; row < 17; ++row) {
            ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_HIDE);
        }
        for (row = 0; row < row_count; ++row) {
            blocked = row_block_reason(villager_menu, row, (long)lparam);
            if (blocked != BLOCK_NONE) {
                /* Enabled on purpose: the WM_COMMAND handler intercepts the
                   click, explains, and neither closes the dialog nor charges. */
                block_reasons[row] = blocked;
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Why not?");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
                continue;
            }
            if (!villager_menu
                && (row == ID_FORALL_ROW || row == ID_CLEAR_PREFS_ROW
                    || row == ID_HIGHEST_P_ROW || row == ID_HIGHEST_NP_ROW)) {
                /* Change Appearance for All and the three skill-preference
                   rows: always purchasable in the tech menu; no availability
                   bit and no checkmark (their row numbers reach the STATE_*
                   bits, so the bit tests below must never see them). Each is
                   bought inside this companion, so it never shows
                   Remove/Unavailable. */
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Buy");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
                continue;
            }
            if (villager_menu) {
                /* Every villager row stays a clickable "Buy". A row that would
                   change nothing is not greyed out; it opens and reports the
                   OFFICIAL no-change line (see WM_COMMAND) so the specified
                   wording actually reaches the player, and nothing is charged.
                   The check-mark still flags an already-satisfied row. */
                if ((lparam & (1 << row)) != 0
                    || (lparam & (1 << (8 + row))) != 0) {
                    /* Only the two Doublers may ever show a green check, and only
                   while they are owned in the current save. Every other row --
                   including the Details menu's already-satisfied rows, whose
                   state bits 0-3 the callers deliberately set -- keeps its
                   badge hidden and conveys state through the button instead. */
                    if (!villager_menu && (row == 3 || row == 4)) {
                        ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_SHOW);
                    }
                }
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Buy");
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
                if (village_wide_buy && row >= 6) {
                    SetDlgItemTextA(window, ID_BUY_FIRST + row, "Buy");
                    EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
                } else {
                    SetDlgItemTextA(window, ID_BUY_FIRST + row, "Remove");
                }
            } else if ((8 + row) >= row_count && (8 + row) < 16
                       && (lparam & (1 << (8 + row))) != 0) {
                /* The (8+row) unavailable bit must stay below the STATE_* flags
                   at bits 16-19, or rows 8-10 would read a state flag (e.g.
                   STATE_VILLAGE_WIDE at bit 17) as an "Unavailable" marker. */
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Unavailable");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), FALSE);
            }
        }
        /* Story / Cheat Upgrades: every price reads 0, and the Tech menu
           gains Pick Island Event. */
        vvfp_story_relabel(4, window);
        if (!villager_menu) {
            vvfp_story_add_pick_button(4, window);
            /* Revive Buried/Disappeared Villagers: last, its place found among every story button. */
            vvfp_story_add_revive_button(4, window);
        }
        vv4_surface_dialog(window);
        return TRUE;
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        if (command == VVFP_STORY_REVIVE_ID) {
            /* Revive Buried/Disappeared Villagers: not an island event, no lock. */
            if (vvfp_story_revive_clicked(4, window)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command == VVFP_STORY_PICK_ID || command == VVFP_STORY_CUSTOM_ID
            || command == VVFP_STORY_TIME_SKIP_ID) {
            /* Pick Island Event and Custom Island Event share the Island
               Event row's lock (Choose Time Skip Amount ignores it). */
            if (vvfp_story_pick_clicked(
                    4, window, (int)command,
                    block_reasons[PENDING_ROW_ISLAND] != BLOCK_NONE
                        ? block_reason_text(block_reasons[PENDING_ROW_ISLAND], PENDING_ROW_ISLAND)
                        : NULL)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command >= ID_BUY_FIRST && command <= ID_BUY_LAST) {
            int row = (int)(command - ID_BUY_FIRST);
            char label[16];
            if (row >= 0 && row < ROW_STATE_MAX
                && block_reasons[row] != BLOCK_NONE) {
                /* Explain and stay open, before any label read or dispatch:
                   falling through would run the purchase path and charge. */
                MessageBoxA(window,
                            block_reason_text(block_reasons[row], row),
                            "Not right now",
                            MB_OK | MB_ICONINFORMATION);
                return TRUE;
            }
            if (!g_villager_menu && row == ID_FORALL_ROW) {
                /* Change Appearance for All owns its own confirm/charge/apply
                   dialog, so run it directly and close the menu -- the payload
                   dispatch is bypassed (return -1 = no row bought here). */
                ShowVv4AppearanceForAll();
                EndDialog(window, -1);
                return TRUE;
            }
            label[0] = '\0';
            GetDlgItemTextA(window, command, label, (int)sizeof(label));
            /* A villager row that would change nothing reports the OFFICIAL
               no-change line and charges nothing, using the state bits the
               payload computed for this villager at open time. Running has two
               distinct cases: already-likes (checked first) vs. no free slot. */
            unsigned char *repair_rec = NULL;
            if (g_villager_menu) {
                const char *nochange = NULL;
                unsigned char *detail_rec =
                    *(unsigned char **)(UINT_PTR)0x728D40u;
                if (row == 1 && vv4_detail_living(detail_rec)
                    && vv4_repair_skills(detail_rec, 0) > 0) {
                    /* Corrupted skills (see vv4_skill_repair_bits). When the
                       repair alone leaves every skill at 100 there is nothing
                       to buy: repair now, free, and say so. Otherwise repair
                       after the confirm below, before the payload masters. */
                    if (vv4_skills_full_after_repair(detail_rec)) {
                        char msg[256];
                        char *p = msg + wsprintfA(msg,
                            "This villager is already fully mastered. "
                            "No tech points have been deducted.");
                        vv4_log_free_begin();          /* the reset is a change: logged */
                        vv4_reset_line(p, vv4_repair_skills(detail_rec, 1));
                        vv4_log_free_end(1, 1);
                        g_villager_mask |= (1 << 1);
                        MessageBoxA(window, msg, "Villager Upgrades",
                                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
                        return TRUE; /* Stay in the menu; nothing was purchased. */
                    }
                    repair_rec = detail_rec;
                }
                if (row == 0 && (g_villager_mask & (1 << 0)) != 0) {
                    nochange = "This villager is already full of youth. "
                               "No tech points have been deducted.";
                } else if (row == 1 && (g_villager_mask & (1 << 1)) != 0) {
                    nochange = "This villager is already fully mastered. "
                               "No tech points have been deducted.";
                } else if (row == 2 && (g_villager_mask & (1 << 2)) != 0) {
                    nochange = "This villager already likes Running. "
                               "No tech points have been deducted.";
                } else if (row == 2 && (g_villager_mask & (1 << (8 + 2))) != 0) {
                    if ((g_villager_mask & 0x2000) != 0) {
                        /* Likes are full but there is a Running dislike: clear
                           it (free) and report, matching Grant Running to All. */
                        vv4_log_free_begin();
                        vv4_remove_detail_running_dislike();
                        vv4_log_free_end(1, 2);
                        nochange = "This villager's Likes are full, so Running "
                                   "could not be added, but its Running dislike "
                                   "was removed. No tech points have been "
                                   "deducted.";
                    } else {
                        nochange = "This villager already has full Likes slots. "
                                   "Running can not be added.";
                    }
                } else if (row == 3 && (g_villager_mask & (1 << 3)) != 0) {
                    nochange = "No changes were needed. "
                               "No tech points have been deducted.";
                }
                if (nochange != NULL) {
                    MessageBoxA(window, nochange, "Villager Upgrades",
                                MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
                    return TRUE; /* Stay in the menu; nothing was purchased. */
                }
            }
            /* Only the "Buy" action is confirmed here; the doubler "Remove"
               toggle is reversible and not a purchase. The village-wide rows
               (tech 6/7/8) run their own OFFICIAL confirm from the payload
               after a dry run, so pass straight through for them -- but the
               Collections rows (9/10) take the standard confirm here. */
            vv4_log_row = -1;   /* this click's own confirmation is the only one awaiting a result */
            if (lstrcmpA(label, "Buy") == 0
                && !(!g_villager_menu && row >= 6 && row <= 8)) {
                const char *name = vv4_row_name(g_villager_menu, row);
                const char *cost = vv4_row_cost(g_villager_menu, row);
                char msg[1100];
                wsprintfA(msg,
                    vvfp_tr("vvfp.origins/vv4_origins_icons.upgrade_dialog.s12",
                            "Do you want to buy %s for %s tech points?\r\nPress OK to confirm, or Cancel.%s", 400), name, cost,
                    (!g_villager_menu && row == BARREL_ROW)
                        ? vvfp_tr("vvfp.origins/vv4_origins_icons.BARREL_CAPACITY_NOTE", BARREL_CAPACITY_NOTE, 500) : "");
                if (MessageBoxA(window, msg,
                        g_villager_menu ? "Villager Upgrades" : "Origins Upgrades",
                        MB_OKCANCEL | MB_ICONQUESTION | VV_MB_FRONT) != IDOK) {
                    vv4_log_row = -1;   /* canceled: nothing awaits a result */
                    return TRUE; /* Cancel: stay in the menu. */
                }
                /* Before any write for this row (the corrupted-skill repair
                   below, the payload's): the villagers as they are, and the
                   tech points and doubler for the village's rows. */
                vv4_log_confirmed(g_villager_menu, row);
            }
            if (repair_rec != NULL && vv4_can_afford(vvfp_story_price(4, 100000))) {
                /* Confirmed and affordable: repair, then the payload masters
                   through the native writer and its result carries the Reset
                   line.  A purchase the payload will refuse for want of tech
                   points changes nothing (vv4_can_afford). */
                g_reset_note = vv4_repair_skills(repair_rec, 1);
            }
            if (!g_villager_menu
                && (row == ID_CLEAR_PREFS_ROW || row == ID_HIGHEST_P_ROW
                    || row == ID_HIGHEST_NP_ROW)) {
                /* Confirmed above with the standard prompt; bought here, so
                   the payload dispatch is bypassed (return -1). */
                vv4_skill_pref_purchase(row);
                EndDialog(window, -1);
                return TRUE;
            }
            g_last_row = row;
            g_last_villager = g_villager_menu;
            EndDialog(window, (INT_PTR)row);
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
    int resource = villager_menu ? IDD_ORIGINS_VILLAGER : IDD_ORIGINS_TECH;
    g_reset_note = 0;       /* never carried into another purchase */
    vvfp_story_bridge(4);   /* before any price is shown or charged */
    vvfp_cause_bridge(4);  /* cause of death companion: once, fail-open */
    if (villager_menu) {
        dialog_state |= STATE_VILLAGER;
    }
    vv4_prep_fullscreen();
    return (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(resource),
        GetForegroundWindow(),
        upgrade_dialog,
        dialog_state
    );
}

static void appearance_revert(void) {
    *(int *)(appearance_state.villager + VV_HEAD_OFFSET) = appearance_state.original_head;
    *(int *)(appearance_state.villager + VV_CLOTHING_OFFSET) = appearance_state.original_body;
    vv_set_mask(appearance_state.villager, appearance_state.original_mask);
}

/* Writes each tentative value straight into the live villager record so
   the stock renderer (which already reads these exact fields every
   frame, the same field the F6 clothing-cycle cheat uses for body) shows
   the change immediately behind this dialog -- no separate preview
   rendering is built or needed here. Reverted on Cancel/close; kept on
   OK. The tech-point balance check and charge are the caller's job (the
   exact same charge code every other Villager Upgrades row already
   uses) -- this dialog never touches tech points, only the head/body
   fields, and returns 1 only when the player actually confirmed with
   OK. */
/* THE HEAD LOOK (native/shared/head_look.h): Auto, Young or Old, kept by "VVFP Head Look.dll" for the
   villager, never in the record.  Offered (dialog 208) when that DLL is in the game; kept on OK with the head, body
   and mask, and charged like any change -- a look chosen alone too. */
#define IDD_ORIGINS_APPEARANCE_LOOK 208
#define ID_LOOK_AUTO  2030
#define ID_LOOK_OLD   2032
static vvfp_head_look_api appearance_look_api;
static int appearance_look_offered;
static int appearance_look;          /* 0 Auto, 1 Young, 2 Old */
static int appearance_look_was;

/* Keep the chosen look when it changed; 1 when kept (or nothing to keep).  A failure is told. */
static int appearance_keep_look(HWND window) {
    if (!appearance_look_offered || appearance_look == appearance_look_was) {
        return 1;
    }
    if (appearance_look_api.set(4, appearance_state.villager, appearance_look)) {
        return 1;
    }
    MessageBoxA(window, "The head look could not be kept: the patcher's file for this save could not be "
                "written. Nothing was changed.", "Villager Upgrades", MB_OK | MB_ICONWARNING | VV_MB_FRONT);
    return 0;
}

/* Undo changes, Reset to original and the randoms (native/shared/appearance_extras.h): the window's dice. */
static unsigned int appearance_rng;
/* "Change sex..." (native/shared/sex_change_ui.h) was made while the window is open: done at once, so an OK
   with nothing else changed is no change to report or charge. */
static int appearance_sex_changed;
/* Gender presentation (native/shared/gender_presentation.h): the other sex's look, kept on OK, free. */
static vvfp_gp_window appearance_gp;
static int appearance_hair_head(int colour);

/* Every control as the record and the chosen look say: the window's start, and after Undo changes, Reset
   to original or a random. */
static void appearance_show(HWND window) {
    appearance_state.is_old = vvfp_head_look_old(
        appearance_look, *(int *)(appearance_state.villager + VV_DISPLAY_AGE_OFFSET));
    appearance_state.sex = vvfp_gp_window_sex(&appearance_gp, 4, appearance_state.villager);
    vvfp_gp_window_show(window, &appearance_gp, 4, appearance_state.villager);
    vvfp_skin_window_show(window, &appearance_skin, 4, appearance_state.villager);
    SetDlgItemTextA(window, ID_MASK_LABEL, g_mask_names[vv_get_mask(appearance_state.villager)]);
    if (appearance_look_offered) {
        CheckRadioButton(window, ID_LOOK_AUTO, ID_LOOK_OLD, ID_LOOK_AUTO + appearance_look);
    }
    InvalidateRect(GetDlgItem(window, ID_HEAD_PIC), NULL, TRUE);
    InvalidateRect(GetDlgItem(window, ID_BODY_PIC), NULL, TRUE);
    InvalidateRect(GetDlgItem(window, ID_MASK_PIC), NULL, TRUE);
}

/* The window's extra buttons, written to the live record like the arrows; 1 when `command` was one. */
static int appearance_extra(HWND window, unsigned int command) {
    int *head = (int *)(appearance_state.villager + VV_HEAD_OFFSET);
    int *body = (int *)(appearance_state.villager + VV_CLOTHING_OFFSET);
    if (command == VVFP_AX_UNDO) {
        appearance_revert();
        appearance_look = appearance_look_was;
        appearance_gp.on = appearance_gp.was;
        vvfp_skin_window_undo(&appearance_skin);
    } else if (command == VVFP_AX_PRESENTATION) {
        if (!vvfp_gp_window_toggle(window, &appearance_gp, 4, appearance_state.villager)) {
            return 1;
        }
    } else if (command == VVFP_AX_RESET) {
        int h, b, m;
        if (!vvfp_original_look(4, appearance_state.villager, &h, &b, &m) || h < 0 || h >= VV_HEAD_COUNT
            || b < 0 || b >= VV_BODY_COUNT || m < 0 || m >= VV_MASK_COUNT) {
            MessageBoxA(window, VVFP_ORIGINAL_LOOK_UNKNOWN ". Nothing was changed.", "Villager Upgrades",
                        MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
            return 1;
        }
        *head = h;
        *body = b;
        vv_set_mask(appearance_state.villager, m);
        if (appearance_look_offered) {
            appearance_look = VVFP_HEAD_LOOK_AUTO;
        }
        (void)vvfp_skin_window_reset(window, &appearance_skin, 4, appearance_state.villager);   /* the birth tone */
    } else if (command == VVFP_AX_RANDOM_HEAD) {
        *head = vvfp_ax_pick_other(&appearance_rng, appearance_state.head_count, *head);
    } else if (command >= VVFP_AX_HAIR_FIRST && command <= VVFP_AX_HAIR_LAST) {
        *head = appearance_hair_head((int)(command - VVFP_AX_HAIR_FIRST));
    } else if (command == VVFP_AX_RANDOM_BODY) {
        *body = vvfp_ax_pick_other(&appearance_rng, appearance_state.body_count, *body);
    } else if (command == VVFP_AX_RANDOM_MASK) {
        vv_set_mask(appearance_state.villager,
                    vvfp_ax_pick_other(&appearance_rng, VV_MASK_COUNT, vv_get_mask(appearance_state.villager)));
    } else if (command == VVFP_AX_RANDOM_LOOK && appearance_look_offered) {
        appearance_look = vvfp_ax_random_look(&appearance_rng, appearance_look);
    } else if (command == VVFP_AX_CHANGE_SEX) {
        /* Made at once on Yes (the field, the save's log, every companion told); the preview then draws
           the other sex's sheets with the same rows.  Undo changes and Cancel leave it. */
        if (!vvfp_ax_change_sex(window, 4, appearance_state.villager, -1)) {   /* the index matters to A New Home only */
            return 1;
        }
        appearance_sex_changed = 1;           /* appearance_show draws the new sex (or its other look) */
    } else {
        return 0;
    }
    appearance_show(window);
    return 1;
}

static INT_PTR CALLBACK appearance_dialog(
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
        vvfp_story_relabel(4, window);   /* "OK deducts 0 tech points" */
        /* appearance_state was already populated by ShowOriginsAppearancePicker
           before this dialog was created; the owner-drawn previews read the
           live head/body/mask fields directly. Show the current mask name. */
        appearance_show(window);
        vv4_surface_dialog(window);
        return TRUE;
    } else if (message == WM_DRAWITEM) {
        const DRAWITEMSTRUCT *dis = (const DRAWITEMSTRUCT *)lparam;
        if (dis->CtlID == ID_HEAD_PIC || dis->CtlID == ID_BODY_PIC) {
            appearance_preview_tone = vvfp_skin_window_drawn(&appearance_skin);
            appearance_draw_cell(dis->hDC, dis->rcItem, dis->CtlID == ID_HEAD_PIC,
                *(int *)(appearance_state.villager
                         + (dis->CtlID == ID_HEAD_PIC ? VV_HEAD_OFFSET : VV_CLOTHING_OFFSET)), 1);
            appearance_preview_tone = 0;
            return TRUE;
        }
        if (dis->CtlID == ID_MASK_PIC) {
            /* Preview = the isolated mask, front-facing (VV5 parity); (None)
               shows a blank cell. */
            appearance_draw_mask_cell(dis->hDC, dis->rcItem,
                                      vv_get_mask(appearance_state.villager));
            return TRUE;
        }
        return FALSE;
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        int head_count = appearance_state.head_count;
        int body_count = appearance_state.body_count;
        int *head = (int *)(appearance_state.villager + VV_HEAD_OFFSET);
        int *body = (int *)(appearance_state.villager + VV_CLOTHING_OFFSET);
        if (appearance_look_offered && command >= ID_LOOK_AUTO && command <= ID_LOOK_OLD) {
            /* The preview shows the head the village will draw with the chosen look. */
            appearance_look = (int)(command - ID_LOOK_AUTO);
            appearance_state.is_old = vvfp_head_look_old(
                appearance_look, *(int *)(appearance_state.villager + VV_DISPLAY_AGE_OFFSET));
            InvalidateRect(GetDlgItem(window, ID_HEAD_PIC), NULL, TRUE);
            return TRUE;
        }
        if (command == VVFP_AX_SKIN_LIST || command == VVFP_AX_SKIN_RESET) {
            if (vvfp_skin_window_command(window, &appearance_skin, 4, appearance_state.villager, command,
                                         HIWORD(wparam))) {
                InvalidateRect(GetDlgItem(window, ID_HEAD_PIC), NULL, TRUE);
                InvalidateRect(GetDlgItem(window, ID_BODY_PIC), NULL, TRUE);
            }
            return TRUE;
        }
        if (appearance_extra(window, command)) {
            return TRUE;
        }
        if (command == ID_MASK_PREV || command == ID_MASK_NEXT) {
            int delta = (command == ID_MASK_NEXT) ? 1 : (VV_MASK_COUNT - 1);
            int m = (vv_get_mask(appearance_state.villager) + delta) % VV_MASK_COUNT;
            vv_set_mask(appearance_state.villager, m);
            SetDlgItemTextA(window, ID_MASK_LABEL, g_mask_names[m]);
            InvalidateRect(GetDlgItem(window, ID_MASK_PIC), NULL, TRUE);
            return TRUE;
        }
        if (command == ID_HEAD_PREV) {
            *head = (*head + head_count - 1) % head_count;
            InvalidateRect(GetDlgItem(window, ID_HEAD_PIC), NULL, TRUE);
            return TRUE;
        }
        if (command == ID_HEAD_NEXT) {
            *head = (*head + 1) % head_count;
            InvalidateRect(GetDlgItem(window, ID_HEAD_PIC), NULL, TRUE);
            return TRUE;
        }
        if (command == ID_BODY_PREV) {
            *body = (*body + body_count - 1) % body_count;
            InvalidateRect(GetDlgItem(window, ID_BODY_PIC), NULL, TRUE);
            return TRUE;
        }
        if (command == ID_BODY_NEXT) {
            *body = (*body + 1) % body_count;
            InvalidateRect(GetDlgItem(window, ID_BODY_PIC), NULL, TRUE);
            return TRUE;
        }
        if (command == IDOK) {
            int head_changed = (*head != appearance_state.original_head);
            int body_changed = (*body != appearance_state.original_body);
            int mask_changed = (vv_get_mask(appearance_state.villager)
                                != appearance_state.original_mask);
            int gp_changed = vvfp_gp_window_changed(&appearance_gp) || vvfp_skin_window_changed(&appearance_skin);
            if (!head_changed && !body_changed && !mask_changed
                && appearance_look_offered && appearance_look != appearance_look_was) {
                /* The look alone: kept, and charged like any change -- 1, so the exe charges 5,000. */
                (void)vvfp_gp_window_keep(window, &appearance_gp, 4, appearance_state.villager);
                (void)vvfp_skin_window_keep(window, &appearance_skin, 4, appearance_state.villager);
                EndDialog(window, appearance_keep_look(window) ? 1 : 0);
                return TRUE;
            }
            if (!head_changed && !body_changed && !mask_changed && (appearance_sex_changed || gp_changed)) {
                /* Only the sex (made at once) or the gender presentation: free, nothing more to keep or charge. */
                (void)vvfp_gp_window_keep(window, &appearance_gp, 4, appearance_state.villager);
                (void)vvfp_skin_window_keep(window, &appearance_skin, 4, appearance_state.villager);
                EndDialog(window, 0);
                return TRUE;
            }
            if (!head_changed && !body_changed && !mask_changed) {
                /* OK with nothing changed: no write, no charge (return 0). */
                MessageBoxA(window,
                    "The appearance is unchanged. No tech points have been "
                    "deducted.",
                    "Villager Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
                EndDialog(window, 0);
                return TRUE;
            }
            if (head_changed) {
                /* The head field is hereditary; warn before committing it.
                   Cancel backs out with no write and no charge. */
                if (MessageBoxA(window,
                        "Warning: This will change the villager's head genetics.",
                        "Villager Upgrades",
                        MB_OKCANCEL | MB_ICONWARNING | VV_MB_FRONT) != IDOK) {
                    appearance_revert();
                    EndDialog(window, 0);
                    return TRUE;
                }
            }
            /* Something changed and was confirmed: keep it; caller charges 5,000.
               Persist the mask side-table so the choice survives save/reload. */
            if (!appearance_keep_look(window)) {
                appearance_revert();
                EndDialog(window, 0);
                return TRUE;
            }
            vv_write_mask_sidecar();
            (void)vvfp_gp_window_keep(window, &appearance_gp, 4, appearance_state.villager);
            (void)vvfp_skin_window_keep(window, &appearance_skin, 4, appearance_state.villager);
            EndDialog(window, 1);
            return TRUE;
        }
        if (command == IDCANCEL) {
            appearance_revert();
            EndDialog(window, 0);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        appearance_revert();
        EndDialog(window, 0);
        return TRUE;
    }
    return FALSE;
}

/* --- Change Appearance for All (Tech-screen 450,000-point upgrade) ----------
   Dialog 214: per-sex Body/Head/Mask cyclers (value -1 == "No change") plus ONE
   mutually-exclusive whole-village mask mode. Reuses the per-villager picker's
   draw helpers. Applies en-masse over the villager array (head/body -> record,
   mask -> the DLL side-table), charges 450k, and sidecar-saves. No new exe
   caves; dispatched by a one-call tech-menu row. */
enum {                                   /* whole-village mask mode = radio - 3200 */
    FA_MODE_OFF = 0, FA_MODE_VV5, FA_MODE_RANDOM, FA_MODE_RANDOM5, FA_MODE_EQUAL,
    FA_MODE_NONE, FA_MODE_BLUE, FA_MODE_ORANGE, FA_MODE_RED,
    FA_MODE_PURPLE, FA_MODE_CHIEF
};
#define FA_RADIO_FIRST 3200
#define FA_RADIO_LAST  3210
/* Village-wide HEAD mode = radio - 3220 (Off / Random-by-gender / 5 hair buckets). */
enum {
    FA_HEAD_OFF = 0, FA_HEAD_RANDOM, FA_HEAD_BLACK, FA_HEAD_BROWN, FA_HEAD_RED,
    FA_HEAD_BLONDE, FA_HEAD_OTHER
};
#define FA_HEAD_RADIO_FIRST 3220
#define FA_HEAD_RADIO_LAST  3226
/* Village-wide BODY mode = radio - 3240 (Off / Random-by-gender). */
enum { FA_BODY_OFF = 0, FA_BODY_RANDOM };
#define FA_BODY_RADIO_FIRST 3240
#define FA_BODY_RADIO_LAST  3241
#define FA_NOCHANGE (-1)
static struct {
    int male_head, male_body, male_mask;       /* -1 = No change */
    int female_head, female_body, female_mask; /* -1 = No change */
    int tribe_mode;                            /* FA_MODE_* (mask) */
    int head_mode;                             /* FA_HEAD_* (village-wide head) */
    int body_mode;                             /* FA_BODY_* (village-wide body) */
} forall_state;

/* Per-sex head-row -> hair-colour buckets (order: Black, Brown, Red/Ginger,
   Blonde, Other). AUTO-DERIVED from the head-atlas hair band (VV2's method:
   front-frame hair-band median RGB, high-chroma gate for Red so auburn falls to
   Brown). REVIEW PENDING -- adjust an index if a head is miscategorised, esp.
   (a) auburn heads over-labelled Red, and (b) hat/flower-topped heads whose top
   band samples the accessory colour (those legitimately land in Other when the
   hair is accessory-hidden). VV4: 30 heads (0..29) per sex. */
static const unsigned char fa_m_black[]  = {0,1,2,4,7,8};
static const unsigned char fa_m_brown[]  = {3,6,9,10,11,12,13,15};
static const unsigned char fa_m_red[]    = {14,16,20,21,22};
static const unsigned char fa_m_blonde[] = {18,23,24,25,26,27,29};
static const unsigned char fa_m_other[]  = {5,17,19,28};
static const unsigned char fa_f_black[]  = {0,1,2,4,5,6,7,8};
static const unsigned char fa_f_brown[]  = {9,10,11,12,14,15,17,20};
static const unsigned char fa_f_red[]    = {22,24};
static const unsigned char fa_f_blonde[] = {3,23,26,27,28,29};
static const unsigned char fa_f_other[]  = {13,16,18,19,21,25};
struct fa_bucket { const unsigned char *rows; int n; };
/* [female][bucket 0..4] */
static const struct fa_bucket fa_buckets[2][5] = {
    { {fa_m_black,  (int)(sizeof fa_m_black)},  {fa_m_brown,  (int)(sizeof fa_m_brown)},
      {fa_m_red,    (int)(sizeof fa_m_red)},    {fa_m_blonde, (int)(sizeof fa_m_blonde)},
      {fa_m_other,  (int)(sizeof fa_m_other)} },
    { {fa_f_black,  (int)(sizeof fa_f_black)},  {fa_f_brown,  (int)(sizeof fa_f_brown)},
      {fa_f_red,    (int)(sizeof fa_f_red)},    {fa_f_blonde, (int)(sizeof fa_f_blonde)},
      {fa_f_other,  (int)(sizeof fa_f_other)} },
};

/* Change Appearance's "Head by hair colour" (colour 0 Black .. 4 Other): a head of the villager's sex from
   the colour groups above, another one than now when the group has one. */
static int appearance_hair_head(int colour) {
    const struct fa_bucket *b = &fa_buckets[appearance_state.sex ? 1 : 0][colour];
    return vvfp_ax_pick_from(&appearance_rng, b->rows, b->n,
                             *(const int *)(appearance_state.villager + VV_HEAD_OFFSET));
}

/* The Head look rows ([0] men, [1] women) and Reset to original (native/shared/appearance_extras.h). */
static int fa_look[2];
static int fa_reset;
static vvfp_head_look_api fa_look_api;
static int fa_look_offered;

/* The "Skin tone:" list (native/shared/skin_tone.h).  1: a change of skin tone ALONE is free, like the
   per-villager row (the owner, 2026-11-28: "Skin tones and gender should be free"; 0 would make it cost 450,000).  With anything else that changes,
   the window's full price either way. */
#define SKIN_TONE_FOR_ALL_FREE 1
static vvfp_skin_all fa_skin;

static unsigned int fa_rng;
static unsigned int fa_rand(void) {
    fa_rng ^= fa_rng << 13; fa_rng ^= fa_rng >> 17; fa_rng ^= fa_rng << 5;
    return fa_rng;
}
static void fa_shuffle(int *a, int n) {
    int i, j, t;
    for (i = n - 1; i > 0; i--) {
        j = (int)(fa_rand() % (unsigned int)(i + 1));
        t = a[i]; a[i] = a[j]; a[j] = t;
    }
}
/* Cycle one field through [No change, 0 .. count-1] in either direction. */
static int fa_cycle(int v, int count, int dir) {
    int s = v + 1;                             /* 0 = No change; 1..count = value */
    s = (s + (dir > 0 ? 1 : count)) % (count + 1);
    return s - 1;
}
static unsigned char *fa_record(int idx) {
    return (unsigned char *)(VV_REC_ARRAY_BASE + (unsigned int)idx * VV_REC_STRIDE);
}
static int fa_is_male(const unsigned char *rec) {
    return *(const int *)(rec + VV_SEX_OFFSET) == 0;   /* 0 = male */
}

/* A villager's original look for Reset to original, when known and in this window's ranges. */
static int fa_original(const unsigned char *rec, int *head, int *body, int *mask) {
    return vvfp_original_look(4, rec, head, body, mask) && *head >= 0 && *head < VV_HEAD_COUNT
        && *body >= 0 && *body < VV_BODY_COUNT && *mask >= 0 && *mask < VV_MASK_COUNT;
}

/* How many occupied villagers' originals are known and not. */
static void fa_count_originals(int *known, int *unknown) {
    int idx, h, b, m, slots = vv_slots();
    *known = *unknown = 0;
    for (idx = 0; idx < slots; idx++) {
        const unsigned char *rec = fa_record(idx);
        if (rec[VV_OCCUPIED_OFFSET] == 0) continue;
        if (fa_original(rec, &h, &b, &m)) ++*known; else ++*unknown;
    }
}

/* The Head look rows' (and Reset to original's) looks for every occupied villager, planned first. */
static void fa_plan_looks(vvfp_ax_look_plan *plan) {
    int idx, h, b, m, slots = vv_slots();
    plan->count = 0;
    if (!fa_look_offered) return;
    for (idx = 0; idx < slots; idx++) {
        const unsigned char *rec = fa_record(idx);
        if (rec[VV_OCCUPIED_OFFSET] == 0) continue;
        vvfp_ax_look_plan_add(plan, &fa_look_api, 4, rec, fa_look[fa_is_male(rec) ? 0 : 1],
                              fa_reset && fa_original(rec, &h, &b, &m), &fa_rng);
    }
}

/* The Skin tone list's tones (and Reset to original's birth tones) for every occupied villager, planned first. */
static void fa_plan_skins(vvfp_skin_all *plan) {
    int idx, h, b, m, slots = vv_slots();
    plan->count = 0;
    for (idx = 0; idx < slots; idx++) {
        const unsigned char *rec = fa_record(idx);
        if (rec[VV_OCCUPIED_OFFSET] == 0) continue;
        vvfp_skin_all_plan_reset(plan, 4, rec, &fa_rng, fa_reset && fa_original(rec, &h, &b, &m));
    }
}

/* Pick a head row for the village-wide HEAD mode: FA_HEAD_RANDOM = any row of
   the villager's sex; a bucket mode = a random row of that hair colour. Empty
   buckets fall back to any row so the feature never no-ops silently. */
static int fa_pick_head(int female, int head_mode) {
    if (head_mode == FA_HEAD_RANDOM) {
        return (int)(fa_rand() % (unsigned int)VV_HEAD_COUNT);
    }
    {
        const struct fa_bucket *b = &fa_buckets[female ? 1 : 0][head_mode - FA_HEAD_BLACK];
        if (b->n <= 0) {
            return (int)(fa_rand() % (unsigned int)VV_HEAD_COUNT);
        }
        return b->rows[fa_rand() % (unsigned int)b->n];
    }
}

/* Apply the chosen appearance to every occupied villager and return how many
   distinct records had at least one applicable selected operation that actually
   changes a value.  Dynamic choices are generated into the plan first, so a
   random choice that happens to equal the current value is also a true no-op. */
static int vv4_apply_for_all(void) {
    int active[VV_MAX_VILLAGERS];
    int actsex[VV_MAX_VILLAGERS];              /* 1 = male */
    int current_head[VV_MAX_VILLAGERS];
    int current_body[VV_MAX_VILLAGERS];
    int current_mask[VV_MAX_VILLAGERS];
    unsigned char raw_mask[VV_MAX_VILLAGERS];
    unsigned int raw_mask_fp[VV_MAX_VILLAGERS];
    int plan_head[VV_MAX_VILLAGERS];
    int plan_body[VV_MAX_VILLAGERS];
    int plan_mask[VV_MAX_VILLAGERS];
    int head_selected[VV_MAX_VILLAGERS];
    int body_selected[VV_MAX_VILLAGERS];
    int mask_selected[VV_MAX_VILLAGERS];
    int nact = 0;
    int affected = 0;
    int mask_changed = 0;
    int i, idx, mode;
    int slots = vv_slots();

    fa_rng = GetTickCount() | 1u;
    for (idx = 0; idx < slots; idx++) {
        unsigned char *rec = fa_record(idx);
        int male, known, oh, ob, om;
        if (rec[VV_OCCUPIED_OFFSET] == 0) {
            continue;                          /* empty/dead slot */
        }
        male = fa_is_male(rec);
        active[nact] = idx;
        actsex[nact] = male;
        current_head[nact] = *(int *)(rec + VV_HEAD_OFFSET);
        current_body[nact] = *(int *)(rec + VV_CLOTHING_OFFSET);
        current_mask[nact] = vv_peek_mask(rec); /* fingerprint-checked lookup */
        raw_mask[nact] = g_mask_by_index[idx];
        raw_mask_fp[nact] = g_mask_fp[idx];
        plan_head[nact] = current_head[nact];
        plan_body[nact] = current_body[nact];
        plan_mask[nact] = current_mask[nact];
        if (male) {
            head_selected[nact] = forall_state.head_mode != FA_HEAD_OFF ||
                forall_state.male_head != FA_NOCHANGE;
            body_selected[nact] = forall_state.body_mode != FA_BODY_OFF ||
                forall_state.male_body != FA_NOCHANGE;
            mask_selected[nact] = forall_state.tribe_mode != FA_MODE_OFF ||
                forall_state.male_mask != FA_NOCHANGE;
        } else {
            head_selected[nact] = forall_state.head_mode != FA_HEAD_OFF ||
                forall_state.female_head != FA_NOCHANGE;
            body_selected[nact] = forall_state.body_mode != FA_BODY_OFF ||
                forall_state.female_body != FA_NOCHANGE;
            mask_selected[nact] = forall_state.tribe_mode != FA_MODE_OFF ||
                forall_state.female_mask != FA_NOCHANGE;
        }
        /* Reset to original first (a villager whose original look is known); every other choice over it. */
        known = fa_reset && fa_original(rec, &oh, &ob, &om);
        if (known) {
            head_selected[nact] = body_selected[nact] = mask_selected[nact] = 1;
        }
        if (forall_state.head_mode == FA_HEAD_OFF) {
            plan_head[nact] = male ? forall_state.male_head : forall_state.female_head;
            if (plan_head[nact] == FA_NOCHANGE) plan_head[nact] = known ? oh : current_head[nact];
        }
        if (forall_state.body_mode == FA_BODY_OFF) {
            plan_body[nact] = male ? forall_state.male_body : forall_state.female_body;
            if (plan_body[nact] == FA_NOCHANGE) plan_body[nact] = known ? ob : current_body[nact];
        }
        if (forall_state.tribe_mode == FA_MODE_OFF) {
            plan_mask[nact] = male ? forall_state.male_mask : forall_state.female_mask;
            if (plan_mask[nact] == FA_NOCHANGE) plan_mask[nact] = known ? om : current_mask[nact];
        }
        nact++;
    }

    /* HEAD/BODY: materialize the exact values before the read-only preflight. */
    for (i = 0; i < nact; i++) {
        if (forall_state.head_mode != FA_HEAD_OFF)
            plan_head[i] = fa_pick_head(!actsex[i], forall_state.head_mode);
        if (forall_state.body_mode != FA_BODY_OFF)
            plan_body[i] = (int)(fa_rand() % (unsigned int)VV_BODY_COUNT);
    }

    /* MASK: materialize the exact distribution before counting changes. */
    mode = forall_state.tribe_mode;
    if (mode == FA_MODE_VV5 || mode == FA_MODE_EQUAL) {
        int order[VV_MAX_VILLAGERS];
        int males[VV_MAX_VILLAGERS], females[VV_MAX_VILLAGERS];
        int nm = 0, nf = 0, no = 0, mi = 0, fi = 0, k;
        for (i = 0; i < nact; i++) order[i] = i;
        if (mode == FA_MODE_VV5) {
            fa_shuffle(order, nact);
            for (k = 0; k < nact; k++) {
                int col;
                if (k < 1) col = 5;
                else if (k < 1 + 4) col = 4;
                else if (k < 1 + 4 + 7) col = 3;
                else if (k < 1 + 4 + 7 + 10) col = 2;
                else col = 1;
                plan_mask[order[k]] = col;
            }
        } else {
            for (i = 0; i < nact; i++) {
                if (actsex[i]) males[nm++] = i; else females[nf++] = i;
            }
            fa_shuffle(males, nm);
            fa_shuffle(females, nf);
            while (mi < nm || fi < nf) {
                if (mi < nm) order[no++] = males[mi++];
                if (fi < nf) order[no++] = females[fi++];
            }
            for (k = 0; k < no; k++) plan_mask[order[k]] = (k % 5) + 1;
        }
    } else if (mode >= FA_MODE_NONE) {
        for (i = 0; i < nact; i++) plan_mask[i] = mode - FA_MODE_NONE;
    } else if (mode == FA_MODE_RANDOM) {
        for (i = 0; i < nact; i++) plan_mask[i] = (int)(fa_rand() % VV_MASK_COUNT);
    } else if (mode == FA_MODE_RANDOM5) {
        for (i = 0; i < nact; i++) plan_mask[i] = (int)(fa_rand() % 5u) + 1;
    }

    /* Preflight compares the final planned values without mutating records or
       the mask side-table.  Count each record once even when fields overlap. */
    for (i = 0; i < nact; i++) {
        if ((head_selected[i] && plan_head[i] != current_head[i]) ||
            (body_selected[i] && plan_body[i] != current_body[i]) ||
            (mask_selected[i] && vv4_mask_plan_changes(
                plan_mask[i], current_mask[i], raw_mask[i], raw_mask_fp[i]))) {
            ++affected;
        }
    }
    if (affected == 0) return 0;

    /* Exactly one mutation pass after the no-op gate. */
    for (i = 0; i < nact; i++) {
        unsigned char *rec = fa_record(active[i]);
        if (head_selected[i] && plan_head[i] != current_head[i])
            *(int *)(rec + VV_HEAD_OFFSET) = plan_head[i];
        if (body_selected[i] && plan_body[i] != current_body[i])
            *(int *)(rec + VV_CLOTHING_OFFSET) = plan_body[i];
        {
            int new_mask = current_mask[i];
            if (mask_selected[i] && vv4_mask_plan_changes(
                    plan_mask[i], current_mask[i], raw_mask[i], raw_mask_fp[i])) {
                vv_set_mask(rec, plan_mask[i]);
                mask_changed = 1;
                new_mask = plan_mask[i];
            }
            /* Change Appearance for All is logged too (Codex, #558), with the masks. */
            vv_log_appearance_mask(4, rec, current_head[i], current_body[i], current_mask[i],
                                   *(int *)(rec + VV_HEAD_OFFSET), *(int *)(rec + VV_CLOTHING_OFFSET), new_mask);
        }
    }
    if (mask_changed) vv_write_mask_sidecar();
    return affected;
}

/* Draw one for-All preview cell (or "No change"). */
static void fa_draw_cell(const DRAWITEMSTRUCT *dis, int value, int is_head,
                         int is_mask, int sex_female) {
    if (value == FA_NOCHANGE) {
        FillRect(dis->hDC, &dis->rcItem, (HBRUSH)(COLOR_BTNFACE + 1));
        vvfp_draw_text(dis->hDC, vvfp_tr("vvfp.origins/vv4_origins_icons.fa_draw_cell.s0","No change",0), (RECT *)&dis->rcItem,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }
    if (is_mask) {
        appearance_draw_mask_cell(dis->hDC, dis->rcItem, value);
        return;
    }
    appearance_state.sex = sex_female;          /* draw helper reads this global */
    appearance_state.is_old = 0;                /* young atlas for the preview */
    appearance_draw_cell(dis->hDC, dis->rcItem, is_head, value, 1);
}

static void fa_sync_enable(HWND window) {
    /* A non-Off village-wide mode greys the matching per-sex cyclers (the
       village-wide choice overrides them). Each group's "Off" radio is its
       FIRST id (mask 3200, head 3220, body 3240). */
    BOOL mask_off = (IsDlgButtonChecked(window, FA_RADIO_FIRST) == BST_CHECKED);
    BOOL head_off = (IsDlgButtonChecked(window, FA_HEAD_RADIO_FIRST) == BST_CHECKED);
    BOOL body_off = (IsDlgButtonChecked(window, FA_BODY_RADIO_FIRST) == BST_CHECKED);
    int mask_ids[6] = { 3021, 3022, 3023, 3121, 3122, 3123 };
    int head_ids[6] = { 3001, 3002, 3003, 3101, 3102, 3103 };
    int body_ids[6] = { 3011, 3012, 3013, 3111, 3112, 3113 };
    int i;
    for (i = 0; i < 6; i++) {
        EnableWindow(GetDlgItem(window, mask_ids[i]), mask_off);
        EnableWindow(GetDlgItem(window, head_ids[i]), head_off);
        EnableWindow(GetDlgItem(window, body_ids[i]), body_off);
    }
}

/* Every control to its start: the window opening, and Undo changes. */
static void fa_start(HWND window) {
    static const int pics[6] = { 3003, 3013, 3023, 3103, 3113, 3123 };
    int i;
    forall_state.male_head = forall_state.male_body = forall_state.male_mask =
        FA_NOCHANGE;
    forall_state.female_head = forall_state.female_body =
        forall_state.female_mask = FA_NOCHANGE;
    forall_state.tribe_mode = FA_MODE_OFF;
    forall_state.head_mode = FA_HEAD_OFF;
    forall_state.body_mode = FA_BODY_OFF;
    fa_reset = 0;
    CheckRadioButton(window, FA_RADIO_FIRST, FA_RADIO_LAST, FA_RADIO_FIRST);
    CheckRadioButton(window, FA_HEAD_RADIO_FIRST, FA_HEAD_RADIO_LAST, FA_HEAD_RADIO_FIRST);
    CheckRadioButton(window, FA_BODY_RADIO_FIRST, FA_BODY_RADIO_LAST, FA_BODY_RADIO_FIRST);
    vvfp_ax_look_rows_init(window, fa_look_offered, fa_look);
    vvfp_skin_all_start(window, &fa_skin);
    for (i = 0; i < 6; i++) InvalidateRect(GetDlgItem(window, pics[i]), NULL, TRUE);
    fa_sync_enable(window);
}

static INT_PTR CALLBACK forall_dialog(HWND window, UINT message,
                                      WPARAM wparam, LPARAM lparam) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &vk_handled)) {
        return vk_handled;
    }
    (void)lparam;
    if (message == WM_INITDIALOG) {
        vvfp_story_relabel(4, window);   /* "OK deducts 0 tech points" */
        fa_start(window);
        vv4_surface_dialog(window);
        return TRUE;
    } else if (message == WM_DRAWITEM) {
        const DRAWITEMSTRUCT *dis = (const DRAWITEMSTRUCT *)lparam;
        switch (dis->CtlID) {
        case 3013: fa_draw_cell(dis, forall_state.male_body, 0, 0, 0); return TRUE;
        case 3003: fa_draw_cell(dis, forall_state.male_head, 1, 0, 0); return TRUE;
        case 3023: fa_draw_cell(dis, forall_state.male_mask, 0, 1, 0); return TRUE;
        case 3113: fa_draw_cell(dis, forall_state.female_body, 0, 0, 1); return TRUE;
        case 3103: fa_draw_cell(dis, forall_state.female_head, 1, 0, 1); return TRUE;
        case 3123: fa_draw_cell(dis, forall_state.female_mask, 0, 1, 1); return TRUE;
        default: return FALSE;
        }
    } else if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        int dir = 0, *field = NULL, count = 0, pic = 0;
        switch (id) {
        case 3011: field = &forall_state.male_body;   count = VV_BODY_COUNT; dir = -1; pic = 3013; break;
        case 3012: field = &forall_state.male_body;   count = VV_BODY_COUNT; dir =  1; pic = 3013; break;
        case 3001: field = &forall_state.male_head;   count = VV_HEAD_COUNT; dir = -1; pic = 3003; break;
        case 3002: field = &forall_state.male_head;   count = VV_HEAD_COUNT; dir =  1; pic = 3003; break;
        case 3021: field = &forall_state.male_mask;   count = VV_MASK_COUNT; dir = -1; pic = 3023; break;
        case 3022: field = &forall_state.male_mask;   count = VV_MASK_COUNT; dir =  1; pic = 3023; break;
        case 3111: field = &forall_state.female_body; count = VV_BODY_COUNT; dir = -1; pic = 3113; break;
        case 3112: field = &forall_state.female_body; count = VV_BODY_COUNT; dir =  1; pic = 3113; break;
        case 3101: field = &forall_state.female_head; count = VV_HEAD_COUNT; dir = -1; pic = 3103; break;
        case 3102: field = &forall_state.female_head; count = VV_HEAD_COUNT; dir =  1; pic = 3103; break;
        case 3121: field = &forall_state.female_mask; count = VV_MASK_COUNT; dir = -1; pic = 3123; break;
        case 3122: field = &forall_state.female_mask; count = VV_MASK_COUNT; dir =  1; pic = 3123; break;
        default: break;
        }
        if (field != NULL) {
            *field = fa_cycle(*field, count, dir);
            InvalidateRect(GetDlgItem(window, pic), NULL, TRUE);
            return TRUE;
        }
        if (vvfp_ax_look_rows_command((unsigned int)id, fa_look)) return TRUE;
        if (vvfp_skin_all_command(window, &fa_skin, (unsigned int)id, HIWORD(wparam))) return TRUE;
        if (id == VVFP_AX_UNDO) { fa_start(window); return TRUE; }
        if (id == VVFP_AX_RESET) {
            int known, unknown;
            fa_count_originals(&known, &unknown);
            if (vvfp_ax_reset_all_ask(window, "Change Appearance for All", known, unknown, fa_skin.offered)) fa_reset = 1;
            return TRUE;
        }
        if (id >= FA_RADIO_FIRST && id <= FA_RADIO_LAST) {
            forall_state.tribe_mode = id - FA_RADIO_FIRST;   /* auto-radio handles check */
            fa_sync_enable(window);
            return TRUE;
        }
        if (id >= FA_HEAD_RADIO_FIRST && id <= FA_HEAD_RADIO_LAST) {
            forall_state.head_mode = id - FA_HEAD_RADIO_FIRST;
            fa_sync_enable(window);
            return TRUE;
        }
        if (id >= FA_BODY_RADIO_FIRST && id <= FA_BODY_RADIO_LAST) {
            forall_state.body_mode = id - FA_BODY_RADIO_FIRST;
            fa_sync_enable(window);
            return TRUE;
        }
        if (id == IDOK) { EndDialog(window, 1); return TRUE; }
        if (id == IDCANCEL) { EndDialog(window, 0); return TRUE; }
    } else if (message == WM_CLOSE) {
        EndDialog(window, 0);
        return TRUE;
    }
    return FALSE;
}

/* Tech-menu row entry point: show the dialog, and on OK charge 450,000 and
   apply. Returns 1 when applied+charged, 0 otherwise. No arg needed -- VV4's
   tech points are the global at 0x4D6F88 and the record array is fixed.
   fa_nothing_selected: nothing the window charges for is chosen (the Skin tone list aside). */
static int fa_nothing_selected(void) {
    return forall_state.tribe_mode == FA_MODE_OFF && !fa_reset &&
           fa_look[0] == VVFP_AX_LEAVE && fa_look[1] == VVFP_AX_LEAVE &&
           forall_state.head_mode == FA_HEAD_OFF &&
           forall_state.body_mode == FA_BODY_OFF &&
           forall_state.male_head == FA_NOCHANGE &&
           forall_state.male_body == FA_NOCHANGE &&
           forall_state.male_mask == FA_NOCHANGE &&
           forall_state.female_head == FA_NOCHANGE &&
           forall_state.female_body == FA_NOCHANGE &&
           forall_state.female_mask == FA_NOCHANGE;
}

static int __stdcall ShowVv4AppearanceForAll(void) {
    int affected, others, known, unknown, skin_only;
    int delta = -vvfp_story_price(4, 450000);   /* 0 under Story / Cheat Upgrades */
    HWND owner = GetForegroundWindow();
    static vvfp_ax_look_plan looks;
    char done[320];
    fa_look_offered = vvfp_head_look_find(4, &fa_look_api);
    vvfp_skin_all_open(&fa_skin, 4);
    vv4_prep_fullscreen();
    /* Buy-confirm before the dialog (parity wording across all 5 games). */
    if (vv4_buy_prompt(owner, vv4_row_name(0, 16), "450,000", "Change Appearance for All") != IDOK) {
        return 0;
    }
    if ((int)DialogBoxParamA(module_instance, MAKEINTRESOURCEA(214), owner,
                             forall_dialog, 0) != 1) {
        return 0;                              /* cancelled -> no charge */
    }
    skin_only = fa_nothing_selected() && vvfp_skin_all_chosen(&fa_skin);
    if (fa_nothing_selected() && !skin_only) {
        MessageBoxA(owner,
            "No appearance options were selected. No tech points deducted.",
            "Change Appearance for All", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    if (!(skin_only && SKIN_TONE_FOR_ALL_FREE)
        && *(volatile unsigned int *)(UINT_PTR)0x4D6F88u < (unsigned int)-delta) {
        MessageBoxA(owner,
            "Not enough tech points. This upgrade costs 450,000.",
            "Change Appearance for All", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    /* Head is hereditary: warn once before committing a head change en-masse. */
    if (forall_state.male_head != FA_NOCHANGE ||
        forall_state.female_head != FA_NOCHANGE ||
        forall_state.head_mode != FA_HEAD_OFF || fa_reset) {
        if (MessageBoxA(owner,
                "Warning: This will change the head genetics of every villager "
                "of the selected sex, affecting their descendants.\r\n\r\n"
                "Proceed?",
                "Change Appearance for All",
                MB_OKCANCEL | MB_ICONWARNING | VV_MB_FRONT) != IDOK) {
            return 0;
        }
    }
    /* The looks first, in one write: the only step that can fail, so a failure changes nothing. */
    fa_rng = GetTickCount() | 1u;
    fa_count_originals(&known, &unknown);
    fa_plan_looks(&looks);
    if (!vvfp_ax_look_plan_commit(&looks, &fa_look_api, 4)) {
        MessageBoxA(owner,
            "The head looks could not be kept: the patcher's file for this save could not be written. "
            "Nothing was changed and no tech points have been deducted.",
            "Change Appearance for All", MB_OK | MB_ICONWARNING | VV_MB_FRONT);
        return 0;
    }
    /* The tones right after the looks, in one write; a failure puts the looks back. */
    fa_plan_skins(&fa_skin);
    if (!vvfp_skin_all_commit(&fa_skin, 4)) {
        vvfp_ax_look_plan_undo(&looks, &fa_look_api, 4);
        MessageBoxA(owner, VVFP_SKIN_ALL_FAILED_TEXT,
            "Change Appearance for All", MB_OK | MB_ICONWARNING | VV_MB_FRONT);
        return 0;
    }
    affected = vv4_apply_for_all() + looks.count;
    others = affected;                         /* everything but the tones: what the price is for */
    affected += fa_skin.count;
    if (affected == 0) {
        MessageBoxA(owner,
            "No occupied villagers matched the selected appearance options. "
            "No tech points have been deducted.",
            "Change Appearance for All", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    if (!vvfp_skin_all_charges(others, &fa_skin, SKIN_TONE_FOR_ALL_FREE)) {
        delta = 0;                             /* only tones, and a tone alone is free */
    }
    if (delta != 0) {
        __asm {
            push delta
            mov  ecx, 0x4D6F88
            mov  eax, 0x41E300
            call eax
        }
    }
    vvfp_ax_applied_text(done, others == 0 && SKIN_TONE_FOR_ALL_FREE ? VVFP_SKIN_ALL_FREE_TEXT
                         : "Change Appearance for All applied to every villager.", fa_reset, unknown);
    MessageBoxA(owner, done, "Change Appearance for All", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    return 1;
}

int __stdcall ShowOriginsAppearancePicker(
    int villager_ptr
) {
    unsigned char *villager = (unsigned char *)(UINT_PTR)(unsigned int)villager_ptr;
    int result;
    if (villager == NULL) {
        return 0;
    }
    vv4_ensure_gdiplus();
    vv4_prep_fullscreen();
    appearance_state.villager = villager;
    appearance_state.original_head = *(int *)(villager + VV_HEAD_OFFSET);
    appearance_state.original_body = *(int *)(villager + VV_CLOTHING_OFFSET);
    /* A magic-untagged (uninitialised) slot reads as (None); no write-back so an
       unopened villager's garbage never counts as a change. */
    appearance_state.original_mask = vv_get_mask(villager);
    appearance_state.head_count = VV_HEAD_COUNT;
    appearance_state.body_count = VV_BODY_COUNT;
    appearance_state.sex = *(int *)(villager + VV_SEX_OFFSET);
    appearance_look_offered = vvfp_head_look_find(4, &appearance_look_api);
    appearance_look = appearance_look_was =
        appearance_look_offered ? appearance_look_api.get(4, villager) : VVFP_HEAD_LOOK_AUTO;
    appearance_state.is_old = vvfp_head_look_old(appearance_look, *(int *)(villager + VV_DISPLAY_AGE_OFFSET));
    appearance_rng = GetTickCount() | 1u;
    appearance_sex_changed = 0;
    vvfp_gp_window_open(&appearance_gp, 4, villager);
    vvfp_skin_window_open(&appearance_skin, 4, villager);
    appearance_state.sex = vvfp_gp_window_sex(&appearance_gp, 4, villager);
    result = (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(appearance_look_offered ? IDD_ORIGINS_APPEARANCE_LOOK : IDD_ORIGINS_APPEARANCE),
        GetForegroundWindow(),
        appearance_dialog,
        (LPARAM)(UINT_PTR)villager
    );
    if (result == 1) {                  /* changed and kept: the exe charges for it next */
        vv_log_appearance_mask(4, villager, appearance_state.original_head, appearance_state.original_body,
                               appearance_state.original_mask, *(int *)(villager + VV_HEAD_OFFSET),
                               *(int *)(villager + VV_CLOTHING_OFFSET), vv_get_mask(villager));
    }
    return result;
}

/* Simple status popup for the payload's upgrade menus ("Purchased.",
   "Not enough tech points.", etc.). Owned by the game's foreground window so
   it reliably appears on top -- a NULL owner could render behind the game
   window right after the menu dialog closed and never be seen. */
int __stdcall ShowOriginsUpgradeMessage(
    const char *title,
    const char *text
) {
    char msg[192];
    char noted[384];
    const char *out = (text != NULL) ? text : "";
    /* What the row the player just clicked changed is logged (vv4_log_confirmed): a Details row that ran
       ("Mastery not verified." keeps the writes made before the check), and the Tech screen's village rows
       bought, or a doubler removed.  Any other result ends nothing and forgets the row. */
    if (text != NULL && g_last_row >= 0) {
        int done = lstrcmpA(text, "Purchased.") == 0;
        if (g_last_villager) {
            if (done || lstrcmpA(text, "Mastery not verified.") == 0) {
                vv4_log_villagers_changed(1, g_last_row);
            }
        } else if (done && g_last_row >= 1 && g_last_row <= 4) {
            vv4_log_village_bought(g_last_row);
        } else if (lstrcmpA(text, "Removed.") == 0 && (g_last_row == 3 || g_last_row == 4)) {
            vv4_log_village_removed(g_last_row);
        }
        vv4_log_take(g_last_villager, g_last_row);
    }
    /* The payload's Barrel capacity guard uses a short string to fit the full
       payload string table; render the OFFICIAL near-max wording here where DLL
       string space is free. Row-independent, so it always translates.  The key
       is the payload's own string (scripts/build_vv4_origins_feature.py,
       "capacity"); it read "already at maximum capacity" here, which the
       payload never sends, so the full wording never showed. */
    if (text != NULL
        && lstrcmpA(text,
               "The village population is already close to its max.") == 0) {
        out = "Village population is close to its maximum. The Barrel of Babies "
              "needs room for 3 children. No tech points have been deducted.";
    } else if (text != NULL && lstrcmpA(text, "Mastery not verified.") == 0) {
        /* The Details Grant Full Mastery post-check failed after the native
           writes began; the payload has already refunded the charge. Short
           key for the full payload string table, expanded here. */
        out = "Full Mastery could not be fully verified. Earlier verified "
              "effects may remain.\r\nNo tech points have been deducted.";
    } else if (text != NULL && lstrcmpA(text, "Not living.") == 0) {
        /* The Details rows refused a dead (health <= 0) or ghost villager
           before any charge. Short key, expanded here. */
        out = "No valid living villager is selected. "
              "No tech points have been deducted.";
    } else if (text != NULL && g_last_row >= 0) {
        /* Translate the payload's generic result strings into the OFFICIAL
           per-upgrade wording, using the row the player just clicked. (Cure and
           the village-wide grants have their own result exports and never reach
           here.) */
        /* Bound comes from the table itself via vv4_row_name, not a
           hand-written length. The previous `nmax = 9` was wrong for the
           fourteen-entry tech table, so rows 9..13 -- both Collections rows,
           both Equal Division of Labor rows and Change Appearance for All --
           produced no result message at all. */
        const char *name = vv4_row_name(g_last_villager, g_last_row);
        if (name[0] != '\0') {
            if (lstrcmpA(text, "Purchased.") == 0) {
                if (g_last_villager && g_last_row == 4) {
                    return 0;  /* Change Appearance shows no result box */
                }
                wsprintfA(msg, "%s completed.", name);
                out = msg;
            } else if (lstrcmpA(text, "Removed.") == 0) {
                wsprintfA(msg, "%s was removed. No refund was issued.", name);
                out = msg;
            }
        }
    }
    if (g_reset_note > 0) {
        /* Skill values repaired after the player confirmed Full Mastery. */
        lstrcpynA(noted, out, 300);
        vv4_reset_line(noted + lstrlenA(noted), g_reset_note);
        g_reset_note = 0;
        out = noted;
    }
    MessageBoxA(
        GetForegroundWindow(),
        out,
        title != NULL ? title : "Origins Upgrades",
        MB_OK | VV_MB_FRONT
    );
    return 0;
}

/* Full Heal / Cure All result. The caller (the exact-build .shr cure cave)
   passes how many villagers had their sickness cleared and how many were
   restored to full health. Shows the exact two-line result, or -- when both
   are zero -- the all-healthy notice, and returns 1 when anything was done /
   0 when nothing was so the caller can refund the charge. */
/* Counted results must read correctly at one. VV3 and VV5 already do this;
   VV4 hardcoded the plural, so a single cured villager produced
   "Cured sickness from 1 villagers." This file does not include the VV1
   source, so it carries its own copy. */
static const char *vv_villagers_word(int n) { return n == 1 ? "villager" : "villagers"; }

int __stdcall ShowOriginsCureResult(
    int sickness_cleared,
    int health_restored
) {
    char text[256];
    if (sickness_cleared == 0 && health_restored == 0) {
        /* The cure cave walked the village (counting only villagers it brought to full health): the
           exporter writes what changed, which is nothing unless a health move fell short of 100. */
        vv4_log_villagers_changed(0, 5);
        MessageBoxA(
            GetForegroundWindow(),
            "Everyone is at full health already. No villagers are sick. "
            "No tech points have been deducted.",
            "Origins Upgrades",
            MB_OK | MB_ICONINFORMATION | VV_MB_FRONT
        );
        return 0;
    }
    vv4_log_villagers_changed(0, 5);     /* healed and cured (the cure cave has already run) */
    wsprintfA(
        text,
        "Cured sickness from %d %s.\r\n\r\n"
        "Restored %d %s to full health.",
        sickness_cleared,
        vv_villagers_word(sickness_cleared),
        health_restored,
        vv_villagers_word(health_restored)
    );
    MessageBoxA(GetForegroundWindow(), text, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    return 1;
}

/* ---- Complete / Reset All Collections (VV4 collectible + goal system) ----
   Reverse-engineered from the native collect handler at 0x4144xx (verified
   live with Cheat Engine): the 48 collectible found-flags are the contiguous
   dwords 0x4CC918..0x4CC9D4 (Fish Scales, Lab Pieces, Mausoleum, Wind Flutes;
   found == non-zero). Each collection's TROPHY only latches through the game's
   own goal machinery, so we drive it exactly as a natural final collect does:
   enqueue each collection goal id through the native goal writer 0x44B890
   (thiscall on the goal manager 0x4DACE0), which the game drains on the next
   tick and shows the trophy. Goal ids: Fish 0x302, Lab 0x303, Mausoleum 0x304,
   Wind Flute 0x305, master "All Collections Complete!" 0x306. Reset clears the
   flags and zeroes those five 0x20-byte goal records; the shared difficulty-
   scaled score stats and one-time rewards are left untouched (not collection-
   exclusive / not reversible), so Reset undoes exactly what Complete did. */
#define VV4_COLL_FLAG_BASE   0x4CC918u   /* found-flag for item index 0x46 */
#define VV4_COLL_FLAG_COUNT  48
#define VV4_GOAL_MANAGER     0x4DACE0u
#define VV4_GOAL_RECORD(id)  (VV4_GOAL_MANAGER + (unsigned)((id) - 0x2AA) * 0x20u)

static const int VV4_COLLECTION_GOALS[5] = { 0x302, 0x303, 0x304, 0x305, 0x306 };

/* The Trophies-screen "N of 12" progress is a native statistic, not the
   found-flags: the collect handler increments a per-collection stat for each
   new find via 0x412F90 (ECX = stat manager 0x4CBB98). Records are 12 bytes at
   [0x4CBB98 + id*12] = { byte0 complete-flag, +4 value }, and the writer latches
   the trophy when the value reaches its threshold. Fish Scales 0xE, Lab 0x11,
   Mausoleum 0xF, Wind Flutes 0x10 (indexed by collection = flag_index / 12). */
#define VV4_STAT_MANAGER     0x4CBB98u
#define VV4_STAT_RECORD(id)  (VV4_STAT_MANAGER + (unsigned)(id) * 12u)
static const int VV4_COLLECTION_STATS[4] = { 0xE, 0x11, 0xF, 0x10 };

/* Enqueue one goal through the native writer 0x44B890 (thiscall: this in ECX,
   three stack args, callee-cleaned via ret 0xC). Inline asm keeps the exact
   calling convention without a __thiscall typedef the C compiler rejects. */
static void vv4_enqueue_goal(int id) {
    void *mgr = (void *)(UINT_PTR)VV4_GOAL_MANAGER;
    __asm {
        push 0
        push 0
        mov  eax, id
        push eax
        mov  ecx, mgr
        mov  eax, 0x44B890
        call eax
    }
}

/* Add `amount` to statistic `id` via the native writer 0x412F90 (thiscall:
   this in ECX = stat manager, two stack args id/amount, ret 8). Reaching the
   stat's threshold latches its trophy, exactly as a real new find does. */
static void vv4_stat_add(int id, int amount) {
    void *mgr = (void *)(UINT_PTR)VV4_STAT_MANAGER;
    __asm {
        mov  eax, amount
        push eax
        mov  eax, id
        push eax
        mov  ecx, mgr
        mov  eax, 0x412F90
        call eax
    }
}

/* How many of the 48 collectibles are found now (the found-flags above), for the records. */
static int vv4_collectibles_found(void) {
    const unsigned int *flags = (const unsigned int *)(UINT_PTR)VV4_COLL_FLAG_BASE;
    int i, n = 0;
    for (i = 0; i < VV4_COLL_FLAG_COUNT; ++i) {
        n += flags[i] != 0;
    }
    return n;
}

/* Returns the number of collectibles newly marked found (0 => everything was
   already complete, so the caller can report no-change and refund the charge). */
int __stdcall ApplyVV4CompleteCollections(void) {
    unsigned int *flags = (unsigned int *)(UINT_PTR)VV4_COLL_FLAG_BASE;
    int i, newly = 0;
    int found = vv4_collectibles_found();
    for (i = 0; i < VV4_COLL_FLAG_COUNT; ++i) {
        if (flags[i] == 0) {
            flags[i] = 1;
            /* Drive the same progress stat a real new find fires, so the
               Trophies screen reaches N-of-12 and latches (found-flags alone
               update the Collections screen but never the trophy). */
            vv4_stat_add(VV4_COLLECTION_STATS[i / 12], 1);
            ++newly;
        }
    }
    if (newly == 0) {
        vv4_log_take(0, 9);              /* nothing changed: nothing to log */
        /* Everything was already found: no-change, no charge (payload refunds
           on a 0 return). */
        MessageBoxA(GetForegroundWindow(),
            "All collectibles are already found. No tech points have been "
            "deducted.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    /* Fire every collection trophy plus the master; the writer is idempotent
       (it skips a goal whose record is already latched), so it is safe even for
       collections that were already complete. */
    for (i = 0; i < 5; ++i) {
        vv4_enqueue_goal(VV4_COLLECTION_GOALS[i]);
    }
    vv4_log_collections(9, found, vv4_collectibles_found());
    {
        char msg[160];
        wsprintfA(msg,
            "Marked all %d collectibles as found and triggered %d collection goals.",
            VV4_COLL_FLAG_COUNT, 5);
        MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    }
    return newly;
}

/* Returns the number of collectibles cleared (0 => nothing was collected). */
int __stdcall ApplyVV4ResetCollections(void) {
    unsigned int *flags = (unsigned int *)(UINT_PTR)VV4_COLL_FLAG_BASE;
    int i, cleared = 0;
    int found = vv4_collectibles_found();
    for (i = 0; i < VV4_COLL_FLAG_COUNT; ++i) {
        if (flags[i] != 0) { flags[i] = 0; ++cleared; }
    }
    if (cleared == 0) {
        vv4_log_take(0, 10);             /* nothing changed: nothing to log */
        /* Nothing was collected: no-change, no charge (payload refunds on 0). */
        MessageBoxA(GetForegroundWindow(),
            "The collections are already cleared. No tech points have been "
            "deducted.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    /* Mark each collection goal/trophy incomplete again by zeroing its record. */
    for (i = 0; i < 5; ++i) {
        unsigned char *rec =
            (unsigned char *)(UINT_PTR)VV4_GOAL_RECORD(VV4_COLLECTION_GOALS[i]);
        int j;
        for (j = 0; j < 0x20; ++j) { rec[j] = 0; }
    }
    /* Reset the four "N of 12" progress stats (value + latched flag) so the
       Trophies screen shows the collections incomplete again, plus the master
       "collections completed" counter (stat 0x12) that the native latch
       (0x412F10) bumps once per completed collection -- otherwise the "Master
       Collector - 4 of 4" trophy stays complete after a reset. */
    for (i = 0; i < 4; ++i) {
        unsigned char *rec =
            (unsigned char *)(UINT_PTR)VV4_STAT_RECORD(VV4_COLLECTION_STATS[i]);
        int j;
        for (j = 0; j < 12; ++j) { rec[j] = 0; }
    }
    {
        unsigned char *master = (unsigned char *)(UINT_PTR)VV4_STAT_RECORD(0x12);
        int j;
        for (j = 0; j < 12; ++j) { master[j] = 0; }
    }
    vv4_log_collections(10, found, vv4_collectibles_found());
    {
        char msg[96];
        wsprintfA(msg, "Cleared all %d collectibles.", VV4_COLL_FLAG_COUNT);
        MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    }
    return cleared;
}

int __stdcall ShowOriginsUpgradeMenuState(
    int villager_menu,
    int dialog_state
) {
    return show_upgrade_menu(villager_menu, dialog_state);
}

/* ---- Village-wide dry-run counting (for VV5-task9-style confirms) ---- */
#define VV_RECORD_BASE       vv_rec_base()
#define VV_RECORD_STRIDE     0x2E3C
#define VV_RECORD_COUNT_ADDR 0x42001C   /* record-array capacity (150, or 256) */
#define VV_ACTIVE_OFFSET     0x1CC4
#define VV_DEAD_OFFSET       0x1CC7
#define VV_HEALTH_OFFSET     0x1C40
#define VVW_LIKES_OFFSET     0x1E60
#define VVW_DISLIKES_OFFSET  0x1E6C
#define VV_SKILL0_OFFSET     0x1C5C
#define VV_PREF_OFFSET       0x1C70   /* preferred-skill: -1 none, 0 Farm,1 Parent,2 Heal,3 Research,4 Build */
#define VV_DISPLAY_AGE_OFF   0x1B8C
#define VV_RUNNING_PREF      38
#define VV_LIKE_SLOTS        3
#define VV_SKILL_COUNT       5
#define VV_MASTER_VALUE      0x42C80000  /* float 100.0 */
#define VV_AGE_18            360         /* 20 displayed units per year */

static int vv_record_total(void) { return *(int *)VV_RECORD_COUNT_ADDR; }
static unsigned char *vv_record(int i) {
    return (unsigned char *)(VV_RECORD_BASE + (unsigned)i * VV_RECORD_STRIDE);
}
static int vv_eligible(const unsigned char *r) {
    return r[VV_ACTIVE_OFFSET] != 0 && r[VV_DEAD_OFFSET] == 0
        && *(const int *)(r + VV_HEALTH_OFFSET) > 0;
}

/* Dry-run counts for the current village-wide action, computed in the confirm
   and reused in the result. Valid only within one confirm->apply->result
   sequence, which is modal so village state cannot change between them. */
static int vw_granted, vw_already, vw_full, vw_removed, vw_repairs;

static const char *vv_villagers(int n) { return n == 1 ? "Villager" : "Villagers"; }

/* ---- Equal Division of Labor ----
   Split every living villager's preferred-skill field (+0x1C70) evenly across
   the professions. Each sex is dealt round-robin over Farmer, Builder,
   Researcher, Healer[, Parenting] (INDEPENDENT cycles) to fix how many seats
   each profession has, so each profession keeps a balanced count and a
   balanced male/female split; who sits where follows skill progress
   (native/shared/equal_division.h): the most-progressed job first, random for
   ties and anyone left (v1.35.70, the owner's "prioritize villagers' skill
   progress, otherwise fallback to random equal division"). Everyone living is
   eligible (children of any age, nursing moms, adults); it overwrites each
   villager's current preference unconditionally, so N is simply how many were
   eligible. Preferred-skill values: 0=Farming 1=Parenting 2=Healing 3=Research
   4=Building. vw_prof_m/f are indexed by that value. */
static int vw_prof_m[5], vw_prof_f[5];
static int vw_ed_repaired;   /* corrupted skill values reset by the last run */
static int vv4_apply_equal_division(int include_parenting) {
    static const int order_p[5]  = { 0, 4, 3, 2, 1 }; /* Farmer,Builder,Researcher,Healer,Parenting */
    static const int order_np[4] = { 0, 4, 3, 2 };    /* Farmer,Builder,Researcher,Healer */
    const int *order = include_parenting ? order_p : order_np;
    const int n = include_parenting ? 5 : 4;
    static unsigned char *who[VVED_MAX_VILLAGERS];
    static int group[VVED_MAX_VILLAGERS];
    static float skill[VVED_MAX_VILLAGERS * VVED_MAX_SEATS];
    static int seat_of[VVED_MAX_VILLAGERS];
    int quota[2 * VVED_MAX_SEATS];
    int total = vv_record_total(), i, assigned = 0, males = 0, females = 0, p;
    unsigned int rng;
    for (p = 0; p < 5; ++p) { vw_prof_m[p] = 0; vw_prof_f[p] = 0; }
    vw_ed_repaired = 0;
    for (i = 0; i < total && assigned < VVED_MAX_VILLAGERS; ++i) {
        unsigned char *r = vv_record(i);
        if (!vv_eligible(r)) continue;
        /* Runs after the player confirmed (and the payload charged): repair
           this villager's corrupted skills before they are rated. */
        vw_ed_repaired += vv4_repair_skills(r, 1);
        who[assigned] = r;
        group[assigned] = r[VV_SEX_OFFSET] != 0;
        if (group[assigned]) ++females; else ++males;
        /* The skill each seat rates: the float skills at +0x1C5C indexed by
           the preference value (stock 0x461E5B `fld [eax+ebx*4+0x1C5C]`). */
        for (p = 0; p < VVED_MAX_SEATS; ++p) {
            skill[assigned * VVED_MAX_SEATS + p] = p < n
                ? *(const float *)(r + VV_SKILL0_OFFSET + 4 * order[p]) : 0.0f;
        }
        ++assigned;
    }
    /* Same per-sex seat counts as the round-robin; seats by skill progress
       (native/shared/equal_division.h). */
    vved_cycle_quota(males, n, 0, quota);
    vved_cycle_quota(females, n, 0, quota + VVED_MAX_SEATS);
    rng = GetTickCount() ^ (unsigned int)total ^ 0x5EED0004u;
    vved_assign(assigned, n, group, skill, quota, seat_of, &rng);
    for (i = 0; i < assigned; ++i) {
        int val;
        if (seat_of[i] < 0) continue;
        val = order[seat_of[i]];
        if (group[i]) ++vw_prof_f[val]; else ++vw_prof_m[val];
        *(int *)(who[i] + VV_PREF_OFFSET) = val;
    }
    return assigned;
}

/* Append one "Skill: N Villagers (N Male, N Female)." line for profession value v. */
static char *vv4_ed_line(char *p, const char *name, int v) {
    int m = vw_prof_m[v], f = vw_prof_f[v];
    return p + wsprintfA(p, "\n\n%s: %d %s (%d Male, %d Female).",
                         name, m + f, vv_villagers(m + f), m, f);
}

/* Apply Equal Division and show the OFFICIAL result box. Returns the number of
   villagers assigned (0 => none eligible, no charge -- the payload refunds). */
static int vv4_equal_division(int include_parenting) {
    int assigned = vv4_apply_equal_division(include_parenting);
    char msg[512], *p = msg;
    if (assigned > 0) {
        /* The jobs (and any corrupted skill reset before rating) are set. */
        vv4_log_villagers_changed(0, include_parenting ? 11 : 12);
    } else {
        vv4_log_take(0, include_parenting ? 11 : 12);   /* nobody eligible: nothing changed */
    }
    if (assigned == 0) {
        MessageBoxA(GetForegroundWindow(),
            "No villagers were eligible. No tech points have been deducted.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    p += wsprintfA(p, "Set %d %s' Job Preferences.",
                   assigned, assigned == 1 ? "Villager" : "Villagers");
    p = vv4_ed_line(p, "Farming", 0);
    p = vv4_ed_line(p, "Building", 4);
    p = vv4_ed_line(p, "Research", 3);
    p = vv4_ed_line(p, "Healing", 2);
    if (include_parenting) p = vv4_ed_line(p, "Breeding", 1);
    vv4_reset_line(p, vw_ed_repaired);
    MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    return assigned;
}

/* ------------------------------------------------------------------ *
 *  Time Warp                                                          *
 * ------------------------------------------------------------------ *
 *
 * Same mechanism as the other four, with VV4's own addresses -- all read off
 * this build rather than carried over, because VV3 already proved the record
 * layout is not shared.
 *
 * The aging loop walks esi = record + 0x1CC7 (its own `lea edi, [esi-0x1CC7]`
 * at 0x004664B4 recovers the record base, and its [esi-0x13B] age lands on
 * +0x1B8C, the display-age offset this file already uses). So:
 *
 *   pending slice   record + 0x1C34   ([esi-0x93])
 *   last-seen mark  record + 0x1C38   ([esi-0x8F])
 *   age units       record + 0x1B8C   ([esi-0x13B]), 20 units == 1 year
 *
 * The advance is accumulated into the pending slice and then CLAMPED at
 * 0x00466574 / 0x00466594:
 *
 *     > 86400                                   -> forced to 86400
 *     > 23800 slow / 31000 normal / 38200 fast  -> forced to 31000
 *
 * before converting with  units += (pending / 60) / speed_code.
 *
 * That clamp is why simply moving the epoch cannot work.  The advance the
 * targets need -- 36000 s at slow, 43200 s at normal and fast -- is over the
 * threshold at every speed, so all three collapse to 31000 and yield
 * 2.55 / 4.3 / 8.6 years instead of 3 / 6 / 12.  Pushing a LARGER number in
 * makes the warp smaller, which is exactly the reported bug.
 *
 * VV4's age adder at 0x00465F10 is a plain `add dword ptr [ecx], eax; ret 4`
 * with no side effects, so the field is written directly here.  (VV3's is not
 * -- its adder fires the 80-year notification -- which is why VV3 calls the
 * game's routine and this does not.)
 *
 * The epoch is 64-bit: the executable's own advance did `sub` then `sbb`, so
 * the borrow into the high dword has to be reproduced.
 */
#define VV4_TW_SPEED_OFFSET     0x17110  /* on the world object; 999 = paused */
#define VV4_TW_SPEED_PAUSED     999
/* Where the world object's getter 0x41FE70 keeps it (0 until built).  The getter BUILDS the object when this is 0,
   so this companion reads the word and never calls the getter: a call from a hook that runs inside the object's
   own constructor would build it again without end (the New Believers start-up crash, 2026-11-18). */
#define VV4_TW_WORLD_GLOBAL     0x004CB51Cu
#define VV4_TW_TIME_EPOCH_VA    0x004B8230u   /* 64-bit, low dword           */
#define VV4_TW_LAST_SEEN_OFFSET 0x1C38
#define VV4_TW_AGE_OFFSET       0x1B8C
#define VV4_TW_UNITS_PER_YEAR   20

/* Speed codes are the engine's own divisors.  A year is 20 * 60 * code
   seconds: 2 hours at normal and 1 at fast exactly, and 3h20m at slow -- slow
   is NOT the 4 hours it is often quoted as, which is why the years are
   targeted directly here instead of derived from an hours-per-year figure. */
#define VV4_TW_SPEED_SLOW       10
#define VV4_TW_SPEED_NORMAL     6
#define VV4_TW_SPEED_FAST       3

#define VV4_TW_CANCELLED 0
#define VV4_TW_APPLIED   1
#define VV4_TW_REFUSED   2

/* The world object, or 0 while it is not built yet: never builds it. */
static unsigned char *vv4_world(void) {
    return *(unsigned char *volatile *)(UINT_PTR)VV4_TW_WORLD_GLOBAL;
}

static int vv4_time_warp_years(int speed) {
    switch (speed) {
    case VV4_TW_SPEED_SLOW:   return 3;
    case VV4_TW_SPEED_NORMAL: return 6;
    case VV4_TW_SPEED_FAST:   return 12;
    default:                  return 0;   /* paused, or a code we don't know */
    }
}

static const char *vv4_speed_name(int speed) {
    switch (speed) {
    case VV4_TW_SPEED_SLOW:   return vvfp_tr("vvfp.origins/vv4_origins_icons.vv4_speed_name.s0", "slow", 0);
    case VV4_TW_SPEED_NORMAL: return vvfp_tr("vvfp.origins/vv4_origins_icons.vv4_speed_name.s1", "normal", 0);
    case VV4_TW_SPEED_FAST:   return vvfp_tr("vvfp.origins/vv4_origins_icons.vv4_speed_name.s2", "fast", 0);
    default:                  return vvfp_tr("vvfp.origins/vv4_origins_icons.vv4_speed_name.s3", "unknown", 0);
    }
}

/* The speed's English name for the "Time warp" record (vv4_speed_name above is the player's language). */
static const char *vv4_log_speed(int speed) {
    switch (speed) {
    case VV4_TW_SPEED_SLOW:   return "slow";
    case VV4_TW_SPEED_NORMAL: return "normal";
    case VV4_TW_SPEED_FAST:   return "fast";
    default:                  return "unknown";
    }
}

/* The moment the game's world clock is read at, in the game's own _time64() count: seconds since
   1970-01-01 UTC.  The CRT's _time64 (0x4715EB) is GetSystemTimeAsFileTime less the 1601->1970 offset,
   divided by 10,000,000 -- this is the same reading. */
static __int64 vv4_log_now(void) {
    FILETIME ft;
    ULARGE_INTEGER t;
    GetSystemTimeAsFileTime(&ft);
    t.LowPart = ft.dwLowDateTime;
    t.HighPart = ft.dwHighDateTime;
    return (__int64)((t.QuadPart - 116444736000000000ULL) / 10000000ULL);
}

/* The world clock in seconds, as the game computes it: its clock routine 0x403750 calls _time64()
   (0x403758 -> 0x4715EB) and returns _difftime64(now, [0x004B8230], a 64-bit epoch) (0x403775 / 0x4037AD
   -> 0x471CAA, a plain 64-bit subtraction) truncated to an int -- `now` less the epoch the Time Warp moves.
   Read at one `now` before and after the move, so the two differ by exactly what the warp moved the epoch. */
static int vv4_log_world_clock(__int64 now) {
    return (int)(now - *(const __int64 *)(UINT_PTR)VV4_TW_TIME_EPOCH_VA);
}

/* One "Time warp" record: `years` at `speed`, the world clock `before` -> `after` seconds. */
static void vv4_log_time_warp(int years, int speed, int before, int after, const char *changed_by) {
    char lines[256];
    wsprintfA(lines, "  Time: %d years (%s speed)\n  World clock: %d -> %d (seconds)\n  Changed by: %s\n",
              years, vv4_log_speed(speed), before, after, changed_by);
    vv_change_log_village(VV4_LOG_GAME, VV_KIND_TIME_WARP, lines);
}

/* Returns how many occupied records were carried, 0 when the village is
   empty -- the caller treats that as "nothing happened" and charges nothing. */
static int vv4_time_warp_apply(int speed, int years) {
    int total = vv_record_total();
    int units = years * VV4_TW_UNITS_PER_YEAR;
    int delta = units * 60 * speed;      /* the real seconds those units cost */
    int i, occupied = 0;

    if (total <= 0 || total > VV_MAX_VILLAGERS) {
        return 0;                        /* unrecognised capacity -> nothing */
    }
    /* Count BEFORE touching anything: an empty village must not move the world
       clock, because the caller charges nothing when this returns zero. Any
       occupied record counts, whether or not the age credit will reach it. */
    for (i = 0; i < total; ++i) {
        if (vv_record(i)[VV_ACTIVE_OFFSET] != 0) {
            ++occupied;
        }
    }
    if (occupied == 0) {
        return 0;
    }

    /* Half one: the world clock.  64-bit, so the borrow has to be carried --
       the executable's own advance was `sub` followed by `sbb`. */
    {
        unsigned int *epoch = (unsigned int *)(UINT_PTR)VV4_TW_TIME_EPOCH_VA;
        unsigned int low = epoch[0];
        epoch[0] = low - (unsigned int)delta;
        if (low < (unsigned int)delta) {
            epoch[1] -= 1;
        }
    }

    /* Half two: exact ages, past the clamp. */
    for (i = 0; i < total; ++i) {
        unsigned char *rec = vv_record(i);
        if (rec[VV_ACTIVE_OFFSET] == 0) {
            continue;
        }
        /* The marker moves for EVERY occupied record, including ones the age
           credit skips.  It is what stops that villager's own tick from
           putting this jump through the clamp -- skipping it would not hold
           the record's age, it would advance it by the clamped amount. */
        *(int *)(rec + VV4_TW_LAST_SEEN_OFFSET) += delta;
        /* Credit only what the engine's own loop would age: a dead record
           holds its slot but does not get older (0x004664DF tests +0x1CC7).
           vv_eligible is this file's existing active/not-dead/alive gate. */
        if (!vv_eligible(rec)) {
            continue;
        }
        *(int *)(rec + VV4_TW_AGE_OFFSET) += units;
    }
    return occupied;
}

/* Choose Time Skip Amount (the Story DLL drives it): one step of the Time
   Warp above, at most the years one Time Warp buys at the current speed.
   The villager tick (whose catch-up replays the new age units) rewrites
   every living record's marker (+0x1C38) each time it runs, so a marker that
   moved off the value the step left is the sign it has replayed the step. */
static int vv4_skip_watch = -1;
static int vv4_skip_mark;

static int __stdcall vv4_story_time_skip_step(int years) {
    unsigned char *world = vv4_world();
    int speed, step, i, total;
    __int64 now;
    int clock_before;
    if (world == 0 || years <= 0) {
        return 0;
    }
    speed = *(int *)(world + VV4_TW_SPEED_OFFSET);
    step = vv4_time_warp_years(speed);
    if (step <= 0) {
        return -1;                     /* paused, or a speed we do not know */
    }
    if (step > years) {
        step = years;
    }
    now = vv4_log_now();
    clock_before = vv4_log_world_clock(now);
    if (vv4_time_warp_apply(speed, step) <= 0) {
        return 0;
    }
    /* Each step is one Time Warp: one "Time warp" record. */
    vv4_log_time_warp(step, speed, clock_before, vv4_log_world_clock(now), "Choose Time Skip Amount");
    vv4_skip_watch = -1;
    total = vv_record_total();
    for (i = 0; i < total; ++i) {
        unsigned char *rec = vv_record(i);
        if (rec[VV_ACTIVE_OFFSET] != 0 && vv_eligible(rec)) {
            vv4_skip_watch = i;
            vv4_skip_mark = *(int *)(rec + VV4_TW_LAST_SEEN_OFFSET);
            break;
        }
    }
    return step;
}

static int __stdcall vv4_story_time_skip_settled(void) {
    unsigned char *rec;
    if (vv4_skip_watch < 0 || vv4_skip_watch >= vv_record_total()) {
        return 1;
    }
    rec = vv_record(vv4_skip_watch);
    return rec[VV_ACTIVE_OFFSET] == 0 || !vv_eligible(rec)
        || *(int *)(rec + VV4_TW_LAST_SEEN_OFFSET) != vv4_skip_mark;
}

/* Whether the game's clock runs (a known speed, not paused): only that time
   counts toward the time skip's replay wait (native/shared/story_bridge.h). */
static int __stdcall vv4_story_time_skip_running(void) {
    unsigned char *world = vv4_world();
    return world != 0 && vv4_time_warp_years(*(int *)(world + VV4_TW_SPEED_OFFSET)) > 0;
}

/* Group a cost with thousands separators, matching every other purchase box in
   this menu: those read their price from a pre-formatted table ("50,000"), but
   Time Warp receives its cost as an argument, so it has to format the value it
   was actually given rather than substitute a fixed string. Mirrors VV1's
   vv1_format_cost. `out` must be at least 16 bytes; the largest upgrade cost is
   7 digits (1,000,000). */
static void vv4_format_cost(int value, char *out) {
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

/* Tech-menu row 0.  Confirms (naming the speed and the years it will buy) and
   applies; the executable keeps the charge, because VV4 charges through the
   game's own tech-point routine at 0x0041E300 and that call already sits in
   the menu.  So this must NOT deduct anything.

   Return value, which the caller branches on:
     0  the player pressed Cancel -- nothing was said and nothing was done, so
        the Tech menu reopens, exactly as Cancel does on every other row;
     1  applied -- the caller charges;
     2  refused, with the reason already shown; the caller charges nothing and
        closes the menu, which is what every other refusal here does. */
int __stdcall ShowVv4TimeWarp(int cost) {
    static const char *const TITLE = "Origins Upgrades";
    char message[1100];
    HWND owner = GetForegroundWindow();
    unsigned char *world = vv4_world();
    char cost_text[16];
    int speed, years;
    __int64 now;
    int clock_before;

    if (world == 0) {
        MessageBoxA(owner,
                    "Time Warp could not reach the village. No tech points "
                    "have been deducted.",
                    TITLE, MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV4_TW_REFUSED;
    }
    speed = *(int *)(world + VV4_TW_SPEED_OFFSET);
    years = vv4_time_warp_years(speed);
    if (years <= 0) {
        /* Paused advances nothing at all, so it must refuse BEFORE the caller
           charges rather than bill for a no-op. */
        MessageBoxA(owner,
                    speed >= VV4_TW_SPEED_PAUSED
                        ? "Time Warp is unavailable while the game is paused."
                        : "Time Warp could not read the game speed. No tech "
                          "points have been deducted.",
                    TITLE, MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV4_TW_REFUSED;
    }
    vv4_format_cost(cost, cost_text);
    wsprintfA(message,
              vvfp_tr("vvfp.origins/vv4_origins_icons.ShowVv4TimeWarp.s4",
                      "Do you want to buy Time Warp for %s tech points?\r\nOn %s game speed, this will advance %d villager years.\r\nPress OK to confirm, or Cancel.", 700),
              cost_text, vv4_speed_name(speed), years);
    if (MessageBoxA(owner, message, TITLE,
                    MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND)
        != IDOK) {
        return VV4_TW_CANCELLED;
    }
    now = vv4_log_now();
    clock_before = vv4_log_world_clock(now);
    if (vv4_time_warp_apply(speed, years) <= 0) {
        MessageBoxA(owner,
                    "Time Warp could not reach the village records. No tech "
                    "points have been deducted.",
                    TITLE, MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return VV4_TW_REFUSED;
    }
    /* One "Time warp" record; its aging is the warp itself, not a villager record.  The executable
       charges for it after this returns (VV4_TW_APPLIED). */
    vv4_log_time_warp(years, speed, clock_before, vv4_log_world_clock(now), "Time Warp");
    wsprintfA(message, "Advanced %d years.", years);
    MessageBoxA(owner, message, TITLE,
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return VV4_TW_APPLIED;
}

int __stdcall ApplyVV4EqualDivisionParenting(void) {
    return vv4_equal_division(1);
}
int __stdcall ApplyVV4EqualDivisionNoParenting(void) {
    return vv4_equal_division(0);
}

/* ---- Skill-preference rows: Clear All Skill Preferences (row 13) and Check
   Highest Skill with / without Parenting (rows 14 / 15) ----
   Same villagers as Equal Division (vv_eligible), same field (+0x1C70).
   -1 is the game's own "no preference": villager creation writes
   `mov dword ptr [esi+0x1c70], 0xffffffff` (0x45DA28) and the readers test
   `cmp eax,-1; je` (0x4402F5). The five skills are floats at +0x1C5C indexed
   BY the preference value (0x461E5B `fld dword ptr [eax+ebx*4+0x1c5c]`, ebx =
   [eax+0x1c70]): 0 Farming, 1 Parenting, 2 Healing, 3 Research, 4 Building.

   Every step is decided by a dry run first, so nothing is written or charged
   unless at least one preference really changes and the player can pay. */
#define VV_PREF_NONE (-1)
enum { SP_CLEAR = 0, SP_HIGHEST_P = 1, SP_HIGHEST_NP = 2 };

static int sp_prof_m[5], sp_prof_f[5];

/* The preference Check Highest Skill gives this villager, or VV_PREF_NONE when
   none of the considered skills has any progress (0, negative or NaN all
   fail `v > 0`). Ties go to the first skill in the on-screen Skills order. */
static int vv4_highest_skill(const unsigned char *r, int include_parenting) {
    static const int order[5] = { 0, 4, 3, 2, 1 }; /* Farming,Building,Research,Healing,Parenting */
    const float *skills = (const float *)(r + VV_SKILL0_OFFSET);
    int k, best = VV_PREF_NONE;
    float best_value = 0.0f;
    for (k = 0; k < 5; ++k) {
        int s = order[k];
        float v = skills[s];
        if (s == 1 && !include_parenting) continue;
        if (!(v > 0.0f)) continue;                /* no progress, or unreadable */
        if (best == VV_PREF_NONE || v > best_value) { best = s; best_value = v; }
    }
    return best;
}

/* Walk the village once. apply=0 only counts. Returns how many preferences
   change; *eligible / *skipped / *assigned report the rest. */
static int vv4_skill_pref_scan(int kind, int apply, int *eligible, int *skipped,
                               int *assigned) {
    int total = vv_record_total(), i, changed = 0, p;
    *eligible = *skipped = *assigned = 0;
    for (p = 0; p < 5; ++p) { sp_prof_m[p] = 0; sp_prof_f[p] = 0; }
    for (i = 0; i < total; ++i) {
        unsigned char *r = vv_record(i);
        int *pref, target;
        if (!vv_eligible(r)) continue;
        ++*eligible;
        pref = (int *)(r + VV_PREF_OFFSET);
        if (kind == SP_CLEAR) {
            target = VV_PREF_NONE;
        } else {
            target = vv4_highest_skill(r, kind == SP_HIGHEST_P);
            if (target == VV_PREF_NONE) { ++*skipped; continue; }
            ++*assigned;
            if (r[VV_SEX_OFFSET] != 0) ++sp_prof_f[target]; else ++sp_prof_m[target];
        }
        if (*pref != target) {
            ++changed;
            if (apply) *pref = target;
        }
    }
    return changed;
}

static char *vv4_sp_line(char *p, const char *name, int v) {
    int m = sp_prof_m[v], f = sp_prof_f[v];
    return p + wsprintfA(p, "\n\n%s: %d %s (%d Male, %d Female).",
                         name, m + f, vv_villagers(m + f), m, f);
}

static char *vv4_sp_skipped(char *p, int skipped) {
    if (skipped > 0) {
        p += wsprintfA(p, "\n\nSkipped %d %s: no skill progress yet.",
                       skipped, vv_villagers(skipped));
    }
    return p;
}

/* Row 13/14/15 after the menu's confirm: afford check, apply, charge once,
   OFFICIAL result box. Returns 1 when applied and charged (0 charged under
   Story / Cheat Upgrades), 0 when nothing was done or charged. */
static int vv4_skill_pref_buy(int kind) {
    int eligible, skipped, assigned, changed, repaired = 0, total, i;
    int price = vvfp_story_price(4, kind == SP_CLEAR ? 500000 : 1000000);
    char msg[640], *p = msg;
    HWND owner = GetForegroundWindow();
    /* The tech points first, as A New Home and The Lost Children check them:
       a refused purchase changes nothing, not even a corrupted skill. */
    if (!vv4_can_afford(price)) {
        MessageBoxA(owner, "Not enough tech points.", "Origins Upgrades", MB_OK | VV_MB_FRONT);
        return 0;
    }
    /* The player has confirmed and can pay: repair the corrupted skills of the
       villagers this row acts on (vv_eligible) before anything reads them.
       A repair is not a purchase -- the charge rules below are unchanged --
       and every result from here on reports it.  The villagers as they are
       now, for the records of what this changes (its skill resets included). */
    vv4_log_free_begin();
    total = vv_record_total();
    for (i = 0; i < total; ++i) {
        unsigned char *r = vv_record(i);
        if (vv_eligible(r)) repaired += vv4_repair_skills(r, 1);
    }
    changed = vv4_skill_pref_scan(kind, 0, &eligible, &skipped, &assigned);
    if (repaired > 0 && (eligible == 0 || changed == 0)) {
        vv4_log_prefs(kind);              /* nothing else changes, but the skill resets stay */
    }
    if (eligible == 0) {
        MessageBoxA(owner,
            "No villagers were eligible. No tech points have been deducted.",
            "Origins Upgrades", MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    if (changed == 0) {
        p += wsprintfA(p, "%s", kind == SP_CLEAR
            ? "Every villager's skill preference is already cleared. "
              "No tech points have been deducted."
            : "Every villager already has their highest skill checked. "
              "No tech points have been deducted.");
        p = vv4_sp_skipped(p, skipped);
        vv4_reset_line(p, repaired);
        MessageBoxA(owner, msg, "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
        return 0;
    }
    vv4_skill_pref_scan(kind, 1, &eligible, &skipped, &assigned);
    vv4_log_prefs(kind);
    if (price != 0) {
        int delta = -price;
        __asm {
            push delta
            mov  ecx, 0x4D6F88
            mov  eax, 0x41E300
            call eax
        }
    }
    if (kind == SP_CLEAR) {
        p += wsprintfA(msg, "Cleared %d %s Skill %s.", changed,
                       changed == 1 ? "Villager's" : "Villagers'",
                       changed == 1 ? "Preference" : "Preferences");
    } else {
        p += wsprintfA(p, "Set %d %s' Job Preferences.",
                       assigned, assigned == 1 ? "Villager" : "Villagers");
        p = vv4_sp_line(p, "Farming", 0);
        p = vv4_sp_line(p, "Building", 4);
        p = vv4_sp_line(p, "Research", 3);
        p = vv4_sp_line(p, "Healing", 2);
        if (kind == SP_HIGHEST_P) p = vv4_sp_line(p, "Breeding", 1);
        p = vv4_sp_skipped(p, skipped);
    }
    vv4_reset_line(p, repaired);
    MessageBoxA(owner, msg, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    return 1;
}

static int vv4_skill_pref_purchase(int row) {
    return vv4_skill_pref_buy(row == ID_CLEAR_PREFS_ROW ? SP_CLEAR
                              : row == ID_HIGHEST_P_ROW ? SP_HIGHEST_P
                              : SP_HIGHEST_NP);
}

/* Running: classify every eligible villager into granted / already-liking /
   full-slots, and count how many of the granted ones also had a Running
   dislike that will be removed. */
static void vv_scan_running(void) {
    int total = vv_record_total(), i;
    vw_granted = vw_already = vw_full = vw_removed = 0;
    for (i = 0; i < total; ++i) {
        const unsigned char *r = vv_record(i);
        const int *likes;
        int s, has_run = 0, free_slot = 0;
        if (!vv_eligible(r)) continue;
        likes = (const int *)(r + VVW_LIKES_OFFSET);
        for (s = 0; s < VV_LIKE_SLOTS; ++s) {
            if (likes[s] == VV_RUNNING_PREF) has_run = 1;
            else if (likes[s] == -1) free_slot = 1;
        }
        if (has_run) { ++vw_already; continue; }
        if (!free_slot) {
            /* Full Likes: the Like can't be added, but a Running Dislike is
               still cleared (free) -- OFFICIAL edge case counts this villager in
               BOTH "Skipped: already have 3 likes" AND "Removed a dislike". */
            const int *dis = (const int *)(r + VVW_DISLIKES_OFFSET);
            ++vw_full;
            for (s = 0; s < VV_LIKE_SLOTS; ++s) {
                if (dis[s] == VV_RUNNING_PREF) { ++vw_removed; break; }
            }
            continue;
        }
        ++vw_granted;
        {
            const int *dis = (const int *)(r + VVW_DISLIKES_OFFSET);
            for (s = 0; s < VV_LIKE_SLOTS; ++s) {
                if (dis[s] == VV_RUNNING_PREF) { ++vw_removed; break; }
            }
        }
    }
}

/* Mastery: eligible villagers with any skill below 100 are mastered; the rest
   are already fully mastered -- both judged on the skills as they will be once
   their corrupted values are repaired (vv4_skill_repair_bits), and vw_repairs
   counts those values. With write = 1 it also makes the repairs; the confirm
   calls it that way only once the purchase is settled, so Cancel changes
   nothing. */
static void vv_scan_mastery(int write) {
    int total = vv_record_total(), i;
    vw_granted = vw_already = vw_repairs = 0;
    for (i = 0; i < total; ++i) {
        unsigned char *r = vv_record(i);
        if (!vv_eligible(r)) continue;
        vw_repairs += vv4_repair_skills(r, write);
        if (vv4_skills_full_after_repair(r)) ++vw_already; else ++vw_granted;
    }
}

/* Age dry-run: vw_granted = eligible villagers that will be set to 18 (not
   already exactly 18), vw_already = eligible villagers already at 18. */
static void vv_scan_age18(void) {
    int total = vv_record_total(), i;
    vw_granted = vw_already = 0;
    for (i = 0; i < total; ++i) {
        const unsigned char *r = vv_record(i);
        if (!vv_eligible(r)) continue;
        if (*(const int *)(r + VV_DISPLAY_AGE_OFF) == VV_AGE_18) ++vw_already;
        else ++vw_granted;
    }
}

/* Free removal path for Grant Running to All when NO Like can be added anywhere
   (every eligible villager has full Like slots) but some have Running in a
   Dislike slot: clear those Dislikes, no charge. Mirrors the detail Grant
   Running edge case and the OFFICIAL note. */
static void vv4_clear_full_slot_running_dislikes(void) {
    int total = vv_record_total(), i, s;
    for (i = 0; i < total; ++i) {
        unsigned char *r = vv_record(i);
        const int *likes, *dis;
        int has_run = 0, free_slot = 0, has_dis = 0;
        if (!vv_eligible(r)) continue;
        likes = (const int *)(r + VVW_LIKES_OFFSET);
        for (s = 0; s < VV_LIKE_SLOTS; ++s) {
            if (likes[s] == VV_RUNNING_PREF) has_run = 1;
            else if (likes[s] == -1) free_slot = 1;
        }
        if (has_run || free_slot) continue;   /* has/can-add a Running Like */
        dis = (const int *)(r + VVW_DISLIKES_OFFSET);
        for (s = 0; s < VV_LIKE_SLOTS; ++s) {
            if (dis[s] == VV_RUNNING_PREF) { has_dis = 1; break; }
        }
        if (!has_dis) continue;
        {
            void *dislikes = r + VVW_DISLIKES_OFFSET;
            __asm {
                push 38
                mov  ecx, dislikes
                mov  eax, 0x45D1C0
                call eax
            }
        }
    }
}

/* Confirmation shown before charging a village-wide upgrade (OFFICIAL wording).
   Dry-runs first: if nothing would change, report it with no charge and return
   0; otherwise show "Do you want to buy ... ?" and return 1 only on OK.
   Commands not yet converted return 1 (proceed with the old flow). */
int __stdcall ConfirmOriginsVillageWide(int command) {
    if (command == 6) {
        vv_scan_running();
        if (vw_granted == 0) {
            if (vw_removed > 0) {
                /* No Like can be added anywhere, but some full-slot villagers
                   have a Running Dislike -- clear those free (no charge) and
                   report, matching the detail path and the OFFICIAL edge case. */
                char msg[256], line[128];
                vv4_log_free_begin();          /* the dislikes cleared are a change: logged */
                vv4_clear_full_slot_running_dislikes();
                vv4_log_free_end(0, 6);
                wsprintfA(msg, "Removed a Running dislike from %d %s.",
                          vw_removed, vv_villagers(vw_removed));
                if (vw_full) {
                    wsprintfA(line,
                              "\r\n\r\nSkipped %d %s: already have 3 likes.",
                              vw_full, vv_villagers(vw_full));
                    lstrcatA(msg, line);
                }
                lstrcatA(msg, "\r\n\r\nNo tech points have been deducted.");
                MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                            MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
                return 0;
            }
            MessageBoxA(GetForegroundWindow(),
                "Everyone already likes running, or has full Likes slots. "
                "No tech points have been deducted.",
                "Origins Upgrades", MB_OK | MB_ICONWARNING | VV_MB_FRONT);
            return 0;
        }
        if (vv4_buy_prompt(GetForegroundWindow(),
                vvfp_tr("vvfp.origins/vv4_origins_icons.ConfirmOriginsVillageWide.s10", "Grant Running to All Villagers", 0),
                "1,000,000", "Origins Upgrades") != IDOK) {
            return 0;
        }
        vv4_log_confirmed(0, 6);         /* before the payload's writes */
        return 1;
    }
    if (command == 7) {
        vv_scan_mastery(0);
        if (vw_granted == 0) {
            /* Nothing to buy even once repaired: the repair alone is free. */
            char msg[256];
            char *p = msg + wsprintfA(msg,
                "Everyone has already mastered their skills. "
                "No tech points have been deducted.");
            if (vw_repairs > 0) {
                vv4_log_free_begin();      /* the resets are a change: logged */
            }
            vv_scan_mastery(1);
            if (vw_repairs > 0) {
                vv4_log_free_end(0, 7);
            }
            vv4_reset_line(p, vw_repairs);
            MessageBoxA(GetForegroundWindow(), msg,
                "Origins Upgrades", MB_OK | MB_ICONWARNING | VV_MB_FRONT);
            return 0;
        }
        if (vv4_buy_prompt(GetForegroundWindow(),
                vvfp_tr("vvfp.origins/vv4_origins_icons.ConfirmOriginsVillageWide.s11", "Grant Full Mastery to All Villagers", 0),
                "1,000,000", "Origins Upgrades") != IDOK) {
            return 0;
        }
        vv4_log_confirmed(0, 7);         /* before the repair and the payload's writes */
        /* Confirmed: repair before the payload's native writer masters (it
           cannot master a NaN) -- only when the payload will not refuse the
           purchase for want of tech points; a refused one changes nothing
           (vv4_can_afford). The counted result carries the line. */
        if (vv4_can_afford(vvfp_story_price(4, 1000000))) {
            vv_scan_mastery(1);
            g_reset_note = vw_repairs;
        }
        return 1;
    }
    if (command == 8) {
        vv_scan_age18();
        if (vw_granted == 0) {
            MessageBoxA(GetForegroundWindow(),
                "Everyone is already exactly 18. No tech points have been deducted.",
                "Origins Upgrades", MB_OK | MB_ICONWARNING | VV_MB_FRONT);
            return 0;
        }
        if (vv4_buy_prompt(GetForegroundWindow(),
                vvfp_tr("vvfp.origins/vv4_origins_icons.ConfirmOriginsVillageWide.s12", "All Villagers are Exactly 18", 0),
                "1,000,000", "Origins Upgrades") != IDOK) {
            return 0;
        }
        vv4_log_confirmed(0, 8);         /* before the payload's writes */
        return 1;
    }
    return 1;
}

/* Counted result (OFFICIAL wording), using the stored dry-run counts. */
int __stdcall ShowOriginsVillageWideResult(
    int command,
    int granted,
    int already_running_skipped,
    int removed_running_dislike
) {
    char msg[512], line[128];
    (void)granted;
    (void)already_running_skipped;
    (void)removed_running_dislike;
    if (command >= 6 && command <= 8) {
        vv4_log_villagers_changed(0, command);   /* the payload's village-wide walk has run */
    }
    if (command == 6) {
        wsprintfA(msg, "Granted Running to %d %s.",
                  vw_granted, vv_villagers(vw_granted));
        if (vw_removed) {
            wsprintfA(line, "\r\n\r\nRemoved a Running dislike from %d %s.",
                      vw_removed, vv_villagers(vw_removed));
            lstrcatA(msg, line);
        }
        if (vw_already) {
            wsprintfA(line, "\r\n\r\nSkipped %d %s: already like Running.",
                      vw_already, vv_villagers(vw_already));
            lstrcatA(msg, line);
        }
        if (vw_full) {
            wsprintfA(line, "\r\n\r\nSkipped %d %s: already have 3 likes.",
                      vw_full, vv_villagers(vw_full));
            lstrcatA(msg, line);
        }
        MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    } else if (command == 7) {
        wsprintfA(msg, "Granted Full Mastery to %d %s.",
                  vw_granted, vv_villagers(vw_granted));
        if (vw_already) {
            wsprintfA(line, "\r\n\r\nSkipped %d %s: already fully mastered.",
                      vw_already, vv_villagers(vw_already));
            lstrcatA(msg, line);
        }
        vv4_reset_line(msg + lstrlenA(msg), g_reset_note);
        g_reset_note = 0;
        MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    } else if (command == 8) {
        wsprintfA(msg, "Set %d %s to Age 18.",
                  vw_granted, vv_villagers(vw_granted));
        if (vw_already) {
            wsprintfA(line, "\r\n\r\nSkipped %d %s: already exactly 18.",
                      vw_already, vv_villagers(vw_already));
            lstrcatA(msg, line);
        }
        MessageBoxA(GetForegroundWindow(), msg, "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | VV_MB_FRONT);
    }
    return 0;
}
