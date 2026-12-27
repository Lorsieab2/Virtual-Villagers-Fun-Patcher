/* VVFP Skin Tones -- each villager's skin tone, kept and handed down (the owner, 2026-11-06 and 2026-11-26:
   "implement the skin tone mod in all 5 games!! with inheritance and mixing"; "babies conceived from two
   parents inherit skin tones same as head rules").  All five games.

   THE DATA.  It keeps every villager's tone in the patcher's own per-save file, gives a tone to whoever
   has none, and answers the other companions.  Nothing is ever written into a villager record.

   THE DRAWS (all five games; "the draws" below).  Where the game is about to draw a villager's head or
   body from a sheet, a look at that villager's tone comes first, and the sheet drawn from is that tone's
   copy of it -- a picture file in the game's own Images folder, made from the player's own art.  Any
   sheet that is not there is the game's own.

   THE FILE.  "Virtual Villagers Fun Patcher\Save <S>\Data\Skin Tones\Skin Tones - Save <S>.dat", the Head
   Looks' store (native/vvfp_head_look/head_look_store.inc) with its own magic 'VST2' and a second byte per
   villager: the same following of each villager by identity through loads, packs, renames and sex changes,
   the same refusal to write over another village's file, the same atomic write.  The second byte is the
   villager's BIRTH TONE (the owner, 2026-11-26: a "reset to birth tone" option): the tone they were born
   with or first given, never changed by Change Appearance, which VvfpSkinToneReset puts back.  The first
   layout, 'VST1' (one byte per villager), is still read: its villagers' birth tones are the tones they
   had.  Start Over must delete the file (native/shared/save_reset.c lists the per-save folders).

   THE DEPARTED FILE (the owner, 2026-12-08: "to give everyone who ever existed in the village skin tones").
   The dead and the gone have no record, so the patcher's Skin Tones window keeps the tones the player gives
   them beside the store, in "Skin Tones - Save <S> - Departed.dat" (src/vv_skin_tones.py, THE DEPARTED):
   'VSD1', the game, the count, then 48 bytes a person -- the name as the game keeps it (32 bytes, NUL-padded),
   the age at death (-1 not known), the head, the body, the tone (1..COUNT, or 15 Default/Base Game), the birth
   tone (0 none), the sex.  This DLL only reads it, again when it changes, and reads none of a file of any
   other shape.  A person is found by name, head and body (st_departed_entry); with an age at death asked (a
   grave), the newest entry of that age, else the entries with no age; two who disagree give nothing.  It wins
   over the tone a Revive snapshot keeps: every grave, every departed parent's figure, and Revive bringing
   them back (VvfpSkinToneGive) take its tone; its Default/Base Game draws the game's own art.

   WHO GETS WHICH TONE (skin_tone_rules.h has the rule itself).  Whenever the village on screen is known,
   every held villager with no tone is given one, the oldest first, so parents come before their children:
     * a villager whose record names a parent (the later four games keep both parents' names): the tone
       rolled for the baby at the conception and kept on the mother (VvfpSkinToneConceived: the head rule
       on both parents' tones as they were then, so a father who died or left before the birth still
       counts, and the held baby and the newborn are the same tone).  With none kept (a pregnancy from
       before the patch, a conception nobody told this DLL of): the head rule now, on the mother's tone
       and that of the villager with the father's name.  A second or third baby of the same pregnancy
       (same parents, same age, given in the same pass) gets its tone by the delivery's twins outcome
       (skin_tone_twins.h): the first baby's, as its head does, unless the Settings window's
       Twins and triplets sliders say otherwise;
     * anyone else -- a founder, an arrival, a villager whose parents are nobody in the village: any tone,
       each as likely; or, with a preferred skin tone chosen in the patcher ("VVFP Skin Tones.txt" beside the
       companions, read at start), that tone for 4 in 5 of them and one of the others for the rest.
   A New Home's records name no parents, so there a newborn's tone is given by VvfpSkinToneBorn (called
   where the birth is logged) before this pass can see it; without that call a newborn there would be
   random like an arrival.
   Every roll is this DLL's own generator, never the game's rand(): the game's own sequence of births and
   events is not disturbed.  NOTHING DEPENDS ON SEX.

   NEW BELIEVERS' HEATHENS (the owner, 2026-11-28: "Yes everyone gets skin tones").  A Heathen is a record of
   the same villager table (faction byte +0x1CEC), so everything above is theirs too, with no test of the
   faction anywhere: a camp Heathen, an arrival or a replacement is a randomly made villager (the preferred
   tone's rule); a baby of a Heathen couple ("VVFP Heathen Aging.dll"'s conceptions and births, logged by
   Parentage Export, which calls VvfpSkinToneConceived / VvfpSkinToneBorn as for any other) inherits by the
   head rule; a Heathen who converts, or a believer who turns Heathen, is the same person (the identity holds
   no faction) and keeps their tone.  The game draws a Heathen's body and head from the same fetches as a
   believer's, then the mask over the head from its own sheet (vv5_heathenheads.png, fetched at 0x472945,
   never a site here): the mask and its face paint are never toned, only the bare skin around them.

   CHOSEN.  Change Appearance keeps a tone with VvfpSkinToneSet / SetMany; each change is an "Appearance
   changed" record with "Old skin tone" and "New skin tone" lines (native/shared/look_change_log.h). */
#include <windows.h>
#include <string.h>
#include "../shared/sidecar_io.h"
#include "../shared/save_folder.h"
#include "../shared/per_save_data.h"
#include "../shared/mask_follow.h"
#include "../shared/foreign_sidecar.h"
#include "../shared/game_save_slot.h"
#include "../shared/install_sites.h"
#include "../shared/vv3_villager_table.h"
#include "../shared/vv4_villager_table.h"
#include "../shared/vv5_villager_table.h"
#include "../shared/multiplier_choice.h"
#include "../shared/vv1_grey_hair.h"
#include "../shared/heathen_mausoleum.h"
#ifndef VVFP_SKIN_TONE_HARNESS
#include "../shared/revive_snapshot.h"
#endif
#include "skin_tone_rules.h"
#include "skin_tone_twins.h"

#define HL_MAX 256

/* The record fields a tone is kept by and handed down by: the same offsets as the Head Look's LAYOUT
   (native/vvfp_head_look/vvfp_head_look.c). */
typedef struct {
    unsigned int stride;
    unsigned int present;
    unsigned int name, name_bytes;
    unsigned int sex;
    unsigned int father, mother;    /* the parents' names, 0x19 bytes each (0: none in this game) */
    unsigned int family;            /* A New Home's family number (0: none) */
    unsigned int age;
    unsigned int carrying;          /* not 0 while pregnant or nursing: the baby is held (A New Home +0x358, The Lost
                                       Children +0x540, The Secret City +0xE8C: the fields each game's own reset
                                       reads to give a villager the baby, carried item 3) */
} st_layout;

static const st_layout LAYOUT[6] = {
    { 0 },
    { 0x3D8u,  0x28u,   0x370u,  0x1Cu, 0x350u,  0u,      0u,      0x36Cu, 0x348u,  0x358u },
    { 0xE48Cu, 0x30u,   0x564u,  0x18u, 0x538u,  0x57Du,  0x596u,  0u,     0x530u,  0x540u },
    { 0x1F8Cu, 0xF10u,  0xDD4u,  0x19u, 0xDC8u,  0xDF8u,  0xE11u,  0u,     0xDC4u,  0xE8Cu },
    { 0x2E3Cu, 0x1CC4u, 0x1B9Cu, 0x19u, 0x1B90u, 0x1BC0u, 0x1BD9u, 0u,     0x1B8Cu, 0x1C4Cu },
    { 0x2F44u, 0x1CD4u, 0x1B9Cu, 0x19u, 0x1B90u, 0x1BC0u, 0x1BD9u, 0u,     0x1B8Cu, 0x1C4Cu },
};
#define ST_PARENT_BYTES 0x19u

static int g_game;
static unsigned int g_records;
static int g_count;
static int g_table_read;

#ifdef VVFP_SKIN_TONE_HARNESS
/* The harness gives the store a village of its own (skin_tone_harness.c). */
static unsigned char *g_harness_records;
static int g_harness_count, g_harness_slot;
static void hl_locate(void) {
}
static int hl_slots(void) {
    return g_harness_count < HL_MAX ? g_harness_count : HL_MAX;
}
static const unsigned char *hl_record(int i) {
    if (g_harness_records == NULL || i < 0 || i >= g_harness_count) {
        return NULL;
    }
    return g_harness_records + (size_t)i * LAYOUT[g_game].stride;
}
static int hl_slot_now(void) {
    return g_harness_slot;
}
#else
static void hl_locate(void) {
    const unsigned char *image = (const unsigned char *)(UINT_PTR)0x400000u;
    unsigned int rva = 0, slots = 0;
    if (g_table_read) {
        return;
    }
    switch (g_game) {
    case 1:
        g_records = *(const unsigned int *)(UINT_PTR)0x48B614u;
        g_count = 256;
        return;
    case 2:
        g_records = *(const unsigned int *)(UINT_PTR)0x499F24u;
        g_count = 256;
        return;
    case 3:
        vv3_villager_table(image, &rva, &slots);
        g_records = 0x400000u + rva + 0x14u;
        break;
    case 4:
        vv4_villager_table(image, &rva, &slots);
        g_records = 0x400000u + rva + 0x44u;
        break;
    case 5:
        vv5_villager_table(image, &rva, &slots);
        g_records = 0x400000u + rva + 0x48u;
        break;
    default:
        g_records = 0;
        g_count = 0;
        return;
    }
    g_count = (int)slots;
    g_table_read = 1;
}

static int hl_slots(void) {
    hl_locate();
    return g_count < HL_MAX ? g_count : HL_MAX;
}

static const unsigned char *hl_record(int i) {
    hl_locate();
    if (g_records == 0 || i < 0 || i >= g_count) {
        return NULL;
    }
    return (const unsigned char *)(UINT_PTR)(g_records + (unsigned int)i * LAYOUT[g_game].stride);
}

static int hl_slot_now(void) {
    return vv_game_save_slot(g_game);
}
#endif

static int hl_game(void) {
    return g_game;
}

static int hl_present(const unsigned char *r) {
    const unsigned char held = r[LAYOUT[g_game].present];
    return g_game == 1 ? held == 1 : held != 0;
}

static unsigned int hl_text(unsigned int h, const unsigned char *text, unsigned int capacity) {
    unsigned int k;
    for (k = 0; k < capacity && text[k]; ++k) {
        h = (h ^ text[k]) * 16777619u;
    }
    return h;
}

static unsigned int hl_mix_dword(unsigned int h, const unsigned char *at) {
    int k;
    for (k = 0; k < 4; ++k) {
        h = (h ^ at[k]) * 16777619u;
    }
    return h;
}

static unsigned int hl_stable(const unsigned char *r) {
    const st_layout *l = &LAYOUT[g_game];
    unsigned int h = hl_mix_dword(2166136261u, r + l->sex);
    if (l->family != 0) {
        h = hl_mix_dword(h, r + l->family);
    } else {
        h = hl_text(h, r + l->father, ST_PARENT_BYTES);
        h = (h ^ 0xFEu) * 16777619u;
        h = hl_text(h, r + l->mother, ST_PARENT_BYTES);
        h = (h ^ 0xFDu) * 16777619u;
    }
    return h ? h : 1u;
}

static unsigned int hl_identity(const unsigned char *r) {
    const st_layout *l = &LAYOUT[g_game];
    unsigned int h = hl_text(2166136261u, r + l->name, l->name_bytes);
    h = (h ^ 0xFFu) * 16777619u;
    h = (h ^ hl_stable(r)) * 16777619u;
    return h ? h : 1u;
}

#define HL_MAGIC 0x32545356u            /* 'VST2' */
#define HL_SECOND                       /* g_second: each villager's birth tone, 0 none, 1..COUNT */
#define HL_MAGIC_ONE_BYTE 0x31545356u   /* 'VST1': a tone and no birth tone; still read */
#define HL_SECOND_OF(v) (vvfp_skin_tone_is((int)((v) & 0x0Fu)) ? ((v) & 0x0Fu) : 0u)
#define HL_MAGIC_V1 0u
#define HL_READS_V1 0
#define HL_LOOK_MAX 255                 /* both four-bit halves of the kept byte */
#define HL_KIND "Skin Tones"
#define HL_FILE_NAME "Skin Tones - Save 0.dat"
#define HL_FILE_SLOT_AT (sizeof "Skin Tones - Save " - 1)
#include "../vvfp_head_look/head_look_store.inc"
#include "../shared/look_change_log.h"

#define ST_TONE(v) ((int)((v) & 0x0Fu))
#define ST_BABY(v) ((int)(((v) >> 4) & 0x0Fu))     /* a carrying mother's baby's tone */

/* ---- this DLL's own rolls ------------------------------------------------------------------------- */

static unsigned int g_seed;

static unsigned int st_roll(void) {
    if (g_seed == 0) {
        LARGE_INTEGER now;
        QueryPerformanceCounter(&now);
        g_seed = (unsigned int)now.LowPart ^ GetTickCount() ^ 0x9E3779B9u;
        if (g_seed == 0) {
            g_seed = 0x2545F491u;
        }
    }
    g_seed ^= g_seed << 13;
    g_seed ^= g_seed >> 17;
    g_seed ^= g_seed << 5;
    return g_seed >> 8;
}

static int g_preferred;      /* the preferred skin tone: 0 none, a tone (VVFP_SKIN_TONE_CHOICE_FILE) */
static unsigned int g_random_percent;   /* Random Inheritance's chance, 0..100 (VVFP_SKIN_TONE_RANDOM_FILE) */

/* A randomly made villager's tone (never a baby's). */
static int st_random_tone(void) {
    unsigned int r100 = st_roll() % 100u;
    return vvfp_skin_tone_random(g_game, g_preferred, r100, st_roll());
}

/* A newborn's tone from its parents' tones (0: not known), with Random Inheritance's chance. */
static int st_newborn(int father, int mother) {
    unsigned int rr = st_roll() % 100u, r100 = st_roll() % 100u, r3 = st_roll() % 3u;
    return vvfp_skin_tone_newborn(g_game, father, mother, g_random_percent, rr, r100, r3, st_roll());
}

/* ---- twins and triplets (skin_tone_twins.h) ---------------------------------------------

   Each multiple birth rolls one outcome for all its extra babies (st_twins_roll), with the three weights the
   patcher wrote (VVFP_SKIN_TONE_TWINS_FILE, read at start; 100 0 0 without it).  The births told at once
   (VvfpSkinToneBorn) roll it with the first baby and keep it for the second and third; the babies this DLL finds
   for itself (st_give) roll it when the second baby of a delivery is found.  Each baby of a multiple birth, the
   first included, is noted with the outcome (st_twin_note) for the Birth record's line (VvfpSkinToneTwins). */
static unsigned int g_twins[3] = { VVFP_SKIN_TONE_TWINS_MAX, 0u, 0u };     /* same, inherit, random */

static int st_twins_roll(void) {
    return vvfp_skin_tone_twins_outcome(g_twins[0], g_twins[1], g_twins[2], st_roll());
}

/* An extra baby's tone by the birth's `outcome`; `first` the first baby's tone, `father` and `mother` the
   parents' tones (0: not known). */
static int st_extra_baby(int outcome, int first, int father, int mother) {
    unsigned int rr = st_roll() % 100u, r100 = st_roll() % 100u, r3 = st_roll() % 3u;
    return vvfp_skin_tone_extra_baby(g_game, outcome, first, father, mother, g_random_percent, rr, r100, r3,
                                     st_roll());
}

/* The babies of the latest multiple births and the outcome each was given by (ST_TWIN_FIRST: the first baby,
   whose own tone the outcome did not touch), by identity; the oldest note is the one written over. */
#define ST_TWIN_NOTES 16
#define ST_TWIN_FIRST 0x10
static unsigned int g_twin_id[ST_TWIN_NOTES];
static unsigned char g_twin_outcome[ST_TWIN_NOTES];
static int g_twin_next;

static void st_twin_note(const unsigned char *record, int outcome) {
    unsigned int id;
    int k;
    if (record == NULL) {
        return;
    }
    id = hl_identity(record);
    for (k = 0; k < ST_TWIN_NOTES; ++k) {
        if (g_twin_id[k] == id) {
            g_twin_outcome[k] = (unsigned char)outcome;
            return;
        }
    }
    g_twin_id[g_twin_next] = id;
    g_twin_outcome[g_twin_next] = (unsigned char)outcome;
    g_twin_next = (g_twin_next + 1) % ST_TWIN_NOTES;
}

static int st_twin_noted(const unsigned char *record) {
    unsigned int id;
    int k;
    if (record == NULL) {
        return 0;
    }
    id = hl_identity(record);
    for (k = 0; k < ST_TWIN_NOTES; ++k) {
        if (g_twin_id[k] == id) {
            return g_twin_outcome[k];
        }
    }
    return 0;
}

