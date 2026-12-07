#define WIN32_LEAN_AND_MEAN
/* The Golden Child may change sex: his draws stay a boy's (native/shared/sex_change.h, option 1). */
#define VV_SEX_GC_OPTION1 1
#include <windows.h>
#include <shlobj.h>   /* SHGetFolderPathA / CSIDL_PERSONAL (mask sidecar path) */
#include <string.h>   /* strrchr / memcpy for the sidecar */
#include "vv1_mask_distribute.h"  /* Change Appearance for All distribution modes */
#include "vv1_head_buckets.h"     /* head-index buckets by hair colour (Heads override) */
#include "../shared/sidecar_io.h" /* atomic mask-sidecar publish; invalid files set aside */
#include "../shared/story_bridge.h" /* Story / Cheat Upgrades: free upgrades, Pick Island Event */
#include "../shared/vvfp_dialog_kit.h" /* resizable dialogs (min / max), v1.35.80 */
#include "../shared/equal_division.h" /* Equal Division of Labor: seats by skill progress */
#include "../shared/skill_repair.h" /* reset obviously corrupted (out-of-range) skills */
#include "../shared/cause_bridge.h"  /* Cause of Death: graves and the Deaths log */
#include "../shared/game_save_slot.h" /* the slot the game itself saves to */
#include "../shared/crosscheck_bridge.h" /* the cross-check: silent at load, asked only at the quit */
#include "../shared/orphan_masks.h"  /* the cross-check's orphan mask entries */
#include "../shared/appearance_log.h" /* "Appearance changed" records in the Births and Conceptions log */
#include "../shared/mask_follow.h"   /* masks follow their villagers through a reload */
#include "../shared/foreign_sidecar.h" /* another village's file is never replaced */
#include "../shared/data_subfolder.h" /* each kind of data file in its own folder */
#include "../shared/vv1_grey_hair.h"  /* Grey Hair at 55: the picker previews a grey head */
#include "../shared/head_look.h"      /* Change Appearance's head look: Auto, Young or Old */
#include "../shared/skin_tone_preview.h" /* Change Appearance's "Skin tone" row ("VVFP Skin Tones.dll") */
#include "../shared/original_look.h"  /* Change Appearance's Reset to original */
#include "../shared/appearance_extras.h" /* Change Appearance's Undo, Reset and Random buttons */
#include "../shared/vvfp_translate.h" /* the drawn labels in the player's language, by key */

/* Every box this companion shows may hold a translation (UTF-8 with a Unicode companion in): shown as
   UTF-16, never read in the ANSI code page (native/shared/vvfp_translate.h).  A test harness that stands its own
   MessageBoxA in keeps it. */
#ifndef MessageBoxA
#define MessageBoxA vvfp_message_box
#endif
#include "../shared/villager_rekey.h" /* the pair a sex change leaves, read with the file */
#include "../shared/sex_change.h"     /* a villager's sex changed: the masks follow them */
#include "../shared/sex_change_ui.h"  /* Change Appearance's "Change sex..." button */

/* Which game this file is compiled for, for the Story / Cheat Upgrades
   companion.  The Lost Children's companion includes this file and sets 2.
   Every export below is A New Home's own and sits under VV_STORY_GAME == 1:
   The Lost Children's executable resolves only the ShowVV2* / ApplyVV2* /
   GateVV2* / ConfirmVV2Upgrade / Vv2* names its own source defines (and
   ShowVV2AppearanceForAll by ordinal 100), so building these into its
   companion would only ship unreachable entries.
   A New Home's exports come only from vv1_origins_icons.def, under the names
   the executable's stubs pass to GetProcAddress.  Nothing here is
   __declspec(dllexport): that would add a decorated "_Name@N" twin of each
   export that nothing resolves.  Vv1MaskApplyDistribution is called only by
   Change Appearance for All inside this DLL, so it is not exported. */
#ifndef VV_STORY_GAME
#define VV_STORY_GAME 1
#endif

#ifndef VV_AGE_OFFSET
#define VV_AGE_OFFSET 0x348
#endif
/* NOTE: these five names follow the Details screen's display order, but
   VV1 STORES its skills in a different order -- 0x3BC is Breeding,
   0x3C4 is Farming (measured against the running game).  Every use
   below requires all five to equal 100, so the mismatch changes no
   behaviour and the names are left as they are rather than renamed
   across VV1, VV2 and VV4 on VV1's evidence alone.  They should be
   corrected once each game's own order has been verified. */
#ifndef VV_SKILL_FARMING_OFFSET
#define VV_SKILL_FARMING_OFFSET 0x3BC
#endif
#ifndef VV_SKILL_BUILDING_OFFSET
#define VV_SKILL_BUILDING_OFFSET 0x3C0
#endif
#ifndef VV_SKILL_RESEARCH_OFFSET
#define VV_SKILL_RESEARCH_OFFSET 0x3C4
#endif
#ifndef VV_SKILL_HEALING_OFFSET
#define VV_SKILL_HEALING_OFFSET 0x3C8
#endif
#ifndef VV_SKILL_PARENTING_OFFSET
#define VV_SKILL_PARENTING_OFFSET 0x3CC
#endif
#ifndef VV_LIKES_OFFSET
#define VV_LIKES_OFFSET 0x398
#endif
#ifndef VV_DISLIKES_OFFSET
#define VV_DISLIKES_OFFSET 0x3A8
#endif
#ifndef VV_LIKE_SLOT_COUNT
#define VV_LIKE_SLOT_COUNT 4
#endif
#ifndef VV_ALREADY_LIKES_TEXT
#define VV_ALREADY_LIKES_TEXT "Already 4 likes."
#endif
#ifndef VV_HEAD_OFFSET
#define VV_HEAD_OFFSET 0x360
#endif
#ifndef VV_CLOTHING_OFFSET
#define VV_CLOTHING_OFFSET 0x364
#endif
#ifndef VV_GENDER_OFFSET
#define VV_GENDER_OFFSET 0x350
#endif
#ifndef VV_GENDER_MALE
#define VV_GENDER_MALE 1
#endif
/* Purely cosmetic mask overlay choice (0 = none, 1..5 = mask variant).

   Deliberately NOT the native nursing-baby-icon flag at +0x29 -- that byte
   is real per-villager gameplay state (a genuinely nursing mother already
   has it set), so reusing it would either double-draw over her real baby
   icon or silently steal it. The render hook is additive and never reads or
   writes +0x29/+0x2A/+0x344.

   Where the choice actually lives is documented on VV_MASK_TABLE below: not
   in the villager record at all. */
#ifndef VV_MASK_COUNT
#define VV_MASK_COUNT 6
#endif

/* The chosen mask is NOT stored in the villager record. Two record bytes were
   tried and both proved occupied by the engine in ways a static displacement
   scan cannot see: +0x374 was inside the villager NAME buffer (names are
   written by bulk string copies, so nothing "references" the byte -- it was
   silently renaming villagers), and +0x3D4 is written by the save-LOAD path
   (all-zero across a 40-villager sample, but 14 of a real save's 210
   villagers had non-zero values on a fresh load with no mask ever set).
   A scan of all 211 records found no run of >=4 always-zero bytes, and every
   always-zero byte is the high byte of a dword holding a small value.

   So the selection lives in a table the PATCH owns, in its appended .vv1md
   R/W section: 256
   villagers, one nibble each. The engine cannot touch it, so no amount of
   save/load or villager churn can corrupt game state through it, and the
   worst possible failure is a cosmetic stale entry.

   Keyed by record INDEX -- the same key the render hook uses, which it forms
   exactly as the engine does at 0x437798 (manager + index*0x3D8). The dialog
   only holds a record POINTER, so it converts back using the villager-array
   base the render hook stashes every frame. Every conversion is fully
   validated; anything unexpected fails closed to "no mask", never a write. */
/* Mask scratch now lives in the exe's dedicated appended R/W section .vv1md
   (base 0x00491000), NOT the borrowed .data BSS tail (owner: no shared caves).
   These MUST match DATA_SCRATCH_BASE_VA + the same offsets in the build script:
   TABLE = base+0x00, MANAGER = base+0x98, SAVE_SLOT = base+0x1F4,
   BIRTH_DIRTY = base+0x1FC. */
#define VV_MASK_SCRATCH_BASE 0x00491000u
#define VV_MASK_TABLE ((unsigned char *)(VV_MASK_SCRATCH_BASE + 0x00))   /* .vv1md R/W */
#define VV_MASK_MANAGER (*(unsigned char **)(VV_MASK_SCRATCH_BASE + 0x98)) /* .vv1md R/W */
#define VV_MASK_SAVE_SLOT (*(unsigned int *)(VV_MASK_SCRATCH_BASE + 0x1F4)) /* .vv1md R/W; 1..5, 0 = fail closed */
#define VV_MASK_BIRTH_DIRTY (*(unsigned char *)(VV_MASK_SCRATCH_BASE + 0x1FC)) /* .vv1md R/W; newborn clear needs sidecar retry */
#define VV_RECORD_STRIDE 0x3D8
#define VV_MASK_SLOTS 256
#define VV_MASK_TABLE_BYTES (VV_MASK_SLOTS / 2)
#define VV_MASK_FIRST_SAVE_SLOT 1
#define VV_MASK_LAST_SAVE_SLOT 5
#define VV_OCCUPIED_OFFSET 0x28  /* record[+0x28] == 1 when the slot is a live
                                    villager (the compositor's own occupied
                                    check at 0x4377a5: cmp byte[+0x28],1). */

static int vv1_mask_index(unsigned char *villager) {
    unsigned char *base = VV_MASK_MANAGER;
    size_t delta;
    size_t index;
    if (base == NULL || villager == NULL || villager < base) {
        return -1;  /* engine not running yet, or a pointer we don't own */
    }
    delta = (size_t)(villager - base);
    if (delta % VV_RECORD_STRIDE != 0) {
        return -1;  /* not a record boundary -- refuse rather than guess */
    }
    index = delta / VV_RECORD_STRIDE;
    if (index >= VV_MASK_SLOTS) {
        return -1;
    }
    return (int)index;
}

static int vv1_mask_current_slot(void);
static int vv1_mask_prepare_slot(void);

static unsigned char vv1_mask_get(unsigned char *villager) {
    int index = vv1_mask_index(villager);
    unsigned char packed;
    unsigned char value;
    if (!vv1_mask_prepare_slot() || index < 0) {
        return 0;
    }
    packed = VV_MASK_TABLE[index >> 1];
    value = (index & 1)
        ? (unsigned char)(packed >> 4)
        : (unsigned char)(packed & 0x0F);
    /* Sidecars are external, user-writable input.  A corrupt high nibble
       must never become an atlas row or picker choice; treat it as None at
       the single accessor boundary shared by Details and Change Appearance. */
    return (value < VV_MASK_COUNT) ? value : 0;
}

static void vv1_mask_set(unsigned char *villager, unsigned char value) {
    int index = vv1_mask_index(villager);
    unsigned char *slot;
    if (!vv1_mask_prepare_slot() || index < 0 || value >= VV_MASK_COUNT) {
        return;
    }
    slot = &VV_MASK_TABLE[index >> 1];
    *slot = (index & 1)
        ? (unsigned char)((*slot & 0x0F) | (value << 4))
        : (unsigned char)((*slot & 0xF0) | value);
}

/* Per-slot "has this slot ever been seen occupied" latch (DLL BSS, zeroed at
   load). The sweep may only clear a slot that was seen ALIVE and is now free --
   never a slot that has simply not loaded yet. */
static unsigned char vv1_mask_seen_alive[VV_MASK_SLOTS];

/* The sidecar is keyed by the game's numbered save slot.  This is deliberately
   kept in the DLL rather than inferred from villager fingerprints: two save
   slots can contain identical villagers, and a fingerprint is not a save
   identity.  -1 means no slot has been loaded in this process yet. */
static int vv1_mask_loaded_slot = -1;

/* The game's own current slot first (its save manager,
   native/shared/game_save_slot.h), then the slot the exe's save-path stub
   captured.  The stub alone was wrong for the first village of a fresh save
   folder: the game lists slots 1..5 by reading them, so the stub held 5 and
   that village's masks went to "Village Masks - Save 5.dat" until its first
   save.  The stub's value stays the fallback for the moment before the save
   manager exists (and for the native harnesses). */
static int vv1_mask_current_slot(void) {
    unsigned int slot = VV_MASK_SAVE_SLOT;
    if (slot < VV_MASK_FIRST_SAVE_SLOT || slot > VV_MASK_LAST_SAVE_SLOT) {
        slot = 0;  /* slot zero, invalid values, and a not-yet-captured slot */
    }
    return vv_current_save_slot(VV_STORY_GAME, (int)slot);
}

static void vv1_mask_forget_loaded(void);

static void vv1_mask_clear_state(void) {
    memset(VV_MASK_TABLE, 0, VV_MASK_TABLE_BYTES);
    memset(vv1_mask_seen_alive, 0, sizeof(vv1_mask_seen_alive));
    VV_MASK_BIRTH_DIRTY = 0;
    vv1_mask_forget_loaded();
}

/* Synchronize the DLL's latches with the executable-captured slot.  The exe
   hook resets its restore latch and frame scratch whenever the slot changes;
   this handles the DLL-owned table/latch half before sidecar bytes are used. */
static int vv1_mask_prepare_slot(void) {
    int slot = vv1_mask_current_slot();
    if (slot != vv1_mask_loaded_slot) {
        vv1_mask_clear_state();
        vv1_mask_loaded_slot = slot;
    }
    return slot;
}

/* Slot-reuse guard. The mask table is keyed by record INDEX, so if a masked
   villager dies and a NEW villager is later born into the same record slot,
   the newcomer would inherit the dead villager's mask. Rather than a
   collidable fingerprint (villagers can share names/ages/stats by luck, and
   their skills/likes are mutated by upgrades), this clears a table entry whose
   record slot has gone free.

   CRITICAL (VV2 lesson): only clear a slot that was SEEN alive at least once
   and is now free -- do NOT clear a slot that has never loaded yet. The sidecar
   restore runs at startup, BEFORE the .ldw populates the villager array, so at
   that point every record reads occupied!=1; the old unconditional sweep wiped
   every just-restored mask right there, which is why masks vanished on reload
   and only came back when Change Appearance reloaded the sidecar with the
   village already live. Latching on seen-alive makes the startup sweep a no-op
   (nothing has been seen alive yet) while still clearing genuinely dead slots
   once the village is running. Fail-safe when the engine isn't up (base 0). */
static int vv1_mask_sweep_dead(void) {
    unsigned char *base = VV_MASK_MANAGER;
    int index, cleared = 0;
    if (base == NULL) {
        return 0;  /* engine not up yet -> the 256 records aren't mapped */
    }
    for (index = 0; index < VV_MASK_SLOTS; index++) {
        unsigned char *rec = base + (size_t)index * VV_RECORD_STRIDE;
        unsigned char *slot;
        unsigned char before;
        if (rec[VV_OCCUPIED_OFFSET] == 1) {
            vv1_mask_seen_alive[index] = 1;  /* latch: this slot IS a real villager */
            continue;                        /* live villager -> keep its mask */
        }
        if (!vv1_mask_seen_alive[index]) {
            continue;  /* never loaded yet (e.g. startup restore) -> DON'T wipe */
        }
        slot = &VV_MASK_TABLE[index >> 1];
        before = *slot;
        *slot = (index & 1)
            ? (unsigned char)(*slot & 0x0F)
            : (unsigned char)(*slot & 0xF0);
        if (*slot != before) {
            cleared++;  /* this dead slot actually held a mask */
        }
    }
    return cleared;  /* caller persists so the cleared state survives a restart */
}

/* --- Mask sidecar persistence -------------------------------------------
   The mask table (VV_MASK_TABLE, 128 bytes in .data) is patch-owned memory
   and is NEVER written into the villager record or the game's .ldw save --
   that is the safest option for a purely cosmetic overlay, because a bug in
   the mask code can then never corrupt a real village. To survive quitting
   the game, the table is mirrored to a small sidecar file that lives NEXT TO
   the save, inside the game's own per-exe save folder:

       <My Documents>\LDW\<exe basename>\vv1_masks_<slot>.dat

   Format (little-endian): 4-byte magic 'VM01' + the raw 128 table bytes.
   Keyed by save slot first, then villager record INDEX, the same key the
   render hook and picker use.  Slot zero and every value outside the exact
   five numbered game slots fail closed and never touch a sidecar.

   Fail-closed for invalid persistence: any failure (no Documents folder,
   missing file, short read, wrong magic, unmapped table) leaves the in-memory
   table empty, so the worst case is "masks not restored" -- never a crash and
   never a damaged save. File I/O is deliberately NOT done from DllMain (that
   runs under the loader lock, where SHGetFolderPath/CreateFile can deadlock);
   it happens from Vv1MaskRestore (called by the exe at startup, outside the
   lock) and from the picker's own open/commit handlers. */
#define VV_MASK_SIDECAR_MAGIC 0x31304D56u  /* 'V' 'M' '0' '1' */
/* 'VM02' (this build): the same table followed by the IDENTITY of the
   villager in each of the 256 records when it was written (name, gender and
   the family scalar +0x36C -- the identity the parentage sidecar uses).  A
   New Home loads a save packed into records 0, 1, 2, ...: after a death and
   a reload everyone behind it is in a lower record, and a 'VM01' table --
   record indexes and nothing else -- put each mask on whoever now sat at its
   old record.  With the identities each mask is moved to its villager
   (vv1_mask_follow_loaded).  A 'VM01' file cannot be followed (it never said
   who held each record); it is read as before and written back as 'VM02'
   once the village is up, so it follows from the next reload on. */
#define VV_MASK_SIDECAR_MAGIC_V2 0x32304D56u  /* 'V' 'M' '0' '2' */
#define VV_MASK_NAME_OFFSET 0x370
#define VV_MASK_NAME_BYTES 0x1C
#define VV_MASK_SCALAR_OFFSET 0x36C

/* The identity stored with each table entry in a 'VM02' file, and the table
   as that file held it: the follow works from these, not from the live
   table, because the game's own newborn clear (a birth during the catch-up
   that runs on load, before the first frame) writes the live table by the
   NEW record numbers while it still holds the old layout. */
static unsigned int vv1_mask_file_roster[VV_MASK_SLOTS];
static unsigned char vv1_mask_file_table[VV_MASK_TABLE_BYTES];
static int vv1_mask_follow_pending;   /* a 'VM02' table waits for its village to follow */
/* The identities the file was last written with (vv1_mask_sidecar_save).
   Kept current on every roster change (vv1_mask_roster_current): a
   villager renamed and never written again would be followed on the next
   load by their OLD name -- found nowhere, and the mask dropped. */
static unsigned int vv1_mask_written[VV_MASK_SLOTS];
static int vv1_mask_written_known;
static int vv1_mask_rewrite_pending;  /* a 'VM01' table waits to be written back as 'VM02' */
/* The identity each entry was stored with, noted by the load's follow
   (orphan_masks.h, vv_om_track): the file's roster says 0 for a record
   nobody held, so an entry left on a record that is empty now keeps the
   identity it came with only here.  0 = none (a 'VM01' file has none). */
static unsigned int vv1_mask_id[VV_MASK_SLOTS];
/* The loaded file's roster shares nobody with the villagers on screen: it is
   another village's -- or the village about to load into this slot, while the
   title screen still shows the founders the startup slot list seeded (the
   owner's v1.35.67 parents loss, native/shared/foreign_sidecar.h).  The follow
   waits, and the file is never replaced by what is on screen. */
static int vv1_mask_foreign;

static unsigned int vv1_mask_identity(const unsigned char *rec) {
    unsigned int h = 2166136261u;
    int k;
    for (k = 0; k < VV_MASK_NAME_BYTES && rec[VV_MASK_NAME_OFFSET + k]; ++k) {
        h = (h ^ rec[VV_MASK_NAME_OFFSET + k]) * 16777619u;
    }
    h = (h ^ 0xFFu) * 16777619u;
    for (k = 0; k < 4; ++k) {
        h = (h ^ rec[VV_GENDER_OFFSET + k]) * 16777619u;
    }
    for (k = 0; k < 4; ++k) {
        h = (h ^ rec[VV_MASK_SCALAR_OFFSET + k]) * 16777619u;
    }
    return h ? h : 1u;
}

/* The identity of each occupied record now; returns how many are occupied
   (0: no village on screen yet). */
static int vv1_mask_live_roster(unsigned int *out) {
    unsigned char *base = VV_MASK_MANAGER;
    int i, n = 0;
    for (i = 0; i < VV_MASK_SLOTS; ++i) {
        out[i] = 0;
    }
    if (base == NULL) {
        return 0;
    }
    for (i = 0; i < VV_MASK_SLOTS; ++i) {
        const unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] == 1) {
            out[i] = vv1_mask_identity(rec);
            ++n;
        }
    }
    return n;
}

/* A SEX CHANGE (native/shared/sex_change.h): the identity holds the sex.  The records, for the slot's
   "Sex Changes" log and the pair a change leaves (villager_rekey.h). */
static const unsigned char *vv1_mask_record_at(int index) {
    unsigned char *base = VV_MASK_MANAGER;
    return base != NULL && index >= 0 && index < VV_MASK_SLOTS ? base + (size_t)index * VV_RECORD_STRIDE : NULL;
}

static int vv1_mask_record_present(const unsigned char *rec) {
    return rec[VV_OCCUPIED_OFFSET] == 1;
}

/* The live roster the slot's log was last read against (0: not since the file was read). */
static unsigned int vv1_mask_log_roster;

/* Before the loaded table follows its villagers: a villager the slot's log names whose sex the save and
   the file tell differently (the save not saved after the change) is read as who they are now -- each
   identity the file keeps for them, by the log's pairs and those a change in this session left.  Read
   again only when the villagers on screen are others (the title screen's founders, then the village). */
static void vv1_mask_sex_log(int slot, const unsigned int *live) {
    unsigned int h = 2166136261u;
    int i;
    for (i = 0; i < VV_MASK_SLOTS; ++i) {
        h = (h ^ live[i]) * 16777619u;
    }
    h = h ? h : 1u;
    if (h == vv1_mask_log_roster) {
        return;
    }
    vv1_mask_log_roster = h;
    (void)vv_sex_log_note(1, slot, VV_MASK_SLOTS, vv1_mask_record_at, vv1_mask_record_present,
                          vv1_mask_identity);
    (void)vv_rekey_apply(slot, vv1_mask_file_roster, VV_MASK_SLOTS);
}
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

static int vv1_mask_sidecar_path(char *out, size_t n, int slot) {
    char docs[MAX_PATH];
    char exe[MAX_PATH];
    char *base;
    char *dot;
    DWORD exelen;
    if (slot < VV_MASK_FIRST_SAVE_SLOT || slot > VV_MASK_LAST_SAVE_SLOT) {
        return 0;
    }
    if (FAILED(SHGetFolderPathA(NULL, CSIDL_PERSONAL, NULL, 0, docs))) {
        return 0;
    }
    /* Reject a truncated path: GetModuleFileNameA returns nSize when the real
       path is >= the buffer, and on some Windows versions leaves it without a
       NUL terminator, so `== 0` alone would let a truncated/unterminated `exe`
       through. Fail open (masks just aren't persisted) rather than parse it. */
    exelen = GetModuleFileNameA(NULL, exe, MAX_PATH);
    if (exelen == 0 || exelen >= MAX_PATH) {
        return 0;
    }
    base = strrchr(exe, '\\');
    base = base ? base + 1 : exe;
    dot = strrchr(base, '.');
    if (dot != NULL) {
        *dot = '\0';  /* strip ".exe" -> the save-folder basename */
    }
    /* Make sure the folder chain exists (the game normally makes it already;
       CreateDirectory is a harmless no-op when it does). wsprintfA (user32,
       already linked) is used instead of the CRT's snprintf because this DLL
       links without the CRT -- but wsprintfA takes no destination-size bound
       (it caps only at its own 1024-byte scratch), so a redirected Documents
       folder or a long exe basename could make the longest of these formats
       overrun the caller's `out` buffer. Bound it here against `n`: the final
       "<docs>\LDW\<base>\vv1_masks_5.dat" is the longest string written, so if
       that (plus NUL) doesn't fit, fail open (return 0 -> masks simply aren't
       persisted, never a stack smash). Reserve a conservative 32-byte suffix
       budget for the slot and extension rather than hand-counting it. */
    if ((size_t)lstrlenA(docs) + (size_t)lstrlenA(base)
            + sizeof("\\LDW\\\\" VV_DATA_FOLDER
                     "\\Virtual Villagers 1 Village Masks - Save 0.dat") > n) {
        return 0;
    }
    wsprintfA(out, "%s\\LDW", docs);
    CreateDirectoryA(out, NULL);
    wsprintfA(out, "%s\\LDW\\%s", docs, base);
    CreateDirectoryA(out, NULL);
    /* The data files now live in their own clearly named folder rather
       than loose beside the .ldw saves, so create that component too. */
    wsprintfA(out, "%s\\LDW\\%s\\" VV_DATA_FOLDER, docs, base);
    CreateDirectoryA(out, NULL);
    /* ...and the masks have a folder of their own inside it, "Village
       Masks". A file an older build left loose in the Data folder is moved
       in on the way (native/shared/data_subfolder.h); if it will not move,
       the loose file is the one read and written, so nothing is shadowed. */
    {
        char name[64];
        wsprintfA(name, "Virtual Villagers 1 Village Masks - Save %u.dat", (unsigned int)slot);
        if (!vv_data_file_path(out, (int)n, VV_DATA_SUB_MASKS, name, VV_DATA_RESERVE)) {
            return 0;
        }
    }
    /* A player upgrading from a build that wrote the loose name still
       has their state under it; move it into place so it is not lost. */
    /* A legacy file that exists and will not move means the masks
       are still under the old name. Refuse rather than hand back a
       path to a file that does not exist: an empty table published
       there would overwrite them for good. Found in review. */
    if (!vv_migrate_legacy_sidecar(out, "vv1_masks_", docs, base, slot)) {
        return 0;
    }
    return 1;
}

/* The load/publish gate for the mask sidecar (native/shared/sidecar_io.h).
   Keyed by save slot.  A write is allowed only after this slot's file was
   loaded, found missing, or -- when present but invalid -- moved aside; a
   file that exists but cannot be opened is never written over. */
static vv_sidecar_gate vv1_mask_gate;

static int vv1_mask_sidecar_valid(const unsigned char *data, DWORD len,
                                  void *ctx) {
    unsigned int magic;
    (void)ctx;
    if (len < sizeof(magic) + VV_MASK_TABLE_BYTES) {
        return 0;
    }
    memcpy(&magic, data, sizeof(magic));
    if (magic == VV_MASK_SIDECAR_MAGIC_V2) {
        return len >= sizeof(magic) + VV_MASK_TABLE_BYTES + sizeof(vv1_mask_file_roster);
    }
    return magic == VV_MASK_SIDECAR_MAGIC;
}

/* The roster the file is written with (orphan_masks.h,
   vv_om_roster_to_write): who holds each record, and on an empty record
   whose mask belongs to an identity several villagers carry, that identity.
   Returns how many records are occupied (0: no village on screen). */
static int vv1_mask_roster_to_write(unsigned int *out) {
    static unsigned int live[VV_MASK_SLOTS];
    static unsigned char value[VV_MASK_SLOTS];
    int i, n = vv1_mask_live_roster(live);
    for (i = 0; i < VV_MASK_SLOTS; ++i) {
        unsigned char packed = VV_MASK_TABLE[i >> 1];
        value[i] = (unsigned char)((i & 1) ? packed >> 4 : packed & 0x0F);
    }
    vv_om_roster_to_write(VV_MASK_SLOTS, live, value, vv1_mask_id, out);
    return n;
}

