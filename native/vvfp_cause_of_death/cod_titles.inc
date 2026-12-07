/* ESTEEMED ELDER EARNED IS LOGGED (the owner, 2026-12-06: "everything is important and must be logged for
   everything in all vv and vf games").  Included by vvfp_cause_of_death.c after cod_backfill.inc
   (cod_data_path); called by the save-time roster (cod_roster.inc), which has just matched each villager kept
   at the last save to one in the village now, by who they are.

   The title is never stored by the game: the Villager Details screen derives it each time it is drawn (The
   Secret City 0x462570 and New Believers 0x475610 in the stock game; A New Home, The Lost Children and The Tree
   of Life with "Esteemed Elders in Every Game", native/shared/esteemed_elder.h).  So at each save a villager who
   is an Esteemed Elder now -- by the rule the Details screen uses (cod_esteemed) -- and was not at the last save
   gets a "Title earned" record (kind VV_KIND_TITLE, native/shared/village_change_log.h), written at once by
   VillageRecordAtSave -- the save it is found at has already been made, and the file below already marks them:
       Title earned
         Name / titles / Age / Sex
         Title: (none) -> Esteemed Elder
         Changed by: Esteemed Elders in Every Game (three skills mastered)      (A New Home, The Lost Children,
                     the game (three skills mastered)                             The Tree of Life / the stock ones)
         Head / Body / Likes / Dislikes

   ONCE PER VILLAGER.  Who has had the title is kept per save slot:
       <save folder>\Virtual Villagers Fun Patcher Data\Titles Earned\
           Virtual Villagers N Titles Earned - Save S.dat
   FORMAT (little-endian), exactly 16 + 4 * count bytes: u32 magic 'VTE1', u32 version 1, u32 game, u32 count,
   then count distinct non-zero u32 identities (titles_identity: the name, sex, head, body, likes and dislikes).
   Only ever added to: an identity the roster follows to a new one (a rename, new looks, new likes) is carried by
   adding the new one, so a villager whose skills fall and rise again is never logged twice.  Every Esteemed Elder
   seen at a save is added, logged or not -- one who already was at the last save (or at the first save this build
   sees) has no record: when they earned it is not known here (Repair Saves & Logs recovers it from the Village
   History, src/vv_log_retro_records.py).  A file that cannot be read (held by another program) decides nothing at
   that save; one that is not this game's is never overwritten.  Start Over deletes it (native/shared/save_reset.c). */

#include "village_change_log.h"
#include "esteemed_elder.h"

#define TITLES_MAGIC 0x31455456u          /* 'VTE1' */
#define TITLES_VERSION 1u
#define TITLES_HEADER 16u
#define TITLES_MAX 8192u

static struct {
    int game;
    int slot;
    vv_sidecar_gate gate;
    char path[MAX_PATH];
} titles_file;

static unsigned char titles_buffer[TITLES_HEADER + TITLES_MAX * 4u];
static unsigned int titles_count;

static int titles_validate(const unsigned char *data, DWORD length, void *context) {
    unsigned int count, i;
    (void)context;
    if (length < TITLES_HEADER) {
        return 0;
    }
    count = *(const unsigned int *)(data + 12);
    if (*(const unsigned int *)data != TITLES_MAGIC || *(const unsigned int *)(data + 4) != TITLES_VERSION
        || *(const unsigned int *)(data + 8) != (unsigned int)g_game || count > TITLES_MAX
        || length != TITLES_HEADER + count * 4u) {
        return 0;
    }
    for (i = 0; i < count; ++i) {
        if (*(const unsigned int *)(data + TITLES_HEADER + 4u * i) == 0u) {
            return 0;
        }
    }
    return 1;
}