/* Each pregnancy's second and third babies' tones, kept by carrier (the babies file, below st_tone_ok). */
typedef struct {
    unsigned int id;                    /* the carrier's identity */
    unsigned char first;                /* the first baby's tone this entry was rolled for */
    unsigned char extra[2];             /* the second and third babies' tones: 1..COUNT, or 15 */
    unsigned char outcome;              /* the delivery's twins outcome (skin_tone_twins.h) */
} st_litter;

static const st_litter *st_litter_of(unsigned int id);
static void st_litter_drop(unsigned int id);

/* ---- who gets which tone -------------------------------------------------------------------------- */

static int st_drawn_tone(unsigned char value) {
    int tone = ST_TONE(value);
    return tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT ? tone : 0;
}

/* The tone kept in `value` as a parent hands it on: 1..COUNT or 15 (Default/Base Game), or 0 for none. */
static int st_known_tone(unsigned char value) {
    int tone = ST_TONE(value);
    return vvfp_skin_tone_is(tone) ? tone : 0;
}

static int st_names_parent(const unsigned char *r, unsigned int at) {
    return at != 0 && r[at] != 0;
}

/* The record of the held villager called `name` (a parent's name field), or -1.  A name two villagers
   share is never guessed at. */
static int st_find_named(const unsigned char *name) {
    const st_layout *l = &LAYOUT[g_game];
    int i, found = -1, slots = hl_slots();
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        if (r != NULL && hl_present(r) && g_roster[i] != 0
            && lstrcmpA((const char *)(r + l->name), (const char *)name) == 0) {
            if (found >= 0) {
                return -1;
            }
            found = i;
        }
    }
    return found;
}

static int st_same_parents(const unsigned char *a, const unsigned char *b) {
    const st_layout *l = &LAYOUT[g_game];
    return lstrcmpA((const char *)(a + l->father), (const char *)(b + l->father)) == 0
           && lstrcmpA((const char *)(a + l->mother), (const char *)(b + l->mother)) == 0
           && *(const int *)(a + l->age) == *(const int *)(b + l->age);
}

static DWORD g_give_tick;
static int g_give_tried;

/* Every held villager with no tone gets one (the rules at the top).  1 when the table is the village's
   (whether or not anyone was given a tone).  Throttled like the store's own look at the village. */
static int st_give(void) {
    static unsigned char was[HL_MAX], was_second[HL_MAX];
    static unsigned int was_id[HL_MAX];
    static int order[HL_MAX], given[HL_MAX], spent[HL_MAX];
    static unsigned char twins[HL_MAX];     /* per given baby: its delivery's twins outcome once rolled, else 0 */
    static st_litter kept[HL_MAX];          /* ...and the babies file's entry for that delivery (kept[j].id 0: none) */
    static unsigned char extras[HL_MAX];    /* ...and how many of its extra babies were given */
    const st_layout *l = &LAYOUT[g_game];
    DWORD now = GetTickCount();
    int i, j, n = 0, ngiven = 0, nspent = 0, slots;
    if (!hl_sync()) {
        return 0;
    }
    if (g_give_tried && (DWORD)(now - g_give_tick) < HL_SYNC_MS) {
        return 1;
    }
    g_give_tick = now;
    g_give_tried = 1;
    slots = hl_slots();
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        if (r != NULL && hl_present(r) && g_roster[i] != 0 && ST_TONE(g_look[i]) == 0) {
            order[n++] = i;
        }
    }
    if (n == 0) {
        return 1;
    }
    for (i = 1; i < n; ++i) {                   /* the oldest first: parents before their children */
        int at = order[i];
        int age = *(const int *)(hl_record(at) + l->age);
        for (j = i; j > 0 && *(const int *)(hl_record(order[j - 1]) + l->age) < age; --j) {
            order[j] = order[j - 1];
        }
        order[j] = at;
    }
    memcpy(was, g_look, sizeof was);
    memcpy(was_id, g_look_id, sizeof was_id);
    memcpy(was_second, g_second, sizeof was_second);
    for (i = 0; i < n; ++i) {
        const unsigned char *r = hl_record(order[i]);
        int tone = 0;
        if (st_names_parent(r, l->father) || st_names_parent(r, l->mother)) {
            int mother = st_names_parent(r, l->mother) ? st_find_named(r + l->mother) : -1;
            int father = st_names_parent(r, l->father) ? st_find_named(r + l->father) : -1;
            int mother_tone = mother >= 0 ? st_known_tone(g_look[mother]) : 0;
            int father_tone = father >= 0 ? st_known_tone(g_look[father]) : 0;
            int promised = mother >= 0 ? ST_BABY(g_look[mother]) : 0;
            /* A twin or triplet: a baby given earlier in this pass with the same parents and age is the first of
               the delivery (the earliest such).  Its mother's entry in the babies file, rolled for that first baby,
               gives this one the tone it was held with and the delivery's outcome; with none, the delivery's one
               twins outcome -- rolled when its second baby is found -- gives this one its tone. */
            for (j = 0; j < ngiven && tone == 0; ++j) {
                if (st_same_parents(r, hl_record(given[j]))) {
                    if (twins[j] == 0) {
                        const st_litter *e = mother >= 0 ? st_litter_of(g_roster[mother]) : NULL;
                        kept[j].id = 0;
                        if (e != NULL && e->first == ST_TONE(g_look[given[j]])) {
                            kept[j] = *e;
                        }
                        twins[j] = kept[j].id != 0 ? kept[j].outcome : (unsigned char)st_twins_roll();
                        st_twin_note(hl_record(given[j]), twins[j] | ST_TWIN_FIRST);
                    }
                    if (kept[j].id != 0 && extras[j] < 2) {
                        tone = kept[j].extra[extras[j]++];
                    } else {
                        tone = st_extra_baby(twins[j], ST_TONE(g_look[given[j]]), father_tone, mother_tone);
                    }
                    st_twin_note(r, twins[j]);
                }
            }
            /* The tone rolled at the conception.  (Everyone already in the village has a tone before any
               conception is told, so a villager with none who names a carrying mother is her newborn --
               also when the birth happened in a catch-up and the baby is no longer age 0.)  The promise
               is then spent: cleared below, after any twin has copied the first. */
            if (tone == 0 && vvfp_skin_tone_is(promised)) {
                tone = promised;
                spent[nspent++] = mother;
            }
            if (tone == 0 && (mother_tone != 0 || father_tone != 0)) {
                tone = st_newborn(father_tone, mother_tone);
            }
        }
        if (tone == 0) {
            tone = st_random_tone();
        }
        g_look[order[i]] = (unsigned char)((g_look[order[i]] & 0xF0u) | (unsigned int)tone);
        g_look_id[order[i]] = g_roster[order[i]];
        g_second[order[i]] = (unsigned char)tone;           /* the tone they were born with or first given */
        twins[ngiven] = 0;
        kept[ngiven].id = 0;
        extras[ngiven] = 0;
        given[ngiven++] = order[i];
    }
    for (i = 0; i < nspent; ++i) {
        g_look[spent[i]] &= 0x0Fu;
    }
    if (!hl_publish()) {
        memcpy(g_look, was, sizeof was);        /* memory never says what the file does not */
        memcpy(g_look_id, was_id, sizeof was_id);
        memcpy(g_second, was_second, sizeof was_second);
        return 1;
    }
    for (i = 0; i < nspent; ++i) {
        st_litter_drop(g_roster[spent[i]]);     /* the pregnancy is over: its babies are born */
    }
    return 1;
}

/* THE FIRST DRAW IS TONED (the owner, 2026-12-11: "loading skin tones on villagers should be instant in all
   cases").  The store looks at the village at most every HL_SYNC_MS, and st_give at most every HL_SYNC_MS
   after that, so a villager the last look did not see -- the next founder candidate (Select, Reject: the same
   record with a new name), a newborn, an arrival, a villager just renamed -- was drawn with the game's own art
   for up to half a second before their tone showed.  A held record whose villager the store does not know yet,
   or knows with no tone, is looked at NOW, before it is drawn: once per villager per record (g_asked), so a
   record that cannot be known (no slot yet, a file that is blocked) never costs a look every frame. */
static unsigned int g_asked[HL_MAX];    /* by record: the villager a look was made at once for */

/* The kept byte of the villager in `record`, after everyone has a tone; 0 when the village is not known. */
static unsigned char st_value(const unsigned char *record) {
    unsigned int id;
    int i;
    if (record == NULL) {
        return 0;
    }
    i = hl_index(record);
    id = i >= 0 ? hl_identity(record) : 0u;
    if (i >= 0 && hl_present(record)) {
        if (g_have_roster && g_roster[i] == id && ST_TONE(g_look[i]) != 0) {
            g_asked[i] = 0;
        } else if (g_asked[i] != id) {
            g_asked[i] = id;
            g_sync_tick = GetTickCount() - HL_SYNC_MS;      /* look at the village now, not a moment from now */
            g_give_tried = 0;
        }
    }
    if (!st_give() || i < 0 || g_roster[i] == 0 || g_roster[i] != id) {
        return 0;
    }
    return g_look[i];
}

static const char *const ST_NAMES[VVFP_SKIN_TONE_COUNT] = VVFP_SKIN_TONE_NAMES;

/* A tone as the windows and the logs write it: "Copper", or "Default/Base Game" for the game's own art.  `out`
   holds at least 40 characters. */
static void st_name(char *out, int tone) {
    lstrcpyA(out, tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT ? ST_NAMES[tone - 1] : VVFP_SKIN_TONE_GAMES_OWN_NAME);
}

static void st_log_change(const unsigned char *record, int was, int tone) {
    char a[40], b[40];
    if (record == NULL || st_drawn_tone((unsigned char)was) == st_drawn_tone((unsigned char)tone)) {
        return;
    }
    st_name(a, st_drawn_tone((unsigned char)was));
    st_name(b, st_drawn_tone((unsigned char)tone));
    (void)vv_look_log(g_game, record, VVFP_SKIN_TONE_WORD, a, b);
}

static int st_tone_ok(int tone) {
    return (tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT) || tone == VVFP_SKIN_TONE_GAMES_OWN;
}

/* ---- each held baby's own tone (the babies file) ----------------------------------------------------

   EVERY BABY HAS ITS OWN TONE FROM THE START (the owner, 2026-12-08: "everyone gets whatever skin tone they're
   set to", and the Twins and triplets sliders).  The first baby's tone is the one kept on the carrier (ST_BABY);
   the second and third babies' are rolled with it -- at the conception (VvfpSkinToneConceived), or the first time
   the held babies are seen when no conception was told (st_held_baby) -- by the delivery's one twins outcome
   (st_twins_roll) and the rule a birth used before (st_extra_baby).  Each held baby is drawn in its own tone, and
   each newborn is given exactly it (st_give, VvfpSkinToneBorn), so nobody changes colour when born.

   THE FILE: "Skin Tones Babies - Save <S>.dat" beside the store (the same folder, so Start Over's wipe of the save
   takes it too), written atomically (sidecar_io.h) and only by this DLL: 'VSB1', the game, the count, then 8 bytes
   a carrier -- the carrier's identity (hl_identity), the first baby's tone the entry was rolled for, the second and
   third babies' tones (1..COUNT, or 15 Default/Base Game), the twins outcome.  An entry whose first tone is not the
   carrier's kept one is another pregnancy's and is rolled again.  No file (a village from before): each carrier is
   given an entry the first time its babies are seen.  Nothing is ever written into the game's save. */
#define ST_BABIES_MAGIC 0x31425356u     /* 'VSB1' */
#define ST_BABIES_MAX 256
#define ST_BABIES_HEADER 12u

static st_litter g_litters[ST_BABIES_MAX];
static int g_litter_count, g_litter_slot = -1;
static vv_sidecar_gate g_litter_gate;
static unsigned char g_litter_file[ST_BABIES_HEADER + ST_BABIES_MAX * sizeof(st_litter)];

static int st_babies_path(int slot, char *out) {
    char name[] = "Skin Tones Babies - Save 0.dat";
    if (slot < 1 || slot > 9) {
        return 0;
    }
    name[sizeof "Skin Tones Babies - Save " - 1] = (char)('0' + slot);
    return vv_ps_data_file_a(out, HL_KIND, name, VV_PS_RESERVE);
}

static int st_babies_valid(const unsigned char *data, DWORD len, void *ctx) {
    unsigned int header[3], i;
    (void)ctx;
    if (len < ST_BABIES_HEADER) {
        return 0;
    }
    memcpy(header, data, sizeof header);
    if (header[0] != ST_BABIES_MAGIC || header[1] != (unsigned int)g_game || header[2] > ST_BABIES_MAX
        || len != ST_BABIES_HEADER + header[2] * sizeof(st_litter)) {
        return 0;
    }
    for (i = 0; i < header[2]; ++i) {
        const unsigned char *e = data + ST_BABIES_HEADER + i * sizeof(st_litter);
        if (!st_tone_ok(e[4]) || !st_tone_ok(e[5]) || !st_tone_ok(e[6])
            || e[7] < VVFP_SKIN_TONE_TWINS_SAME || e[7] > VVFP_SKIN_TONE_TWINS_RANDOM) {
            return 0;
        }
    }
    return 1;
}

/* Carriers renamed or whose sex changed (villager_rekey.h's pairs for the slot) keep their entries.  1 when any
   entry's carrier was read under a new identity. */
static int st_litters_rekey(void) {
    unsigned int ids[ST_BABIES_MAX];
    int i, changed;
    for (i = 0; i < g_litter_count; ++i) {
        ids[i] = g_litters[i].id;
    }
    changed = vv_rekey_apply(g_litter_slot, ids, g_litter_count);
    for (i = 0; i < g_litter_count; ++i) {
        g_litters[i].id = ids[i];
    }
    return changed > 0;
}

static int st_babies_publish(void);

/* The slot's babies file, read once for each slot.  1 when it may be written. */
static int st_babies_sync(void) {
    char path[MAX_PATH];
    DWORD got = 0;
    int slot = hl_slot_now(), status;
    if (slot == g_litter_slot && vv_sidecar_gate_ready(&g_litter_gate, slot)) {
        return 1;
    }
    if (slot != g_litter_slot) {
        g_litter_slot = slot;
        g_litter_count = 0;
        vv_sidecar_gate_bind(&g_litter_gate, slot);
    }
    if (vv_sidecar_gate_throttled(&g_litter_gate) || !st_babies_path(slot, path)) {
        return 0;
    }
    status = vv_sidecar_load(&g_litter_gate, path, g_litter_file, sizeof g_litter_file, &got, st_babies_valid, NULL);
    if (status == VV_SIDECAR_LOAD_BLOCKED) {
        return 0;
    }
    g_litter_count = 0;
    if (status == VV_SIDECAR_LOAD_VALID) {
        memcpy(&g_litter_count, g_litter_file + 8, 4);
        memcpy(g_litters, g_litter_file + ST_BABIES_HEADER, (size_t)g_litter_count * sizeof(st_litter));
        if (st_litters_rekey()) {
            (void)st_babies_publish();
        }
    }
    return 1;
}

/* After a rename or a change of sex was told for `slot`: a babies table held for it follows its carriers. */
static void st_babies_follow(int slot) {
    if (slot == g_litter_slot && vv_sidecar_gate_ready(&g_litter_gate, slot) && st_litters_rekey()) {
        (void)st_babies_publish();
    }
}

static int st_babies_publish(void) {
    char path[MAX_PATH];
    unsigned int header[3];
    const void *parts[2];
    DWORD sizes[2];
    if (!vv_sidecar_gate_ready(&g_litter_gate, g_litter_slot) || !st_babies_path(g_litter_slot, path)) {
        return 0;
    }
    header[0] = ST_BABIES_MAGIC;
    header[1] = (unsigned int)g_game;
    header[2] = (unsigned int)g_litter_count;
    parts[0] = header;    sizes[0] = sizeof header;
    parts[1] = g_litters; sizes[1] = (DWORD)g_litter_count * sizeof(st_litter);
    return vv_sidecar_publish(&g_litter_gate, path, parts, sizes, 2);
}

/* The entry kept for the carrier `id`, or NULL. */
static const st_litter *st_litter_of(unsigned int id) {
    int i;
    (void)st_babies_sync();
    for (i = 0; i < g_litter_count && id != 0; ++i) {
        if (g_litters[i].id == id) {
            return &g_litters[i];
        }
    }
    return NULL;
}

static void st_litter_remove(int at) {
    memmove(&g_litters[at], &g_litters[at + 1], (size_t)(g_litter_count - at - 1) * sizeof(st_litter));
    --g_litter_count;
}

/* Keep (and write) the carrier `id`'s entry.  A full table first lets go of carriers nobody in the village is,
   then of the oldest entry. */
static void st_litter_put(unsigned int id, int first, int outcome, int second, int third) {
    st_litter *e = (st_litter *)st_litter_of(id);
    int i, j;
    if (e == NULL) {
        for (i = g_litter_count - 1; i >= 0 && g_litter_count == ST_BABIES_MAX; --i) {
            for (j = 0; j < HL_MAX && g_roster[j] != g_litters[i].id; ++j) {
            }
            if (j == HL_MAX) {
                st_litter_remove(i);
            }
        }
        if (g_litter_count == ST_BABIES_MAX) {
            st_litter_remove(0);
        }
        e = &g_litters[g_litter_count++];
    }
    e->id = id;
    e->first = (unsigned char)first;
    e->outcome = (unsigned char)outcome;
    e->extra[0] = (unsigned char)second;
    e->extra[1] = (unsigned char)third;
    (void)st_babies_publish();
}

