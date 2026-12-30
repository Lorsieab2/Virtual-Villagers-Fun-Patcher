/* Runtime harness for "VVFP Last Names.dll"'s VvfpRuleLastName2: the last
   name a baby takes by the village's rule and each parent's own rule (the
   owner, 2026-10-09).  32-bit only; tests/test_last_names_own_rules.py builds
   and runs it.

   The companion's own source is included whole, so what runs here is the
   shipped reading of the Last Names record and the shipped choice.  Only the
   "My Documents" folder is the harness's: SHGetSpecialFolderPathA answers the
   folder given on the command line, so every record is written under it and
   nothing under Documents\LDW.

     1. Every combination of the father's own rule (none, father, mother,
        50:50), the mother's own rule (the same four) and the village's rule
        (none, father, mother, 50:50, "Random from list"): one parent's own
        rule decides; both parents' when they agree; the village's when they
        disagree or neither has one; nothing changes when no rule decides.
     2. A parent's own rule is theirs only by name, head, body AND sex: a
        namesake with other looks, a parent whose looks are unknown, or a
        line for the other sex is not theirs.
     3. A name kept in UTF-8 in the record (Élodie) is the game's Latin-1.
     4. A record without "villager" lines (an earlier build's) works as before.
     5. Head 0 and body 0 are real looks; only a negative look is unknown.
     6. VvfpRelookLastName: a change of looks copies exactly the matching
        line (name, sex, old looks) to the new looks right after it (the old
        line stays for a child already conceived), through a temporary file;
        with slot 0 the slot is the save that holds the name.
     7. "From the father" / "From the mother" give that parent's last name
        only: none when that known parent has none, never the other's.
     8. A village with no rule recorded (no file, or no rule line) -- or a
        birth whose village cannot be told -- uses "From the father", in
        every game; "list" and "each" still change nothing.
     9. The record in the save's own folder.
    10. A parent's own "Random last name from the list": every child a name
        of the list, all 50 reachable and evenly drawn (chi-square), twins
        each their own draw; disagreeing parents use the village's rule; an
        unknown rule code is no rule.
    11. 50:50 is a fair draw for each child, twins born in the same tick too.
    12. "From the mother" is the mother's: triplets, a renamed or numbered
        mother, a mother with no last name, an unknown mother, own rules.
    15. A sex change (VvfpVillagerSexChanged): the villager's own line takes
        the new sex, every other byte kept; a parent recorded in the father's
        (mother's) place whose line now has the other sex still has their own
        rule -- only when the slot's "Sex Changes" log names them.
    16. A villager who arrives (the owner, 2026-11-19): a one-word name gets
        a last name drawn from the list; a name with a last name keeps it; a
        last name that would not fit is not given.
    17. The choose-your-founders screen (The Tree of Life, New Believers): a
        name that fits is the stock line; a wider one is drawn whole in
        centred lines broken at its spaces, one line height apart.
    18. The Mausoleum (The Tree of Life, New Believers; the owner,
        2026-12-08): a name with a last name in two centred lines, the first
        name over the rest (a numeral, a hyphenated or many-word last name
        kept with it); a name without one is the stock line; a typed line
        wider than the grave broken again at its spaces; never cut.

   Exit code 0 when every check passes. */
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <shlobj.h>
#include <stdio.h>
#include <stdlib.h>

static char g_docs[MAX_PATH];

static BOOL harness_docs(HWND owner, LPSTR path, int folder, BOOL create) {
    (void)owner;
    (void)folder;
    (void)create;
    lstrcpynA(path, g_docs, MAX_PATH);
    return TRUE;
}
#define SHGetSpecialFolderPathA harness_docs

#include "vvfp_last_names.c"

static int failures;
static int checks;

static char g_path[MAX_PATH * 2];

static void record(const char *rule, const char *lines) {
    FILE *f = fopen(g_path, "wb");
    if (f == NULL) {
        printf("  FAIL cannot write %s\n", g_path);
        exit(2);
    }
    fprintf(f, "VVFP LAST NAMES v1 game=%d\n", g_game);
    if (rule != NULL) {
        fprintf(f, "rule\t%s\n", rule);
    }
    fputs(lines, f);
    fclose(f);
}

/* The baby's name after the rule: "Kid <last>" or "Kid Akikai" unchanged. */
static const char *born(const char *father, int fh, int fb, const char *mother, int mh, int mb) {
    static char name[24];
    strcpy(name, "Kid Akikai");
    VvfpRuleLastName2(name, sizeof name, father, fh, fb, mother, mh, mb, 1);
    return name;
}

static void check(int ok, const char *what) {
    ++checks;
    printf("  %s %s\n", ok ? "ok  " : "FAIL", what);
    failures += !ok;
}

/* 17: the founders screen's game routines, faked: every letter 10 pixels wide, lines 16 apart; each draw kept. */
#define FAKE_DRAWS 8
static struct { char text[FOUNDER_LINE_MAX]; int x, y; unsigned int colour; void *font; } g_draws[FAKE_DRAWS];
static int g_draw_count;
static void __fastcall fake_centred(void *holder, void *edx, const char *text, int x, int y, unsigned int colour,
                                    void *font) {
    (void)holder;
    (void)edx;
    if (g_draw_count < FAKE_DRAWS) {
        strncpy(g_draws[g_draw_count].text, text, FOUNDER_LINE_MAX - 1);
        g_draws[g_draw_count].text[FOUNDER_LINE_MAX - 1] = '\0';
        g_draws[g_draw_count].x = x;
        g_draws[g_draw_count].y = y;
        g_draws[g_draw_count].colour = colour;
        g_draws[g_draw_count].font = font;
    }
    ++g_draw_count;
}
static int __fastcall fake_width(void *font, void *edx, const char *text, float scale) {
    (void)font;
    (void)edx;
    return (int)(10.0f * scale * (float)strlen(text));
}
static int __fastcall fake_line_height(void *font, void *edx, int unused) {
    (void)font;
    (void)edx;
    (void)unused;
    return 16;
}
static int drawn_founder(const char *name, void *font) {
    static struct founders_site fake;
    fake.call = 0;
    fake.centred = (unsigned int)(uintptr_t)fake_centred;
    fake.width = (unsigned int)(uintptr_t)fake_width;
    fake.line_height = (unsigned int)(uintptr_t)fake_line_height;
    g_founders = &fake;
    g_draw_count = 0;
    memset(g_draws, 0, sizeof g_draws);
    founder_name((void *)0x1234, NULL, name, 398, 0x91, 0xFF112233u, font);
    return g_draw_count;
}

