/* VVFP Custom Likes -- the player's own likes and dislikes, added to each game's own (Custom Stuff, all five
   games; the owner, 2026-11-19 and 2026-12-27).

   THE OWNER'S RULES.  "normal vanilla stuff = fallback. custom stuff = additions that should be treated like normal
   game additions, no special treatment. use outside files/dlls/sidecars etc to hold them."  And: "there should be an
   optional (effects) dropdown for each that allows players to give their custom like or dislike one of the vanilla
   like/dislike effects to it ... or nothing (purely cosmetic)".

   HOW THE GAMES KEEP THEM.  A villager has a list of likes and a list of dislikes: word numbers, -1 for an empty
   place (A New Home 4 places each, The Lost Children 62, the later three 3).  A number is a place in the game's own
   comma-separated word list.  The game acts on a word only by asking "is number N in this list" with a fixed N.

   WHAT THIS DOES.
     * THE STAND-IN.  A custom word is never a number of its own: no save ever holds a number its game does not
       know.  In the villager's list stands one of the game's own words: the one whose effect the player chose, so
       the game's own code gives the effect; or, for a purely cosmetic word, one of CARRIERS, which no code of any of
       the five games asks for (tests/test_custom_likes.py reads every such question in the stock executables).
       Which custom text the stand-in is shown as is kept in this companion's own per-save file.  Without this
       companion, or without its file, the villager has an ordinary like of the game's.
     * GIVING ONE.  Right after the game picked a new villager's likes and dislikes, each pick (still as many as the
       game rolled) becomes a custom one with chance C / (S + C): S the bound of the game's own roll, read from the
       running executable, C the player's words.  So every word, the game's and the player's, is equally likely.
       Never one custom word twice on a villager, never a stand-in already in either list.  A word a
       villager cannot have is drawn again; the game's pick stays when none can be.  Villagers who were there before keep what they have.
     * SHOWING IT.  The calls that build the Details screen's two lines (and the founder screen's, in The Tree of Life
       and New Believers) come here: the game's own routine runs, then the stand-in's word in its text is replaced.
       The calls are changed, never the routines: Fix Vanilla Bugs rewrites A New Home's.

   THE PLAYER'S LIST is the patcher's file "Virtual Villagers Fun Patcher Files\Custom Stuff\Likes and Dislikes.txt"
   (src/vv_custom_stuff.py), UTF-8, read once as the game opens: a word a line, then "=" and the number of the game's
   word whose effect it has, or nothing after it for no effect.  A line starting with '#' is a note.  A word holds no
   comma (the game's separator), '%', '=' or control letter and at most CL_TEXT - 1 bytes; it is shown as
   Windows-1252 when every letter fits, as UTF-8 only when the game draws UTF-8, and is otherwise left out.

   THE FILE.  "Virtual Villagers Fun Patcher\Save <S>\Data\Custom Likes\Custom Likes - Save <S>.dat": the Head Looks'
   store (native/vvfp_head_look/head_look_store.inc) with HL_BLOB: CL_ENTRIES of { list, stand-in, text } a
   villager.  It holds the text itself, so changing the player's list never changes a villager who has a word.  An
   entry counts only while its stand-in is still in that list of that villager: an event that takes the like away
   takes the custom word with it.  Start Over deletes the file (native/shared/save_reset.c).

   WHO A VILLAGER IS.  hl_identity here is the first word of the name, the parents' first words (A New Home: the
   family number) and the two lists -- not the last name, the numeral or the sex, which other companions change
   (Last Names, Number Duplicate Names, a sex change), so none of them needs to tell this one.  During play a record
   stays its villager's: one whose lists or whose name changed, not both, and who is no younger, is the same villager
   (cl_carry).

   WHEN.  A new villager is not named, nor sometimes in the village, when the lists are picked.  So the words are held
   by record (g_new) and kept with the village at the next look: from a WH_GETMESSAGE hook on the game's own thread
   and a thread timer, at most every CL_SYNC_MS, as "VVFP Original Look.dll" does.  Twins and triplets are copies of
   the first baby, lists and all: a villager seen for the first time with exactly a new villager's lists, not
   both empty, gets the same words.  Nothing is kept while the founder screen is open; a candidate's words follow
   the candidate by identity (cl_settle_new), as "X Buttons to Remove Chosen Founders" moves the later ones to other
   records, and those of a candidate who is gone (nobody chose them, or another save was loaded) are dropped.

   SAFETY.  Every site must hold its stock bytes, or none is written (native/shared/install_sites.h).  No text is
   shown but the player's own words; no debug output; no random number is taken from the game's own sequence. */
#include <windows.h>
#include <string.h>
#include <stdint.h>
#include "../shared/cp1252_letter.h"
#include "../shared/sidecar_io.h"
#include "../shared/save_folder.h"
#include "../shared/per_save_data.h"
#include "../shared/mask_follow.h"
#include "../shared/foreign_sidecar.h"
#include "../shared/game_save_slot.h"
#include "../shared/install_sites.h"
#include "../shared/patcher_files.h"
#include "../shared/vv3_villager_table.h"
#include "../shared/vv4_villager_table.h"
#include "../shared/vv5_villager_table.h"