/* The pregnancy of `id` is over: its entry goes. */
static void st_litter_drop(unsigned int id) {
    int i;
    (void)st_babies_sync();
    for (i = 0; i < g_litter_count; ++i) {
        if (g_litters[i].id == id) {
            st_litter_remove(i);
            (void)st_babies_publish();
            return;
        }
    }
}

/* Roll the second and third babies of the pregnancy whose first baby's tone is `first` (1..COUNT or 15), the
   parents' tones `father` and `mother` (0: not known), and keep them for `carrier`. */
static void st_litter_roll(const unsigned char *carrier, int first, int father, int mother) {
    int outcome = st_twins_roll();
    int second = st_extra_baby(outcome, first, father, mother);
    int third = st_extra_baby(outcome, first, father, mother);
    st_litter_put(hl_identity(carrier), first, outcome, second, third);
}

/* THE HELD BABY'S TONE: the tone of the baby the villager in `carrier` holds -- the one rolled at the
   conception and kept on the carrier (VvfpSkinToneConceived).  With none kept while the carrier is pregnant
   or nursing (a pregnancy from before the patch, a conception nobody told this DLL of) it is chosen the
   first time the baby is seen: the head rule on the carrier's tone (the other parent not known counts as
   the carrier), or, when the carrier has no tone of their own (the game's own chosen), a randomly made
   villager's tone.  It is kept like a conception's, so the newborn is given exactly it (st_give) and a
   twin or triplet held with it is the same.  The carrier may be of either sex.  1..COUNT, or 0: the game's
   own art.  A keep that cannot be written is not tried again for a while (the draw asks every frame). */
static int st_held(const unsigned char *carrier) {
    static DWORD failed_at[HL_MAX];
    static unsigned char failed[HL_MAX];
    const st_layout *l = &LAYOUT[g_game];
    unsigned char value;
    int i, tone, own;
    if (carrier == NULL) {
        return 0;
    }
    value = st_value(carrier);                  /* everyone has a tone first */
    i = hl_index(carrier);
    if (i < 0 || g_roster[i] == 0 || g_roster[i] != hl_identity(carrier)) {
        return 0;
    }
    tone = ST_BABY(value);
    if (vvfp_skin_tone_is(tone)) {
        return tone == VVFP_SKIN_TONE_GAMES_OWN ? 0 : tone;     /* Default/Base Game: drawn with the game's art */
    }
    if (l->carrying == 0 || *(const int *)(carrier + l->carrying) == 0) {
        return 0;
    }
    if (failed[i] && (DWORD)(GetTickCount() - failed_at[i]) < HL_SYNC_MS) {
        return 0;
    }
    own = st_known_tone(value);
    tone = own != 0 ? st_newborn(0, own) : st_random_tone();
    if (!hl_set(carrier, (int)((value & 0x0Fu) | ((unsigned int)tone << 4)))) {
        failed[i] = 1;
        failed_at[i] = GetTickCount();
        return 0;
    }
    failed[i] = 0;
    return tone == VVFP_SKIN_TONE_GAMES_OWN ? 0 : tone;
}

/* The tone held baby `k` (0 the first, 1 the second, 2 the third) of `carrier` is drawn with: 1..COUNT, or 0 for
   the game's own art.  The second and third babies' are the babies file's; with no entry for this pregnancy they
   are rolled now, as the first baby's is when it is first seen (st_held): the head rule on the carrier's tone. */
static int st_held_baby(const unsigned char *carrier, int k) {
    const st_litter *e;
    unsigned char value;
    int first = st_held(carrier), promised, tone;
    if (k <= 0 || k > 2 || carrier == NULL) {
        return first;
    }
    value = st_value(carrier);
    promised = ST_BABY(value);
    if (!vvfp_skin_tone_is(promised)) {
        return first;                           /* no baby kept (nobody holds one, or the keep failed) */
    }
    e = st_litter_of(hl_identity(carrier));
    if (e == NULL || e->first != promised) {
        st_litter_roll(carrier, promised, 0, st_known_tone(value));
        e = st_litter_of(hl_identity(carrier));
        if (e == NULL) {
            return first;
        }
    }
    tone = e->extra[k - 1];
    return tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT ? tone : 0;
}

/* ---- the departed file (see THE DEPARTED FILE at the top) ------------------------------------------- */

#define ST_DEPARTED_MAGIC 0x31445356u   /* 'VSD1' */
#define ST_DEPARTED_HEADER 12u          /* magic, game, count */
#define ST_DEPARTED_ENTRY 48u
#define ST_DEPARTED_NAME 32
#define ST_DEPARTED_MAX 4096u
#define ST_DEPARTED_MS 2000u            /* how often the file is looked at */

/* One entry, as the file keeps it (src/vv_skin_tones.py pack_departed). */
typedef struct {
    char name[ST_DEPARTED_NAME];        /* the game's own text, NUL-padded */
    int age;                            /* at death, in game units; -1 not known */
    int head, body;
    unsigned char tone;                 /* 1..COUNT, or 15 the game's own */
    unsigned char birth;                /* 0 none, 1..COUNT */
    unsigned char sex, zero;
} st_departed;

static unsigned char *g_departed;       /* the file as read: the header, then the entries */
static int g_departed_count, g_departed_slot = -1, g_departed_tried;
static DWORD g_departed_tick, g_departed_size;
static FILETIME g_departed_written;

/* The slot's departed file again when the slot, its size or its write time changed (read only: nothing here is
   ever written).  Any other shape than the patcher's -- another magic, another game, a count that is not the
   size, a name with no NUL -- and nobody is in it. */
static void st_departed_load(void) {
    const DWORD most = ST_DEPARTED_HEADER + ST_DEPARTED_MAX * ST_DEPARTED_ENTRY;
    wchar_t path[MAX_PATH], name[128], digit[2];
    WIN32_FILE_ATTRIBUTE_DATA at;
    DWORD now = GetTickCount(), read = 0, i;
    HANDLE file;
    int slot;
    if (g_departed_tried && (DWORD)(now - g_departed_tick) < ST_DEPARTED_MS) {
        return;
    }
    g_departed_tried = 1;
    g_departed_tick = now;
    slot = hl_slot_now();
    memset(&at, 0, sizeof at);
    /* "<save folder>\Virtual Villagers Fun Patcher\Save <S>\Data\Skin Tones\Skin Tones - Save <S> - Departed.dat",
       S one digit: the save's own folder only (the patcher writes it nowhere else; no folder is made here). */
    digit[0] = (wchar_t)(L'0' + (slot >= 1 && slot <= 9 ? slot : 0));
    digit[1] = L'\0';
    lstrcpyW(name, L"\\" VV_SAVES_DIR L"\\Save ");
    lstrcatW(name, digit);
    lstrcatW(name, L"\\Data\\" L"" HL_KIND L"\\" L"" HL_KIND L" - Save ");
    lstrcatW(name, digit);
    lstrcatW(name, L" - Departed.dat");
    path[0] = L'\0';
    if (slot < 1 || slot > 9 || !vv_save_folder_w(path, lstrlenW(name) + 1)) {
        path[0] = L'\0';
    } else {
        lstrcatW(path, name);
    }
    if (path[0] == L'\0' || !GetFileAttributesExW(path, GetFileExInfoStandard, &at)) {
        memset(&at, 0, sizeof at);
        path[0] = L'\0';
    }
    if (slot == g_departed_slot && at.nFileSizeLow == g_departed_size
        && at.ftLastWriteTime.dwLowDateTime == g_departed_written.dwLowDateTime
        && at.ftLastWriteTime.dwHighDateTime == g_departed_written.dwHighDateTime) {
        return;
    }
    g_departed_slot = slot;
    g_departed_size = at.nFileSizeLow;
    g_departed_written = at.ftLastWriteTime;
    g_departed_count = 0;
    if (path[0] == L'\0' || at.nFileSizeHigh != 0 || at.nFileSizeLow < ST_DEPARTED_HEADER || at.nFileSizeLow > most
        || (at.nFileSizeLow - ST_DEPARTED_HEADER) % ST_DEPARTED_ENTRY != 0) {
        return;
    }
    if (g_departed == NULL) {
        g_departed = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, most);
        if (g_departed == NULL) {
            return;
        }
    }
    file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL,
                       OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return;
    }
    if (!ReadFile(file, g_departed, at.nFileSizeLow, &read, NULL)) {
        read = 0;
    }
    CloseHandle(file);
    if (read != at.nFileSizeLow || ((const unsigned int *)g_departed)[0] != ST_DEPARTED_MAGIC
        || ((const unsigned int *)g_departed)[1] != (unsigned int)g_game
        || ((const unsigned int *)g_departed)[2] > ST_DEPARTED_MAX
        || ST_DEPARTED_HEADER + ((const unsigned int *)g_departed)[2] * ST_DEPARTED_ENTRY != read) {
        return;
    }
    for (i = 0; i < ((const unsigned int *)g_departed)[2]; ++i) {
        if (g_departed[ST_DEPARTED_HEADER + i * ST_DEPARTED_ENTRY + ST_DEPARTED_NAME - 1] != 0) {
            return;                     /* a name with no NUL: not the patcher's file */
        }
    }
    g_departed_count = (int)((const unsigned int *)g_departed)[2];
}

/* 1 when the departed entry's name is `name`, byte for byte. */
static int st_departed_named(const st_departed *e, const char *name) {
    int k;
    for (k = 0; k < ST_DEPARTED_NAME; ++k) {
        if (e->name[k] != name[k]) {
            return 0;
        }
        if (name[k] == '\0') {
            return 1;
        }
    }
    return 0;
}

/* The entry the departed file gives the person called `name` with that head and body (-1: any) and age at death
   (-1: not asked), or NULL: with an age, the newest entry of that age, else the entries with no age; with no age,
   every entry of that name and those looks -- and those must all give the same tone (two people are never guessed
   between).  src/vv_skin_tones.py departed_tone is the same rule. */
static const st_departed *st_departed_entry(const char *name, int age, int head, int body) {
    const st_departed *entries, *found = NULL;
    int i;
    if (name == NULL || name[0] == '\0') {
        return NULL;
    }
    st_departed_load();
    if (g_departed == NULL) {
        return NULL;
    }
    entries =(const st_departed *)(g_departed + ST_DEPARTED_HEADER);
    if (age >= 0) {
        for (i = g_departed_count - 1; i >= 0; --i) {
            const st_departed *e = &entries[i];
            if (e->age == age && (head < 0 || e->head == head) && (body < 0 || e->body == body)
                && st_tone_ok(e->tone) && st_departed_named(e, name)) {
                return e;
            }
        }
    }
    for (i = 0; i < g_departed_count; ++i) {
        const st_departed *e = &entries[i];
        if ((age < 0 || e->age < 0) && (head < 0 || e->head == head) && (body < 0 || e->body == body)
            && st_tone_ok(e->tone) && st_departed_named(e, name)) {
            if (found != NULL && found->tone != e->tone) {
                return NULL;
            }
            found = e;
        }
    }
    return found;
}

/* The tone the departed file gives that person: 1..COUNT, 15 (Default/Base Game), or 0 when it gives none. */
static int st_departed_tone(const char *name, int age, int head, int body) {
    const st_departed *e = st_departed_entry(name, age, head, body);
    return e != NULL ? e->tone : 0;
}

/* ---- the draws -----------------------------------------------------------------------------------

   A TONE'S SHEET is "vvfp_skin_<NN>_<the game's own name>" in the game's Images folder, NN the tone 01..10
   (vvfp_skin_05_male_heads00.png, ..._bigbodies.png, ..._female_heads_old.png): the same grid, built by
   the game's own sheet constructor from the game's own description of the sheet.  It is loaded the first
   time a villager of that tone is drawn from it, and only when every file of it is there; otherwise the
   game's own sheet is drawn, for that sheet only.

   THE TREE OF LIFE AND NEW BELIEVERS.  The draw asks one of two routines for the sheet: the BODY fetcher
   (pose, sex, body) and the HEAD fetcher (head turn, sex, head).  Each looks the sheet's number up in the
   animation table, gets the sheet from the game's sprite registry (one object per sheet for the whole
   game) and writes it through a pointer the caller gave; the caller then draws from it.  So the one place
   a villager's own sheet can be chosen is right after the fetch.  THE SITES: the `call` of a fetcher in
   the village draw, the Villager Details big figure and the small figure of each game (three head
   fetches, three body fetches).  Each `call` (5 bytes) is pointed at a stub that calls the game's own
   fetcher with the same arguments and then puts the tone's sheet in the place of the one fetched.

   THE SECRET CITY keeps its eight villager sheets in the village manager and hands one to a draw as its
   first argument.  THE SITES: the entry of the village's draw 0x42E5E0 (called for a villager's body at
   0x460C53 and head at 0x460C7F), and the entry of the thunk 0x409FB0 that the Villager Details portrait
   and an island event's figure call (and the village's draw itself, after it).  At each the sheet is
   the first argument on the stack, and it is changed there before the game's own code goes on.

   THE VILLAGER.  The record is in ESI at every site (the Head Look's compares in the same routines read
   it there); anything else in ESI -- the renderer, when the village's draw reaches the thunk -- is no
   villager and changes nothing.  A sheet that is not one of the eight villager sheets (a mask, the
   skeleton) is never changed.

   THE DEPARTED (st_gone_tone).  The dead and the vanished have no record, and the store forgets them; their
   tone is the one the player gave them in the patcher's Skin Tones window (THE DEPARTED FILE at the top;
   Default/Base Game there is the game's own art, whatever a snapshot keeps), else the one "VVFP Cause of
   Death.dll" kept in their Revive snapshot (native/shared/revive_snapshot.h, version 2: skin_tone) -- the
   slot's snapshot file, and the departures not saved yet (its VvfpCauseReviveSnapshots).  With neither (Cause
   of Death not in the game, a departure from before version 2, the game's own chosen) a departed villager
   keeps the game's own art.
     * THE MEMORIAL LIST (The Tree of Life, New Believers): each entry's figure is fetched by its own head and
       body fetches (VV4 0x43D00F / 0x43CF8C, VV5 0x43F8DF / 0x43F85C), EBP the grave (name +0, age at death
       +0x1C, head +0x20, body +0x24).  The grave is matched to the newest snapshot of the same name, head,
       body and age at death.  New Believers' Heathens' graves at the mud hut ("VVFP Heathen Mausoleum.dll"'s
       own table, shown by the same screen and the same fetches) are matched the same way: a Heathen's death
       keeps a snapshot too.  Any other grave keeps the game's own art.  A New Home, The Lost Children and The
       Secret City draw no figures there (their graves keep no head or body).
     * THE VILLAGER DETAILS PARENTS (The Lost Children 0x445850, The Secret City 0x456BC0): each parent's body
       and head is drawn from the child's record (the parent's name, head and body kept there) by four calls
       of a draw thunk (VV2 0x4095D0 with EDI the child; VV3 0x409F80 with ESI), the sheet their first
       argument.  The father's two, then the mother's two, are drawn in that parent's tone: the living
       villager of that name, or the departed one of that name, head and body.  The Tree of Life and New
       Believers draw no parents there.  A New Home's Show Parents ("VVFP VV1 Parentage.dll") draws them
       itself and asks VvfpSkinToneParentSheet, and VvfpSkinToneSheetFor for the child it draws again.

   THE HELD BABY (all five games; the owner, 2026-12-08: "make sure all the babies have the appropriate skin
   color too").  A carrier's baby is cell 3 of carrying.png, drawn in the baby's own tone (st_held) from that
   tone's copy of the sheet, "vvfp_skin_<NN>_carrying.png"; nothing else on the sheet is ever drawn from the
   copy.  A baby whose tone is Default/Base Game keeps the game's own art.  The Secret City, The Tree of Life
   and New Believers: (1) the entry of the village's carried-item draw (VV3 0x45F7E0, VV4 0x466770, VV5
   0x4701C0; thiscall on the sprite manager, the record its first argument, the item at the record's carry
   field: 3 is the baby).  While it runs, the manager's carrying sheet (VV3 +0x127C44, VV4/VV5 +0x24) is the
   tone's copy, put back when it returns -- the entry, not its draw calls, because "VVFP Cloth Sacks.dll"
   owns The Tree of Life's first draw call 0x4667B4.  (2) The Villager Details figures' draws of cell 3 (the
   baby and any twin or triplet, ESI the record: VV3 the portrait's three, VV4/VV5 the big and small
   figures' three each), whose sheet is their first argument, changed there.  A New Home and The Lost
   Children: their engine's two cell draws (below).  A sheet that is not the game's own carrying sheet is
   never changed. */
#ifndef VVFP_SKIN_TONE_HARNESS

#define ST_SHEETS 8

