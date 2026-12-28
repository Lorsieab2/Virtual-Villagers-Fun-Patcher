/* The head looks of one village, kept in the patcher's own per-save file and following each villager.
   Included by vvfp_head_look.c, and unchanged by native/vvfp_head_look/head_look_harness.c (which gives it a
   village of its own on real files).

   WHAT IS KEPT.  For each villager record, the look Change Appearance chose: 0 Auto (the game's own rule,
   the old head from a shown age of 1,100), 1 Young, 2 Old.  Nothing is ever written into a villager record
   (the owner: patcher data goes in the patcher's own files, never in record bytes).

   THE FILE.  The save's own "Virtual Villagers Fun Patcher\Save <S>\Data\Head Looks\Head Looks - Save <S>.dat"
   (native/shared/per_save_data.h routes it; an older-layout copy is used while one is there), written
   through native/shared/sidecar_io.h -- to "<path>.tmp", checked, then put in place, so a crash or a full disk
   never leaves half a file -- and never before the slot's load has settled.  Little-endian:

       u32 magic 'VHL2' (0x324C4856), u32 game (1..5), u32 count (150 or 256, the build's records),
       u32 roster[count]   the identity of the LIVING villager in each record when it was written (0 = nobody)
       u32 id[count]       the identity each look was kept for (0 = none) -- for a look left on an empty
                           record (a body not yet buried, a villager away) the only place it is named
       u8  look[count]     0 Auto, 1 Young, 2 Old

   exactly 12 + count * 9 bytes.  The roster names the living only, so the next load's village test and its
   packing are judged on the living: a dead villager's identity there would shift every later rank by one
   and make the village's own file look like another village's.  The first layout, 'VHL1' (0x314C4856,
   12 + count * 5 bytes: the roster, which named a look's identity on an empty record too, and the looks), is
   still read.  A file of another shape, game or size is moved aside intact (sidecar_io.h) and the village
   starts with every look Auto; a look value above 2 reads as Auto.

   FOLLOWING THE VILLAGER -- the pattern of the Origins masks (VV5's "Village Masks - Save S.dat",
   native/vv5_task9_origins: Vv5MaskSync, vv5_mask_sidecar_load), with the same shared rules
   (native/shared/mask_follow.h, foreign_sidecar.h):
     * the file belongs to the village whose living roster it shares a STRICT majority with (of the smaller
       roster) -- each villager found wherever it is, not only at the same record or the packed rank (a
       death the file was not written after, a quit right after it, shifts every later rank) -- never to a
       slot alone: slots are reused by Start Over and by copied saves;
     * on a load the game packs its records 0, 1, 2, ... (after a death everyone behind moves down), so each
       look goes to the one villager with its stored identity (name, sex and the parents' names; A New Home:
       name, sex and family), wherever they are now; an identity two villagers share is never guessed at;
     * during play a birth or a death moves nobody: a look stays on its record while the record is empty
       (a body not yet buried, a villager away) and is dropped the moment anyone else holds it -- a newborn
       in a dead villager's record never inherits a look; a RENAME keeps the look (one record changed, the
       sex and parents unchanged);
     * another village's file in the slot is never replaced: a table with nothing in it is never written
       over it, and the first look chosen moves it aside first;
     * Start Over deletes the file (native/shared/save_reset.c); the new founders share nobody with the
       table, so it is cleared and reloaded from the (now missing) file: every look Auto.

   The includer defines, for its game: HL_MAX, hl_slots(), hl_record(i), hl_present(r), hl_identity(r),
   hl_stable(r), hl_slot_now(), hl_game(). */

#include "../shared/villager_rekey.h"   /* a rename at a load keeps the look (VvfpVillagersRenamed) */
#include "../shared/sex_change.h"       /* ...and so does a sex change (VvfpVillagerSexChanged) */