static int vv1_mask_sidecar_save(void) {
    char path[MAX_PATH];
    unsigned int magic = VV_MASK_SIDECAR_MAGIC_V2;
    static unsigned int roster[VV_MASK_SLOTS];
    const void *parts[3];
    DWORD sizes[3];
    int slot = vv1_mask_prepare_slot();
    /* NEVER BEFORE THE LOAD SETTLED.  A slot whose file has not been read,
       or is present but could not be opened, still holds the player's masks
       on disk while this table is empty; publishing now would replace them.
       Checked before the path is built so a blocked slot costs no I/O. */
    if (!slot || !vv_sidecar_gate_ready(&vv1_mask_gate, slot)
        || !vv1_mask_sidecar_path(path, sizeof(path), slot)) {
        return 0;
    }
    /* Written to "<path>.tmp", every write checked, flushed, then moved over
       the published file -- which stays byte-for-byte intact on any failure. */
    /* NEVER BEFORE THE FOLLOW.  Until the loaded table has been moved to its
       villagers, the records it would be stored against are the wrong ones. */
    if (vv1_mask_follow_pending) {
        if (!vv1_mask_foreign) {
            return 0;
        }
        /* The file is another village's (vv1_mask_follow_loaded).  An empty
           table is never written over it -- the village it belongs to may yet
           load into this slot -- and a table the player has put a mask in is
           this village's: the old file is moved aside below, never replaced. */
        if (!vv_table_any(VV_MASK_TABLE, VV_MASK_TABLE_BYTES)) {
            return 1;
        }
        vv1_mask_follow_pending = 0;
    }
    /* Who holds each record: records do not move during play (only a load
       packs them), so this is the identity every entry belongs to.  With no
       village on screen the identities are not known, and nothing is written
       that could not be followed.  (An empty record keeps the identity of an
       ambiguous mask left on it: vv1_mask_roster_to_write.) */
    if (vv1_mask_roster_to_write(roster) == 0) {
        return 0;
    }
    parts[0] = &magic;
    sizes[0] = sizeof(magic);
    parts[1] = VV_MASK_TABLE;
    sizes[1] = VV_MASK_TABLE_BYTES;
    parts[2] = roster;
    sizes[2] = sizeof(roster);
    if (vv1_mask_foreign) {
        if (!vv_foreign_set_aside(path)) {
            return 0;             /* it will not move: nothing is written over it */
        }
        vv1_mask_foreign = 0;
    }
    if (!vv_sidecar_publish(&vv1_mask_gate, path, parts, sizes, 3)) {
        return 0;
    }
    memcpy(vv1_mask_written, roster, sizeof(roster));
    vv1_mask_written_known = 1;
    return 1;
}

/* KEEP THE FILE'S ROSTER CURRENT (Codex, #516).  Records do not move during
   play, but who is in them is written only when the table is: a villager
   the player renames keeps their mask on screen, yet the file still names
   them by their old name, and the next load's follow looks for that name,
   finds nobody and drops the mask.  So any change to the roster -- a
   rename, a birth, a death -- is written while there are masks to lose. */
static void vv1_mask_roster_current(void) {
    static unsigned int live[VV_MASK_SLOTS];
    int i, any = 0;
    if (!vv1_mask_written_known || vv1_mask_follow_pending) {
        return;
    }
    for (i = 0; i < VV_MASK_TABLE_BYTES; ++i) {
        any |= VV_MASK_TABLE[i] != 0;
    }
    if (!any || vv1_mask_roster_to_write(live) == 0
        || memcmp(live, vv1_mask_written, sizeof(live)) == 0) {
        return;
    }
    vv1_mask_sidecar_save();
}

/* Move the loaded table to the villagers' records now, once the village is
   on screen (native/shared/mask_follow.h).  Works from the file's own table
   and identities (see vv1_mask_file_table).  Then writes the table back --
   'VM02', against the records as they are now.  A 'VM01' table has nothing
   to follow by and is only written back.  Returns 1 when it ran. */
/* A slot change: the loaded table and its identities belong to another
   village. */
static void vv1_mask_forget_loaded(void) {
    vv1_mask_follow_pending = 0;
    vv1_mask_rewrite_pending = 0;
    vv1_mask_foreign = 0;
    memset(vv1_mask_id, 0, sizeof(vv1_mask_id));
}

static int vv1_mask_follow_loaded(void) {
    static unsigned int live[VV_MASK_SLOTS];
    static unsigned char value[VV_MASK_SLOTS], moved[VV_MASK_SLOTS];
    static unsigned int moved_id[VV_MASK_SLOTS];
    int i;
    if (!vv1_mask_follow_pending && !vv1_mask_rewrite_pending) {
        return 0;
    }
    if (vv1_mask_live_roster(live) == 0) {
        return 0;                       /* no village yet: wait */
    }
    if (vv1_mask_follow_pending) {
        vv1_mask_sex_log(vv1_mask_loaded_slot, live);
    }
    if (vv1_mask_follow_pending && vv_roster_shares(VV_MASK_SLOTS, vv1_mask_file_roster, live) == 0) {
        /* Nobody on screen is in the file: not the file's village (yet).
           Followed now, every mask would be dropped and the empty table
           written over the file -- at the title screen, against the founders
           the slot list seeded, before the village chosen there loads. */
        vv1_mask_foreign = 1;
        return 0;
    }
    vv1_mask_foreign = 0;
    if (vv1_mask_follow_pending) {
        for (i = 0; i < VV_MASK_SLOTS; ++i) {
            unsigned char packed = vv1_mask_file_table[i >> 1];
            value[i] = (unsigned char)((i & 1) ? packed >> 4 : packed & 0x0F);
        }
        vv_mask_follow(VV_MASK_SLOTS, value, vv1_mask_file_roster, vv1_mask_file_roster, live, 0, moved, moved_id);
        memset(vv1_mask_id, 0, sizeof(vv1_mask_id));
        vv_om_track(VV_MASK_SLOTS, moved, moved_id, vv1_mask_id);
        memset(VV_MASK_TABLE, 0, VV_MASK_TABLE_BYTES);
        for (i = 0; i < VV_MASK_SLOTS; ++i) {
            VV_MASK_TABLE[i >> 1] |= (unsigned char)((i & 1) ? moved[i] << 4 : moved[i]);
        }
        vv1_mask_follow_pending = 0;
    }
    if (vv1_mask_sidecar_save()) {
        vv1_mask_rewrite_pending = 0;
    }
    return 1;
}

static void vv1_mask_sidecar_load(void) {
    char path[MAX_PATH];
    DWORD got;
    unsigned char buf[sizeof(unsigned int) + VV_MASK_TABLE_BYTES + sizeof(vv1_mask_file_roster)];
    int slot = vv1_mask_prepare_slot();
    /* Missing, malformed, or unreadable sidecars must not leave a previous
       slot's in-memory choices visible. Slot changes already clear this in
       vv1_mask_prepare_slot; clearing here also makes a same-slot re-open
       deterministic and fail closed. */
    memset(VV_MASK_TABLE, 0, VV_MASK_TABLE_BYTES);
    if (!slot) {
        return;
    }
    vv_sidecar_gate_bind(&vv1_mask_gate, slot);
    if (vv_sidecar_gate_throttled(&vv1_mask_gate)) {
        return;  /* blocked a moment ago: retried by Vv1MaskTick later */
    }
    if (!vv1_mask_sidecar_path(path, sizeof(path), slot)) {
        /* A legacy file that would not migrate: the masks are still on disk
           under the old name, so nothing may be published over them yet. */
        vv_sidecar_gate_block(&vv1_mask_gate);
        return;
    }
    /* Only a truly missing file starts empty.  A present-but-invalid one is
       moved aside first; an unopenable one leaves the gate blocked. */
    if (vv_sidecar_load(&vv1_mask_gate, path, buf, sizeof(buf), &got,
                        vv1_mask_sidecar_valid, NULL) == VV_SIDECAR_LOAD_VALID) {
        int swept;
        unsigned int magic;
        memcpy(&magic, buf, sizeof(magic));
        vv1_mask_foreign = 0;
        if (magic != VV_MASK_SIDECAR_MAGIC_V2) {
            /* A 'VM01' table is kept by record and nothing else; a 'VM02' one
               stays out of the live table until vv1_mask_follow_loaded has
               moved it to its villagers -- on whoever happens to sit at its
               old records it is wrong, and an edit or the newborn clear would
               mix the two. */
            memcpy(VV_MASK_TABLE, buf + sizeof(unsigned int), VV_MASK_TABLE_BYTES);
        }
        if (magic == VV_MASK_SIDECAR_MAGIC_V2) {
            memcpy(vv1_mask_file_table, buf + sizeof(unsigned int), VV_MASK_TABLE_BYTES);
            memcpy(vv1_mask_file_roster, buf + sizeof(unsigned int) + VV_MASK_TABLE_BYTES,
                   sizeof(vv1_mask_file_roster));
            vv1_mask_follow_pending = 1;
            vv1_mask_rewrite_pending = 0;
            vv1_mask_log_roster = 0;    /* the slot's Sex Changes log is read for this file */
        } else {
            vv1_mask_follow_pending = 0;
            vv1_mask_rewrite_pending = 1;
            memset(vv1_mask_id, 0, sizeof(vv1_mask_id));   /* a 'VM01' file stores no identities */
        }
        vv1_mask_follow_loaded();   /* at once when the village is already up (the picker's reload) */
        /* Drop any restored mask whose slot isn't a live villager now -- this
           clears entries left by villagers who died since the save, and (for a
           different village loaded from the same folder) any freed slots. */
        swept = vv1_mask_sweep_dead();
        if (swept) {
            /* Persist the clears so a later restart can't restore a dead
               slot's mask onto whoever reuses that record slot. */
            vv1_mask_sidecar_save();
        }
    }
}

/* ---- Details-screen portrait ("bighead") mask overlay --------------------
   The world mask hook draws masks in the village loop (sub_437790); the
   Details portrait renders through a SEPARATE scaled compositor (sub_437340 ->
   the shared scaled draw sub_409410). This overlays the mask on that portrait
   by re-issuing the engine's OWN scaled draw with a mask sprite built through
   the engine's OWN sprite-from-file constructor, so the engine scales the mask
   to the age-scaled portrait exactly like it scaled the head -- for free, at
   any size (VV2's method). Everything is done via engine calls; the DLL never
   writes foreign memory (Malwarebytes-safe).

   Atlas Images/mask_atlas.png = 7 facing-cols x 5 colour-rows, 40x160 cells
   (same grid as the world sheets). The exe wrapper preserves the complete
   seven-argument native head-draw tuple. This function reuses that tuple's
   exact x, y, facing, scale, enable flag, and draw-manager wrapper; it changes
   only the atlas, colour row, and the Details atlas' scale-aware vertical
   registration. That is the VV5 rule: replay the live head tuple, never
   reconstruct it from screen constants or age. */
#define VV_MASK_ATLAS_COLS   7   /* mask_atlas.png: 7 facing cols x 5 colour rows, 40x160 cells, matching the generator and VV1 head atlas */
#ifndef VV_DETAILS_MASK_Y_NUDGE_PX
#define VV_DETAILS_MASK_Y_NUDGE_PX (-15)
#endif
#ifndef VV_DETAILS_MASK_X_NUDGE_PX
#define VV_DETAILS_MASK_X_NUDGE_PX (1)
#endif
/* Details uses a larger native scale than the village view.  One eighth of
   that live scale restores the player-tuned registration while following the
   native 160..198 child scale (20..24px). VV_DETAILS_MASK_Y_NUDGE_PX is then
   added to that registration in screen coordinates, where y grows DOWNWARD, so
   a negative value seats the mask higher on the portrait; VV1 uses -15 (up 15
   px).  VV_DETAILS_MASK_X_NUDGE_PX shifts it horizontally, where x grows
   RIGHTWARD, so a smaller value seats the mask further left; VV1 uses +1.

   Both are per-game because the two games' portraits are registered
   differently.  The VV2 wrapper includes this source textually and overrides
   the pair to 0 and +4 to preserve VV2's already-tuned rendering -- changing a
   default here must never silently move VV2's masks. */

/* Engine functions are called directly by their fixed .text addresses (stable
   -- patches live in .shr caves and never move .text). The two engine calls
   here are __thiscall (this in ecx, callee cleans the stack); MSVC in C mode
   won't take __thiscall on a function-pointer typedef, so they go through
   inline asm, which also lets us match the exact push order + ret-size. The
   plain operator-new is __cdecl and goes through a typedef. */
typedef void * (__cdecl *vv_new_fn)(unsigned int size);
#define VV_ADDR_OPERATOR_NEW  0x0044AF03u
#define VV_ADDR_SPRITE_CTOR   0x0040A070u   /* thiscall(this,file,cols,rows) ret 0xC */
#define VV_ADDR_SCALED_DRAW   0x00409410u   /* thiscall(this,atlas,x,y,row,col,scale,enable) ret 0x1C */

static void *vv_portrait_mask_sprite = NULL;  /* 0 = untried, 1 = failed, else sprite */

static void *vv1_portrait_mask_atlas(void) {
    void *obj, *built;
    const char *file = "mask_atlas.png";
    int cols = VV_MASK_ATLAS_COLS, rows = 5;
    if (vv_portrait_mask_sprite != NULL) {
        return (vv_portrait_mask_sprite == (void *)1) ? NULL : vv_portrait_mask_sprite;
    }
    obj = ((vv_new_fn)VV_ADDR_OPERATOR_NEW)(0x34);   /* operator new(0x34) */
    if (obj == NULL) {
        vv_portrait_mask_sprite = (void *)1;          /* don't retry */
        return NULL;
    }
    built = NULL;
    __asm {
        push rows
        push cols
        push file
        mov  ecx, obj
        mov  eax, VV_ADDR_SPRITE_CTOR
        call eax                 /* thiscall; callee cleans the 3 args (ret 0xC) */
        mov  built, eax
    }
    vv_portrait_mask_sprite = (built == NULL) ? (void *)1 : built;
    return (vv_portrait_mask_sprite == (void *)1) ? NULL : built;
}

/* The exe-side village mask hook fetches the built mask-atlas engine sprite
   through this export (resolved once, then cached in .data by the hook). The
   sprite is built lazily through the engine ctor, which needs graphics up --
   always true when a villager head is being drawn -- so building on first call
   from the draw path is safe. Returns NULL on failure; the hook then skips the
   mask (fail-open) rather than drawing garbage. Shares the single cached atlas
   with the Details portrait, so both paths use the same sprite. */
#if VV_STORY_GAME == 1
void *__stdcall Vv1GetMaskSprite(void) {
    return vv1_portrait_mask_atlas();
}
#endif

/* Called by the shared sub_437340 wrapper AFTER the stock head was drawn from a
   duplicate tuple. `draw_wrapper` is the exact ECX received by 0x409410, and
   args[0..6] are the untouched original seven draw arguments:
     atlas, x, y, row, facing, scale, enable.
   The wrapper returns with `ret 0x1C`, so this @16 helper never owns the native
   argument cleanup. */
static void vv1_parentage_bridge_draw(void *gameobj, void *record,
                                      void *draw_wrapper, const int *args);   /* defined with Vv1MaskTick below */
static void vv1_sort_bridge_draw(void *gameobj, void *record,
                                 void *draw_wrapper, const int *args);        /* likewise */

#if VV_STORY_GAME == 1
int __stdcall Vv1DrawPortraitMask(void *gameobj,
                                                        void *record,
                                                        void *draw_wrapper,
                                                        const int *args) {
    unsigned char *g = (unsigned char *)gameobj;
    unsigned char *rec = (unsigned char *)record;
    unsigned char packed, mask;
    void *sprite;
    size_t delta;
    int index, cell;
    int x, y, col, scale, enable;
    if (g == NULL || rec == NULL || rec < g || draw_wrapper == NULL || args == NULL) {
        return 0;
    }
    /* The parentage companion draws the parents' figures here, before the
       mask decides whether it has anything of its own to draw. */
    vv1_parentage_bridge_draw(gameobj, record, draw_wrapper, args);
    vv1_sort_bridge_draw(gameobj, record, draw_wrapper, args);
    /* villager index from THIS gameobj (record = gameobj + index*stride), not
       the world hook's cached base -- so it's correct in the Details context. */
    delta = (size_t)(rec - g);
    if ((delta % VV_RECORD_STRIDE) != 0) {
        return 0;
    }
    index = (int)(delta / VV_RECORD_STRIDE);
    if (index < 0 || index >= VV_MASK_SLOTS) {
        return 0;
    }
    packed = VV_MASK_TABLE[index >> 1];
    mask = (index & 1) ? (unsigned char)(packed >> 4) : (unsigned char)(packed & 0x0F);
    if (mask == 0 || mask > 5) {
        return 0;                                  /* no mask -> nothing to draw */
    }
    sprite = vv1_portrait_mask_atlas();
    if (sprite == NULL) {
        return 0;
    }
    /* The engine's scaled draw takes ROW and COLUMN as SEPARATE args (arg4=row,
       arg5=col; the accessor 0x409f90 does srcRect.y = cellH*row, .x =
       cellW*col, each clamped to rows/cols). So the mask cell is:
         row = mask-1  (colour; table is 1-based, 0 = none)
         col = args[4], the exact head-facing column from this draw.
       A linear (mask-1)*cols+col fed into the ROW arg (not COL) is what clamped
       everything to the last row (chief) in the earlier broken build. */
    cell = mask - 1;   /* ROW = colour (0-based) */
    /* Match VV2's portrait registration: keep the live tuple and apply only
       the shared face-centering nudge. */
    x = args[1] + VV_DETAILS_MASK_X_NUDGE_PX;
    scale = args[5];
    y = args[2] - (scale >> 3) + VV_DETAILS_MASK_Y_NUDGE_PX;
    col = args[4];
    enable = args[6];
    /* Same 7-arg push order as the native head draw (deepest first). The
       exact renderer wrapper, x, facing, scale, and enable flag are replayed;
       only atlas/row and the scale-aware atlas registration differ. */
    __asm {
        push enable
        push scale
        push col
        push cell
        push y
        push x
        push sprite
        mov  ecx, draw_wrapper
        mov  eax, VV_ADDR_SCALED_DRAW
        call eax
    }
    return 1;
}
#endif

/* Exe-callable, exported so the patch can restore masks once at startup
   (outside the loader lock). __stdcall/no args to match the exe's own
   GetProcAddress-and-call convention for the other Origins exports. */
/* Change Appearance for All -- apply a whole-village mask distribution.
 * mode: 0=single (use single_mask, 0..5), 1=random, 2=VV5-style, 3=equal.
 * Reads the live occupied villagers off the render-hook-stashed array base,
 * runs the pure distribution (vv1_mask_distribute.h), writes each result into
 * the .data table by record index, and persists via the sidecar. Never touches
 * a villager record or the save. Exported for the exe's upgrade handler to
 * call after it charges the 450k tech points. Fail-safe when the engine isn't
 * up (base 0) or the village is empty. */
/* The Golden Child is the villager whose record holds 0xC7 at +0x36C -- the
   game's own test, made in six places including its aging tick at 0x42E5A4,
   and set by the creation routine at 0x43C7AF for the villager the
   golden-child birth (0x42EF5A) creates.  This used to compare against
   dword ptr [0x48B614], taken for a "current Golden Child" pointer; that is
   the villager array, whose record 0 is the allocation itself, so the test
   matched whoever occupied record 0 and never the real Golden Child. */
#define VV_GOLDEN_CHILD_OFFSET 0x36C
#define VV_GOLDEN_CHILD_MARK   0xC7
#define VV_IS_GOLDEN_CHILD(rec) (*(const int *)((rec) + VV_GOLDEN_CHILD_OFFSET) == VV_GOLDEN_CHILD_MARK)

#if VV_STORY_GAME == 1
static int __stdcall Vv1MaskApplyDistribution(int mode,
                                                             int single_mask) {
    unsigned char *base = VV_MASK_MANAGER;
    int rec_index[VV_MASK_SLOTS];
    unsigned char is_male[VV_MASK_SLOTS];
    unsigned char out[VV_MASK_SLOTS];
    int scratch[VV_MASK_SLOTS];
    int count = 0, golden = -1, i, nchanged = 0;
    unsigned int rng;
    unsigned char *golden_rec;

    /* A distribution is a write operation too: synchronize the captured
       save slot first and fail closed for slot zero/unvalidated values. */
    if (!vv1_mask_prepare_slot()) {
        return 0;
    }
    base = VV_MASK_MANAGER;
    if (base == NULL) {
        return 0;
    }
    /* compact list of the currently occupied villagers */
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] != 1) {
            continue;
        }
        rec_index[count] = i;
        is_male[count] = (unsigned char)(
            *(int *)(rec + VV_GENDER_OFFSET) == VV_GENDER_MALE);
        count++;
    }
    if (count == 0) {
        return 0;
    }
    /* the golden child's position in the compact list, by its own flag */
    for (i = 0; i < count; i++) {
        golden_rec = base + (size_t)rec_index[i] * VV_RECORD_STRIDE;
        if (VV_IS_GOLDEN_CHILD(golden_rec)) {
            golden = i;
            break;
        }
    }
    rng = GetTickCount() ^ 0x9E3779B9u;   /* varies per apply; fine to be cheap */
    switch (mode) {
    case 1:
        vv1_dist_random(count, &rng, out);
        break;
    case 2:
        vv1_dist_vv5(count, golden, &rng, scratch, out);
        break;
    case 3:
        vv1_dist_equal(count, is_male, &rng, scratch, out);
        break;
    case 4:
        vv1_dist_random_with_none(count, &rng, out);
        break;
    default:
        if (single_mask < 0 || single_mask > 5) {
            single_mask = 0;
        }
        vv1_dist_single(count, (unsigned char)single_mask, out);
        break;
    }
    /* write results into the mask table by record index, counting only slots
       that actually change (so an apply that lands every villager on the mask
       they already wear -- e.g. "None" over an already-unmasked village --
       reports 0 changes and the caller charges nothing), then persist. */
    for (i = 0; i < count; i++) {
        int idx = rec_index[i];
        unsigned char *slot = &VV_MASK_TABLE[idx >> 1];
        unsigned char v = out[i];
        unsigned char old = (idx & 1)
            ? (unsigned char)(*slot >> 4)
            : (unsigned char)(*slot & 0x0F);
        if (old == v) {
            continue;
        }
        *slot = (idx & 1)
            ? (unsigned char)((*slot & 0x0F) | (v << 4))
            : (unsigned char)((*slot & 0xF0) | v);
        nchanged++;
    }
    if (nchanged) {
        vv1_mask_sidecar_save();
    }
    return nchanged;
}

void __stdcall Vv1MaskRestore(void) {
    vv1_mask_sidecar_load();
}

/* A VILLAGER'S SEX CHANGED (native/shared/sex_change.h): `record` live with the new sex, `before` a copy
   as it was.  The mask stays theirs.  The table is kept by record, and records do not move during play, so
   it stays on screen as it is; what follows them is the identity the file names them by: the pair is kept
   for the slot (a table still waiting for its village reads it at once), and the file is written now, under
   the new identity.  1 when the pair was kept. */
int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    unsigned int from, to;
    int carried;
    if (game != 1 || record == NULL || before == NULL) {
        return 0;
    }
    carried = vv_sex_changed_note(slot, (const unsigned char *)record, (const unsigned char *)before,
                                  VV_MASK_SLOTS, vv1_mask_record_at, vv1_mask_record_present,
                                  vv1_mask_identity, &from, &to);
    if (slot < 1 || slot != vv1_mask_prepare_slot()) {
        return carried;
    }
    if (vv1_mask_follow_pending) {
        if (carried) {
            (void)vv_rekey_apply(slot, vv1_mask_file_roster, VV_MASK_SLOTS);
        }
    } else if (vv_table_any(VV_MASK_TABLE, VV_MASK_TABLE_BYTES)) {
        (void)vv1_mask_sidecar_save();
    }
    return carried;
}
#endif

/* --- Doubler ownership sidecar ------------------------------------------
   The Origins tech/food point doublers record ownership in two fields of the
   saved game state, +0x9E90 (tech) and +0x9E94 (food).

   THOSE ARE NOT THE ORIGINAL OFFSETS, and the history matters.  The flags used
   to live at +0xAD48 and +0xAD4C, which are 356 and 360 bytes PAST the end of
   what the game serializes: the serializer copies 0xABDC = 43996 bytes from
   state+8 (`lea eax,[esi+8]; push 0xABDC` at 0x41BF58), so the persisted window
   ends at state+0xABE4.  The game set those fields correctly and then never
   wrote them to disk, so a purchased doubler was gone on the next load, which
   is what the owner reported.  This sidecar was built to work around that.

   Extending the serialized length is not an option: the length is also what the
   loader reads, so a longer record would make every existing save unreadable by
   the stock game and by older patcher builds.  But RELOCATING the flags into
   the extent is safe, and that is what is now done.  An earlier version of this
   comment said otherwise -- it claimed "the apparently free dwords below it are
   not free" -- and that claim was too broad.  Its evidence concerned +0xABDC,
   +0xABE4 and +0xABE8, the dwords at the very TOP of the extent, which are
   indeed the serialized length and live fields.  It said nothing about the
   region 3,416 bytes lower, where the flags now sit.

   +0x9E90 and +0x9E94 were chosen on three independent lines of evidence:

     - a Capstone scan of .text inspecting real memory operands, carried by a
       positive control that finds the 71 accesses to +0xADE8, reports no stock
       reference to either dword;
     - across 38 of the owner's saves spanning 19 villages both dwords read 0 in
       every one, while the same test correctly flags +0x9EA4, +0x9EBC, +0x9EC0
       and +0x9EC8 as varying and +0x9EA8 as a uniform nonzero;
     - nothing else in the patcher claims them.  That check is not optional: the
       statistics burial counter owns +0x9E84 and +0x9E88, which read as zero in
       STOCK saves precisely because they are patch-added, so the save survey
       alone cannot see patcher claims.

   The flags therefore now persist in the save itself, exactly as VV2-VV5 keep
   their equivalents.  THE SIDECAR FILE IS RETIRED.  It is never written any
   more: Vv1DoublerSave is a no-op kept only so the exe's save-epilogue splice
   still resolves an export.  It is still READ, once, because players who bought
   a doubler under an older build have that ownership recorded only in the
   file; dropping the loader would take away something they paid for.  And it
   is DELETED as soon as the save on disk demonstrably carries the record, so
   the folder ends up holding nothing but the game's own .ldw files.  It is
   keyed by the same numbered slot the mask sidecar uses:

       <My Documents>\LDW\<exe basename>\vv1_doublers_<slot>.dat

   Format of the file older builds wrote (little-endian): 4-byte magic 'VD02',
   two 4-byte flags (tech then food), then the 4-byte village tag that binds
   the file to one village.  The earliest builds wrote a 12-byte 'VD01' record
   without the tag.

   WHEN THE FILE IS DELETED, AND WHY THAT IS SAFE.  The deletion sits on the
   LOAD path, in Vv1DoublerRestore, and fires only when the migration marker
   is already set in the state that the loader has just copied out of the
   .ldw.  That marker reaches the file solely through a successful save by a
   build that carries the flags in-save (it is stamped in memory on load, then
   serialised with everything else), so seeing it on load is direct evidence
   that the .ldw on disk holds this village's doublers.  Doing it on the save
   path instead would have to trust that the write succeeded, which the
   epilogue splice cannot see; the load path reads the answer off the disk.

   Only the patcher's own file is ever deleted: the exact path this unit
   resolves for the slot, after opening it and confirming it starts with one
   of the two magics this unit has ever written.  A file that cannot be
   resolved, opened or read, or that does not carry our magic, is left where
   it is.  An unrelated file, a directory, or a game save can never become the
   target.  Start Over already deletes the file by name through the shared
   reset (native/shared/save_reset.c); this closes the remaining case, a
   village that keeps playing.

   Fail-closed exactly like the mask sidecar.  Any failure -- no Documents
   folder, missing file, short read, wrong magic, a tag from a different
   village, slot not captured, null game state -- leaves the in-memory flags
   untouched.  The worst case is "the
   doubler is not restored", never a crash and never a damaged save.  File I/O
   never runs from DllMain; it runs from the exports below, which the exe calls
   outside the loader lock. */