typedef struct {
    unsigned int alloc;                 /* the game's operator new */
    unsigned int grid_ctor;             /* thiscall (name, extension, files across, down, columns, rows), ret 0x18 */
    unsigned int one_ctor;              /* thiscall (file name, columns, rows), ret 0xC */
    unsigned int sheets;                /* the first of the eight sheet descriptions, 0x30 bytes each */
    unsigned int slots;                 /* where the game keeps the eight loaded sheets (0: in each description, +0x2C) */
    unsigned char slot_at[ST_SHEETS];   /* ... each sheet's dword there, as an offset */
    unsigned int object_bytes;          /* what is allocated for a sheet */
    int clip;                           /* 1: the clip bounds at +0x60 are opened (see st_toned_sheet) */
    unsigned int head_fetch, body_fetch;
    unsigned int head_sites[3], body_sites[3];
    unsigned int carry_desc;            /* carrying.png's description (0: no held baby is toned) */
    unsigned int carry_entry;           /* the village's carried-item draw: thiscall(record, ...) */
    unsigned int carry_item;            /* the record's carried item: -1 none, 3 the baby */
    unsigned int detail_draw;           /* the Details figures' draw: thiscall(sheet, x, y, cell, scale, 0) */
    unsigned int detail_sites[6];
    unsigned int graves;                /* the memorial's roster, 500 entries of 0x5C (0: no figures there) */
    unsigned int grave_head, grave_body;    /* its head and body fetches' calls, EBP the grave */
    unsigned int parent_draw;           /* the Details parents' draw thunk (0: no parents drawn) */
    unsigned int parent_sites[4];       /* its calls: father's body, head, mother's body, head */
    int parent_in_edi;                  /* 1: EDI the child's record; 0: ESI */
    unsigned int parent_looks[4];       /* the child's record: father's head, body, mother's head, body */
    unsigned int carry_at;              /* the sprite manager's carrying sheet, as an offset */
    unsigned int carry_slot;            /* where the game keeps the loaded carrying sheet (0: its description, +0x2C) */
    unsigned int carry_draw;            /* the world draw the carried-item draw calls: thiscall(sheet, x, y, cell, ...) */
    unsigned int carry_extra[2];        /* its calls for the second and third babies */
} st_draws;

#define ST_CARRY ST_SHEETS              /* the toned sheets' number for carrying.png */
#define ST_BABY_CELL 3
#define ST_MANAGER_CARRYING 0x24u       /* the sprite manager's carrying sheet (VV4 0x465F70 loads id 0x100 there) */

/* A sheet description (the game's own: The Secret City's resource table 0x4A95A0, read by its cache 0x42E750;
   the registries VV4 0x44C9B0 / VV5 0x44F870): +4 the name, +8 columns, +0xC rows, +0x10 the extension,
   +0x14 files across (0: one file, named in full), +0x18 files down. */
static const st_draws VV3_DRAWS = {
    0x46EC93u, 0x40AF90u, 0x40AF10u, 0x4AAE60u,
    /* ids 0x84..0x8B in the manager 0x59E110 (the loader 0x45C730): the women's heads, old heads, bodies,
       actions, then the men's. */
    0x59E110u + 0x127C20u, { 0x10, 0x18, 0x00, 0x08, 0x14, 0x1C, 0x04, 0x0C },
    0x34u, 0, 0u, 0u, { 0u, 0u, 0u }, { 0u, 0u, 0u },
    /* carrying.png: id 0x71 of the resource table 0x4A95A0, kept at manager + 0x127C44 (the loader 0x45C7F9); the
       carried-item draw 0x45F7E0 (the record's item +0xF20); the Details portrait's three draws of cell 3
       (0x456B39..0x456BAB, ESI the record) through 0x409FC0. */
    0x4AAAD0u, 0x45F7E0u, 0xF20u, 0x409FC0u, { 0x456B56u, 0x456B80u, 0x456BABu, 0u, 0u, 0u },
    0u, 0u, 0u, 0x409F80u, { 0x456C05u, 0x456C31u, 0x456C5Eu, 0x456C8Cu }, 0, { 0xE2Cu, 0xE30u, 0xE34u, 0xE38u },
    0x127C44u, 0x59E110u + 0x127C44u,
    /* the carried-item draw's three calls of the world draw 0x42E510: the baby 0x45F829, the second 0x45F855
       (litter +0xE90 above 1), the third 0x45F87E (litter 3) */
    0x42E510u, { 0x45F855u, 0x45F87Eu },
};
static const st_draws VV4_DRAWS = {
    0x470C5Cu, 0x40ABA0u, 0x40AB10u, 0x4C3B88u, 0u, { 0 }, 0x70u, 1, 0x44EA00u, 0x44E960u,
    { 0x467F36u, 0x45F6BAu, 0x45F99Cu }, { 0x4681C7u, 0x45F616u, 0x45F917u },
    0x4C37C8u, 0x466770u, 0x1CDCu, 0x409AD0u,
    { 0x45F75Eu, 0x45F787u, 0x45F7AFu, 0x45FA4Eu, 0x45FA73u, 0x45FA99u },
    0x5025C8u, 0x43D00Fu, 0x43CF8Cu,
    0u, { 0 }, 0, { 0 }, ST_MANAGER_CARRYING, 0u,
    /* the world draw 0x44C640: the baby 0x4667B4 ("VVFP Cloth Sacks.dll"'s), the second 0x4667DE, the third 0x466805 */
    0x44C640u, { 0x4667DEu, 0x466805u },
};
static const st_draws VV5_DRAWS = {
    0x47BBDCu, 0x40B0A0u, 0x40B010u, 0x4D1DA8u, 0u, { 0 }, 0x70u, 1, 0x451DA0u, 0x451D00u,
    { 0x47233Bu, 0x466DB7u, 0x4670CCu }, { 0x472683u, 0x466D17u, 0x467047u },
    0x4D1A78u, 0x4701C0u, 0x1D0Cu, 0x409D00u,
    { 0x466E81u, 0x466EAAu, 0x466ED3u, 0x46717Eu, 0x4671A3u, 0x4671C9u },
    0x5481A8u, 0x43F8DFu, 0x43F85Cu,
    0u, { 0 }, 0, { 0 }, ST_MANAGER_CARRYING, 0u,
    /* the world draw 0x44F380: the baby 0x470206, the second 0x470232, the third 0x47025B */
    0x44F380u, { 0x470232u, 0x47025Bu },
};
#define VV3_VILLAGE_DRAW 0x42E5E0u      /* fild dword [esp+8]; push ebx  (5 bytes), then 0x42E5E5 */
#define VV3_DRAW_THUNK 0x409FB0u        /* mov ecx, [ecx]; jmp 0x4093A0  (7 bytes) */
#define VV3_DRAW_ENTRY 0x4093A0u

static const st_draws *g_draws;
static void *g_toned[VVFP_SKIN_TONE_COUNT + 1][ST_SHEETS + 1];
static unsigned char g_toned_tried[VVFP_SKIN_TONE_COUNT + 1][ST_SHEETS + 1];
static char g_toned_name[VVFP_SKIN_TONE_COUNT + 1][ST_SHEETS + 1][64];

/* A New Home and The Lost Children ("the older two" below; their draws are after st_install_draws). */
typedef struct {
    unsigned int lo, hi;                /* a draw routine's code */
    int where;                          /* where its villager is, all through it: ST_AT_* */
} st_routine;

enum { ST_AT_RECORD_EDI = 1, ST_AT_INDEX_EDI, ST_AT_INDEX_EBP, ST_AT_POINTER_EBP };

typedef struct {
    unsigned int pool;                  /* the global that holds the game object (the records are its start) */
    unsigned int order;                 /* gameobj: the 256 record numbers, in the order the village draws them */
    unsigned int slot[ST_SHEETS];       /* gameobj: where each villager sheet is kept (0: another DLL's sheet) */
    const char *name[ST_SHEETS];        /* the game's own name of it, as its constructor is given it */
    unsigned int grid[ST_SHEETS][4];    /* files across, down (0: one file, named in full), columns, rows */
    unsigned int engine[2];             /* the two engine draws' third instruction (see st_old_stub_0) */
    unsigned int text_end;              /* the end of the game's own code */
    st_routine routines[3];
    unsigned int carry_slot;            /* gameobj: where carrying.png is kept */
    unsigned int carry_grid[2];         /* its columns, rows */
    unsigned int cell_draws[2];         /* the engine's two cell draws (the carried item's) */
    unsigned int baby_rets[3];          /* the Details portrait's first, second and third baby's returns */
    unsigned int map_ret;               /* the map's one draw of a held baby (the first) */
    unsigned int litter;                /* the record's number of babies held (0 or 1 for one) */
} st_old_draws;

static const st_old_draws *g_old;
static unsigned int g_old_desc[ST_CARRY + 1][12];  /* each sheet described as the later games' tables do */

/* The game's description of sheet `k`: one of the eight villager sheets, or ST_CARRY. */
static const unsigned int *st_sheet_desc(int k) {
    if (g_old != NULL) {
        return k <= ST_CARRY ? g_old_desc[k] : NULL;
    }
    if (k == ST_CARRY) {
        return (const unsigned int *)(UINT_PTR)g_draws->carry_desc;
    }
    return (const unsigned int *)(UINT_PTR)(g_draws->sheets + (unsigned int)k * 0x30u);
}

/* The game's own loaded sheet number `k`. */
static void *st_own_sheet(int k) {
    if (g_old != NULL) {
        const unsigned char *game = (const unsigned char *)(UINT_PTR)*(const unsigned int *)(UINT_PTR)g_old->pool;
        unsigned int slot = k == ST_CARRY ? g_old->carry_slot : k < ST_SHEETS ? g_old->slot[k] : 0u;
        return game == NULL || slot == 0 ? NULL : *(void *const *)(game + slot);
    }
    if (g_draws->slots != 0 && k != ST_CARRY) {
        return *(void **)(UINT_PTR)(g_draws->slots + g_draws->slot_at[k]);
    }
    if (k == ST_CARRY && g_draws->carry_slot != 0) {
        return *(void **)(UINT_PTR)g_draws->carry_slot;
    }
    return (void *)(UINT_PTR)st_sheet_desc(k)[11];
}

/* 1 when "<the game's folder>\Images\<name><suffix>" is a file. */
static int st_picture_there(const char *name, const char *suffix) {
    char path[MAX_PATH];
    DWORD n = GetModuleFileNameA(NULL, path, MAX_PATH), attrs;
    while (n > 0 && path[n - 1] != '\\') {
        --n;
    }
    if (n == 0 || n + 8 + (DWORD)lstrlenA(name) + (DWORD)lstrlenA(suffix) >= MAX_PATH) {
        return 0;
    }
    path[n] = '\0';
    lstrcatA(path, "Images\\");
    lstrcatA(path, name);
    lstrcatA(path, suffix);
    attrs = GetFileAttributesA(path);
    return attrs != INVALID_FILE_ATTRIBUTES && (attrs & FILE_ATTRIBUTE_DIRECTORY) == 0;
}

/* The sheet of `tone` (1..COUNT) for the game's sheet number `k` (0..7, ST_CARRY), or NULL when it is not all there
   (tried once: a picture added while the game runs shows after a restart).  The game's own constructor reads and
   decodes the pictures before it returns (The Tree of Life's 0x40ABA0 asks each loaded picture's width and height),
   so a toned sheet is complete on the very draw that first needs it: never a frame of the game's own art. */
static void *st_toned_sheet(int tone, int k) {
    const unsigned int *desc = st_sheet_desc(k);
    const char *own, *ext;
    char *name = g_toned_name[tone][k];
    unsigned int across, down, cols, rows, a, d;
    unsigned int alloc = g_draws->alloc, ctor, bytes = g_draws->object_bytes, i;
    unsigned int *obj;
    if (g_toned_tried[tone][k]) {
        return g_toned[tone][k];
    }
    g_toned_tried[tone][k] = 1;
    if (desc == NULL) {
        return NULL;
    }
    own = (const char *)(UINT_PTR)desc[1];
    ext = (const char *)(UINT_PTR)desc[4];
    across = desc[5];
    down = desc[6];
    cols = desc[2];
    rows = desc[3];
    if (own == NULL || lstrlenA(own) > 40 || cols == 0 || rows == 0) {
        return NULL;
    }
    lstrcpyA(name, "vvfp_skin_");
    name[10] = (char)('0' + tone / 10);
    name[11] = (char)('0' + tone % 10);
    name[12] = '_';
    lstrcpyA(name + 13, own);
    if (across != 0) {
        char suffix[16];
        if (ext == NULL || lstrlenA(ext) > 8 || across > 9 || down > 9) {
            return NULL;
        }
        for (a = 0; a < across; ++a) {
            for (d = 0; d < down; ++d) {
                suffix[0] = (char)('0' + a);
                suffix[1] = (char)('0' + d);
                lstrcpyA(suffix + 2, ext);
                if (!st_picture_there(name, suffix)) {
                    return NULL;
                }
            }
        }
    } else if (!st_picture_there(name, "")) {
        return NULL;
    }
    /* Built as each game's Origins mask atlas is (The Secret City: VV3GetMaskAtlas, 0x34 bytes; the later
       two: vv_ensure_mask_atlas, which draws in these same routines -- room for the clip bounds the scaled
       draw reads there, zeroed), then the game's own constructor. */
    obj = ((unsigned int *(__cdecl *)(unsigned int))(UINT_PTR)alloc)(bytes);
    if (obj == NULL) {
        return NULL;
    }
    for (i = 0; i < bytes / 4u; ++i) {
        obj[i] = 0;
    }
    if (across != 0) {
        ctor = g_draws->grid_ctor;
        __asm {
            push rows
            push cols
            push down
            push across
            push ext
            push name
            mov  ecx, obj
            call ctor
        }
    } else {
        ctor = g_draws->one_ctor;
        __asm {
            push rows
            push cols
            push name
            mov  ecx, obj
            call ctor
        }
    }
    if (g_draws->clip) {
        obj[0x18] = (unsigned int)-30000;   /* +0x60 the clip's left */
        obj[0x19] = (unsigned int)-30000;   /* +0x64 top */
        obj[0x1A] = 30000u;                 /* +0x68 right */
        obj[0x1B] = 30000u;                 /* +0x6C bottom */
    }
    if (obj[4] == 0) {                  /* +0x10 the cell width: 0 after a load that failed */
        return NULL;
    }
    g_toned[tone][k] = obj;
    return obj;
}

/* ---- the departed (see THE DEPARTED above) ---------------------------------------------------------- */

typedef struct {
    char name[VV_RS_NAME];
    int age, head, body;                /* as the record held them at the departure (-1 not kept) */
    int tone;                           /* 1..COUNT */
} st_gone;

#define ST_GONE_MAX (VV_RS_MAX + 256)
#define ST_GONE_PENDING_MAX 256
#define ST_GONE_MS 2000u                /* how often the file and the departures not saved yet are looked at */

typedef int (__stdcall *st_pending_fn)(int game, int slot, void *out, int max_entries);

static st_gone *g_gone;
static int g_gone_count, g_gone_slot = -1, g_gone_pending = -1, g_gone_tried;
static DWORD g_gone_tick, g_gone_size;
static FILETIME g_gone_written;

static void st_gone_add(const vv_rs_entry *e) {
    const vv_rs_layout *l = &VV_RS_LAYOUT[g_game];
    st_gone *g;
    if (g_gone_count >= ST_GONE_MAX || !vv_rs_valid(e, g_game) || (e->flags & VV_RS_SKIN) == 0
        || e->skin_tone < 1 || e->skin_tone > VVFP_SKIN_TONE_COUNT) {
        return;                         /* no tone kept, or the game's own chosen */
    }
    g = &g_gone[g_gone_count];
    vv_rs_name(e, g->name, (int)sizeof g->name);
    if (g->name[0] == '\0') {
        return;
    }
    g->age = vv_rs_int(e, l->age, -1);
    g->head = vv_rs_int(e, l->head, -1);
    g->body = vv_rs_int(e, l->body, -1);
    g->tone = e->skin_tone;
    ++g_gone_count;
}

/* The departed's tones again when the slot, its snapshot file or Cause of Death's unsaved departures changed
   (read only: nothing here is ever written). */
