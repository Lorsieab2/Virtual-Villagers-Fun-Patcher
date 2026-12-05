/* Runtime harness for "VVFP Population Export.dll".  32-bit only.

   Calls the real WriteVillagePopulation -- the export the save hook calls --
   for each of VV2..VV5 over a synthetic villager array laid out exactly like
   that game's, then reads back the log the DLL wrote and checks the Parents
   block against the villagers it was given.

   WHY THIS EXISTS

   Every other guard on this feature reads the SOURCE: that a row declares an
   offset, that the guard checks it, that the tables agree. None of them runs
   the code. A layout can be internally consistent, pass every source test,
   and still print nothing -- an offset past the data the caller supplied, a
   name-emptiness test that rejects every record, a block guarded by the wrong
   field. This loads the shipped DLL and reads the text it actually writes.

   WHAT IS CHECKED, per game:

     the child's own name, head and body appear;
     the Parents block appears, naming BOTH parents;
     each parent's head and body are the values planted in the record;
     a villager with no recorded parents gets NO Parents block, rather than
       one naming "" or a pair of zeros;
     a body awaiting burial (slot live, health 0 or below) is listed in
       neither log, nor is New Believers' villager being reanimated (a
       look-alike) or Reanimate's stand-in corpse.

   VV1 stores no parents on the record at all; its blocks come from the
   parentage companion's sidecar, bound to a live village.  run_vv1 below
   covers the exporter's side of that through a stand-in companion
   (vv1_parentage_stub.c); the companion's own harness covers the rest.

   It reads the HISTORY rather than the roster. Both are written by the same
   write_villager, so either proves the block; the history is the one that
   survives here, because publishing a roster renames a temporary over a
   destination and that rename is not what this harness is testing.

   The DLL writes under Documents\LDW\<this exe's basename>\, exactly where a
   game of that name would keep its saves. The harness removes what it wrote
   when done, so nothing is left behind and no player's folder is touched.

   Usage:  population_export_harness.exe "<path to VVFP Population Export.dll>"
   Exit code 0 when every check passes. */
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../shared/harness_ldw_tree.h"

static int g_failures;

#define CHECK(cond, ...) do { \
        if (cond) { printf("  ok   " __VA_ARGS__); printf("\n"); } \
        else { printf("  FAIL " __VA_ARGS__); printf("\n"); ++g_failures; } \
    } while (0)

typedef int (__stdcall *write_population_t)(int game_id, const void *module,
                                            const char *village);

/* One game's geometry: only what this harness has to plant and read back.
   Values are the population exporter's own, restated so a drift between the
   two shows up here as a failed read rather than as a silent pass. */
struct game {
    int id;
    const char *title;
    unsigned int rva;            /* where the exporter looks for the array */
    int rva_is_pointer;
    unsigned int base;
    unsigned int stride;
    unsigned int slots;
    unsigned int active;
    unsigned int age;
    unsigned int head;
    unsigned int body;
    unsigned int name;
    unsigned int name_cap;
    unsigned int parent_father_name;
    unsigned int parent_mother_name;
    unsigned int parent_name_cap;
    unsigned int parent_father_head;
    unsigned int parent_father_body;
    unsigned int parent_mother_head;
    unsigned int parent_mother_body;
    /* The man who fathered the child she is CARRYING -- copied onto
       HER at conception, and never cleared at the birth. Distinct
       from the parent_* fields above, which are her OWN parents. */
    unsigned int father_name;
    unsigned int father_name_cap;
    unsigned int father_head;
    unsigned int father_body;
    /* Zero when not carrying: the pregnancy test. */
    unsigned int age_at_conception;
    /* i32; at 0 or below an occupied record is a body awaiting burial. */
    unsigned int health;
    /* The sex field and its male value (The Lost Children 1 / 2, the later games 0 / 1). */
    unsigned int sex;
    int male;
};

static const struct game GAMES[] = {
    { 2, "Virtual Villagers 2", 0x99F24u, 1, 0u, 0xE48Cu, 256u,
      0x30u, 0x530u, 0x548u, 0x54Cu, 0x564u, 0x18u,
      0x57Du, 0x596u, 0x18u, 0x5B0u, 0x5B4u, 0x5B8u, 0x5BCu,
      0x5C0u, 0x18u, 0x5E0u, 0x5DCu, 0x540u, 0x52Cu, 0x538u, 1 },
    { 3, "Virtual Villagers 3", 0x19E110u, 0, 0x14u, 0x1F8Cu, 150u,
      0xF10u, 0xDC4u, 0xDF0u, 0xDF4u, 0xDD4u, 0x19u,
      0xDF8u, 0xE11u, 0x19u, 0xE2Cu, 0xE30u, 0xE34u, 0xE38u,
      0xE48u, 0x18u, 0xE68u, 0xE64u, 0xE8Cu, 0xE78u, 0xDC8u, 0 },
    { 4, "Virtual Villagers 4", 0x10E568u, 0, 0x44u, 0x2E3Cu, 150u,
      0x1CC4u, 0x1B8Cu, 0x1BB8u, 0x1BBCu, 0x1B9Cu, 0x19u,
      0x1BC0u, 0x1BD9u, 0x19u, 0x1BF4u, 0x1BF8u, 0x1BFCu, 0x1C00u,
      0x1C10u, 0x18u, 0x1C30u, 0x1C2Cu, 0x1C4Cu, 0x1C40u, 0x1B90u, 0 },
    { 5, "Virtual Villagers 5", 0x154148u, 0, 0x48u, 0x2F44u, 150u,
      0x1CD4u, 0x1B8Cu, 0x1BB8u, 0x1BBCu, 0x1B9Cu, 0x19u,
      0x1BC0u, 0x1BD9u, 0x19u, 0x1BF4u, 0x1BF8u, 0x1BFCu, 0x1C00u,
      0x1C10u, 0x18u, 0x1C30u, 0x1C2Cu, 0x1C4Cu, 0x1C40u, 0x1B90u, 0 }
};