#define VV_DOUBLER_SIDECAR_MAGIC 0x32304456u  /* 'V' 'D' '0' '2' */
/* The untagged 12-byte record the earliest builds wrote.  Never applied -- it
   cannot prove which village it belongs to -- but recognised, so that it is
   retired along with the tagged record instead of being left behind. */
#define VV_DOUBLER_LEGACY_MAGIC 0x31304456u   /* 'V' 'D' '0' '1' */
#define VV_DOUBLER_TECH_OFFSET 0x9E90u
#define VV_DOUBLER_FOOD_OFFSET 0x9E94u
/* "This village's doubler ownership lives in the save."  Set once, the first
   time a village is seen after the relocation, and checked before the sidecar
   is ever applied.

   It exists because `save 0 + sidecar 1` is ambiguous without it: that shape is
   both the legacy migration AND a persisted removal whose sidecar write failed.
   With the marker the two are distinguishable -- absent means the save predates
   the relocation and has no opinion, present means the 0 is deliberate.

   Same evidence as the two flags: inside the serialised extent, reads 0 across
   all 38 of the owner's saves, unreferenced by the stock game, unclaimed by the
   patcher. */
#define VV_DOUBLER_MIGRATED_OFFSET 0x9E98u
#define VV_DOUBLER_MIGRATED_VALUE 1u

/* Village identity, so a sidecar can never be applied to a different village.

   Save slots are reused: start a new village in slot 2 and the old village's
   sidecar is still sitting at vv1_doublers_2.dat.  Matching on the slot alone
   would hand the new village doublers it never earned.  The file is never
   rewritten now, so a leftover from a previous village would sit there until
   it is retired; the tag is what keeps it from being applied meanwhile.

   The tag is a dword the game stamps into every villager record when the
   village is created.  Measured across 38 of the owner's saves covering 22
   distinct villages: constant at every one of the 90 record slots within a
   village, and distinct across all 22 villages.  Villages created seconds apart
   differ by +6, +7 and +52 while unrelated villages differ by millions, which
   is a free-running millisecond clock sampled once at creation -- an identity,
   never a function of mutable village state, so it cannot drift as the village
   is played.

   ON THE OFFSET.  This is the in-memory offset, and it is NOT the file offset.
   The tag sits at file +0x188; the saver at 0x41BEDB copies the staged buffer
   to state+8 and the loader at 0x41BF58 passes state+8 to the reader, over a
   12-byte header, so file = state - 8 + 0xC = state + 4.  Three landmarks
   confirm it: state+8 lands at file 0xC (right after the header), and
   state+0xABE4 -- the settings block the exe reads at 0x41BF21 -- lands at
   44008, exactly EOF, so the payload ends precisely where that block begins. */
#define VV_DOUBLER_VILLAGE_TAG_OFFSET 0x184u

static int vv1_doubler_sidecar_path(char *out, size_t n, int slot) {
    char docs[MAX_PATH];
    char exe[MAX_PATH];
    char *base;
    char *dot;
    DWORD exelen;
    if (slot < VV_MASK_FIRST_SAVE_SLOT || slot > VV_MASK_LAST_SAVE_SLOT) {
        return 0;
    }
    if (FAILED(SHGetFolderPathA(NULL, CSIDL_PERSONAL, NULL, 0, docs))) {
        return 0;
    }
    exelen = GetModuleFileNameA(NULL, exe, MAX_PATH);
    if (exelen == 0 || exelen >= MAX_PATH) {
        return 0;
    }
    base = strrchr(exe, '\\');
    base = base ? base + 1 : exe;
    dot = strrchr(base, '.');
    if (dot != NULL) {
        *dot = '\0';  /* strip ".exe" -> the save-folder basename */
    }
    /* Same bound as the mask sidecar: wsprintfA takes no destination size, so
       check the longest string this writes before writing any of it. */
    if ((size_t)lstrlenA(docs) + (size_t)lstrlenA(base)
            + sizeof("\\LDW\\\\Virtual Villagers Fun Patcher Data\\Virtual Villagers 1 Origins Doublers - Save 0.dat") > n) {
        return 0;
    }
    wsprintfA(out, "%s\\LDW", docs);
    CreateDirectoryA(out, NULL);
    wsprintfA(out, "%s\\LDW\\%s", docs, base);
    CreateDirectoryA(out, NULL);
    /* The data files now live in their own clearly named folder rather
       than loose beside the .ldw saves, so create that component too. */
    wsprintfA(out, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher Data", docs, base);
    CreateDirectoryA(out, NULL);
    wsprintfA(out, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher Data\\Virtual Villagers 1 Origins Doublers - Save %u.dat", docs, base,
              (unsigned int)slot);
    /* A player upgrading from a build that wrote the loose name still
       has their state under it; move it into place so it is not lost. */
    /* A legacy file that exists and will not move means the doubler state
       is still under the old name. Refuse rather than hand back a path to a
       file that does not exist: an empty table published there would
       overwrite it for good. Found in review. */
    if (!vv_migrate_legacy_sidecar(out, "vv1_doublers_", docs, base, slot)) {
        return 0;
    }
    return 1;
}

/* Both flags are read through the caller-supplied saved-game-state pointer --
   the same object the exe already has in hand at every doubler call site.  The
   DLL never hunts for it through a global, so a null or not-yet-created state
   simply means "do nothing". */
static unsigned int *vv1_doubler_field(void *state, unsigned int offset) {
    if (state == NULL) {
        return NULL;
    }
    return (unsigned int *)((unsigned char *)state + offset);
}

/* Retire the sidecar for one slot once the save has made it redundant.

   Called from the load path when the migration marker arrived from disk, so
   the .ldw already holds everything the file could say.  Deletes exactly one
   thing: the path this unit resolves for the slot, and only after opening it
   and reading a magic this unit has written.  Every failure -- no Documents
   folder, no such file, a directory in its place, a sharing violation, a short
   read, foreign bytes -- leaves the file alone and returns 0.  There is no
   retry logic because none is needed: the next load asks the same question
   again, and a file that is genuinely ours is deleted then.

   The handle is closed before DeleteFileA, which fails on an open handle
   without FILE_SHARE_DELETE, so the read and the delete are two separate
   opens of the same resolved path. */
static int vv1_doubler_retire_sidecar(int slot) {
    char path[MAX_PATH];
    HANDLE file;
    DWORD got;
    DWORD attrs;
    unsigned int magic;
    BOOL read_ok;
    if (!vv1_doubler_sidecar_path(path, sizeof(path), slot)) {
        return 0;
    }
    attrs = GetFileAttributesA(path);
    if (attrs == INVALID_FILE_ATTRIBUTES
        || (attrs & FILE_ATTRIBUTE_DIRECTORY) != 0) {
        return 0;
    }
    file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                       FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return 0;
    }
    read_ok = ReadFile(file, &magic, sizeof(magic), &got, NULL);
    CloseHandle(file);
    if (!read_ok || got != sizeof(magic)) {
        return 0;
    }
    if (magic != VV_DOUBLER_SIDECAR_MAGIC && magic != VV_DOUBLER_LEGACY_MAGIC) {
        return 0;               /* not ours: never delete what we did not write */
    }
    return DeleteFileA(path) ? 1 : 0;
}

/* The save-epilogue export.  Deliberately does nothing.

   The flags live inside the serialised extent, so the stock writer at
   0x403160 has already put them in the .ldw by the time this runs, and the
   sidecar file this used to publish is retired: nothing writes it any more.
   The export stays so the splice at 0x41BF68 keeps resolving a real function
   rather than caching a fail-open miss; the exe side is left untouched on the
   standing rule that the executable is only ever the hook, never the logic.

   Retiring the file is NOT done here, even though a save has just happened,
   because this epilogue cannot tell whether the write succeeded.  It happens
   on the load path, where the marker read back from the .ldw is the proof. */
#if VV_STORY_GAME == 1
int __stdcall Vv1DoublerSave(void *state) {
    (void)state;
    return 0;
}

/* Restore the two ownership flags for the current slot.  Returns 1 when a
   valid sidecar was applied.  On any failure the in-memory flags are left
   exactly as the game set them, so a missing sidecar behaves like today. */
int __stdcall Vv1DoublerRestore(void *state) {
    char path[MAX_PATH];
    HANDLE file;
    DWORD got;
    unsigned int payload[4];
    unsigned int *tech;
    unsigned int *food;
    unsigned int *tag;
    unsigned int *migrated;
    BOOL read_ok;
    int slot = vv1_mask_current_slot();
    tech = vv1_doubler_field(state, VV_DOUBLER_TECH_OFFSET);
    food = vv1_doubler_field(state, VV_DOUBLER_FOOD_OFFSET);
    tag = vv1_doubler_field(state, VV_DOUBLER_VILLAGE_TAG_OFFSET);
    migrated = vv1_doubler_field(state, VV_DOUBLER_MIGRATED_OFFSET);
    if (!slot || tech == NULL || food == NULL || tag == NULL || migrated == NULL) {
        return 0;
    }
    /* THE SAVE IS AUTHORITATIVE ONCE MIGRATED.  After this village has been
       seen with the relocated fields, a 0 in the save is a real answer -- the
       player removed that doubler -- and the sidecar must not speak.  Reading
       it here would restore a removed doubler from a file frozen at whatever
       the older build last recorded, and the village tag still matches.

       The marker arrived from the .ldw the loader just copied in, which is
       proof that a build carrying the flags in-save has written this village
       to disk since the migration settled.  The file has nothing left to say,
       so this is the moment it is retired -- see vv1_doubler_retire_sidecar
       for what is checked before anything is deleted. */
    if (*migrated == VV_DOUBLER_MIGRATED_VALUE) {
        vv1_doubler_retire_sidecar(slot);
        return 0;
    }
    /* THE MARKER IS CONSUMED ONLY WHEN THE SIDECAR WAS ACTUALLY EXAMINED.

       "Confirmed absent" and "could not look" are different answers.  If the
       Documents folder cannot be resolved, or the file is held by another
       process, or a read fails, then nothing was learned about this village and
       the marker must stay clear so the next load tries again.  Consuming it
       here would strand a real sidecar: Restore returns without granting, the
       next save persists the marker, and every later load skips a perfectly
       valid file -- losing a doubler the player paid for.

       Retrying is cheap and safe.  It only means the sidecar is consulted
       again, which is the pre-marker behaviour, and grant-only still stops a
       stale file from revoking anything.

       ONE RESIDUAL CASE, stated rather than papered over.  While the migration
       is pending, a REMOVAL can still be undone: the .ldw records 0, the
       unread sidecar still says 1, and the next successful load applies
       grant-only and restores it.  It needs the sidecar to be unreadable at
       one load AND the player to remove a doubler before the next successful
       one, so the window is narrow.  The cost is a refunded doubler coming
       back rather than a paid one disappearing, which is the safe direction of
       the two and the same trade grant-only makes deliberately everywhere
       else.  A purchase in that same window is not at risk at all: the flag
       reaches the .ldw through the exe patch, and grant-only cannot take it
       away. */
    if (!vv1_doubler_sidecar_path(path, sizeof(path), slot)) {
        return 0;               /* no path -> nothing learned, retry next load */
    }
    file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                       FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        DWORD why = GetLastError();
        if (why == ERROR_FILE_NOT_FOUND || why == ERROR_PATH_NOT_FOUND) {
            /* Genuinely not there, and never will be for this village: there is
               nothing to migrate, so the question is settled. */
            *migrated = VV_DOUBLER_MIGRATED_VALUE;
        }
        /* Any other failure -- sharing violation, access denied -- means the
           file may well exist and hold a paid doubler.  Leave the marker clear
           and look again next time. */
        return 0;
    }
    /* The village tag must match as well as the magic.  A sidecar left behind
       by a previous village in this reused slot fails here and is ignored,
       which falls back to the pre-fix behaviour -- the doublers are simply not
       restored -- rather than granting doublers the village never earned.  The
       stale file is left alone until this village's own save carries the
       marker, when the next load retires it. */
    read_ok = ReadFile(file, payload, sizeof(payload), &got, NULL);
    if (read_ok
        && got == sizeof(payload)
        && payload[0] == VV_DOUBLER_SIDECAR_MAGIC
        && payload[3] == *tag) {
        /* GRANT ONLY -- the sidecar may turn a flag ON, never off.

           The flags now live inside the serialized save, so the save is the
           authority and the sidecar is a migration aid for ownership bought
           under an older build.  The two can disagree: the file is never
           rewritten now, so it stays frozen at whatever the older build last
           recorded, while a purchase made before the migration settled reaches
           the .ldw through the exe patch.  An unconditional assignment here
           would then copy the older sidecar over the newly saved flag and
           silently undo the purchase -- or, for a removal, bring the doubler
           back.

           OR-ing keeps the migration working (save 0 + sidecar 1 -> 1, which is
           the whole point of the file) while making a stale sidecar unable to
           revoke what the save already records (save 1 + sidecar 0 -> 1).  It
           cannot fabricate ownership either: the village tag is checked above,
           so a sidecar from another village never reaches this line.

           Normalised to 0/1 on write and normalised again here, so a corrupt or
           hand-edited value can only ever mean owned or not owned. */
        if (payload[1] != 0) {
            *tech = 1u;
        }
        if (payload[2] != 0) {
            *food = 1u;
        }
        /* Examined and applied: the migration is done. */
        *migrated = VV_DOUBLER_MIGRATED_VALUE;
        CloseHandle(file);
        return 1;
    }
    /* The file was opened and read but did not apply -- a foreign village tag,
       or a pre-'VD02' record from an older build.

       Both are real answers, so both settle the migration.  A 'VD01' file is
       12 bytes, so ReadFile SUCCEEDS with got == 12: the record is complete,
       it simply predates the village tag and cannot be trusted to belong to
       this village.  Requiring got == sizeof(payload) here deadlocked exactly
       that case -- the marker stayed clear forever, so the legacy file was
       consulted on every load and could never be retired.

       What must NOT settle it is a read that genuinely failed, where nothing
       was learned.  `read_ok` distinguishes the two: ReadFile returning FALSE
       is a failure, while a short count is EOF on a smaller, older record. */
    if (read_ok) {
        *migrated = VV_DOUBLER_MIGRATED_VALUE;
    }
    CloseHandle(file);
    return 0;
}
#endif

/* Called once from the main village render tick on every frame, after the
   one-shot restore gate. This is deliberately separate from Details and from
   any selection/pickup flag: it observes the authoritative occupied byte for
   every record, clears only slots that were previously seen alive and are now
   free, and writes the sidecar only when a non-zero mask was actually removed
   or an exact newborn boundary marked a reused mask dirty.
   Static wiring proves cadence/guards; runtime reuse behavior remains a player
   acceptance gate. */
/* NUMBER KEYS BRIDGE.  "Zip around the island with the numeric keys" lives
   in its own companion, "VVFP VV1 Number Keys.dll" (native/vv1_number_keys),
   which owns the SDL event watch, the measured targets and the glide state.
   The render-side Vv1NumberKeysTick only installs the event watch.  The
   native village update hook forwards its screen object to
   Vv1NumberKeysUpdate, which performs one camera step and reports whether the
   native held-record/carry path should be used.

   Both exports are resolved from the executable's own directory, never by a
   bare name.  A missing DLL or export fails open and is remembered.  The
   resolver is called outside DllMain/loader-lock context; the update hook can
   therefore be the first caller, before the first render tick. */
typedef int (__stdcall *vv1_numkeys_tick_t)(void);
typedef int (__stdcall *vv1_numkeys_update_t)(void *screen);
static int vv1_numkeys_bridge_state;   /* 0 = not tried, 1 = resolved, -1 = unavailable */
static vv1_numkeys_tick_t vv1_numkeys_tick;
static vv1_numkeys_update_t vv1_numkeys_update;

static int vv1_numkeys_resolve(void) {
    HMODULE keys;
    if (vv1_numkeys_bridge_state == 1) {
        return 1;
    }
    if (vv1_numkeys_bridge_state != 0) {
        return 0;
    }
    keys = vvfp_startup_ships("VVFP VV1 Number Keys.dll")
        ? vvfp_load_patcher_dll("VVFP VV1 Number Keys.dll") : NULL;
    if (keys == NULL) {
        vv1_numkeys_bridge_state = -1;   /* not shipped: the row is off */
        return 0;
    }
    vv1_numkeys_tick = (vv1_numkeys_tick_t)GetProcAddress(keys, "Vv1NumberKeysTick");
    vv1_numkeys_update = (vv1_numkeys_update_t)GetProcAddress(keys, "Vv1NumberKeysUpdate");
    if (vv1_numkeys_tick == NULL || vv1_numkeys_update == NULL) {
        vv1_numkeys_bridge_state = -1;
        return 0;
    }
    vv1_numkeys_bridge_state = 1;
    return 1;
}

static void vv1_numkeys_bridge(void) {
    if (vv1_numkeys_resolve()) {
        vv1_numkeys_tick();     /* render cadence: installation only */
    }
}

/* Called by the generated native-update hook.  A missing optional companion
   is a stock-compatible no-op. */
#if VV_STORY_GAME == 1
int __stdcall Vv1NumberKeysUpdate(void *screen) {
    if (!vv1_numkeys_resolve()) {
        return 0;
    }
    return vv1_numkeys_update(screen);
}
#endif

/* ---- the VV1 parentage companion ------------------------------------------

   "VVFP VV1 Parentage.dll" (Show Parents in Details Screen) needs two moments
   this DLL already owns: one call per frame (it watches the records for a
   birth) and the Details portrait draw (it draws the parents' figures).  Same
   loading rule as the number-keys companion above: the executable's own
   directory, resolved once outside the loader lock, fail-open when the DLL is
   not shipped. */
typedef int (__stdcall *vv1_parentage_tick_t)(void);
typedef int (__stdcall *vv1_parentage_draw_t)(void *gameobj, void *record,
                                              void *draw_wrapper, const int *args);
typedef int (__stdcall *vv1_parentage_born_t)(void *child, void *mother);
typedef int (__stdcall *vv1_sort_step_t)(int candidate, int direction);
typedef int (__stdcall *vv1_sort_draw_t)(void *gameobj, void *record, void *draw_wrapper, const int *args);
static int vv1_parentage_state;   /* 0 = not tried, 1 = resolved, -1 = unavailable */
static vv1_parentage_tick_t vv1_parentage_tick;
static vv1_parentage_draw_t vv1_parentage_draw;
static vv1_parentage_born_t vv1_parentage_born;
static int vv1_sort_state;        /* 0 = not tried, 1 = resolved, -1 = unavailable */
static vv1_sort_step_t vv1_sort_step;
static vv1_sort_draw_t vv1_sort_draw;

static int vv1_parentage_resolve(void) {
    HMODULE companion;
    if (vv1_parentage_state != 0) {
        return vv1_parentage_state == 1;
    }
    vv1_parentage_state = -1;
    companion = vvfp_startup_ships("VVFP VV1 Parentage.dll") ? vvfp_load_patcher_dll("VVFP VV1 Parentage.dll") : NULL;
    if (companion == NULL) {
        return 0;                 /* not shipped: the row is off */
    }
    vv1_parentage_tick = (vv1_parentage_tick_t)GetProcAddress(companion, "Vv1ParentageTick");
    vv1_parentage_draw = (vv1_parentage_draw_t)GetProcAddress(companion, "Vv1ParentageDrawPortrait");
    vv1_parentage_born = (vv1_parentage_born_t)GetProcAddress(companion, "Vv1ParentageBorn");
    if (vv1_parentage_tick == NULL || vv1_parentage_draw == NULL || vv1_parentage_born == NULL) {
        return 0;
    }
    vv1_parentage_state = 1;
    return 1;
}

/* "VVFP Improved Pathfinding.dll" (Improved Pathfinding): The Secret City's
   route planning for A New Home's and The Lost Children's walkers, in
   native/vvfp_pathfinding.  It installs its own detours on the executable's
   walk routines, so the only wiring here is to load it by full path and ask
   it to install for this game, once, from a per-frame tick -- outside
   DllMain, like every companion.  Not shipped: the row is off, nothing is
   installed, the stock walk runs.  This file is also compiled into The Lost
   Children's companion, whose sweep calls it with game 2. */
static int vvfp_pathfinding_state;  /* 0 = not tried, 1 = installed, -1 = unavailable */

static void vvfp_pathfinding_bridge(int game_id) {
    HMODULE companion;
    int (__stdcall *install)(int game_id);
    if (vvfp_pathfinding_state != 0) {
        return;
    }
    vvfp_pathfinding_state = -1;
    companion = vvfp_startup_ships("VVFP Improved Pathfinding.dll") ? vvfp_load_patcher_dll("VVFP Improved Pathfinding.dll") : NULL;
    if (companion == NULL) {
        return;                   /* not shipped: the row is off */
    }
    install = (int (__stdcall *)(int))GetProcAddress(companion, "VvfpPathfindingInstall");
    if (install != NULL && install(game_id)) {
        vvfp_pathfinding_state = 1;
    }
}

/* "VVFP Fix Huts.dll" (Builders Fix Huts When Idle, all five
   games): loaded by full path and asked to install its detour for this
   game, once, from a per-frame tick -- outside DllMain.  Not shipped (the
   row is off): nothing is installed, the stock scheduler runs.  Compiled
   into The Lost Children's companion as well, which calls it with game 2. */
static int vvfp_fix_huts_state;   /* 0 = not tried, 1 = installed, -1 = unavailable */

static void vvfp_fix_huts_bridge(int game_id) {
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
    if (install != NULL && install(game_id)) {
        vvfp_fix_huts_state = 1;
    }
}

/* "VVFP Lesson Cap.dll" (School Lessons Stop at 50 / Teaching Children
   Stops at 50): loaded by full path and asked to install its detour on the
   lesson row's own callback cave, once, from this per-frame tick -- outside
   DllMain.  Not shipped (the row is off), or the lesson row not applied:
   nothing is installed, the lesson trains to 100 as before.  Compiled into
   The Lost Children's companion as well, which calls it with game 2. */
static int vvfp_lesson_cap_state;   /* 0 = not tried, 1 = installed, -1 = unavailable */

static void vvfp_lesson_cap_bridge(int game_id) {
    HMODULE companion;
    int (__stdcall *install)(int game_id);
    if (vvfp_lesson_cap_state != 0) {
        return;
    }
    vvfp_lesson_cap_state = -1;
    companion = vvfp_startup_ships("VVFP Lesson Cap.dll") ? vvfp_load_patcher_dll("VVFP Lesson Cap.dll") : NULL;
    if (companion == NULL) {
        return;                   /* not shipped: the row is off */
    }
    install = (int (__stdcall *)(int))GetProcAddress(companion, "VvfpLessonCapInstall");
    if (install != NULL && install(game_id)) {
        vvfp_lesson_cap_state = 1;
    }
}

/* "VVFP Healers Study.dll" (Healers Study Plants Regardless of Food):
   loaded by full path and asked to install its detour on the idle
   scheduler's general selection, once, from this per-frame tick -- outside
   DllMain.  Not shipped (the row is off): nothing is installed, the stock
   scheduler runs.  Compiled into The Lost Children's companion as well, which
   calls it with game 2. */
static int vvfp_healers_study_state;   /* 0 = not tried, 1 = installed, -1 = unavailable */

static void vvfp_healers_study_bridge(int game_id) {
    HMODULE companion;
    int (__stdcall *install)(int game_id);
    if (vvfp_healers_study_state != 0) {
        return;
    }
    vvfp_healers_study_state = -1;
    companion = vvfp_startup_ships("VVFP Healers Study.dll") ? vvfp_load_patcher_dll("VVFP Healers Study.dll") : NULL;
    if (companion == NULL) {
        return;                   /* not shipped: the row is off */
    }
    install = (int (__stdcall *)(int))GetProcAddress(companion, "VvfpHealersStudyInstall");
    if (install != NULL && install(game_id)) {
        vvfp_healers_study_state = 1;
    }
}

/* "VVFP VV1 Watering Builds.dll" (Watering the Field Trains Building): it
   installs its own detour on the garden progress step, so the only wiring
   here is to load it by full path and ask it to install, once, from this
   per-frame tick -- outside DllMain.  Not shipped: the row is off, nothing
   is installed, the stock game runs. */
static int vv1_watering_state;   /* 0 = not tried, 1 = installed, -1 = unavailable */

static void vv1_watering_bridge(void) {
    HMODULE companion;
    int (__stdcall *install)(void);
    if (vv1_watering_state != 0) {
        return;
    }
    vv1_watering_state = -1;
    companion = vvfp_startup_ships("VVFP VV1 Watering Builds.dll") ? vvfp_load_patcher_dll("VVFP VV1 Watering Builds.dll") : NULL;
    if (companion == NULL) {
        return;                   /* not shipped: the row is off */
    }
    install = (int (__stdcall *)(void))GetProcAddress(companion, "VvfpVv1WateringBuildsInstall");
    if (install != NULL && install()) {
        vv1_watering_state = 1;
    }
}

/* "VVFP VV1 Sort By.dll" (Sort by Age/Skill/Health in Details Screen): the
   executable's two Details-arrow stubs ask Vv1SortStep which villager to
   select, and the Details portrait hook lets it draw its band.  Same
   loading rule as the other companions; fail-open. */
static int vv1_sort_resolve(void) {
    HMODULE companion;
    if (vv1_sort_state != 0) {
        return vv1_sort_state == 1;
    }
    vv1_sort_state = -1;
    companion = vvfp_startup_ships("VVFP VV1 Sort By.dll") ? vvfp_load_patcher_dll("VVFP VV1 Sort By.dll") : NULL;
    if (companion == NULL) {
        return 0;                 /* not shipped: the row is off */
    }
    vv1_sort_step = (vv1_sort_step_t)GetProcAddress(companion, "Vv1SortByStep");
    vv1_sort_draw = (vv1_sort_draw_t)GetProcAddress(companion, "Vv1SortByDraw");
    if (vv1_sort_step == NULL || vv1_sort_draw == NULL) {
        return 0;
    }
    vv1_sort_state = 1;
    return 1;
}

/* The executable's Details-arrow stubs (0x44A7FF / 0x44A8B4): the stock
   candidate and the direction; returns the index to select. */
#if VV_STORY_GAME == 1
int __stdcall Vv1SortStep(int candidate, int direction) {
    if (!vv1_sort_resolve()) {
        return candidate;
    }
    return vv1_sort_step(candidate, direction);
}
#endif

static void vv1_sort_bridge_draw(void *gameobj, void *record, void *draw_wrapper, const int *args) {
    if (vv1_sort_resolve()) {
        vv1_sort_draw(gameobj, record, draw_wrapper, args);
    }
}

static void vv1_parentage_bridge_tick(void) {
    if (vv1_parentage_resolve()) {
        vv1_parentage_tick();
    }
}

static void vv1_parentage_bridge_draw(void *gameobj, void *record,
                                      void *draw_wrapper, const int *args) {
    if (vv1_parentage_resolve()) {
        vv1_parentage_draw(gameobj, record, draw_wrapper, args);
    }
}

/* The executable's exact birth hook (the pregnancy tick sub_42E900, right
   after each of its four child-creation calls): the newborn's record,
   already named, and its mother's.  Forwarded to the parentage companion; a
   missing companion is a no-op. */
#if VV_STORY_GAME == 1
int __stdcall Vv1Born(void *child, void *mother) {
    if (!vv1_parentage_resolve()) {
        return 0;
    }
    return vv1_parentage_born(child, mother);
}

/* ---- The cross-check's orphan mask entries (orphan_masks.h) ---------------
   The table is kept by record and the file by roster: the identity each
   entry was stored with is vv1_mask_id (noted by the load's follow).  An
   orphan: a mask on a record nobody holds whose identity -- none, or one no
   villager in the records carries -- is no villager's. */
static vv_om_list g_vv1_om_asked;

static void vv1_om_put(int index, unsigned char value, unsigned int id) {
    unsigned char *slot = &VV_MASK_TABLE[index >> 1];
    *slot = (index & 1) ? (unsigned char)((*slot & 0x0F) | (value << 4))
                        : (unsigned char)((*slot & 0xF0) | value);
    vv1_mask_id[index] = id;
}