#define HL_MAX 256
#define CL_SYNC_MS 250u
#define CL_WORDS_MAX 1000                /* the player's words, at most (vv_custom_stuff.LIST_MAX) */
#define CL_TEXT 50                       /* bytes of a word as shown, its NUL included */
#define CL_ENTRIES 4                     /* a new villager gets at most two likes and two dislikes */
#define CL_FILE_MAX 262144
#define CL_LINE 1024                     /* the text of one Details line, its NUL included */

#define CL_LIKE 1
#define CL_DISLIKE 2

typedef struct {
    unsigned char list;                  /* 0 nothing, CL_LIKE, CL_DISLIKE */
    unsigned char word;                  /* the stand-in: the game's word number */
    char text[CL_TEXT];
} cl_entry;                              /* 52 bytes, no padding */

typedef struct {
    unsigned int stride, present;
    unsigned int name, name_bytes;
    unsigned int father, mother;         /* the parents' names (0: none in this game) */
    unsigned int family;                 /* A New Home's family number (0: none) */
    unsigned int age;
    unsigned int likes, dislikes;
    int places;                          /* in each list */
    int words;                           /* in the game's word list */
} cl_layout;

static const cl_layout LAYOUT[6] = {
    { 0 },
    { 0x3D8u,  0x28u,   0x370u,  0x1Cu, 0u,      0u,      0x36Cu, 0x348u,  0x398u,  0x3A8u,  4,  47 },
    { 0xE48Cu, 0x30u,   0x564u,  0x18u, 0x57Du,  0x596u,  0u,     0x530u,  0x5F0u,  0x6E8u,  62, 62 },
    { 0x1F8Cu, 0xF10u,  0xDD4u,  0x19u, 0xDF8u,  0xE11u,  0u,     0xDC4u,  0xFB4u,  0xFC0u,  3,  79 },
    { 0x2E3Cu, 0x1CC4u, 0x1B9Cu, 0x19u, 0x1BC0u, 0x1BD9u, 0u,     0x1B8Cu, 0x1E60u, 0x1E6Cu, 3,  79 },
    { 0x2F44u, 0x1CD4u, 0x1B9Cu, 0x19u, 0x1BC0u, 0x1BD9u, 0u,     0x1B8Cu, 0x1F5Cu, 0x1F68u, 3,  79 },
};
#define CL_PARENT_BYTES 0x19u

/* green, red, yellow, bananas, sunlight, crab meat, whale meat, papaya, flies: the same numbers in all five word
   lists, asked for by no code of any of the five games. */
static const unsigned char CARRIERS[] = { 21, 22, 23, 26, 29, 31, 32, 35, 36 };
#define CARRIER_COUNT ((int)sizeof CARRIERS)

static int g_game;
static int g_installed;

/* ---- the village ---------------------------------------------------------------------------------- */

static unsigned int g_records;
static int g_count;
static int g_table_read;