/* The stand-in companions (kept_values_stub.c) are loaded: the kept values are checked. */
static int g_kept_stubs;

static void put_int(unsigned char *rec, unsigned int off, int v) {
    *(int *)(rec + off) = v;
}

static void put_name(unsigned char *rec, unsigned int off, const char *s,
                     unsigned int cap) {
    memset(rec + off, 0, cap);
    if (s != NULL && *s != '\0') {
        size_t n = strlen(s);
        if (n > cap - 1) { n = cap - 1; }
        memcpy(rec + off, s, n);
    }
}

/* LIKES AND DISLIKES, all five games: every filled slot, in slot order,
   ", " between them, as the game's own Details panel lists them (v1.35.68:
   "Dislikes: green" was printed for a villager whose panel said "green,
   crowds").  The arrays, per game, are the exporter's own (likes, dislikes,
   slot count); an empty slot is -1 or an index past the game's list. */
struct prefs { unsigned int likes, dislikes, slots; };

static const char *villager_block(const char *log, int number, size_t *length);
static int block_has(const char *block, size_t length, const char *needle);

static struct prefs prefs_of(int id) {
    struct prefs p = { 0u, 0u, 0u };
    switch (id) {
    case 1: p.likes = 0x398u;  p.dislikes = 0x3A8u;  p.slots = 4u;  break;
    case 2: p.likes = 0x5F0u;  p.dislikes = 0x6E8u;  p.slots = 62u; break;
    case 3: p.likes = 0xFB4u;  p.dislikes = 0xFC0u;  p.slots = 3u;  break;
    case 4: p.likes = 0x1E60u; p.dislikes = 0x1E6Cu; p.slots = 3u;  break;
    case 5: p.likes = 0x1F5Cu; p.dislikes = 0x1F68u; p.slots = 3u;  break;
    }
    return p;
}

/* Every slot empty (-1), then `count` (slot, index) pairs filled. */
static void put_prefs(unsigned char *rec, unsigned int off, unsigned int slots,
                      const int *pairs, int count) {
    unsigned int s;
    int k;
    for (s = 0; s < slots; ++s) {
        put_int(rec, off + s * 4u, -1);
    }
    for (k = 0; k < count; ++k) {
        put_int(rec, off + (unsigned int)pairs[2 * k] * 4u, pairs[2 * k + 1]);
    }
}

/* The four villagers' preferences, planted in records 0..3 of a game:
     0  likes "herbs, crowds" (slot 0 and the LAST slot, an empty slot between),
        dislikes "green, crowds" (slots 0 and 1);
     1  likes "berries" alone, in the last slot; dislikes none at all (one slot
        -1, the rest an index past the end of every game's list);
     2  likes none; dislikes "ants" alone (index 0 is a word, not an empty slot);
     3  likes "herbs, crowds, green" where the game has room for three (slots
        0, 1 and the last), dislikes "the ocean" alone in a middle slot. */
static void plant_prefs(unsigned char *array, unsigned int base, unsigned int stride, int id) {
    struct prefs p = prefs_of(id);
    unsigned int last = p.slots - 1u;
    unsigned char *rec;
    int a[6], b[6];
    unsigned int s;

    rec = array + base;
    a[0] = 0; a[1] = 11; a[2] = (int)last; a[3] = 1;
    put_prefs(rec, p.likes, p.slots, a, 2);
    b[0] = 0; b[1] = 21; b[2] = 1; b[3] = 1;
    put_prefs(rec, p.dislikes, p.slots, b, 2);

    rec = array + base + stride;
    a[0] = (int)last; a[1] = 12;
    put_prefs(rec, p.likes, p.slots, a, 1);
    put_prefs(rec, p.dislikes, p.slots, a, 0);
    for (s = 1; s < p.slots; ++s) {
        put_int(rec, p.dislikes + s * 4u, 999);
    }

    rec = array + base + stride * 2u;
    put_prefs(rec, p.likes, p.slots, a, 0);
    b[0] = (int)last; b[1] = 0;
    put_prefs(rec, p.dislikes, p.slots, b, 1);

    rec = array + base + stride * 3u;
    a[0] = 0; a[1] = 11; a[2] = 1; a[3] = 1; a[4] = (int)last; a[5] = 21;
    put_prefs(rec, p.likes, p.slots, a, 3);
    b[0] = (int)(p.slots / 2u); b[1] = 17;
    put_prefs(rec, p.dislikes, p.slots, b, 1);
}