/* -1 until this slot's masks are loaded and followed onto the village. */
static int vv1_om_scan(int slot, vv_om_list *out) {
    static unsigned int live[VV_MASK_SLOTS];
    int i;
    out->count = 0;
    if (slot < 1 || slot != vv1_mask_prepare_slot() || !vv_sidecar_gate_ready(&vv1_mask_gate, slot)
        || vv1_mask_follow_pending || vv1_mask_live_roster(live) == 0) {
        return -1;
    }
    for (i = 0; i < VV_MASK_SLOTS; ++i) {
        unsigned char packed = VV_MASK_TABLE[i >> 1];
        unsigned char value = (unsigned char)((i & 1) ? packed >> 4 : packed & 0x0F);
        if (vv_om_orphan(value, live[i] != 0, vv1_mask_id[i], live, VV_MASK_SLOTS)) {
            vv_om_add(out, i, value, vv1_mask_id[i]);
        }
    }
    return out->count;
}

static int vvfp_xc_masks_scan(int game, int slot) {
    return game == 1 ? vv1_om_scan(slot, &g_vv1_om_asked) : 0;
}

/* 1 when nothing the scan noted is left undone: removed, or no longer an
   orphan; 0 when the masks cannot be told now or the change could not be
   made (the next scan finds them again). */
static int vvfp_xc_masks_repair(int game, int slot) {
    static vv_om_list now, gone;
    static const vv_om_table table = { vv1_om_put, vv1_mask_sidecar_save, 1 };
    char path[MAX_PATH];
    int done = 1;
    if (game == 1 && g_vv1_om_asked.count > 0) {
        done = 0;
        if (vv1_om_scan(slot, &now) >= 0) {
            vv_om_still(&g_vv1_om_asked, &now, &gone);
            done = gone.count == 0
                   || (vv1_mask_sidecar_path(path, sizeof(path), slot) && vv_om_commit(1, slot, path, &gone, &table));
        }
    }
    g_vv1_om_asked.count = 0;
    return done;
}

#if VV_STORY_GAME == 1
/* The Barrel of Babies bought and not delivered yet (native/shared/paid_purchases.h):
   its pending token 0x48D700 (1 bought, 2 the Tech screen closed and the
   delay counting) and delay counter 0x48D704, re-armed as 2 after a relaunch. */
#include "../shared/paid_purchases.h"
static const vv_paid_game VV1_PAID = {
    (volatile unsigned char *)0x0048D700, (volatile unsigned int *)0x0048D704, 2, "Virtual Villagers"
};

static void vv1_paid_tick(int slot) {
    static unsigned int live[VV_MASK_SLOTS];
    if (vv1_mask_live_roster(live) == 0) {
        return;
    }
    vv_paid_tick(1, slot, live, &VV1_PAID);
}

/* Bought island events do not change when the game's own island events come
   (native/shared/island_timer_keep.h): the Origins Island Event's write
   (0x456B47), the Story / Cheat Upgrades' arms (the host table below) and
   the trigger's own (0x4237BD and its four writes). */
#include "../shared/island_timer_keep.h"
#include "../shared/island_timer_vv1.inc"
static int __stdcall vv1_story_slot(void);
static int vv1_itk_roster(unsigned int *out) {
    return vv1_mask_live_roster(out);
}
static const itk_game VV1_ITK = {
    1, ITK_VV1_SITES, sizeof ITK_VV1_SITES / sizeof ITK_VV1_SITES[0], vv1_story_slot, vv1_itk_roster,
    "Virtual Villagers"
};

/* START OVER, OR THE TRIBE DELETED, IN THE SLOT OF THE VILLAGE IN MEMORY:
   called by "VVFP Save Reset.dll" (ResetDeletedTribe) before the game erases
   the village.  The Barrel's token and delay counter are process memory that
   only a change of slot cleared (the executable's slot stub), so a barrel
   bought and not yet delivered came to the new village started in the same
   slot.  It goes with the village that paid for it -- no refund: its tech
   points go with it, and the new village never paid (native/shared/
   paid_purchases.h vv_paid_village_reset).  A bought island event is the
   village's own timer, made anew with it; the keeper forgets it too.
   Another slot's tribe deleted from the menu leaves the village in memory
   as it is. */
void __stdcall VvfpOriginsVillageReset(int game, int slot) {
    if (game != 1 || slot < 1 || slot > 5 || slot != vv1_story_slot()) {
        return;
    }
    vv_paid_village_reset(&VV1_PAID);
    itk_village_reset(slot);
}
#endif

void __stdcall Vv1MaskTick(void) {
    int swept;
    int birth_dirty;
    int slot;
    vv1_numkeys_bridge();       /* number keys companion: loaded once, fail-open */
    vvfp_pathfinding_bridge(1); /* pathfinding companion: installs its detour once, fail-open */
    vv1_watering_bridge();      /* watering companion: installs its detour once, fail-open */
    vvfp_fix_huts_bridge(1);    /* fix-huts companion: once, fail-open */
    vvfp_lesson_cap_bridge(1);  /* lesson-cap companion: once, fail-open */
    vvfp_healers_study_bridge(1); /* healers-study companion: once, fail-open */
    vvfp_story_bridge(1);       /* story / cheat upgrades companion: once, fail-open */
    vvfp_cause_bridge(1);  /* cause of death companion: once, fail-open */
    vv1_parentage_bridge_tick(); /* parentage companion: watches for births, fail-open */
    slot = vv1_mask_prepare_slot();
    if (!slot) {
        return;  /* slot not captured yet -> no table or sidecar mutation */
    }
    /* The cross-check: once the village has been on screen a moment, a
       silent scan when the patcher's "Check logs automatically" is on, or
       the repairs Repair Saves & Logs approved -- never a prompt while the village
       is played; any question waits for the quit (crosscheck_bridge.h).  No
       village frame for a while (the menus, a load) is a new load to it. */
    vvfp_crosscheck_bridge(1, 1);
#if VV_STORY_GAME == 1
    vv1_paid_tick(slot);        /* a bought Barrel not delivered yet survives a quit */
    itk_install(&VV1_ITK);      /* bought island events keep the natural timer: once (game start made it) */
#endif
    if (!vv_sidecar_gate_ready(&vv1_mask_gate, slot)) {
        /* This slot's sidecar has not loaded: never read yet, or present but
           unopenable when last tried.  Retry here -- the load itself is a
           no-op inside the retry window -- and do nothing that would persist
           until it settles; a write now would replace masks still on disk. */
        vv1_mask_sidecar_load();
        if (!vv_sidecar_gate_ready(&vv1_mask_gate, slot)) {
            return;
        }
    }
    /* A table loaded before its village existed is moved to its villagers on
       the first frame they are on screen -- before the death sweep, which
       must judge records by the villagers in them, not the ones that were. */
    vv1_mask_follow_loaded();
    birth_dirty = VV_MASK_BIRTH_DIRTY != 0;
    swept = vv1_mask_sweep_dead();
    if (swept || birth_dirty) {
        /* Keep the dirty flag set when the sidecar cannot be written; a later
           frame retries instead of allowing the old sidecar entry to return
           after reload. */
        if (vv1_mask_sidecar_save()) {
            VV_MASK_BIRTH_DIRTY = 0;
        }
    }
    vv1_mask_roster_current();
}

/* GAME START.  "VVFP Startup.dll" calls this from the executable's call of
   WinMain -- the game's own thread, outside the loader lock, before the
   game has a window, a village or a save slot -- so every runtime
   companion is loaded and its detours written before the title screen, the
   slot menu and the first load-time catch-up (births, deaths, burials and
   arrivals that happened while the game was closed go through the same
   live hooks as normal play).  Only loads and installs: nothing here reads
   or writes the game's data or calls a game routine.  The per-frame things
   stay on Vv1MaskTick (the number keys' event watch, the parentage and
   cause-of-death ticks, the cross-check); each bridge below is install-once,
   so the tick's later calls are no-ops for the installs.  `game` is the
   executable's own number (1); `shipped` is
   this build's companion bits (native/shared/startup_companions.h). */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)game;
    vvfp_startup_note_shipped(shipped);   /* every bridge loads only what this build ships */
    VVFP_STARTUP_GUARDED(itk_install(&VV1_ITK));     /* bought island events keep the natural timer */
    VVFP_STARTUP_GUARDED(vv1_numkeys_resolve());     /* loaded; the event watch waits for the first frame */
    VVFP_STARTUP_GUARDED(vvfp_pathfinding_bridge(1));
    VVFP_STARTUP_GUARDED(vv1_watering_bridge());
    VVFP_STARTUP_GUARDED(vvfp_fix_huts_bridge(1));         /* loads and installs Builders and Healers Work First too */
    VVFP_STARTUP_GUARDED(vvfp_lesson_cap_bridge(1));
    VVFP_STARTUP_GUARDED(vvfp_healers_study_bridge(1));
    VVFP_STARTUP_GUARDED(vvfp_story_startup(1));
    VVFP_STARTUP_GUARDED(vvfp_cause_install_once(1));
    VVFP_STARTUP_GUARDED(vvfp_crosscheck_startup(1));   /* the quit check's hook, after the quit save (crosscheck_bridge.h) */
    VVFP_STARTUP_GUARDED(vv1_parentage_resolve());   /* loaded; its tick waits for the first frame */
    VVFP_STARTUP_GUARDED(vv1_sort_resolve());
}
#endif

static HINSTANCE module_instance;

/* None of this DLL's three dialog templates (IDD_ORIGINS_TECH,
   IDD_ORIGINS_VILLAGER, IDD_ORIGINS_APPEARANCE -- see the .rc file's
   "DIALOGEX 0, 0, ..." lines) specify DS_CENTER, so without this,
   DialogBoxParamA places each one at literal screen pixel (0,0) -- the
   real display's extreme top-left corner. That is easy to miss by
   accident in a small windowed game, but VV1 is an old game rendered at
   a small logical resolution that SDL scales up to fill the real
   display (SDL_RenderSetLogicalSize is imported and used for this).
   Once the real display is much larger than the game's own logical
   resolution, as it always is in fullscreen, a dialog pinned at (0,0)
   is effectively unreachable rather than merely off-center.

   Centers on the owner window's own current rect -- which SDL keeps
   accurate to the real on-screen window, fullscreen or windowed, unlike
   the game's internal logical resolution -- then clamps to that owner's
   monitor work area so the title bar and buttons stay fully reachable
   even if the owner window is smaller than the dialog or sits near a
   monitor edge. */
static void center_dialog_on_owner(HWND dialog) {
    HWND owner = GetWindow(dialog, GW_OWNER);
    RECT dlg_rect;
    RECT owner_rect;
    MONITORINFO monitor_info;
    int width;
    int height;
    int x;
    int y;

    if (owner == NULL || !IsWindow(owner)) {
        owner = GetForegroundWindow();
        if (owner != NULL && !IsWindow(owner)) {
            owner = NULL;
        }
    }
    if (!GetWindowRect(dialog, &dlg_rect)) {
        return;
    }
    width = dlg_rect.right - dlg_rect.left;
    height = dlg_rect.bottom - dlg_rect.top;

    if (owner != NULL && GetWindowRect(owner, &owner_rect)) {
        x = owner_rect.left + ((owner_rect.right - owner_rect.left) - width) / 2;
        y = owner_rect.top + ((owner_rect.bottom - owner_rect.top) - height) / 2;
    } else {
        x = (GetSystemMetrics(SM_CXSCREEN) - width) / 2;
        y = (GetSystemMetrics(SM_CYSCREEN) - height) / 2;
    }

    monitor_info.cbSize = sizeof(monitor_info);
    if (GetMonitorInfo(
            MonitorFromWindow(
                owner != NULL ? owner : dialog,
                MONITOR_DEFAULTTONEAREST
            ),
            &monitor_info
        )) {
        const RECT *work_rect = &monitor_info.rcWork;
        if (x + width > work_rect->right) {
            x = work_rect->right - width;
        }
        if (y + height > work_rect->bottom) {
            y = work_rect->bottom - height;
        }
        if (x < work_rect->left) {
            x = work_rect->left;
        }
        if (y < work_rect->top) {
            y = work_rect->top;
        }
    }

    SetWindowPos(dialog, NULL, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
}

/* Reported: the game's own view goes black behind the dialog while it's
   open, and (more importantly) stays black even after it closes.
   Two earlier attempts at fixing this from inside this DLL both failed
   badly enough to need a live revert:

   1. Calling the game's own native fullscreen leave/enter pair directly
      (raw hardcoded VAs through an engine singleton pointer) -- crashed
      the game immediately: the singleton's address turned out to fall
      inside a byte range this repo's own Origins village-wide payload
      already claims as scratch cave space, so on a patched build that
      address no longer holds what it holds in the stock exe.
   2. Forcing a synchronous RedrawWindow(..., RDW_UPDATENOW | RDW_FRAME)
      on the owner right after DialogBoxParamA returned -- hung the whole
      game instead (confirmed via process inspection: no crash dialog,
      just an unresponsive process that had to be force-closed), almost
      certainly by reentering something in SDL's or the driver's
      fullscreen present path from inside this DLL's own call stack
      before the game's own loop had a chance to resume on its own.

   The actual root cause (found by checking VV2's already-merged,
   playtest-confirmed fix for the identical symptom -- VV2 shares this
   exact file) is neither of those: in exclusive SDL fullscreen, the
   game's own SDL runtime minimizes the window the instant it loses
   focus to our modal dialog, dropping the player to the bare desktop
   behind it -- which is what reads as "black" and, apparently, is also
   what the freeze-on-close was: restoring from a real Win32-minimized
   state while SDL still believes it owns exclusive fullscreen is a
   known-hazardous transition. vv1_prep_fullscreen below heads this off
   before it happens, and vv1_surface_dialog (called from each dialog's
   own WM_INITDIALOG) makes sure the dialog itself is actually visible
   above the game's topmost fullscreen surface once it doesn't minimize
   out from under it. Neither call touches game internals: both are
   standard, documented Win32/SDL APIs against the game's own
   already-loaded SDL2.dll and our own dialog window. */
static void vv1_surface_dialog(HWND window) {
    SetWindowPos(
        window, HWND_TOPMOST, 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
    );
    SetForegroundWindow(window);
}

static void vv1_prep_fullscreen(void) {
    HMODULE sdl = GetModuleHandleA("SDL2.dll");
    if (sdl != NULL) {
        typedef int(__cdecl * set_hint_t)(const char *, const char *);
        set_hint_t set_hint = (set_hint_t)GetProcAddress(sdl, "SDL_SetHint");
        if (set_hint != NULL) {
            set_hint("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS", "0");
        }
    }
}

enum {
    IDD_ORIGINS_TECH = 201,
    IDD_ORIGINS_VILLAGER = 202,
    IDD_ORIGINS_APPEARANCE = 203,
    ID_BUY_FIRST = 1000,
    ID_BUY_LAST = 1011,   /* row 11 = Change Appearance for All (always-Buy) */
    ID_CHECK_FIRST = 1100,
    /* IDC_HEAD_PREVIEW/IDC_BODY_PREVIEW: owner-draw STATIC controls that
       preview the real head/body sprite cropped from the stock game art
       (see appearance_draw below) -- these reuse the same control IDs the
       plain-text labels used before this dialog grew real art. */
    IDC_HEAD_PREVIEW = 2000,
    ID_HEAD_PREV = 2001,
    ID_HEAD_NEXT = 2002,
    IDC_BODY_PREVIEW = 2010,
    ID_BODY_PREV = 2011,
    ID_BODY_NEXT = 2012,
    ID_MASK_PREV = 2020,
    IDC_MASK_LABEL = 2021,
    ID_MASK_NEXT = 2022,
    /* Owner-draw mask preview, matching VV5's picker layout for parity. */
    IDC_MASK_PREVIEW = 2023,
    IDB_HEAD_M = 3001,
    IDB_HEAD_F = 3002,
    IDB_BODY_M = 3011,
    IDB_BODY_F = 3012,
    /* One 40-wide column, six 65px rows: row 0 blank for "(None)", rows 1-5
       the five masks head-on. Built by build_vv1_heathen_mask_sheets.py, so
       the strip is indexed by the mask value directly. */
    IDB_MASK = 3021,
    STATE_VILLAGER = 0x10000,
    STATE_VILLAGE_WIDE = 0x20000,
    STATE_RUNNING_ONLY = 0x40000,
    STATE_VILLAGE_WIDE_BUY = 0x80000
};

/* Every strip built by scripts/build_vv1_appearance_bitmaps.py is a single
   40-wide column holding all 20 variant rows stacked vertically (one
   villager-record index per row), 65 pixels tall each -- exactly the cell
   geometry the stock exe's own sprite-sheet loader computes for these same
   source images (see that script's docstring for the decompiled proof). */
#define APPEARANCE_CELL_W 40
#define APPEARANCE_CELL_H 65

/* Only one appearance picker can be open at a time (it is a modal dialog),
   so a single file-scope slot for its working state is sufficient -- this
   mirrors module_instance above, which is the same kind of single-instance
   global already used in this file. The tech-point balance check and
   charge live in the caller (the same reused code path every other
   Villager Upgrades row already charges through), not here: this dialog
   only ever previews and either keeps or reverts the head/body fields.

   valid_count is a fixed 20 for both fields and both sexes, because that is
   how many options the ART holds: VV1's head atlases are 280x1300, twenty 65px
   rows, and each sex has four 640x650 body sheets -- 400 cells of 64x65 at 20
   animation frames, so twenty bodies.

   Villager creation rolls RNG(19) for males and RNG(20) for everyone else, so
   the engine never ASSIGNS male index 19. That is a property of creation, not
   of the art: index 19 exists and the stock renderer draws it. Sizing the
   picker to the RNG range is what used to cap males at 19, and it left a
   golden child whose appearance had been changed with no way to cycle back to
   gold. Do not reintroduce that cap. */
static struct {
    unsigned char *villager;
    int original_head;
    int original_body;
    int original_mask;
    int valid_count;
    int male;
    /* Set once the player accepts the head-genetics warning below, so it
       only ever shows once per picker session (the OFFICIAL spreadsheet's
       "changing it first shows..." wording), not on every arrow click. */
    int head_warned;
} appearance_state;

static const char *vv1_mask_name(int mask) {
    switch (mask) {
        case 1: return "Blue Mask";
        case 2: return "Orange Mask";
        case 3: return "Red Mask";
        case 4: return "Purple Mask";
        case 5: return "Tribal Chief Mask";
        default: return "(None)";
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        module_instance = instance;
    }
    return TRUE;
}

/* A pending Island Event or Barrel of Babies must not be sold again: both
   are queued by writing a value that may already be there -- the countdown
   zeroed, the barrel flag set -- so the second purchase changes nothing
   while still charging full price. That is the reported bug.

   The executable sets these bits while it builds the menu's state word, and
   the row is then drawn as a disabled "Unavailable" button. Refusing the
   click outright, rather than after it, is what makes this free: a refusal
   message would need a string, and these executables' string blocks are
   full (VV2's has 4 spare bytes).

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

/* Why a tech-menu row is blocked, or BLOCK_NONE when it is not.

   These rows used to be drawn as a disabled button reading "Unavailable",
   which is accurate and useless: it tells the player the upgrade cannot be
   bought without telling them why, or whether waiting will help. The two
   causes are completely different -- one clears itself in a few seconds, the
   other needs the player to do something about their village -- so the row
   now stays CLICKABLE and clicking it explains which applies.

   Villager-menu rows are never affected. Shared by every game's dialog
   (VV2 includes this file; the others carry their own copy). */
/* Per-row block reasons for the dialog currently on screen. The dialog is
   modal and only ever one exists, so a file-static array is enough and keeps
   this off the DLL's exported surface. Sized to the largest row count any of
   these games declares (14 in VV1's tech menu). */
#define ROW_STATE_MAX 16
static int block_reasons[ROW_STATE_MAX];

enum {
    BLOCK_NONE = 0,
    BLOCK_ALREADY_PENDING = 1,  /* one of these is already queued */
    BLOCK_NO_VILLAGER_SLOTS = 2 /* the village has no room for the children */
};

/* island_timer_keep.h (included by each game's own part of this file): a
   bought island event is on its way until the game's trigger delivers it. */
static int itk_on_its_way(void);

static int row_block_reason(int villager_menu, int row, long state) {
    if (villager_menu) {
        return BLOCK_NONE;
    }
    /* The executable's bit reads the timer "due within five seconds" of the
       purchase.  The Tech screen pauses the game, so an event bought there
       stays due, undelivered, while the screen is open; once the menu was
       built again five seconds on (after another purchase), the bit was
       clear and a second Island Event could be bought -- two charges, one
       event.  The keeper says "on its way" until the trigger has delivered
       it, whatever the clock. */
    if (row == PENDING_ROW_ISLAND && ((state & STATE_ISLAND_PENDING) != 0 || itk_on_its_way())) {
        return BLOCK_ALREADY_PENDING;
    }
    if (row != PENDING_ROW_BARREL) {
        return BLOCK_NONE;
    }
    /* Capacity is checked FIRST. Both bits can be set at once -- a queued
       barrel and a full village are independent -- and "no room" is the more
       actionable of the two, since waiting clears the queue but not the
       village. */
    if ((state & STATE_BARREL_NO_ROOM) != 0) {
        return BLOCK_NO_VILLAGER_SLOTS;
    }
    if ((state & STATE_BARREL_PENDING) != 0) {
        return BLOCK_ALREADY_PENDING;
    }
    return BLOCK_NONE;
}

/* The text shown when the player clicks a blocked row.

   Deliberately concrete about what to DO next. "Unavailable" left a player
   who had just paid for an event unsure whether the purchase had failed,
   whether the game was broken, or whether they should keep clicking. */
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
    return "A barrel of babies has already been bought and is on its way.\n\n"
           "It arrives a few seconds after this screen closes. Buying it again "
           "would charge you a second time for the same barrel, so close this "
           "screen and wait for it to arrive.";
}

#if VV_STORY_GAME == 1
#include "../shared/village_change_log.h" /* what each Origins purchase changed, in the Births and Conceptions log */

/* ---- Everything an Origins purchase changes is logged (the owner, 2026-12-06: "everything is important and
   must be logged for everything in all vv and vf games") ----

   The villagers: vv_change_log_begin when the player has confirmed a row that changes them, and
   vv_change_log_end with the row's name once its result says it ran; the Parentage Export writes the Age,
   Skills, Likes and dislikes, Health and Job records itself.  The executable does most of these rows, so the
   begin is taken in ShowOriginsPermanentChangeConfirm (before any of its writes) and the end in the row's
   result export.  The village: one "Village changed" record per Island Event, Barrel of Babies and doubler
   bought or removed.  Time Warp and each step of Choose Time Skip Amount: one "Time warp" record.

   The confirmed row is remembered until its own result arrives: a result for any other row, or a row whose
   purchase ended without a result (not enough tech points, nothing to change), never ends it, and the next
   confirmation replaces it.  Without the Parentage Export every call does nothing. */
#define VV1_LOG_GAME 1
#define VV1_LOG_WORLD (*(unsigned char *volatile *)(UINT_PTR)0x0048AEDCu)   /* the village object */
#define VV1_LOG_TECH 0xA2FC              /* tech points (the menus' own afford checks) */
#define VV1_LOG_TECH_DOUBLER 0x9E90      /* the Tech menu's do_tech_doubler / remove_doubler */
#define VV1_LOG_FOOD_DOUBLER 0x9E94      /* do_food_doubler / remove_food_doubler */

static int vv1_log_row = -1;             /* the confirmed row awaiting its result; -1 none */
static int vv1_log_detail;               /* 1: a Villager Details row, 0: a Tech row */
static int vv1_log_tech_before;          /* tech points when it was confirmed */
static int vv1_log_flag_before;          /* the doubler's flag when it was confirmed */

/* The rows' names as the player sees them on the buttons (English). */
static const char *vv1_log_name(int is_detail, int row) {
    static const char *const detail[4] = {
        "Grant Youth", "Grant Full Mastery", "Grant Running", "Set Age to 18"
    };
    static const char *const tech[11] = {
        "Time Warp", "Island Event", "Barrel of Babies", "Tech Point Doubler", "Food Point Doubler",
        "Full Heal / Cure All", "Grant Running to All Villagers", "Grant Full Mastery to All Villagers",
        "All Villagers are Exactly 18", "Equal Division of Labor (Includes Parenting)",
        "Equal Division of Labor (No Parenting)"
    };
    if (is_detail) {
        return row >= 0 && row < 4 ? detail[row] : NULL;
    }
    return row >= 0 && row < 11 ? tech[row] : NULL;
}

/* The player pressed OK on (is_detail, row): nothing has changed yet. */
static void vv1_log_confirmed(int is_detail, int row) {
    unsigned char *world = VV1_LOG_WORLD;
    vv1_log_row = -1;
    if (vv1_log_name(is_detail, row) == NULL || (!is_detail && row == 0)) {
        return;                          /* Change Appearance (its own records), Time Warp (its own box) */
    }
    vv1_log_detail = is_detail;
    vv1_log_row = row;
    vv1_log_tech_before = world != NULL ? *(int *)(world + VV1_LOG_TECH) : 0;
    vv1_log_flag_before = 0;
    if (!is_detail && row >= 1 && row <= 4) {
        if (world != NULL && row >= 3) {
            vv1_log_flag_before = *(int *)(world + (row == 3 ? VV1_LOG_TECH_DOUBLER : VV1_LOG_FOOD_DOUBLER)) != 0;
        }
        return;                          /* the village's own rows: no villager changes */
    }
    vv_change_log_begin(VV1_LOG_GAME);
}

/* 1 when (is_detail, row) is the confirmed row awaiting its result; it is forgotten either way. */
static int vv1_log_take(int is_detail, int row) {
    int match = vv1_log_row >= 0 && vv1_log_row == row && vv1_log_detail == is_detail;
    if (match) {
        vv1_log_row = -1;
    }
    return match;
}

/* The confirmed row's result: it ran, so what it changed in the villagers is written. */
static void vv1_log_villagers_changed(int is_detail, int row) {
    if (vv1_log_take(is_detail, row)) {
        vv_change_log_end(VV1_LOG_GAME, vv1_log_name(is_detail, row));
    }
}

/* One "Village changed" record: `what` (lines), the tech points spent when they changed, the row. */
static void vv1_log_village(int row, const char *what, int tech_before, int with_tech) {
    char lines[384];
    char line[128];
    unsigned char *world = VV1_LOG_WORLD;
    lstrcpyA(lines, what);
    if (with_tech && world != NULL && *(int *)(world + VV1_LOG_TECH) != tech_before) {
        wsprintfA(line, "  Tech points: %d -> %d\n", tech_before, *(int *)(world + VV1_LOG_TECH));
        lstrcatA(lines, line);
    }
    wsprintfA(line, "  Changed by: %s\n", vv1_log_name(0, row));
    lstrcatA(lines, line);
    vv_change_log_village(VV1_LOG_GAME, VV_KIND_VILLAGE, lines);
}

/* Island Event, Barrel of Babies or a doubler bought ("<row> completed."). */
static void vv1_log_village_bought(int row) {
    char what[128];
    unsigned char *world = VV1_LOG_WORLD;
    int now;
    if (!vv1_log_take(0, row)) {
        return;
    }
    if (row == 1 || row == 2) {
        wsprintfA(what, "  %s: on its way\n", vv1_log_name(0, row));
    } else {
        now = world != NULL && *(int *)(world + (row == 3 ? VV1_LOG_TECH_DOUBLER : VV1_LOG_FOOD_DOUBLER)) != 0;
        wsprintfA(what, "  %s: %s -> %s\n", vv1_log_name(0, row), vv1_log_flag_before ? "on" : "off",
                  now ? "on" : "off");
    }
    vv1_log_village(row, what, vv1_log_tech_before, 1);
}

/* A doubler removed ("<row> was removed."): the executable's remove_doubler cleared its flag (it is only
   reached for an owned doubler, with no confirmation and no charge). */