#ifdef VVFP_CUSTOM_LIKES_HARNESS
static unsigned char *g_harness_records;
static int g_harness_count, g_harness_slot, g_harness_founders;
static void cl_locate(void) {
    g_records = (unsigned int)(UINT_PTR)g_harness_records;
    g_count = g_harness_count;
}
static int hl_slot_now(void) {
    return g_harness_slot;
}
static int cl_founder_screen(void) {
    return g_harness_founders;
}
#else
static void cl_locate(void) {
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

static int hl_slot_now(void) {
    return vv_game_save_slot(g_game);
}

/* "Select 5 villagers" is open (the manager's scene 3, as in vvfp_original_look.c): the candidates are records of
   the table and nobody's village yet. */
static int cl_founder_screen(void) {
    static const unsigned int SCENE[6] = { 0, 0, 0, 0, 0x171A8u, 0x17E1Cu };
    const unsigned char *manager;
    if (g_game < 1 || g_game > 5 || SCENE[g_game] == 0u) {
        return 0;
    }
    manager = *VV_GAME_SAVE_MANAGER_AT(g_game);
    return manager != NULL && *(const volatile unsigned int *)(manager + SCENE[g_game]) == 3u;
}
#endif

static int hl_slots(void) {
    cl_locate();
    return g_count < HL_MAX ? g_count : HL_MAX;
}

static const unsigned char *hl_record(int i) {
    cl_locate();
    if (g_records == 0 || i < 0 || i >= g_count) {
        return NULL;
    }
    return (const unsigned char *)(UINT_PTR)(g_records + (unsigned int)i * LAYOUT[g_game].stride);
}

static int hl_game(void) {
    return g_game;
}

static int hl_present(const unsigned char *r) {
    const unsigned char held = r[LAYOUT[g_game].present];
    return g_game == 1 ? held == 1 : held != 0;
}

static unsigned int cl_mix(unsigned int h, const unsigned char *at, unsigned int n) {
    while (n-- > 0) {
        h = (h ^ *at++) * 16777619u;
    }
    return h;
}

/* The first word of a name: what a last name or a numeral added later leaves alone. */
static unsigned int cl_first_word(unsigned int h, const unsigned char *text, unsigned int capacity) {
    unsigned int k;
    for (k = 0; k < capacity && text[k] != 0 && text[k] != ' '; ++k) {
        h = (h ^ text[k]) * 16777619u;
    }
    return (h ^ 0xFFu) * 16777619u;
}

static const int *cl_list(const unsigned char *r, int list) {
    return (const int *)(r + (list == CL_LIKE ? LAYOUT[g_game].likes : LAYOUT[g_game].dislikes));
}

static unsigned int cl_parents_hash(unsigned int h, const unsigned char *r) {
    const cl_layout *l = &LAYOUT[g_game];
    if (l->family != 0) {
        return cl_mix(h, r + l->family, 4);
    }
    h = cl_first_word(h, r + l->father, CL_PARENT_BYTES);
    return cl_first_word(h, r + l->mother, CL_PARENT_BYTES);
}

/* What a change of the lists leaves: the name's first word and the parents. */
static unsigned int hl_stable(const unsigned char *r) {
    const cl_layout *l = &LAYOUT[g_game];
    unsigned int h = cl_parents_hash(cl_first_word(2166136261u, r + l->name, l->name_bytes), r);
    return h ? h : 1u;
}

/* What a change of the name leaves: the lists and the parents. */
static unsigned int cl_lists_hash(const unsigned char *r) {
    const cl_layout *l = &LAYOUT[g_game];
    unsigned int h = cl_mix(2166136261u, r + l->likes, (unsigned int)l->places * 4u);
    h = cl_parents_hash(cl_mix(h, r + l->dislikes, (unsigned int)l->places * 4u), r);
    return h ? h : 1u;
}

static unsigned int hl_identity(const unsigned char *r) {
    unsigned int h = (hl_stable(r) ^ 0x9E3779B9u) * 16777619u;
    h = (h ^ cl_lists_hash(r)) * 16777619u;
    return h ? h : 1u;
}

#define HL_MAGIC 0x314C4356u             /* 'VCL1' */
#define HL_MAGIC_V1 0u
#define HL_READS_V1 0
#define HL_LOOK_MAX 1                    /* 1: this villager has custom words */
#define HL_BLOB ((unsigned int)(CL_ENTRIES * sizeof(cl_entry)))
#define HL_KIND "Custom Likes"
#define HL_FILE_NAME "Custom Likes - Save 0.dat"
#define HL_FILE_SLOT_AT (sizeof "Custom Likes - Save " - 1)
#include "../vvfp_head_look/head_look_store.inc"

/* ---- the player's words ---------------------------------------------------------------------------- */

typedef struct {
    char text[CL_TEXT];
    short effect;                        /* the game's word whose effect it has, or -1: none */
} cl_word;

static cl_word g_words[CL_WORDS_MAX];
static int g_word_count;
static char g_data[CL_FILE_MAX + 1];

static int game_draws_utf8(void) {
    return GetModuleHandleA("VVFP Unicode Text.dll") != NULL || GetModuleHandleA("VVFP Unicode Font.dll") != NULL;
}

/* One line's word (`n` bytes of UTF-8) as the game shows it, into out[CL_TEXT]: 1, or 0 for one it cannot. */
static int cl_text_of(const char *text, int n, char *out, int utf8_ok) {
    wchar_t wide[CL_TEXT];
    int k, used, latin = 1;
    if (n <= 0 || n >= CL_TEXT) {
        return 0;
    }
    used = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, n, wide, CL_TEXT - 1);
    if (used <= 0) {
        return 0;
    }
    for (k = 0; k < used; ++k) {
        if (wide[k] < 0x20 || (wide[k] >= 0x7F && wide[k] <= 0xA0) || wide[k] == L',' || wide[k] == L'%'
            || wide[k] == L'=') {
            return 0;
        }
        latin &= vv_cp1252_letter(wide[k]) != 0;
    }
    if (latin) {
        for (k = 0; k < used; ++k) {
            out[k] = (char)vv_cp1252_letter(wide[k]);
        }
        out[used] = '\0';
        return 1;
    }
    if (!utf8_ok) {
        return 0;
    }
    memcpy(out, text, (size_t)n);
    out[n] = '\0';
    return 1;
}

/* Every word of g_data. */
static void cl_parse(int utf8_ok) {
    const char *line = g_data, *end;
    g_word_count = 0;
    if ((unsigned char)line[0] == 0xEF && (unsigned char)line[1] == 0xBB && (unsigned char)line[2] == 0xBF) {
        line += 3;
    }
    for (; *line != '\0' && g_word_count < CL_WORDS_MAX; line = *end != '\0' ? end + 1 : end) {
        cl_word *w = &g_words[g_word_count];
        const char *stop, *equals;
        int k, seen = 0, effect = -1;
        end = line + strcspn(line, "\n");
        stop = end;
        while (line < stop && *line == ' ') {
            ++line;
        }
        if (line == stop || *line == '#') {
            continue;
        }
        equals = (const char *)memchr(line, '=', (size_t)(stop - line));
        if (equals != NULL) {
            const char *digit = equals + 1;
            while (digit < stop && *digit == ' ') {
                ++digit;
            }
            if (digit == stop || *digit < '0' || *digit > '9') {
                continue;                /* not a line the patcher writes */
            }
            for (effect = 0; digit < stop && *digit >= '0' && *digit <= '9' && effect < 1000; ++digit) {
                effect = effect * 10 + (*digit - '0');
            }
            if (effect >= LAYOUT[g_game].words) {
                continue;
            }
            stop = equals;
        }
        while (stop > line && (stop[-1] == ' ' || stop[-1] == '\r')) {
            --stop;
        }
        if (!cl_text_of(line, (int)(stop - line), w->text, utf8_ok)) {
            continue;
        }
        for (k = 0; k < g_word_count && !seen; ++k) {
            seen = strcmp(g_words[k].text, w->text) == 0;
        }
        if (!seen) {
            w->effect = (short)effect;
            ++g_word_count;
        }
    }
}