/* FNV-1a over the name, sex, head, body, likes and dislikes (`kept`: a roster entry). Never 0. */
static unsigned int titles_identity(const unsigned char *p, int kept) {
    const struct game_records *r = &REC[g_game];
    const unsigned char *name = id_field(p, kept, r->name);
    unsigned int h = 2166136261u, i;
    int values[3];
    for (i = 0; i < r->name_capacity && name[i] != 0; ++i) {
        h = (h ^ name[i]) * 16777619u;
    }
    values[0] = id_int(p, kept, r->sex);
    values[1] = id_int(p, kept, r->head);
    values[2] = id_int(p, kept, r->body);
    for (i = 0; i < sizeof values; ++i) {
        h = (h ^ ((const unsigned char *)values)[i]) * 16777619u;
    }
    if (PREFS[g_game][2] != 0u) {
        const unsigned char *likes = id_field(p, kept, PREFS[g_game][0]);
        const unsigned char *dislikes = id_field(p, kept, PREFS[g_game][1]);
        for (i = 0; i < 4u * PREFS[g_game][2]; ++i) {
            h = (h ^ likes[i]) * 16777619u;
            h = (h ^ dislikes[i]) * 16777619u;
        }
    }
    return h != 0u ? h : 1u;
}

/* How many of `count` skills at `at` are at 88 or more (`floats`: float skills). */
static int titles_mastered(const unsigned char *r, unsigned int at, int count, int floats, int level) {
    int i, n = 0;
    for (i = 0; i < count; ++i) {
        n += floats ? *(const float *)(r + at + 4u * (unsigned int)i) >= (float)level
                    : *(const int *)(r + at + 4u * (unsigned int)i) >= level;
    }
    return n;
}

/* Is the villager in the whole record `r` an Esteemed Elder as the Details screen titles them?  *stock: the
   game's own title (not the row's). */
static int cod_esteemed(const unsigned char *r, int *stock) {
    int n, role;
    *stock = 0;
    switch (g_game) {
    case 1:
    case 4:
        return vv_elder_rule(g_game, r) && vv_elders_row_on();
    case 2:
        if (r[0x558] != 0) {
            return 0;                     /* a totem statue */
        }
        if (r[0x7FC] != 0) {
            /* The game's own elder flag: set by its elder pass 0x44D4C0 (through 0x44D190, which makes the
               Elder Totem) for a living villager, not a totem, with three of the five skills at 88 or more,
               while the village has fewer than 50 elders. */
            *stock = 2;
            return 1;
        }
        return vv_elder_rule(2, r) && vv_elders_row_on();
    case 3:
        *stock = 1;
        return r[0xE80] == 0 && titles_mastered(r, 0xEAC, 5, 0, 88) >= 3;   /* the Tribal Chief's title comes first */
    case 5:
        *stock = 1;
        n = titles_mastered(r, 0x1C5C, 6, 1, 88);
        role = *(const int *)(r + VV5_TYPE);
        if (n < 3) {
            return 0;
        }
        if (r[VV5_FACTION] == 0) {
            return role != 13;            /* a Retired Heathen Chief's title instead */
        }
        return !vv_elders_row_on() && (role < 12 || role > 17);   /* a Heathen: the stock panel's, a role's first */
    default:
        return 0;
    }
}

static int titles_has(unsigned int id) {
    unsigned int i;
    for (i = 0; i < titles_count; ++i) {
        if (*(const unsigned int *)(titles_buffer + TITLES_HEADER + 4u * i) == id) {
            return 1;
        }
    }
    return 0;
}

static int titles_add(unsigned int id) {
    if (id == 0u || titles_has(id) || titles_count >= TITLES_MAX) {
        return 0;
    }
    *(unsigned int *)(titles_buffer + TITLES_HEADER + 4u * titles_count++) = id;
    return 1;
}

/* At a save, after the roster's match: `kept` the villagers of the last save (`kept_count`, NULL entries none),
   `live` the records of the villagers now (`live_count`), `live_match[j]` the kept villager live villager `j` is
   (-1 none).  `scratch` a record-sized buffer. */