static void vv1_log_village_removed(int row) {
    char what[128];
    wsprintfA(what, "  %s: on -> off\n", vv1_log_name(0, row));
    vv1_log_village(row, what, 0, 0);
}

/* The speed's English name for the "Time warp" record (vv1_speed_name below is the player's language). */
static const char *vv1_log_speed(int speed);

/* One "Time warp" record: `years` at `speed`, the world clock `before` -> `after` seconds. */
static void vv1_log_time_warp(int years, int speed, int before, int after, const char *changed_by) {
    char lines[256];
    wsprintfA(lines, "  Time: %d years (%s speed)\n  World clock: %d -> %d (seconds)\n  Changed by: %s\n",
              years, vv1_log_speed(speed), before, after, changed_by);
    vv_change_log_village(VV1_LOG_GAME, VV_KIND_TIME_WARP, lines);
}
#endif

/* ---- Skill-preference rows (A New Home and The Lost Children) -------------
   Three Tech-screen rows beside the two Equal Division of Labor rows.

   Clear All Skill Preferences -- the owner (2026-10-11): "add an option to
   uncheck all skill preferences too! (All games). Should cost half the equal
   division of labor cost."  It unchecks the job-preference checkmark of every
   villager Equal Division would set, so each villager chooses their own work
   again as in the stock game.  Skills are not touched.  "No preference" is the
   value the game itself gives a new villager: 0 in both games (A New Home's
   creation 0x43C3F6 / 0x43C8D8 store 0 into +0x3D0; The Lost Children's
   0x44C979 / 0x44CF6E / 0x44D2B5 store 0 into +0x7F8), and both choosers treat
   0 as none (`dec eax; cmp eax,4; ja`).  500,000 tech points.

   Check Highest Skill (Includes Parenting) / (No Parenting) -- the owner:
   "automatically checks the preferences of the villager's highest skill (has
   no Parenting and with Parenting options)".  Each villager's preference is
   set to the job of the skill they have the most progress in; the No
   Parenting version leaves Parenting out of the comparison.  Ties go to the
   first job in the Skills list order (Farming, Building, Research, Healing,
   Parenting).  A villager with no progress in any compared skill keeps their
   preference.  The preference is one value, so setting it replaces any other
   checkmark, exactly as Equal Division does.  1,000,000 tech points each, the
   price of the matching Equal Division variant (the owner set no price).

   Job codes and the skill each rates are the stock choosers' own (A New Home
   0x439C53, The Lost Children 0x449DD2; see tests/
   test_equal_division_skill_priority.py), in the Skills list order.

   Every price goes through vvfp_story_price, so the Story / Cheat
   free-upgrades mode makes it 0.  The rows are handled here, in the
   companion, from start to finish (confirm, afford check, change, one charge,
   result): the executables' menu caves have no room for more rows, and
   nothing about them needs the executable, so they behave the same in every
   population mode.  The village is reached through the same globals the
   Story / Cheat companion uses: A New Home's world 0x48AEDC (tech points
   +0xA2FC, the villager array +0xADE8 -- the very array Equal Division walks),
   The Lost Children's world 0x4997BC (tech points +0x2EADC) and its
   record-array getter 0x44F4E0 (the one Equal Division is given).
   Eligibility is Equal Division's own: A New Home skips the Golden Child, as
   Equal Division does; The Lost Children has none.  Nothing is charged unless
   at least one checkmark really changes. */
#define VV_PREFS_CLEAR 0
#define VV_PREFS_HIGHEST_PARENTING 1
#define VV_PREFS_HIGHEST_NO_PARENTING 2
#define VV_CLEAR_PREFS_COST 500000
#define VV_HIGHEST_SKILL_COST 1000000

static void vv1_format_cost(int value, char *out);

#if VV_STORY_GAME == 1
/* What the rows changed in the villagers, "Changed by: <the row's English name>". */
static void vv1_prefs_logged(int kind) {
    static const char *const name[3] = {
        "Clear All Skill Preferences", "Check Highest Skill (Includes Parenting)",
        "Check Highest Skill (No Parenting)"
    };
    vv_change_log_end(VV1_LOG_GAME, name[kind >= 0 && kind < 3 ? kind : 2]);
}
#define VV_PREFS_LOGGED(kind) vv1_prefs_logged(kind)
#elif VV_STORY_GAME == 2
#include "../shared/village_change_log.h" /* what each Origins purchase changed, in the Births and Conceptions log */
/* The Lost Children: the same records, "Changed by: <the row's English name>"
   (the owner, 2026-12-06: "everything is important and must be logged for
   everything in all vv and vf games"). */
static void vv2_log_prefs(int kind) {
    static const char *const name[3] = {
        "Clear All Skill Preferences", "Check Highest Skill (Includes Parenting)",
        "Check Highest Skill (No Parenting)"
    };
    vv_change_log_end(2, name[kind >= 0 && kind < 3 ? kind : 2]);
}
#define VV_PREFS_LOGGED(kind) vv2_log_prefs(kind)
#else
#define VV_PREFS_LOGGED(kind) ((void)0)
#endif

static const char *vv_prefs_name(int kind) {
    switch (kind) {
    case VV_PREFS_CLEAR: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv_prefs_name.s0", "Clear All Skill Preferences", 0);
    case VV_PREFS_HIGHEST_PARENTING: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv_prefs_name.s1", "Check Highest Skill (Includes Parenting)", 0);
    default: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv_prefs_name.s2", "Check Highest Skill (No Parenting)", 0);
    }
}

/* The job (0..4, Skills list order) of the villager's highest compared skill,
   or -1 when no compared skill has any progress.  Strictly-higher wins, so a
   tie keeps the earlier job. */
static int vv_prefs_highest(const unsigned char *rec, const int *skill_offset, int jobs) {
    int best = -1, best_value = 0, s;
    for (s = 0; s < jobs; ++s) {
        int value = *(const int *)(rec + skill_offset[s]);
        if (value > best_value) {
            best_value = value;
            best = s;
        }
    }
    return best;
}