static void cl_read_words(void) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    HANDLE file;
    DWORD got = 0;
    g_word_count = 0;
    if (vvfp_patcher_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, "Custom Stuff\\Likes and Dislikes.txt") == 0) {
        return;
    }
    file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                       FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return;
    }
    if (!ReadFile(file, g_data, CL_FILE_MAX, &got, NULL)) {
        got = 0;
    }
    CloseHandle(file);
    g_data[got] = '\0';
    cl_parse(game_draws_utf8());
}

/* ---- this companion's own rolls ------------------------------------------------------------------- */

static uint64_t g_random;

static uint32_t cl_next(void) {
    uint64_t z;
    if (g_random == 0) {
        LARGE_INTEGER counter;
        counter.QuadPart = 0;
        (void)QueryPerformanceCounter(&counter);
        g_random = ((uint64_t)counter.QuadPart ^ ((uint64_t)GetTickCount() << 32)
                    ^ ((uint64_t)GetCurrentProcessId() << 16)) | 1u;
    }
    g_random += 0x9E3779B97F4A7C15ull;
    z = g_random;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return (uint32_t)((z ^ (z >> 31)) >> 32);
}

static unsigned int cl_below(unsigned int n) {
    uint32_t limit, r;
    if (n <= 1) {
        return 0;
    }
    limit = 0xFFFFFFFFu - (0xFFFFFFFFu % n);
    do {
        r = cl_next();
    } while (r >= limit);
    return r % n;
}

/* ---- a new villager -------------------------------------------------------------------------------- */

static unsigned int g_stock_words;       /* S: the numbers the game's own roll draws from */
static cl_entry g_new[HL_MAX][CL_ENTRIES];
static unsigned char g_is_new[HL_MAX];   /* the game picked this record's lists, and they are not kept yet */
static unsigned int g_new_lists[HL_MAX]; /* ...the lists it left there */
static unsigned int g_new_id[HL_MAX];    /* ...and whose they are, once the villager is named (0: not seen yet) */

/* Both lists alone: a new villager's parents may not be written yet. */
static unsigned int cl_picks_hash(const unsigned char *r) {
    const cl_layout *l = &LAYOUT[g_game];
    unsigned int h = cl_mix(2166136261u, r + l->likes, (unsigned int)l->places * 4u);
    return cl_mix(h, r + l->dislikes, (unsigned int)l->places * 4u);
}

/* The new villagers, as they stand: who each one is, once named, and the record they are in now. */
static void cl_settle_new(void) {
    int i, k, slots = hl_slots();
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        if (!g_is_new[i] || r == NULL) {
            continue;
        }
        if (g_new_id[i] == 0) {
            if (hl_present(r) && r[LAYOUT[g_game].name] != 0 && cl_picks_hash(r) == g_new_lists[i]) {
                g_new_id[i] = hl_identity(r);
            }
            continue;
        }
        if (hl_present(r) && hl_identity(r) == g_new_id[i]) {
            continue;
        }
        for (k = 0; k < slots; ++k) {
            const unsigned char *t = hl_record(k);
            if (k != i && t != NULL && hl_present(t) && hl_identity(t) == g_new_id[i]
                && !(g_is_new[k] && g_new_id[k] == g_new_id[i])) {
                memcpy(g_new[k], g_new[i], sizeof g_new[k]);
                g_new_lists[k] = g_new_lists[i];
                g_new_id[k] = g_new_id[i];
                g_is_new[k] = 1;
                break;
            }
        }
        g_is_new[i] = 0;                 /* moved, or gone */
        g_new_id[i] = 0;
    }
}

static int cl_holds(const int *list, int places, int word) {
    int k;
    for (k = 0; k < places; ++k) {
        if (list[k] == word) {
            return 1;
        }
    }
    return 0;
}

static int cl_index(const unsigned char *record) {
    int slots = hl_slots();
    unsigned int at = (unsigned int)(UINT_PTR)record, offset;
    if (g_records == 0 || at < g_records) {
        return -1;
    }
    offset = at - g_records;
    if (offset % LAYOUT[g_game].stride != 0 || offset / LAYOUT[g_game].stride >= (unsigned int)slots) {
        return -1;
    }
    return (int)(offset / LAYOUT[g_game].stride);
}

/* A stand-in for word `w` that is in neither list, or -1. */
static int cl_stand_in(const cl_word *w, const int *likes, const int *dislikes, int places) {
    int k, first;
    if (w->effect >= 0) {
        return cl_holds(likes, places, w->effect) || cl_holds(dislikes, places, w->effect) ? -1 : w->effect;
    }
    first = (int)cl_below((unsigned int)CARRIER_COUNT);
    for (k = 0; k < CARRIER_COUNT; ++k) {
        int word = CARRIERS[(first + k) % CARRIER_COUNT];
        if (!cl_holds(likes, places, word) && !cl_holds(dislikes, places, word)) {
            return word;
        }
    }
    return -1;
}

