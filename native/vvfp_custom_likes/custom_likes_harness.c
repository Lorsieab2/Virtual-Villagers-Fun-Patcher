/* The custom likes and dislikes against real files on disk and records laid out as each game's own
   (tests/test_custom_likes.py runs it through scripts/build_custom_likes_harness.ps1).  The companion is compiled
   here unchanged; only what it asks of the game is replaced: the records, the slot, the founder screen, the clock,
   and the save folder -- a fresh folder under %TEMP%, never the player's Documents\LDW. */
#include <stdio.h>
#include <windows.h>
#include <string.h>

static int g_fail_writes;
static BOOL WINAPI harness_write(HANDLE h, LPCVOID data, DWORD size, LPDWORD wrote, LPOVERLAPPED o) {
    if (g_fail_writes) {
        *wrote = 0;
        SetLastError(ERROR_DISK_FULL);
        return FALSE;
    }
    return WriteFile(h, data, size, wrote, o);
}
#define VV_SIDECAR_WRITE_FILE harness_write
static DWORD g_ticks = 100000;
#define VV_SIDECAR_TICKS() g_ticks
#define VV_FOREIGN_TICKS() g_ticks
#define GetTickCount() g_ticks

static char g_root[MAX_PATH];
#define VVFP_CUSTOM_LIKES_HARNESS
#include "vvfp_custom_likes.c"
#include "../shared/save_reset.h"

static int failures;
static void check(int ok, const char *what) {
    printf("  [%s] VV%d %s\n", ok ? "PASS" : "FAIL", g_game, what);
    failures += !ok;
}

int vv_save_folder(char *out, int reserve) {
    if (lstrlenA(g_root) + reserve >= MAX_PATH) {
        return 0;
    }
    lstrcpyA(out, g_root);
    CreateDirectoryA(out, NULL);
    return 1;
}
int vv_save_folder_w(wchar_t *out, int reserve) {
    char narrow[MAX_PATH];
    return vv_save_folder(narrow, reserve) && MultiByteToWideChar(CP_ACP, 0, narrow, -1, out, MAX_PATH) > 0;
}
int vv_save_subfolder(char *out, const char *sub, int reserve) {
    char built[MAX_PATH];
    const char *p;
    if (!vv_save_folder(built, lstrlenA(sub) + 1 + reserve)) {
        return 0;
    }
    lstrcatA(built, "\\");
    for (p = sub; *p; ++p) {
        if (*p == '\\') {
            CreateDirectoryA(built, NULL);
        }
        built[lstrlenA(built) + 1] = '\0';
        built[lstrlenA(built)] = *p;
    }
    CreateDirectoryA(built, NULL);
    lstrcpyA(out, built);
    return 1;
}
int vv_save_subfolder_w(wchar_t *out, const wchar_t *sub, int reserve) {
    char s[MAX_PATH], narrow[MAX_PATH];
    WideCharToMultiByte(CP_ACP, 0, sub, -1, s, MAX_PATH, NULL, NULL);
    return vv_save_subfolder(narrow, s, reserve) && MultiByteToWideChar(CP_ACP, 0, narrow, -1, out, MAX_PATH) > 0;
}