/* An includer may keep a per-villager value of its own in the same shape (native/vvfp_gender_presentation: 0 or 1,
   its own magic, folder and name, no first layout); every default below is the Head Looks' own.

   HL_SECOND (native/vvfp_skin_tones: a villager's birth tone beside their tone): a second byte per villager,
   g_second, which follows its villager exactly as the first does and is written after it -- the file is then
   12 + count * 10 bytes.  The includer also defines HL_MAGIC_ONE_BYTE, the magic of its own earlier
   one-byte file (12 + count * 9 bytes), still read, and HL_SECOND_OF(v), what the second byte of such a
   file's value v is taken to be.  Without HL_SECOND nothing below is compiled differently.

   HL_BLOB (native/vvfp_custom_likes: the player's own words a villager likes and dislikes), never with HL_SECOND:
   HL_BLOB bytes per villager, g_blob, which follow the villager as the first byte does and are written after
   it -- the file is then 12 + count * (9 + HL_BLOB) bytes.  Without HL_BLOB nothing below is compiled
   differently. */
#ifndef HL_MAGIC
#define HL_MAGIC 0x324C4856u            /* 'VHL2' */
#endif
#ifndef HL_MAGIC_V1
#define HL_MAGIC_V1 0x314C4856u         /* 'VHL1', still read */
#endif
#ifndef HL_READS_V1
#define HL_READS_V1 1                   /* the first layout is still read */
#endif
#ifndef HL_LOOK_MAX
#define HL_LOOK_MAX 2                   /* the largest value kept: 2 Old */
#endif
#ifndef HL_FILE_NAME
#define HL_FILE_NAME "Head Looks - Save 0.dat"
#define HL_FILE_SLOT_AT (sizeof "Head Looks - Save " - 1)
#endif
#define HL_HEADER 12u
#ifdef HL_SECOND
#define HL_FILE_BYTES(count) (HL_HEADER + (DWORD)(count) * 10u)
#define HL_FILE_BYTES_ONE_BYTE(count) (HL_HEADER + (DWORD)(count) * 9u)
#elif defined(HL_BLOB)
#define HL_FILE_BYTES(count) (HL_HEADER + (DWORD)(count) * (9u + HL_BLOB))
#else
#define HL_FILE_BYTES(count) (HL_HEADER + (DWORD)(count) * 9u)
#endif
#define HL_FILE_BYTES_V1(count) (HL_HEADER + (DWORD)(count) * 5u)
#define HL_FILE_MAX HL_FILE_BYTES(HL_MAX)
#define HL_SYNC_MS 250u
#ifndef HL_KIND
#define HL_KIND "Head Looks"
#endif

static unsigned char g_look[HL_MAX];          /* by record: 0 Auto, 1 Young, 2 Old */
#ifdef HL_SECOND
static unsigned char g_second[HL_MAX];        /* by record: the includer's second byte */
#endif
#ifdef HL_BLOB
static unsigned char g_blob[HL_MAX][HL_BLOB]; /* by record: the includer's own bytes */
#endif
static unsigned int g_look_id[HL_MAX];        /* the identity each look was kept for */
static unsigned int g_roster[HL_MAX];         /* who held each record at the last look */
static unsigned int g_stable[HL_MAX];         /* ...and what a rename leaves of it */
static int g_have_roster;                     /* the table belongs to the village on screen */
static int g_slot;                            /* the slot it was loaded for */
static DWORD g_sync_tick;
static int g_sync_tried;                      /* g_sync_tick holds an attempt, with or without a roster */
static vv_sidecar_gate g_gate;
static int g_foreign;                         /* the slot's file is another village's */
static unsigned char g_file[HL_FILE_MAX];

/* Every record's identity and stable part (0 for a record nobody holds); returns how many are held. */
static int hl_roster(unsigned int *ids, unsigned int *stable) {
    int i, n = 0, slots = hl_slots();
    memset(ids, 0, HL_MAX * sizeof(unsigned int));
    memset(stable, 0, HL_MAX * sizeof(unsigned int));
    for (i = 0; i < slots && i < HL_MAX; ++i) {
        const unsigned char *r = hl_record(i);
        if (r != NULL && hl_present(r)) {
            ids[i] = hl_identity(r);
            stable[i] = hl_stable(r);
            ++n;
        }
    }
    return n;
}

