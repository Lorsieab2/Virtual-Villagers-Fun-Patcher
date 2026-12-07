/* The Daily changes records (cod_daily.inc), one game a run.  32-bit.

   The companion's whole source is compiled in as the TEST build, with the Documents folder redirected to the folder
   on the command line (nothing is ever written under the real Documents\LDW), and "VVFP Parentage Export.dll"'s
   WriteVillageRecord replaced by a recorder.  The village's saves are what the hook after the game's save call
   does (roster_reconcile); the game day is the villagers' last-update time, set here as the game's tick sets it.

     1. The first save keeps the day; nothing is written.
     2. Practice and a lost bit of health the same day: nothing at that save.
     3. The next game day: ONE record for the villager who changed (each skill old -> new, health old -> new), none
        for the quiet ones; New Believers' Heathen too; New Believers' Devotion never.
     4. A quiet day writes nothing.
     5. A quit and a load: the day is not written again, and an unsaved session's changes are not counted.
     6. A Time Warp of five game days: one record per changed villager, "Game days: 5".
     7. Sickness the tick saw start and end (both times), and one it did not see ("between" the two saves).
     8. A villager who leaves gets their changes up to then; one who comes starts their day then ("(arrived)").
    10. A change a feature's own record told (an Origins mastery, a cure: "Skills changed", "Health changed") is
        never in the day's record too: the practice before and after it is, the jump and the cure are not.
     9. Without "VVFP Parentage Export.dll" nothing is written and nothing breaks; the day still ends.

   Usage:  daily_changes_harness.exe <docs folder> <game 1-5>
   Exit code 0 when every check passes. */
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static char g_docs[MAX_PATH];
static wchar_t g_docs_w[MAX_PATH];
static BOOL WINAPI harness_special_a(HWND o, LPSTR out, int c, BOOL cr) { (void)o; (void)c; (void)cr; lstrcpyA(out, g_docs); return TRUE; }
static BOOL WINAPI harness_special_w(HWND o, LPWSTR out, int c, BOOL cr) { (void)o; (void)c; (void)cr; lstrcpyW(out, g_docs_w); return TRUE; }
static HRESULT WINAPI harness_folder_a(HWND o, int c, HANDLE t, DWORD f, LPSTR out) { (void)o; (void)c; (void)t; (void)f; lstrcpyA(out, g_docs); return S_OK; }
static HRESULT WINAPI harness_folder_w(HWND o, int c, HANDLE t, DWORD f, LPWSTR out) { (void)o; (void)c; (void)t; (void)f; lstrcpyW(out, g_docs_w); return S_OK; }

static const unsigned char *harness_managers[6];
#define VV_GAME_SAVE_MANAGER_AT(game) ((const unsigned char *const volatile *)&harness_managers[game])
#define SHGetSpecialFolderPathA harness_special_a
#define SHGetSpecialFolderPathW harness_special_w
#define SHGetFolderPathA harness_folder_a
#define SHGetFolderPathW harness_folder_w
#define VVFP_TEST 1
#include "../shared/save_folder.c"
#include "vvfp_cause_of_death.c"
#include "../shared/game_save_slot.h"

static int failures;
#define CHECK(cond, ...) do { if (cond) { printf("  ok   " __VA_ARGS__); printf("\n"); } \
                              else { printf("  FAIL " __VA_ARGS__); printf("\n"); failures++; } } while (0)

static int game;
static unsigned char *table;
static unsigned char manager[0x31000];
static unsigned char graveyard[0x31000];
static int __stdcall host_slot(void) { return vv_current_save_slot(game, 0); }
static struct { int size; int (__stdcall *slot)(void); } host = { 8, host_slot };

/* What the exporter was given. */
#define GOT_MAX 64
static struct { int kind; int check; char name[32]; char before[512]; char after[2048]; } got[GOT_MAX];
static int got_n;