/* 18: the Mausoleum's grave name, drawn as the stock call does it: no font of its own (0), so the renderer's
   ([[holder] + 0x5C]) is measured; the light copy's colour and place (the first column, y 0x6C + 10). */
static void *g_memorial_ctx_font = (void *)0x5678;
static void *g_measured_font;
static int __fastcall fake_memorial_width(void *font, void *edx, const char *text, float scale) {
    g_measured_font = font;
    return fake_width(font, edx, text, scale);
}
static int drawn_memorial(const char *name) {
    static struct memorial_site fake;
    static unsigned char ctx[0x60];
    static void *holder[1];
    fake.centred = (unsigned int)(uintptr_t)fake_centred;
    fake.width = (unsigned int)(uintptr_t)fake_memorial_width;
    fake.line_height = (unsigned int)(uintptr_t)fake_line_height;
    *(void **)(ctx + 0x5C) = g_memorial_ctx_font;
    holder[0] = ctx;
    g_memorial = &fake;
    g_draw_count = 0;
    g_measured_font = NULL;
    memset(g_draws, 0, sizeof g_draws);
    memorial_name(holder, NULL, name, 185, 0x6C + 10, 0xFFF5E762u, NULL);
    if (g_draw_count > 1 && g_measured_font != g_memorial_ctx_font) {
        return -1;                       /* measured in some other font than the one drawn */
    }
    return g_draw_count;
}

static const char *const OWN[4] = { NULL, "father", "mother", "random" };
static const char *const VILLAGE[5] = { NULL, "father", "mother", "random", "list" };