/* The game has just picked `record`'s likes and dislikes. */
static void cl_picked(unsigned char *record) {
    const cl_layout *l = &LAYOUT[g_game];
    int *lists[2];
    int index, side, k, n = 0;
    index = cl_index(record);
    if (index < 0) {
        return;
    }
    cl_settle_new();
    memset(g_new[index], 0, sizeof g_new[index]);
    g_is_new[index] = 1;
    g_new_id[index] = 0;
    lists[0] = (int *)(record + l->likes);
    lists[1] = (int *)(record + l->dislikes);
    for (side = 0; side < 2; ++side) {
        for (k = 0; k < l->places && n < CL_ENTRIES && g_word_count > 0; ++k) {
            unsigned int pick = 0;
            int word = -1, j, was = lists[side][k], tries;
            if (was == -1) {
                continue;
            }
            lists[side][k] = -1;         /* its own place is free */
            /* A word this villager cannot have (already theirs) is drawn again, as the game draws again. */
            for (tries = 0; tries < 16 && word < 0; ++tries) {
                pick = cl_below(g_stock_words + (unsigned int)g_word_count);
                if (pick < g_stock_words) {
                    break;               /* the game's own pick stays */
                }
                pick -= g_stock_words;
                for (j = 0; j < n && strcmp(g_new[index][j].text, g_words[pick].text) != 0; ++j) {
                }
                if (j == n) {
                    word = cl_stand_in(&g_words[pick], lists[0], lists[1], l->places);
                }
            }
            lists[side][k] = word >= 0 ? word : was;
            if (word >= 0) {
                g_new[index][n].list = (unsigned char)(side == 0 ? CL_LIKE : CL_DISLIKE);
                g_new[index][n].word = (unsigned char)word;
                memcpy(g_new[index][n].text, g_words[pick].text, CL_TEXT);
                ++n;
            }
        }
    }
    g_new_lists[index] = cl_picks_hash(record);
}

/* ---- keeping them ---------------------------------------------------------------------------------- */

static struct {
    unsigned int stable, lists;
    int age;
} g_seen[HL_MAX];                        /* each record's villager at the last look */

static void cl_remember(void) {
    int i, slots = hl_slots();
    memset(g_seen, 0, sizeof g_seen);
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        if (r != NULL && hl_present(r)) {
            g_seen[i].stable = hl_stable(r);
            g_seen[i].lists = cl_lists_hash(r);
            g_seen[i].age = *(const int *)(r + LAYOUT[g_game].age);
        }
    }
}

/* During play a villager's lists or name may change (an event; a rename; a last name): carried to what they are
   now before the store looks, however many changed at once.  Only for the slot the table is bound to: a load
   moves villagers, and the store follows them by identity. */
static int cl_carry(void) {
    int i, slots = hl_slots(), carried = 0;
    if (!g_have_roster || hl_slot_now() != g_slot) {
        return 0;
    }
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        unsigned int now;
        if (r == NULL || g_roster[i] == 0 || g_seen[i].stable == 0 || g_is_new[i] || !hl_present(r)) {
            continue;
        }
        now = hl_identity(r);
        if (now == g_roster[i] || *(const int *)(r + LAYOUT[g_game].age) < g_seen[i].age
            || (hl_stable(r) != g_seen[i].stable && cl_lists_hash(r) != g_seen[i].lists)) {
            continue;
        }
        if (g_look[i] != 0 && g_look_id[i] == g_roster[i]) {
            g_look_id[i] = now;
        }
        g_roster[i] = now;
        g_stable[i] = hl_stable(r);
        carried = 1;
    }
    return carried;
}

static int cl_any(const cl_entry *e) {
    return e[0].list != 0;               /* filled from the front */
}