static int __stdcall harness_writer(int g, int kind, const void *record, int check, const char *before,
                                    const char *after, int detail) {
    (void)g; (void)detail;
    if (got_n < GOT_MAX) {
        got[got_n].kind = kind;
        got[got_n].check = check;
        lstrcpynA(got[got_n].name, (const char *)record + REC[game].name, (int)REC[game].name_capacity);
        lstrcpynA(got[got_n].before, before != NULL ? before : "", (int)sizeof got[got_n].before);
        lstrcpynA(got[got_n].after, after != NULL ? after : "", (int)sizeof got[got_n].after);
        ++got_n;
    }
    return 1;
}

/* "VVFP Parentage Export.dll"'s VillagerChangesLogged: what VillagerChangesEnd's records told. */
static struct vv_logged_change told_ring[32];
static unsigned int told_n;
static struct vv_logged_change told_pending;

static int __stdcall harness_logged(int g, unsigned int after, struct vv_logged_change *out, int max) {
    int n = 0;
    unsigned int s;
    (void)g;
    for (s = after; s < told_n && n < max; ++s) {
        out[n++] = told_ring[s];
    }
    return n;
}

#define SLOTS 16
static unsigned char *rec(int i) { return table + (size_t)i * REC[game].stride; }

static void set_skill(int i, int k, int value) {
    unsigned char *field = rec(i) + DAILY_AT[game].skills + 4u * (unsigned int)k;
    if (DAILY_AT[game].is_float) {
        *(float *)field = (float)value + 0.25f;     /* a part of a point: the record says the whole number */
    } else {
        *(int *)field = value;
    }
}

static void set_sick(int i, int on) {
    if (DAILY_AT[game].sick_byte) {
        rec(i)[DAILY_AT[game].sick] = (unsigned char)on;
    } else {
        *(int *)(rec(i) + DAILY_AT[game].sick) = on;
    }
}

static unsigned int g_clock;
static void set_clock(unsigned int clock) {
    int i;
    g_clock = clock;
    for (i = 0; i < SLOTS; ++i) {
        if (rec(i)[REC[game].present] && *(int *)(rec(i) + REC[game].health) > 0) {
            *(unsigned int *)(rec(i) + DAILY_AT[game].clock) = clock;
        }
    }
}

static void villager(int i, const char *name, int heathen) {
    unsigned char *r = rec(i);
    int k;
    memset(r, 0, REC[game].stride);
    r[REC[game].present] = 1;
    *(int *)(r + REC[game].health) = 80;
    *(int *)(r + REC[game].age) = 400 + i;
    *(int *)(r + REC[game].sex) = 1 + (i & 1);
    *(int *)(r + REC[game].head) = 10 + i;
    *(int *)(r + REC[game].body) = 20 + i;
    lstrcpynA((char *)r + REC[game].name, name, (int)REC[game].name_capacity);
    for (k = 0; k < 6; ++k) {
        if ((unsigned int)k < DAILY_AT[game].count || (game == 5 && k == 5)) {
            set_skill(i, k, 10 * (k + 1));
        }
    }
    *(unsigned int *)(r + DAILY_AT[game].clock) = g_clock;
    if (game == 5 && heathen) {
        r[REC[5].heathen] = 1;
    }
}