int main(int argc, char **argv) {
    char folder[MAX_PATH * 2], exe[MAX_PATH], *base, *dot;
    int f, m, v, k;
    if (argc < 2) {
        printf("usage: last_names_harness <documents folder>\n");
        return 2;
    }
    lstrcpynA(g_docs, argv[1], MAX_PATH);
    GetModuleFileNameA(NULL, exe, MAX_PATH);
    base = strrchr(exe, '\\');
    base = base ? base + 1 : exe;
    dot = strrchr(base, '.');
    if (dot) {
        *dot = '\0';
    }
    _snprintf(folder, sizeof folder, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher Data\\Last Names", g_docs, base);
    SHCreateDirectoryExA(NULL, folder, NULL);
    _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers 3 Last Names - Save 1.dat", folder);
    g_game = 3;
    install_state = 1;

    printf("1. Every combination of the parents' own rules and the village's\n");
    for (f = 0; f < 4; ++f) {
        for (m = 0; m < 4; ++m) {
            for (v = 0; v < 5; ++v) {
                char lines[256], what[160];
                const char *decided, *got;
                lines[0] = '\0';
                if (OWN[f]) {
                    _snprintf(lines, sizeof lines, "villager\tAgo Bahati\t5\t6\tM\t%s\n", OWN[f]);
                }
                if (OWN[m]) {
                    size_t n = strlen(lines);
                    _snprintf(lines + n, sizeof lines - n, "villager\tAipi Wanjiko\t7\t8\tF\t%s\n", OWN[m]);
                }
                record(VILLAGE[v], lines);
                decided = OWN[f] && OWN[m] ? (strcmp(OWN[f], OWN[m]) == 0 ? OWN[f] : "coin")
                          : OWN[f] ? OWN[f] : OWN[m] ? OWN[m] : VILLAGE[v];
                if (decided == NULL) {
                    decided = "father";             /* no village rule: DEFAULT_RULE */
                }
                _snprintf(what, sizeof what, "father %-6s mother %-6s village %-6s -> %s",
                          OWN[f] ? OWN[f] : "-", OWN[m] ? OWN[m] : "-", VILLAGE[v] ? VILLAGE[v] : "-",
                          strcmp(decided, "coin") == 0 ? "a coin between the parents' own rules" : decided);
                if (strcmp(decided, "coin") == 0) {
                    /* The owner, 2026-10-31: an own rule always beats the village's; disagreeing parents'
                       own rules are picked by a fair coin for each child -- never the village's rule, so
                       never "Kid Akikai" (the village's "Random from list" leaves the family's). */
                    int dad = 0, mum = 0;
                    for (k = 0; k < 128; ++k) {
                        got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                        dad += strcmp(got, "Kid Bahati") == 0;
                        mum += strcmp(got, "Kid Wanjiko") == 0;
                    }
                    /* father vs mother: about 64 / 64; father vs 50:50 (or mother vs 50:50): about 96 / 32. */
                    check(dad + mum == 128 && dad >= 16 && mum >= 16, what);
                } else if (strcmp(decided, "random") == 0) {
                    int dad = 0, mum = 0;
                    for (k = 0; k < 64; ++k) {
                        got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                        dad += strcmp(got, "Kid Bahati") == 0;
                        mum += strcmp(got, "Kid Wanjiko") == 0;
                        Sleep(k % 3 == 0 ? 16 : 0);
                    }
                    check(dad + mum == 64 && dad > 0 && mum > 0, what);
                } else {
                    got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                    check(strcmp(got, strcmp(decided, "list") == 0 ? "Kid Akikai"
                                      : strcmp(decided, "father") == 0 ? "Kid Bahati" : "Kid Wanjiko") == 0,
                          what);
                }
            }
        }
    }

    printf("2. Only that villager's own rule\n");
    record("father", "villager\tAgo Bahati\t5\t6\tM\tmother\n");
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0, "the father himself");
    check(strcmp(born("Ago Bahati", 5, 9, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "a namesake with another body: the village's");
    check(strcmp(born("Ago Bahati", 1, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "a namesake with another head: the village's");
    check(strcmp(born("Ago Bahati", -1, -1, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "his looks unknown: the village's");
    check(strcmp(born("Ago Bahatix", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahatix") == 0,
          "another name: the village's");
    record("father", "villager\tAgo Bahati\t5\t6\tF\tmother\n");
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "a line for a woman is never a father's");
    record("father", "villager\tAgo Bahati\t5\t6\tM\tmother\nvillager\tAgo Bahati\t5\t6\tM\tfather\n");
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "two lines that disagree: no own rule");
    record("father", "villager\tAgo Bahati\t5\t6\tM\tmother\textra\nvillager\tAgo Bahati\t5\tx\tM\tmother\n");
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "malformed lines are skipped");

    printf("3. A UTF-8 name in the record is the game's Latin-1\n");
    record("father", "villager\t\xC3\x89lodie Wanjiko\t7\t8\tF\tmother\n");
    check(strcmp(born("Ago Bahati", 5, 6, "\xC9lodie Wanjiko", 7, 8), "Kid Wanjiko") == 0, "\\xC9lodie");
    record("father", "villager\t\xC5\xA0ime D\xE2\x80\x99" "Arcy\t7\t8\tF\tmother\n");
    check(strcmp(born("Ago Bahati", 5, 6, "\x8Aime D\x92" "Arcy", 7, 8), "Kid D\x92" "Arcy") == 0, "bytes 0x80-0x9F");
    {
        char there[64], back[32];
        check(utf8_of("\x8Aime\x92\xC9", there, sizeof there) == 10
              && strcmp(there, "\xC5\xA0ime\xE2\x80\x99\xC3\x89") == 0
              && latin1_of(there, 10, back, sizeof back) && strcmp(back, "\x8Aime\x92\xC9") == 0
              && utf8_of("a\x81", there, sizeof there) == 0 && !latin1_of("\xCE\x91", 2, back, sizeof back),
              "a last name of the player's is written and read back");
    }

    printf("4. An earlier build's record\n");
    record("mother", "whole\tBig Bob\n");
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0, "the village's rule");
    DeleteFileA(g_path);
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0, "no record: the father's");

    printf("5. Head 0 and body 0 are real looks\n");
    record("father", "villager\tAgo Bahati\t0\t0\tM\tmother\nvillager\tAipi Wanjiko\t0\t0\tF\tmother\n");
    check(strcmp(born("Ago Bahati", 0, 0, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0, "a father with head 0, body 0");
    check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 0, 0), "Kid Wanjiko") == 0, "a mother with head 0, body 0");
    check(strcmp(born("Ago Bahati", -1, -1, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
          "unknown looks (negative) are not 0");

    printf("6. A change of looks takes the villager's rule along (VvfpRelookLastName)\n");
    {
        static const char before[] = "VVFP LAST NAMES v1 game=3\nrule\tfather\nwhole\tBig Bob\n"
                                     "villager\tAgo Bahati\t5\t6\tM\tmother\n"
                                     "villager\tAgo Bahati\t5\t6\tF\trandom\n"
                                     "villager\tAgo Bahati\t1\t1\tM\trandom\n"
                                     "villager\t\xC3\x89lodie\t7\t8\tF\tmother\n";
        static const char after[] = "VVFP LAST NAMES v1 game=3\nrule\tfather\nwhole\tBig Bob\n"
                                    "villager\tAgo Bahati\t5\t6\tM\tmother\n"
                                    "villager\tAgo Bahati\t0\t12\tM\tmother\n"
                                    "villager\tAgo Bahati\t5\t6\tF\trandom\n"
                                    "villager\tAgo Bahati\t1\t1\tM\trandom\n"
                                    "villager\t\xC3\x89lodie\t7\t8\tF\tmother\n";
        char got[1024], save[MAX_PATH * 2], tmp[MAX_PATH * 2 + 16];
        FILE *fp;
        size_t n;
        record(NULL, "");
        fp = fopen(g_path, "wb");
        fputs(before, fp);
        fclose(fp);
        check(VvfpRelookLastName("Ago Bahati", 1, 5, 6, 0, 12, 1) == 1, "one line copied to the new looks");
        fp = fopen(g_path, "rb");
        n = fread(got, 1, sizeof got - 1, fp);
        fclose(fp);
        got[n] = '\0';
        check(strcmp(got, after) == 0, "the copy right after it, nothing else changed, byte for byte");
        _snprintf(tmp, sizeof tmp, "%s.relook-tmp", g_path);
        check(GetFileAttributesA(tmp) == INVALID_FILE_ATTRIBUTES, "no temporary file left");
        check(strcmp(born("Ago Bahati", 0, 12, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
              "the next birth finds him by his new looks");
        check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
              "and a child conceived before the change still by the old ones");
        check(VvfpRelookLastName("Ago Bahati", 1, 5, 6, 0, 12, 1) == 0, "done again: not doubled");
        check(VvfpRelookLastName("Ago Bahati", 1, 8, 8, 9, 9, 1) == 0, "no line with those looks: nothing");
        check(VvfpRelookLastName("Ago Bahati", 1, 0, 12, 0, 12, 1) == 0, "the same looks: nothing");
        check(VvfpRelookLastName("\xC9lodie", 0, 7, 8, 2, 3, 1) == 1, "a Latin-1 name");
        /* Slot 0: the slot whose save holds the name. */
        _snprintf(save, sizeof save, "%s\\LDW\\%s\\Virtual Villagers - The Secret City1.ldw", g_docs, base);
        fp = fopen(save, "wb");
        fwrite("ldwg\0\0Ago Bahati\0\0", 1, 19, fp);
        fclose(fp);
        check(VvfpRelookLastName("Ago Bahati", 1, 1, 1, 4, 4, 0) == 1, "slot 0: found from the save");
        /* The village copied to slot 2: either record could be the village's, so neither is written. */
        {
            char copy[MAX_PATH * 2], record2[MAX_PATH * 2], had[2048], has[2048], name[24];
            size_t n;
            _snprintf(copy, sizeof copy, "%s\\LDW\\%s\\Virtual Villagers - The Secret City2.ldw", g_docs, base);
            _snprintf(record2, sizeof record2, "%s\\Virtual Villagers 3 Last Names - Save 2.dat", folder);
            CopyFileA(save, copy, FALSE);
            CopyFileA(g_path, record2, FALSE);
            check(VvfpRelookLastName("Ago Bahati", 1, 1, 1, 3, 3, 0) == 0, "slot 0, two copies: no record re-keyed");
            record("village", "used\tAlpha\n");
            CopyFileA(g_path, record2, FALSE);
            fp = fopen(g_path, "rb");
            had[n = fread(had, 1, sizeof had - 1, fp)] = '\0';
            fclose(fp);
            strcpy(name, "Kid Akikai");
            VvfpRuleLastName2(name, sizeof name, "Ago Bahati", 5, 6, NULL, -1, -1, 0);
            fp = fopen(g_path, "rb");
            has[n = fread(has, 1, sizeof has - 1, fp)] = '\0';
            fclose(fp);
            check(strcmp(had, has) == 0, "slot 0, two copies: a birth's names are added to neither record");
            check(strcmp(name, "Kid Alpha") == 0 || strcmp(name, "Kid Bahati") == 0, "and the shared rule is still read");
            DeleteFileA(copy);
            strcpy(name, "Kid Akikai");
            VvfpRuleLastName2(name, sizeof name, "Ago Bahati", 5, 6, NULL, -1, -1, 0);
            fp = fopen(g_path, "rb");
            has[n = fread(has, 1, sizeof has - 1, fp)] = '\0';
            fclose(fp);
            check(strstr(has, "used\tBahati") != NULL, "one save alone: its record is still added to");
            DeleteFileA(record2);
        }
        DeleteFileA(save);
    }

    printf("6b. An accented whole first name, and a name one byte too long for the game\n");
    {
        static char name[40];
        record("mother", "whole\t\xC3\x89lodie May\n");
        check(strcmp(born("Ago Bahati", 5, 6, "\xC9lodie May", 7, 8), "Kid") == 0,
              "the file's UTF-8 whole name is the game's Windows-1252 one: May is no last name");
        record("father", "");
        strcpy(name, "Abcdefghijkl");
        VvfpRuleLastName2(name, 0x19, "Ago Bcdefghijkl", 5, 6, NULL, -1, -1, 1);
        check(strcmp(name, "Abcdefghijkl") == 0, "24 characters: one more than the game's name holds, left as it is");
        VvfpRuleLastName2(name, 0x19, "Ago Bcdefghijk", 5, 6, NULL, -1, -1, 1);
        check(strcmp(name, "Abcdefghijkl Bcdefghijk") == 0, "23 characters fit");
    }

    printf("7. The rule's parent only, never the other (the owner, 2026-10-14), in every game\n");
    {
        int g;
        for (g = 1; g <= 5; ++g) {
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            record("father", "");
            check(strcmp(born("Hokou Helaku", 0, 15, "Alana Tawonga", 29, 15), "Kid Helaku") == 0,
                  "From the father: Hokou Helaku's, not Alana Tawonga's");
            check(strcmp(born("Ago", 5, 6, "Aipi Wanjiko", 7, 8), "Kid") == 0,
                  "From the father, the father with no last name: none, never the mother's or the family's");
            check(strcmp(born(NULL, -1, -1, "Aipi Wanjiko", 7, 8), "Kid Akikai") == 0,
                  "From the father, the father unknown: the family's stays");
            record("mother", "");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi", 7, 8), "Kid") == 0,
                  "From the mother, the mother with no last name: none, never the father's");
            record("random", "");
            check(strcmp(born("Ago", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
                  "50:50 with one parent's last name: that one");
        }
        g_game = 3;
    }

    printf("8. A village with no rule recorded: \"From the father\" (the owner, 2026-10-14), in every game\n");
    {
        int g;
        for (g = 1; g <= 5; ++g) {
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            DeleteFileA(g_path);
            check(strcmp(born("Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25), "Kid Chinaka") == 0,
                  "no record: Watu is his father Keiau Chinaka's, not his mother's family's");
            {
                static char name[24];
                strcpy(name, "Kid Akikai");
                VvfpRuleLastName2(name, sizeof name, "Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25, 0);
                check(strcmp(name, "Kid Chinaka") == 0, "no slot and no save names the parents: the father's");
            }
            check(strcmp(born("Ago", 5, 6, "Aipi Wanjiko", 7, 8), "Kid") == 0,
                  "no record, the father with no last name: none, never the mother's");
            check(strcmp(born(NULL, -1, -1, "Aipi Wanjiko", 7, 8), "Kid Akikai") == 0,
                  "no record, the father unknown: the family's stays");
            record(NULL, "whole\tBig Bob\n");
            check(strcmp(born("Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25), "Kid Chinaka") == 0,
                  "a record with no rule line: the father's");
            record(NULL, "villager\tZucca Wanjiko\t13\t25\tF\tmother\n");
            check(strcmp(born("Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25), "Kid Wanjiko") == 0,
                  "no rule line, the mother's own rule: hers");
            record("each", "");
            check(strcmp(born("Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25), "Kid Akikai") == 0,
                  "Choose from list: unchanged");
            record("list", "");
            check(strcmp(born("Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25), "Kid Akikai") == 0,
                  "Random from list: unchanged");
            record("mother", "");
            check(strcmp(born("Keiau Chinaka", 9, 8, "Zucca Wanjiko", 13, 25), "Kid Wanjiko") == 0,
                  "From the mother recorded: the mother's");
            DeleteFileA(g_path);
        }
        g_game = 3;
    }

    printf("9. One folder per save: the record in the save's own folder (native/shared/per_save.h)\n");
    {
        char own[MAX_PATH * 2], older[MAX_PATH * 2];
        _snprintf(older, sizeof older, "%s\\Virtual Villagers 3 Last Names - Save 1.dat", folder);
        DeleteFileA(older);
        _snprintf(own, sizeof own, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher\\Save 1\\Data\\Last Names", g_docs, base);
        SHCreateDirectoryExA(NULL, own, NULL);
        lstrcatA(own, "\\Virtual Villagers 3 Last Names - Save 1.dat");
        g_game = 3;
        lstrcpynA(g_path, own, sizeof g_path);
        record("mother", "villager\tAgo Bahati\t5\t6\tM\tmother\n");
        check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
              "the village's rule is read from the save's own folder");
        check(VvfpRelookLastName("Ago Bahati", 1, 5, 6, 2, 2, 1) == 1
              && GetFileAttributesA(older) == INVALID_FILE_ATTRIBUTES,
              "a change of looks is written there, nothing in the older layout's folder");
        check(strcmp(born("Ago Bahati", 2, 2, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
              "...and the next birth finds him by his new looks there");
        DeleteFileA(own);
    }

    /* The list the game's own would be (VvfpStartup reads it from the executable; the emulator test in
       tests/test_last_names_random_rule.py runs the shipped DLL over each game's real list). */
    for (k = 0; k < FAMILIES; ++k) {
        _snprintf(g_last[k], sizeof g_last[k], "Ln%c%c", 'a' + k / 26, 'a' + k % 26);
    }

    printf("10. \"Random last name from the list\", a parent's own rule (the owner, v1.35.79), in every game\n");
    {
        int g;
        for (g = 1; g <= 5; ++g) {
            int counts[FAMILIES], all_listed = 1, reached = 0, same = 0, i;
            double chi = 0.0;
            const int draws = 2500;
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            memset(counts, 0, sizeof counts);
            record("father", "villager\tAgo Bahati\t5\t6\tM\tlist\n");
            for (i = 0; i < draws; ++i) {
                const char *got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                int found = -1, j;
                for (j = 0; j < FAMILIES; ++j) {
                    if (strncmp(got, "Kid ", 4) == 0 && strcmp(got + 4, g_last[j]) == 0) {
                        found = j;
                    }
                }
                if (found < 0) {
                    all_listed = 0;
                } else {
                    ++counts[found];
                }
            }
            for (i = 0; i < FAMILIES; ++i) {
                double e = (double)draws / FAMILIES;
                reached += counts[i] > 0;
                chi += (counts[i] - e) * (counts[i] - e) / e;
            }
            check(all_listed, "the father's own rule: every child's last name is one of the list's");
            check(reached == FAMILIES, "every one of the 50 names is drawn, the first and the last too");
            check(chi < 90.0, "evenly: chi-square over 50 names below 90 (49 degrees of freedom, p < 0.001)");
            for (i = 0; i < 1000; ++i) {     /* twins: two births in a row, in the same tick */
                char first[24];
                strcpy(first, born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8));
                same += strcmp(first, born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8)) == 0;
            }
            check(same < 60, "twins born together each get their own draw (about 1 pair in 50 alike)");
            record("father", "villager\tAipi Wanjiko\t7\t8\tF\tlist\n");
            memset(counts, 0, sizeof counts);
            reached = 0;
            for (i = 0; i < 500; ++i) {
                const char *got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                int j;
                for (j = 0; j < FAMILIES; ++j) {
                    if (strcmp(got + 4, g_last[j]) == 0) {
                        ++counts[j];
                    }
                }
            }
            for (i = 0; i < FAMILIES; ++i) {
                reached += counts[i] > 0;
            }
            check(reached >= 45, "the mother's own rule: drawn from the list too");
            record("father", "villager\tAgo Bahati\t5\t6\tM\tlist\nvillager\tAipi Wanjiko\t7\t8\tF\tmother\n");
            {
                int drawn = 0, hers = 0, other = 0;
                for (i = 0; i < 200; ++i) {
                    const char *got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                    if (strcmp(got, "Kid Wanjiko") == 0) {
                        ++hers;
                    } else if (strncmp(got, "Kid Ln", 6) == 0) {
                        ++drawn;
                    } else {
                        ++other;
                    }
                }
                check(other == 0 && hers > 60 && drawn > 60,
                      "parents' own rules disagree: a coin for each child between his draw and her name, "
                      "never the village's From the father");
            }
            record("list", "villager\tAgo Bahati\t5\t6\tM\tlist\nvillager\tAipi Wanjiko\t7\t8\tF\tlist\n");
            check(strncmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Ln", 6) == 0,
                  "both parents' own: a draw (under the village's Random from list too)");
            record("father", "villager\tAgo Bahati\t5\t6\tM\tlisx\nvillager\tAgo Bahati\t5\t6\tM\tlist2\n");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
                  "an unknown rule code is no rule: the village's");
            {
                static char name[8];
                strcpy(name, "Kid");       /* room 8: "Kid Lnaa" needs 9 bytes: none fits */
                VvfpRuleLastName2(name, sizeof name, "Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8, 1);
                check(strcmp(name, "Kid") == 0, "no list name fits the field: the name is left as it is");
            }
            DeleteFileA(g_path);
        }
        g_game = 3;
    }

    printf("11. 50:50 is a fair draw for each child, twins too\n");
    {
        int g, i;
        for (g = 1; g <= 5; ++g) {
            int dad = 0, differ = 0;
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            record("random", "");
            for (i = 0; i < 1000; ++i) {     /* no Sleep: births in the same tick */
                char first[24];
                strcpy(first, born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8));
                dad += strcmp(first, "Kid Bahati") == 0;
                differ += strcmp(first, born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8)) != 0;
            }
            check(dad > 420 && dad < 580, "the father's in about half of 1000 births");
            check(differ > 420 && differ < 580, "twins born together differ about half the time");
            DeleteFileA(g_path);
        }
        g_game = 3;
    }

    printf("12. From the mother is the mother's (the owner, v1.35.79), in every game\n");
    {
        int g;
        for (g = 1; g <= 5; ++g) {
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            record("mother", "");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0
                  && strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0
                  && strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
                  "triplets: each the mother's, never the father's");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Okelani", 7, 8), "Kid Okelani") == 0,
                  "a mother renamed before the birth: the name she has at the birth");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko II", 7, 8), "Kid Wanjiko") == 0,
                  "a numbered mother: her last name, not her numeral");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi", 7, 8), "Kid") == 0,
                  "a mother with no last name: none, never the father's or the family's");
            check(strcmp(born("Ago", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
                  "a father with no last name changes nothing");
            check(strcmp(born("Ago Bahati", 5, 6, NULL, -1, -1), "Kid Akikai") == 0,
                  "the mother unknown: the family's stays, never the father's");
            record("father", "villager\tAipi Wanjiko\t7\t8\tF\tmother\n");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
                  "her own From the mother under the village's From the father");
            record("father", "villager\tAgo Bahati\t5\t6\tM\tmother\n");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Wanjiko") == 0,
                  "his own From the mother: the mother's, not his");
            DeleteFileA(g_path);
        }
        g_game = 3;
    }

    printf("13. \"Random from the existing Village Names\" (the owner, 2026-10-31), in every game\n");
    {
        /* A New Believers-sized table (its stride names its look-alike byte, +0x1CE1): 5 records, the
           active byte at +4, the name (24 bytes) at +0x10. */
        static unsigned char table[5 * 0x2F44];
        static const char *const NAMES[5] = { "Tiki Okelani", "Gone Zzzyx", "Kid Akikai", "Papa Powaka II",
                                              "Statue Stoney" };
        static const char used5[] = "used\tAlpha\nused\tBeta\nused\tGamma\nused\tTwo Words\n"
                                    "used\tAbcdefghijklmnopqrstuvwxyz\n";
        int g, i, j;
        memset(table, 0, sizeof table);
        for (j = 0; j < 5; ++j) {
            unsigned char *r = table + (size_t)j * 0x2F44;
            r[4] = j == 1 ? 0 : 1;                   /* record 1 is not in use */
            r[0x1CE1] = j == 4 ? 1 : 0;              /* record 4 is a stand-in (a look-alike) */
            memcpy(r + 0x10, NAMES[j], strlen(NAMES[j]));
        }
        for (g = 1; g <= 5; ++g) {
            static const char *const EVER[5] = { "Alpha", "Beta", "Gamma", "Bahati", "Wanjiko" };
            int counts[5], other = 0, reached = 0, seen_dad = 0, from_list = 0, okelani = 0, powaka = 0, bad = 0;
            double chi = 0.0;
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            record("village", used5);
            memset(counts, 0, sizeof counts);
            for (i = 0; i < 2500; ++i) {
                const char *got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                int found = -1;
                for (j = 0; j < 5; ++j) {
                    if (strcmp(got + 4, EVER[j]) == 0) {
                        found = j;
                    }
                }
                if (strncmp(got, "Kid ", 4) != 0 || found < 0) {
                    ++other;
                } else {
                    ++counts[found];
                }
            }
            for (j = 0; j < 5; ++j) {
                reached += counts[j] > 0;
                chi += (counts[j] - 500.0) * (counts[j] - 500.0) / 500.0;
            }
            check(other == 0, "the village's rule: only the record's used names and the parents' -- never one "
                              "with a space, one too long for the field, or the family's");
            check(reached == 5 && chi < 25.0, "every ever-used name drawn, evenly (chi-square, 4 df, below 25)");
            record("father", "villager\tAgo Bahati\t5\t6\tM\tvillage\nused\tAlpha\n");
            for (i = 0; i < 300; ++i) {
                const char *got = born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8);
                seen_dad += strcmp(got, "Kid Bahati") == 0;
                bad += strcmp(got, "Kid Alpha") != 0 && strcmp(got, "Kid Bahati") != 0
                       && strcmp(got, "Kid Wanjiko") != 0;
            }
            check(bad == 0 && seen_dad > 40 && seen_dad < 160,
                  "his own rule under the village's From the father: a draw of three, not always his");
            record("father", "villager\tAgo\t5\t6\tM\tvillage\n");
            for (i = 0; i < 200; ++i) {
                from_list += strncmp(born("Ago", 5, 6, "Aipi", 7, 8), "Kid Ln", 6) == 0;
            }
            check(from_list == 200, "no name ever used: the game's own list instead");
            {
                static char name[8];
                record("village", "used\tAlpha\n");
                strcpy(name, "Kid");             /* room 8: "Kid Alpha" needs 10 bytes; no list name fits */
                VvfpRuleLastName2(name, sizeof name, "Ago", 5, 6, "Aipi", 7, 8, 1);
                check(strcmp(name, "Kid") == 0, "nothing fits the field: the name is left as it is");
            }
            record("village", "");
            for (i = 0; i < 400; ++i) {
                char *name = (char *)table + 2 * 0x2F44 + 0x10;   /* the newborn is record 2 */
                memset(name, 0, 0x18);
                memcpy(name, "Kid Akikai", 10);
                VvfpRuleLastName3(name, 0x18, "Ago", 5, 6, "Aipi", 7, 8, 1, table, 0x2F44, 5, 4, 0x10, 0x18);
                okelani += strcmp(name, "Kid Okelani") == 0;
                powaka += strcmp(name, "Kid Powaka") == 0;
                bad += strcmp(name, "Kid Okelani") != 0 && strcmp(name, "Kid Powaka") != 0;
            }
            memcpy(table + 2 * 0x2F44 + 0x10, "Kid Akikai\0\0\0\0", 14);
            check(bad == 0 && okelani > 120 && powaka > 120,
                  "VvfpRuleLastName3: the table's villagers' names (a numeral passed over), never a record not "
                  "in use, a look-alike, or the newborn's own family name");
            /* The births above added the table's names to the record (section 14): a fresh record. */
            record("village", "");
            {
                static char name[24];
                strcpy(name, "Kid Akikai");
                VvfpRuleLastName2(name, sizeof name, "Ago", 5, 6, "Aipi", 7, 8, 1);
                check(strncmp(name, "Kid Ln", 6) == 0, "VvfpRuleLastName2 (no table): the record's and the parents' only");
            }
            record("father", "villager\tAgo Bahati\t5\t6\tM\tvillagex\nvillager\tAgo Bahati\t5\t6\tM\tvillag\n");
            check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 7, 8), "Kid Bahati") == 0,
                  "a misspelt rule code is no rule: the village's");
            DeleteFileA(g_path);
        }
        g_game = 3;
    }

    printf("14. A name seen at a birth stays ever used (Codex, PR #661), in every game\n");
    {
        static unsigned char table[3 * 0x2F44];
        int g, i;
        for (g = 1; g <= 5; ++g) {
            char want[512], got[2048], head[128], tmp[MAX_PATH * 2 + 16];
            char *name = (char *)table + 2 * 0x2F44 + 0x10;   /* the newborn is record 2 */
            FILE *fp;
            size_t n;
            int zephyr = 0, other = 0;
            g_game = g;
            _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers %d Last Names - Save 1.dat", folder, g);
            printf("  game %d\n", g);
            _snprintf(head, sizeof head, "VVFP LAST NAMES v1 game=%d\nrule\tvillage\nwhole\tBig Bob\n", g);
            fp = fopen(g_path, "wb");
            fputs(head, fp);                     /* no "used" lines yet */
            fclose(fp);
            memset(table, 0, sizeof table);
            table[4] = 1;                         /* record 0: an arrival since the last Repair */
            memcpy(table + 0x10, "Newcomer Zephyr", 15);
            table[0x2F44 + 4] = 1;                /* record 1: a Latin-1 surname */
            memcpy(table + 0x2F44 + 0x10, "Ana \xC9lan", 8);
            table[2 * 0x2F44 + 4] = 1;
            memcpy(name, "Kid Akikai", 10);
            VvfpRuleLastName3(name, 0x18, "Ago", 5, 6, "Aipi", 7, 8, 1, table, 0x2F44, 3, 4, 0x10, 0x18);
            fp = fopen(g_path, "rb");
            n = fread(got, 1, sizeof got - 1, fp);
            fclose(fp);
            got[n] = '\0';
            _snprintf(want, sizeof want, "%sused\tZephyr\nused\t\xC3\x89lan\n", head);
            check(strcmp(got, want) == 0,
                  "birth 1: the record gains the names it saw (UTF-8), every other line byte for byte");
            _snprintf(tmp, sizeof tmp, "%s.used-tmp", g_path);
            check(GetFileAttributesA(tmp) == INVALID_FILE_ATTRIBUTES, "no temporary file left");
            table[4] = 0;                         /* the last Zephyr and the last Elan are gone */
            table[0x2F44 + 4] = 0;
            for (i = 0; i < 300; ++i) {
                memset(name, 0, 0x18);
                memcpy(name, "Kid Akikai", 10);
                VvfpRuleLastName3(name, 0x18, "Ago", 5, 6, "Aipi", 7, 8, 1, table, 0x2F44, 3, 4, 0x10, 0x18);
                zephyr += strcmp(name, "Kid Zephyr") == 0;
                other += strcmp(name, "Kid Zephyr") != 0 && strcmp(name, "Kid \xC9lan") != 0;
            }
            check(other == 0 && zephyr > 100 && zephyr < 200,
                  "birth 2 on: Zephyr is still drawn with its bearer gone");
            fp = fopen(g_path, "rb");
            n = fread(got, 1, sizeof got - 1, fp);
            fclose(fp);
            got[n] = '\0';
            check(strcmp(got, want) == 0, "nothing new seen: the record is not written again");
            /* A slot that cannot be told (slot 0, no save holds the parents): nothing written. */
            fp = fopen(g_path, "wb");
            fputs(head, fp);
            fclose(fp);
            table[4] = 1;
            memset(name, 0, 0x18);
            memcpy(name, "Kid Akikai", 10);
            VvfpRuleLastName3(name, 0x18, "Ago", 5, 6, "Aipi", 7, 8, 0, table, 0x2F44, 3, 4, 0x10, 0x18);
            fp = fopen(g_path, "rb");
            n = fread(got, 1, sizeof got - 1, fp);
            fclose(fp);
            got[n] = '\0';
            check(strcmp(got, head) == 0, "slot not known: the record is left alone");
            /* A record near the size cap is never grown past it. */
            {
                static char big[RULE_FILE_MAX + 16];
                size_t size = strlen(head);
                memcpy(big, head, size);
                while (size < RULE_FILE_MAX - 8) {
                    memcpy(big + size, "whole\tX\n", 8);
                    size += 8;
                }
                fp = fopen(g_path, "wb");
                fwrite(big, 1, size, fp);
                fclose(fp);
                memset(name, 0, 0x18);
                memcpy(name, "Kid Akikai", 10);
                VvfpRuleLastName3(name, 0x18, "Ago", 5, 6, "Aipi", 7, 8, 1, table, 0x2F44, 3, 4, 0x10, 0x18);
                fp = fopen(g_path, "rb");
                fseek(fp, 0, SEEK_END);
                check((size_t)ftell(fp) == size, "a record near the size cap is not grown");
                fclose(fp);
            }
            DeleteFileA(g_path);
        }
        g_game = 3;
    }

    printf("15. A sex change keeps the villager's own rule (VvfpVillagerSexChanged, the Sex Changes log)\n");
    {
        static unsigned char rec[0x1F8C], was[0x1F8C];
        static const char before[] = "VVFP LAST NAMES v1 game=3\nrule\tfather\n"
                                     "villager\tAgo Bahati\t5\t6\tM\tmother\n"
                                     "villager\tAgo Bahati\t1\t1\tM\trandom\n"
                                     "villager\tAipi Wanjiko\t7\t8\tF\tfather\n";
        static const char after[] = "VVFP LAST NAMES v1 game=3\nrule\tfather\n"
                                    "villager\tAgo Bahati\t5\t6\tF\tmother\n"
                                    "villager\tAgo Bahati\t1\t1\tM\trandom\n"
                                    "villager\tAipi Wanjiko\t7\t8\tF\tfather\n";
        char got[1024], log_folder[MAX_PATH * 2], log_path[MAX_PATH * 2];
        const vv_sex_layout *l = &VV_SEX_LAYOUT[3];
        int six = 6, five = 5, female = 1;
        FILE *fp;
        size_t n;
        g_game = 3;
        _snprintf(g_path, sizeof g_path, "%s\\Virtual Villagers 3 Last Names - Save 1.dat", folder);
        _snprintf(log_folder, sizeof log_folder, "%s\\LDW\\%s\\Virtual Villagers Fun Patcher Data\\Sex Changes",
                  g_docs, base);
        SHCreateDirectoryExA(NULL, log_folder, NULL);
        _snprintf(log_path, sizeof log_path, "%s\\Sex Changes - Save 1.txt", log_folder);
        DeleteFileA(log_path);
        fp = fopen(g_path, "wb");
        fputs(before, fp);
        fclose(fp);
        /* Ago Bahati, head 5 body 6, male (0) -> female (1). */
        memset(rec, 0, sizeof rec);
        memcpy(rec + l->name, "Ago Bahati", 10);
        memcpy(rec + l->head, &five, 4);
        memcpy(rec + l->body, &six, 4);
        memcpy(was, rec, sizeof rec);
        memcpy(rec + l->sex, &female, 4);
        check(VvfpVillagerSexChanged(3, 1, rec, was) == 1, "the change is carried");
        fp = fopen(g_path, "rb");
        n = fread(got, 1, sizeof got - 1, fp);
        fclose(fp);
        got[n] = '\0';
        check(strcmp(got, after) == 0, "only that line's sex is rewritten, every other byte kept");
        check(VvfpVillagerSexChanged(3, 1, rec, was) == 0, "done again: nothing more");
        check(VvfpVillagerSexChanged(4, 1, rec, was) == 0, "another game's: nothing");
        /* A child conceived before the change: Ago Bahati is still in the father's place. */
        check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 70, 80), "Kid Bahati") == 0,
              "without the log, a father's line of the other sex is never his: the village's rule");
        fp = fopen(log_path, "wb");
        fputs("M\tF\tAgo Bahati\r\n", fp);
        fclose(fp);
        check(strcmp(born("Ago Bahati", 5, 6, "Aipi Wanjiko", 70, 80), "Kid Wanjiko") == 0,
              "with the log naming them, the recorded father's own rule (mother) still applies");
        check(strcmp(born("Ago Bahatix", 5, 6, "Aipi Wanjiko", 70, 80), "Kid Bahatix") == 0,
              "a name the log does not name: the village's rule");
        DeleteFileA(log_path);
        DeleteFileA(g_path);
    }

    printf("16. A villager who arrives (the owner, 2026-11-19): a random last name of the list, or theirs kept\n");
    {
        int g;
        for (g = 1; g <= GAMES; ++g) {
            char name[32];
            int j, listed = 0;
            g_game = g;
            strcpy(name, "Ago");
            give_arrival_last_name(name, SITES[g].room);
            for (j = 0; j < FAMILIES; ++j) {
                listed |= strncmp(name, "Ago ", 4) == 0 && strcmp(name + 4, g_last[j]) == 0;
            }
            check(listed, "a one-word name gets a last name of the list");
            strcpy(name, "Ago Akikai");
            give_arrival_last_name(name, SITES[g].room);
            check(strcmp(name, "Ago Akikai") == 0, "a name that has a last name keeps it");
            strcpy(name, "Abcdefghijklmnopqrstuv");     /* 22 letters: no " Lnxx" fits in 24 or 28 */
            if (SITES[g].room > 24) {
                strcat(name, "wxy");
            }
            give_arrival_last_name(name, SITES[g].room);
            check(strchr(name, ' ') == NULL, "a last name that would not fit is not given");
        }
    }

    printf("17. The choose-your-founders screen (live, 2026-11-20): a long name in lines that fit, never cut\n");
    {
        void *font = (void *)0x5678;
        check(drawn_founder("Ko Wanjiko", font) == 1 && strcmp(g_draws[0].text, "Ko Wanjiko") == 0
              && g_draws[0].x == 398 && g_draws[0].y == 0x91 && g_draws[0].colour == 0xFF112233u
              && g_draws[0].font == font, "a name that fits (100 px): one stock line, same place, colour and font");
        check(drawn_founder("Abcdefghijklmn", font) == 1 && g_draws[0].y == 0x91,
              "exactly at the room (140 px): one stock line");
        check(drawn_founder("Pangai Temitope", font) == 2 && strcmp(g_draws[0].text, "Pangai") == 0
              && strcmp(g_draws[1].text, "Temitope") == 0 && g_draws[0].x == 398 && g_draws[1].x == 398
              && g_draws[0].y == 0x91 - 8 && g_draws[1].y == 0x91 + 8 && g_draws[1].colour == 0xFF112233u
              && g_draws[1].font == font, "150 px: two centred lines, 16 apart, about the stock line");
        check(drawn_founder("Ana Bo Kalamanaka", font) == 2 && strcmp(g_draws[0].text, "Ana Bo") == 0
              && strcmp(g_draws[1].text, "Kalamanaka") == 0, "words kept together while they fit");
        check(drawn_founder("Supercalifragilistic", font) == 1
              && strcmp(g_draws[0].text, "Supercalifragilistic") == 0, "one word wider than the room: whole");
        check(drawn_founder("A B C D E F G H I J K L M N O P Q R S T U V W X Y Z Abcdefghijklmnop", font) == 4
              && strstr(g_draws[3].text, "Abcdefghijklmnop") != NULL, "at most four lines, the rest on the last");
        check(drawn_founder("Pangai Temitope", NULL) == 1 && strcmp(g_draws[0].text, "Pangai Temitope") == 0
              && g_draws[0].font == NULL, "no font of its own: the stock line");
    }

    printf("18. The Mausoleum (the owner, 2026-12-08): the last name on its own line under the first name\n");
    {
        /* Lines 16 apart less the 3 empty top rows: 13; two lines at y - 6 and y + 7, three at y - 13, y, y + 13. */
        const int y = 0x6C + 10;
        check(drawn_memorial("Kalani") == 1 && strcmp(g_draws[0].text, "Kalani") == 0 && g_draws[0].x == 185
              && g_draws[0].y == y && g_draws[0].colour == 0xFFF5E762u && g_draws[0].font == NULL,
              "one word (no last name): the stock line, same place, colour and font argument");
        check(drawn_memorial("Kalani II") == 1 && strcmp(g_draws[0].text, "Kalani II") == 0 && g_draws[0].y == y,
              "a first name and a numeral only (Number Duplicate Names): the stock line");
        check(drawn_memorial("Soda Akikai") == 2 && strcmp(g_draws[0].text, "Soda") == 0
              && strcmp(g_draws[1].text, "Akikai") == 0 && g_draws[0].x == 185 && g_draws[1].x == 185
              && g_draws[0].y == y - 6 && g_draws[1].y == y + 7 && g_draws[1].colour == 0xFFF5E762u
              && g_draws[0].font == NULL && g_draws[1].font == NULL,
              "first and last name: two centred lines, 13 apart, about the stock line, measured in the "
              "renderer's font, the font argument kept");
        check(drawn_memorial("Soda Akikai II") == 2 && strcmp(g_draws[0].text, "Soda") == 0
              && strcmp(g_draws[1].text, "Akikai II") == 0, "the numeral stays with the last name");
        check(drawn_memorial("Mae Kala-Wiki") == 2 && strcmp(g_draws[0].text, "Mae") == 0
              && strcmp(g_draws[1].text, "Kala-Wiki") == 0, "a hyphenated last name stays together on line 2");
        check(drawn_memorial("Ana Bo Kala") == 2 && strcmp(g_draws[0].text, "Ana") == 0
              && strcmp(g_draws[1].text, "Bo Kala") == 0, "a last name of more words stays together on line 2");
        check(drawn_memorial("Bo Abcdefghijklmn") == 2 && strcmp(g_draws[1].text, "Abcdefghijklmn") == 0,
              "line 2 exactly at the room (140 px): one line");
        check(drawn_memorial("Bo Abcdefghij Klmnopq") == 3 && strcmp(g_draws[0].text, "Bo") == 0
              && strcmp(g_draws[1].text, "Abcdefghij") == 0 && strcmp(g_draws[2].text, "Klmnopq") == 0
              && g_draws[0].y == y - 13 && g_draws[1].y == y && g_draws[2].y == y + 13,
              "a typed last name wider than the grave: broken at its space, three lines about the stock line");
        check(drawn_memorial("Supercalifragilisti Wikimak") == 2
              && strcmp(g_draws[0].text, "Supercalifragilisti") == 0 && strcmp(g_draws[1].text, "Wikimak") == 0,
              "a first name wider than the grave: whole on line 1, never cut");
        check(drawn_memorial("Al Abcdefghijklmnopqrstu") == 2
              && strcmp(g_draws[1].text, "Abcdefghijklmnopqrstu") == 0,
              "a one-word last name wider than the grave: whole on line 2, never cut");
        check(drawn_memorial("Al Bo Cy Di Ed Fa Gi Ho Abcdefghijklmnop") == 3
              && strcmp(g_draws[1].text, "Bo Cy Di Ed Fa") == 0
              && strcmp(g_draws[2].text, "Gi Ho Abcdefghijklmnop") == 0, "at most three lines, the rest on the last");
        check(drawn_memorial("Soda ") == 1 && strcmp(g_draws[0].text, "Soda ") == 0
              && drawn_memorial(" Soda") == 1 && drawn_memorial("") == 1,
              "trailing or leading spaces, or an empty name: the stock line");
        g_memorial_ctx_font = NULL;
        check(drawn_memorial("Soda Akikai") == 1 && strcmp(g_draws[0].text, "Soda Akikai") == 0,
              "no font to measure with: the stock line");
        g_memorial_ctx_font = (void *)0x5678;
    }

    printf("== %d check(s), %d failure(s) ==\n", checks, failures);
    return failures ? 1 : 0;
}