/* How many of `a`'s villagers are in `b`, wherever they are there (a packed load moves everyone behind a
   death down; a death the file was not written after shifts every later rank too). */
static int hl_overlap(const unsigned int *a, const unsigned int *b) {
    int i, j, n = 0;
    for (i = 0; i < HL_MAX; ++i) {
        if (a[i] == 0) {
            continue;
        }
        for (j = 0; j < HL_MAX; ++j) {
            if (b[j] == a[i]) {
                ++n;
                break;
            }
        }
    }
    return n;
}

static int hl_living(const unsigned int *a) {
    int i, n = 0;
    for (i = 0; i < HL_MAX; ++i) {
        n += a[i] != 0;
    }
    return n;
}

/* The same village: a STRICT majority of the smaller roster is shared (vv5_roster_same). */
static int hl_same_village(const unsigned int *a, const unsigned int *b) {
    int la = hl_living(a), lb = hl_living(b);
    int need = la < lb ? la : lb;
    if (need == 0) {
        return 0;
    }
    return hl_overlap(a, b) >= need / 2 + 1;
}

/* The slot's file. */
static int hl_path(int slot, char *out) {
    char name[] = HL_FILE_NAME;
    if (slot < 1 || slot > 5) {
        return 0;
    }
    name[HL_FILE_SLOT_AT] = (char)('0' + slot);
    return vv_ps_data_file_a(out, HL_KIND, name, VV_PS_RESERVE);
}

static int hl_valid(const unsigned char *data, DWORD len, void *ctx) {
    unsigned int magic, game, count;
    (void)ctx;
    if (len < HL_HEADER) {
        return 0;
    }
    memcpy(&magic, data, 4);
    memcpy(&game, data + 4, 4);
    memcpy(&count, data + 8, 4);
#ifdef HL_SECOND
    if (game == (unsigned int)hl_game() && (count == 150u || count == 256u) && count <= HL_MAX
        && magic == HL_MAGIC_ONE_BYTE && len == HL_FILE_BYTES_ONE_BYTE(count)) {
        return 1;
    }
#endif
    return game == (unsigned int)hl_game() && (count == 150u || count == 256u) && count <= HL_MAX
        && ((magic == HL_MAGIC && len == HL_FILE_BYTES(count))
            || (HL_READS_V1 && magic == HL_MAGIC_V1 && len == HL_FILE_BYTES_V1(count)));
}

/* Write the table with the roster it belongs to.  1 when it is on disk (or there was nothing to write over
   another village's file). */
#ifdef HL_BLOB
static int g_unsaved;                    /* the last write of the bound table failed: the owner's look tries again */
#endif
static int hl_publish(void) {
    static unsigned int ids[HL_MAX];
    char path[MAX_PATH];
    unsigned int header[3];
#if defined(HL_SECOND) || defined(HL_BLOB)
    const void *parts[5];
    DWORD sizes[5];
#else
    const void *parts[4];
    DWORD sizes[4];
#endif
    int i, nothing, slots = hl_slots();
#ifdef HL_BLOB
    g_unsaved = 1;
#endif
    if (!g_have_roster || !vv_sidecar_gate_ready(&g_gate, g_slot) || !hl_path(g_slot, path)) {
        return 0;
    }
    /* The roster names the living only; a look left on an empty record keeps its identity in `ids` alone. */
    for (i = 0; i < HL_MAX; ++i) {
        ids[i] = g_look[i] != 0 ? g_look_id[i] : 0u;
    }
    header[0] = HL_MAGIC;
    header[1] = (unsigned int)hl_game();
    header[2] = (unsigned int)slots;
    parts[0] = header;   sizes[0] = sizeof header;
    parts[1] = g_roster; sizes[1] = (DWORD)slots * sizeof(unsigned int);
    parts[2] = ids;      sizes[2] = (DWORD)slots * sizeof(unsigned int);
    parts[3] = g_look;   sizes[3] = (DWORD)slots;
    if (!vv_foreign_before_write(&g_foreign, path, vv_table_any(g_look, slots), &nothing)) {
#ifdef HL_BLOB
        g_unsaved = !nothing;
#endif
        return nothing;
    }
#ifdef HL_SECOND
    parts[4] = g_second; sizes[4] = (DWORD)slots;
    return vv_sidecar_publish(&g_gate, path, parts, sizes, 5);
#elif defined(HL_BLOB)
    parts[4] = g_blob;   sizes[4] = (DWORD)slots * HL_BLOB;
    g_unsaved = !vv_sidecar_publish(&g_gate, path, parts, sizes, 5);
    return !g_unsaved;
#else
    return vv_sidecar_publish(&g_gate, path, parts, sizes, 4);
#endif
}