static void setup(void) {
    size_t span;
    REC[game].slots = SLOTS;
    span = (size_t)REC[game].record_base + (size_t)REC[game].stride * SLOTS;
    if (game <= 2 && span < (size_t)GRV[game].owner + 4) span = (size_t)GRV[game].owner + 4;
    table = (unsigned char *)VirtualAlloc(NULL, span, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (game <= 2) *(unsigned char **)(table + GRV[game].owner) = graveyard;
    harness_managers[game] = manager;
    *(int *)(manager + VV_GAME_SAVE_SLOT_FIELD[game]) = 1;
    VvfpCauseRollTest = 0;
    VvfpCauseTestSetup(game, &host, table);
    table += REC[game].record_base;
    write_record = harness_writer;
    changes_logged = harness_logged;
    log_state = 1;
    daily_test_every_tick = 1;
}

/* A feature changes record `i` (VillagerChangesBegin ... the change ... VillagerChangesEnd). */
static void feature_begin(int i) {
    int k;
    memset(&told_pending, 0, sizeof told_pending);
    told_pending.slot = (unsigned int)i;
    for (k = 0; k < 6; ++k) {
        told_pending.skills_was[k] = *(const unsigned int *)(rec(i) + DAILY_AT[game].skills + 4u * (unsigned int)k);
    }
    told_pending.health_was = *(int *)(rec(i) + REC[game].health);
    told_pending.sick_was = daily_sick(rec(i), 0);
}

static void feature_end(unsigned int what) {
    unsigned char *r = rec((int)told_pending.slot);
    int k;
    for (k = 0; k < 6; ++k) {
        told_pending.skills_now[k] = *(const unsigned int *)(r + DAILY_AT[game].skills + 4u * (unsigned int)k);
    }
    told_pending.health_now = *(int *)(r + REC[game].health);
    told_pending.sick_now = daily_sick(r, 0);
    told_pending.what = what;
    told_pending.serial = told_n + 1u;
    told_ring[told_n++] = told_pending;
}

/* The game saves slot 1: the hook after its save call. */
static void save(void) {
    got_n = 0;
    VvfpCauseTestSaved(1);
}

/* Only the Daily changes records of the last save. */
static int dailies(void) {
    int i, n = 0;
    for (i = 0; i < got_n; ++i) {
        n += got[i].kind == LOG_DAILY;
    }
    return n;
}

static int daily_of(const char *name) {
    int i;
    for (i = 0; i < got_n; ++i) {
        if (got[i].kind == LOG_DAILY && strcmp(got[i].name, name) == 0) {
            return i;
        }
    }
    return -1;
}

static int has(int at, const char *where, const char *needle) {
    if (at < 0) return 0;
    return strstr(strcmp(where, "before") == 0 ? got[at].before : got[at].after, needle) != NULL;
}

static unsigned int file_day(void) {
    unsigned char buffer[DAILY_HEADER];
    HANDLE h = CreateFileA(daily.path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    DWORD read = 0;
    if (h == INVALID_HANDLE_VALUE) return 0xFFFFFFFFu;
    ReadFile(h, buffer, sizeof buffer, &read, NULL);
    CloseHandle(h);
    return read == sizeof buffer && *(unsigned int *)buffer == DAILY_MAGIC ? *(unsigned int *)(buffer + 16) : 0xFFFFFFFEu;
}

#define DAY 86400u
#define START (100u * DAY + 3600u)

int main(int argc, char **argv) {
    int at;
    char line[MAX_PATH];
    if (argc < 3) {
        printf("usage: daily_changes_harness <docs> <game>\n");
        return 2;
    }
    lstrcpynA(g_docs, argv[1], MAX_PATH);
    MultiByteToWideChar(CP_ACP, 0, g_docs, -1, g_docs_w, MAX_PATH);
    game = atoi(argv[2]);
    if (game < 1 || game > 5) {
        return 2;
    }
    printf("== Virtual Villagers %d ==\n", game);
    setup();
    g_clock = START;
    villager(0, "Ana", 0);
    villager(1, "Bonedry", 0);
    villager(2, "Cala", 0);
    villager(3, "Dino", game == 5);

    /* 1. */
    save();
    CHECK(dailies() == 0, "the first save writes no Daily changes record");
    CHECK(file_day() == 100u, "...and keeps the game day (%u)", file_day());

    /* 2. */
    set_skill(0, 0, 12);
    set_skill(0, 3, 37);
    *(int *)(rec(0) + REC[game].health) = 70;
    if (game == 5) {
        set_skill(1, 5, 90);              /* Devotion: faith, logged elsewhere */
        set_skill(3, 1, 25);              /* the Heathen practises */
    }
    set_clock(START + 600u);
    save();
    CHECK(dailies() == 0, "a save the same game day writes nothing");

    /* 3. */
    set_clock(START + DAY);
    save();
    CHECK(dailies() == (game == 5 ? 2 : 1), "the next game day: one record per villager who changed (%d)", dailies());
    at = daily_of("Ana");
    CHECK(at >= 0 && got[at].check == 1, "Ana's record, from her live record");
    CHECK(has(at, "after", "  Skill 0: 10 -> 12\n  Skill 3: 40 -> 37\n  Health: 80 -> 70\n  Changed by: Everyday life\n"),
          "each changed skill old -> new (whole numbers), health old -> new");
    CHECK(has(at, "before", "  From: ") && has(at, "before", "\n  To: ") && !has(at, "before", "Game days"),
          "the day's from and to");
    CHECK(daily_of("Bonedry") < 0 && daily_of("Cala") < 0, "nothing for the villagers whose day was quiet%s",
          game == 5 ? " (Bonedry's Devotion is faith: not here)" : "");
    if (game == 5) {
        at = daily_of("Dino");
        CHECK(has(at, "after", "  Skill 1: 20 -> 25\n"), "New Believers' Heathen too");
    }
    CHECK(file_day() == 101u, "the file moves on to the new day");

    /* 4. */
    set_clock(START + 2u * DAY);
    save();
    CHECK(dailies() == 0, "a quiet game day writes nothing");

    /* 5. A quit (the save above) and a load: the tick's tables gone, the village as saved. */
    daily_forget();
    set_skill(1, 2, 55);                   /* played, then the game killed with no save ... */
    set_skill(1, 2, 30);                   /* ... and the load brings back the saved value */
    set_clock(START + 2u * DAY + 900u);
    save();
    CHECK(dailies() == 0, "after a load, a save the same day writes nothing (the day is not written twice)");
    set_clock(START + 3u * DAY);
    save();
    CHECK(dailies() == 0, "...nor at the next day: an unsaved session's changes are not counted");

    /* 6. A Time Warp: five game days at once. */
    set_skill(0, 1, 33);
    *(int *)(rec(1) + REC[game].health) = 95;
    set_clock(START + 8u * DAY + 120u);
    save();
    CHECK(dailies() == 2, "a Time Warp writes one record per villager who changed, not one a day (%d)", dailies());
    CHECK(has(daily_of("Ana"), "before", "  Game days: 5\n") && has(daily_of("Ana"), "after", "  Skill 1: 20 -> 33\n"),
          "...covering the five game days");
    CHECK(has(daily_of("Bonedry"), "after", "  Health: 80 -> 95\n") && !has(daily_of("Bonedry"), "after", "Skill"),
          "...health alone");

    /* 7. Sickness. */
    VvfpCauseTick(game);                   /* the tick looks at everyone */
    set_sick(2, 1);
    VvfpCauseTick(game);
    set_sick(2, 0);
    VvfpCauseTick(game);
    set_sick(1, 1);                        /* the tick never sees this one */
    set_clock(START + 9u * DAY);
    save();
    at = daily_of("Cala");
    CHECK(has(at, "after", "  Became sick: ") && has(at, "after", "\n  Recovered: ")
          && !has(at, "after", "between") && !has(at, "after", "Skill") && !has(at, "after", "Health"),
          "the tick saw Cala fall sick and get well: both times");
    at = daily_of("Bonedry");
    CHECK(has(at, "after", "  Became sick: between ") && has(at, "after", " and "),
          "one the tick did not see: between the two saves");
    set_sick(1, 0);
    VvfpCauseTick(game);
    set_clock(START + 10u * DAY);
    save();
    CHECK(has(daily_of("Bonedry"), "after", "  Recovered: ") && !has(daily_of("Bonedry"), "after", "between"),
          "...and the recovery the tick saw");

    /* 8. Leaving and coming. */
    set_skill(0, 4, 77);
    set_clock(START + 10u * DAY + 600u);
    save();
    CHECK(dailies() == 0, "a change the same day: nothing yet");
    rec(0)[REC[game].present] = 0;         /* Ana leaves */
    villager(5, "Eru", 0);                 /* Eru comes */
    set_clock(START + 10u * DAY + 1200u);
    save();
    at = daily_of("Ana");
    CHECK(at >= 0 && got[at].check == 0 && has(at, "before", " (last seen)\n")
          && has(at, "after", "  Skill 4: 50 -> 77\n"),
          "Ana left: her changes up to then, as last seen");
    CHECK(daily_of("Eru") < 0, "Eru came: nothing yet");
    set_skill(5, 0, 14);
    set_clock(START + 11u * DAY);
    save();
    at = daily_of("Eru");
    CHECK(has(at, "before", " (arrived)\n") && has(at, "after", "  Skill 0: 10 -> 14\n"),
          "Eru's first day began when he came");
    CHECK(daily_of("Ana") < 0, "Ana is never written again");

    /* 10. A feature's own record. */
    VvfpCauseTick(game);
    set_skill(1, 2, 34);                   /* Bonedry practices ... */
    feature_begin(1);                      /* ... an Origins mastery and a heal ... */
    set_skill(1, 2, 100);
    *(int *)(rec(1) + REC[game].health) = 100;
    feature_end(VV_LOGGED_SKILLS | VV_LOGGED_HEALTH);
    VvfpCauseTick(game);
    set_skill(1, 2, 101);                  /* ... and practices on */
    set_sick(2, 1);                        /* Cala falls sick ... */
    VvfpCauseTick(game);
    feature_begin(2);                      /* ... and a feature cures her: the save looks before any tick */
    set_sick(2, 0);
    feature_end(VV_LOGGED_HEALTH);
    feature_begin(3);                      /* Dino: a mastery and nothing else */
    set_skill(3, 0, 100);
    feature_end(VV_LOGGED_SKILLS);
    set_clock(START + 12u * DAY);
    save();
    at = daily_of("Bonedry");
    CHECK(has(at, "after", "  Skill 2: 30 -> 34\n  Skill 2: 100 -> 101\n") && !has(at, "after", "Health")
          && !has(at, "after", "34 -> 100"),
          "the practice before and after a feature's change, never the change itself (nor its heal)");
    at = daily_of("Cala");
    CHECK(has(at, "after", "  Became sick: ") && !has(at, "after", "Recovered"),
          "she fell sick that day; the cure is the feature's own record's");
    CHECK(daily_of("Dino") < 0, "a day with only a feature's change writes nothing");
    set_clock(START + 12u * DAY + 600u);
    save();
    set_clock(START + 13u * DAY);
    save();
    CHECK(dailies() == 0, "...and no later day repeats it");

    /* 9. Without the exporter. */
    write_record = NULL;
    log_state = -1;
    set_skill(2, 0, 44);
    set_clock(START + 14u * DAY);
    save();
    CHECK(got_n == 0, "without \"VVFP Parentage Export.dll\" nothing is written");
    CHECK(file_day() == 114u, "...and the day still ends (%u)", file_day());
    write_record = harness_writer;
    log_state = 1;
    set_clock(START + 15u * DAY);
    save();
    CHECK(dailies() == 0, "with it back, the day it missed is not written later");

    /* Start Over: the file goes with the village. */
    lstrcpynA(line, daily.path, (int)sizeof line);
    CHECK(GetFileAttributesA(line) != INVALID_FILE_ATTRIBUTES, "the day is kept in its own file");
    VvfpCauseVillageReset(game, 1);
    CHECK(GetFileAttributesA(line) == INVALID_FILE_ATTRIBUTES, "Start Over deletes it with the village");
    printf("== %d failure(s) ==\n", failures);
    return failures ? 1 : 0;
}
