/* The skin tones' data DLL against real files on disk (tests/test_skin_tones.py runs it through
   scripts/build_skin_tone_harness.ps1).

   vvfp_skin_tones.c is compiled here unchanged with VVFP_SKIN_TONE_HARNESS, which replaces only what it asks
   of the game: the save slot and a village of records in New Believers' own layout.  The save folder is a
   fresh folder under %TEMP%, never the player's Documents\LDW.

   Proves: founders and arrivals get a random tone, every tone turning up; a tone is published to
   "<save folder>\Virtual Villagers Fun Patcher\Save <S>\Data\Skin Tones\Skin Tones - Save <S>.dat" in the
   documented shape and read back by a new session; it follows its villager when a load packs the records;
   a baby that names its parents gets a tone by the head rule on theirs; the tone rolled at a conception is
   what the held baby shows and exactly what the newborn gets, also when the father is gone by then, and is
   spent afterwards; twins are alike; a parent not known counts as the other; Change Appearance's set, the
   chosen "Game's own", the Revive read and write; a set that cannot be written changes nothing; a for-all
   change gives a villager with no birth tone one; New Believers' Heathens get tones like everyone (arrivals
   by the preferred tone's rule, a Heathen couple's baby by the head rule, kept when they convert).  It also
   prints the rule itself for every case (INHERIT lines) for the test to compare with the Python rule.
   Exit code 0 when every check passes. */
#include <stdio.h>
#include <stdlib.h>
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
#define GetTickCount() g_ticks

#include "../shared/save_folder.h"

static int failures;
static char g_root[MAX_PATH];

static void check(int condition, const char *what) {
    printf("  [%s] %s\n", condition ? "PASS" : "FAIL", what);
    if (!condition) {
        ++failures;
    }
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
    if (!vv_save_folder(narrow, reserve)) {
        return 0;
    }
    MultiByteToWideChar(CP_ACP, 0, narrow, -1, out, MAX_PATH);
    return 1;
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
    char narrow_sub[MAX_PATH];
    char narrow[MAX_PATH];
    WideCharToMultiByte(CP_ACP, 0, sub, -1, narrow_sub, MAX_PATH, NULL, NULL);
    if (!vv_save_subfolder(narrow, narrow_sub, reserve)) {
        return 0;
    }
    MultiByteToWideChar(CP_ACP, 0, narrow, -1, out, MAX_PATH);
    return 1;
}

#define VVFP_SKIN_TONE_HARNESS
#include "vvfp_skin_tones.c"

#define GAME 5
#define COUNT 150
#define N VVFP_SKIN_TONE_COUNT

static unsigned char *rec(int i) {
    return g_harness_records + (size_t)i * LAYOUT[GAME].stride;
}

static void villager(int i, const char *name, int age, const char *father, const char *mother) {
    const st_layout *l = &LAYOUT[GAME];
    unsigned char *r = rec(i);
    memset(r, 0, l->stride);
    r[l->present] = 1;
    lstrcpynA((char *)r + l->name, name, (int)l->name_bytes);
    *(int *)(r + l->sex) = i & 1;
    *(int *)(r + l->age) = age;
    lstrcpynA((char *)r + l->father, father, (int)ST_PARENT_BYTES);
    lstrcpynA((char *)r + l->mother, mother, (int)ST_PARENT_BYTES);
}

static void gone(int i) {
    memset(rec(i), 0, LAYOUT[GAME].stride);
}

static void clear_village(void) {
    memset(g_harness_records, 0, (size_t)COUNT * LAYOUT[GAME].stride);
}

static void founders(int n, const char *stem) {
    int i;
    char name[32];
    clear_village();
    for (i = 0; i < n; ++i) {
        wsprintfA(name, "%s%d", stem, i);
        villager(i, name, 400 + i, "", "");
    }
}

static void pack(void) {
    int i, to = 0;
    size_t stride = LAYOUT[GAME].stride;
    for (i = 0; i < COUNT; ++i) {
        if (rec(i)[LAYOUT[GAME].present]) {
            if (i != to) {
                memcpy(rec(to), rec(i), stride);
                memset(rec(i), 0, stride);
            }
            ++to;
        }
    }
}

static void new_session(void) {
    memset(g_look, 0, sizeof g_look);
    memset(g_second, 0, sizeof g_second);
    memset(g_look_id, 0, sizeof g_look_id);
    memset(g_roster, 0, sizeof g_roster);
    memset(g_stable, 0, sizeof g_stable);
    memset(g_asked, 0, sizeof g_asked);
    memset(&g_gate, 0, sizeof g_gate);
    g_have_roster = 0;
    g_sync_tried = 0;
    g_sync_tick = 0;
    g_slot = 0;
    g_foreign = 0;
    g_give_tried = 0;
    g_ticks += 10000;
}

static void later(void) {
    g_ticks += HL_SYNC_MS + 1;
}

static int tone(int i) {
    later();
    return VvfpSkinToneGet(GAME, rec(i));
}

/* The tone kept for villager i (1..N or 15, Default/Base Game, a tone since 2026-12-04), given one first. */
static int kept(int i) {
    (void)tone(i);
    return VvfpSkinToneOf(GAME, rec(i)) & 0xFF;
}

static void file_path(int slot, char *out) {
    wsprintfA(out, "%s\\Virtual Villagers Fun Patcher\\Save %d\\Data\\Skin Tones\\Skin Tones - Save %d.dat",
              g_root, slot, slot);
}

static DWORD read_file(const char *path, unsigned char *buf, DWORD cap) {
    HANDLE h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    DWORD got = 0;
    if (h == INVALID_HANDLE_VALUE) {
        return 0xFFFFFFFFu;
    }
    ReadFile(h, buf, cap, &got, NULL);
    CloseHandle(h);
    return got;
}