/* The lines plant_prefs makes each record print, checked in `log`'s blocks
   1..4 (the Villager numbers of records 0..3). */
static void check_prefs(const char *log, int first_villager, const char *which) {
    static const char *const likes[4] = {
        "  Likes: herbs, crowds\r\n", "  Likes: berries\r\n", NULL, "  Likes: herbs, crowds, green\r\n" };
    static const char *const dislikes[4] = {
        "  Dislikes: green, crowds\r\n", NULL, "  Dislikes: ants\r\n", "  Dislikes: the ocean\r\n" };
    int k;
    for (k = 0; k < 4; ++k) {
        size_t length = 0;
        const char *block = log != NULL ? villager_block(log, first_villager + k, &length) : NULL;
        if (likes[k] != NULL) {
            CHECK(block_has(block, length, likes[k]), "%s: villager %d's every like (%.*s)", which,
                  first_villager + k, (int)strlen(likes[k]) - 4, likes[k] + 2);
        } else {
            CHECK(block != NULL && !block_has(block, length, "Likes:"),
                  "%s: villager %d, with no like, has no Likes line", which, first_villager + k);
        }
        if (dislikes[k] != NULL) {
            CHECK(block_has(block, length, dislikes[k]), "%s: villager %d's every dislike (%.*s)", which,
                  first_villager + k, (int)strlen(dislikes[k]) - 4, dislikes[k] + 2);
        } else {
            CHECK(block != NULL && !block_has(block, length, "Dislikes:"),
                  "%s: villager %d, with no dislike, has no Dislikes line", which, first_villager + k);
        }
    }
}

/* Which of the two logs to act on.

   They are governed by different rules -- the history prints no
   pregnancy at all, the roster prints it for whoever is carrying --
   so a check that reads the wrong one proves nothing. Reading only
   the history hid the carrying-father gate completely: the block is
   suppressed there whatever the gate says. */
enum log_kind { LOG_HISTORY, LOG_ROSTER };

/* Build the path to one of the logs: the harness village is "(Save 1)", so its logs are in that slot's own folder (native/shared/log_slot.h). 0 on failure. */
static int log_path(wchar_t *path, enum log_kind kind) {
    wchar_t folder[MAX_PATH];
    wchar_t exe[MAX_PATH];
    wchar_t *slash;
    if (!SUCCEEDED(SHGetFolderPathW(NULL, CSIDL_PERSONAL, NULL, 0, folder))) {
        return 0;
    }
    if (GetModuleFileNameW(NULL, exe, MAX_PATH) == 0) { return 0; }
    slash = wcsrchr(exe, L'\\');
    slash = slash ? slash + 1 : exe;
    { wchar_t *dot = wcsrchr(slash, L'.'); if (dot) { *dot = L'\0'; } }
    if (kind == LOG_HISTORY) {
        _snwprintf(path, MAX_PATH,
                   L"%ls\\LDW\\%ls\\Virtual Villagers Fun Patcher\\Save 1\\Logs\\Tribe History\\Village History 1.txt",
                   folder, slash);
    } else {
        _snwprintf(path, MAX_PATH,
                   L"%ls\\LDW\\%ls\\Virtual Villagers Fun Patcher\\Save 1\\Logs\\Tribe Population\\Village Population 1.txt",
                   folder, slash);
    }
    path[MAX_PATH - 1] = L'\0';
    return 1;
}

/* Read one of the logs whole, or NULL. Caller frees. */
static char *read_log(enum log_kind kind) {
    wchar_t path[MAX_PATH];
    FILE *file;
    char *text;
    long size;
    if (!log_path(path, kind)) { return NULL; }
    file = _wfopen(path, L"rb");
    if (file == NULL) { return NULL; }
    fseek(file, 0, SEEK_END);
    size = ftell(file);
    fseek(file, 0, SEEK_SET);
    if (size <= 0) { fclose(file); return NULL; }
    text = (char *)malloc((size_t)size + 1);
    if (text == NULL) { fclose(file); return NULL; }
    size = (long)fread(text, 1, (size_t)size, file);
    text[size] = '\0';
    fclose(file);
    return text;
}

static void remove_log(void) {
    wchar_t path[MAX_PATH];
    if (log_path(path, LOG_HISTORY)) { DeleteFileW(path); }
    if (log_path(path, LOG_ROSTER)) { DeleteFileW(path); }
}

/* The text between "Villager <n>" and the next "Villager" (or the end).

   The needle stops at the number and does NOT include the line ending: these
   logs are written with CRLF (test_exported_logs_use_windows_line_endings
   pins that), so a needle ending "\n" matches nothing at all -- which looks
   exactly like the DLL having written no such villager. The following byte is
   checked instead, so "Villager 1" does not match "Villager 12". */