/* Look at the village now: carry what changed, bind, and keep the new villagers' words. */
static void cl_look(void) {
    static unsigned char was_known[HL_MAX];
    int i, k, slots, changed;
    if (g_game == 0) {
        return;
    }
    cl_settle_new();
    if (cl_founder_screen()) {
        return;
    }
    slots = hl_slots();
    /* Who was here at the last look: only somebody else can be a new villager's twin. */
    for (i = 0; i < HL_MAX; ++i) {
        was_known[i] = g_have_roster && hl_slot_now() == g_slot && g_roster[i] != 0 && !g_is_new[i];
    }
    changed = cl_carry();
    g_sync_tick = GetTickCount() - HL_SYNC_MS;
    if (!hl_sync()) {
        return;                          /* no village known yet: the new ones wait */
    }
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        if (!g_is_new[i]) {
            continue;
        }
        if (r == NULL || g_new_id[i] == 0 || g_roster[i] != g_new_id[i]) {
            continue;                    /* not in the village yet */
        }
        if (cl_any(g_new[i])) {
            for (k = 0; k < slots; ++k) {     /* the twins: copies of this one, seen for the first time */
                const unsigned char *t = hl_record(k);
                if (k != i && t != NULL && !g_is_new[k] && !was_known[k] && g_roster[k] != 0 && hl_present(t)
                    && g_look[k] == 0 && cl_lists_hash(t) == cl_lists_hash(r)
                    && *(const int *)(t + LAYOUT[g_game].age) == *(const int *)(r + LAYOUT[g_game].age)) {
                    memcpy(g_blob[k], g_new[i], HL_BLOB);
                    g_look[k] = 1;
                    g_look_id[k] = g_roster[k];
                }
            }
        }
        g_look[i] = (unsigned char)cl_any(g_new[i]);
        g_look_id[i] = g_look[i] ? g_roster[i] : 0u;
        memcpy(g_blob[i], g_new[i], HL_BLOB);
        g_is_new[i] = 0;
        changed = 1;
    }
    /* A stand-in that is gone from its list takes its word with it. */
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = hl_record(i);
        cl_entry *e = (cl_entry *)(void *)g_blob[i];
        int n = 0;
        if (g_look[i] == 0 || r == NULL || !hl_present(r) || g_roster[i] == 0) {
            continue;
        }
        for (k = 0; k < CL_ENTRIES; ++k) {
            if (e[k].list != 0 && cl_holds(cl_list(r, e[k].list), LAYOUT[g_game].places, e[k].word)) {
                if (n != k) {
                    e[n] = e[k];
                }
                ++n;
            } else if (e[k].list != 0) {
                changed = 1;
            }
        }
        memset(e + n, 0, (size_t)(CL_ENTRIES - n) * sizeof *e);
        if (n == 0) {
            g_look[i] = 0;
            g_look_id[i] = 0;
        }
    }
    cl_remember();
    if (changed || g_unsaved) {          /* a write that failed (a full disk, a held file) is tried again */
        (void)hl_publish();
    }
}

/* ---- showing them ---------------------------------------------------------------------------------- */

/* The custom text shown for `word` in that list of `record`, or NULL. */
static const char *cl_shown(const unsigned char *record, int list, int word) {
    const cl_entry *e;
    int i = cl_index(record), k;
    if (i < 0 || word < 0) {
        return NULL;
    }
    cl_settle_new();
    if (g_is_new[i] && cl_picks_hash(record) == g_new_lists[i]) {
        e = g_new[i];                    /* a new villager, or a candidate on the founder screen */
    } else if (g_have_roster && g_look[i] != 0 && g_look_id[i] == hl_identity(record)) {
        e = (const cl_entry *)(const void *)g_blob[i];
    } else {
        return NULL;
    }
    for (k = 0; k < CL_ENTRIES; ++k) {
        if (e[k].list == list && e[k].word == word && memchr(e[k].text, '\0', CL_TEXT) != NULL
            && e[k].text[0] != '\0') {
            return e[k].text;
        }
    }
    return NULL;
}

/* The line the game built for `list` of `record`, in `text`, with each stand-in's word replaced; at most `room`
   bytes with the NUL (a line that would not fit is left as the game made it). */
static void cl_replace(const unsigned char *record, int list, char *text, unsigned int room) {
    static char out[CL_LINE];
    const cl_layout *l = &LAYOUT[g_game];
    const int *words = cl_list(record, list);
    const char *at = text;
    unsigned int used = 0;
    int k, any = 0;
    if (room > CL_LINE) {
        room = CL_LINE;
    }
    for (k = 0; k < l->places && *at != '\0'; ++k) {
        const char *shown;
        size_t n = strcspn(at, ","), take, space;
        if (words[k] < 0 || words[k] >= l->words) {
            continue;                    /* an empty place, or a number the word list does not reach: no text */
        }
        shown = cl_shown(record, list, words[k]);
        any |= shown != NULL;
        space = shown != NULL ? strspn(at, " ") : 0;   /* the game's words keep the space after their list's comma */
        take = shown != NULL ? strlen(shown) : n;
        if (used + space + take + 2 > room) {
            return;
        }
        if (used != 0) {
            out[used++] = ',';
        }
        memcpy(out + used, at, space);
        used += (unsigned int)space;
        memcpy(out + used, shown != NULL ? shown : at, take);
        used += (unsigned int)take;
        at += n;
        if (*at == ',') {
            ++at;
        }
    }
    if (any && *at == '\0') {
        out[used] = '\0';
        memcpy(text, out, used + 1u);
    }
}

/* ---- the sites -------------------------------------------------------------------------------------- */

typedef struct {
    unsigned int va;
    unsigned int routine;                /* the routine the stock call goes to */
    int list;
} cl_call;

typedef struct {
    unsigned int bound[2];               /* the pushes of the two rolls' bound (6A n) */
    unsigned int picked;                 /* VV1/VV2: spliced, ESI the record; VV3-VV5: the dislikes' roll call */
    int splice;                          /* VV1/VV2: whole instructions there, in bytes; 0: a call */
    unsigned char stock[8];              /* ...and what they are */
    unsigned int roll;                   /* VV3-VV5: the dislikes' roll, thiscall(dislikes; likes) ret 4 */
    cl_call shows[4];
    int show_count;
} cl_sites;

