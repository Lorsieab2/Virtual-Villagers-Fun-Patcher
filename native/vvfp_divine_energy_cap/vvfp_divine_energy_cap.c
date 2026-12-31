/* VVFP Divine Energy Cap -- "Max Divine Energy Continues to Increase", New Believers.

   The owner (2026-11-25): "removes the hardcoded 1000 max energy to allow it to increase with population and
   collectibles".

   THE STOCK GAME.  Every update of the village (0x4425A3) runs the cap routine 0x425020 on the village manager:
     cap = 5 x (0x4713F0: the living believers + the babies they carry + 2)
         + 50 once the Tribute Statue is at stage 1 or more (0x4271C0), + 50 more at stage 2
         + 100 once The Tribute Statue (puzzle 14, 0x43AE80) is solved
         + 50 at Spirituality (tech 5, 0x423600) 2 or more, + 50 more at 3
         + the first collectible set (ids 0x68.., 0x413F50): 3 for each piece owned, a flat 90 once all 24 are owned;
   then "at most 1,000" (0x4250B4: cmp esi, 1000 / jle / mov esi, 1000), at least 0, stored at +0x17D60; then, when
   the runtime byte +0x17E11 is set, the cap is forced to exactly 1,000 (0x4250D8); then the current Divine Energy
   (+0x17D64) is kept at most the cap through the adder 0x424F80(0).
   The byte +0x17E11 is never set by the game: its only write is the clear in the village reset 0x4246A0 (0x424807,
   run by every new village and every load, 0x4251D3 / 0x4253A5), it lies past the part of the manager a save keeps
   (+8 .. +0x17D80, 0x4245F2 / 0x4256FA) and no code stores a non-zero value there -- a left-over "full energy"
   switch with nothing to turn it on.  The patch keeps it meaning "at least 1,000" instead of "exactly 1,000", so it
   can never take the patch's cap back down.
   The HUD's Divine Energy bar 0x450380 (called only from 0x44321E with x 0x269, y 0xC, the cap, the current Divine
   Energy and the chosen power's cost) clamps the cap to 10..1,000 and draws a frame cap x 372 / 1,000 pixels wide,
   filled current / cap of the frame and the chosen power's cost / cap of it -- but it divides by the CLAMPED cap,
   so above a 1,000 cap the fill would run past the frame.

   WHAT THIS COMPANION DOES (all three sites, or none):
     * 0x4250BA: the "at most 1,000" jle becomes an unconditional jmp: the cap is the formula, uncapped (at least 0
       still); 150 believers with every bonus give 1,150, 256 (256 Villagers) give 1,680;
     * 0x4250D8: the +0x17E11 path stores max(the formula, 1,000) instead of 1,000;
     * 0x44321E: the bar's call goes through the companion: when the cap is above 1,000 the bar is given a cap of
       1,000, the current Divine Energy x 1,000 / cap and the chosen power's cost x 1,000 / cap (at least 1 for a
       chosen power), so a full village fills the whole 372-pixel frame and every part stays in proportion.  A cap
       of 1,000 or less passes unchanged.
   The HUD's numbers (0x442398 / 0x4423CA, "%i"), the powers' unlock tests (cap >= 10..800, 0x440E71, 0x441107,
   0x44147E, 0x441569), the power buttons (0x422E60), Blessings Day's fill to the cap (0x414B58), the adder and
   subtractor (0x424F80 / 0x424FD0) and the low-energy event (0x44E64A) read the whole int32 and need no change.

   "Adjustable Max Divine Energy" (the owner, 2026-12-12: "make a patch for adjustable max divine energy with
   slider"; Owner's Defaults 9,999) ships this same companion with the file EC_CHOICE_FILE beside it, key=value
   lines the patcher writes (src/vv_fun_patcher.py max_divine_energy_text):
       max_energy=M     the slider, 1,000 (the normal game's final cap) .. 9,999;
       keep_growing=C   1 when "Max Divine Energy Continues to Increase" is in the same build, else 0.
   The whole stock cap curve is stretched by M / 1,000: every update the cap the routine has stored (after the
   +0x17E11 path) becomes cap x M / 1,000, rounded half up, at most EC_CEILING (9,999: four digits), so each step
   above -- the believers' 5 each, the statue, the puzzle, Spirituality and the first set -- counts M / 1,000 times
   its normal amount and the final 1,000 becomes exactly M.  The scaled cap is what the game stores and every reader
   reads: the adder's clamp, Blessings Day's fill, the HUD's numbers, the power buttons and the tech screen's
   unlocks (a power is usable once the Divine Energy reaches its cost, so the screen's lit icons stay true).
   Two readers would change their look rather than their rule, so they get the cap the normal game would have
   (EC_UNSCALE: the largest stock cap whose stretched cap is at most this one): the bar (its frame grows with the
   cap up to 1,000, then the fit above), and the tech screen's sparkles (0x440ED6: a chance of cap / 50 + 10
   percent a frame; 0x440F20: rand(cap / 80) + 3 for the effect), which would otherwise fire every frame.
     * no file:                   the three sites above (the row "Max Divine Energy Continues to Increase" alone) and
                                  EC_SCALE_SITE (four);
     * M = 1,000, C = 1:          the same four sites;
     * M = 1,000, C = 0:          nothing (the normal game);
     * M > 1,000, C = 0:          EC_SCALE_SITE, the bar and the two sparkle readers (four sites);
     * M > 1,000, C = 1:          those four and the clamp and +0x17E11 sites (six).
   A missing or unreadable number is the normal game's 1,000; "keep_growing" missing is 0.

   UNTIL THE STATUE IS FINISHED THE CAP IS THE NORMAL GAME'S (the owner, 2026-12-30: "why is my divine energy max at
   400 in vv5? No matter what patch enabled, it should follow the vanilla scaling (until the statue is fully
   complete)"; a new village's 40 had become 400).  At EC_SCALE_SITE, every update: while The Tribute Statue (puzzle
   14: all three stages) is not solved, by the game's own test 0x43AE80 as the cap routine makes it, the cap stored is
   the formula held at 1,000, whatever the rows; once it is solved, the stretch and the growth above.

   HOW.  The sites are written at run time, after their stock bytes are checked (native/shared/install_sites.h); no
   executable byte is patched.  The cap and current Divine Energy are whole int32s in the saved part of the manager
   (save offsets 0x17D70 / 0x17D74), so a save written with a cap above 1,000 loads in any game: without the patch the
   next update clamps the cap to 1,000 and the Divine Energy to it.  Started by VVFP More Companions.dll (the third
   word, native/shared/startup_companions_3.h).  It reads its one file at start; no text, no debug output. */