static void st_gone_load(void) {
    wchar_t path[MAX_PATH], name[96];
    WIN32_FILE_ATTRIBUTE_DATA at;
    HMODULE cod;
    st_pending_fn pending;
    DWORD now = GetTickCount();
    int slot, n = 0, got, k;
    if (g_gone_tried && (DWORD)(now - g_gone_tick) < ST_GONE_MS) {
        return;
    }
    g_gone_tried = 1;
    g_gone_tick = now;
    slot = hl_slot_now();
    cod = GetModuleHandleA("VVFP Cause of Death.dll");
    pending = cod != NULL ? (st_pending_fn)(void *)GetProcAddress(cod, "VvfpCauseReviveSnapshots") : NULL;
    if (pending != NULL && slot >= 1) {
        n = pending(g_game, slot, NULL, 0);
        if (n < 0 || n > ST_GONE_PENDING_MAX) {
            n = 0;
        }
    }
    memset(&at, 0, sizeof at);
    path[0] = L'\0';
    /* "Virtual Villagers <N> Revive Snapshots - Save <S>.dat" (cod_revive.inc rvs_path's), N and S one digit */
    lstrcpyW(name, L"Virtual Villagers 0 Revive Snapshots - Save 0.dat");
    name[18] = (wchar_t)(L'0' + g_game);
    name[44] = (wchar_t)(L'0' + (slot >= 0 && slot <= 9 ? slot : 0));
    if (slot < 1 || !vv_ps_data_file_w(path, L"" VV_RS_FOLDER, name, 1)
        || !GetFileAttributesExW(path, GetFileExInfoStandard, &at)) {
        memset(&at, 0, sizeof at);
        path[0] = L'\0';
    }
    if (slot == g_gone_slot && n == g_gone_pending && at.nFileSizeLow == g_gone_size
        && at.ftLastWriteTime.dwLowDateTime == g_gone_written.dwLowDateTime
        && at.ftLastWriteTime.dwHighDateTime == g_gone_written.dwHighDateTime) {
        return;
    }
    if (g_gone == NULL) {
        g_gone = (st_gone *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)ST_GONE_MAX * sizeof(st_gone));
        if (g_gone == NULL) {
            return;
        }
    }
    g_gone_count = 0;
    if (path[0] != L'\0' && at.nFileSizeHigh == 0 && at.nFileSizeLow >= VV_RS_HEADER
        && at.nFileSizeLow <= VV_RS_HEADER + (DWORD)VV_RS_MAX * VV_RS_ENTRY_BYTES) {
        HANDLE file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL,
                                  OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
        unsigned char *data = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, at.nFileSizeLow);
        DWORD read = 0;
        if (file != INVALID_HANDLE_VALUE && data != NULL && ReadFile(file, data, at.nFileSizeLow, &read, NULL)
            && read == at.nFileSizeLow && vv_rs_file_valid(data, read, g_game)
            && ((const unsigned int *)data)[1] == VV_RS_VERSION) {   /* version 1 kept no tones */
            unsigned int count = ((const unsigned int *)data)[3], i;
            for (i = 0; i < count && VV_RS_HEADER + (i + 1u) * VV_RS_ENTRY_BYTES <= read; ++i) {
                st_gone_add((const vv_rs_entry *)(data + VV_RS_HEADER + i * VV_RS_ENTRY_BYTES));
            }
        }
        if (data != NULL) {
            HeapFree(GetProcessHeap(), 0, data);
        }
        if (file != INVALID_HANDLE_VALUE) {
            CloseHandle(file);
        }
    }
    if (n > 0) {                        /* after the file's: the newest */
        vv_rs_entry *more = (vv_rs_entry *)HeapAlloc(GetProcessHeap(), 0, (SIZE_T)n * sizeof(vv_rs_entry));
        if (more != NULL) {
            got = pending(g_game, slot, more, n);
            for (k = 0; k < got && k < n; ++k) {
                st_gone_add(&more[k]);
            }
            HeapFree(GetProcessHeap(), 0, more);
        }
    }
    g_gone_slot = slot;
    g_gone_pending = n;
    g_gone_size = at.nFileSizeLow;
    g_gone_written = at.ftLastWriteTime;
}

/* The tone of the departed villager called `name` with that head and body (-1: any) and age at death (-1:
   any): the departed file's, when it gives one (Default/Base Game there: 0, the game's own art, whatever the
   snapshot keeps); otherwise the newest snapshot's.  Without the age, the snapshots of that name and looks must
   all agree (two people are never guessed between).  0: none kept. */
static int st_gone_tone(const char *name, int age, int head, int body) {
    int i, tone = 0;
    if (name == NULL || name[0] == '\0') {
        return 0;
    }
    tone = st_departed_tone(name, age, head, body);    /* the departed file first: the player's own choice */
    if (tone != 0) {
        return tone == VVFP_SKIN_TONE_GAMES_OWN ? 0 : tone;
    }
    st_gone_load();
    for (i = g_gone_count - 1; i >= 0; --i) {
        const st_gone *g = &g_gone[i];
        if ((head < 0 || g->head == head) && (body < 0 || g->body == body) && lstrcmpA(g->name, name) == 0) {
            if (age >= 0 && g->age == age) {
                return g->tone;
            }
            if (age < 0) {
                if (tone != 0 && tone != g->tone) {
                    return 0;
                }
                tone = g->tone;
            }
        }
    }
    return tone;
}

/* 1 when `grave` is one of the first `count` entries of the roster at `base` (500 at most). */
#define ST_GRAVES 500u
#define ST_GRAVE_BYTES 0x5Cu
#define ST_GRAVE_NAME 0x19u
static int st_in_roster(const unsigned char *grave, unsigned int base, unsigned int count) {
    unsigned int at = (unsigned int)(UINT_PTR)grave - base;
    return base != 0 && (unsigned int)(UINT_PTR)grave >= base && at < (count < ST_GRAVES ? count : ST_GRAVES)
           * ST_GRAVE_BYTES && at % ST_GRAVE_BYTES == 0;
}

/* A grave's tone: one of the game's own roster's entries, or (New Believers) one of the Heathens' graves at the
   mud hut ("VVFP Heathen Mausoleum.dll"'s table, laid out as the roster), matched by name, head, body and age at
   death. */
static int st_grave_tone(const unsigned char *grave) {
    unsigned int base = g_draws != NULL ? g_draws->graves : 0u;
    char name[ST_GRAVE_NAME + 1];
    int age;
    if (!st_in_roster(grave, base, ST_GRAVES)) {
        int count = 0;
        const unsigned char *heathens = g_game == 5 ? hm_graves(&count) : NULL;
        if (heathens == NULL || count <= 0 || !st_in_roster(grave, (unsigned int)(UINT_PTR)heathens,
                                                            (unsigned int)count)) {
            return 0;                   /* no grave of either roster: the game's own */
        }
    }
    memcpy(name, grave, ST_GRAVE_NAME);
    name[ST_GRAVE_NAME] = '\0';
    age = *(const int *)(grave + 0x1C);
    if (age <= 0) {
        return 0;
    }
    return st_gone_tone(name, age, *(const int *)(grave + 0x20), *(const int *)(grave + 0x24));
}

/* A parent's tone: the living villager called `name` (one only), else the departed one of that name and
   those looks (as the child's record keeps them).  0: the game's own. */
static int st_parent_tone(const char *name, int head, int body) {
    int i;
    if (name == NULL || name[0] == '\0' || !st_give()) {
        return 0;
    }
    i = st_find_named((const unsigned char *)name);
    if (i >= 0) {
        return st_drawn_tone(g_look[i]);
    }
    return st_gone_tone(name, -1, head, body);
}

/* The number of the villager sheet `sprite` is (0..7), or -1. */
static int st_sheet_number(const void *sprite) {
    int k;
    if (sprite == NULL) {
        return -1;
    }
    for (k = 0; k < ST_SHEETS; ++k) {
        if (st_own_sheet(k) == sprite) {
            return k;
        }
    }
    return -1;
}

/* What a stub hands over (the game draws on one thread, and neither a fetch nor a draw's entry re-enters). */
static unsigned int g_swap_ret;
static void **g_swap_out;
static const unsigned char *g_swap_rec;
static const unsigned char *g_swap_grave;   /* set by a memorial site's stub only: the grave drawn */
static unsigned int g_fetch_head, g_fetch_body;

/* *g_swap_out is the sheet the game is about to draw the villager in g_swap_rec (or the grave g_swap_grave)
   from. */
static void __cdecl st_swap(void) {
    void **out = g_swap_out;
    const unsigned char *grave = g_swap_grave;
    void *sheet;
    int k, tone;
    g_swap_grave = NULL;
    if (out == NULL || *out == NULL || g_draws == NULL) {
        return;
    }
    k = st_sheet_number(*out);
    if (k < 0) {
        return;                             /* not a villager sheet (a mask, the skeleton): the game's own */
    }
    tone = grave != NULL ? st_grave_tone(grave)
                         : st_drawn_tone(st_value(g_swap_rec));  /* 0 unless ESI is a held villager here */
    if (tone == 0) {
        return;
    }
    sheet = st_toned_sheet(tone, k);
    if (sheet != NULL) {
        *out = sheet;
    }
}

/* The memorial list's head and body fetches (EBP the grave): as st_head_stub / st_body_stub. */
static __declspec(naked) void st_grave_head_stub(void) {
    __asm {
        mov  eax, [esp + 0x18]
        mov  g_swap_out, eax
        mov  g_swap_grave, ebp
        pop  eax
        mov  g_swap_ret, eax
        call dword ptr [g_fetch_head]
        push eax
        call st_swap
        pop  eax
        jmp  dword ptr [g_swap_ret]
    }
}

static __declspec(naked) void st_grave_body_stub(void) {
    __asm {
        mov  eax, [esp + 0x1C]
        mov  g_swap_out, eax
        mov  g_swap_grave, ebp
        pop  eax
        mov  g_swap_ret, eax
        call dword ptr [g_fetch_body]
        push eax
        call st_swap
        pop  eax
        jmp  dword ptr [g_swap_ret]
    }
}

/* The Villager Details parents' draws (The Lost Children, The Secret City).  `f`: the stub's pushad (f[0]
   EDI, f[1] ESI), the flags (f[8]), the return address (f[9]: which of the four calls) and the draw's first
   argument, the sheet (f[10]). */
static unsigned int g_parent_draw;

static void __cdecl st_parent_swap(unsigned int *f) {
    const st_layout *l = &LAYOUT[g_game];
    const unsigned char *child;
    void *sheet;
    int i, k, tone, mother;
    if (g_draws == NULL || g_draws->parent_draw == 0) {
        return;
    }
    for (i = 0; i < 4 && g_draws->parent_sites[i] + 5u != f[9]; ++i) {
    }
    if (i == 4) {
        return;
    }
    mother = i >= 2;
    child = (const unsigned char *)(UINT_PTR)(g_draws->parent_in_edi ? f[0] : f[1]);
    k = st_sheet_number((const void *)(UINT_PTR)f[10]);
    if (k < 0 || child == NULL || st_value(child) == 0) {
        return;                         /* not a villager sheet, or the child is no held villager here */
    }
    tone = st_parent_tone((const char *)(child + (mother ? l->mother : l->father)),
                          *(const int *)(child + g_draws->parent_looks[mother ? 2 : 0]),
                          *(const int *)(child + g_draws->parent_looks[mother ? 3 : 1]));
    if (tone == 0) {
        return;
    }
    sheet = st_toned_sheet(tone, k);
    if (sheet != NULL) {
        f[10] = (unsigned int)(UINT_PTR)sheet;
    }
}

static __declspec(naked) void st_parent_stub(void) {
    __asm {
        pushfd
        pushad
        push esp
        call st_parent_swap
        add  esp, 4
        popad
        popfd
        jmp  dword ptr [g_parent_draw]
    }
}

/* The head fetcher's sixth argument and the body fetcher's seventh are where the sheet is written. */
static __declspec(naked) void st_head_stub(void) {
    __asm {
        mov  eax, [esp + 0x18]
        mov  g_swap_out, eax
        mov  g_swap_rec, esi
        pop  eax                            ; the site's return address; the arguments are the fetcher's again
        mov  g_swap_ret, eax
        call dword ptr [g_fetch_head]       ; the game's own fetcher, which pops its arguments
        push eax
        call st_swap
        pop  eax                            ; the fetcher's own answer
        jmp  dword ptr [g_swap_ret]
    }
}

static __declspec(naked) void st_body_stub(void) {
    __asm {
        mov  eax, [esp + 0x1C]
        mov  g_swap_out, eax
        mov  g_swap_rec, esi
        pop  eax
        mov  g_swap_ret, eax
        call dword ptr [g_fetch_body]
        push eax
        call st_swap
        pop  eax
        jmp  dword ptr [g_swap_ret]
    }
}

/* The Secret City: at both entries the sheet is the first argument, [esp + 4].  Every register and the
   flags are as the game had them when its own code goes on. */
static __declspec(naked) void st_vv3_village_stub(void) {
    __asm {
        pushfd
        pushad
        lea  eax, [esp + 0x28]              ; past the registers, the flags and the return address
        mov  g_swap_out, eax
        mov  g_swap_rec, esi
        call st_swap
        popad
        popfd
        fild dword ptr [esp + 8]            ; the entry's own two instructions
        push ebx
        push VV3_VILLAGE_DRAW + 5
        ret
    }
}

static __declspec(naked) void st_vv3_thunk_stub(void) {
    __asm {
        pushfd
        pushad
        lea  eax, [esp + 0x28]
        mov  g_swap_out, eax
        mov  g_swap_rec, esi
        call st_swap
        popad
        popfd
        mov  ecx, [ecx]                     ; the thunk's own two instructions
        push VV3_DRAW_ENTRY
        ret
    }
}

/* ---- the held baby -------------------------------------------------------------------------------- */

static const unsigned char *g_carry_rec;
static unsigned int g_carry_manager, g_carry_ret, g_carry_resume, g_carry_after, g_detail_call, g_detail_ret;
static unsigned int g_world_draw, g_extra_ret;
static void *g_carry_saved;
static int g_carry_swapped, g_detail_cell;

/* The tone's copy of carrying.png for baby `k` (0 the first, 1 the second, 2 the third) that `carrier` holds, or
   NULL for the game's own. */
static void *st_carry_sheet_k(const unsigned char *carrier, int k) {
    int tone;
    if (g_draws == NULL || (g_old == NULL && g_draws->carry_desc == 0)) {
        return NULL;
    }
    tone = st_held_baby(carrier, k);
    return tone == 0 ? NULL : st_toned_sheet(tone, ST_CARRY);
}

static void *st_carry_sheet(const unsigned char *carrier) {
    return st_carry_sheet_k(carrier, 0);
}

/* The carried-item draw entered for g_carry_rec on the manager g_carry_manager: when it is holding the baby,
   the manager's carrying sheet is the baby's tone's copy until the draw returns (st_carry_end). */
static void __cdecl st_carry_begin(void) {
    void **slot;
    void *own, *sheet;
    g_carry_swapped = 0;
    if (g_draws == NULL || g_draws->carry_desc == 0 || g_carry_rec == NULL || g_carry_manager == 0
        || *(const int *)(g_carry_rec + g_draws->carry_item) != ST_BABY_CELL) {
        return;
    }
    slot = (void **)(UINT_PTR)(g_carry_manager + g_draws->carry_at);
    own = st_own_sheet(ST_CARRY);
    if (own == NULL || *slot != own) {
        return;
    }
    sheet = st_carry_sheet(g_carry_rec);
    if (sheet == NULL) {
        return;
    }
    g_carry_saved = own;
    *slot = sheet;
    g_carry_swapped = 1;
}

static void __cdecl st_carry_end(void) {
    if (g_carry_swapped) {
        *(void **)(UINT_PTR)(g_carry_manager + g_draws->carry_at) = g_carry_saved;
        g_carry_swapped = 0;
    }
}

/* The Details figures' draw of a cell: the sheet (*g_swap_out) is the baby's tone's copy when it is the
   game's own carrying sheet and the cell is the baby. */
static void __cdecl st_detail_swap(void) {
    void *sheet;
    int i, k = 0;
    if (g_draws == NULL || g_draws->carry_desc == 0 || g_detail_cell != ST_BABY_CELL || g_swap_out == NULL
        || *g_swap_out == NULL || *g_swap_out != st_own_sheet(ST_CARRY)) {
        return;
    }
    for (i = 0; i < 6; ++i) {               /* each figure draws the first, second and third baby in turn */
        if (g_draws->detail_sites[i] != 0 && g_draws->detail_sites[i] + 5u == g_detail_ret) {
            k = i % 3;
        }
    }
    sheet = st_carry_sheet_k(g_swap_rec, k);
    if (sheet != NULL) {
        *g_swap_out = sheet;
    }
}

/* The carried-item draw's call of the world draw for the second or third baby (g_extra_ret says which): the sheet
   (*g_swap_out, the manager's carrying sheet -- the first baby's tone's copy while the draw runs, or the game's own)
   is that baby's own tone's copy, or the game's own for a Default/Base Game baby. */
static void __cdecl st_carry_extra_swap(void) {
    void *own, *first, *sheet;
    int k;
    if (g_draws == NULL || g_carry_rec == NULL || g_detail_cell != ST_BABY_CELL || g_swap_out == NULL
        || *g_swap_out == NULL) {
        return;
    }
    k = g_extra_ret == g_draws->carry_extra[0] + 5u ? 1 : g_extra_ret == g_draws->carry_extra[1] + 5u ? 2 : 0;
    own = g_carry_swapped ? g_carry_saved : st_own_sheet(ST_CARRY);    /* (The Secret City's slot is swapped) */
    first = st_carry_sheet_k(g_carry_rec, 0);
    if (k == 0 || own == NULL || (*g_swap_out != own && (first == NULL || *g_swap_out != first))) {
        return;
    }
    sheet = st_carry_sheet_k(g_carry_rec, k);
    *g_swap_out = sheet != NULL ? sheet : own;
}

/* The entry of the carried-item draw (its own first two instructions: mov eax, [esp+4]; push esi).  When the
   sheet was changed, the draw returns here first (st_carry_after_stub) to put it back. */