static void remove_tree(const char *folder) {
    char pattern[MAX_PATH], path[MAX_PATH];
    WIN32_FIND_DATAA found;
    HANDLE h;
    wsprintfA(pattern, "%s\\*", folder);
    h = FindFirstFileA(pattern, &found);
    if (h != INVALID_HANDLE_VALUE) {
        do {
            if (lstrcmpA(found.cFileName, ".") == 0 || lstrcmpA(found.cFileName, "..") == 0) {
                continue;
            }
            wsprintfA(path, "%s\\%s", folder, found.cFileName);
            if (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
                remove_tree(path);
            } else {
                DeleteFileA(path);
            }
        } while (FindNextFileA(h, &found));
        FindClose(h);
    }
    RemoveDirectoryA(folder);
}

static void fresh_village(int slot, const char *stem, unsigned int seed) {
    g_harness_slot = slot;
    g_seed = seed;
    new_session();
    founders(12, stem);
}

int main(void) {
    static unsigned char file[4096];
    static int seen[N + 2], near_parents, births;
    char path[MAX_PATH], name[32];
    int i, k, a, b, t, ok;
    unsigned int g, f, m, r100, r3, rn;
    DWORD got;
    static const unsigned int R100[5] = { 0u, 4u, 5u, 50u, 99u };

    GetTempPathA(MAX_PATH, g_root);
    wsprintfA(g_root + lstrlenA(g_root), "vvfp_skin_tone_harness_%lu", GetCurrentProcessId());
    remove_tree(g_root);
    g_harness_records = (unsigned char *)calloc(COUNT, LAYOUT[GAME].stride);
    g_harness_count = COUNT;
    VvfpStartup(GAME, 0);
    check(VvfpSkinToneInstalled(GAME) == 1 && VvfpSkinToneInstalled(4) == 0, "the DLL keeps this game's tones only");
    check(VvfpSkinToneDrawn(GAME) == 0, "no draw follows a tone until a draw companion says so");
    check(VvfpSkinToneCount() == N, "ten tones");

    /* The rule, every case, in two scales (A New Home's, New Believers'): parents 0..15 (15 is Default/Base
       Game, a tone; 11..14 are not). */
    for (g = 1; g <= 5; g += 4) {
        for (f = 0; f <= 15; ++f) {
            for (m = 0; m <= 15; ++m) {
                for (k = 0; k < 5; ++k) {
                    r100 = R100[k];
                    for (r3 = 0; r3 < 3; ++r3) {
                        for (rn = 0; rn < 3; ++rn) {
                            printf("INHERIT %u %u %u %u %u %u %d\n", g, f, m, r100, r3, rn * 4u,
                                   VvfpSkinToneInherit((int)g, (int)f, (int)m, r100, r3, rn * 4u));
                        }
                    }
                }
            }
        }
        /* Random Inheritance (NEWBORN lines): chances 0, 20 and 100 against the roll. */
        for (k = 0; k < 3; ++k) {
            unsigned int pct = k == 0 ? 0u : k == 1 ? 20u : 100u, rr;
            for (rr = 0; rr < 100; rr += 9) {
                for (rn = 0; rn < 12; ++rn) {
                    printf("NEWBORN %u %u %u %u %d\n", g, pct, rr, rn * 5u,
                           VvfpSkinToneNewborn((int)g, 6, 2, pct, rr, 50u, 1u, rn * 5u));
                }
            }
        }
        /* The preferred-tone rule, every case (RANDOM lines, compared with src/vv_skin_tones.py random_tone). */
        for (f = 0; f <= 15; ++f) {
            for (k = 0; k < 100; k += 3) {
                for (rn = 0; rn < 12; ++rn) {
                    printf("RANDOM %u %u %u %u %d\n", g, f, k, rn * 7u,
                           VvfpSkinToneRandom((int)g, (int)f, k, rn * 7u));
                }
            }
        }
    }
    check(VvfpSkinTonePreferred() == 0, "no choice file: no preferred tone");

    printf("Founders and arrivals\n");
    for (k = 0; k < 40; ++k) {
        wsprintfA(name, "F%d_", k);
        fresh_village(1 + k % 5, name, 1000u + (unsigned int)k * 7919u);
        for (i = 0; i < 12; ++i) {
            t = kept(i);
            if (t >= 1 && t <= N) {
                ++seen[t];
            } else if (t == VVFP_SKIN_TONE_GAMES_OWN) {
                ++seen[N + 1];
            } else {
                ++seen[0];
            }
        }
    }
    ok = seen[0] == 0;
    for (i = 1; i <= N + 1; ++i) {
        ok = ok && seen[i] >= 20;               /* 480 founders over eleven tones: about 44 each */
    }
    check(ok, "every founder gets a tone (one of the eleven, Default/Base Game included), and every tone turns up");

    remove_tree(g_root);
    fresh_village(1, "Ann", 4242u);
    for (i = 0; i < 12; ++i) {
        seen[0] = tone(i);
    }
    file_path(1, path);
    got = read_file(path, file, sizeof file);
    check(got == 12u + COUNT * 10u && memcmp(file, "VST2", 4) == 0 && *(unsigned int *)(file + 4) == GAME
          && *(unsigned int *)(file + 8) == COUNT, "the file: 'VST2', the game, the count, 12 + count x 10 bytes");
    ok = 1;
    for (i = 0; i < 12; ++i) {
        t = file[12 + COUNT * 8 + i] & 0x0F;
        ok = ok && vvfp_skin_tone_is(t) && VvfpSkinToneGet(GAME, rec(i)) == (t == VVFP_SKIN_TONE_GAMES_OWN ? 0 : t)
             && file[12 + COUNT * 9 + i] == t && VvfpSkinToneBirth(GAME, rec(i)) == t;
    }
    check(ok, "the file holds each villager's tone, and the same as their birth tone (Default/Base Game kept as 15, "
          "drawn as the game's own art)");
    {
        /* The first layout, 'VST1' (one byte each): still read; the tones it holds are the birth tones. */
        static unsigned char old[4096];
        HANDLE h;
        DWORD wrote;
        memcpy(old, file, 12u + COUNT * 9u);
        memcpy(old, "VST1", 4);
        old[12 + COUNT * 8 + 3] = 6;
        h = CreateFileA(path, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
        WriteFile(h, old, 12u + COUNT * 9u, &wrote, NULL);
        CloseHandle(h);
        new_session();
        check(tone(3) == 6 && VvfpSkinToneBirth(GAME, rec(3)) == 6, "a 'VST1' file is read: its tones, and they are the birth tones");
        later();
        (void)VvfpSkinToneSet(GAME, rec(3), 6);
        got = read_file(path, file, sizeof file);
        check(got == 12u + COUNT * 10u && memcmp(file, "VST2", 4) == 0, "and it is written again as 'VST2'");
    }
    a = tone(3);
    b = tone(7);
    new_session();
    check(tone(3) == a && tone(7) == b, "a new session reads the same tones back");
    villager(12, "Newcomer", 500, "", "");
    t = tone(12);
    check(t >= 1 && t <= N && tone(3) == a, "an arrival gets a tone; nobody else's changes");
    check(tone(12) == t, "and keeps it");

    printf("Following the villager\n");
    k = tone(2);
    gone(1);
    gone(4);
    pack();
    new_session();
    check(tone(1) == k && tone(5) == b && tone(2) == a, "after a pack, each tone is still its villager's");
    check(VvfpSkinToneBirth(GAME, rec(1)) == k && VvfpSkinToneBirth(GAME, rec(5)) == b, "and so is each birth tone");

    printf("Chosen in Change Appearance\n");
    k = VvfpSkinToneBirth(GAME, rec(0));
    check(VvfpSkinToneSet(GAME, rec(0), k == 9 ? 8 : 9) == 1 && tone(0) == (k == 9 ? 8 : 9), "a tone is set");
    check(VvfpSkinToneBirth(GAME, rec(0)) == k, "the birth tone is not changed by it");
    new_session();
    check(VvfpSkinToneBirth(GAME, rec(0)) == k && tone(0) == (k == 9 ? 8 : 9), "both are in the file");
    check(VvfpSkinToneReset(GAME, rec(0)) == 1 && tone(0) == k, "Reset to birth tone puts it back");
    (void)VvfpSkinToneSet(GAME, rec(0), 9);
    check(VvfpSkinToneSet(GAME, rec(0), 11) == 0 && VvfpSkinToneSet(GAME, rec(0), 0) == 0 && tone(0) == 9,
          "a number that is no tone is refused");
    check(VvfpSkinToneSet(GAME, rec(0), VVFP_SKIN_TONE_GAMES_OWN) == 1 && tone(0) == 0
          && (VvfpSkinToneOf(GAME, rec(0)) & 0xFF) == VVFP_SKIN_TONE_GAMES_OWN
          && VvfpSkinToneBirth(GAME, rec(0)) == k, "Game's own, chosen: drawn with the game's own art, and kept; the birth tone stays");
    later();
    check(tone(0) == 0, "a chosen Game's own is not given a random tone again");
    {
        const void *both[2];
        int tones2[2] = { 2, 8 };
        both[0] = rec(0);
        both[1] = rec(1);
        check(VvfpSkinToneSetMany(GAME, both, tones2, 2) == 1 && tone(0) == 2 && tone(1) == 8, "two set in one write");
        check(VvfpSkinToneBirth(GAME, rec(0)) == k, "a for-all change keeps a birth tone already kept");
        {
            /* A villager with no birth tone yet (the DLL gives everyone one on sight, so it is cleared here):
               the for-all tone becomes it, as VvfpSkinToneSet does, so "Reset to birth tone" has one. */
            int j = hl_index(rec(1)), tones3[2] = { 2, 4 }, birth1 = VvfpSkinToneBirth(GAME, rec(1));
            g_second[j] = 0;
            check(VvfpSkinToneBirth(GAME, rec(1)) == 0, "(no birth tone kept for the second villager)");
            g_fail_writes = 1;
            check(VvfpSkinToneSetMany(GAME, both, tones3, 2) == 0 && VvfpSkinToneBirth(GAME, rec(1)) == 0,
                  "a for-all change that cannot be written gives no birth tone");
            g_fail_writes = 0;
            check(VvfpSkinToneSetMany(GAME, both, tones3, 2) == 1 && tone(1) == 4
                  && VvfpSkinToneBirth(GAME, rec(1)) == 4 && VvfpSkinToneBirth(GAME, rec(0)) == k,
                  "a for-all change gives a villager with no birth tone the tone given as it");
            new_session();
            check(VvfpSkinToneBirth(GAME, rec(1)) == 4, "and it is in the file");
            check(VvfpSkinToneSet(GAME, rec(1), 9) == 1 && VvfpSkinToneReset(GAME, rec(1)) == 1 && tone(1) == 4,
                  "Reset to birth tone works after it");
            check(VvfpSkinToneGive(GAME, rec(1), 8 | (birth1 << 8)) == 1 && tone(1) == 8,
                  "(the second villager's tone and birth tone put back)");
        }
    }
    g_fail_writes = 1;
    check(VvfpSkinToneSet(GAME, rec(0), 5) == 0, "a set that cannot be written is refused");
    g_fail_writes = 0;
    check(tone(0) == 2, "and changed nothing");

    printf("The Revive read and write\n");
    a = VvfpSkinToneOf(GAME, rec(1));
    check((a & 0xFF) == 8 && (a >> 8) == VvfpSkinToneBirth(GAME, rec(1)) && VvfpSkinToneGive(GAME, rec(2), a) == 1
          && VvfpSkinToneOf(GAME, rec(2)) == a,
          "what VvfpSkinToneOf reads (tone and birth tone) is handed to another villager with VvfpSkinToneGive");
    check(VvfpSkinToneGive(GAME, rec(2), 0x10000 | a) == 0 && VvfpSkinToneGive(GAME, rec(2), (11 << 8) | 3) == 0,
          "a number that is not one of its own is refused");

    printf("A sex change (native/shared/sex_change.h tells this DLL)\n");
    {
        static unsigned char before[0x3000];
        const st_layout *l = &LAYOUT[GAME];
        int was_tone, was_birth;
        (void)VvfpSkinToneSet(GAME, rec(3), 7);
        was_tone = tone(3);
        was_birth = VvfpSkinToneBirth(GAME, rec(3));
        memcpy(before, rec(3), l->stride);
        *(int *)(rec(3) + l->sex) = !*(int *)(rec(3) + l->sex);
        check(VvfpVillagerSexChanged(GAME, g_harness_slot, rec(3), before) == 1, "the change is carried");
        check(tone(3) == was_tone && VvfpSkinToneBirth(GAME, rec(3)) == was_birth,
              "a sex change keeps the tone and the birth tone");
        new_session();
        check(tone(3) == was_tone && VvfpSkinToneBirth(GAME, rec(3)) == was_birth, "and so does the file");
        check(was_tone == 7 && was_birth >= 1 && was_birth <= N, "(a chosen tone and a birth tone were kept)");
    }

    printf("Babies\n");
    /* rec 0 is the father (tone 2, rank 3), rec 1 the mother (tone 8, rank 9): the head rule gives rank 5, 6 or 7
       -- tones 4, 5 or 6 -- on 95%; the rest any of the eleven, Default/Base Game included. */
    births = near_parents = 0;
    for (k = 0; k < 300; ++k) {
        wsprintfA(name, "Baby%d", k);
        villager(20, name, 0, (const char *)rec(0) + LAYOUT[GAME].name, (const char *)rec(1) + LAYOUT[GAME].name);
        t = tone(20);
        ++births;
        if (t >= 4 && t <= 6) {
            ++near_parents;
        }
        if (!vvfp_skin_tone_is(t) && t != 0) {
            near_parents = -100000;
        }
        gone(20);
        later();
        (void)tone(0);
    }
    check(near_parents >= 270 && near_parents < 300,
          "a baby that names its parents: their average +-1 on about 95% (the head rule), any tone on the rest");

    t = VvfpSkinToneConceived(GAME, rec(1), rec(0));
    check(t >= 1 && t <= N && VvfpSkinTonePending(GAME, rec(1)) == t, "a conception rolls the baby's tone and keeps it on the mother");
    check(tone(1) == 8, "her own tone is untouched");
    new_session();
    check(VvfpSkinTonePending(GAME, rec(1)) == t, "the promise is in the file");
    {
        char father_name[32];
        lstrcpyA(father_name, (const char *)rec(0) + LAYOUT[GAME].name);
        VvfpSkinToneSet(GAME, rec(0), 10);      /* the father changes afterwards: the promise does not */
        gone(0);                                /* ... and then he is gone */
        villager(20, "Promised", 0, father_name, (const char *)rec(1) + LAYOUT[GAME].name);
        villager(21, "Twin", 0, father_name, (const char *)rec(1) + LAYOUT[GAME].name);
        check(tone(20) == t && VvfpSkinToneBirth(GAME, rec(20)) == t,
              "the newborn gets exactly the tone rolled at the conception, the father gone or not; it is the birth tone");
        check(tone(21) == t, "a twin is the same");
        later();
        check(VvfpSkinTonePending(GAME, rec(1)) == 0, "the promise is spent");
    }

    /* A parent not known: only the mother is in the village. */
    births = near_parents = 0;
    for (k = 0; k < 200; ++k) {
        wsprintfA(name, "Half%d", k);
        villager(22, name, 0, "Nobody Here", (const char *)rec(1) + LAYOUT[GAME].name);
        t = tone(22);
        if (t >= 7 && t <= 9) {
            ++near_parents;
        }
        gone(22);
        later();
        (void)tone(1);
    }
    check(near_parents >= 175, "a father who is not in the village: the mother's tone +-1");

    /* A New Home's way: the birth is told. */
    t = VvfpSkinToneConceived(GAME, rec(1), rec(2));
    villager(23, "Told", 0, "", "");
    check(VvfpSkinToneBorn(GAME, rec(23), rec(1), NULL, 0) == t && VvfpSkinToneOf(GAME, rec(23)) == (t | (t << 8)),
          "a birth that is told gives the promised tone at once, and it is the birth tone");
    villager(24, "ToldTwin", 0, "", "");
    check(VvfpSkinToneBorn(GAME, rec(24), rec(1), rec(23), 1) == t && VvfpSkinTonePending(GAME, rec(1)) == 0,
          "the second baby copies the first, and the last one spends the promise");

    printf("The held baby\n");
    {
        const st_layout *l = &LAYOUT[GAME];
        int carrier_tone, held, again;
        gone(23);
        gone(24);
        later();
        t = VvfpSkinToneConceived(GAME, rec(1), rec(2));
        *(int *)(rec(1) + l->carrying) = 1;
        check(t >= 1 && VvfpSkinToneHeld(GAME, rec(1)) == t, "a conception's tone is the held baby's");
        *(int *)(rec(1) + l->carrying) = 0;
        (void)VvfpSkinToneSet(GAME, rec(5), 6);
        (void)hl_set(rec(5), 6);                        /* her kept byte: tone 6, no baby's tone */
        later();
        check(VvfpSkinToneHeld(GAME, rec(5)) == 0 && VvfpSkinTonePending(GAME, rec(5)) == 0,
              "nobody carrying, no tone kept: nothing is held and nothing is chosen");
        near_parents = 0;
        for (k = 0; k < 200; ++k) {
            (void)hl_set(rec(5), 6);
            later();
            *(int *)(rec(5) + l->carrying) = 1;
            held = VvfpSkinToneHeld(GAME, rec(5));
            if (held >= 5 && held <= 7) {
                ++near_parents;
            }
            if (held < 0 || held > N || VvfpSkinTonePending(GAME, rec(5)) != held) {
                near_parents = -100000;
            }
            *(int *)(rec(5) + l->carrying) = 0;
        }
        check(near_parents >= 175 && near_parents < 200,
              "carrying with no tone kept: chosen on first sight by the head rule on the carrier's tone, and kept");
        (void)hl_set(rec(5), 6);
        later();
        *(int *)(rec(5) + l->carrying) = 1;
        held = VvfpSkinToneHeld(GAME, rec(5));
        later();
        again = VvfpSkinToneHeld(GAME, rec(5));
        carrier_tone = tone(5);
        new_session();
        check(held >= 1 && again == held && VvfpSkinToneHeld(GAME, rec(5)) == held && carrier_tone == 6,
              "the choice is kept (also in the file); the carrier's own tone is untouched");
        villager(25, "HeldBaby", 0, (const char *)rec(2) + l->name, (const char *)rec(5) + l->name);
        villager(26, "HeldTwin", 0, (const char *)rec(2) + l->name, (const char *)rec(5) + l->name);
        *(int *)(rec(5) + l->carrying) = 0;
        check(tone(25) == held && tone(26) == held, "the newborn and a twin are given exactly the held baby's tone");
        later();
        check(VvfpSkinTonePending(GAME, rec(5)) == 0, "and it is spent");
        gone(25);
        gone(26);

        (void)VvfpSkinToneSet(GAME, rec(6), VVFP_SKIN_TONE_GAMES_OWN);
        (void)hl_set(rec(6), VVFP_SKIN_TONE_GAMES_OWN);
        later();
        *(int *)(rec(6) + l->carrying) = 1;
        held = VvfpSkinToneHeld(GAME, rec(6));
        check(held >= 0 && held <= N && tone(6) == 0,
              "a carrier drawn with the game's own art: Default/Base Game is a tone the baby inherits by the head rule "
              "(held 0 = Default/Base Game)");
        *(int *)(rec(6) + l->carrying) = 0;

        (void)hl_set(rec(7), 3);
        later();
        *(int *)(rec(7) + l->carrying) = 1;
        g_fail_writes = 1;
        check(VvfpSkinToneHeld(GAME, rec(7)) == 0 && VvfpSkinTonePending(GAME, rec(7)) == 0,
              "a choice that cannot be written: the game's own art, and nothing kept");
        g_fail_writes = 0;
        check(VvfpSkinToneHeld(GAME, rec(7)) == 0, "and it is not tried again at once");
        later();
        held = VvfpSkinToneHeld(GAME, rec(7));
        check(held >= 1 && held <= N && VvfpSkinTonePending(GAME, rec(7)) == held, "but after a while it is");
        *(int *)(rec(7) + l->carrying) = 0;
        check(VvfpSkinToneHeld(4, rec(7)) == 0, "another game's number answers nothing");
    }

    printf("New Believers' Heathens (the owner, 2026-11-28: \"Yes everyone gets skin tones\")\n");
    {
#define HEATHEN_FACTION 0x1CEC
#define HEATHEN_ORANGE 0x1CED
        const st_layout *l = &LAYOUT[GAME];
        int preferred_seen = 0, was_preferred = g_preferred, heathen_tone, heathen_birth;
        char father_name[32], mother_name[32];
        /* An arrival of the camp: a randomly made villager, by the preferred tone's rule. */
        g_preferred = 4;
        for (k = 0; k < 200; ++k) {
            wsprintfA(name, "Isolan%d", k);
            villager(30, name, 400, "", "");
            rec(30)[HEATHEN_FACTION] = 1;
            rec(30)[HEATHEN_ORANGE] = (unsigned char)(k & 1);
            t = kept(30);
            if (t == 4) {
                ++preferred_seen;
            }
            if (!vvfp_skin_tone_is(t) || VvfpSkinToneBirth(GAME, rec(30)) != t) {
                preferred_seen = -100000;
            }
            gone(30);
            later();
            (void)tone(0);
        }
        g_preferred = was_preferred;
        check(preferred_seen >= 140 && preferred_seen <= 185,
              "a Heathen arrival gets a tone like any randomly made villager: the preferred tone on about 4 in 5");

        /* A Heathen couple: two Heathens of tones 2 and 8; their baby by the head rule. */
        villager(31, "HeathenMan", 600, "", "");
        villager(32, "HeathenWoman", 600, "", "");
        rec(31)[HEATHEN_FACTION] = 1;
        rec(32)[HEATHEN_FACTION] = 1;
        later();
        check(VvfpSkinToneSet(GAME, rec(31), 2) == 1 && VvfpSkinToneSet(GAME, rec(32), 8) == 1,
              "(the Heathen couple's tones)");
        lstrcpyA(father_name, (const char *)rec(31) + l->name);
        lstrcpyA(mother_name, (const char *)rec(32) + l->name);
        near_parents = 0;
        for (k = 0; k < 200; ++k) {
            wsprintfA(name, "HeathenBaby%d", k);
            villager(33, name, 0, father_name, mother_name);
            rec(33)[HEATHEN_FACTION] = 1;
            t = kept(33);
            if (t >= 4 && t <= 6) {
                ++near_parents;
            }
            if (!vvfp_skin_tone_is(t)) {
                near_parents = -100000;
            }
            gone(33);
            later();
            (void)tone(0);
        }
        check(near_parents >= 175 && near_parents < 200,
              "a Heathen couple's baby (the parents named on the record): their average +-1 on about 95%");
        t = VvfpSkinToneConceived(GAME, rec(32), rec(31));
        check(t >= 1 && t <= N && VvfpSkinTonePending(GAME, rec(32)) == t,
              "a Heathen conception (Heathen Aging through Parentage Export) rolls the baby's tone on the mother");
        villager(33, "HeathenNewborn", 0, father_name, mother_name);
        rec(33)[HEATHEN_FACTION] = 1;
        check(tone(33) == t && VvfpSkinToneBirth(GAME, rec(33)) == t, "and the Heathen newborn is given exactly it");
        gone(33);

        /* Converting keeps the tone: the identity holds no faction. */
        heathen_tone = tone(31);
        heathen_birth = VvfpSkinToneBirth(GAME, rec(31));
        rec(31)[HEATHEN_FACTION] = 0;
        later();
        check(tone(31) == heathen_tone && VvfpSkinToneBirth(GAME, rec(31)) == heathen_birth,
              "a Heathen who converts keeps their tone and birth tone");
        new_session();
        check(tone(31) == heathen_tone, "and so does the file");
        rec(31)[HEATHEN_FACTION] = 1;
        later();
        check(tone(31) == heathen_tone, "a believer who turns Heathen keeps their tone");
        a = VvfpSkinToneOf(GAME, rec(32));
        check((a & 0xFF) == 8 && VvfpSkinToneGive(GAME, rec(31), a) == 1 && tone(31) == 8,
              "the Revive read and write take a Heathen's tone like anyone's");
        gone(31);
        gone(32);
#undef HEATHEN_FACTION
#undef HEATHEN_ORANGE
    }

    printf("Twins and triplets (the owner, 2026-12-08)\n");
    {
        static const unsigned int W[7][3] = { { 100, 0, 0 }, { 0, 0, 0 }, { 100, 100, 100 }, { 5, 0, 95 },
                                              { 0, 50, 50 }, { 35, 65, 0 }, { 30, 30, 40 } };
        const st_layout *l = &LAYOUT[GAME];
        unsigned int w[3], roll;
        int out, count[4], ok_notes, differ, close_by, extras;
        char fa[32], mo[32];
        /* The file: three whole numbers; anything less is the rule before (100 0 0). */
        check(vvfp_skin_tone_twins_parse("100 0 0\n", 8, w) == 1 && w[0] == 100 && w[1] == 0 && w[2] == 0,
              "the file \"100 0 0\" is read");
        check(vvfp_skin_tone_twins_parse("35\t100,5\r\n", 11, w) == 1 && w[0] == 35 && w[1] == 100 && w[2] == 5,
              "spaces, tabs and commas part the numbers");
        check(vvfp_skin_tone_twins_parse("250 7 0", 7, w) == 1 && w[0] == 100 && w[1] == 7 && w[2] == 0,
              "a number over 100 is held to 100");
        check(vvfp_skin_tone_twins_parse("50 50", 5, w) == 0 && w[0] == 100 && w[1] == 0 && w[2] == 0,
              "two numbers: the rule before, every extra baby the first baby's tone");
        check(vvfp_skin_tone_twins_parse("", 0, w) == 0 && w[0] == 100 && w[1] == 0 && w[2] == 0,
              "an empty file: the rule before");
        check(VvfpSkinToneTwinsWeights() == 100, "no file: 100 0 0");
        /* The rule, printed (TWINS and EXTRA lines) for the test to compare with src/vv_skin_tones.py. */
        for (k = 0; k < 7; ++k) {
            for (roll = 0; roll < 300; roll += 7) {
                printf("TWINS %u %u %u %u %d\n", W[k][0], W[k][1], W[k][2], roll,
                       VvfpSkinToneTwinsOutcome(W[k][0], W[k][1], W[k][2], roll));
            }
        }
        for (out = 1; out <= 3; ++out) {
            for (f = 3; f <= 15; f += 12) {
                for (r100 = 0; r100 < 100; r100 += 49) {
                    for (rn = 0; rn < 12; ++rn) {
                        printf("EXTRA %d %u %u %u %d\n", out, f, r100, rn * 5u,
                               VvfpSkinToneExtraBaby(GAME, out, (int)f, 2, 8, 20u, r100, 50u, 1u, rn * 5u));
                    }
                }
            }
        }

        /* Babies the DLL finds for itself (st_give): triplets of a couple of tones 2 and 8 in one pass. */
        fresh_village(5, "Tw", 2468u);
        (void)tone(0);
        check(VvfpSkinToneSet(GAME, rec(0), 2) == 1 && VvfpSkinToneSet(GAME, rec(1), 8) == 1, "(the couple's tones)");
        lstrcpyA(fa, (const char *)rec(0) + l->name);
        lstrcpyA(mo, (const char *)rec(1) + l->name);
#define TRIPLETS(stem, n) do { \
            wsprintfA(name, "%s%dA", (stem), (n)); villager(20, name, 0, fa, mo); \
            wsprintfA(name, "%s%dB", (stem), (n)); villager(21, name, 0, fa, mo); \
            wsprintfA(name, "%s%dC", (stem), (n)); villager(22, name, 0, fa, mo); \
            a = tone(20); b = kept(21); t = kept(22); \
        } while (0)
#define CLEAR_TRIPLETS() do { gone(20); gone(21); gone(22); later(); (void)tone(0); } while (0)
        /* The default, 100 0 0: every extra baby is the first baby's tone, as before. */
        ok_notes = 1;
        for (k = 0; k < 40; ++k) {
            TRIPLETS("Same", k);
            a = VvfpSkinToneOf(GAME, rec(20)) & 0xFF;
            ok_notes = ok_notes && b == a && t == a && st_twin_noted(rec(20)) == (VVFP_SKIN_TONE_TWINS_SAME | ST_TWIN_FIRST)
                       && st_twin_noted(rec(21)) == VVFP_SKIN_TONE_TWINS_SAME
                       && st_twin_noted(rec(22)) == VVFP_SKIN_TONE_TWINS_SAME;
            CLEAR_TRIPLETS();
        }
        check(ok_notes, "100 0 0 (the default): the second and third babies copy the first, and each is noted Same tone");
        /* Each random, alone: any of the eleven, so most extra babies differ from the first. */
        g_twins[0] = 0; g_twins[1] = 0; g_twins[2] = 100;
        ok_notes = 1;
        differ = extras = 0;
        for (k = 0; k < 100; ++k) {
            TRIPLETS("Rand", k);
            a = VvfpSkinToneOf(GAME, rec(20)) & 0xFF;
            differ += (b != a) + (t != a);
            extras += 2;
            ok_notes = ok_notes && vvfp_skin_tone_is(b) && vvfp_skin_tone_is(t)
                       && st_twin_noted(rec(21)) == VVFP_SKIN_TONE_TWINS_RANDOM
                       && st_twin_noted(rec(22)) == VVFP_SKIN_TONE_TWINS_RANDOM;
            CLEAR_TRIPLETS();
        }
        check(ok_notes && differ >= 160 && differ < extras,
              "0 0 100: each extra baby any tone (most differ from the first), noted Each random");
        /* Each inherits, alone: the head rule on the parents' tones, their average +-1 on about 95%. */
        g_twins[0] = 0; g_twins[1] = 100; g_twins[2] = 0;
        ok_notes = 1;
        close_by = 0;
        for (k = 0; k < 100; ++k) {
            TRIPLETS("Inh", k);
            close_by += (b >= 4 && b <= 6) + (t >= 4 && t <= 6);
            ok_notes = ok_notes && st_twin_noted(rec(21)) == VVFP_SKIN_TONE_TWINS_INHERIT
                       && st_twin_noted(rec(22)) == VVFP_SKIN_TONE_TWINS_INHERIT;
            CLEAR_TRIPLETS();
        }
        check(ok_notes && close_by >= 175 && close_by < 200,
              "0 100 0: each extra baby rolls on its own by the head rule, noted Each inherits from the parents");
        /* All three 0: the rule before. */
        g_twins[0] = 0; g_twins[1] = 0; g_twins[2] = 0;
        ok_notes = 1;
        for (k = 0; k < 30; ++k) {
            TRIPLETS("Zero", k);
            a = VvfpSkinToneOf(GAME, rec(20)) & 0xFF;
            ok_notes = ok_notes && b == a && t == a && st_twin_noted(rec(22)) == VVFP_SKIN_TONE_TWINS_SAME;
            CLEAR_TRIPLETS();
        }
        check(ok_notes, "0 0 0: Same tone");
        /* Equal chances: ONE outcome per birth -- the second and third babies always by the same one -- and each
           of the three about a third of the births. */
        g_twins[0] = 100; g_twins[1] = 100; g_twins[2] = 100;
        ok_notes = 1;
        count[0] = count[1] = count[2] = count[3] = 0;
        for (k = 0; k < 300; ++k) {
            int n21, n22;
            TRIPLETS("Eq", k);
            n21 = st_twin_noted(rec(21));
            n22 = st_twin_noted(rec(22));
            a = VvfpSkinToneOf(GAME, rec(20)) & 0xFF;
            ok_notes = ok_notes && n21 >= 1 && n21 <= 3 && n22 == n21
                       && st_twin_noted(rec(20)) == (n21 | ST_TWIN_FIRST)
                       && (n21 != VVFP_SKIN_TONE_TWINS_SAME || (b == a && t == a));
            ++count[n21 >= 1 && n21 <= 3 ? n21 : 0];
            CLEAR_TRIPLETS();
        }
        check(ok_notes && count[0] == 0 && count[1] >= 70 && count[2] >= 70 && count[3] >= 70,
              "100 100 100: one outcome per birth for all its extra babies, each about a third of the births");

        /* Births told at once (VvfpSkinToneBorn: Parentage Export, every game; A New Home's only way): the outcome is
           rolled with the first baby and the same for the second and third. */
        ok_notes = 1;
        count[0] = count[1] = count[2] = count[3] = 0;
        for (k = 0; k < 300; ++k) {
            int n24, n25;
            t = VvfpSkinToneConceived(GAME, rec(1), rec(0));
            wsprintfA(name, "Told%dA", k);
            villager(23, name, 0, fa, mo);
            a = VvfpSkinToneBorn(GAME, rec(23), rec(1), NULL, 0);
            wsprintfA(name, "Told%dB", k);
            villager(24, name, 0, fa, mo);
            b = VvfpSkinToneBorn(GAME, rec(24), rec(1), rec(23), 0);
            wsprintfA(name, "Told%dC", k);
            villager(25, name, 0, fa, mo);
            i = VvfpSkinToneBorn(GAME, rec(25), rec(1), rec(23), 1);
            n24 = st_twin_noted(rec(24));
            n25 = st_twin_noted(rec(25));
            ok_notes = ok_notes && a == t && vvfp_skin_tone_is(b) && vvfp_skin_tone_is(i) && n24 >= 1 && n24 <= 3
                       && n25 == n24 && st_twin_noted(rec(23)) == (n24 | ST_TWIN_FIRST)
                       && (n24 != VVFP_SKIN_TONE_TWINS_SAME || (b == a && i == a))
                       && VvfpSkinTonePending(GAME, rec(1)) == 0;
            ++count[n24 >= 1 && n24 <= 3 ? n24 : 0];
            gone(23);
            gone(24);
            gone(25);
            later();
            (void)tone(0);
        }
        check(ok_notes && count[0] == 0 && count[1] >= 70 && count[2] >= 70 && count[3] >= 70,
              "births told at once: the first baby keeps the conception's tone; one outcome for the second and third");
        /* A single birth told at once: its first baby is noted (the Birth record names it only for two or three). */
        t = VvfpSkinToneConceived(GAME, rec(1), rec(0));
        villager(23, "Single", 0, fa, mo);
        check(VvfpSkinToneBorn(GAME, rec(23), rec(1), NULL, 1) == t
              && (st_twin_noted(rec(23)) & ST_TWIN_FIRST) != 0, "a single birth's baby is the conception's tone");
        check(VvfpSkinToneTwins(GAME, rec(23)) == 0, "the logs' read names nothing while the draws are not in");
        g_drawn = 1;
        check(VvfpSkinToneTwins(GAME, rec(23)) == st_twin_noted(rec(23)) && VvfpSkinToneTwins(4, rec(23)) == 0,
              "and the outcome noted once they are; another game's number answers nothing");
        g_drawn = 0;
        gone(23);
        g_twins[0] = VVFP_SKIN_TONE_TWINS_MAX; g_twins[1] = 0; g_twins[2] = 0;
#undef TRIPLETS
#undef CLEAR_TRIPLETS
    }

    printf("The logs' read\n");
    {
        /* VvfpSkinToneLogged: the tone a log record names (the owner, 2026-12-03: "record skin tone in all
           logs"), nothing while the draws are not in, Default/Base Game by its own number. */
        fresh_village(4, "Log", 777u);
        check(VvfpSkinToneLogged(GAME, rec(0)) == 0, "the logs name no tone while the draws are not in (the row off)");
        g_drawn = 1;
        later();
        (void)tone(0);
        check(VvfpSkinToneSet(GAME, rec(0), 7) == 1 && VvfpSkinToneLogged(GAME, rec(0)) == 7,
              "a kept tone is the one the logs name");
        check(VvfpSkinToneSet(GAME, rec(1), VVFP_SKIN_TONE_GAMES_OWN) == 1
              && VvfpSkinToneLogged(GAME, rec(1)) == VVFP_SKIN_TONE_GAMES_OWN,
              "a kept Default/Base Game is named as such (15), not left out");
        check(VvfpSkinToneLogged(4, rec(0)) == 0 && VvfpSkinToneLogged(GAME, NULL) == 0
              && VvfpSkinToneLogged(GAME, rec(0) + 1) == 0, "another game, no record or no record's start: nothing");
        /* A newborn the store has not looked at yet (a moment ago it was not there): looked at now and given its
           tone by the rules -- here the conception's promise -- exactly as the next draw would. */
        t = VvfpSkinToneConceived(GAME, rec(0), rec(2));
        villager(20, "LogBaby", 0, (const char *)rec(2) + LAYOUT[GAME].name, (const char *)rec(0) + LAYOUT[GAME].name);
        k = VvfpSkinToneLogged(GAME, rec(20));
        check(vvfp_skin_tone_is(t) && k == t, "a newborn just there is named with the tone promised at the conception");
        later();
        check(VvfpSkinToneBirth(GAME, rec(20)) == t && (VvfpSkinToneOf(GAME, rec(20)) & 0xFF) == t,
              "and that tone is the one kept for it");
        /* A villager whose record the game has just cleared (a death) is still named by the roster of a moment
           ago; once the village has been looked at again, nobody is named for that record. */
        a = VvfpSkinToneLogged(GAME, rec(3));
        check(vvfp_skin_tone_is(a), "(a villager's tone before the death)");
        rec(3)[LAYOUT[GAME].present] = 0;
        check(VvfpSkinToneLogged(GAME, rec(3)) == a, "at the death itself the tone is still named");
        gone(3);
        later();
        (void)tone(0);
        check(VvfpSkinToneLogged(GAME, rec(3)) == 0, "a cleared record names no tone: never a guess");
        g_drawn = 0;
    }

    printf("The first draw is toned\n");
    {
        /* The owner, 2026-12-11: "loading skin tones on villagers should be instant in all cases" -- the founder
           pick, the Details screen, held babies.  Each draw below comes at once, with no time passing since the
           last look at the village (never later()): the villager's tone is there on its first draw. */
        unsigned int sync_was;
        fresh_village(2, "Now", 9001u);
        for (i = 0; i < 12; ++i) {
            (void)tone(i);
        }
        /* Select: the next candidate is made in the next free record and drawn that frame. */
        villager(12, "Pick", 300, "", "");
        t = VvfpSkinToneGet(GAME, rec(12));
        a = VvfpSkinToneOf(GAME, rec(12)) & 0xFF;
        check(vvfp_skin_tone_is(a) && t == st_drawn_tone((unsigned char)a),
              "a new candidate (Select) is drawn in its own tone on its first draw");
        /* Reject: the same record holds a new candidate at once. */
        villager(12, "Pick2", 300, "", "");
        t = VvfpSkinToneGet(GAME, rec(12));
        b = VvfpSkinToneOf(GAME, rec(12)) & 0xFF;
        check(vvfp_skin_tone_is(b) && t == st_drawn_tone((unsigned char)b),
              "the next candidate in the same record (Reject) is drawn in its own tone on its first draw");
        /* The pick screen before anyone is chosen: the only villager there is replaced (another village to the store). */
        fresh_village(3, "Solo", 31337u);
        clear_village();
        villager(0, "Cand1", 300, "", "");
        (void)tone(0);
        for (k = 0; k < 6; ++k) {
            wsprintfA(name, "Cand%d", k + 2);
            villager(0, name, 300, "", "");
            t = VvfpSkinToneGet(GAME, rec(0));
            a = VvfpSkinToneOf(GAME, rec(0)) & 0xFF;
            if (!vvfp_skin_tone_is(a) || t != st_drawn_tone((unsigned char)a)) {
                break;
            }
        }
        check(k == 6, "each re-rolled candidate with nobody chosen yet is toned on its first draw (six in a row)");
        /* A newborn: the baby the mother held, drawn the moment it is a villager, in exactly the promised tone. */
        fresh_village(4, "Born", 4711u);
        for (i = 0; i < 12; ++i) {
            (void)tone(i);
        }
        t = VvfpSkinToneConceived(GAME, rec(0), rec(1));
        later();
        check(VvfpSkinToneHeld(GAME, rec(0)) == st_drawn_tone((unsigned char)t), "(the held baby shows the promise)");
        villager(20, "Babe", 0, (const char *)rec(1) + LAYOUT[GAME].name, (const char *)rec(0) + LAYOUT[GAME].name);
        k = VvfpSkinToneGet(GAME, rec(20));
        check(vvfp_skin_tone_is(t) && k == st_drawn_tone((unsigned char)t)
              && (VvfpSkinToneOf(GAME, rec(20)) & 0xFF) == t,
              "a newborn is drawn in the promised tone on its first draw");
        /* A rename (the Details screen, Last Names): the same villager, the same tone, on the first draw after it. */
        a = VvfpSkinToneOf(GAME, rec(5)) & 0xFF;
        later();
        (void)tone(5);
        lstrcpynA((char *)rec(5) + LAYOUT[GAME].name, "Renamed", (int)LAYOUT[GAME].name_bytes);
        t = VvfpSkinToneGet(GAME, rec(5));
        check(vvfp_skin_tone_is(a) && t == st_drawn_tone((unsigned char)a)
              && (VvfpSkinToneOf(GAME, rec(5)) & 0xFF) == a,
              "a villager just renamed keeps their tone on the first draw after the rename");
        /* A record that cannot be known (no slot yet) is looked at once, not on every draw. */
        g_harness_slot = 0;
        villager(30, "Nobody", 300, "", "");
        (void)VvfpSkinToneGet(GAME, rec(30));
        sync_was = g_sync_tick;
        g_ticks += 5;
        (void)VvfpSkinToneGet(GAME, rec(30));
        (void)VvfpSkinToneGet(GAME, rec(30));
        check(g_sync_tick == sync_was, "a villager that cannot be known costs one look, not one every draw");
        g_harness_slot = 4;
        gone(30);
    }

    remove_tree(g_root);
    printf("%s\n", failures ? "FAILED" : "ALL PASSED");
    return failures != 0;
}