#include <windows.h>
#include "../shared/install_sites.h"
#include "../shared/patcher_files.h"

#define EC_GAME 5

#define EC_CLAMP_SITE 0x4250B4u         /* cmp esi, 1000 / jle +7 / mov esi, 1000 */
#define EC_FORCED_SITE 0x4250D8u        /* mov dword ptr [edi + 0x17D60], 1000 (the +0x17E11 path) */
#define EC_FORCED_BACK 0x4250E2u        /* the clamp of the current Divine Energy to the cap */
#define EC_SCALE_SITE 0x4250E2u         /* mov edx, [edi + 0x17D64]: both store paths have stored the cap */
#define EC_SCALE_BACK 0x4250E8u         /* cmp edx, [edi + 0x17D60] */
#define EC_SPARKLE_CHANCE_SITE 0x440ED6u    /* mov ecx, [eax + 0x17D60]: cap / 50 + 10 percent */
#define EC_SPARKLE_LENGTH_SITE 0x440F20u    /* mov ecx, [eax + 0x17D60]: rand(cap / 80) + 3 */
#define EC_BAR_SITE 0x44321Eu           /* call 0x450380, the Divine Energy bar */
#define EC_BAR 0x450380u
#define EC_STOCK_CAP 1000
#define EC_SOLVED 0x43AE80u              /* thiscall(the puzzles; the puzzle) ret 4: solved, in al */
#define EC_PUZZLES 0x51E008u
#define EC_STATUE_PUZZLE 14             /* The Tribute Statue, as the cap routine asks at 0x425057 */
#define EC_CEILING 9999                 /* the slider's top, and every stretched cap's: four digits */
#define EC_CAP 0x17D60
#define EC_ENERGY 0x17D64
#define EC_CHOICE_FILE "VVFP Max Divine Energy.txt"