/* Move each look to where its villager is in `live` (mask_follow.h): `stored` the identity each look was
   kept for, `stored_roster` who held each record.  1 when the table changed. */
static int hl_follow(const unsigned int *stored, const unsigned int *stored_roster, const unsigned int *live,
                     int in_play) {
    static unsigned char moved[HL_MAX];
    static unsigned int moved_id[HL_MAX];
    int slots = hl_slots();
    int changed = in_play
        ? vv_mask_follow_in_play(slots, g_look, stored, stored_roster, live, 0, moved, moved_id)
        : vv_mask_follow(slots, g_look, stored, stored_roster, live, 0, moved, moved_id);
#ifdef HL_SECOND
    {
        /* The second byte goes wherever the first went: the same identities, the same moves. */
        static unsigned char second_moved[HL_MAX];
        static unsigned int second_id[HL_MAX];
        if (in_play) {
            (void)vv_mask_follow_in_play(slots, g_second, stored, stored_roster, live, 0, second_moved, second_id);
        } else {
            (void)vv_mask_follow(slots, g_second, stored, stored_roster, live, 0, second_moved, second_id);
        }
        memcpy(g_second, second_moved, (size_t)slots);
    }
#endif
#ifdef HL_BLOB
    {
        /* The bytes go wherever the first went.  A value that moved had an identity no other value has
           (mask_follow.h), so its old place is the one entry with the identity it is kept under now; one that
           stayed is at its own record. */
        static unsigned char blob_moved[HL_MAX][HL_BLOB];
        int i, j;
        memset(blob_moved, 0, sizeof blob_moved);
        for (i = 0; i < slots; ++i) {
            if (moved[i] == 0) {
                continue;
            }
            j = i;
            if (g_look[i] == 0 || stored[i] != moved_id[i]) {
                for (j = 0; j < slots && !(g_look[j] != 0 && stored[j] == moved_id[i]); ++j) {
                }
            }
            if (j < slots) {
                memcpy(blob_moved[i], g_blob[j], HL_BLOB);
            }
        }
        memcpy(g_blob, blob_moved, sizeof g_blob);
    }
#endif
    memcpy(g_look, moved, (size_t)slots);
    memcpy(g_look_id, moved_id, (size_t)slots * sizeof(unsigned int));
    return changed;
}

/* Load the slot's file for the village whose roster is `live`.  The table is cleared FIRST, so every
   failure leaves every look Auto.  1 when the load settled (read, missing, or an invalid file moved aside),
   0 while it must stay pending (blocked: nothing may be written).  *rewrite: the looks moved on the way. */