static unsigned char *rec(int i) {
    return g_harness_records + (size_t)i * LAYOUT[g_game].stride;
}
static int *list(int i, int which) {
    return (int *)(rec(i) + (which == CL_LIKE ? LAYOUT[g_game].likes : LAYOUT[g_game].dislikes));
}
static void put(int i, const char *name, const char *father, int age) {
    const cl_layout *l = &LAYOUT[g_game];
    rec(i)[l->present] = 1;
    memset(rec(i) + l->name, 0, l->name_bytes);
    lstrcpynA((char *)rec(i) + l->name, name, (int)l->name_bytes);
    if (l->family != 0) {
        *(int *)(rec(i) + l->family) = father[0];
    } else {
        lstrcpynA((char *)rec(i) + l->father, father, CL_PARENT_BYTES);
    }
    *(int *)(rec(i) + l->age) = age;
}
static void empty_lists(int i) {
    memset(list(i, CL_LIKE), 0xFF, (size_t)LAYOUT[g_game].places * 4u);
    memset(list(i, CL_DISLIKE), 0xFF, (size_t)LAYOUT[g_game].places * 4u);
}
/* The game makes a villager in record i: two picks, then this companion, then the name. */
static void make(int i, const char *name, const char *father, int age, int like, int dislike) {
    rec(i)[LAYOUT[g_game].present] = 0;
    empty_lists(i);
    list(i, CL_LIKE)[0] = like;
    list(i, CL_DISLIKE)[0] = dislike;
    cl_picked(rec(i));
    put(i, name, father, age);
}
static void looks(int n) {
    while (n-- > 0) {
        g_ticks += 600;
        cl_look();
    }
}
static const char *shown(int i, int which) {
    int k;
    for (k = 0; k < LAYOUT[g_game].places; ++k) {
        const char *t = cl_shown(rec(i), which, list(i, which)[k]);
        if (t != NULL) {
            return t;
        }
    }
    return "";
}
static int is(int i, int which, const char *text) {
    return strcmp(shown(i, which), text) == 0;
}
static void words(const char *text, unsigned int stock) {
    lstrcpyA(g_data, text);
    cl_parse(0);
    g_stock_words = stock;
}
/* The game is closed and opened again: everything this companion held in memory is gone. */
static void restart(void) {
    g_have_roster = 0;
    g_slot = 0;
    memset(g_look, 0, sizeof g_look);
    memset(g_look_id, 0, sizeof g_look_id);
    memset(g_blob, 0, sizeof g_blob);
    memset(g_roster, 0, sizeof g_roster);
    memset(g_is_new, 0, sizeof g_is_new);
    memset(g_new, 0, sizeof g_new);
    memset(g_new_id, 0, sizeof g_new_id);
    memset(g_seen, 0, sizeof g_seen);
}
static int file_of(int slot, char *path) {
    wsprintfA(path, "%s\\Virtual Villagers Fun Patcher\\Save %d\\Data\\Custom Likes\\Custom Likes - Save %d.dat", g_root,
              slot, slot);
    return GetFileAttributesA(path) != INVALID_FILE_ATTRIBUTES;
}