static void titles_at_save(int slot, const unsigned char *records, const unsigned char *const *kept,
                           unsigned int kept_count, const int *kept_match, const int *live, int live_count,
                           const int *live_match, unsigned char *scratch) {
    const struct game_records *r = &REC[g_game];
    unsigned int span = r->snapshot_hi - r->snapshot_lo, i;
    DWORD length = 0;
    int result, j, dirty = 0;
    if (records == NULL || slot <= 0 || scratch == NULL) {
        return;
    }
    if (slot != titles_file.slot || g_game != titles_file.game) {
        titles_file.game = g_game;
        titles_file.slot = slot;
        titles_file.path[0] = '\0';
        vv_sidecar_gate_bind(&titles_file.gate, 0x400 + g_game * 16 + slot);
    }
    if (titles_file.path[0] == '\0') {
        char stem[48];
        wsprintfA(stem, "Virtual Villagers %d Titles Earned", g_game);
        if (!cod_data_path(titles_file.path, "Titles Earned", stem, slot)) {
            return;
        }
    }
    result = vv_sidecar_load(&titles_file.gate, titles_file.path, titles_buffer, sizeof titles_buffer, &length,
                             titles_validate, NULL);
    if (result == VV_SIDECAR_LOAD_BLOCKED) {
        return;                           /* decided at a later save */
    }
    if (result != VV_SIDECAR_LOAD_VALID) {
        DWORD attributes = GetFileAttributesA(titles_file.path);
        if (attributes != INVALID_FILE_ATTRIBUTES) {
            return;                       /* there, and not this game's file: never overwritten */
        }
    }
    titles_count = result == VV_SIDECAR_LOAD_VALID ? *(const unsigned int *)(titles_buffer + 12) : 0u;
    /* Carried: a villager the file has, under who they are now. */
    for (i = 0; i < kept_count; ++i) {
        const unsigned char *now;
        if (kept[i] == NULL || kept_match[i] < 0) {
            continue;
        }
        now = records + (size_t)live[kept_match[i]] * r->stride;
        if (titles_has(titles_identity(kept[i], 1))) {
            dirty |= titles_add(titles_identity(now, 0));
        }
    }
    for (j = 0; j < live_count; ++j) {
        const unsigned char *now = records + (size_t)live[j] * r->stride;
        unsigned int id;
        int stock = 0, was_stock = 0, was = 1;
        if (!cod_esteemed(now, &stock)) {
            continue;
        }
        id = titles_identity(now, 0);
        if (titles_has(id)) {
            continue;
        }
        if (live_match[j] >= 0 && (unsigned int)live_match[j] < kept_count && kept[live_match[j]] != NULL) {
            memset(scratch, 0, r->stride);
            memcpy(scratch + r->snapshot_lo, kept[live_match[j]] + ROSTER_ENTRY_HEAD, span);
            was = cod_esteemed(scratch, &was_stock);
        }
        if (!was) {
            char lines[160];
            wsprintfA(lines, "  Title: (none) -> Esteemed Elder\n  Changed by: %s\n",
                      stock == 2 ? "the game (three skills at 88 or more; an Elder Totem made)"
                      : stock    ? "the game (three skills mastered)"
                                 : "Esteemed Elders in Every Game (three skills mastered)");
            COD_COUNT(logged);
            if (cod_log_ready() && record_at_save != NULL) {
                (void)record_at_save(g_game, VV_KIND_TITLE, now, lines);
            }
        }
        dirty |= titles_add(id);
    }
    if (dirty) {
        const void *parts[1];
        DWORD sizes[1];
        ((unsigned int *)titles_buffer)[0] = TITLES_MAGIC;
        ((unsigned int *)titles_buffer)[1] = TITLES_VERSION;
        ((unsigned int *)titles_buffer)[2] = (unsigned int)g_game;
        ((unsigned int *)titles_buffer)[3] = titles_count;
        parts[0] = titles_buffer;
        sizes[0] = TITLES_HEADER + titles_count * 4u;
        (void)vv_sidecar_publish(&titles_file.gate, titles_file.path, parts, sizes, 1);
    }
}

/* Start Over erased `slot`: forget its file's name (the reset deletes the file). */
static void titles_reset(int slot) {
    if (slot == titles_file.slot) {
        vv_sidecar_gate_bind(&titles_file.gate, -1);
        titles_file.slot = 0;
        titles_file.path[0] = '\0';
    }
}