static int hl_load(int slot, const unsigned int *live, int *rewrite) {
    static unsigned int filesnap[HL_MAX], fileids[HL_MAX];
    char path[MAX_PATH];
    DWORD got = 0;
    unsigned int count, magic, looks_at;
    int status, kept, i, renamed;
    memset(g_look, 0, sizeof g_look);
    memset(g_look_id, 0, sizeof g_look_id);
#ifdef HL_SECOND
    memset(g_second, 0, sizeof g_second);
#endif
#ifdef HL_BLOB
    memset(g_blob, 0, sizeof g_blob);
#endif
    g_foreign = 0;
    *rewrite = 0;
    vv_sidecar_gate_bind(&g_gate, slot);
    if (vv_sidecar_gate_throttled(&g_gate)) {
        return 0;
    }
    if (!hl_path(slot, path)) {
        vv_sidecar_gate_block(&g_gate);
        return 0;
    }
    status = vv_sidecar_load(&g_gate, path, g_file, sizeof g_file, &got, hl_valid, NULL);
    if (status == VV_SIDECAR_LOAD_BLOCKED) {
        return 0;
    }
    if (status != VV_SIDECAR_LOAD_VALID) {
        return 1;                               /* no file (or an invalid one set aside): every look Auto */
    }
    memcpy(&magic, g_file, 4);
    memcpy(&count, g_file + 8, 4);
    kept = (int)count < hl_slots() ? (int)count : hl_slots();
    memset(filesnap, 0, sizeof filesnap);
    memset(fileids, 0, sizeof fileids);
    memcpy(filesnap, g_file + HL_HEADER, (size_t)kept * sizeof(unsigned int));
#ifdef HL_SECOND
    if (magic == HL_MAGIC || magic == HL_MAGIC_ONE_BYTE) {    /* both name each value's villager */
#else
    if (magic == HL_MAGIC) {
#endif
        memcpy(fileids, g_file + HL_HEADER + count * 4u, (size_t)kept * sizeof(unsigned int));
        looks_at = HL_HEADER + count * 8u;
    } else {
        memcpy(fileids, filesnap, sizeof fileids);  /* 'VHL1': the roster named each look's villager */
        looks_at = HL_HEADER + count * 4u;
    }
    /* Villagers another companion renamed as the village loaded (native/shared/villager_rekey.h), and those
       whose sex changed (native/shared/sex_change.h, the slot's log): the identities the file keeps for them
       read as the ones they have now. */
    (void)vv_sex_log_note(hl_game(), slot, hl_slots(), hl_record, hl_present, hl_identity);
    renamed = vv_rekey_apply(slot, filesnap, kept) + vv_rekey_apply(slot, fileids, kept);
    g_foreign = !hl_same_village(filesnap, live);
    if (g_foreign) {
        return 1;                               /* another village's file: kept, never replaced */
    }
    for (i = 0; i < kept; ++i) {
        unsigned char v = g_file[looks_at + (unsigned int)i];
        g_look[i] = v <= HL_LOOK_MAX ? v : 0;             /* the file is the player's to edit: anything else is Auto */
        if (g_look[i] == 0) {
            fileids[i] = 0;
        }
#ifdef HL_SECOND
        g_second[i] = g_look[i] == 0 ? 0
            : magic == HL_MAGIC ? g_file[looks_at + count + (unsigned int)i] : (unsigned char)HL_SECOND_OF(g_look[i]);
#endif
#ifdef HL_BLOB
        if (g_look[i] != 0) {
            memcpy(g_blob[i], g_file + looks_at + count + (unsigned int)i * HL_BLOB, HL_BLOB);
        }
#endif
    }
    /* A 'VHL1' file is written again in this layout, and one read through rename pairs under the names
       its villagers have now. */
    *rewrite = hl_follow(fileids, filesnap, live, 0) || magic != HL_MAGIC || renamed > 0;
    return 1;
}

/* Villagers renamed as the village loaded, by another companion (native/shared/villager_rekey.h; the
   records at `stride`, the name at name_at, name_bytes): the pairs are kept for the slot's file (hl_load),
   and a table already held for the slot is carried and written now.  Returns how many pairs were kept. */
static int hl_renamed(int slot, int count, const void *const *records, const char *const *old_names,
                      unsigned int stride, unsigned int name_at, unsigned int name_bytes) {
    static unsigned int from[VV_REKEY_BATCH], to[VV_REKEY_BATCH];
    int n = vv_rekey_pairs(count, records, old_names, hl_identity, stride, name_at, name_bytes, from, to);
    int kept;
    /* An old identity somebody outside the batch still carries may be theirs: left alone. */
    (void)vv_rekey_drop_carried(from, n, records, hl_slots(), hl_record, hl_present, hl_identity);
    kept = vv_rekey_note(slot, from, to, n);
    if (kept > 0 && g_have_roster && g_slot == slot
        && vv_rekey_apply(slot, g_roster, HL_MAX) + vv_rekey_apply(slot, g_look_id, HL_MAX) > 0) {
        (void)hl_publish();
    }
    return kept;
}

/* A villager's sex changed (native/shared/sex_change.h): `record` live, `before` as it was.  The look stays
   theirs: the pair is kept for the slot's file, and a table held for the slot is carried (the roster, the
   look's identity and the stable part, so a later rename is still told as one) and written now. */
static int hl_sex_changed(int slot, const unsigned char *record, const unsigned char *before) {
    unsigned int from, to;
    int i;
    if (!vv_sex_changed_note(slot, record, before, hl_slots(), hl_record, hl_present, hl_identity, &from, &to)) {
        return 0;
    }
    if (g_have_roster && g_slot == slot) {
        (void)vv_rekey_apply(slot, g_roster, HL_MAX);
        (void)vv_rekey_apply(slot, g_look_id, HL_MAX);
        for (i = 0; i < hl_slots() && i < HL_MAX; ++i) {
            if (hl_record(i) == record) {
                g_stable[i] = hl_stable(record);
            }
        }
        (void)hl_publish();
    }
    return 1;
}

/* Bind the table to the village on screen (throttled: at most every HL_SYNC_MS).  Called on head draws and
   from the Change Appearance window.  1 when the table is that village's. */
static int hl_sync(void) {
    static unsigned int cur[HL_MAX], cur_stable[HL_MAX];
    DWORD now = GetTickCount();
    int slot, renamed, rewrite;
    /* Throttled with or without a roster: while none can be had (no slot, nobody in the records, a load
       that is blocked) a draw must not rescan every record and clear the table each time it asks.  A
       Change Appearance pick still looks at once (hl_set / hl_set_many move g_sync_tick back). */
    if ((g_have_roster || g_sync_tried) && (DWORD)(now - g_sync_tick) < HL_SYNC_MS) {
        return g_have_roster;
    }
    g_sync_tick = now;
    g_sync_tried = 1;
    slot = hl_slot_now();
    if (slot <= 0 || hl_roster(cur, cur_stable) == 0) {
        return 0;                               /* no village known: nothing touched */
    }
    if (g_have_roster && slot == g_slot) {
        renamed = vv_roster_renamed_in_play(HL_MAX, g_roster, g_stable, cur, cur_stable);
        if (renamed >= 0) {
            /* A rename: the same villager, the look stays on the record under the new name. */
            g_roster[renamed] = cur[renamed];
            if (g_look[renamed] != 0) {
                g_look_id[renamed] = cur[renamed];
            }
            memcpy(g_stable, cur_stable, sizeof g_stable);
            hl_publish();
            return 1;
        }
        if (hl_same_village(g_roster, cur)) {
            if (memcmp(g_roster, cur, sizeof cur) != 0) {
                /* A birth, a death, or a reload of the same village: each look goes to its villager. */
                hl_follow(g_roster, g_roster, cur, 1);
                memcpy(g_roster, cur, sizeof cur);
                memcpy(g_stable, cur_stable, sizeof cur_stable);
                hl_publish();
            }
            return 1;
        }
    }
    /* Another village (or the first look): reload, adopt only a settled load. */
    g_have_roster = 0;
    if (!hl_load(slot, cur, &rewrite)) {
        return 0;
    }
    memcpy(g_roster, cur, sizeof cur);
    memcpy(g_stable, cur_stable, sizeof cur_stable);
    g_have_roster = 1;
    g_slot = slot;
#ifdef HL_BLOB
    g_unsaved = 0;                              /* another table: this file's own */
#endif
    if (rewrite) {
        hl_publish();
    }
    return 1;
}

/* The record's number, or -1 when `record` is not the start of one (the records are one array). */
static int hl_index(const unsigned char *record) {
    const unsigned char *first = hl_record(0);
    const unsigned char *second = hl_record(1);
    size_t stride, offset;
    if (first == NULL || second == NULL || record < first) {
        return -1;
    }
    stride = (size_t)(second - first);
    offset = (size_t)(record - first);
    if (offset % stride != 0 || offset / stride >= (size_t)hl_slots()) {
        return -1;
    }
    return (int)(offset / stride);
}

/* The look of the villager in `record`: 0 Auto, 1 Young, 2 Old (Auto while the village is not known). */
static int hl_get(const unsigned char *record) {
    int i;
    if (record == NULL || !hl_sync()) {
        return 0;
    }
    i = hl_index(record);
    if (i < 0 || g_roster[i] == 0 || g_roster[i] != hl_identity(record)) {
        return 0;
    }
    return g_look[i];
}

/* Keep `look` for the villager in `record`.  1 when the file says so; otherwise nothing changed. */
static int hl_set(const unsigned char *record, int look) {
    unsigned char was;
    unsigned int was_id;
    int i;
    if (record == NULL || look < 0 || look > HL_LOOK_MAX) {
        return 0;
    }
    g_sync_tick = GetTickCount() - HL_SYNC_MS;  /* look at the village now, not a moment ago */
    if (!hl_sync()) {
        return 0;
    }
    i = hl_index(record);
    if (i < 0 || !hl_present(record) || g_roster[i] != hl_identity(record)) {
        return 0;
    }
    was = g_look[i];
    was_id = g_look_id[i];
    g_look[i] = (unsigned char)look;
    g_look_id[i] = look != 0 ? g_roster[i] : 0u;
    if (!hl_publish()) {
        g_look[i] = was;                        /* memory never says what the file does not */
        g_look_id[i] = was_id;
        return 0;
    }
    return 1;
}

/* Keep looks[k] for the villager in records[k], k < count, in ONE write of the file (Change Appearance for
   All).  Every record must be a held villager of the village on screen and every look 0..2, or nothing is
   changed; a write that fails puts every look back.  1 when the file says so for all of them. */
static int hl_set_many(const unsigned char *const *records, const int *looks, int count) {
    static unsigned char was[HL_MAX];
    static unsigned int was_id[HL_MAX];
    int at[HL_MAX];
    int k;
    if (records == NULL || looks == NULL || count <= 0 || count > HL_MAX) {
        return 0;
    }
    g_sync_tick = GetTickCount() - HL_SYNC_MS;  /* look at the village now, not a moment ago */
    if (!hl_sync()) {
        return 0;
    }
    for (k = 0; k < count; ++k) {
        int i = records[k] != NULL ? hl_index(records[k]) : -1;
        if (i < 0 || looks[k] < 0 || looks[k] > HL_LOOK_MAX || !hl_present(records[k])
            || g_roster[i] != hl_identity(records[k])) {
            return 0;
        }
        at[k] = i;
    }
    memcpy(was, g_look, sizeof was);
    memcpy(was_id, g_look_id, sizeof was_id);
    for (k = 0; k < count; ++k) {
        g_look[at[k]] = (unsigned char)looks[k];
        g_look_id[at[k]] = looks[k] != 0 ? g_roster[at[k]] : 0u;
    }
    if (!hl_publish()) {
        memcpy(g_look, was, sizeof was);        /* memory never says what the file does not */
        memcpy(g_look_id, was_id, sizeof was_id);
        return 0;
    }
    return 1;
}