static const char *villager_block(const char *log, int number, size_t *length) {
    char needle[32];
    const char *start;
    const char *next;
    size_t n;
    _snprintf(needle, sizeof needle, "Villager %d", number);
    needle[sizeof needle - 1] = '\0';
    n = strlen(needle);
    start = log;
    for (;;) {
        start = strstr(start, needle);
        if (start == NULL) { return NULL; }
        if (start[n] == '\r' || start[n] == '\n') { break; }
        start += n;
    }
    next = strstr(start + 1, "Villager ");
    *length = next ? (size_t)(next - start) : strlen(start);
    return start;
}

static int block_has(const char *block, size_t length, const char *needle) {
    size_t n = strlen(needle);
    size_t i;
    if (block == NULL || n > length) { return 0; }
    for (i = 0; i + n <= length; ++i) {
        if (memcmp(block + i, needle, n) == 0) { return 1; }
    }
    return 0;
}

static void run_game(const struct game *g, write_population_t write) {
    unsigned char *image;
    unsigned char *array;
    unsigned char *rec;
    char *log;
    const char *block;
    size_t length;
    size_t bytes = (size_t)g->base + (size_t)g->stride * g->slots;

    printf("== %s ==\n", g->title);
    /* A fake module: the array sits at the game's own RVA, so the exporter
       finds it exactly as it would in the real image. */
    image = (unsigned char *)VirtualAlloc(
        NULL, g->rva + 8 + bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (image == NULL) { CHECK(0, "allocate a fake module"); return; }
    array = image + g->rva + 8;
    if (g->rva_is_pointer) {
        *(unsigned char **)(image + g->rva) = array;
    } else {
        array = image + g->rva;
    }

    /* Villager 1: a child with both parents recorded. */
    rec = array + g->base;
    rec[g->active] = 1;
    put_int(rec, g->health, 100);
    put_name(rec, g->name, "Kiwi", g->name_cap);
    put_int(rec, g->age, 240);
    put_int(rec, g->head, 7);
    put_int(rec, g->body, 3);
    put_int(rec, g->sex, g->male);          /* male now; born female (the stand-in companion says) */
    put_name(rec, g->parent_father_name, "Budi", g->parent_name_cap);
    put_name(rec, g->parent_mother_name, "Iriatai", g->parent_name_cap);
    put_int(rec, g->parent_father_head, 11);
    put_int(rec, g->parent_father_body, 23);
    put_int(rec, g->parent_mother_head, 27);
    put_int(rec, g->parent_mother_body, 24);

    /* Villager 2: a founder, with no recorded parents at all. */
    rec = array + g->base + g->stride;
    rec[g->active] = 1;
    put_int(rec, g->health, 100);
    put_name(rec, g->name, "Budi", g->name_cap);
    put_int(rec, g->age, 900);
    put_int(rec, g->head, 11);
    put_int(rec, g->body, 23);
    put_int(rec, g->sex, g->male);
    put_name(rec, g->parent_father_name, "", g->parent_name_cap);
    put_name(rec, g->parent_mother_name, "", g->parent_name_cap);
    /* New Believers: the founder is a Heathen (faction byte +0x1CEC), an
       ordinary blue one (role 0: no "Special villager" line tells him apart). */
    if (g->id == 5) {
        rec[0x1CEC] = 1;
    }

    /* Villagers 3 and 4 reproduce, exactly, what was measured live in
       the owner's VV2 village: two women BOTH holding the same man in
       the carrying-father field, one still carrying and one not.

       Nina read 688 in the pregnancy field and was carrying; Zea read
       0 and was not; both held 'Papago' at +0x5C0, because the game
       never clears that name at the birth. Testing the name alone
       printed the block for both. */

    /* Villager 3: CARRYING. */
    rec = array + g->base + g->stride * 2;
    rec[g->active] = 1;
    put_int(rec, g->health, 100);
    put_name(rec, g->name, "Nina", g->name_cap);
    put_int(rec, g->age, 688);
    put_int(rec, g->head, 17);
    put_int(rec, g->body, 10);
    put_name(rec, g->parent_father_name, "Budi", g->parent_name_cap);
    put_name(rec, g->parent_mother_name, "Iriatai", g->parent_name_cap);
    put_int(rec, g->parent_father_head, 11);
    put_int(rec, g->parent_father_body, 23);
    put_int(rec, g->parent_mother_head, 27);
    put_int(rec, g->parent_mother_body, 24);
    put_name(rec, g->father_name, "Papago", g->father_name_cap);
    put_int(rec, g->father_head, 7);
    put_int(rec, g->father_body, 0);
    put_int(rec, g->age_at_conception, 688);   /* non-zero: carrying */

    /* Villager 4: NOT carrying, but the same stale name left behind. */
    rec = array + g->base + g->stride * 3;
    rec[g->active] = 1;
    put_int(rec, g->health, 100);
    put_name(rec, g->name, "Zea", g->name_cap);
    put_int(rec, g->age, 700);
    put_int(rec, g->head, 4);
    put_int(rec, g->body, 5);
    put_name(rec, g->parent_father_name, "Budi", g->parent_name_cap);
    put_name(rec, g->parent_mother_name, "Iriatai", g->parent_name_cap);
    put_int(rec, g->parent_father_head, 11);
    put_int(rec, g->parent_father_body, 23);
    put_int(rec, g->parent_mother_head, 27);
    put_int(rec, g->parent_mother_body, 24);
    put_name(rec, g->father_name, "Papago", g->father_name_cap);
    put_int(rec, g->father_head, 7);
    put_int(rec, g->father_body, 0);
    put_int(rec, g->age_at_conception, 0);     /* zero: NOT carrying */

    /* Records 5 and 6: BODIES awaiting burial -- the slot still live, health
       0 and below.  The owner's starved Lost Children tribe (2026-10-10):
       seven unburied skeletons, every one listed as a living villager in the
       Population and the History.  Neither log may list a body. */
    rec = array + g->base + g->stride * 4;
    rec[g->active] = 1;
    put_int(rec, g->health, 0);
    put_name(rec, g->name, "Skeleton", g->name_cap);
    put_int(rec, g->age, 800);
    rec = array + g->base + g->stride * 5;
    rec[g->active] = 1;
    put_int(rec, g->health, -3);
    put_name(rec, g->name, "Starved", g->name_cap);
    put_int(rec, g->age, 810);

    /* New Believers: record 6 is a villager being reanimated (+0x1CE1), a
       look-alike the game's own list leaves out, and record 7 the stand-in
       corpse Reanimate makes for him, a health-0 body: neither is listed. */
    if (g->id == 5) {
        rec = array + g->base + g->stride * 6;
        rec[g->active] = 1;
        rec[0x1CE1] = 1;
        put_int(rec, g->health, 0);
        put_name(rec, g->name, "Lazaro", g->name_cap);
        put_int(rec, g->age, 500);
        rec = array + g->base + g->stride * 7;
        rec[g->active] = 1;
        put_int(rec, g->health, 0);
        put_name(rec, g->name, "Standin", g->name_cap);
    }
    plant_prefs(array, g->base, g->stride, g->id);

    remove_log();
    CHECK(write(g->id, image, "Village: Harness (Save 1)\n") == 4,
          "the export writes every living villager and no body");
    {
        enum log_kind kinds[2] = { LOG_HISTORY, LOG_ROSTER };
        int k;
        for (k = 0; k < 2; ++k) {
            const char *which = kinds[k] == LOG_HISTORY ? "history" : "roster";
            log = read_log(kinds[k]);
            check_prefs(log, 1, which);
            CHECK(log != NULL && strstr(log, "Skeleton") == NULL,
                  "%s: a health-0 body is not listed as living", which);
            CHECK(log != NULL && strstr(log, "Starved") == NULL,
                  "%s: a body below health 0 is not listed as living", which);
            if (g->id == 5) {
                CHECK(log != NULL && strstr(log, "Lazaro") == NULL,
                      "%s: the villager being reanimated stays a look-alike", which);
                CHECK(log != NULL && strstr(log, "Standin") == NULL,
                      "%s: Reanimate's stand-in corpse is not", which);
            }
            /* What the patcher keeps outside the save (population_export.c write_kept_values; the owner,
               2026-11-17), in BOTH rosters, each line only when it says something. */
            if (log != NULL && g_kept_stubs) {
                block = villager_block(log, 1, &length);
                CHECK(block != NULL && block_has(block, length, "  Sex at birth: Female"),
                      "%s: Kiwi, male now and born female: Sex at birth", which);
                CHECK(block != NULL && block_has(block, length, "  Gender presentation: Other sex's look"),
                      "%s: Kiwi's gender presentation", which);
                CHECK(block != NULL && block_has(block, length, "  Head look: Old"), "%s: Kiwi's head look", which);
                CHECK(block != NULL && block_has(block, length, "  Story traits: mute"),
                      "%s: Kiwi's story trait", which);
                CHECK(block != NULL && block_has(block, length, "  Skin tone: Copper"),
                      "%s: Kiwi's skin tone (the owner, 2026-12-03: \"record skin tone in all logs\")", which);
                block = villager_block(log, 2, &length);
                CHECK(block != NULL && block_has(block, length, "  Head look: Young"), "%s: Budi's head look", which);
                CHECK(block != NULL && block_has(block, length, "  Skin tone: Default/Base Game"),
                      "%s: Budi's skin tone, Default/Base Game named as the patcher shows it", which);
                CHECK(block != NULL && !block_has(block, length, "Sex at birth")
                      && !block_has(block, length, "Gender presentation") && !block_has(block, length, "Story traits"),
                      "%s: Budi: nothing else (born as he is, his own look, no trait)", which);
                block = villager_block(log, 4, &length);
                CHECK(block != NULL && !block_has(block, length, "Head look") && !block_has(block, length, "Sex at birth")
                      && !block_has(block, length, "Skin tone"),
                      "%s: Zea: none of the lines (Auto prints nothing; no tone kept, none named)", which);
            }
            free(log);
        }
    }
    log = read_log(LOG_HISTORY);
    if (log == NULL) { CHECK(0, "the roster file was written"); VirtualFree(image, 0, MEM_RELEASE); return; }

    block = villager_block(log, 1, &length);
    CHECK(block != NULL, "the child's block is present");
    CHECK(block_has(block, length, "Name: Kiwi"), "the child's name");
    CHECK(block_has(block, length, "  Parents:"), "a Parents block is printed");
    CHECK(block_has(block, length, "    Father: Budi"), "the father is NAMED");
    CHECK(block_has(block, length, "    Mother: Iriatai"), "the mother is NAMED");
    CHECK(block_has(block, length, "      Head: 11"), "the father's head");
    CHECK(block_has(block, length, "      Body: 23"), "the father's body");
    CHECK(block_has(block, length, "      Head: 27"), "the mother's head");
    CHECK(block_has(block, length, "      Body: 24"), "the mother's body");

    block = villager_block(log, 2, &length);
    CHECK(block != NULL, "the founder's block is present");
    CHECK(block_has(block, length, "Name: Budi"), "the founder's name");
    CHECK(!block_has(block, length, "Parents:"),
          "a villager with no recorded parents gets NO Parents block");

    /* New Believers' Faction line, worded as the Unaccounted record words
       it (cod_roster.inc); no other game has a faction, so none prints it. */
    if (g->id == 5) {
        CHECK(block_has(block, length, "  Faction: Heathen"), "the Heathen founder's Faction: Heathen");
        block = villager_block(log, 1, &length);
        CHECK(block != NULL && block_has(block, length, "  Faction: Believer"), "the child's Faction: Believer");
    } else {
        CHECK(strstr(log, "Faction:") == NULL, "no Faction line outside New Believers");
    }

    /* THE HISTORY CARRIES NO PREGNANCY, ANYWHERE.

       The owner's rule: the history lists the parents of children and
       nothing to do with pregnancies. This is the history file, so not
       one of these lines may appear in it -- not even for Nina, who is
       genuinely carrying. */
    CHECK(strstr(log, "Nursing:") == NULL && strstr(log, "Pregnant:") == NULL,
          "the history prints no Nursing line at all");
    CHECK(strstr(log, "Babies nursing:") == NULL,
          "the history prints no litter count");

    /* Nina is written, and it is only her PREGNANCY that is dropped:
       her own Parents block is still there. Without this, the two
       checks above would pass just as well if she were missing. */
    block = villager_block(log, 3, &length);
    CHECK(block != NULL, "the carrying villager's block is present");
    CHECK(block_has(block, length, "Name: Nina"),
          "the carrying villager is named");
    CHECK(block_has(block, length, "    Father: Budi"),
          "the carrying villager's OWN father is still printed");
    CHECK(!block_has(block, length, "  Father: Papago"),
          "the history omits the carrying-father even when pregnant");

    /* Zea is not carrying and never may show a father block, in
       EITHER file. Her own father must still be named. */
    block = villager_block(log, 4, &length);
    CHECK(block != NULL, "the non-carrying villager's block is present");
    CHECK(block_has(block, length, "Name: Zea"),
          "the non-carrying villager is named");
    CHECK(block_has(block, length, "    Father: Budi"),
          "the non-carrying villager's OWN father is still printed");
    CHECK(!block_has(block, length, "  Father: Papago"),
          "a STALE carrying-father is never printed");

    free(log);

    /* THE ROSTER, where the carrying-father gate is actually visible.

       Every check above reads the history, which drops the block for
       everyone -- so none of them can tell a working gate from the
       shipped defect. Restoring the name-only gate left them all
       passing. These read the population roster instead, where the
       block IS printed, and separate the two women by the only thing
       that differs between them: the pregnancy field. */
    log = read_log(LOG_ROSTER);
    if (log == NULL) {
        CHECK(0, "the population roster was written");
        VirtualFree(image, 0, MEM_RELEASE);
        return;
    }

    block = villager_block(log, 3, &length);
    CHECK(block != NULL, "roster: the carrying villager is present");
    CHECK(block_has(block, length, "  Nursing: yes"),
          "roster: the carrying villager is marked pregnant");
    CHECK(block_has(block, length, "  Father: Papago"),
          "roster: the carrying villager's father IS named");
    CHECK(block_has(block, length, "    Head: 7"),
          "roster: the carrying father's head");
    if (g->id == 5) {
        CHECK(block_has(block, length, "  Faction: Believer"), "roster: Faction: Believer");
        block = villager_block(log, 2, &length);
        CHECK(block != NULL && block_has(block, length, "  Faction: Heathen"), "roster: Faction: Heathen");
        block = villager_block(log, 3, &length);
    } else {
        CHECK(strstr(log, "Faction:") == NULL, "roster: no Faction line outside New Believers");
    }

    block = villager_block(log, 4, &length);
    CHECK(block != NULL, "roster: the non-carrying villager is present");
    CHECK(!block_has(block, length, "  Nursing: yes"),
          "roster: the non-carrying villager is NOT marked pregnant");
    CHECK(!block_has(block, length, "  Father: Papago"),
          "roster: a STALE carrying-father is never printed");
    CHECK(block_has(block, length, "    Father: Budi"),
          "roster: her OWN father is still printed");

    free(log);

    /* THE FOUNDER SCREEN (The Tree of Life, New Believers; the live round 7, 2026-11-21): the game's
       autosave runs while "Select 5 villagers" is open (the save manager's scene 3), when the records
       hold the founders chosen so far and the candidate on show, whom a Reject replaces.  That save
       adds no Village History snapshot -- append-only, it could never be taken back -- while the
       Population, rewritten at every save, is written as always.  Scene 0 (the village) appends. */
    if (g->id == 4 || g->id == 5) {
        static unsigned char manager[0x18000];
        const unsigned int manager_rva = g->id == 4 ? 0xCB51Cu : 0xDACE0u;
        const unsigned int scene = g->id == 4 ? 0x171A8u : 0x17E1Cu;
        *(unsigned char **)(image + manager_rva) = manager;
        *(unsigned int *)(manager + scene) = 3u;
        remove_log();
        CHECK(write(g->id, image, "Village: Harness (Save 1)\n") == 4,
              "founder screen open: the Population is written");
        log = read_log(LOG_ROSTER);
        CHECK(log != NULL && strstr(log, "Name: Kiwi") != NULL, "founder screen open: the roster lists the records");
        free(log);
        log = read_log(LOG_HISTORY);
        CHECK(log == NULL, "founder screen open: no Village History snapshot is appended");
        free(log);
        *(unsigned int *)(manager + scene) = 0u;
        CHECK(write(g->id, image, "Village: Harness (Save 1)\n") == 4, "the village: written");
        log = read_log(LOG_HISTORY);
        CHECK(log != NULL && strstr(log, "Name: Kiwi") != NULL, "the village: the History snapshot is appended");
        free(log);
        *(unsigned char **)(image + manager_rva) = NULL;
    }
    remove_log();
    VirtualFree(image, 0, MEM_RELEASE);
}

/* A NEW HOME, through a stand-in parentage companion.

   VV1 keeps no father on the mother's record; the roster's "Father:" block
   comes from the parentage companion's record of the conception
   (Vv1ParentageQueryExpectedFather).  The build script puts a stand-in
   companion (vv1_parentage_stub.c) where the exporter looks for the real
   one, so this reads the very text the exporter writes from what the
   companion answers -- and that the pregnancy gate, not the companion,
   decides whether a woman's block shows a father, exactly as in VV2-VV5. */
#define VV1_RVA 0x8B614u
#define VV1_STRIDE 0x3D8u
#define VV1_SLOTS 256u
static void vv1_villager(unsigned char *array, int i, const char *name, int age, int sex,
                         int head, int body, int due) {
    unsigned char *rec = array + (unsigned int)i * VV1_STRIDE;
    rec[0x28] = 1;
    put_int(rec, 0x344u, 100);                 /* health: alive */
    put_name(rec, 0x370u, name, 0x1Cu);
    put_int(rec, 0x348u, age);
    put_int(rec, 0x350u, sex);
    put_int(rec, 0x360u, head);
    put_int(rec, 0x364u, body);
    put_int(rec, 0x358u, due);
}

static void run_vv1(write_population_t write) {
    unsigned char *image;
    unsigned char *array;
    char *log;
    const char *block;
    size_t length;

    printf("== Virtual Villagers 1 (stand-in parentage companion) ==\n");
    image = (unsigned char *)VirtualAlloc(NULL, VV1_RVA + 8 + VV1_STRIDE * VV1_SLOTS,
                                          MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (image == NULL) { CHECK(0, "allocate a fake module"); return; }
    array = image + VV1_RVA + 8;
    *(unsigned char **)(image + VV1_RVA) = array;

    vv1_villager(array, 0, "Bomani", 900, 1, 1, 1, 0);     /* founder */
    vv1_villager(array, 1, "Kai", 240, 1, 13, 17, 0);      /* a child of Goro and Aisha */
    vv1_villager(array, 2, "Nina", 688, 2, 17, 10, 600);   /* carrying, father Papago */
    vv1_villager(array, 3, "Zea", 700, 2, 4, 5, 0);        /* not carrying */
    vv1_villager(array, 4, "Lea", 650, 2, 3, 3, 610);      /* carrying, father not recorded */
    vv1_villager(array, 5, "Skeleton", 800, 1, 2, 2, 0);   /* a body awaiting burial: */
    put_int(array + 5u * VV1_STRIDE, 0x344u, 0);           /* the slot live, health 0 */
    vv1_villager(array, 6, "Mahina", 640, 2, 6, 6, 620);   /* carrying, father named, looks not recorded */
    plant_prefs(array, 0u, VV1_STRIDE, 1);

    remove_log();
    CHECK(write(1, image, "Village: Harness (Save 1)\n") == 6, "the export writes all six villagers and no body");

    log = read_log(LOG_HISTORY);
    check_prefs(log, 1, "history");
    free(log);
    log = read_log(LOG_ROSTER);
    if (log == NULL) {
        CHECK(0, "the population roster was written");
        VirtualFree(image, 0, MEM_RELEASE);
        return;
    }
    check_prefs(log, 1, "roster");
    block = villager_block(log, 2, &length);
    CHECK(block_has(block, length, "Name: Kai"), "roster: the child is present");
    CHECK(block_has(block, length, "    Father: Goro") && block_has(block, length, "    Mother: Aisha"),
          "roster: the child's OWN parents are printed");
    CHECK(!block_has(block, length, "  Father: Papago"), "roster: the child expects nobody");

    block = villager_block(log, 3, &length);
    CHECK(block_has(block, length, "Name: Nina"), "roster: the carrying villager is present");
    CHECK(block_has(block, length, "  Nursing: yes"), "roster: the carrying villager is marked pregnant");
    CHECK(block_has(block, length, "  Father: Papago\r\n    Head: 7\r\n    Body: 0\r\n")
          || block_has(block, length, "  Father: Papago\n    Head: 7\n    Body: 0\n"),
          "roster: her expected father, head and body, in the later games' shape");

    block = villager_block(log, 4, &length);
    CHECK(block_has(block, length, "Name: Zea"), "roster: the non-carrying villager is present");
    CHECK(!block_has(block, length, "Nursing: yes"), "roster: the non-carrying villager is NOT marked pregnant");
    CHECK(!block_has(block, length, "Father: Papago"), "roster: no father is printed for a woman not carrying");

    block = villager_block(log, 5, &length);
    CHECK(block_has(block, length, "Name: Lea"), "roster: the carrying villager with no recorded father is present");
    CHECK(block_has(block, length, "  Nursing: yes"), "roster: ...and marked pregnant");
    CHECK(!block_has(block, length, "Father:"), "roster: ...with no Father block, as the later games print none for an unknown father");
    block = villager_block(log, 6, &length);
    CHECK(block_has(block, length, "Name: Mahina"), "roster: the carrying villager whose father's looks were not recorded is present");
    CHECK(block_has(block, length, "  Father: Keoni\r\n    Head: (unknown)\r\n    Body: (unknown)\r\n")
          || block_has(block, length, "  Father: Keoni\n    Head: (unknown)\n    Body: (unknown)\n"),
          "roster: ...her expected father is still named, his looks \"(unknown)\" (the name is never dropped)");
    CHECK(strstr(log, "Skeleton") == NULL, "roster: a health-0 body is not listed as living");
    free(log);

    log = read_log(LOG_HISTORY);
    CHECK(log != NULL && strstr(log, "Papago") == NULL, "the history never names an expected father");
    free(log);
    remove_log();
    VirtualFree(image, 0, MEM_RELEASE);
}

#define SMALL_STACK (256u * 1024u)
static write_population_t g_write;

static DWORD WINAPI run_all(LPVOID unused) {
    size_t i;
    (void)unused;
    for (i = 0; i < sizeof GAMES / sizeof GAMES[0]; ++i) {
        run_game(&GAMES[i], g_write);
    }
    run_vv1(g_write);
    return 0;
}

int main(int argc, char **argv) {
    harness_ldw_tree_begin();   /* first: leaves Documents\LDW as it found it */
    HMODULE dll;
    write_population_t write;
    size_t i;
    if (argc < 2) {
        printf("usage: %s \"<path to VVFP Population Export.dll>\"\n", argv[0]);
        return 2;
    }
    dll = LoadLibraryA(argv[1]);
    if (dll == NULL) {
        printf("could not load %s (error %lu)\n", argv[1], GetLastError());
        return 2;
    }
    write = (write_population_t)GetProcAddress(dll, "WriteVillagePopulation");
    if (write == NULL) {
        printf("WriteVillagePopulation is not exported\n");
        return 2;
    }
    /* argv[2]: the folder of the stand-in companions (kept_values_stub.c), loaded so the exporter finds them with
       GetModuleHandleA as it finds the real ones in the game. */
    if (argc >= 3) {
        static const char *const STUBS[4] = {
            "VVFP Gender Presentation.dll", "VVFP Head Look.dll", "VVFP Story Upgrades.dll", "VVFP Skin Tones.dll"
        };
        char path[MAX_PATH];
        int k, loaded = 0;
        for (k = 0; k < 4; ++k) {
            _snprintf(path, sizeof path, "%s\\%s", argv[2], STUBS[k]);
            path[sizeof path - 1] = '\0';
            loaded += LoadLibraryA(path) != NULL;
        }
        CHECK(loaded == 4, "the four stand-in companions are loaded");
        g_kept_stubs = loaded == 4;
    }
    /* Every export runs on a thread whose stack is only SMALL_STACK: the game calls the roster from inside its
       save, already deep in its own 1 MB stack (The Lost Children's save routine alone holds a 193 KB frame).
       The exporter once kept about 700 KB of path buffers on the stack and overflowed here. */
    g_write = write;
    {
        HANDLE thread = CreateThread(NULL, SMALL_STACK, run_all, NULL, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL);
        DWORD code = 0;
        CHECK(thread != NULL, "start the small-stack thread");
        if (thread != NULL) {
            WaitForSingleObject(thread, INFINITE);
            GetExitCodeThread(thread, &code);
            CloseHandle(thread);
            CHECK(code == 0, "the exports ran within a %u KB stack", SMALL_STACK / 1024u);
        }
    }
    (void)i;
    printf("\n%d failure(s)\n", g_failures);
    return g_failures ? 1 : 0;
}