static int vv_prefs_purchase(HWND owner, int kind) {
    static const char *const job_name[5] = {
        "Farming", "Building", "Research", "Healing", "Breeding"
    };
    char message[768];
    char line[192];
    char cost_text[16];
    unsigned char *world;
    unsigned char *records;
    unsigned char *rec;
    int price = vvfp_story_price(VV_STORY_GAME,
        kind == VV_PREFS_CLEAR ? VV_CLEAR_PREFS_COST : VV_HIGHEST_SKILL_COST);
    int jobs = kind == VV_PREFS_HIGHEST_PARENTING ? 5 : 4;
    int eligible = 0, changed = 0, set = 0, golden = 0, no_progress = 0, i, pass, s;
    int repaired = 0, skill_base;
    int male_count[5] = {0, 0, 0, 0, 0};
    int female_count[5] = {0, 0, 0, 0, 0};
    int pref_offset, sex_offset, male_value;
#if VV_STORY_GAME == 1
    static const int job_code[5] = { 1, 4, 3, 5, 2 };
    static const int skill_offset[5] = { 0x3C4, 0x3C0, 0x3CC, 0x3C8, 0x3BC };
    const int tech_offset = 0xA2FC, stride = VV_RECORD_STRIDE;
    pref_offset = 0x3D0;
    skill_base = 0x3BC;
    sex_offset = VV_GENDER_OFFSET;
    male_value = VV_GENDER_MALE;
    world = *(unsigned char **)(UINT_PTR)0x0048AEDCu;
    records = world != NULL ? *(unsigned char **)(world + 0xADE8) : NULL;
#else
    static const int job_code[5] = { 1, 5, 4, 3, 2 };
    static const int skill_offset[5] = { 0x7EC, 0x7E8, 0x7F4, 0x7F0, 0x7E4 };
    const int tech_offset = 0x2EADC, stride = 0xE48C;
    pref_offset = 0x7F8;
    skill_base = 0x7E4;
    sex_offset = 0x538;
    male_value = 1;
    world = *(unsigned char **)(UINT_PTR)0x004997BCu;
    /* the record array the getter 0x44F4E0 keeps at 0x499F24: read, never the getter, which builds it */
    records = world != NULL ? *(unsigned char *volatile *)(UINT_PTR)0x00499F24u : NULL;
#endif
    vv1_format_cost(price, cost_text);
    wsprintfA(message,
              vvfp_tr("vvfp.origins/vv1_origins_icons.vv_prefs_purchase.s5",
                      "Do you want to buy %s for %s tech points?\r\nPress OK to confirm, or Cancel.", 400),
              vv_prefs_name(kind), cost_text);
    if (vvfp_message_box(owner, message, "Origins Upgrades",
                    MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND) != IDOK) {
        return 0;
    }
    if (world == NULL || records == NULL) {
        MessageBoxA(owner, "No villagers were eligible. No tech points have been deducted.",
                    "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    if (*(int *)(world + tech_offset) < price) {
        MessageBoxA(owner, "Not enough tech points.", "Origins Upgrades",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
#if VV_STORY_GAME == 1
    /* Confirmed and affordable: the villagers as they are now, for the
       records of what this changes (its skill resets included). */
    vv_change_log_begin(VV1_LOG_GAME);
#elif VV_STORY_GAME == 2
    vv_change_log_begin(2);             /* the same, in The Lost Children */
#endif
    /* Reset obviously corrupted skills (native/shared/skill_repair.h) of
       the villagers this purchase acts on, before anything reads them.  The
       player has confirmed; a reset stays even if nothing else changes. */
    for (i = 0, rec = records; i < 256; ++i, rec += stride) {
#if VV_STORY_GAME == 1
        if (rec[VV_OCCUPIED_OFFSET] == 0 || *(const int *)(rec + 0x344) <= 0
            || VV_IS_GOLDEN_CHILD(rec)) {
            continue;
        }
#else
        if (rec[0x30] == 0 || *(const int *)(rec + 0x52C) <= 0) {
            continue;
        }
#endif
        repaired += vv_repair_int_skills(rec, skill_base, 5);
    }
    /* Pass 0 counts what would change; pass 1 writes, only if something
       would.  A no-change purchase therefore writes nothing else and costs
       nothing. */
    for (pass = 0; pass < 2; ++pass) {
        for (i = 0, rec = records; i < 256; ++i, rec += stride) {
            int target;
#if VV_STORY_GAME == 1
            if (rec[VV_OCCUPIED_OFFSET] == 0 || *(const int *)(rec + 0x344) <= 0) {
                continue;
            }
            if (VV_IS_GOLDEN_CHILD(rec)) {
                golden += pass == 0;
                continue;
            }
#else
            if (rec[0x30] == 0 || *(const int *)(rec + 0x52C) <= 0) {
                continue;
            }
#endif
            if (kind == VV_PREFS_CLEAR) {
                target = 0;
            } else {
                s = vv_prefs_highest(rec, skill_offset, jobs);
                if (s < 0) {
                    no_progress += pass == 0;
                    continue;
                }
                target = job_code[s];
                if (pass == 0) {
                    ++set;
                    if (*(const int *)(rec + sex_offset) == male_value) {
                        ++male_count[s];
                    } else {
                        ++female_count[s];
                    }
                }
            }
            if (pass == 0) {
                ++eligible;
                changed += *(const int *)(rec + pref_offset) != target;
            } else {
                *(int *)(rec + pref_offset) = target;
            }
        }
        if (pass == 0) {
            if (eligible == 0 && (kind == VV_PREFS_CLEAR || no_progress == 0)) {
                if (repaired > 0) {
                    VV_PREFS_LOGGED(kind);   /* the skill resets stay */
                }
                MessageBoxA(owner, "No villagers were eligible. No tech points have been deducted.",
                            "Origins Upgrades",
                            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
                return 0;
            }
            if (changed == 0) {
                if (repaired > 0) {
                    VV_PREFS_LOGGED(kind);   /* the skill resets stay */
                }
                if (kind == VV_PREFS_CLEAR) {
                    lstrcpyA(message, "Every villager's skill preference is already cleared. "
                                      "No tech points have been deducted.");
                } else {
                    lstrcpyA(message, "Every villager already has their highest skill checked. "
                                      "No tech points have been deducted.");
                    if (no_progress > 0) {
                        wsprintfA(line, "\r\n\r\nSkipped %d %s: no skill progress yet.",
                                  no_progress, no_progress == 1 ? "Villager" : "Villagers");
                        lstrcatA(message, line);
                    }
                }
                vv_append_skill_repairs(message, repaired);
                MessageBoxA(owner, message, "Origins Upgrades",
                            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
                return 0;
            }
        }
    }
    *(int *)(world + tech_offset) -= price;
    VV_PREFS_LOGGED(kind);
    if (kind == VV_PREFS_CLEAR) {
        wsprintfA(message, "Cleared %d %s Skill Preferences.",
                  changed, changed == 1 ? "Villager's" : "Villagers'");
    } else {
        wsprintfA(message, "Set %d %s Job Preferences.",
                  set, set == 1 ? "Villager's" : "Villagers'");
        for (s = 0; s < jobs; ++s) {
            int total = male_count[s] + female_count[s];
            wsprintfA(line, "\r\n\r\n%s: %d %s (%d Male, %d Female).",
                      job_name[s], total, total == 1 ? "Villager" : "Villagers",
                      male_count[s], female_count[s]);
            lstrcatA(message, line);
        }
        if (no_progress > 0) {
            wsprintfA(line, "\r\n\r\nSkipped %d %s: no skill progress yet.",
                      no_progress, no_progress == 1 ? "Villager" : "Villagers");
            lstrcatA(message, line);
        }
    }
#if VV_STORY_GAME == 1
    wsprintfA(line, "\r\n\r\nSkipped %d %s: is Golden Child.",
              golden, golden == 1 ? "Villager" : "Villagers");
    lstrcatA(message, line);
#else
    (void)golden;
#endif
    vv_append_skill_repairs(message, repaired);
    MessageBoxA(owner, message, "Origins Upgrades",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return 1;
}

/* The rows' Buy buttons, outside the executable's ID_BUY_FIRST..LAST range:
   the companion handles them and the executable never sees them.  Returns
   the row kind, or -1 for any other control. */
static int vv_prefs_kind_of(unsigned int command, unsigned int first_id) {
    if (command >= first_id && command <= first_id + 2) {
        return (int)(command - first_id);
    }
    return -1;
}

#if VV_STORY_GAME == 1
#define VV1_PREFS_FIRST_ID 1012   /* 1012 Clear, 1013 / 1014 Check Highest Skill */
#endif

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
        int village_wide_buy = (lparam & STATE_VILLAGE_WIDE_BUY) != 0;
        int row_count = villager_menu
            ? 5
            : ((lparam & STATE_RUNNING_ONLY) != 0
                ? 7
                : ((lparam & STATE_VILLAGE_WIDE) != 0 ? 9 : 6));
        int row;
        int blocked;
        center_dialog_on_owner(window);
        vv1_surface_dialog(window);
        for (row = 0; row < ROW_STATE_MAX; ++row) {
            block_reasons[row] = BLOCK_NONE;
        }
        /* Only rows 0-8 carry a status-badge ICON (ID_CHECK_FIRST+row) in the
           two-column .rc; the Equal Division rows (9/10) and Change Appearance
           for All (11) have no badge at all (matching VV2's layout, where those
           rows never report an "owned" state), so there is nothing to hide for
           them -- their GetDlgItem is NULL and ShowWindow is a no-op even if
           the bound reached them.  Hide all badges up front; the loop below
           re-shows the ones whose owned bit is set. */
        /* Hide EVERY badge the dialog can carry, not just the first nine.
           The tech menu runs to 14 rows (6 base + 3 village-wide grants +
           Complete/Reset Collections + two Equal Division rows + Change
           Appearance for All).  The resource creates those badges VISIBLE, so
           stopping at 9 left rows 9-13 showing a green checkmark permanently,
           whatever the player owned.  The show loop below re-shows only the
           rows whose owned bit is set, and the exe sets only bits 3 and 4 --
           the Tech and Food Point Doublers -- so those two rows are the only
           ones that can ever display a checkmark, and only while owned in the
           current save.  GetDlgItem returns NULL for a row this game does not
           declare and ShowWindow(NULL, ...) is a harmless no-op. */
        for (row = 0; row < 14; ++row) {
            ShowWindow(GetDlgItem(window, ID_CHECK_FIRST + row), SW_HIDE);
        }
        for (row = 0; row < row_count; ++row) {
            blocked = row_block_reason(villager_menu, row, (long)lparam);
            if (blocked != BLOCK_NONE) {
                /* Leave the button ENABLED. A disabled button swallows the
                   click, so there is nothing to explain the refusal with --
                   which is the whole complaint about "Unavailable". The
                   WM_COMMAND handler below intercepts the click, shows the
                   reason, and does NOT close the dialog or charge anything. */
                block_reasons[row] = blocked;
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
                    SetDlgItemTextA(window, ID_BUY_FIRST + row, "Done");
                    EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), FALSE);
                } else if (village_wide_buy && row >= 6) {
                    SetDlgItemTextA(window, ID_BUY_FIRST + row, "Buy");
                    EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), TRUE);
                } else {
                    SetDlgItemTextA(window, ID_BUY_FIRST + row, "Remove");
                }
            } else if ((lparam & (1 << (8 + row))) != 0) {
                SetDlgItemTextA(window, ID_BUY_FIRST + row, "Unavailable");
                EnableWindow(GetDlgItem(window, ID_BUY_FIRST + row), FALSE);
            }
        }
        /* Story / Cheat Upgrades: every price reads 0, and the Tech menu
           gains Pick Island Event. */
        vvfp_story_relabel(VV_STORY_GAME, window);
        if (!villager_menu) {
            vvfp_story_add_pick_button(VV_STORY_GAME, window);
            /* Revive Buried/Disappeared Villagers: last, its place found among every story button. */
            vvfp_story_add_revive_button(VV_STORY_GAME, window);
        }
        return TRUE;
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        if (command == VVFP_STORY_REVIVE_ID) {
            /* Revive Buried/Disappeared Villagers: not an island event, no lock. */
            if (vvfp_story_revive_clicked(VV_STORY_GAME, window)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
        if (command == VVFP_STORY_PICK_ID || command == VVFP_STORY_CUSTOM_ID
            || command == VVFP_STORY_TIME_SKIP_ID) {
            /* Pick Island Event and Custom Island Event share the Island
               Event row's lock (Choose Time Skip Amount ignores it). */
            if (vvfp_story_pick_clicked(
                    VV_STORY_GAME, window, (int)command,
                    block_reasons[PENDING_ROW_ISLAND] != BLOCK_NONE
                        ? block_reason_text(block_reasons[PENDING_ROW_ISLAND], PENDING_ROW_ISLAND)
                        : NULL)) {
                EndDialog(window, -1);
            }
            return TRUE;
        }
#if VV_STORY_GAME == 1
        if (vv_prefs_kind_of(command, VV1_PREFS_FIRST_ID) >= 0) {
            /* Clear All Skill Preferences / Check Highest Skill: the whole
               purchase happens here; the menu stays open, as it reopens
               after the executable's own rows. */
            vv_prefs_purchase(window, vv_prefs_kind_of(command, VV1_PREFS_FIRST_ID));
            return TRUE;
        }
#endif
        if (command >= ID_BUY_FIRST && command <= ID_BUY_LAST) {
            int clicked = (int)(command - ID_BUY_FIRST);
            if (clicked >= 0 && clicked < ROW_STATE_MAX
                && block_reasons[clicked] != BLOCK_NONE) {
                /* Explain and stay open. Returning the row here would run the
                   purchase path and charge for it. */
                MessageBoxA(window,
                            block_reason_text(block_reasons[clicked], clicked),
                            "Not right now",
                            MB_OK | MB_ICONINFORMATION);
                return TRUE;
            }
            EndDialog(window, (INT_PTR)clicked);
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

/* ---- Story / Cheat Upgrades host (Custom Island Event) -----------------
   The story companion's view of this companion: the save slot the mask
   sidecar is keyed by, and a single villager's mask, set exactly as the
   Change Appearance chooser commits one (the nibble table, then the
   sidecar).  The Lost Children textually includes this file and defines its
   own host after the include. */
#if VV_STORY_GAME == 1
static int __stdcall vv1_story_slot(void) {
    return vv_current_save_slot(1, vv1_mask_current_slot());
}

static int __stdcall vv1_story_mask_get(void *record) {
    return vv1_mask_get((unsigned char *)record);
}

static int __stdcall vv1_story_mask_set(void *record, int mask) {
    if (mask < 0 || mask >= VV_MASK_COUNT || vv1_mask_index((unsigned char *)record) < 0) {
        return 0;
    }
    vv1_mask_set((unsigned char *)record, (unsigned char)mask);
    return vv1_mask_get((unsigned char *)record) == mask && vv1_mask_sidecar_save();
}

/* Choose Time Skip Amount: defined with the Time Warp below. */
static int __stdcall vv1_story_time_skip_step(int years);
static int __stdcall vv1_story_time_skip_settled(void);
static int __stdcall vv1_story_time_skip_running(void);

static const vvfp_story_host *vvfp_story_host_table(void) {
    static const vvfp_story_host host = {
        sizeof(vvfp_story_host), vv1_story_slot, vv1_story_mask_get, vv1_story_mask_set, NULL,
        vv1_story_time_skip_step, vv1_story_time_skip_settled, vv1_story_time_skip_running,
        itk_story_arming, itk_story_on_its_way
    };
    return &host;
}
#endif

static int show_upgrade_menu(int villager_menu, int dialog_state) {
    int resource = villager_menu ? IDD_ORIGINS_VILLAGER : IDD_ORIGINS_TECH;
    HWND owner = GetForegroundWindow();
    int result;
    vvfp_story_bridge(VV_STORY_GAME);   /* before any price is shown or charged */
    vvfp_cause_bridge(VV_STORY_GAME);  /* cause of death companion: once, fail-open */
    vv1_prep_fullscreen();
    if (villager_menu) {
        dialog_state |= STATE_VILLAGER;
    }
    result = (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(resource),
        owner,
        upgrade_dialog,
        dialog_state
    );
    return result;
}

/* Crops row `index` (one villager-record value = one cell row) out of the
   strip for the current villager's sex and draws it into the owner-draw
   control's rect.

   The sprite is fitted, not stretched: it is scaled by the SMALLER of the
   two axis ratios and centred, so its aspect ratio is preserved and any
   leftover space stays background. Stretching each axis independently (what
   this did before) distorted every preview, and made VV1's pickers visibly
   different from VV5's for the same art. This is VV5's own math, so head and
   body -- and now the mask preview too, which is generated on that same
   40x65 cell -- render identically in both games' pickers. */
static void appearance_draw_from(DRAWITEMSTRUCT *item, HINSTANCE module, int bitmap_id, int index) {
    /* The None entry has no artwork, so blitting its cell leaves an
       empty grey box next to Body and Head, which print words. Name
       it instead: a blank cell reads as a broken preview rather than
       a deliberate choice. */
    if (bitmap_id == IDB_MASK && index == 0) {
        RECT none_rc = item->rcItem;
        HBRUSH none_bg = CreateSolidBrush(RGB(236, 236, 236));
        FillRect(item->hDC, &none_rc, none_bg);
        DeleteObject(none_bg);
        SetBkMode(item->hDC, TRANSPARENT);
        vvfp_draw_text(item->hDC, vvfp_tr("vvfp.origins/vv1_origins_icons.appearance_draw_from.s0","(None)",0), &none_rc,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
        return;
    }

    const int cell_h = APPEARANCE_CELL_H;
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

    bitmap = LoadBitmapA(module, MAKEINTRESOURCEA(bitmap_id));
    if (bitmap == NULL) {
        return;
    }
    source = CreateCompatibleDC(item->hDC);
    previous = (HBITMAP)SelectObject(source, bitmap);

    scale_x = (double)width / APPEARANCE_CELL_W;
    scale_y = (double)height / cell_h;
    scale = scale_x < scale_y ? scale_x : scale_y;
    draw_w = (int)(APPEARANCE_CELL_W * scale);
    draw_h = (int)(cell_h * scale);
    draw_x = rc.left + (width - draw_w) / 2;
    draw_y = rc.top + (height - draw_h) / 2;

    SetStretchBltMode(item->hDC, COLORONCOLOR);
    StretchBlt(
        item->hDC, draw_x, draw_y, draw_w, draw_h,
        source, 0, index * cell_h, APPEARANCE_CELL_W, cell_h,
        SRCCOPY
    );

    SelectObject(source, previous);
    DeleteDC(source);
    DeleteObject(bitmap);
}

static void appearance_draw(DRAWITEMSTRUCT *item, int bitmap_id, int index) {
    appearance_draw_from(item, module_instance, bitmap_id, index);
}

/* The villager's head as the village draws it: from Grey Hair at 55's grey strip
   (native/shared/vv1_grey_hair.h) when that companion is in the game and draws this villager
   grey -- 55 or older -- else from this companion's young strip, as the
   later games' pickers choose young or old heads by age 1100. */
/* THE HEAD LOOK (native/shared/head_look.h): Auto, Young or Old, kept by "VVFP Head Look.dll" for the
   villager, never in the record.  A New Home has no old head of its own, so the look is offered (dialog
   208) only when Grey Hair at 55 draws the grey heads (VvfpHeadLookInstalled asks it).  A look is kept on OK
   -- with the head, body and mask when they changed too, alone when they did not -- and charged like any change. */
#define IDD_ORIGINS_APPEARANCE_LOOK 208
#define ID_LOOK_AUTO  2030
#define ID_LOOK_OLD   2032
static vvfp_head_look_api appearance_look_api;
static int appearance_look_offered;
static int appearance_look;          /* 0 Auto, 1 Young, 2 Old */
static int appearance_look_was;

/* The skin tone (native/shared/skin_tone.h): kept on OK, free like the gender presentation, logged by
   "VVFP Skin Tones.dll".  The preview is drawn in the tone chosen (appearance_draw_toned, below). */
static vvfp_skin_window appearance_skin;
static int appearance_draw_toned(DRAWITEMSTRUCT *item, int tone, int is_head, int male, int old, int grey,
                                 int value);

static void appearance_draw_head(DRAWITEMSTRUCT *item, const unsigned char *villager, int male) {
    HMODULE grey = GetModuleHandleA(VV1_GREY_HAIR_DLL);
    vv1_grey_hair_wanted_fn wanted = grey != NULL
        ? (vv1_grey_hair_wanted_fn)GetProcAddress(grey, VV1_GREY_HAIR_WANTED) : NULL;
    vv1_grey_hair_usable_fn usable = grey != NULL
        ? (vv1_grey_hair_usable_fn)GetProcAddress(grey, VV1_GREY_HAIR_USABLE) : NULL;
    int head = *(const int *)(villager + VV_HEAD_OFFSET);
    /* With the look offered, the preview shows the look being chosen (not yet kept). */
    int drawn_grey = appearance_look_offered
        ? usable != NULL && usable(male) && vvfp_head_look_old(appearance_look, *(const int *)(villager + VV_AGE_OFFSET))
        : wanted != NULL && wanted(villager);
    if (appearance_draw_toned(item, vvfp_skin_window_drawn(&appearance_skin), 1, male, 0, drawn_grey, head)) {
        return;
    }
    if (drawn_grey) {
        appearance_draw_from(item, grey, male ? VV1_GREY_HAIR_PREVIEW_MALE : VV1_GREY_HAIR_PREVIEW_FEMALE, head);
        return;
    }
    appearance_draw(item, male ? IDB_HEAD_M : IDB_HEAD_F, head);
}

static void appearance_repaint(HWND window, int control_id) {
    InvalidateRect(GetDlgItem(window, control_id), NULL, TRUE);
}

static void appearance_revert(void) {
    *(int *)(appearance_state.villager + VV_HEAD_OFFSET) = appearance_state.original_head;
    *(int *)(appearance_state.villager + VV_CLOTHING_OFFSET) = appearance_state.original_body;
    vv1_mask_set(appearance_state.villager, (unsigned char)appearance_state.original_mask);
}

/* The head field is hereditary (it's the one the villager's children
   inherit from), so the OFFICIAL Origins Upgrade Prompts spreadsheet
   requires a one-time OK/Cancel warning the first time the player
   actually tries to change it in this picker session -- Cancel leaves
   that specific arrow click without effect, no field write at all.
   Returns 1 to proceed (already warned, or just accepted), 0 to abort
   the click that triggered it. */
static int vv1_confirm_head_genetics_warning(HWND window) {
    if (appearance_state.head_warned) {
        return 1;
    }
    if (MessageBoxA(
            window,
            "Warning: This will change the villager's head genetics.",
            "Villager Upgrades",
            MB_OKCANCEL | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND
        ) != IDOK) {
        return 0;
    }
    appearance_state.head_warned = 1;
    return 1;
}

/* Undo changes, Reset to original and the randoms (native/shared/appearance_extras.h): the window's dice. */
static unsigned int appearance_rng;
/* Gender presentation (native/shared/gender_presentation.h): the other sex's look, kept on OK, free.  The
   preview's appearance_state.male is the drawn sex. */
static vvfp_gp_window appearance_gp;

/* The preview in the chosen skin tone: the cell of the tone's copy of the game's own sheet (heads column 5,
   the row the head; bodies the standing column 8 of "<sex>_bodies0<page>.png", ten rows a page -- the
   cells this window's own strips were cut from), or Grey Hair's grey heads' copy.  1 when drawn; 0 for the
   game's own art or a copy that is not there (the window's own strip is drawn). */
static int appearance_draw_toned(DRAWITEMSTRUCT *item, int tone, int is_head, int male, int old, int grey,
                                 int value) {
    const WCHAR *sex = male ? L"male" : L"female";
    WCHAR own[MAX_PATH], toned[MAX_PATH];
    HBRUSH background;
    if (tone == 0 || value < 0) {
        return 0;
    }
    if (is_head && grey) {
        wsprintfW(own, L"Images\\vvfp_grey_%ls_heads.png", sex);
    } else if (is_head) {
        wsprintfW(own, L"Images\\%ls_heads%ls.png", sex, old ? L"_old" : L"");
    } else {
        wsprintfW(own, L"Images\\%ls_bodies0%d.png", sex, value / 10);
    }
    if (!vvfp_skin_preview_path(toned, own, tone)) {
        return 0;
    }
    background = CreateSolidBrush(RGB(236, 236, 236));
    FillRect(item->hDC, &item->rcItem, background);
    DeleteObject(background);
    return vvfp_skin_preview_cell(item->hDC, item->rcItem, toned, is_head ? 5 : 8, is_head ? value : value % 10,
                                  40, 65);
}

/* The "Change sex..." button is shown only when the change is offered for the shown villager: never for the
   Golden Child (native/shared/sex_change_ui.h vvfp_ax_change_sex_offered). */
static void appearance_offer_sex(HWND window) {
    HWND button = GetDlgItem(window, VVFP_AX_CHANGE_SEX);
    if (button != NULL) {
        int offered = vvfp_ax_change_sex_offered(1, appearance_state.villager);
        ShowWindow(button, offered ? SW_SHOW : SW_HIDE);
        EnableWindow(button, offered);
    }
}

/* Every control as the record and the chosen look say: the window's start, and after Undo changes, Reset
   to original or a random. */
static void appearance_show(HWND window) {
    appearance_state.male = vvfp_gp_window_sex(&appearance_gp, 1, appearance_state.villager) == VV_GENDER_MALE;
    vvfp_gp_window_show(window, &appearance_gp, 1, appearance_state.villager);
    vvfp_skin_window_show(window, &appearance_skin, 1, appearance_state.villager);
    SetDlgItemTextA(window, IDC_MASK_LABEL, vv1_mask_name(vv1_mask_get(appearance_state.villager)));
    if (appearance_look_offered) {
        CheckRadioButton(window, ID_LOOK_AUTO, ID_LOOK_OLD, ID_LOOK_AUTO + appearance_look);
    }
    appearance_repaint(window, IDC_HEAD_PREVIEW);
    appearance_repaint(window, IDC_BODY_PREVIEW);
    appearance_repaint(window, IDC_MASK_PREVIEW);
}

/* The window's extra buttons, written to the live record like the arrows (a new head asks the genetics
   warning first, as the head arrows do); 1 when `command` was one. */
static int appearance_extra(HWND window, unsigned int command) {
    int *head = (int *)(appearance_state.villager + VV_HEAD_OFFSET);
    int *body = (int *)(appearance_state.villager + VV_CLOTHING_OFFSET);
    int count = appearance_state.valid_count;
    if (command == VVFP_AX_UNDO) {
        appearance_revert();
        appearance_look = appearance_look_was;
        appearance_gp.on = appearance_gp.was;
        vvfp_skin_window_undo(&appearance_skin);
    } else if (command == VVFP_AX_PRESENTATION) {
        if (!vvfp_gp_window_toggle(window, &appearance_gp, 1, appearance_state.villager)) {
            return 1;
        }
    } else if (command == VVFP_AX_RESET) {
        int h, b, m;
        if (!vvfp_original_look(1, appearance_state.villager, &h, &b, &m) || h < 0 || h >= count
            || b < 0 || b >= count || m < 0 || m >= VV_MASK_COUNT) {
            MessageBoxA(window, VVFP_ORIGINAL_LOOK_UNKNOWN ". Nothing was changed.", "Villager Upgrades",
                        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
            return 1;
        }
        if (h != *head && !vv1_confirm_head_genetics_warning(window)) {
            return 1;
        }
        *head = h;
        *body = b;
        vv1_mask_set(appearance_state.villager, (unsigned char)m);
        if (appearance_look_offered) {
            appearance_look = VVFP_HEAD_LOOK_AUTO;
        }
        (void)vvfp_skin_window_reset(window, &appearance_skin, 1, appearance_state.villager);   /* the birth tone */
    } else if (command == VVFP_AX_RANDOM_HEAD
               || (command >= VVFP_AX_HAIR_FIRST && command <= VVFP_AX_HAIR_LAST)) {
        if (!vv1_confirm_head_genetics_warning(window)) {
            return 1;
        }
        if (command == VVFP_AX_RANDOM_HEAD) {
            *head = vvfp_ax_pick_other(&appearance_rng, count, *head);
        } else {
            int c = (int)(command - VVFP_AX_HAIR_FIRST);
            *head = vvfp_ax_pick_from(&appearance_rng,
                appearance_state.male ? vv1_head_bucket_m[c] : vv1_head_bucket_f[c],
                appearance_state.male ? vv1_head_bucket_m_count[c] : vv1_head_bucket_f_count[c], *head);
        }
    } else if (command == VVFP_AX_RANDOM_BODY) {
        *body = vvfp_ax_pick_other(&appearance_rng, count, *body);
    } else if (command == VVFP_AX_RANDOM_MASK) {
        vv1_mask_set(appearance_state.villager, (unsigned char)vvfp_ax_pick_other(
            &appearance_rng, VV_MASK_COUNT, vv1_mask_get(appearance_state.villager)));
    } else if (command == VVFP_AX_RANDOM_LOOK && appearance_look_offered) {
        appearance_look = vvfp_ax_random_look(&appearance_rng, appearance_look);
    } else if (command == VVFP_AX_CHANGE_SEX) {
        /* Made at once on Yes (native/shared/sex_change_ui.h), not by OK, Cancel or Undo changes: the
           previews and the hair colours follow the new sex, the same head and body rows. */
        if (!vvfp_ax_change_sex(window, 1, appearance_state.villager, vv1_mask_index(appearance_state.villager))) {
            return 1;
        }
        /* the drawn sex: the Golden Child stays a boy (option 1, gender_presentation.h vvfp_gp_window_sex) */
        appearance_state.male = vvfp_gp_window_sex(&appearance_gp, 1, appearance_state.villager) == VV_GENDER_MALE;
    } else {
        return 0;
    }
    appearance_show(window);
    return 1;
}

/* Writes each tentative value straight into the live villager record so
   the stock renderer (which already reads these exact fields every
   frame, the same field the F6 clothing-cycle cheat uses for body) shows
   the change immediately behind this dialog -- no separate preview
   rendering is built or needed here. Reverted on Cancel/close. On OK,
   returns 1 if the head or body actually differs from what it was when
   the picker opened (the caller charges and keeps the change), or 2 if
   OK was pressed but nothing was actually changed (the caller charges
   nothing and reports that explicitly, per the OFFICIAL spreadsheet --
   fields already match their originals in that case, so there is
   nothing to revert either). The tech-point balance check and charge
   are the caller's job (the exact same charge code every other Villager
   Upgrades row already uses) -- this dialog never touches tech points,
   only the head/body fields. */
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
    (void)lparam;
    if (message == WM_INITDIALOG) {
        vvfp_story_relabel(VV_STORY_GAME, window);   /* "OK deducts 0 tech points" */
        /* appearance_state was already populated by ShowOriginsAppearancePicker
           before this dialog was created; WM_DRAWITEM below paints the
           starting values on the dialog's own first paint, nothing else to
           do here besides positioning (see center_dialog_on_owner). The
           mask row has no owner-draw preview (it's a plain text label,
           not a bitmap strip cell), so its starting text is set directly
           here rather than through WM_DRAWITEM. */
        appearance_offer_sex(window);
        center_dialog_on_owner(window);
        vv1_surface_dialog(window);
        appearance_show(window);
        return TRUE;
    } else if (message == WM_DRAWITEM) {
        DRAWITEMSTRUCT *item = (DRAWITEMSTRUCT *)lparam;
        if (item->CtlID == IDC_HEAD_PREVIEW) {
            appearance_draw_head(item, appearance_state.villager, appearance_state.male);
            return TRUE;
        }
        if (item->CtlID == IDC_MASK_PREVIEW) {
            appearance_draw(
                item,
                IDB_MASK,
                vv1_mask_get(appearance_state.villager)
            );
            return TRUE;
        }
        if (item->CtlID == IDC_BODY_PREVIEW) {
            if (!appearance_draw_toned(item, vvfp_skin_window_drawn(&appearance_skin), 0, appearance_state.male, 0,
                                       0, *(int *)(appearance_state.villager + VV_CLOTHING_OFFSET))) {
                appearance_draw(
                    item,
                    appearance_state.male ? IDB_BODY_M : IDB_BODY_F,
                    *(int *)(appearance_state.villager + VV_CLOTHING_OFFSET)
                );
            }
            return TRUE;
        }
    } else if (message == WM_COMMAND) {
        unsigned int command = LOWORD(wparam);
        int count = appearance_state.valid_count;
        int *head = (int *)(appearance_state.villager + VV_HEAD_OFFSET);
        int *body = (int *)(appearance_state.villager + VV_CLOTHING_OFFSET);
        if (command == VVFP_AX_SKIN_LIST || command == VVFP_AX_SKIN_RESET) {
            if (vvfp_skin_window_command(window, &appearance_skin, 1, appearance_state.villager, command,
                                         HIWORD(wparam))) {
                appearance_repaint(window, IDC_HEAD_PREVIEW);
                appearance_repaint(window, IDC_BODY_PREVIEW);
            }
            return TRUE;
        }
        if (appearance_look_offered && command >= ID_LOOK_AUTO && command <= ID_LOOK_OLD) {
            /* The preview shows the head the village will draw with the chosen look. */
            appearance_look = (int)(command - ID_LOOK_AUTO);
            appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (appearance_extra(window, command)) {
            return TRUE;
        }
        if (command == ID_HEAD_PREV) {
            if (!vv1_confirm_head_genetics_warning(window)) {
                return TRUE;
            }
            *head = (*head + count - 1) % count;
            appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == ID_HEAD_NEXT) {
            if (!vv1_confirm_head_genetics_warning(window)) {
                return TRUE;
            }
            *head = (*head + 1) % count;
            appearance_repaint(window, IDC_HEAD_PREVIEW);
            return TRUE;
        }
        if (command == ID_BODY_PREV) {
            *body = (*body + count - 1) % count;
            appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == ID_BODY_NEXT) {
            *body = (*body + 1) % count;
            appearance_repaint(window, IDC_BODY_PREVIEW);
            return TRUE;
        }
        if (command == ID_MASK_PREV || command == ID_MASK_NEXT) {
            unsigned char mask = vv1_mask_get(appearance_state.villager);
            int next = command == ID_MASK_PREV
                ? (mask + VV_MASK_COUNT - 1) % VV_MASK_COUNT
                : (mask + 1) % VV_MASK_COUNT;
            vv1_mask_set(appearance_state.villager, (unsigned char)next);
            SetDlgItemTextA(window, IDC_MASK_LABEL, vv1_mask_name(next));
            appearance_repaint(window, IDC_MASK_PREVIEW);
            return TRUE;
        }
        if (command == IDOK) {
            int mask_changed = (vv1_mask_get(appearance_state.villager)
                    != (unsigned char)appearance_state.original_mask);
            int changed = (*head != appearance_state.original_head)
                || (*body != appearance_state.original_body)
                || mask_changed;
            /* The head look ("VVFP Head Look.dll"'s own file), kept on OK and charged like any change
               -- the look alone too: 1, so the exe charges 5,000.  A look that cannot be kept keeps
               nothing else either. */
            if (appearance_look_offered && appearance_look != appearance_look_was) {
                if (!appearance_look_api.set(1, appearance_state.villager, appearance_look)) {
                    MessageBoxA(window, "The head look could not be kept: the patcher's file for this save "
                                "could not be written. Nothing was changed.", "Villager Upgrades",
                                MB_OK | MB_ICONWARNING | MB_TOPMOST | MB_SETFOREGROUND);
                    appearance_revert();
                    EndDialog(window, 0);
                    return TRUE;
                }
                changed = 1;
            }
            /* Persist the mask table the moment a mask edit is confirmed, so
               the choice survives a quit even without the exe's own save. */
            if (mask_changed) {
                vv1_mask_sidecar_save();
            }
            if (!changed && (vvfp_gp_window_changed(&appearance_gp) || vvfp_skin_window_changed(&appearance_skin))) {
                /* Only the gender presentation or the skin tone: kept, free, no "unchanged" report (0, as
                   Cancel). */
                (void)vvfp_gp_window_keep(window, &appearance_gp, 1, appearance_state.villager);
                (void)vvfp_skin_window_keep(window, &appearance_skin, 1, appearance_state.villager);
                EndDialog(window, 0);
                return TRUE;
            }
            (void)vvfp_gp_window_keep(window, &appearance_gp, 1, appearance_state.villager);
            (void)vvfp_skin_window_keep(window, &appearance_skin, 1, appearance_state.villager);
            EndDialog(window, changed ? 1 : 2);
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

#if VV_STORY_GAME == 1
int __stdcall ShowOriginsAppearancePicker(
    int villager_ptr
) {
    unsigned char *villager = (unsigned char *)(UINT_PTR)(unsigned int)villager_ptr;
    HWND owner;
    int result;
    if (villager == NULL) {
        return 0;
    }
    /* Refresh the table from the sidecar before showing the chooser, so the
       previewed/edited mask reflects what was persisted (safe here -- we are
       far outside the loader lock). */
    vv1_mask_sidecar_load();
    appearance_state.villager = villager;
    appearance_state.original_head = *(int *)(villager + VV_HEAD_OFFSET);
    appearance_state.original_body = *(int *)(villager + VV_CLOTHING_OFFSET);
    appearance_state.original_mask = vv1_mask_get(villager);
    appearance_state.male = *(int *)(villager + VV_GENDER_OFFSET) == VV_GENDER_MALE;
    /* 20 for both sexes: the head/body sheets are 20 rows and index 19 is the
       GOLDEN CHILD's head (pale, hairless) and body (gold) -- the last frame of
       male_heads/bodies (user-confirmed). Villager-creation RNG only rolls
       0..18 for males so a normal male never gets index 19, which is why the
       picker used to cap males at 19 -- but the sprite exists and renders fine,
       and excluding it left a golden child whose appearance was changed with no
       way to cycle back to gold. Including 19 lets the golden look be restored
       (and set) from the picker. Female row 19 is a normal head, not golden. */
    appearance_state.valid_count = 20;
    appearance_state.head_warned = 0;
    appearance_look_offered = vvfp_head_look_find(1, &appearance_look_api);
    appearance_look = appearance_look_was =
        appearance_look_offered ? appearance_look_api.get(1, villager) : VVFP_HEAD_LOOK_AUTO;
    appearance_rng = GetTickCount() | 1u;
    vvfp_gp_window_open(&appearance_gp, 1, villager);
    vvfp_skin_window_open(&appearance_skin, 1, villager);
    vv1_prep_fullscreen();
    owner = GetForegroundWindow();
    result = (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(appearance_look_offered ? IDD_ORIGINS_APPEARANCE_LOOK : IDD_ORIGINS_APPEARANCE),
        owner,
        appearance_dialog,
        (LPARAM)(UINT_PTR)villager
    );
    if (result == 1) {                  /* changed and kept: the exe charges for it next */
        vv_log_appearance_mask(1, villager, appearance_state.original_head, appearance_state.original_body,
                               appearance_state.original_mask, *(int *)(villager + VV_HEAD_OFFSET),
                               *(int *)(villager + VV_CLOTHING_OFFSET), vv1_mask_get(villager));
    }
    return result;
}

/* ===================== Change Appearance for All ======================= */
/* Whole-village chooser (dialog 204). Per-sex Head/Body/Mask selections plus a
   whole-village mask override. On OK it applies the per-sex head/body/mask to
   every occupied villager of that sex (head/body are normal record fields the
   game itself edits; the mask goes only into the .data table), then, unless
   "Use choices above" is selected, overrides ALL masks with the chosen
   distribution / single colour via Vv1MaskApplyDistribution. Never touches the
   .ldw save. The 450k charge stays the exe's job (same contract as the
   per-villager picker). */
#define IDD_ORIGINS_APPEARANCE_ALL 204
/* Per-gender head/body variant counts (same ranges the per-sex cyclers use). */
/* Per-sex option counts, taken from the ART rather than from creation's RNG.
   VV1's head atlases are 280x1300 -- twenty 65px rows -- and each sex has four
   640x650 body sheets, 400 cells of 64x65 at 20 frames each, so twenty bodies.
   Creation rolls only 19 for males, but head/body 19 exists and the chooser
   must be able to reach it. */
#define VV_HEAD_COUNT_M 20
#define VV_HEAD_COUNT_F 20
#define VV_BODY_COUNT_M 20
#define VV_BODY_COUNT_F 20

/* Whole-village override selections (each has its own "Off"):
   mask_override:   0 = use per-sex Mask cyclers; 1..4 = a Vv1MaskApplyDistribution
                    distribution mode (1 Random-All-5, 2 VV5-style, 3 Equal,
                    4 Random-All-5+No-Mask); 10..15 = single village-wide colour
                    (10 None, 11 Blue, 12 Orange, 13 Red, 14 Purple, 15 Chief).
   heads_override:  0 = per-sex Head cyclers; 1 = random by gender; 2..6 = all one
                    hair colour (2 Black, 3 Brown, 4 Red/Ginger, 5 Blonde, 6 Other).
   bodies_override: 0 = per-sex Body cyclers; 1 = random by gender. */
static struct {
    int male_head, male_body, male_mask;
    int female_head, female_body, female_mask;
    int mask_override;
    int heads_override;
    int bodies_override;
    unsigned int rng;
    int look[2];          /* the Head look rows, [0] men, [1] women (native/shared/appearance_extras.h) */
    int reset;            /* Reset to original */
} forall_state;
static vvfp_head_look_api forall_look_api;
static int forall_look_offered;

/* The "Skin tone:" list (native/shared/skin_tone.h).  1: a change of skin tone ALONE is free, like the
   per-villager row (the owner, 2026-11-28: "Skin tones and gender should be free"; 0 would make it cost 450,000).  With anything else that changes,
   the window's full price either way.  The Lost Children (which includes this file) names its own first. */
#ifndef SKIN_TONE_FOR_ALL_FREE
#define SKIN_TONE_FOR_ALL_FREE 1
#endif
static vvfp_skin_all forall_skin;

/* A villager's original look for Reset to original, when known and in this window's ranges. */
static int forall_original(const unsigned char *rec, int *head, int *body, int *mask) {
    return vvfp_original_look(1, rec, head, body, mask) && *head >= 0 && *head < 20 && *body >= 0
        && *body < 20 && *mask >= 0 && *mask < VV_MASK_COUNT;
}

/* How many occupied villagers' originals are known and not. */
static void forall_count_originals(int *known, int *unknown) {
    unsigned char *base = VV_MASK_MANAGER;
    int i, h, b, m;
    *known = *unknown = 0;
    for (i = 0; base != NULL && i < VV_MASK_SLOTS; i++) {
        const unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] != 1) continue;
        if (forall_original(rec, &h, &b, &m)) ++*known; else ++*unknown;
    }
}

/* The Head look rows' (and Reset to original's) looks for every occupied villager, planned first. */
static void forall_plan_looks(vvfp_ax_look_plan *plan) {
    unsigned char *base = VV_MASK_MANAGER;
    int i, h, b, m;
    plan->count = 0;
    if (!forall_look_offered) return;
    for (i = 0; base != NULL && i < VV_MASK_SLOTS; i++) {
        const unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] != 1) continue;
        vvfp_ax_look_plan_add(plan, &forall_look_api, 1, rec,
                              forall_state.look[*(const int *)(rec + VV_GENDER_OFFSET) == VV_GENDER_MALE ? 0 : 1],
                              forall_state.reset && forall_original(rec, &h, &b, &m), &forall_state.rng);
    }
}

/* The Skin tone list's tones (and Reset to original's birth tones) for every occupied villager, planned first. */
static void forall_plan_skins(vvfp_skin_all *plan) {
    unsigned char *base = VV_MASK_MANAGER;
    int i, h, b, m;
    plan->count = 0;
    for (i = 0; base != NULL && i < VV_MASK_SLOTS; i++) {
        const unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] != 1) continue;
        vvfp_skin_all_plan_reset(plan, VV_STORY_GAME, rec, &forall_state.rng,
                                 forall_state.reset && forall_original(rec, &h, &b, &m));
    }
}

/* Selections default to -1 = "No change": cycling steps -1 -> 0 -> ... ->
   count-1 -> -1, and a field left at -1 is not written on apply. This is why
   the upgrade doesn't force every villager to head/body/mask index 0. */
#define FORALL_NO_CHANGE (-1)

static int forall_cycle(int cur, int delta, int count) {
    int v = cur + delta;
    if (v < FORALL_NO_CHANGE) {
        return count - 1;
    }
    if (v >= count) {
        return FORALL_NO_CHANGE;
    }
    return v;
}

/* Apply every selected override to all occupied villagers. Returns the number
   of "effects" applied so the caller can bill ONLY when something changed (an
   all-Off / all-No-change OK must not deduct). Head/Body are ordinary record
   fields; masks go to the .data table (never the .ldw save). */
static int forall_apply(void) {
    unsigned char *base = VV_MASK_MANAGER;
    int mo = forall_state.mask_override;
    int ho = forall_state.heads_override;
    int bo = forall_state.bodies_override;
    int i, occ = 0, writes = 0, changed = 0;
    static int old_head[VV_MASK_SLOTS], old_body[VV_MASK_SLOTS], old_mask[VV_MASK_SLOTS];
    if (base == NULL) {
        return 0;
    }
    forall_state.rng ^= GetTickCount() * 2654435761u;
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        old_head[i] = old_body[i] = old_mask[i] = 0;
    }
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        int male, hcount, bcount;
        if (rec[VV_OCCUPIED_OFFSET] != 1) {
            continue;
        }
        occ++;
        old_head[i] = *(int *)(rec + VV_HEAD_OFFSET);
        old_body[i] = *(int *)(rec + VV_CLOTHING_OFFSET);
        old_mask[i] = vv1_mask_get(rec);
        male = (*(int *)(rec + VV_GENDER_OFFSET) == VV_GENDER_MALE);
        hcount = male ? VV_HEAD_COUNT_M : VV_HEAD_COUNT_F;
        bcount = male ? VV_BODY_COUNT_M : VV_BODY_COUNT_F;
        /* Reset to original first; every other choice is applied over it. */
        if (forall_state.reset) {
            int h, b, m;
            if (forall_original(rec, &h, &b, &m)) {
                if (*(int *)(rec + VV_HEAD_OFFSET) != h) { *(int *)(rec + VV_HEAD_OFFSET) = h; writes++; }
                if (*(int *)(rec + VV_CLOTHING_OFFSET) != b) { *(int *)(rec + VV_CLOTHING_OFFSET) = b; writes++; }
                if (vv1_mask_get(rec) != (unsigned char)m) { vv1_mask_set(rec, (unsigned char)m); writes++; }
            }
        }
        /* HEAD -- count a change only when the field actually differs, so an
           apply that re-selects a value every villager already has bills
           nothing (see the no-charge-if-nothing-changed contract). */
        if (ho == 0) {
            int h = male ? forall_state.male_head : forall_state.female_head;
            if (h != FORALL_NO_CHANGE && *(int *)(rec + VV_HEAD_OFFSET) != h) {
                *(int *)(rec + VV_HEAD_OFFSET) = h; writes++;
            }
        } else if (ho == 1) {
            int h;
            forall_state.rng = forall_state.rng * 1664525u + 1013904223u;
            h = (int)((forall_state.rng >> 16) % (unsigned int)hcount);
            if (*(int *)(rec + VV_HEAD_OFFSET) != h) {
                *(int *)(rec + VV_HEAD_OFFSET) = h; writes++;
            }
        } else {
            int h = vv1_head_pick(male, ho - 2, &forall_state.rng);
            if (h >= 0 && *(int *)(rec + VV_HEAD_OFFSET) != h) {
                *(int *)(rec + VV_HEAD_OFFSET) = h; writes++;
            }
        }
        /* BODY */
        if (bo == 0) {
            int b = male ? forall_state.male_body : forall_state.female_body;
            if (b != FORALL_NO_CHANGE && *(int *)(rec + VV_CLOTHING_OFFSET) != b) {
                *(int *)(rec + VV_CLOTHING_OFFSET) = b; writes++;
            }
        } else {  /* bo == 1: random by gender */
            int b;
            forall_state.rng = forall_state.rng * 1664525u + 1013904223u;
            b = (int)((forall_state.rng >> 16) % (unsigned int)bcount);
            if (*(int *)(rec + VV_CLOTHING_OFFSET) != b) {
                *(int *)(rec + VV_CLOTHING_OFFSET) = b; writes++;
            }
        }
        /* MASK: per-sex only when there is no whole-village mask override */
        if (mo == 0) {
            int m = male ? forall_state.male_mask : forall_state.female_mask;
            if (m != FORALL_NO_CHANGE && vv1_mask_get(rec) != (unsigned char)m) {
                vv1_mask_set(rec, (unsigned char)m); writes++;
            }
        }
    }
    if (mo != 0 && occ > 0) {
        /* Whole-village mask override -- charge only for villagers whose mask
           actually changed (Vv1MaskApplyDistribution returns that count and
           persists the sidecar itself only when something changed). */
        if (mo >= 1 && mo <= 4) {
            writes += Vv1MaskApplyDistribution(mo, 0);      /* distribution mode */
        } else {
            writes += Vv1MaskApplyDistribution(0, mo - 10); /* 10..15 -> single 0..5 */
        }
        if (forall_state.reset && writes) {
            vv1_mask_sidecar_save();   /* Reset to original's masks, under the distribution */
        }
    } else if (writes) {
        vv1_mask_sidecar_save();
    }
    /* Change Appearance for All is logged too (Codex, #558), with the masks once every one is set.  What is
       charged is decided here, by each villager's final look against the one the window opened on -- never
       by the writes above: Reset to original and an override that puts the look back write twice and change
       nothing (Codex, PR #653). */
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] == 1) {
            changed += *(int *)(rec + VV_HEAD_OFFSET) != old_head[i]
                || *(int *)(rec + VV_CLOTHING_OFFSET) != old_body[i] || vv1_mask_get(rec) != old_mask[i];
            vv_log_appearance_mask(1, rec, old_head[i], old_body[i], old_mask[i], *(int *)(rec + VV_HEAD_OFFSET),
                                   *(int *)(rec + VV_CLOTHING_OFFSET), vv1_mask_get(rec));
        }
    }
    return changed;
}