static __declspec(naked) void st_carry_entry_stub(void) {
    __asm {
        pushfd
        pushad
        mov  eax, [esp + 0x28]              ; the record: the first argument, past the registers, flags, return
        mov  g_carry_rec, eax
        mov  g_carry_manager, ecx
        call st_carry_begin
        popad
        popfd
        cmp  g_carry_swapped, 0
        je   own_return
        pop  eax                            ; the caller's return address: kept, the draw returns to us
        mov  g_carry_ret, eax
        push dword ptr [g_carry_after]
    own_return:
        mov  eax, [esp + 4]
        push esi
        jmp  dword ptr [g_carry_resume]
    }
}

static __declspec(naked) void st_carry_after_stub(void) {
    __asm {
        push eax
        push ecx
        push edx
        call st_carry_end
        pop  edx
        pop  ecx
        pop  eax
        jmp  dword ptr [g_carry_ret]
    }
}

/* A Details figure's `call` of the draw: the sheet is the first argument, the cell the fourth, ESI the
   record.  Every register and the flags are as the game had them when the draw is entered. */
static __declspec(naked) void st_detail_stub(void) {
    __asm {
        pushfd
        pushad
        mov  eax, [esp + 0x24]              ; the return address: which baby
        mov  g_detail_ret, eax
        lea  eax, [esp + 0x28]              ; the sheet: past the registers, the flags and the return address
        mov  g_swap_out, eax
        mov  g_swap_rec, esi
        mov  eax, [esp + 0x34]              ; the cell
        mov  g_detail_cell, eax
        call st_detail_swap
        popad
        popfd
        jmp  dword ptr [g_detail_call]
    }
}

/* The carried-item draw's `call` of the world draw for a second or third baby: the sheet is the first argument,
   the cell the fourth; the record is the one the draw was entered for (g_carry_rec). */
static __declspec(naked) void st_carry_extra_stub(void) {
    __asm {
        pushfd
        pushad
        mov  eax, [esp + 0x24]
        mov  g_extra_ret, eax
        lea  eax, [esp + 0x28]
        mov  g_swap_out, eax
        mov  eax, [esp + 0x34]
        mov  g_detail_cell, eax
        call st_carry_extra_swap
        popad
        popfd
        jmp  dword ptr [g_world_draw]
    }
}

static int g_drawn;

/* The `call` of `target` at `va` (its stock bytes into `stock`), pointed at `stub`. */
static void st_call_site(vvfp_site_write *w, unsigned char *stock, unsigned int va, unsigned int target,
                         const void *stub) {
    unsigned int rel = target - (va + 5u);
    stock[0] = 0xE8;
    memcpy(stock + 1, &rel, 4);
    vvfp_site_branch(w, va, 5, stock, 0xE8, stub);
}

/* The Details parents' four draws (none in a game that draws no parents).  The number of sites added. */
static int st_parent_sites(const st_draws *draws, vvfp_site_write *w, unsigned char (*stock)[5]) {
    int i;
    if (draws->parent_draw == 0) {
        return 0;
    }
    g_parent_draw = draws->parent_draw;
    for (i = 0; i < 4; ++i) {
        st_call_site(&w[i], stock[i], draws->parent_sites[i], draws->parent_draw, (const void *)st_parent_stub);
    }
    return 4;
}

/* The held baby: the carried-item draw's entry and the Details figures' draws of cell 3.  The number of sites
   added. */
static int st_baby_sites(const st_draws *draws, vvfp_site_write *w, unsigned char (*stock)[5]) {
    static const unsigned char CARRY_STOCK[5] = { 0x8B, 0x44, 0x24, 0x04, 0x56 };  /* mov eax, [esp+4]; push esi */
    int i, n = 1, m = 0;
    g_carry_resume = draws->carry_entry + 5u;
    g_carry_after = (unsigned int)(UINT_PTR)st_carry_after_stub;
    g_detail_call = draws->detail_draw;
    g_world_draw = draws->carry_draw;
    vvfp_site_branch(&w[0], draws->carry_entry, 5, CARRY_STOCK, 0xE9, (const void *)st_carry_entry_stub);
    for (i = 0; i < 6 && draws->detail_sites[i] != 0; ++i, ++n) {
        st_call_site(&w[n], stock[m++], draws->detail_sites[i], draws->detail_draw, (const void *)st_detail_stub);
    }
    /* The second and third babies' calls of the world draw in the carried-item draw. */
    for (i = 0; i < 2 && draws->carry_extra[i] != 0; ++i, ++n) {
        st_call_site(&w[n], stock[m++], draws->carry_extra[i], draws->carry_draw, (const void *)st_carry_extra_stub);
    }
    return n;
}

/* Every site must hold the game's own bytes; then all of a game's sites are written, or none. */
static void st_install_draws(const st_draws *draws) {
    static const unsigned char VILLAGE_STOCK[5] = { 0xDB, 0x44, 0x24, 0x08, 0x53 };
    static const unsigned char THUNK_STOCK[7] = { 0x8B, 0x09, 0xE9, 0xE9, 0xF3, 0xFF, 0xFF };
    vvfp_site_write w[17];
    unsigned char stock[16][5];
    int i, n;
    g_draws = draws;
    if (draws == &VV3_DRAWS) {
        vvfp_site_branch(&w[0], VV3_VILLAGE_DRAW, 5, VILLAGE_STOCK, 0xE9, (const void *)st_vv3_village_stub);
        vvfp_site_branch(&w[1], VV3_DRAW_THUNK, 7, THUNK_STOCK, 0xE9, (const void *)st_vv3_thunk_stub);
        n = 2 + st_parent_sites(draws, w + 2, stock);
        n += st_baby_sites(draws, w + n, stock + 4);
        g_drawn = vvfp_install_sites(w, n);
        return;
    }
    g_fetch_head = draws->head_fetch;
    g_fetch_body = draws->body_fetch;
    for (i = 0; i < 6; ++i) {
        unsigned int va = i < 3 ? draws->head_sites[i] : draws->body_sites[i - 3];
        unsigned int rel = (i < 3 ? draws->head_fetch : draws->body_fetch) - (va + 5u);
        stock[i][0] = 0xE8;
        memcpy(stock[i] + 1, &rel, 4);
        vvfp_site_branch(&w[i], va, 5, stock[i], 0xE8, (const void *)(i < 3 ? st_head_stub : st_body_stub));
    }
    /* The held babies: the carried-item draw's entry, the Details figures' six draws of cell 3 and the carried-item
       draw's calls for the second and third babies. */
    (void)st_baby_sites(draws, w + 6, stock + 6);         /* w[6..14], stock[6..13] */
    /* The memorial list's figures: its head and body fetches. */
    st_call_site(&w[15], stock[14], draws->grave_head, draws->head_fetch, (const void *)st_grave_head_stub);
    st_call_site(&w[16], stock[15], draws->grave_body, draws->body_fetch, (const void *)st_grave_body_stub);
    g_drawn = vvfp_install_sites(w, 17);
}

/* ---- A New Home and The Lost Children -------------------------------------------------------------

   THE SHEETS.  The game object keeps its villager sheets (VV1 built at 0x43C099..0x43C1CE, VV2 at
   0x44C264..0x44C40D): each sex's heads (one file; The Lost Children also old heads), bodies (files 2 x 2,
   VV2 2 x 3) and actions (1 x 2, VV2 1 x 3).  A tone's copy is built by the game's own allocator and sheet
   constructors with the same arguments, under "vvfp_skin_<NN>_<the name>" (st_toned_sheet).  In A New Home
   the grey heads of "VVFP VV1 Grey Hair.dll" are villager sheets too: "vvfp_skin_<NN>_vvfp_grey_<sex>_
   heads.png", the copy of that DLL's own grey sheet.

   THE SITES.  Every villager is drawn by one of two engine routines (VV1 0x408AF0 through the thunk
   0x409410 and 0x408740 through 0x4093C0; VV2 0x408CF0 through 0x409600 and 0x408940 through 0x4095B0),
   their sprite the first argument.  The site is each routine's THIRD instruction (+7, `xor eax, eax`
   ...): "VVFP VV1 Grey Hair.dll" owns the first two of the VV1 pair (it puts its grey sheet in the place
   of a young head there, and goes on at +7), the Origins mask hooks own the thunks (they compare the
   sprite with the game's own head sheets, then call the routine: the sprite they see is still the game's
   own), so nothing either does is touched, and either may be in the game or not, started before or after.
   At +7 the sprite is changed for the tone's copy when it is one of the villager sheets.

   THE VILLAGER.  The thunks and the hooks keep the caller's ESI, EDI and EBP, so at +7 they are the draw
   routine's own -- ESI the game object in all of them -- and the return address says which routine it is
   (the caller of the routine, or, when the call is from a hook of a patch's own code, the first of the
   draw routines' addresses above it on the stack):
     * the Villager Details portrait and a dialog's figure (VV1 0x437340, 0x4375F0; VV2 0x445540, 0x445850,
       0x445950): EDI the villager's record;
     * the village (VV1 0x437790, VV2 0x445B50): EDI the loop's count, the record the one numbered
       [gameobj + order + EDI * 4];
     * the map (VV1 0x4388E0: EBP the loop's pointer into that order; VV2 0x4478E0: EBP the count).
   Nothing else is a villager: a caller outside them (another companion's own draw, the Change Appearance
   picker) keeps the game's own sheet, and so does a mask, a shadow or any other sheet. */

static const st_draws VV1_DRAWS = { 0x44AF03u, 0x40A0F0u, 0x40A070u, 0u, 0u, { 0 }, 0x34u, 0 };
static const st_draws VV2_DRAWS = {
    0x467F83u, 0x40A2F0u, 0x40A270u, 0u, 0u, { 0 }, 0x34u, 0, 0u, 0u, { 0u, 0u, 0u }, { 0u, 0u, 0u }, 0u, 0u, 0u, 0u, { 0 },
    0u, 0u, 0u, 0x4095D0u, { 0x4458B6u, 0x4458DFu, 0x44590Du, 0x44593Bu }, 1, { 0x5B0u, 0x5B4u, 0x5B8u, 0x5BCu },
};

#define ST_GREY_FEMALE 6                /* A New Home: Grey Hair's two sheets, numbered after the game's six */
#define ST_GREY_MALE 7

static const st_old_draws VV1_OLD = {
    0x48B614u, 0x3DBDCu,
    { 0x3DFF4u, 0x3DFE4u, 0x3DFECu, 0x3DFF8u, 0x3DFE8u, 0x3DFF0u, 0u, 0u },
    { "female_heads.png", "female_bodies", "female_actions", "male_heads.png", "male_bodies", "male_actions",
      "vvfp_grey_female_heads.png", "vvfp_grey_male_heads.png" },
    { { 0, 0, 7, 20 }, { 2, 2, 32, 20 }, { 1, 2, 9, 20 }, { 0, 0, 7, 20 }, { 2, 2, 32, 20 }, { 1, 2, 9, 20 },
      { 0, 0, 7, 20 }, { 0, 0, 7, 20 } },
    { 0x408AF7u, 0x408747u }, 0x456580u,
    { { 0x437340u, 0x437790u, ST_AT_RECORD_EDI }, { 0x437790u, 0x4388E0u, ST_AT_INDEX_EDI },
      { 0x4388E0u, 0x4392D0u, ST_AT_POINTER_EBP } },
    /* carrying.png 15 x 1 (built at 0x43C26E); the village's items through 0x4093D0 -> 0x4087B0, the Details
       portrait's babies (0x437565..0x4375D9) and the map's items through 0x409420 -> 0x408BA0. */
    0x3E000u, { 15u, 1u }, { 0x4087B0u, 0x408BA0u },
    /* the portrait's babies drawn at 0x437582, 0x4375AE, 0x4375D9, the map's at 0x438FA6; the litter +0x35C (2 or 3
       for twins, triplets) */
    { 0x437587u, 0x4375B3u, 0x4375DEu }, 0x438FABu, 0x35Cu,
};
static const st_old_draws VV2_OLD = {
    0x499F24u, 0xE57090u,
    { 0xE574A8u, 0xE574B0u, 0xE57498u, 0xE574A0u, 0xE574ACu, 0xE574B4u, 0xE5749Cu, 0xE574A4u },
    { "female_heads.png", "female_heads_old.png", "female_bodies", "female_actions", "male_heads.png",
      "male_heads_old.png", "male_bodies", "male_actions" },
    { { 0, 0, 7, 30 }, { 0, 0, 7, 30 }, { 2, 3, 32, 30 }, { 1, 3, 9, 30 }, { 0, 0, 7, 30 }, { 0, 0, 7, 30 },
      { 2, 3, 32, 30 }, { 1, 3, 9, 30 } },
    { 0x408CF7u, 0x408947u }, 0x473C40u,
    { { 0x445540u, 0x445B50u, ST_AT_RECORD_EDI }, { 0x445B50u, 0x4478E0u, ST_AT_INDEX_EDI },
      { 0x4478E0u, 0x4490C0u, ST_AT_INDEX_EBP } },
    /* carrying.png 13 x 2 (built at 0x44C4E4); the village's items through 0x4095C0 -> 0x4089B0, the Details
       portrait's babies (0x4457C9..0x445840) and the map's items through 0x409610 -> 0x408DA0. */
    0xE574BCu, { 13u, 2u }, { 0x4089B0u, 0x408DA0u },
    /* the portrait's babies drawn at 0x4457E5, 0x445813, 0x445840, the map's at 0x4485FC; the litter +0x544 */
    { 0x4457EAu, 0x445818u, 0x445845u }, 0x448601u, 0x544u,
};

#define ST_OLD_SCAN 16                  /* how far above a hook's call the draw routine's return is looked for */
static unsigned int g_image_end;
static unsigned int g_old_resume[2];
static int g_grey_state;                /* 0 not looked for, 1 found, -1 not in the game */
static vv1_grey_hair_sheet_for_fn g_grey_for;

static const st_routine *st_old_routine(unsigned int at) {
    int i;
    for (i = 0; i < 3; ++i) {
        if (at >= g_old->routines[i].lo && at < g_old->routines[i].hi) {
            return &g_old->routines[i];
        }
    }
    return NULL;
}

/* The villager a draw at +7 is for (`f` as st_old_swap's), or NULL. */
static const unsigned char *st_old_villager(const unsigned int *f, const unsigned char *game) {
    const unsigned int stride = LAYOUT[g_game].stride;
    const unsigned char *order = game + g_old->order;
    const st_routine *r = st_old_routine(f[13]);
    unsigned int n, offset;
    int i;
    if (r == NULL) {
        if (f[13] < g_old->text_end || f[13] >= g_image_end) {
            return NULL;                    /* the game's own code elsewhere, or another module */
        }
        for (i = 14; i < 14 + ST_OLD_SCAN && r == NULL; ++i) {
            r = st_old_routine(f[i]);
        }
        if (r == NULL) {
            return NULL;
        }
    }
    switch (r->where) {
    case ST_AT_RECORD_EDI:
        offset = f[0] - (unsigned int)(UINT_PTR)game;
        if (f[0] < (unsigned int)(UINT_PTR)game || offset % stride != 0 || offset / stride >= 256u) {
            return NULL;
        }
        return game + offset;
    case ST_AT_INDEX_EDI:
    case ST_AT_INDEX_EBP:
        n = r->where == ST_AT_INDEX_EDI ? f[0] : f[2];
        if (n >= 256u) {
            return NULL;
        }
        n = *(const unsigned int *)(order + 4u * n);
        break;
    default:
        offset = f[2] - (unsigned int)(UINT_PTR)order;
        if (f[2] < (unsigned int)(UINT_PTR)order || offset % 4u != 0 || offset / 4u >= 256u) {
            return NULL;
        }
        n = *(const unsigned int *)(order + offset);
        break;
    }
    return n < 256u ? game + n * stride : NULL;
}

/* Grey Hair's sheet for this villager of the sex whose young heads are `young` (`young` itself when not grey). */
static void *st_grey_for(const unsigned char *game, const unsigned char *record, void *young) {
    if (g_grey_state == 0) {
        HMODULE grey = GetModuleHandleA(VV1_GREY_HAIR_DLL);
        g_grey_for = grey != NULL ? (vv1_grey_hair_sheet_for_fn)GetProcAddress(grey, VV1_GREY_HAIR_SHEET_FOR) : NULL;
        g_grey_state = g_grey_for != NULL ? 1 : -1;
    }
    return g_grey_state == 1 && young != NULL ? g_grey_for(game, record, young) : young;
}

/* `f`: the stub's pushad (f[0] EDI, f[1] ESI, f[2] EBP ... f[7] EAX), the flags (f[8]), the routine's 0x10
   bytes of locals (f[9..12]), its return address (f[13]) and its arguments (f[14] the sprite). */
/* The villager sheet `sprite` drawn for `record` in `tone`'s copy (A New Home: Grey Hair's grey heads of that
   villager too), or NULL for the game's own. */
static void *st_old_toned(const unsigned char *game, const unsigned char *record, void *sprite, int tone) {
    int k;
    if (tone == 0 || sprite == NULL) {
        return NULL;
    }
    for (k = 0; k < ST_SHEETS && (g_old->slot[k] == 0 || st_own_sheet(k) != sprite); ++k) {
    }
    if (k == ST_SHEETS) {                   /* A New Home: Grey Hair's grey heads of this villager? */
        void *woman = st_own_sheet(0), *man = st_own_sheet(3);
        if (g_game != 1 || record == NULL) {
            return NULL;
        }
        if (woman != sprite && st_grey_for(game, record, woman) == sprite) {
            k = ST_GREY_FEMALE;
        } else if (man != sprite && st_grey_for(game, record, man) == sprite) {
            k = ST_GREY_MALE;
        } else {
            return NULL;
        }
    }
    return st_toned_sheet(tone, k);
}