static const cl_sites SITES[6] = {
    { { 0 } },
    { { 0x43C483u, 0x43C527u }, 0x43C596u, 8, { 0x8B, 0x44, 0x24, 0x48, 0x48, 0x83, 0xF8, 0x04 }, 0,
      { { 0x4492EDu, 0x43BA20u, CL_LIKE }, { 0x44932Fu, 0x43BAF0u, CL_DISLIKE } }, 2 },
    { { 0x44CA12u, 0x44CAB0u }, 0x44CB16u, 7, { 0x8B, 0x84, 0x24, 0x84, 0x01, 0x00, 0x00 }, 0,
      { { 0x465687u, 0x44B7E0u, CL_LIKE }, { 0x4656C9u, 0x44B8B0u, CL_DISLIKE } }, 2 },
    { { 0x455430u, 0x4548F0u }, 0x45644Du, 0, { 0 }, 0x4548C0u,
      { { 0x46DB84u, 0x455350u, CL_LIKE }, { 0x46DB9Bu, 0x4547D0u, CL_DISLIKE } }, 2 },
    { { 0x45D870u, 0x45D330u }, 0x45F1BDu, 0, { 0 }, 0x45D300u,
      { { 0x43BB25u, 0x45D770u, CL_LIKE }, { 0x447BD0u, 0x45D770u, CL_LIKE },
        { 0x43BB39u, 0x45D210u, CL_DISLIKE }, { 0x447BE7u, 0x45D210u, CL_DISLIKE } }, 4 },
    { { 0x4650B0u, 0x464B30u }, 0x4684ACu, 0, { 0 }, 0x464B00u,
      { { 0x43E515u, 0x464FB0u, CL_LIKE }, { 0x44B0E4u, 0x464FB0u, CL_LIKE },
        { 0x43E529u, 0x464A10u, CL_DISLIKE }, { 0x44B0FBu, 0x464A10u, CL_DISLIKE } }, 4 },
};

#define CL_BUFFER_VV12 0x100u            /* the Details screen's own buffer (A New Home, The Lost Children) */
#define CL_BUFFER_VV345 0x400u           /* the routines' static buffer */

typedef void (__fastcall *cl_build12_fn)(unsigned char *array, void *edx, int index, char *out);
typedef char *(__fastcall *cl_build345_fn)(const int *list);
typedef void (__fastcall *cl_roll_fn)(int *dislikes, void *edx, int *likes);