static void forall_draw_one(DRAWITEMSTRUCT *item, int bitmap, int sel) {
    if (sel == FORALL_NO_CHANGE) {
        RECT rc = item->rcItem;
        HBRUSH bg = CreateSolidBrush(RGB(236, 236, 236));
        FillRect(item->hDC, &rc, bg);
        DeleteObject(bg);
        SetBkMode(item->hDC, TRANSPARENT);
        vvfp_draw_text(item->hDC, vvfp_tr("vvfp.origins/vv1_origins_icons.forall_draw_one.s0","No change",0), &rc,
                  DT_CENTER | DT_VCENTER | DT_SINGLELINE);
    } else {
        appearance_draw(item, bitmap, sel);
    }
}

static void forall_draw_item(DRAWITEMSTRUCT *item) {
    switch (item->CtlID) {
    case 2100: forall_draw_one(item, IDB_HEAD_M, forall_state.male_head); break;
    case 2110: forall_draw_one(item, IDB_BODY_M, forall_state.male_body); break;
    case 2120: forall_draw_one(item, IDB_MASK,  forall_state.male_mask);  break;
    case 2200: forall_draw_one(item, IDB_HEAD_F, forall_state.female_head); break;
    case 2210: forall_draw_one(item, IDB_BODY_F, forall_state.female_body); break;
    case 2220: forall_draw_one(item, IDB_MASK,  forall_state.female_mask); break;
    default: break;
    }
}

/* Every control to its start: the window opening, and Undo changes.  The radios are managed in code (they
   span groupboxes -- don't rely on WS_GROUP across boxes; VV2's lesson): each override group on its Off. */
static void forall_start(HWND window) {
    static const int cyclers[18] = { 2100, 2101, 2102, 2110, 2111, 2112, 2120, 2121, 2122,
                                     2200, 2201, 2202, 2210, 2211, 2212, 2220, 2221, 2222 };
    int r;
    forall_state.male_head = forall_state.male_body = forall_state.male_mask = FORALL_NO_CHANGE;
    forall_state.female_head = forall_state.female_body = forall_state.female_mask = FORALL_NO_CHANGE;
    forall_state.mask_override = 0;
    forall_state.heads_override = 0;
    forall_state.bodies_override = 0;
    forall_state.reset = 0;
    for (r = 2300; r <= 2304; r++) CheckDlgButton(window, r, r == 2300 ? BST_CHECKED : BST_UNCHECKED);
    for (r = 2310; r <= 2315; r++) CheckDlgButton(window, r, BST_UNCHECKED);
    for (r = 2320; r <= 2326; r++) CheckDlgButton(window, r, r == 2320 ? BST_CHECKED : BST_UNCHECKED);
    for (r = 2330; r <= 2331; r++) CheckDlgButton(window, r, r == 2330 ? BST_CHECKED : BST_UNCHECKED);
    for (r = 0; r < 18; r++) {
        EnableWindow(GetDlgItem(window, cyclers[r]), TRUE);
        appearance_repaint(window, cyclers[r]);
    }
    vvfp_ax_look_rows_init(window, forall_look_offered, forall_state.look);
    vvfp_skin_all_start(window, &forall_skin);
}

static INT_PTR CALLBACK forall_dialog(HWND window, UINT message,
                                      WPARAM wparam, LPARAM lparam) {
    INT_PTR vk_handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &vk_handled)) {
        return vk_handled;
    }
    if (message == WM_INITDIALOG) {
        vvfp_story_relabel(VV_STORY_GAME, window);   /* "OK deducts 0 tech points" */
        forall_state.rng = GetTickCount();
        /* Surface + center on the owner exactly like the per-villager picker
           and the tech menu (WM_INITDIALOG handlers at appearance_dialog /
           upgrade_dialog). vv1_prep_fullscreen() is the pre-DialogBox global
           prep and was already called by ShowOriginsAppearanceForAll before
           this dialog opened; calling it again here (instead of centering)
           left the whole-village dialog pinned at (0,0) -- effectively
           unreachable in fullscreen. */
        center_dialog_on_owner(window);
        vv1_surface_dialog(window);
        forall_start(window);
        return TRUE;
    } else if (message == WM_DRAWITEM) {
        forall_draw_item((DRAWITEMSTRUCT *)lparam);
        return TRUE;
    } else if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        switch (id) {
        /* male */
        case 2101: forall_state.male_head = forall_cycle(forall_state.male_head, -1, VV_HEAD_COUNT_M); appearance_repaint(window, 2100); return TRUE;
        case 2102: forall_state.male_head = forall_cycle(forall_state.male_head, +1, VV_HEAD_COUNT_M); appearance_repaint(window, 2100); return TRUE;
        case 2111: forall_state.male_body = forall_cycle(forall_state.male_body, -1, VV_BODY_COUNT_M); appearance_repaint(window, 2110); return TRUE;
        case 2112: forall_state.male_body = forall_cycle(forall_state.male_body, +1, VV_BODY_COUNT_M); appearance_repaint(window, 2110); return TRUE;
        case 2121: forall_state.male_mask = forall_cycle(forall_state.male_mask, -1, VV_MASK_COUNT); appearance_repaint(window, 2120); return TRUE;
        case 2122: forall_state.male_mask = forall_cycle(forall_state.male_mask, +1, VV_MASK_COUNT); appearance_repaint(window, 2120); return TRUE;
        /* female */
        case 2201: forall_state.female_head = forall_cycle(forall_state.female_head, -1, VV_HEAD_COUNT_F); appearance_repaint(window, 2200); return TRUE;
        case 2202: forall_state.female_head = forall_cycle(forall_state.female_head, +1, VV_HEAD_COUNT_F); appearance_repaint(window, 2200); return TRUE;
        case 2211: forall_state.female_body = forall_cycle(forall_state.female_body, -1, VV_BODY_COUNT_F); appearance_repaint(window, 2210); return TRUE;
        case 2212: forall_state.female_body = forall_cycle(forall_state.female_body, +1, VV_BODY_COUNT_F); appearance_repaint(window, 2210); return TRUE;
        case 2221: forall_state.female_mask = forall_cycle(forall_state.female_mask, -1, VV_MASK_COUNT); appearance_repaint(window, 2220); return TRUE;
        case 2222: forall_state.female_mask = forall_cycle(forall_state.female_mask, +1, VV_MASK_COUNT); appearance_repaint(window, 2220); return TRUE;
        case IDOK:
            /* Do NOT apply here -- the charge is checked/taken in
               ShowOriginsAppearanceForAll first (VV2's DLL-side-charge model),
               and forall_apply runs only if the player could afford it. */
            EndDialog(window, 1);
            return TRUE;
        case IDCANCEL:
            EndDialog(window, 0);
            return TRUE;
        default:
            if (vvfp_ax_look_rows_command((unsigned int)id, forall_state.look)) {
                return TRUE;
            }
            if (vvfp_skin_all_command(window, &forall_skin, (unsigned int)id, HIWORD(wparam))) {
                return TRUE;
            }
            if (id == VVFP_AX_UNDO) {
                forall_start(window);
                return TRUE;
            }
            if (id == VVFP_AX_RESET) {
                int known, unknown;
                forall_count_originals(&known, &unknown);
                if (vvfp_ax_reset_all_ask(window, "Change Appearance for All", known, unknown, forall_skin.offered)) {
                    forall_state.reset = 1;
                }
                return TRUE;
            }
            if ((id >= 2300 && id <= 2304) || (id >= 2310 && id <= 2315)) {
                /* Mask override: the Distribution box (2300-2304) and the
                   Single-Colour box (2310-2315) are alternative mask paths but
                   ONE mutually-exclusive selection -- managed in code across the
                   boxes (VV2: don't trust WS_GROUP across boxes). Off (2300)
                   re-enables the per-sex Mask cyclers; any other grays them. */
                int r, use_per_sex;
                for (r = 2300; r <= 2304; r++) CheckDlgButton(window, r, r == id ? BST_CHECKED : BST_UNCHECKED);
                for (r = 2310; r <= 2315; r++) CheckDlgButton(window, r, r == id ? BST_CHECKED : BST_UNCHECKED);
                switch (id) {
                case 2300: forall_state.mask_override = 0; break;    /* Off */
                case 2301: forall_state.mask_override = 2; break;    /* VV5-style */
                case 2302: forall_state.mask_override = 4; break;    /* Random (All 5 + No Mask) */
                case 2303: forall_state.mask_override = 1; break;    /* Random (All 5) */
                case 2304: forall_state.mask_override = 3; break;    /* Equal Colors */
                default:   forall_state.mask_override = 10 + (id - 2310); break;  /* single 10..15 */
                }
                use_per_sex = (forall_state.mask_override == 0);
                EnableWindow(GetDlgItem(window, 2120), use_per_sex);
                EnableWindow(GetDlgItem(window, 2121), use_per_sex);
                EnableWindow(GetDlgItem(window, 2122), use_per_sex);
                EnableWindow(GetDlgItem(window, 2220), use_per_sex);
                EnableWindow(GetDlgItem(window, 2221), use_per_sex);
                EnableWindow(GetDlgItem(window, 2222), use_per_sex);
                return TRUE;
            }
            if (id >= 2320 && id <= 2326) {
                /* Village-wide Heads: Off re-enables the per-sex Head cyclers. */
                int r, use_per_sex;
                for (r = 2320; r <= 2326; r++) CheckDlgButton(window, r, r == id ? BST_CHECKED : BST_UNCHECKED);
                forall_state.heads_override = id - 2320;
                use_per_sex = (forall_state.heads_override == 0);
                EnableWindow(GetDlgItem(window, 2100), use_per_sex);
                EnableWindow(GetDlgItem(window, 2101), use_per_sex);
                EnableWindow(GetDlgItem(window, 2102), use_per_sex);
                EnableWindow(GetDlgItem(window, 2200), use_per_sex);
                EnableWindow(GetDlgItem(window, 2201), use_per_sex);
                EnableWindow(GetDlgItem(window, 2202), use_per_sex);
                return TRUE;
            }
            if (id >= 2330 && id <= 2331) {
                /* Village-wide Bodies: Off re-enables the per-sex Body cyclers. */
                int r, use_per_sex;
                for (r = 2330; r <= 2331; r++) CheckDlgButton(window, r, r == id ? BST_CHECKED : BST_UNCHECKED);
                forall_state.bodies_override = id - 2330;
                use_per_sex = (forall_state.bodies_override == 0);
                EnableWindow(GetDlgItem(window, 2110), use_per_sex);
                EnableWindow(GetDlgItem(window, 2111), use_per_sex);
                EnableWindow(GetDlgItem(window, 2112), use_per_sex);
                EnableWindow(GetDlgItem(window, 2210), use_per_sex);
                EnableWindow(GetDlgItem(window, 2211), use_per_sex);
                EnableWindow(GetDlgItem(window, 2212), use_per_sex);
                return TRUE;
            }
            break;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, 0);
        return TRUE;
    }
    return FALSE;
}

/* Tech-points field on the game-context object (the exe menu code's own
   [edi+0xA2FC] afford check). The exe passes that context pointer in. */
#define VV_TECH_POINTS_OFFSET 0xA2FC
#define VV_FORALL_COST 450000

/* Whole-village chooser. Takes the game-context pointer (edi in the exe's Buy
   dispatch). On OK it checks the balance and, only if the player can afford it,
   deducts 450,000 tech points and applies the change to every villager --
   VV2's DLL-side-charge model, so the exe side is a single one-arg call with
   no charge logic to overrun a fixed handler box. Returns 1 if applied (the
   exe need do nothing further), 0 if cancelled or unaffordable. */
int __stdcall ShowOriginsAppearanceForAll(int gamectx_ptr) {
    unsigned char *ctx = (unsigned char *)(UINT_PTR)(unsigned int)gamectx_ptr;
    int *tech;
    HWND owner;
    int result, known, unknown, others, skin_only;
    static vvfp_ax_look_plan looks;
    char done[320];
    if (ctx == NULL) {
        return 0;
    }
    tech = (int *)(ctx + VV_TECH_POINTS_OFFSET);
    vv1_mask_sidecar_load();      /* start from the persisted table */
    forall_look_offered = vvfp_head_look_find(VV_STORY_GAME, &forall_look_api);
    vvfp_skin_all_open(&forall_skin, VV_STORY_GAME);
    vv1_prep_fullscreen();
    owner = GetForegroundWindow();
    result = (int)DialogBoxParamA(
        module_instance,
        MAKEINTRESOURCEA(IDD_ORIGINS_APPEARANCE_ALL),
        owner,
        forall_dialog,
        0
    );
    if (result != 1) {
        return 0;                 /* cancelled -> no charge, no change */
    }
    /* Nothing chosen (every group on Off and every per-sex cycler on No change)
       must NOT bill. */
    {
        int any = forall_state.mask_override || forall_state.heads_override
                  || forall_state.bodies_override
                  || forall_state.male_head != FORALL_NO_CHANGE
                  || forall_state.female_head != FORALL_NO_CHANGE
                  || forall_state.male_body != FORALL_NO_CHANGE
                  || forall_state.female_body != FORALL_NO_CHANGE
                  || forall_state.male_mask != FORALL_NO_CHANGE
                  || forall_state.female_mask != FORALL_NO_CHANGE
                  || forall_state.reset
                  || forall_state.look[0] != VVFP_AX_LEAVE || forall_state.look[1] != VVFP_AX_LEAVE;
        skin_only = !any && vvfp_skin_all_chosen(&forall_skin);
        if (!any && !skin_only) {
            MessageBoxA(owner,
                        "No appearance options were selected. No tech points deducted.",
                        "Change Appearance for All", MB_OK | MB_ICONINFORMATION);
            return 0;
        }
    }
    if (!(skin_only && SKIN_TONE_FOR_ALL_FREE) && *tech < vvfp_story_price(VV_STORY_GAME, VV_FORALL_COST)) {
        MessageBoxA(owner, "Not enough tech points. This upgrade costs 450,000.",
                    "Change Appearance for All", MB_OK | MB_ICONINFORMATION);
        return 0;
    }
    /* Head is hereditary -- warn once before committing if any head will change
       (a village-wide Heads override, or either per-sex Head cycler moved). */
    if (forall_state.heads_override != 0
        || forall_state.male_head != FORALL_NO_CHANGE
        || forall_state.female_head != FORALL_NO_CHANGE
        || forall_state.reset) {
        if (MessageBoxA(owner,
                "Warning: This will change the head genetics of every villager "
                "of the selected sex, affecting their descendants.\r\n\r\nProceed?",
                "Change Appearance for All",
                MB_OKCANCEL | MB_ICONWARNING) != IDOK) {
            return 0;
        }
    }
    /* The looks first, in one write: the only step that can fail, so a failure changes nothing. */
    forall_count_originals(&known, &unknown);
    forall_plan_looks(&looks);
    if (!vvfp_ax_look_plan_commit(&looks, &forall_look_api, VV_STORY_GAME)) {
        MessageBoxA(owner, "The head looks could not be kept: the patcher's file for this save could not be "
                    "written. Nothing was changed and no tech points have been deducted.",
                    "Change Appearance for All", MB_OK | MB_ICONWARNING);
        return 0;
    }
    /* The tones right after the looks, in one write; a failure puts the looks back. */
    forall_plan_skins(&forall_skin);
    if (!vvfp_skin_all_commit(&forall_skin, VV_STORY_GAME)) {
        vvfp_ax_look_plan_undo(&looks, &forall_look_api, VV_STORY_GAME);
        MessageBoxA(owner, VVFP_SKIN_ALL_FAILED_TEXT, "Change Appearance for All", MB_OK | MB_ICONWARNING);
        return 0;
    }
    others = forall_apply() + looks.count;
    if (others + forall_skin.count <= 0) {
        return 0;                 /* nothing actually applied -> no charge */
    }
    if (vvfp_skin_all_charges(others, &forall_skin, SKIN_TONE_FOR_ALL_FREE)) {
        *tech -= vvfp_story_price(VV_STORY_GAME, VV_FORALL_COST);
    }
    vvfp_ax_applied_text(done, others <= 0 && SKIN_TONE_FOR_ALL_FREE ? VVFP_SKIN_ALL_FREE_TEXT
                         : "Change Appearance for All applied to every villager.", forall_state.reset, unknown);
    MessageBoxA(owner, done, "Change Appearance for All", MB_OK | MB_ICONINFORMATION);
    return 1;
}

int __stdcall ShowOriginsUpgradeMenuState(
    int villager_menu,
    int dialog_state
) {
    return show_upgrade_menu(villager_menu, dialog_state);
}

int __stdcall ShowOriginsUpgradeMenu(
    int villager_menu,
    int state
) {
    int dialog_state = 0;
    if (villager_menu) {
        unsigned char *villager = (unsigned char *)(UINT_PTR)(unsigned int)state;
        int row;
        int running_like = 0;
        int running_dislike = 0;
        int available_like = 0;
        if (villager != NULL) {
            if (*(int *)(villager + VV_AGE_OFFSET) <= 100) {
                dialog_state |= 1 << 0;
            }
            if (*(int *)(villager + VV_SKILL_FARMING_OFFSET) == 100
                && *(int *)(villager + VV_SKILL_BUILDING_OFFSET) == 100
                && *(int *)(villager + VV_SKILL_RESEARCH_OFFSET) == 100
                && *(int *)(villager + VV_SKILL_HEALING_OFFSET) == 100
                && *(int *)(villager + VV_SKILL_PARENTING_OFFSET) == 100) {
                dialog_state |= 1 << 1;
            }
            for (row = 0; row < VV_LIKE_SLOT_COUNT; ++row) {
                int like = *(int *)(villager + VV_LIKES_OFFSET + row * 4);
                if (like == 38) {
                    running_like = 1;
                } else if (like == -1) {
                    available_like = 1;
                }
                if (*(int *)(villager + VV_DISLIKES_OFFSET + row * 4) == 38) {
                    running_dislike = 1;
                }
            }
            if (running_like) {
                dialog_state |= 1 << 2;
            } else if (!available_like) {
                dialog_state |= 1 << (8 + 2);
            }
            if (*(int *)(villager + VV_AGE_OFFSET) == 360) {
                dialog_state |= 1 << 3;
            }
        }
    } else {
        if ((state & 1) != 0) {
            dialog_state |= 1 << 3;
        }
        if ((state & 2) != 0) {
            dialog_state |= 1 << 4;
        }
    }
    return show_upgrade_menu(villager_menu, dialog_state);
}
#endif

/* Row names for the confirmation prompt below. Kept here rather than as
   ASM string-table entries: the .shr string budget is already tight, and
   this is the only place these particular names are ever shown, so
   there's no reason to spend .shr bytes on them at all. */
static const char *vv1_tech_row_name(int row) {
    switch (row) {
    case 0: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s0", "Time Warp", 0);
    case 1: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s1", "Island Event", 0);
    case 2: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s2", "Barrel of Babies", 0);
    case 3: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s3", "Tech Point Doubler", 0);
    case 4: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s4", "Food Point Doubler", 0);
    case 5: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s12", "Full Heal / Cure All", 0);
    case 6: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s5", "Grant Running to All Villagers", 0);
    case 7: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s6", "Grant Full Mastery to All Villagers", 0);
    case 8: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s7", "All Villagers are Exactly 18", 0);
    case 9: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s8", "Equal Division of Labor (Includes Parenting)", 0);
    case 10: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s9", "Equal Division of Labor (No Parenting)", 0);
    case 11: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s10", "Change Appearance for All", 0);
    default: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_tech_row_name.s11", "Origins upgrade", 0);
    }
}

/* Correct singular/plural for a villager count, matching the OFFICIAL
   Origins Upgrade Prompts spreadsheet's own note: "counts use correct
   singular/plural ('1 Villager' vs '3 Villagers')". */
static const char *vv1_vpl(unsigned int n) { return n == 1 ? "Villager" : "Villagers"; }

/* Renders value with thousands separators ("1000000" -> "1,000,000") for
   the confirmation prompt below -- wsprintfA's %d has no such thing, and
   the OFFICIAL spreadsheet's confirm wording always shows costs comma-
   formatted. out must be at least 16 bytes; every VV1 upgrade cost is at
   most 7 digits (1,000,000), so that is always enough room. */