static void village(int game) {
    char path[MAX_PATH], line[256];
    unsigned char *keep;
    const cl_layout *l;
    int i, n, stock, custom, carrier_ok, clash;
    g_game = game;
    l = &LAYOUT[game];
    g_installed = 1;
    g_harness_count = game <= 2 ? 256 : 150;
    g_harness_slot = 2;
    wsprintfA(g_root, "%s\\vvfp_custom_likes_harness_%d", getenv("TEMP"), game);
    CreateDirectoryA(g_root, NULL);
    g_harness_founders = 0;
    g_harness_records = VirtualAlloc(NULL, (size_t)HL_MAX * l->stride, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    restart();

    /* The chance: S = 3 of the game's, one of the player's -> 1 pick in 4; two -> 2 in 5. */
    words("kites\nracing = 38\n", 3);
    check(g_word_count == 2 && g_words[0].effect == -1 && g_words[1].effect == 38, "reads the list and its effects");
    stock = custom = clash = 0;
    carrier_ok = 1;
    for (i = 0; i < 20000; ++i) {
        const char *a, *b;
        make(0, "Ari", "Bo", 400, 5, 6);
        a = shown(0, CL_LIKE);
        b = shown(0, CL_DISLIKE);
        custom += a[0] != 0;
        stock += a[0] == 0;
        if (a[0] == 0 && list(0, CL_LIKE)[0] != 5) {
            carrier_ok = 0;
        }
        if (strcmp(a, "racing") == 0 && list(0, CL_LIKE)[0] != 38) {
            carrier_ok = 0;
        }
        if (strcmp(a, "kites") == 0 && memchr(CARRIERS, list(0, CL_LIKE)[0], sizeof CARRIERS) == NULL) {
            carrier_ok = 0;
        }
        clash += (a[0] != 0 && strcmp(a, b) == 0) || list(0, CL_LIKE)[0] == list(0, CL_DISLIKE)[0];
    }
    check(custom > 7600 && custom < 8400, "every word is equally likely: 2 custom of 5");
    check(carrier_ok, "an effect is its own word's number, no effect a word nothing asks for, a game's pick untouched");
    check(clash == 0, "never one word twice, nor one number in both lists");
    for (i = n = 0; i < 2000; ++i) {
        make(0, "Ari", "Bo", 400, 38, 6);
        n += strcmp(shown(0, CL_DISLIKE), "racing") == 0;
    }
    /* like running itself: racing may take that like's own place, or be refused beside it */
    check(n > 0, "racing may be given when the like it clashed with became something else");

    /* A village of five, one with both. */
    words("kites\nracing = 38\n", 0);    /* every pick is a custom one */
    restart();
    memset(g_harness_records, 0, (size_t)HL_MAX * l->stride);
    for (i = 0; i < g_harness_count; ++i) {
        empty_lists(i);
    }
    put(0, "Ari", "Xa", 500);
    list(0, CL_LIKE)[0] = 21;            /* one who was there before, and really likes green */
    put(1, "Bo", "Xb", 600);
    put(2, "Cy", "Xc", 700);
    looks(6);
    check(is(0, CL_LIKE, ""), "a villager who was there keeps the game's word");
    check(!file_of(2, path), "nothing is written for a village with none");
    make(3, "Di Kealoha", "Bo", 0, 5, 6);
    check(shown(3, CL_LIKE)[0] != 0 && shown(3, CL_DISLIKE)[0] != 0, "a newborn's words show at once");
    lstrcpyA(line, shown(3, CL_LIKE));
    /* a twin: a copy of her, named otherwise */
    memcpy(rec(4), rec(3), l->stride);
    put(4, "Eo", "Bo", 0);
    looks(3);
    check(is(3, CL_LIKE, line) && is(4, CL_LIKE, line), "a twin has the same words");
    check(file_of(2, path), "they are kept in the save's own folder");
    restart();
    check(is(3, CL_LIKE, ""), "(memory is empty after a restart)");
    looks(6);
    check(is(3, CL_LIKE, line) && is(4, CL_LIKE, line) && shown(3, CL_DISLIKE)[0] != 0, "after a restart they are back");
    check(is(0, CL_LIKE, ""), "...and the villager who likes green still likes green");

    /* Renamed, a new last name, a title: the same villager. */
    put(3, "Zed", "Bo", 40);
    looks(2);
    check(is(3, CL_LIKE, line), "a renamed villager keeps them");
    put(3, "Zed Makoa II", "Bo", 60);
    looks(2);
    check(is(3, CL_LIKE, line), "...and with another last name and a numeral");
    /* The player's list changes: nothing changes for those who have one. */
    words("sea glass\n", 0);
    check(is(3, CL_LIKE, line), "a later change of the list changes no villager");
    words("kites\nracing = 38\n", 0);

    /* An event replaces the dislike: its word goes, the like stays. */
    list(3, CL_DISLIKE)[0] = 9;
    looks(2);
    check(is(3, CL_DISLIKE, "") && is(3, CL_LIKE, line), "a dislike an event took away takes its word with it");

    /* Bo dies; the save is loaded again, packed: everyone below moves down. */
    keep = g_harness_records;
    memmove(rec(1), rec(2), l->stride);
    memmove(rec(2), rec(3), l->stride);
    memmove(rec(3), rec(4), l->stride);
    memset(rec(4), 0, l->stride);
    empty_lists(4);
    restart();
    looks(6);
    check(is(2, CL_LIKE, line) && is(3, CL_LIKE, line) && is(1, CL_LIKE, ""), "after a packed load each word is on its villager");
    check(keep == g_harness_records, "(same records)");

    /* A newborn in a dead villager's record has their own. */
    make(2, "Fi", "Ari", 0, -1, -1);
    looks(2);
    check(is(2, CL_LIKE, "") && is(2, CL_DISLIKE, ""), "a newborn in that record with none has none");

    /* The founder screen: candidates, one moved, one never chosen. */
    restart();
    memset(g_harness_records, 0, (size_t)HL_MAX * l->stride);
    for (i = 0; i < g_harness_count; ++i) {
        empty_lists(i);
    }
    g_harness_slot = 5;
    g_harness_founders = 1;
    words("aa = 38\n", 0);
    make(0, "Una", "Q", 400, 5, -1);
    looks(1);
    words("bb = 38\n", 0);
    make(1, "Vic", "R", 400, 5, -1);
    looks(1);
    words("cc = 38\n", 0);
    make(2, "Wes", "S", 400, 5, -1);
    looks(1);
    check(!file_of(5, path), "nothing is written while the founders are being chosen");
    /* X on Una: Vic and Wes move down; the next candidate is made in record 2. */
    memcpy(rec(0), rec(1), l->stride);
    memcpy(rec(1), rec(2), l->stride);
    words("dd = 38\n", 0);
    make(2, "Yan", "T", 400, 5, -1);
    check(is(0, CL_LIKE, "bb") && is(1, CL_LIKE, "cc") && is(2, CL_LIKE, "dd"), "moved founders keep their own words");
    g_harness_founders = 0;
    looks(6);
    check(is(0, CL_LIKE, "bb") && is(1, CL_LIKE, "cc") && is(2, CL_LIKE, "dd") && file_of(5, path),
          "...and in the new village");
    /* A candidate nobody chose, then another save with the same like in that record. */
    make(5, "Zoe", "U", 400, 5, -1);
    looks(1);
    make(5, "Zia", "U", 400, 5, -1);
    cl_settle_new();
    put(5, "Olu", "V", 900);             /* the loaded villager: also likes word 38 */
    looks(3);
    check(is(5, CL_LIKE, ""), "a loaded villager never gets a gone candidate's word");

    /* A write that fails; Start Over deletes the file of its own save only. */
    lstrcpyA(line, shown(0, CL_LIKE));
    g_fail_writes = 1;
    make(6, "Ulf", "W", 0, 5, -1);
    looks(2);
    g_fail_writes = 0;
    restart();
    looks(6);
    check(is(0, CL_LIKE, line), "a write that fails leaves the file as it was");
    words("late = 38\n", 0);
    make(6, "Una", "Y", 0, 5, -1);
    g_fail_writes = 1;
    looks(2);
    g_fail_writes = 0;
    looks(1);                            /* nothing in the village changed since */
    restart();
    looks(6);
    check(is(6, CL_LIKE, "late"), "...and is tried again once files can be written");
    vv_reset_slot_state(game, 5, "Village: Test (Save 5)\n");
    check(!file_of(5, path) && file_of(2, path), "Start Over deletes that save's file and no other's");
    VirtualFree(g_harness_records, 0, MEM_RELEASE);
    g_harness_records = NULL;
}

static void parsing(void) {
    char long_word[200];
    g_game = 3;
    words("\xEF\xBB\xBF# a note\r\n  sea glass  \r\n\r\nracing = 38\r\nracing\r\nbad,comma\r\n100%\r\nzip = x\r\nzap =\r\n"
          "far = 99\r\ncaf\xC3\xA9\r\n\xE6\xB5\xB7\r\n\xFF\xFE\r\n", 79);
    check(g_word_count == 3 && strcmp(g_words[0].text, "sea glass") == 0 && strcmp(g_words[1].text, "racing") == 0
          && strcmp(g_words[2].text, "caf\xE9") == 0, "keeps good lines only, accents as Windows-1252");
    words("\xC5\xA0" "ah\n", 79);
    check(g_word_count == 1 && strcmp(g_words[0].text, "\x8A" "ah") == 0, "S with caron is one Windows-1252 byte");
    memset(long_word, 'x', 80);
    lstrcpyA(long_word + 80, "\nok\n");
    words(long_word, 79);
    check(g_word_count == 1, "a word too long is left out");
    lstrcpyA(g_data, "\xE6\xB5\xB7\n");
    cl_parse(1);
    check(g_word_count == 1, "a letter outside Windows-1252 only when the game draws UTF-8");
}

/* The line the game builds, with each stand-in's word replaced. */
static void lines(void) {
    char text[256];
    int i;
    g_game = 2;
    g_harness_count = 4;
    g_harness_slot = 5;
    g_harness_records = VirtualAlloc(NULL, 4u * LAYOUT[2].stride, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    restart();
    for (i = 0; i < 4; ++i) {
        empty_lists(i);
    }
    words("racing = 38\n", 0);
    make(0, "Ari", "Bo", 400, 5, -1);
    list(0, CL_LIKE)[7] = 21;            /* later places, as events leave them */
    list(0, CL_LIKE)[9] = 3;
    g_new_lists[0] = cl_picks_hash(rec(0));
    lstrcpyA(text, " running, green, laundry");
    cl_replace(rec(0), CL_LIKE, text, sizeof text);
    check(strcmp(text, " racing, green, laundry") == 0, "only the stand-in's word is replaced");
    lstrcpyA(text, "running,green,laundry");
    cl_replace(rec(0), CL_DISLIKE, text, sizeof text);
    check(strcmp(text, "running,green,laundry") == 0, "the other list's line is not");
    lstrcpyA(text, "running,green");
    cl_replace(rec(0), CL_LIKE, text, 10);
    check(strcmp(text, "running,green") == 0, "a line that would not fit is left as the game made it");
    VirtualFree(g_harness_records, 0, MEM_RELEASE);
}

int main(void) {
    int game;
    wsprintfA(g_root, "%s", getenv("TEMP"));
    lstrcatA(g_root, "\\vvfp_custom_likes_harness");
    CreateDirectoryA(g_root, NULL);
    parsing();
    lines();
    for (game = 1; game <= 5; ++game) {
        village(game);
    }
    printf("failures: %d\n", failures);
    return failures != 0;
}