static const unsigned char CLAMP_STOCK[13] = {
    0x81, 0xFE, 0xE8, 0x03, 0x00, 0x00, /* cmp esi, 1000 */
    0x7E, 0x07,                         /* jle 0x4250C3 */
    0xBE, 0xE8, 0x03, 0x00, 0x00        /* mov esi, 1000 */
};
static const unsigned char CLAMP_PATCHED[13] = {
    0x81, 0xFE, 0xE8, 0x03, 0x00, 0x00, /* cmp esi, 1000 */
    0xEB, 0x07,                         /* jmp 0x4250C3: never clamped to 1,000 (at least 0 still) */
    0xBE, 0xE8, 0x03, 0x00, 0x00        /* (no longer reached) */
};
static const unsigned char FORCED_STOCK[10] = {
    0xC7, 0x87, 0x60, 0x7D, 0x01, 0x00, 0xE8, 0x03, 0x00, 0x00   /* mov dword ptr [edi + 0x17D60], 1000 */
};
static const unsigned char SCALE_STOCK[6] = {
    0x8B, 0x97, 0x64, 0x7D, 0x01, 0x00  /* mov edx, dword ptr [edi + 0x17D64] */
};
static const unsigned char SPARKLE_STOCK[6] = {
    0x8B, 0x88, 0x60, 0x7D, 0x01, 0x00  /* mov ecx, dword ptr [eax + 0x17D60] */
};
static const unsigned char BAR_STOCK[5] = {
    0xE8, 0x5D, 0xD1, 0x00, 0x00        /* call 0x450380 */
};

static int g_installed;
static int g_max = EC_STOCK_CAP;        /* the slider: 1,000 (none) unless the scale sites are in */
static int g_stretch = EC_STOCK_CAP;    /* the stretch of the cap now stored: g_max once the statue is finished */

typedef unsigned char (__fastcall *ec_solved_fn)(void *puzzles, void *unused_edx, int puzzle);

/* 1 once the Tribute Statue is finished. */
static int ec_statue_finished(void) {
    return ((ec_solved_fn)EC_SOLVED)((void *)EC_PUZZLES, NULL, EC_STATUE_PUZZLE) != 0;
}

/* The cap the game stores, stretched by g_stretch / 1,000 (rounded half up), at most EC_CEILING; 0 or less unchanged. */
static int ec_stretch(int cap) {
    __int64 scaled;
    if (cap <= 0 || g_stretch <= EC_STOCK_CAP) {
        return cap;
    }
    scaled = ((__int64)cap * g_stretch + EC_STOCK_CAP / 2) / EC_STOCK_CAP;
    return scaled > EC_CEILING ? EC_CEILING : (int)scaled;
}

/* The largest stock cap whose unclamped stretch is at most `cap` (exact for every cap ec_stretch gives below the
   ceiling, since a stretch of 1x or more never skips a whole number; the ceiling itself is 9,999 x 1,000 / M). */
static int ec_unstretch(int cap) {
    if (cap <= 0 || g_stretch <= EC_STOCK_CAP) {
        return cap;
    }
    return (int)(((__int64)cap * EC_STOCK_CAP + EC_STOCK_CAP / 2 - 1) / g_stretch);
}

/* The bar's five arguments, in place: x, y, cap, current, cost. */
static void ec_fit(int *args) {
    int cap = args[2];
    int current = args[3];
    int cost = args[4];
    if (cap <= EC_STOCK_CAP) {
        return;                         /* the stock bar, unchanged */
    }
    if (current > cap) {
        current = cap;
    }
    if (current < 0) {
        current = 0;
    }
    args[3] = (int)(((__int64)current * EC_STOCK_CAP) / cap);
    if (cost > 0) {
        int scaled = (int)(((__int64)(cost > cap ? cap : cost) * EC_STOCK_CAP) / cap);
        args[4] = scaled < 1 ? 1 : scaled;
    }
    args[2] = EC_STOCK_CAP;
}