/* The villager whose babies are being drawn, and how many of them were drawn since the villager was (the
   village and the map draw a carrier's babies one after another, the first first, right with the carrier). */
static const unsigned char *g_old_babies_of;
static int g_old_babies;

static void __cdecl st_old_swap(unsigned int *f) {
    const unsigned char *game = (const unsigned char *)(UINT_PTR)*(const unsigned int *)(UINT_PTR)g_old->pool;
    const unsigned char *record;
    void *sprite = (void *)(UINT_PTR)f[14], *sheet;
    int k;
    if (game == NULL || sprite == NULL || f[1] != (unsigned int)(UINT_PTR)game) {
        return;
    }
    for (k = 0; k < ST_SHEETS && (g_old->slot[k] == 0 || st_own_sheet(k) != sprite); ++k) {
    }
    if (k == ST_SHEETS && g_game != 1) {
        return;                             /* not a villager sheet */
    }
    record = st_old_villager(f, game);
    if (record == NULL) {
        return;
    }
    g_old_babies_of = record;               /* a villager drawn: any babies drawn after are theirs, the first first */
    g_old_babies = 0;
    sheet = st_old_toned(game, record, sprite, st_drawn_tone(st_value(record)));
    if (sheet != NULL) {
        f[14] = (unsigned int)(UINT_PTR)sheet;
    }
}

/* +7 of each engine draw: its own next three instructions after the look (8 bytes, flags as `xor` sets them). */
static __declspec(naked) void st_old_stub_0(void) {
    __asm {
        pushfd
        pushad
        push esp
        call st_old_swap
        add  esp, 4
        popad
        popfd
        xor  eax, eax
        push esi
        push edi
        mov  edi, dword ptr [esp + 0x1C]
        jmp  dword ptr [g_old_resume]
    }
}

static __declspec(naked) void st_old_stub_1(void) {
    __asm {
        pushfd
        pushad
        push esp
        call st_old_swap
        add  esp, 4
        popad
        popfd
        xor  eax, eax
        push esi
        push edi
        mov  edi, dword ptr [esp + 0x1C]
        jmp  dword ptr [g_old_resume + 4]
    }
}

/* THE HELD BABY in the older two: the carried item is drawn by the engine's cell draws (VV1 0x4087B0 and the scaled
   0x408BA0; VV2 0x4089B0 and 0x408DA0: thiscall (sprite, x, y, cell, ...)), reached through their thunks from the
   same three routines as the villager (the Details portrait's babies, the village's carried items and the map's),
   with the same registers.  The site is each draw's entry, `sub esp, 0x10; xor eax, eax`: the stub runs the `sub`
   first, so its frame is the +7 sites' own (st_old_swap's `f`, the cell at f[17]).  "VVFP Golden Mushroom.dll"
   owns the thunk 0x4093D0 in front of A New Home's first; it reaches the entry with the caller's return and
   registers, or draws its own picture instead.  Only cell 3 of the game's own carrying sheet is changed. */
static unsigned int g_cell_resume[2];

static void __cdecl st_old_cell(unsigned int *f) {
    const unsigned char *game = (const unsigned char *)(UINT_PTR)*(const unsigned int *)(UINT_PTR)g_old->pool;
    void *sprite = (void *)(UINT_PTR)f[14], *sheet;
    const unsigned char *record;
    int i, k = -1, litter;
    if (game == NULL || sprite == NULL || f[17] != ST_BABY_CELL || f[1] != (unsigned int)(UINT_PTR)game
        || sprite != st_own_sheet(ST_CARRY)) {
        return;
    }
    record = st_old_villager(f, game);
    if (record == NULL) {
        return;
    }
    /* Which of the babies: the Details portrait's three draws by their return; elsewhere the next one of this
       carrier's, counted from the carrier's own draw and held to the number of babies held. */
    for (i = 0; i < 3; ++i) {
        if (f[13] == g_old->baby_rets[i]) {
            k = i;
        }
    }
    if (f[13] == g_old->map_ret) {
        k = 0;                              /* the map draws the one baby */
    }
    if (k < 0) {
        if (record != g_old_babies_of) {
            g_old_babies_of = record;
            g_old_babies = 0;
        }
        litter = *(const int *)(record + g_old->litter);
        litter = litter < 1 ? 1 : litter > 3 ? 3 : litter;
        k = g_old_babies++ % litter;
    }
    sheet = st_carry_sheet_k(record, k);
    if (sheet != NULL) {
        f[14] = (unsigned int)(UINT_PTR)sheet;
    }
}

static __declspec(naked) void st_cell_stub_0(void) {
    __asm {
        sub  esp, 0x10
        pushfd
        pushad
        push esp
        call st_old_cell
        add  esp, 4
        popad
        popfd
        xor  eax, eax
        jmp  dword ptr [g_cell_resume]
    }
}

static __declspec(naked) void st_cell_stub_1(void) {
    __asm {
        sub  esp, 0x10
        pushfd
        pushad
        push esp
        call st_old_cell
        add  esp, 4
        popad
        popfd
        xor  eax, eax
        jmp  dword ptr [g_cell_resume + 4]
    }
}

static void st_install_old(const st_draws *draws, const st_old_draws *old) {
    static const unsigned char ENGINE_STOCK[8] = { 0x33, 0xC0, 0x56, 0x57, 0x8B, 0x7C, 0x24, 0x1C };
    static const unsigned char CELL_STOCK[5] = { 0x83, 0xEC, 0x10, 0x33, 0xC0 };     /* sub esp, 0x10; xor eax, eax */
    static const char PNG[] = ".png";
    static const char CARRYING[] = "carrying.png";
    const IMAGE_DOS_HEADER *dos = (const IMAGE_DOS_HEADER *)(UINT_PTR)0x400000u;
    const IMAGE_NT_HEADERS32 *nt = (const IMAGE_NT_HEADERS32 *)(UINT_PTR)(0x400000u + (unsigned int)dos->e_lfanew);
    vvfp_site_write w[8];
    unsigned char stock[4][5];
    int k;
    g_draws = draws;
    g_old = old;
    g_image_end = 0x400000u + nt->OptionalHeader.SizeOfImage;
    for (k = 0; k < ST_SHEETS; ++k) {
        g_old_desc[k][1] = (unsigned int)(UINT_PTR)old->name[k];
        g_old_desc[k][2] = old->grid[k][2];
        g_old_desc[k][3] = old->grid[k][3];
        g_old_desc[k][4] = (unsigned int)(UINT_PTR)PNG;
        g_old_desc[k][5] = old->grid[k][0];
        g_old_desc[k][6] = old->grid[k][1];
    }
    g_old_desc[ST_CARRY][1] = (unsigned int)(UINT_PTR)CARRYING;
    g_old_desc[ST_CARRY][2] = old->carry_grid[0];
    g_old_desc[ST_CARRY][3] = old->carry_grid[1];
    g_old_desc[ST_CARRY][4] = (unsigned int)(UINT_PTR)PNG;
    for (k = 0; k < 2; ++k) {
        g_old_resume[k] = old->engine[k] + 8u;
        g_cell_resume[k] = old->cell_draws[k] + 5u;
    }
    vvfp_site_branch(&w[0], old->engine[0], 8, ENGINE_STOCK, 0xE9, (const void *)st_old_stub_0);
    vvfp_site_branch(&w[1], old->engine[1], 8, ENGINE_STOCK, 0xE9, (const void *)st_old_stub_1);
    vvfp_site_branch(&w[2], old->cell_draws[0], 5, CELL_STOCK, 0xE9, (const void *)st_cell_stub_0);
    vvfp_site_branch(&w[3], old->cell_draws[1], 5, CELL_STOCK, 0xE9, (const void *)st_cell_stub_1);
    g_drawn = vvfp_install_sites(w, 4 + st_parent_sites(draws, w + 4, stock));
}
#else
static int g_drawn;
/* The harness keeps no Revive snapshots: no last known tone (VvfpSkinToneGive then asks the departed file only). */
static int st_gone_tone(const char *name, int age, int head, int body) {
    (void)name; (void)age; (void)head; (void)body;
    return 0;
}
#endif

/* ---- exports ---------------------------------------------------------------------------------------- */

#ifndef VVFP_SKIN_TONE_HARNESS
/* The Twins and triplets sliders the patcher wrote (VVFP_SKIN_TONE_TWINS_FILE beside the companions); missing or
   unreadable: 100 0 0, every extra baby the first baby's tone.  Only the first 31 bytes are read. */
static void st_read_twins(void) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    char text[32];
    DWORD got = 0;
    HANDLE file;
    if (vvfp_patcher_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, VVFP_SKIN_TONE_TWINS_FILE) == 0) {
        return;
    }
    file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return;
    }
    if (!ReadFile(file, text, (DWORD)(sizeof text - 1), &got, NULL)) {
        got = 0;
    }
    CloseHandle(file);
    (void)vvfp_skin_tone_twins_parse(text, got, g_twins);
}
#endif

/* Called once at game start by "VVFP Startup.dll", outside DllMain. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)shipped;
    if (g_game != 0 || game < 1 || game > 5) {
        return;
    }
    g_game = game;
#ifndef VVFP_SKIN_TONE_HARNESS
    /* "0".."10" (read as tenths: 0..100); anything else is no preference. */
    g_preferred = (int)(vvfp_read_tenths(VVFP_SKIN_TONE_CHOICE_FILE, 0u, 0u, VVFP_SKIN_TONE_GAMES_OWN * 10u) / 10u);
    if (!vvfp_skin_tone_is(g_preferred)) {
        g_preferred = 0;
    }
    /* "0".."100" percent; missing or anything else: 0, off. */
    g_random_percent = vvfp_read_tenths(VVFP_SKIN_TONE_RANDOM_FILE, 0u, 0u, 1000u) / 10u;
    st_read_twins();
    if (game == 1) {
        st_install_old(&VV1_DRAWS, &VV1_OLD);
    } else if (game == 2) {
        st_install_old(&VV2_DRAWS, &VV2_OLD);
    } else if (game == 3) {
        st_install_draws(&VV3_DRAWS);
    } else if (game == 4) {
        st_install_draws(&VV4_DRAWS);
    } else if (game == 5) {
        st_install_draws(&VV5_DRAWS);
    }
#endif
}

/* A NEW HOME'S SHOW PARENTS ("VVFP VV1 Parentage.dll") draws on the Details portrait from its own code, which
   the draws above do not see.  The sheet to draw the villager in `record` from instead of the game's
   villager sheet `sheet` (Grey Hair's grey heads included): the tone's copy, or `sheet` itself. */
void *__stdcall VvfpSkinToneSheetFor(int game, const void *record, void *sheet) {
#ifndef VVFP_SKIN_TONE_HARNESS
    const unsigned char *obj;
    void *toned;
    if (game != g_game || g_game == 0 || g_old == NULL || !g_drawn || record == NULL || sheet == NULL) {
        return sheet;
    }
    obj = (const unsigned char *)(UINT_PTR)*(const unsigned int *)(UINT_PTR)g_old->pool;
    toned = obj != NULL ? st_old_toned(obj, (const unsigned char *)record, sheet,
                                       st_drawn_tone(st_value((const unsigned char *)record)))
                        : NULL;
    return toned != NULL ? toned : sheet;
#else
    (void)game;
    (void)record;
    return sheet;
#endif
}

/* ...and a parent's figure: the parent called `name` with that head and body (as the child's parentage keeps
   them) -- the living villager of that name, or the departed one (the departed file, else their Revive
   snapshot) -- drawn from the
   game's villager sheet `sheet`: that parent's tone's copy, or `sheet` itself. */
void *__stdcall VvfpSkinToneParentSheet(int game, const char *name, int head, int body, void *sheet) {
#ifndef VVFP_SKIN_TONE_HARNESS
    void *toned = NULL;
    int k, tone;
    if (game != g_game || g_game == 0 || !g_drawn || name == NULL || sheet == NULL) {
        return sheet;
    }
    k = st_sheet_number(sheet);
    tone = k >= 0 ? st_parent_tone(name, head, body) : 0;
    if (tone != 0) {
        toned = st_toned_sheet(tone, k);
    }
    return toned != NULL ? toned : sheet;
#else
    (void)game;
    (void)name;
    (void)head;
    (void)body;
    return sheet;
#endif
}

/* 1 when this DLL keeps `game`'s tones. */
int __stdcall VvfpSkinToneInstalled(int game) {
    return g_game != 0 && game == g_game;
}

/* 1 when `game`'s head and body draws follow the tone (the draws above are in); otherwise every villager
   is drawn with the game's own art and the Change Appearance windows do not offer the row. */
int __stdcall VvfpSkinToneDrawn(int game) {
    return g_game != 0 && game == g_game && g_drawn;
}

int __stdcall VvfpSkinToneCount(void) {
    return VVFP_SKIN_TONE_COUNT;
}

/* The tone the villager in `record` is drawn with: 1..COUNT, or 0 for the game's own art (chosen, or the
   village not known yet).  A villager with no tone is given one first. */
int __stdcall VvfpSkinToneGet(int game, const void *record) {
    if (game != g_game || g_game == 0) {
        return 0;
    }
    return st_drawn_tone(st_value((const unsigned char *)record));
}

/* The record's number when it is a held villager of the village on screen, else -1. */
static int st_at(const unsigned char *record) {
    int i;
    if (record == NULL || !hl_sync()) {
        return -1;
    }
    i = hl_index(record);
    return i >= 0 && g_roster[i] != 0 && g_roster[i] == hl_identity(record) ? i : -1;
}

/* THE REVIVE SNAPSHOT'S READ: what is kept for the villager in `record`, as one number to hand back to
   VvfpSkinToneGive -- the tone (0 none, 1..COUNT, 15 the game's own, chosen) in the low byte and the birth
   tone (0 none, 1..COUNT) in the next -- without giving anyone a tone. */
int __stdcall VvfpSkinToneOf(int game, const void *record) {
    int i;
    if (game != g_game || g_game == 0) {
        return 0;
    }
    i = st_at((const unsigned char *)record);
    return i < 0 ? 0 : ST_TONE(g_look[i]) | ((int)g_second[i] << 8);
}

/* THE LOGS' READ (the owner, 2026-12-03: "record skin tone in all logs"): the tone a log record names for the
   villager in `record` -- 1..COUNT, or 15 for Default/Base Game -- or 0 when there is nothing to name: the draws
   are not in (the row is off, or this is another game), `record` is no villager held here, or no tone is kept.
   A villager the store already holds is answered at once, as kept (one whose record the game has just cleared
   at a death is still known by the roster of a moment ago).  Anyone else -- a newborn, a newcomer, a villager
   just renamed -- is looked at again now, and given a tone by the rules at the top if they have none, exactly
   as the next draw would give it: a log never names a tone the village does not draw. */
int __stdcall VvfpSkinToneLogged(int game, const void *record) {
    const unsigned char *r = (const unsigned char *)record;
    int i, tone;
    if (game != g_game || g_game == 0 || !g_drawn || r == NULL) {
        return 0;
    }
    if (g_have_roster) {
        i = hl_index(r);
        if (i >= 0 && g_roster[i] != 0 && g_roster[i] == hl_identity(r) && st_known_tone(g_look[i]) != 0) {
            return st_known_tone(g_look[i]);
        }
    }
    g_sync_tick = GetTickCount() - HL_SYNC_MS;      /* look at the village now, not a moment ago */
    g_give_tried = 0;
    tone = st_known_tone(st_value(r));
    return tone;
}

/* The birth tone of the villager in `record`: 1..COUNT, or 0 for none kept. */
int __stdcall VvfpSkinToneBirth(int game, const void *record) {
    int i;
    if (game != g_game || g_game == 0) {
        return 0;
    }
    i = st_at((const unsigned char *)record);
    return i >= 0 && vvfp_skin_tone_is(g_second[i]) ? (int)g_second[i] : 0;
}

/* Keep `tone` for the villager in `record`; `birth` not 0: that birth tone too (0: the one kept stays, and
   a villager with none gets `tone` when it is a tone).  1 when the file says so; otherwise nothing changed. */
static int st_keep(const unsigned char *record, int tone, int birth) {
    unsigned char value = st_value(record), was;
    int i = st_at(record);
    if (i < 0) {
        return 0;
    }
    was = g_second[i];
    if (birth != 0) {
        g_second[i] = (unsigned char)birth;
    } else if (was == 0 && vvfp_skin_tone_is(tone)) {
        g_second[i] = (unsigned char)tone;
    }
    if (!hl_set(record, (int)((value & 0xF0u) | (unsigned int)tone))) {
        g_second[i] = was;                      /* memory never says what the file does not */
        return 0;
    }
    return 1;
}