static void vv1_format_cost(int value, char *out) {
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

static const char *vv1_detail_row_name(int row) {
    switch (row) {
    case 0: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_detail_row_name.s0", "Grant Youth", 0);
    case 1: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_detail_row_name.s1", "Grant Full Mastery", 0);
    case 2: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_detail_row_name.s2", "Grant Running", 0);
    case 3: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_detail_row_name.s3", "Set Age to 18", 0);
    case 4: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_detail_row_name.s4", "Change Appearance", 0);
    default: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_detail_row_name.s5", "Origins upgrade", 0);
    }
}


/* Barrel of Babies is the one row whose result the village's current state can
   quietly reduce, so its confirmation says so before the player pays.

   Measured in play: with skeletons lying unburied the barrel delivered two
   children; once villagers had buried some, the same purchase delivered three.
   This is NOT the living-population count -- both games' own counters
   (VV1 0x41CF90, VV2 0x425860) skip any record whose health field is <= 0, so
   the dead are already excluded there and the capacity gate that uses them
   passed. The reduction happens further in, where the spawn places each child,
   so an unburied body still costs a slot. */
#define BARREL_ROW 2
#define BARREL_CAPACITY_NOTE \
    "\r\n\r\nNote: unburied villagers still take up room in the village, " \
    "so lying skeletons can reduce how many babies arrive. Bury them first " \
    "for the full three."

/* Shared confirmation prompt: every purchasable row on both the Tech
   screen (including its Village-Wide rows) and the Villager Details
   screen routes through this before any charge or change happens.
   Names the row and its exact cost rather than a generic warning, and
   uses OK/Cancel (not Yes/No) -- matching the wording style already
   proposed for VV5's own Task9 Origins upgrades
   (native/vv5_task9_origins/vv5_task9_origins.c's ConfirmVV5Task9Action)
   for parity across games. Only ever called for a real purchase, not
   for removing an owned doubler -- the caller (menu) only reaches this
   on the Buy path, after it already knows the row isn't being removed. */
#if VV_STORY_GAME == 1
int __stdcall ShowOriginsPermanentChangeConfirm(
    int is_detail,
    int row,
    int cost
) {
    char message[1100];
    char cost_text[16];
    const char *name = is_detail ? vv1_detail_row_name(row) : vv1_tech_row_name(row);
    vv1_format_cost(cost, cost_text);
    wsprintfA(
        message,
        vvfp_tr("vvfp.origins/vv1_origins_icons.ShowOriginsPermanentChangeConfirm.s0",
                "Do you want to buy %s for %s tech points?\r\nPress OK to confirm, or Cancel.%s", 400),
        name,
        cost_text,
        (!is_detail && row == BARREL_ROW) ? vvfp_tr("vvfp.origins/vv1_origins_icons.BARREL_CAPACITY_NOTE", BARREL_CAPACITY_NOTE, 500) : ""
    );
    if (vvfp_message_box(
            GetForegroundWindow(),
            message,
            is_detail ? "Villager Upgrades" : "Origins Upgrades",
            MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND
        ) != IDOK) {
        vv1_log_row = -1;                /* cancelled: nothing awaits a result */
        return 0;
    }
    /* Before any of the executable's writes for this row: the villagers as
       they are, and the tech points and doubler for the village's rows. */
    vv1_log_confirmed(is_detail, row);
    return 1;
}
#endif

/* Full Heal/Cure All Villagers: the .shr helper only calls this once it
   already knows at least one villager was sick or below full health (and
   has already charged for it), so this never needs its own "nothing
   happened" branch -- that message is a plain string shown directly by
   the helper without ever resolving this export. */
/* Counted results must read correctly at one. VV3 and VV5 already do this;
   these three hardcoded the plural, so a single cured villager produced
   "Cured sickness from 1 villagers." */
static const char *vv_villagers_word(int n) { return n == 1 ? "villager" : "villagers"; }

/* Capitalised forms for the Equal Division results. The possessive moves the
   apostrophe rather than just adding an "s", so it needs its own helper. */
static const char *vv_villagers_word_uc(int n) { return n == 1 ? "Villager" : "Villagers"; }
static const char *vv_villagers_possessive(int n) { return n == 1 ? "Villager's" : "Villagers'"; }


#if VV_STORY_GAME == 1
int __stdcall ShowOriginsCureResult(
    int sick_cured,
    int healed_restored
) {
    char message[128];
    vv1_log_villagers_changed(0, 5);     /* healed and cured (the executable's cure_all, already run) */
    wsprintfA(
        message,
        "Cured sickness from %d %s.\r\n\r\nRestored %d %s to full health.",
        sick_cured,
        vv_villagers_word(sick_cured),
        healed_restored,
        vv_villagers_word(healed_restored)
    );
    MessageBoxA(
        GetForegroundWindow(),
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}
#endif

/* Grant Running to All Villagers: reports each outcome on its own line, in
   the exact order and wording the OFFICIAL Origins Upgrade Prompts
   spreadsheet specifies -- granted, then dislikes removed, then each skip
   reason, with correct singular/plural throughout. granted comes from a
   fixed .shr scratch dword the native payload's running_va writes right
   before returning (see RUNNING_GRANTED_VA in
   scripts/build_vv1_origins_feature.py and report_running_granted in
   scripts/build_village_wide_origins_features.py) -- there was no register
   left to carry it back through directly. Called only for command 6
   (Running); command 8 (Set All Villagers to 18) now routes its own
   result through the generic ShowOriginsRowMessage below instead, since
   the spreadsheet gives it a plain "completed." line with no counts.

   A New Home only. The Lost Children includes this file, but its village-wide
   rows report through ShowVV2UpgradeResult, and since v1.35.56 its executable
   carries no "ShowOriginsVillageWideResult" string to resolve, so building
   this export into the VV2 companion would only ship an unreachable entry. */
#if VV_STORY_GAME == 1
int __stdcall ShowOriginsVillageWideResult(
    int command,
    int granted,
    int full_like_skipped,
    int already_running_skipped,
    int removed_running_dislike
) {
    char message[384];
    char line[128];
    if (command != 6) {
        return 0;
    }
    vv1_log_villagers_changed(0, 6);     /* the executable's running_va has run */
    wsprintfA(
        message,
        "Granted Running to %d %s.",
        granted, vv1_vpl(granted)
    );
    wsprintfA(
        line,
        "\r\n\r\nRemoved a Running dislike from %d %s.",
        removed_running_dislike, vv1_vpl(removed_running_dislike)
    );
    lstrcatA(message, line);
    wsprintfA(
        line,
        "\r\n\r\nSkipped %d %s: already like Running.",
        already_running_skipped, vv1_vpl(already_running_skipped)
    );
    lstrcatA(message, line);
    wsprintfA(
        line,
        "\r\n\r\nSkipped %d %s: already have %d likes.",
        full_like_skipped, vv1_vpl(full_like_skipped), VV_LIKE_SLOT_COUNT
    );
    lstrcatA(message, line);
    MessageBoxA(
        GetForegroundWindow(),
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}
#endif

/* All Villagers are 18: granted/already/golden_child come from three fixed
   .shr scratch dwords age_va (in the shared village-wide script,
   report_age_granted opt-in) zeroes at its own start and increments as it
   goes (AGE_GRANTED_VA/AGE_ALREADY_VA/AGE_GOLDEN_CHILD_VA) -- same shape
   as ShowOriginsMasteryResult's own granted/already-satisfied pairing,
   extended with one more count. Restored per the OFFICIAL Origins Upgrade
   Prompts spreadsheet, which asks for a counted result here after all (an
   earlier pass had briefly simplified this row to a plain "completed."
   line to match what the spreadsheet said at the time).

   The Golden Child is always excluded (hardcoded to stay a child, per the
   user) regardless of how many the village happens to have -- age_va's
   own per-villager loop tests each candidate's own Golden Child flag
   (+0x36C == 0xC7, the game's test -- see VV_IS_GOLDEN_CHILD) rather than
   assuming there is exactly one, so this reports however many were
   actually skipped for that reason, same as every other count here. */
#if VV_STORY_GAME == 1
int __stdcall ShowOriginsAgeResult(
    int granted,
    int already,
    int golden_child
) {
    char message[256];
    char line[128];
    vv1_log_villagers_changed(0, 8);     /* the executable's age_va has run */
    wsprintfA(
        message,
        "Set %d %s to Age 18.",
        granted, vv1_vpl(granted)
    );
    wsprintfA(
        line,
        "\r\n\r\nSkipped %d %s: already exactly 18.",
        already, vv1_vpl(already)
    );
    lstrcatA(message, line);
    wsprintfA(
        line,
        "\r\n\r\nSkipped %d %s: is Golden Child.",
        golden_child, vv1_vpl(golden_child)
    );
    lstrcatA(message, line);
    MessageBoxA(
        GetForegroundWindow(),
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}

/* Equal Division of Labor (both the Includes-Parenting and No-Parenting
   Tech screen rows share this one export): granted/golden_child_skipped
   come from two fixed .shr scratch dwords equal_division_core zeroes at
   its own start and increments as it goes (VV1-only, not part of the
   shared cross-game village-wide extension -- see equal_division_core's
   own comment in build_vv1_origins_feature.py). Unlike Grant Running/
   Mastery/Age, there is no "already correct" state to skip past: every
   eligible villager's job preference is reassigned unconditionally, so
   granted is simply how many villagers were actually eligible (active,
   alive, not the Golden Child).

   male_counts/female_counts each point at 5 more scratch dwords indexed
   by the same table position equal_division_core's own cyclic index
   (esi) uses -- 0=Farming, 1=Building, 2=Research, 3=Healing,
   4=Breeding, matching EQUAL_DIVISION_TABLE_BYTES's own on-screen Skills
   order, not the raw 1-5 job-preference codes written to the record.
   include_parenting selects how many of the 5 entries to report (4 for
   the No-Parenting row, which never reaches the trailing Breeding
   entry).

   records is the villager array the core just walked ([gamectx+0xADE8]).
   Before reporting, the seats the core dealt round-robin are handed out
   again by skill progress (vv1_equal_division_by_skill below): the same
   number of each sex in each job, but each villager in the job they have
   made the most progress in where there is room, random otherwise. */
#if VV_STORY_GAME == 1
/* On-screen order Farming, Building, Research, Healing, Breeding: the job
   code the core writes to +0x3D0 (EQUAL_DIVISION_TABLE_BYTES) and the skill
   that code rates (the stock chooser's own switch at 0x439C53: 1 -> +0x3C4,
   2 -> +0x3BC, 3 -> +0x3CC, 4 -> +0x3C0, 5 -> +0x3C8). */
static const int vv1_ed_code[5] = { 1, 4, 3, 5, 2 };
static const int vv1_ed_skill[5] = { 0x3C4, 0x3C0, 0x3CC, 0x3C8, 0x3BC };
#define VV1_ED_PREFERENCE 0x3D0

static int vv1_equal_division_by_skill(
    unsigned char *records,
    int include_parenting,
    const int *male_counts,
    const int *female_counts
) {
    static unsigned char *who[VVED_MAX_VILLAGERS];
    static int group[VVED_MAX_VILLAGERS];
    static float skill[VVED_MAX_VILLAGERS * VVED_MAX_SEATS];
    static int seat_of[VVED_MAX_VILLAGERS];
    int quota[2 * VVED_MAX_SEATS];
    int seats = include_parenting ? 5 : 4;
    int count = 0, seated = 0, i, s;
    unsigned int rng;
    unsigned char *rec;
    int repaired = 0;
    if (records == NULL || male_counts == NULL || female_counts == NULL) {
        return 0;   /* keep the core's round-robin */
    }
    /* The core's own eligibility, record for record: active, alive, not the
       Golden Child. */
    for (i = 0, rec = records; i < VV_MASK_SLOTS; ++i, rec += VV_RECORD_STRIDE) {
        if (rec[VV_OCCUPIED_OFFSET] == 0 || *(const int *)(rec + 0x344) <= 0
            || VV_IS_GOLDEN_CHILD(rec)) {
            continue;
        }
        who[count] = rec;
        /* Out-of-range skills are reset before they are ranked
           (native/shared/skill_repair.h). */
        repaired += vv_repair_int_skills(rec, 0x3BC, 5);
        group[count] = *(const int *)(rec + VV_GENDER_OFFSET) == VV_GENDER_MALE ? 0 : 1;
        for (s = 0; s < VVED_MAX_SEATS; ++s) {
            skill[count * VVED_MAX_SEATS + s] = s < seats
                ? (float)*(const int *)(rec + vv1_ed_skill[s]) : 0.0f;
        }
        ++count;
    }
    for (s = 0; s < VVED_MAX_SEATS; ++s) {
        quota[s] = s < seats ? male_counts[s] : 0;
        quota[VVED_MAX_SEATS + s] = s < seats ? female_counts[s] : 0;
        seated += s < seats ? male_counts[s] + female_counts[s] : 0;
    }
    if (seated != count) {
        return repaired;   /* not the array the core walked: keep its round-robin */
    }
    rng = GetTickCount() ^ (unsigned int)(UINT_PTR)records ^ 0x5EED0001u;
    vved_assign(count, seats, group, skill, quota, seat_of, &rng);
    for (i = 0; i < count; ++i) {
        if (seat_of[i] >= 0) {
            *(int *)(who[i] + VV1_ED_PREFERENCE) = vv1_ed_code[seat_of[i]];
        }
    }
    return repaired;
}
#endif

int __stdcall ShowOriginsEqualDivisionResult(
    int granted,
    int golden_child_skipped,
    int include_parenting,
    const int *male_counts,
    const int *female_counts,
    unsigned char *records
) {
    static const char *job_names[5] = {
        "Farming", "Building", "Research", "Healing", "Breeding"
    };
    char message[768];
    char line[192];
    int job_count = include_parenting ? 5 : 4;
    int i;
    int repaired = 0;
#if VV_STORY_GAME == 1
    repaired = vv1_equal_division_by_skill(records, include_parenting, male_counts, female_counts);
    /* The core's round-robin and the re-seating by skill have both run. */
    vv1_log_villagers_changed(0, include_parenting ? 9 : 10);
#else
    (void)records;
#endif
    wsprintfA(
        message,
        "Set %d %s' Job Preferences.",
        granted, vv1_vpl(granted)
    );
    for (i = 0; i < job_count; ++i) {
        int total = male_counts[i] + female_counts[i];
        wsprintfA(
            line,
            "\r\n\r\n%s: %d %s (%d Male, %d Female).",
            job_names[i], total, vv1_vpl(total),
            male_counts[i], female_counts[i]
        );
        lstrcatA(message, line);
    }
    wsprintfA(
        line,
        "\r\n\r\nSkipped %d %s: is Golden Child.",
        golden_child_skipped, vv1_vpl(golden_child_skipped)
    );
    lstrcatA(message, line);
    vv_append_skill_repairs(message, repaired);
    MessageBoxA(
        GetForegroundWindow(),
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}

/* Grant Full Mastery to All Villagers: granted/already_mastered come from
   two fixed .shr scratch dwords mastery_va zeroes at its own start and
   increments as it goes (MASTERY_GRANTED_VA/MASTERY_ALREADY_VA) -- unlike
   Running's single count, mastery_va also has an early-exit failure path
   (mastery_failure) that a stack-based accumulator couldn't survive
   cleanly, so scratch memory was the only safe option for either count. */
int __stdcall ShowOriginsMasteryResult(
    int granted,
    int already_mastered
) {
    char message[192];
    char line[128];
    vv1_log_villagers_changed(0, 7);     /* the executable's mastery_va has run */
    wsprintfA(
        message,
        "Granted Full Mastery to %d %s.",
        granted, vv1_vpl(granted)
    );
    wsprintfA(
        line,
        "\r\n\r\nSkipped %d %s: already fully mastered.",
        already_mastered, vv1_vpl(already_mastered)
    );
    lstrcatA(message, line);
    MessageBoxA(
        GetForegroundWindow(),
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}
#endif

/* No-change wording for the Tech screen's three village-wide rows (Grant
   Running to All Villagers, Grant Full Mastery to All Villagers, Set All
   Villagers to 18) -- the only three Tech rows the OFFICIAL spreadsheet
   gives distinct no-change text to instead of the shared fallback. Rows 9
   and 10 (Equal Division of Labor) share one no-change case: unlike the
   three rows above, this row never checks a villager's existing state
   before reassigning, so "no change" only means no eligible villager was
   found at all (an empty or all-Golden-Child village), not "already
   correct". */
static const char *vv1_tech_no_change_text(int row) {
    switch (row) {
    case 6: return "Everyone already likes running, or has full Likes slots. No tech points have been deducted.";
    case 7: return "Everyone has already mastered their skills. No tech points have been deducted.";
    case 8: return "Everyone is already exactly 18. No tech points have been deducted.";
    case 9:
    case 10: return "No villagers were eligible. No tech points have been deducted.";
    default: return "No changes were needed. No tech points have been deducted.";
    }
}

/* No-change wording for the Villager Details screen's rows. Set Age to 18
   (row 3) happens to already use the shared fallback text verbatim per the
   spreadsheet, so only rows 0/1/2/4 need their own case. */
static const char *vv1_detail_no_change_text(int row) {
    switch (row) {
    case 0: return "This villager is already full of youth. No tech points have been deducted.";
    case 1: return "This villager is already fully mastered. No tech points have been deducted.";
    case 2: return "This villager already likes Running. No tech points have been deducted.";
    case 4: return "The appearance is unchanged. No tech points have been deducted.";
    default: return "No changes were needed. No tech points have been deducted.";
    }
}

enum {
    VV1_ROWMSG_SUCCESS = 0,
    VV1_ROWMSG_NO_CHANGE = 1,
    VV1_ROWMSG_NO_SLOT = 2,
    VV1_ROWMSG_REMOVED = 3,
    VV1_ROWMSG_POPULATION_FULL = 4,
    VV1_ROWMSG_NO_SLOT_DISLIKE_REMOVED = 5,
    VV1_ROWMSG_IS_GOLDEN_CHILD = 6,
    /* The Details villager is a body (health <= 0): the detail_menu's
       living gate (DETAIL_LIVING_GATE_VA) refuses rows 0-3 with this. */
    VV1_ROWMSG_NOT_LIVING = 7
};

/* Generic result box for every Tech/Details row whose wording is either a
   plain "<Upgrade> completed." success line or one of a small set of
   fixed no-change/removed/blocked lines -- everything in the OFFICIAL
   Origins Upgrade Prompts spreadsheet that isn't a counted multi-line
   result (those keep their own dedicated export above: Cure, Grant
   Running to All, Grant Full Mastery to All). Replaces what used to be
   five separate ASM string-table entries (purchase_complete/removed/
   no_change/event_queued/running_unavailable) plus the now-removed
   ShowOriginsAgeResult export -- moving the text here costs the tight
   .shr string cave nothing and only a few bytes of code per call site. */
/* ------------------------------------------------------------------ *
 *  Time Warp                                                          *
 * ------------------------------------------------------------------ *
 *
 * The whole feature lives here rather than in the exe because the correct
 * behaviour needs the game speed, a per-villager pass and two sentences of
 * generated text, none of which fit in the menu's fixed handler box.
 *
 * How the engine ages a villager (stock, read off this exact build):
 *
 *   [0x004860F0] is a time_t epoch.  sub_402F70 returns "real seconds since
 *   that epoch".  Each villager keeps the slice it has not yet converted at
 *   +0x33C and the elapsed value it last saw at +0x340.  Its tick adds the
 *   difference into +0x33C and then, at 0x0042EA7C, CLAMPS it:
 *
 *       > 86400                                   -> forced to 86400
 *       > 23800 slow / 31000 normal / 38200 fast  -> forced to 31000
 *
 *   before converting with  units += (pending / 60) / speed_code  into the
 *   age at +0x348, where 20 units is one villager year.
 *
 * That clamp is why simply moving the epoch cannot work.  The advance the
 * targets need -- 36000 s at slow, 43200 s at normal and fast -- is over the
 * threshold at every speed, so all three collapse to 31000 and yield
 * 2.55 / 4.3 / 8.6 years instead of 3 / 6 / 12.  Pushing a LARGER number in
 * makes the warp smaller, which is exactly the reported bug.
 *
 * So the advance is applied in two halves:
 *
 *   1. the epoch moves by the true delta, so every other time-based system
 *      (research, events, growth) sees a real jump of the right size; and
 *   2. each living villager is credited the exact age units directly, and has
 *      its "last seen" marker moved by the same delta so its own tick does
 *      not process -- and clamp -- the same jump a second time.
 *
 * The result is exact at every speed and does not depend on the clamp.
 */
#define VV1_TW_SPEED_OFFSET      0xA318   /* game speed; 999 while paused        */
#define VV1_TW_SPEED_PAUSED      999
#define VV1_TW_TIME_EPOCH_VA     0x004860F0u
#define VV1_TW_LAST_SEEN_OFFSET  0x340    /* elapsed value this record last saw  */
#define VV1_TW_UNITS_PER_YEAR    20       /* confirmed at 0x0042EB12             */
/* Pinned rather than reusing VV_AGE_OFFSET: vv2_origins_icons.c compiles this
   file with its own VV_AGE_OFFSET (0x530), which would silently retarget this
   VV1-only code. Every VV1 Time Warp constant is game-scoped for that reason. */
#define VV1_TW_AGE_OFFSET        0x348
#define VV1_TW_HEALTH_OFFSET     0x344    /* 0 or less: a body (0x42EF05)       */

/* Speed codes are the engine's own divisors, written by the speed menu at
   0x004294C4 / 0x0042950A / 0x0042954D.  A year is 20 * 60 * code seconds:
   2 hours at normal and 1 at fast exactly, and 3h20m at slow -- slow is NOT
   the 4 hours it is often quoted as, which is why the years are targeted
   directly here instead of being derived from an hours-per-year figure. */
#define VV1_TW_SPEED_SLOW        10
#define VV1_TW_SPEED_NORMAL      6
#define VV1_TW_SPEED_FAST        3

static int vv1_time_warp_years(int speed) {
    switch (speed) {
    case VV1_TW_SPEED_SLOW:   return 3;
    case VV1_TW_SPEED_NORMAL: return 6;
    case VV1_TW_SPEED_FAST:   return 12;
    default:              return 0;   /* paused, or a code we do not know */
    }
}

static const char *vv1_speed_name(int speed) {
    switch (speed) {
    case VV1_TW_SPEED_SLOW:   return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_speed_name.s0", "slow", 0);
    case VV1_TW_SPEED_NORMAL: return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_speed_name.s1", "normal", 0);
    case VV1_TW_SPEED_FAST:   return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_speed_name.s2", "fast", 0);
    default:              return vvfp_tr("vvfp.origins/vv1_origins_icons.vv1_speed_name.s3", "unknown", 0);
    }
}

#if VV_STORY_GAME == 1
static const char *vv1_log_speed(int speed) {
    switch (speed) {
    case VV1_TW_SPEED_SLOW:   return "slow";
    case VV1_TW_SPEED_NORMAL: return "normal";
    case VV1_TW_SPEED_FAST:   return "fast";
    default:                  return "unknown";
    }
}

/* The moment the game's world clock is read at, in the game's own time() count: seconds since
   1970-01-01 UTC (the C library's time(), which this system time is). */
static int vv1_log_now(void) {
    FILETIME ft;
    ULARGE_INTEGER t;
    GetSystemTimeAsFileTime(&ft);
    t.LowPart = ft.dwLowDateTime;
    t.HighPart = ft.dwHighDateTime;
    return (int)((t.QuadPart - 116444736000000000ULL) / 10000000ULL);
}

/* The world clock in seconds, as the game computes it: its clock routine 0x402F70 calls time() (0x402F76)
   and returns difftime(now, [0x004860F0]) (0x402F87 -> 0x44B6FE, a plain subtraction) truncated to an int
   -- `now` less the epoch the Time Warp moves.  Read at one `now` before and after the move, so the two
   differ by exactly what the warp moved the epoch. */
static int vv1_log_world_clock(int now) {
    return now - *(int *)(UINT_PTR)VV1_TW_TIME_EPOCH_VA;
}
#endif

/* Applies the warp.  Returns the number of villagers whose age was credited,
   which is 0 when the record pool is not up yet or the village holds nobody to
   age -- the caller treats that as "nothing happened" and does not charge. */
static int vv1_time_warp_apply(int speed, int years) {
    unsigned char *base = VV_MASK_MANAGER;
    int units = years * VV1_TW_UNITS_PER_YEAR;
    int delta = units * 60 * speed;   /* the real seconds those units cost */
    int i, credited = 0;

    if (base == NULL) {
        return 0;
    }

    /* Count BEFORE touching anything.  A village with nobody in it must not
       move the world clock: the caller reads a zero return as "nothing
       happened" and charges nothing, so advancing global time here would give
       the jump away for free.
       The test is ANY occupied record, not any ageable one.  A village whose
       sole survivor is the Golden Child is still a village -- its clock, and
       that record's own marker, must still move; only the age credit is
       withheld below. */
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] == 1) {
            credited++;
        }
    }
    if (credited == 0) {
        return 0;
    }

    /* Half one: the world clock.  Moving the epoch backwards is how the game
       itself expresses "more time has passed"; sub_402F70 subtracts it. */
    *(int *)(UINT_PTR)VV1_TW_TIME_EPOCH_VA -= delta;

    /* Half two: exact ages, past the clamp. */
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] != 1) {
            continue;
        }
        /* The marker moves for EVERY occupied record, the Golden Child's
           included.  It is what stops that villager's own tick from putting
           this jump through the engine's clamp -- so leaving the Golden
           Child's marker alone would not keep it a child, it would age it by
           the clamped 2.55 / 4.3 / 8.6 years instead of not at all. */
        *(int *)(rec + VV1_TW_LAST_SEEN_OFFSET) += delta;
        /* A body holds its record but no longer ages: the engine's tick ages
           only the living.  Credited, a corpse lying through a warp aged with
           the village -- its age at death in the Deaths log grew, and Cause of
           Death, which knows a body by its name and age, lost its cause ("not
           recorded": the owner's Time Warps of 2026-10-05). */
        if (*(int *)(rec + VV1_TW_HEALTH_OFFSET) <= 0) {
            continue;
        }
        if (VV_IS_GOLDEN_CHILD(rec)) {
            /* Hardcoded to remain a child, the same categorical exclusion
               Set Age to 18 already makes (VV1_ROWMSG_IS_GOLDEN_CHILD). */
            continue;
        }
        *(int *)(rec + VV1_TW_AGE_OFFSET) += units;
    }
    return credited;
}

/* Tech-menu row 0.  Owns its own confirmation, afford check, charge and
   result, the same way Cure and Change Appearance for All already do, because
   what it advances and what it says both depend on the speed at the moment of
   purchase.

   Return value, which the caller branches on:
     0  the player pressed Cancel -- nothing was said and nothing was done, so
        the Tech menu reopens, exactly as Cancel does on every other row;
     1  applied and charged;
     2  refused, with the reason already shown -- the menu closes afterwards,
        which is what every other refusal in this menu does. */
#define VV1_TW_CANCELLED 0
#define VV1_TW_APPLIED   1
#define VV1_TW_REFUSED   2
#if VV_STORY_GAME == 1
int __stdcall ShowOriginsTimeWarp(
    int gamectx_ptr,
    int cost
) {
    unsigned char *ctx = (unsigned char *)(UINT_PTR)(unsigned int)gamectx_ptr;
    char message[1100];
    char cost_text[16];
    HWND owner = GetForegroundWindow();
    int *tech;
    int speed, years;
    int now, clock_before;

    if (ctx == NULL) {
        return VV1_TW_REFUSED;
    }
    speed = *(int *)(ctx + VV1_TW_SPEED_OFFSET);
    years = vv1_time_warp_years(speed);
    if (years <= 0) {
        /* Paused advances nothing at all, so it must refuse BEFORE any
           charge rather than bill for a no-op. */
        MessageBoxA(
            owner,
            speed >= VV1_TW_SPEED_PAUSED
                ? "Time Warp is unavailable while the game is paused."
                : "Time Warp could not read the game speed. No tech points "
                  "have been deducted.",
            "Origins Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return VV1_TW_REFUSED;
    }
    vv1_format_cost(cost, cost_text);
    wsprintfA(
        message,
        vvfp_tr("vvfp.origins/vv1_origins_icons.ShowOriginsTimeWarp.s3",
                "Do you want to buy Time Warp for %s tech points?\r\nOn %s game speed, this will advance %d villager years.\r\nPress OK to confirm, or Cancel.",
                700),
        cost_text,
        vv1_speed_name(speed),
        years
    );
    if (vvfp_message_box(
            owner,
            message,
            "Origins Upgrades",
            MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND
        ) != IDOK) {
        return VV1_TW_CANCELLED;
    }
    tech = (int *)(ctx + VV_TECH_POINTS_OFFSET);
    if (*tech < cost) {
        MessageBoxA(
            owner,
            "Not enough tech points.",
            "Origins Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return VV1_TW_REFUSED;
    }
    now = vv1_log_now();
    clock_before = vv1_log_world_clock(now);
    if (vv1_time_warp_apply(speed, years) <= 0) {
        MessageBoxA(
            owner,
            "Time Warp could not reach the village records. No tech points "
            "have been deducted.",
            "Origins Upgrades",
            MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
        );
        return VV1_TW_REFUSED;
    }
    *tech -= cost;
    /* One "Time warp" record; its aging is the warp itself, not a villager record. */
    vv1_log_time_warp(years, speed, clock_before, vv1_log_world_clock(now), "Time Warp");
    wsprintfA(message, "Advanced %d years.", years);
    MessageBoxA(
        owner,
        message,
        "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return VV1_TW_APPLIED;
}

#if VV_STORY_GAME == 1
/* Choose Time Skip Amount (the Story DLL drives it): one step of the Time
   Warp below, at most the years one Time Warp buys at the current speed, so
   every step is exactly a Time Warp the game already handles.  The step
   then waits for the game's own villager tick (0x42E900, every two seconds
   of the clock) to replay it -- that tick rewrites every record's marker
   (+0x340, 0x42EAE3), so a marker that moved off the value the step left
   is the sign. */
static int vv1_skip_watch = -1;        /* the record watched, -1 = none */
static int vv1_skip_mark;              /* its marker as the step left it */

static int __stdcall vv1_story_time_skip_step(int years) {
    unsigned char *world = *(unsigned char **)(UINT_PTR)0x0048AEDCu;
    unsigned char *base = VV_MASK_MANAGER;
    int speed, step, i;
    int now, clock_before;
    if (world == NULL || base == NULL || years <= 0) {
        return 0;
    }
    speed = *(int *)(world + VV1_TW_SPEED_OFFSET);
    step = vv1_time_warp_years(speed);
    if (step <= 0) {
        return -1;                     /* paused, or a speed we do not know */
    }
    if (step > years) {
        step = years;
    }
    now = vv1_log_now();
    clock_before = vv1_log_world_clock(now);
    if (vv1_time_warp_apply(speed, step) <= 0) {
        return 0;
    }
    /* Each step is one Time Warp: one "Time warp" record. */
    vv1_log_time_warp(step, speed, clock_before, vv1_log_world_clock(now), "Choose Time Skip Amount");
    vv1_skip_watch = -1;
    for (i = 0; i < VV_MASK_SLOTS; i++) {
        unsigned char *rec = base + (size_t)i * VV_RECORD_STRIDE;
        if (rec[VV_OCCUPIED_OFFSET] == 1 && *(int *)(rec + VV1_TW_HEALTH_OFFSET) > 0) {
            vv1_skip_watch = i;
            vv1_skip_mark = *(int *)(rec + VV1_TW_LAST_SEEN_OFFSET);
            break;
        }
    }
    return step;
}

static int __stdcall vv1_story_time_skip_settled(void) {
    unsigned char *base = VV_MASK_MANAGER;
    unsigned char *rec;
    if (vv1_skip_watch < 0 || base == NULL) {
        return 1;
    }
    rec = base + (size_t)vv1_skip_watch * VV_RECORD_STRIDE;
    return rec[VV_OCCUPIED_OFFSET] != 1 || *(int *)(rec + VV1_TW_HEALTH_OFFSET) <= 0
        || *(int *)(rec + VV1_TW_LAST_SEEN_OFFSET) != vv1_skip_mark;
}

/* Whether the game's clock runs (a known speed, not paused): only that time
   counts toward the time skip's replay wait (native/shared/story_bridge.h). */
static int __stdcall vv1_story_time_skip_running(void) {
    unsigned char *world = *(unsigned char **)(UINT_PTR)0x0048AEDCu;
    return world != NULL && vv1_time_warp_years(*(int *)(world + VV1_TW_SPEED_OFFSET)) > 0;
}

#endif

int __stdcall ShowOriginsRowMessage(
    int is_detail,
    int row,
    int status
) {
    char message[1100];
    const char *name = is_detail ? vv1_detail_row_name(row) : vv1_tech_row_name(row);
    /* What the row changed is logged (vv1_log_confirmed): a Details row that
       ran -- a Running dislike cleared for free included -- and the Tech
       screen's village rows bought, or a doubler removed. */
    if (is_detail) {
        if (status == VV1_ROWMSG_SUCCESS || status == VV1_ROWMSG_NO_SLOT_DISLIKE_REMOVED) {
            vv1_log_villagers_changed(1, row);
        }
    } else if (status == VV1_ROWMSG_SUCCESS && row >= 1 && row <= 4) {
        vv1_log_village_bought(row);
    } else if (status == VV1_ROWMSG_REMOVED && (row == 3 || row == 4)) {
        vv1_log_village_removed(row);
    }
    /* Any other result for the confirmed row (nothing to change, refused)
       ends it: a later result never ends it. */
    vv1_log_take(is_detail, row);
    switch (status) {
    case VV1_ROWMSG_NO_CHANGE:
        lstrcpyA(
            message,
            is_detail ? vv1_detail_no_change_text(row) : vv1_tech_no_change_text(row)
        );
        break;
    case VV1_ROWMSG_NO_SLOT:
        lstrcpyA(message, "This villager already has full Likes slots. Running can not be added.");
        break;
    case VV1_ROWMSG_NO_SLOT_DISLIKE_REMOVED:
        lstrcpyA(
            message,
            "This villager's Likes are full, so Running could not be added, "
            "but its Running dislike was removed. No tech points have been deducted."
        );
        break;
    case VV1_ROWMSG_REMOVED:
        wsprintfA(message, vvfp_tr("vvfp.origins/vv1_origins_icons.ShowOriginsRowMessage.s2", "%s was removed. No refund was issued.", 400), name);
        break;
    case VV1_ROWMSG_POPULATION_FULL:
        lstrcpyA(message, "Village population is close to its maximum. The Barrel of Babies needs room for 3 children. No tech points have been deducted.");
        break;
    case VV1_ROWMSG_IS_GOLDEN_CHILD:
        lstrcpyA(message, "This villager is the Golden Child. No tech points have been deducted.");
        break;
    case VV1_ROWMSG_NOT_LIVING:
        /* The same wording The Lost Children and The Tree of Life use. */
        lstrcpyA(message, "No valid living villager is selected. No tech points have been deducted.");
        break;
    default:
        wsprintfA(message, vvfp_tr("vvfp.origins/vv1_origins_icons.ShowOriginsRowMessage.s6", "%s completed.", 400), name);
        break;
    }
    vvfp_message_box(
        GetForegroundWindow(),
        message,
        is_detail ? "Villager Upgrades" : "Origins Upgrades",
        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND
    );
    return 0;
}
#endif