/* A stretched cap back to the normal game's (the frame's width), the current Divine Energy and the cost in the
   same proportion of it; then the fit above for a cap past 1,000. */
static void ec_unstretch_bar(int *args) {
    int cap = args[2];
    int stock = ec_unstretch(cap);
    int current = args[3];
    int cost = args[4];
    if (cap <= 0 || stock == cap) {
        return;
    }
    if (current > cap) {
        current = cap;
    }
    if (current < 0) {
        current = 0;
    }
    args[3] = (int)(((__int64)current * stock) / cap);
    if (cost > 0) {
        int scaled = (int)(((__int64)(cost > cap ? cap : cost) * stock) / cap);
        args[4] = scaled < 1 ? 1 : scaled;
    }
    args[2] = stock;
}

static void __stdcall ec_bar_args(int *args) {
    __try {
        ec_unstretch_bar(args);
        ec_fit(args);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

static void __stdcall ec_stretch_cap(unsigned char *manager) {
    __try {
        int *cap = (int *)(manager + EC_CAP);
        if (ec_statue_finished()) {
            g_stretch = g_max;
            *cap = ec_stretch(*cap);
        } else {
            g_stretch = EC_STOCK_CAP;
            if (*cap > EC_STOCK_CAP) {
                *cap = EC_STOCK_CAP;    /* the normal game's "at most 1,000", which the growing row's site skips */
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

static int __stdcall ec_sparkle_cap(int cap) {
    return ec_unstretch(cap);
}

/* In place of the bar's call: [esp] the return to 0x443223, [esp + 4] the five arguments; ecx the bar. */
__declspec(naked) static void ec_bar_stub(void) {
    __asm {
        pushfd
        pushad
        lea eax, [esp + 28h]            /* 0x24 saved + the return address */
        push eax
        call ec_bar_args
        popad
        popfd
        push EC_BAR
        ret
    }
}

/* In place of the +0x17E11 path's store: esi the cap as computed, edi the manager. */
__declspec(naked) static void ec_forced_stub(void) {
    __asm {
        cmp esi, EC_STOCK_CAP
        jge done
        mov dword ptr [edi + EC_CAP], EC_STOCK_CAP
    done:
        push EC_FORCED_BACK
        ret
    }
}

/* At 0x4250E2 (jumped to): the cap is stored (by either path); edi the manager.  Stretch it (or, before the statue is
   finished, hold it at 1,000), then the displaced load and on to the clamp of the current Divine Energy, which then
   keeps it at most that cap. */
__declspec(naked) static void ec_scale_stub(void) {
    __asm {
        pushad
        push edi
        call ec_stretch_cap
        popad
        mov edx, dword ptr [edi + EC_ENERGY]
        push EC_SCALE_BACK
        ret
    }
}

/* At 0x440ED6 / 0x440F20 (called, a nop after): the displaced load of the cap, given back as the normal game's.
   eax and edx are written by the next two instructions; the flags are not read before. */
__declspec(naked) static void ec_sparkle_stub(void) {
    __asm {
        mov ecx, dword ptr [eax + EC_CAP]
        push ecx
        call ec_sparkle_cap
        mov ecx, eax
        ret
    }
}

/* The value of `key` in the text (its first `length` bytes): "key=value" lines, spaces ignored around either, a
   decimal number; `fallback` when the key or its number is missing. */
static int ec_option(const char *text, DWORD length, const char *key, int fallback) {
    DWORD i = 0;
    int key_length = lstrlenA(key);
    while (i < length) {
        DWORD start = i, k, p;
        int digits = 0, value = 0;
        while (i < length && text[i] != '\n') {
            ++i;
        }
        p = start;
        while (p < i && (text[p] == ' ' || text[p] == '\t')) {
            ++p;
        }
        for (k = 0; k < (DWORD)key_length && p + k < i && text[p + k] == key[k]; ++k) {
        }
        ++i;
        if (k != (DWORD)key_length) {
            continue;
        }
        p += k;
        while (p < length && (text[p] == ' ' || text[p] == '\t')) {
            ++p;
        }
        if (p >= length || text[p] != '=') {
            continue;
        }
        ++p;
        while (p < length && (text[p] == ' ' || text[p] == '\t')) {
            ++p;
        }
        for (; p < length && text[p] >= '0' && text[p] <= '9'; ++p) {
            if (value < 100000) {
                value = value * 10 + (text[p] - '0');
            }
            ++digits;
        }
        return digits ? value : fallback;
    }
    return fallback;
}

/* The choice file: 1 with *max and *keep_growing set, 0 when there is none (the older row alone). */
static int ec_read_choice(int *max, int *keep_growing) {
    wchar_t path[VVFP_PATCHER_FILES_PATH_CAP];
    char text[256];
    DWORD got = 0;
    HANDLE file;
    int value;
    if (vvfp_patcher_file_path_w(path, VVFP_PATCHER_FILES_PATH_CAP, EC_CHOICE_FILE) == 0) {
        return 0;
    }
    file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!ReadFile(file, text, (DWORD)(sizeof text - 1), &got, NULL)) {
        got = 0;
    }
    CloseHandle(file);
    text[got] = '\0';
    value = ec_option(text, got, "max_energy", EC_STOCK_CAP);
    *max = value < EC_STOCK_CAP ? EC_STOCK_CAP : (value > EC_CEILING ? EC_CEILING : value);
    *keep_growing = ec_option(text, got, "keep_growing", 0) != 0;
    return 1;
}

/* 1 when the sites are installed (for the tests' emulation), else 0. */
int __stdcall VvfpDivineEnergyCapInstalled(void) {
    return g_installed;
}

/* The slider's maximum in force (1,000..9,999) when the stretch is installed, else 0 (for the tests). */
int __stdcall VvfpDivineEnergyCapMax(void) {
    return g_installed && g_max > EC_STOCK_CAP ? g_max : 0;
}

/* Called once by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write sites[6];
    int count = 0, max = EC_STOCK_CAP, keep_growing = 1;
    (void)shipped;
    if (g_installed || game != EC_GAME) {
        return;
    }
    ec_read_choice(&max, &keep_growing);    /* no file: the older row alone, 1,000 and growing */
    if (keep_growing) {
        vvfp_site_bytes(&sites[count++], EC_CLAMP_SITE, (int)sizeof CLAMP_STOCK, CLAMP_STOCK, CLAMP_PATCHED);
        vvfp_site_branch(&sites[count++], EC_FORCED_SITE, (int)sizeof FORCED_STOCK, FORCED_STOCK, 0xE9,
                         (const void *)ec_forced_stub);
    }
    if (keep_growing || max > EC_STOCK_CAP) {
        vvfp_site_branch(&sites[count++], EC_SCALE_SITE, (int)sizeof SCALE_STOCK, SCALE_STOCK, 0xE9,
                         (const void *)ec_scale_stub);
    }
    if (max > EC_STOCK_CAP) {
        vvfp_site_branch(&sites[count++], EC_SPARKLE_CHANCE_SITE, (int)sizeof SPARKLE_STOCK, SPARKLE_STOCK, 0xE8,
                         (const void *)ec_sparkle_stub);
        vvfp_site_branch(&sites[count++], EC_SPARKLE_LENGTH_SITE, (int)sizeof SPARKLE_STOCK, SPARKLE_STOCK, 0xE8,
                         (const void *)ec_sparkle_stub);
    }
    if (count == 0) {
        return;                         /* the normal game's 1,000: nothing to change */
    }
    vvfp_site_branch(&sites[count++], EC_BAR_SITE, (int)sizeof BAR_STOCK, BAR_STOCK, 0xE8, (const void *)ec_bar_stub);
    g_max = max;                        /* set before the sites go in, so no stub ever sees it change */
    if (vvfp_install_sites(sites, count)) {
        g_installed = 1;
    } else {
        g_max = EC_STOCK_CAP;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