/* VV1/VV2: thiscall(array; index, out) ret 8. */
static void cl_show12(unsigned char *array, int index, char *out, int list) {
    const cl_sites *s = &SITES[g_game];
    ((cl_build12_fn)(UINT_PTR)s->shows[list == CL_LIKE ? 0 : 1].routine)(array, NULL, index, out);
    __try {
        cl_replace(array + (unsigned int)index * LAYOUT[g_game].stride, list, out, CL_BUFFER_VV12);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}
static void __fastcall cl_likes12(unsigned char *array, void *edx, int index, char *out) {
    (void)edx;
    cl_show12(array, index, out, CL_LIKE);
}
static void __fastcall cl_dislikes12(unsigned char *array, void *edx, int index, char *out) {
    (void)edx;
    cl_show12(array, index, out, CL_DISLIKE);
}

/* VV3-VV5: thiscall(the list) -> the routine's static buffer. */
static char *cl_show345(const int *at, int list) {
    const cl_sites *s = &SITES[g_game];
    char *text = ((cl_build345_fn)(UINT_PTR)s->shows[list == CL_LIKE ? 0 : s->show_count - 1].routine)(at);
    __try {
        cl_replace((const unsigned char *)at - (list == CL_LIKE ? LAYOUT[g_game].likes : LAYOUT[g_game].dislikes),
                   list, text, CL_BUFFER_VV345);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return text;
}
static char *__fastcall cl_likes345(const int *at) {
    return cl_show345(at, CL_LIKE);
}
static char *__fastcall cl_dislikes345(const int *at) {
    return cl_show345(at, CL_DISLIKE);
}

static void __stdcall cl_picked_safely(unsigned char *record) {
    __try {
        cl_picked(record);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

/* VV3-VV5: the dislikes' roll, the last of the two. */
static void __fastcall cl_roll345(int *dislikes, void *edx, int *likes) {
    ((cl_roll_fn)(UINT_PTR)SITES[g_game].roll)(dislikes, edx, likes);
    cl_picked_safely((unsigned char *)dislikes - LAYOUT[g_game].dislikes);
}

/* VV1/VV2: a page of our own: pushad; push esi; call cl_picked_safely; popad; the stock instructions; back. */
static unsigned char *cl_splice(const cl_sites *s) {
    unsigned char *page = vvfp_code_page_alloc(64), *p = page;
    unsigned int rel;
    if (page == NULL) {
        return NULL;
    }
    *p++ = 0x60;                         /* pushad */
    *p++ = 0x56;                         /* push esi */
    *p++ = 0xE8;
    rel = (unsigned int)((UINT_PTR)cl_picked_safely - ((UINT_PTR)p + 4u));
    memcpy(p, &rel, 4);
    p += 4;
    *p++ = 0x61;                         /* popad: the flags are set again by the stock cmp */
    memcpy(p, s->stock, (size_t)s->splice);
    p += s->splice;
    *p++ = 0xE9;
    rel = (unsigned int)((UINT_PTR)s->picked + (unsigned int)s->splice - ((UINT_PTR)p + 4u));
    memcpy(p, &rel, 4);
    return vvfp_code_page_seal(page, 64) ? page : NULL;
}

static unsigned int cl_bound(const cl_sites *s) {
    unsigned char first[2], second[2];
    static const unsigned char push = 0x6A;
    if (!vvfp_site_holds(s->bound[0], &push, 1) || !vvfp_site_holds(s->bound[1], &push, 1)) {
        return 0;
    }
    memcpy(first, (const void *)(UINT_PTR)s->bound[0], 2);
    memcpy(second, (const void *)(UINT_PTR)s->bound[1], 2);
    return first[1] == second[1] && first[1] >= 40 && first[1] <= 100 ? first[1] : 0;
}

static int cl_install(void) {
    const cl_sites *s = &SITES[g_game];
    static vvfp_site_write w[5];
    static unsigned char expect[5][5];
    unsigned char *page = NULL;
    int k, n = 0;
    g_stock_words = cl_bound(s);
    if (g_stock_words == 0) {
        return 0;
    }
    for (k = 0; k < s->show_count; ++k, ++n) {
        const void *to = g_game <= 2 ? (s->shows[k].list == CL_LIKE ? (const void *)cl_likes12 : (const void *)cl_dislikes12)
                                     : (s->shows[k].list == CL_LIKE ? (const void *)cl_likes345
                                                                    : (const void *)cl_dislikes345);
        unsigned int rel = s->shows[k].routine - (s->shows[k].va + 5u);
        expect[n][0] = 0xE8;
        memcpy(expect[n] + 1, &rel, 4);
        vvfp_site_branch(&w[n], s->shows[k].va, 5, expect[n], 0xE8, to);
    }
    if (s->splice != 0) {
        page = cl_splice(s);
        if (page == NULL) {
            return 0;
        }
        vvfp_site_branch(&w[n], s->picked, s->splice, s->stock, 0xE9, page);
    } else {
        unsigned int rel = s->roll - (s->picked + 5u);
        expect[n][0] = 0xE8;
        memcpy(expect[n] + 1, &rel, 4);
        vvfp_site_branch(&w[n], s->picked, 5, expect[n], 0xE8, (const void *)cl_roll345);
    }
    if (!vvfp_install_sites(w, n + 1)) {
        if (page != NULL) {
            VirtualFree(page, 0, MEM_RELEASE);
        }
        return 0;
    }
    return 1;
}

/* ---- the look at the village ----------------------------------------------------------------------- */

static HHOOK g_hook;
static DWORD g_look_tick;
static int g_busy;

static void cl_look_safely(void) {
    if (g_busy) {
        return;
    }
    g_busy = 1;
    __try {
        cl_look();
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    g_busy = 0;
}

static LRESULT CALLBACK cl_message(int code, WPARAM removed, LPARAM message) {
    DWORD now = GetTickCount();
    if (code == HC_ACTION && (DWORD)(now - g_look_tick) >= CL_SYNC_MS) {
        g_look_tick = now;
        cl_look_safely();
    }
    return CallNextHookEx(g_hook, code, removed, message);
}

/* ---- exports --------------------------------------------------------------------------------------- */

/* The custom text a villager's `word` is shown as, into out[room]: 1, or 0 when it is the game's own word.  For the
   companions that write a villager's likes and dislikes into a log or an export.  dislike: 0 a like. */
int __stdcall VvfpCustomLikeText(const void *record, int dislike, int word, char *out, unsigned int room) {
    const char *shown = NULL;
    size_t n;
    if (!g_installed || record == NULL || out == NULL) {
        return 0;
    }
    __try {
        shown = cl_shown((const unsigned char *)record, dislike ? CL_DISLIKE : CL_LIKE, word);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        shown = NULL;
    }
    if (shown == NULL || (n = strlen(shown)) + 1 > room) {
        return 0;
    }
    memcpy(out, shown, n + 1);
    return 1;
}

/* A villager whose likes and dislikes were just rolled by another companion ("VVFP Fraternal Twins.dll": a fraternal
   twin or triplet): as after the creator's own rolls. */
void __stdcall VvfpCustomLikesPicked(unsigned char *record) {
    if (g_installed) {
        cl_picked_safely(record);
    }
}

int __stdcall VvfpCustomLikesInstalled(void) {
    return g_installed;
}

int __stdcall VvfpCustomLikeCount(void) {
    return g_word_count;
}

/* Look at the village now (the tests; the hook does it in the game). */
void __stdcall VvfpCustomLikesLook(void) {
    if (g_installed) {
        cl_look_safely();
    }
}

void __stdcall VvfpStartup(int game, unsigned int shipped) {
    static int started;
    (void)shipped;
    if (started || game < 1 || game > 5) {
        return;
    }
    started = 1;                         /* once: a refused install is not tried again */
    g_game = game;
    cl_read_words();
    if (!cl_install()) {
        g_game = 0;
        return;
    }
    g_installed = 1;
    g_hook = SetWindowsHookExA(WH_GETMESSAGE, cl_message, NULL, GetCurrentThreadId());
    if (g_hook != NULL) {
        (void)SetTimer(NULL, 0, CL_SYNC_MS, NULL);
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