/* THE REVIVE SNAPSHOT'S WRITE, and a tone given from outside: keep what VvfpSkinToneOf returned -- the
   tone (1..COUNT or 15) in the low byte, the birth tone (0: not known) in the next -- for the villager
   in `record`, with no log record (nothing was changed by the player).  1 when the file says so.
   Revive brings a villager back through here: when the departed file gives the record's name, head and body a
   tone, that tone is kept instead (the birth tone given stays; with none, the departed entry's).
   A tone of 0 (a snapshot that kept none: the owner, "everyone gets whatever skin tone they're set to") is
   never left untoned: the departed file's tone, else the last tone a Revive snapshot of that name and looks
   kept, else one rolled as a randomly made villager's. */
int __stdcall VvfpSkinToneGive(int game, const void *record, int kept) {
    int tone = kept & 0xFF, birth = (kept >> 8) & 0xFF;
    const st_departed *chosen;
    char name[ST_DEPARTED_NAME];
    const unsigned char *r = (const unsigned char *)record;
    unsigned int k, bytes;
    if (game != g_game || g_game == 0 || record == NULL || (tone != 0 && !st_tone_ok(tone))
        || (birth != 0 && !vvfp_skin_tone_is(birth)) || (kept & ~0xFFFF) != 0 || (tone == 0 && birth != 0)) {
        return 0;
    }
    bytes = LAYOUT[g_game].name_bytes < (unsigned int)ST_DEPARTED_NAME ? LAYOUT[g_game].name_bytes
                                                                       : (unsigned int)ST_DEPARTED_NAME - 1u;
    for (k = 0; k < bytes && r[LAYOUT[g_game].name + k] != 0; ++k) {
        name[k] = (char)r[LAYOUT[g_game].name + k];
    }
    name[k] = '\0';
    chosen = st_departed_entry(name, -1, *(const int *)(r + VV_SEX_LAYOUT[g_game].head),
                               *(const int *)(r + VV_SEX_LAYOUT[g_game].body));
    if (chosen != NULL) {
        tone = chosen->tone;
        if (birth == 0 && chosen->birth >= 1 && chosen->birth <= VVFP_SKIN_TONE_COUNT) {
            birth = chosen->birth;
        }
    }
    if (tone == 0) {
        tone = st_gone_tone(name, -1, *(const int *)(r + VV_SEX_LAYOUT[g_game].head),
                            *(const int *)(r + VV_SEX_LAYOUT[g_game].body));
    }
    if (tone == 0) {
        tone = st_random_tone();
    }
    return st_keep(r, tone, birth);
}

/* Change Appearance: keep `tone` (1..COUNT, or 15 for the game's own art) and log the change.  1 when the
   file says so. */
int __stdcall VvfpSkinToneSet(int game, const void *record, int tone) {
    int was;
    if (game != g_game || g_game == 0 || record == NULL || !st_tone_ok(tone)) {
        return 0;
    }
    was = ST_TONE(st_value((const unsigned char *)record));
    if (!st_keep((const unsigned char *)record, tone, 0)) {
        return 0;
    }
    st_log_change((const unsigned char *)record, was, tone);
    return 1;
}

/* Change Appearance's "Reset to birth tone": the villager's birth tone again, logged like any change.
   1 when the file says so; 0 when no birth tone is kept. */
int __stdcall VvfpSkinToneReset(int game, const void *record) {
    int birth = VvfpSkinToneBirth(game, record);
    return birth != 0 && VvfpSkinToneSet(game, record, birth);
}

/* Change Appearance for All: every tone in ONE write; 1 when the file says so for all of them.  A villager
   with no birth tone yet gets the tone given, as VvfpSkinToneSet does (st_keep), so "Reset to birth tone"
   has one to go back to. */
int __stdcall VvfpSkinToneSetMany(int game, const void *const *records, const int *tones, int count) {
    static int was[HL_MAX], values[HL_MAX];
    static unsigned char was_second[HL_MAX];
    int k;
    if (game != g_game || g_game == 0 || records == NULL || tones == NULL || count <= 0 || count > HL_MAX) {
        return 0;
    }
    for (k = 0; k < count; ++k) {
        unsigned char value;
        if (records[k] == NULL || !st_tone_ok(tones[k])) {
            return 0;
        }
        value = st_value((const unsigned char *)records[k]);
        was[k] = ST_TONE(value);
        values[k] = (int)((value & 0xF0u) | (unsigned int)tones[k]);
    }
    memcpy(was_second, g_second, sizeof was_second);
    for (k = 0; k < count; ++k) {
        int i = st_at((const unsigned char *)records[k]);
        if (i >= 0 && g_second[i] == 0 && vvfp_skin_tone_is(tones[k])) {
            g_second[i] = (unsigned char)tones[k];
        }
    }
    if (!hl_set_many((const unsigned char *const *)records, values, count)) {
        memcpy(g_second, was_second, sizeof was_second);  /* memory never says what the file does not */
        return 0;
    }
    for (k = 0; k < count; ++k) {
        st_log_change((const unsigned char *)records[k], was[k], tones[k]);
    }
    return 1;
}

/* A CONCEPTION: the baby's tone is rolled now, by the head rule on its parents' tones as they are now
   (`father` NULL: not known), and kept on the mother.  The held baby is drawn with it (VvfpSkinTonePending)
   and the newborn is given it unchanged.  The tone rolled, or 0 when it could not be kept. */
int __stdcall VvfpSkinToneConceived(int game, const void *mother, const void *father) {
    unsigned char value;
    int tone, father_tone;
    if (game != g_game || g_game == 0 || mother == NULL) {
        return 0;
    }
    value = st_value((const unsigned char *)mother);
    father_tone = father != NULL ? st_known_tone(st_value((const unsigned char *)father)) : 0;
    tone = st_newborn(father_tone, st_known_tone(value));
    if (!hl_set((const unsigned char *)mother, (int)((value & 0x0Fu) | ((unsigned int)tone << 4)))) {
        return 0;
    }
    /* Any second and third baby of this pregnancy: rolled now with the first (the babies file). */
    st_litter_roll((const unsigned char *)mother, tone, father_tone, st_known_tone(value));
    return tone;
}

/* The tone of the baby `mother` is carrying, as rolled at the conception: 1..COUNT, or 0 for none kept. */
int __stdcall VvfpSkinTonePending(int game, const void *mother) {
    int i, tone;
    if (game != g_game || g_game == 0 || mother == NULL || !hl_sync()) {
        return 0;
    }
    i = hl_index((const unsigned char *)mother);
    if (i < 0 || g_roster[i] == 0 || g_roster[i] != hl_identity((const unsigned char *)mother)) {
        return 0;
    }
    tone = ST_BABY(g_look[i]);
    return tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT ? tone : 0;
}

/* The tone kept on `mother` at the conception, Default/Base Game included: a tone, or 0 for none. */
static int st_promised(const void *mother) {
    int i;
    if (mother == NULL || !hl_sync()) {
        return 0;
    }
    i = hl_index((const unsigned char *)mother);
    if (i < 0 || g_roster[i] == 0 || g_roster[i] != hl_identity((const unsigned char *)mother)) {
        return 0;
    }
    return vvfp_skin_tone_is(ST_BABY(g_look[i])) ? ST_BABY(g_look[i]) : 0;
}

/* The tone the baby `carrier` holds is drawn with (st_held: chosen and kept the first time it is seen when
   no conception kept one): 1..COUNT, or 0 for the game's own art. */
int __stdcall VvfpSkinToneHeld(int game, const void *carrier) {
    if (game != g_game || g_game == 0) {
        return 0;
    }
    return st_held((const unsigned char *)carrier);
}

/* ...and of each of its babies: `k` 0 the first, 1 the second, 2 the third (the babies file). */
int __stdcall VvfpSkinToneHeldBaby(int game, const void *carrier, int k) {
    if (game != g_game || g_game == 0) {
        return 0;
    }
    return st_held_baby((const unsigned char *)carrier, k);
}

/* The tone of the living villager the record `r` names at `at` (a parent's name field), or 0. */
static int st_named_tone(const unsigned char *r, unsigned int at) {
    int i = st_names_parent(r, at) ? st_find_named(r + at) : -1;
    return i >= 0 ? st_known_tone(g_look[i]) : 0;
}

/* The tones an extra baby in `child` inherits from (0: not known): the parents its record names (the later four
   games), or, where no record names them (A New Home) or neither is in the village, the carrier's tone for both,
   as a newborn's with no promise kept. */
static void st_birth_parents(const unsigned char *child, const unsigned char *carrier, int *father, int *mother) {
    const st_layout *l = &LAYOUT[g_game];
    int i;
    *father = st_named_tone(child, l->father);
    *mother = st_named_tone(child, l->mother);
    if (*father == 0 && *mother == 0 && carrier != NULL) {
        i = hl_index(carrier);
        if (i >= 0 && g_roster[i] != 0 && g_roster[i] == hl_identity(carrier)) {
            *mother = st_known_tone(g_look[i]);
        }
    }
}

/* The births told at once (VvfpSkinToneBorn): the first baby of the latest delivery, by identity, and the twins
   outcome rolled with it for its second and third babies. */
static unsigned int g_born_first;
static int g_born_twins;
static st_litter g_born_litter;             /* the mother's babies-file entry for that delivery (id 0: none) */
static int g_born_extra;                    /* how many of its extra babies were given */

/* The babies-file entry of `mother` rolled for a first baby of tone `first`, into g_born_litter (or none). */
static void st_born_litter(const void *mother, int first) {
    const st_litter *e = mother != NULL ? st_litter_of(hl_identity((const unsigned char *)mother)) : NULL;
    g_born_litter.id = 0;
    g_born_extra = 0;
    if (e != NULL && first != 0 && e->first == first) {
        g_born_litter = *e;
    }
}

/* A BIRTH, told at once (A New Home's records name no parents, so there this is the only way a newborn
   inherits): the child gets the tone kept on `mother` at the conception; with none kept, the head rule on
   her tone alone.  `first` not NULL: a second or third baby, whose tone is the delivery's twins outcome's (rolled
   with the first baby, one for the whole delivery): the first baby's, its own by the newborn rule, or any tone.
   `last` not 0: the pregnancy is over and what was kept on the mother is cleared.  The tone given, or 0. */
int __stdcall VvfpSkinToneBorn(int game, const void *child, const void *mother, const void *first, int last) {
    unsigned char mine;
    int tone = 0, i, twins = 0;
    if (game != g_game || g_game == 0 || child == NULL || !hl_sync()) {
        return 0;
    }
    if (first != NULL) {
        int father_tone, mother_tone;
        tone = st_known_tone((unsigned char)(VvfpSkinToneOf(game, first) & 0xFF));
        if (g_born_first == 0 || g_born_first != hl_identity((const unsigned char *)first)) {
            g_born_first = hl_identity((const unsigned char *)first);    /* a first baby this DLL was not told of */
            st_born_litter(mother, tone);
            g_born_twins = g_born_litter.id != 0 ? g_born_litter.outcome : st_twins_roll();
        }
        if (tone != 0) {
            twins = g_born_twins;
            if (g_born_litter.id != 0 && g_born_extra < 2) {
                tone = g_born_litter.extra[g_born_extra++];     /* the tone this baby was held with */
            } else {
                st_birth_parents((const unsigned char *)child, (const unsigned char *)mother, &father_tone,
                                 &mother_tone);
                tone = st_extra_baby(twins, tone, father_tone, mother_tone);
            }
        }
    }
    if (tone == 0) {
        tone = st_promised(mother);
    }
    if (tone == 0) {
        unsigned char hers = 0;
        i = mother != NULL ? hl_index((const unsigned char *)mother) : -1;
        if (i >= 0 && g_roster[i] != 0 && g_roster[i] == hl_identity((const unsigned char *)mother)) {
            hers = g_look[i];
        }
        tone = st_newborn(0, st_known_tone(hers));
    }
    g_sync_tick = GetTickCount() - HL_SYNC_MS;  /* the newborn is in the village now */
    if (!hl_sync()) {
        return 0;
    }
    i = hl_index((const unsigned char *)child);
    mine = i >= 0 ? g_look[i] : 0;
    if (i < 0) {
        return 0;
    }
    g_second[i] = (unsigned char)tone;          /* born with it */
    if (!hl_set((const unsigned char *)child, (int)((mine & 0xF0u) | (unsigned int)tone))) {
        g_second[i] = 0;
        return 0;
    }
    if (first == NULL) {
        /* A first baby: the delivery's twins outcome is rolled now, one for all the babies that may follow, so the
           first baby's Birth record can name it too when the delivery is a multiple one. */
        g_born_first = hl_identity((const unsigned char *)child);
        st_born_litter(mother, tone);
        g_born_twins = g_born_litter.id != 0 ? g_born_litter.outcome : st_twins_roll();
        st_twin_note((const unsigned char *)child, g_born_twins | ST_TWIN_FIRST);
    } else if (twins != 0) {
        st_twin_note((const unsigned char *)first, twins | ST_TWIN_FIRST);
        st_twin_note((const unsigned char *)child, twins);
    }
    if (last && mother != NULL) {
        i = hl_index((const unsigned char *)mother);
        if (i >= 0 && ST_BABY(g_look[i]) != 0) {
            (void)hl_set((const unsigned char *)mother, (int)(g_look[i] & 0x0Fu));
        }
        st_litter_drop(hl_identity((const unsigned char *)mother));
    }
    return tone;
}

/* A randomly made villager's tone by the preferred-tone rule (skin_tone_rules.h), for the tests. */
int __stdcall VvfpSkinToneRandom(int game, int preferred, unsigned int r100, unsigned int rn) {
    return vvfp_skin_tone_random(game, preferred, r100, rn);
}

/* The preferred skin tone this DLL read at start: 0 none, else a tone (1..COUNT or 15). */
int __stdcall VvfpSkinTonePreferred(void) {
    return g_preferred;
}

/* The head rule itself (skin_tone_rules.h), for the tests and for anyone who rolls for themselves. */
int __stdcall VvfpSkinToneInherit(int game, int father, int mother, unsigned int r100, unsigned int r3,
                                  unsigned int rn) {
    return vvfp_skin_tone_inherit(game, father, mother, r100, r3, rn);
}

/* Random Inheritance's rule (skin_tone_rules.h vvfp_skin_tone_newborn), for the tests. */
int __stdcall VvfpSkinToneNewborn(int game, int father, int mother, unsigned int random_percent, unsigned int rr,
                                  unsigned int r100, unsigned int r3, unsigned int rn) {
    return vvfp_skin_tone_newborn(game, father, mother, random_percent, rr, r100, r3, rn);
}

/* Random Inheritance's chance this DLL read at start: 0 (off) to 100. */
int __stdcall VvfpSkinToneRandomPercent(void) {
    return (int)g_random_percent;
}

/* THE LOGS' TWINS LINE (the owner's rule that everything is logged): the twins outcome the baby in `record` was
   given by -- VVFP_SKIN_TONE_TWINS_SAME, _INHERIT or _RANDOM, with 0x10 added for a delivery's first baby, whose own
   tone it did not touch (the Birth record names it there only for a delivery of two or three) -- or 0: not a
   baby of a multiple birth seen just now, or the row is off. */
int __stdcall VvfpSkinToneTwins(int game, const void *record) {
    if (game != g_game || g_game == 0 || !g_drawn || record == NULL) {
        return 0;
    }
    return st_twin_noted((const unsigned char *)record);
}

/* The Twins and triplets rule itself (skin_tone_twins.h), for the tests. */
int __stdcall VvfpSkinToneTwinsOutcome(unsigned int same, unsigned int inherit, unsigned int random,
                                       unsigned int roll) {
    return vvfp_skin_tone_twins_outcome(same, inherit, random, roll);
}

int __stdcall VvfpSkinToneExtraBaby(int game, int outcome, int first, int father, int mother,
                                    unsigned int random_percent, unsigned int rr, unsigned int r100, unsigned int r3,
                                    unsigned int rn) {
    return vvfp_skin_tone_extra_baby(game, outcome, first, father, mother, random_percent, rr, r100, r3, rn);
}

/* The Twins and triplets sliders this DLL read at start, packed: same | inherit << 8 | random << 16. */
int __stdcall VvfpSkinToneTwinsWeights(void) {
    return (int)(g_twins[0] | (g_twins[1] << 8) | (g_twins[2] << 16));
}

/* A tone's name into `out` (at least 40 characters): "Copper", or "Default/Base Game" for the game's own art. */
void __stdcall VvfpSkinToneName(int tone, char *out) {
    if (out != NULL) {
        st_name(out, tone);
    }
}

int __stdcall VvfpVillagersRenamed(int game, int slot, int count, const void *const *records,
                                   const char *const *old_names) {
    int kept;
    if (game < 1 || game > 5 || game != g_game) {
        return 0;
    }
    kept = hl_renamed(slot, count, records, old_names, LAYOUT[game].stride, LAYOUT[game].name,
                      LAYOUT[game].name_bytes);
    st_babies_follow(slot);
    return kept;
}

int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    int kept;
    if (game < 1 || game > 5 || game != g_game || record == NULL || before == NULL) {
        return 0;
    }
    kept = hl_sex_changed(slot, (const unsigned char *)record, (const unsigned char *)before);
    st_babies_follow(slot);
    return kept;
}

#ifndef VVFP_SKIN_TONE_HARNESS
BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
#endif
