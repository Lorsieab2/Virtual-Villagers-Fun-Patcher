/* VVFP Statue Polishing -- "Polish the Tribute Statue", New Believers.

   The owner (2026-12-07): "once the tribute statue is finished people with building skill can polish the statue for
   practice".

   THE STOCK GAME (every address read from the stock executable with capstone).
     A believer's next action comes from the picker 0x46F070: the skill chooser 0x46A3C0 picks a skill and the job
     dispatcher 0x46C540(skill) starts that skill's work (esi the villager, its record [esi+0x1B88]; a child is sent to
     0x46E3F0 first, so only the ages that work reach it; the catch-up worker 0x46E8E0 calls it for adults too).  Its
     Building case (0x46C791) fills a list of options at [esp+0x58] (15 words, edi the count, ebx 0, ebp 1): the huts
     and projects 1, 2, 3, 4, 8, 11 (each rolled away for a villager who dislikes Wood, 0x1E, unless the game's
     rand(100) <= 15), 6, the statue 7 (while it can be worked on, 0x4322E0), "Examining the hut" 9 and 12; then
       0x46CADA  cmp edi, ebx / je 0x46CDF7      an empty list: nothing (VVFP Fix Huts' site)
       0x46CAE2  push edi / call 0x403660        the game's rand(count)
       0x46CAE8  mov eax, [esp+eax*4+0x5C] / add eax, -1 / add esp, 4
       0x46CAF2  cmp eax, 0xB / ja 0x46CDF7      option - 1 above 11: nothing
       0x46CAFB  jmp [eax*4+0x46CE2C]            the option's start, each ending at 0x46CB18 (set the behavior
                                                 0x465580 on the record, return 1)
     -- one option in n, uniformly.  "Polishing the statue" is behavior 0x9D (the script 0x455020): walks to the
     statue (area 0x36), poses (0x474BF0) and "Wiping" (0x4753C0), and the game's own Building practice step
     0x474780(4) -> the skill check 0x46B270, with its likes and dislikes.  In the stock game only a drop starts it
     (the statue handler 0x479560, 0x4796E2: the statue solved, 0x43AE80(14); job 0x1A); the dispatcher never offers it.

   WHAT THIS DOES (both sites, or none).
     * 0x46CAE2: before the game's rand(count), one more option, 13 "Polishing the statue", is put at the end of the
       list for a believer (faction byte +0x1CEC 0) of 280 or more (the believers' child line) once the statue is
       finished (0x43AE80(14) on 0x51E008, the game's own test), when there is room (fewer than 15).  A villager who
       dislikes Rocks (0x0F, the game's own preference test 0x464F90 on +0x1F68; the dislike the statue's own build
       option 7 asks about, 0x46CBDB) keeps it only on a draw of 16 in 100 -- the list's own rule for a disliked
       option (rand(100) <= 15).  Then the stock `push edi / call 0x403660`.  The game's rand is drawn exactly as
       often as before; the dislike draw is this companion's own xorshift.
     * 0x46CAF2: option 13 (eax 12) starts behavior 0x9D with its parameter byte 0 -- as the dispatcher's own options
       6 and 12 start theirs (0x46CBC2, 0x46CC80: lea edx, [esp+0x1D] / push edx / mov byte [esp+0x21], bl / push id /
       jmp 0x46CB18); every other value goes on exactly as stock.
     * 0x46CDF7 (pop edi / pop ebx / pop esi / xor al, al: the dispatcher's shared "nothing" end): for the Building case
       (the dispatcher's argument, [esp+0xA8], 4) -- whose only way there is a list with nothing in it, straight from
       0x46CADC or through VVFP Fix Huts' filter at 0x46CADA when it fixed no hut -- the same believer, age, finished
       statue and Rocks rule starts polishing as option 13 does (the owner, 2026-12-07 review: late game, when
       everything is built, is exactly when it is wanted).  Every other skill, and a villager the rule leaves out,
       ends as stock.  Fix Huts' choice comes first and is never changed: a hut it fixes is fixed.
     So polishing is one more choice among the Building options: it raises the chance, it never forces; only when
     there is nothing else to build does it take the place of doing nothing.  No job (+0x1C54) and no reservation is
     taken or touched; the script, its practice and its odds are the game's own (with Fix Vanilla Bugs, its +1 Divine
     Energy, work event 40, too).

   HEATHENS.  The believers' dispatcher is never theirs; with "Heathen Tribe Expansion and Evolution" on, "VVFP Heathen
   Life.dll" asks VvfpStatuePolishingInstalled and gives its Heathens a look-only polishing visit, "Practicing
   Building".

   SAFETY.  Three sites, spliced at run time after their stock bytes are checked (native/shared/install_sites.h); no
   executable byte is patched.  The decision runs under structured exception handling (a fault: the stock list).
   Started by VVFP More Companions.dll (the third word, native/shared/startup_companions_3.h).  Nothing is written to a
   save, a record or a file; no text is shown; no debug output. */
#include <windows.h>
#include "../shared/install_sites.h"

#define SP_GAME 5

#define SP_LIST_SITE 0x46CAE2u          /* push edi / call 0x403660 */
#define SP_LIST_BACK 0x46CAE8u
#define SP_PICK_SITE 0x46CAF2u          /* cmp eax, 0xB / ja 0x46CDF7 */
#define SP_PICK_ON 0x46CAFBu            /* jmp [eax*4+0x46CE2C] */
#define SP_NOTHING 0x46CDF7u            /* pop edi / pop ebx / pop esi / xor al, al */
#define SP_NOTHING_ON 0x46CDFCu         /* pop ebp / add esp, 0x94 / ret 4 */
#define SP_SKILL_ARG 0xA8               /* the dispatcher's skill at 0x46CDF7: 4 saved registers, 0x94 locals, return */
#define SP_BUILDING 4
#define SP_SET_BEHAVIOR 0x46CB18u      /* mov ecx, [esi+0x1B88] / call 0x465580 / return 1 */
#define SP_RAND 0x403660u

#define SP_RECORD 0x1B88u               /* the villager's record */
#define SP_FACTION 0x1CECu              /* 1: a Heathen */
#define SP_AGE 0x1B8Cu
#define SP_ADULT 280                    /* 14 years: the believers' child line */
#define SP_DISLIKES 0x1F68u
#define SP_PREFERS 0x464F90u            /* thiscall(list; item) -> al */
#define SP_ROCKS 0x0F
#define SP_KEEP_DISLIKED 15             /* kept when a draw of 0..99 is at most 15, as the list's own rule */
#define SP_PUZZLES 0x51E008u
#define SP_SOLVED 0x43AE80u             /* thiscall(puzzles; puzzle) -> al */
#define SP_STATUE 14
#define SP_LIST_CAP 15
#define SP_OPTION 13                    /* after the stock 1..12 */
#define SP_POLISHING 0x9D

static const unsigned char LIST_STOCK[6] = { 0x57, 0xE8, 0x78, 0x6B, 0xF9, 0xFF };
static const unsigned char PICK_STOCK[9] = { 0x83, 0xF8, 0x0B, 0x0F, 0x87, 0xFC, 0x02, 0x00, 0x00 };
static const unsigned char NOTHING_STOCK[5] = { 0x5F, 0x5B, 0x5E, 0x32, 0xC0 };

typedef char (__fastcall *sp_test_fn)(void *self, void *edx, int item);

static int g_installed;
static unsigned int g_seed = 0x2545F491u;
static unsigned int g_offered;          /* lists given the option this session (the tests read it) */
static unsigned int g_started;          /* polishings started this session (the tests read it) */
static unsigned int g_empty;            /* of those, started from an empty list (the tests read it) */
static int g_go;                        /* the empty-list decision, from sp_empty_stub's call to its test */

static unsigned int sp_next(void) {
    unsigned int x = g_seed;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    g_seed = x;
    return x;
}

/* 1 when this villager may polish now: an adult believer, the statue finished, and -- for one who dislikes Rocks --
   a draw of 16 in 100. */
static int sp_may_polish(const unsigned char *villager) {
    const unsigned char *record;
    if (villager == NULL) {
        return 0;
    }
    record = *(const unsigned char *const *)(villager + SP_RECORD);
    if (record == NULL || record[SP_FACTION] != 0 || *(const int *)(record + SP_AGE) < SP_ADULT) {
        return 0;
    }
    if (!((sp_test_fn)(UINT_PTR)SP_SOLVED)((void *)(UINT_PTR)SP_PUZZLES, NULL, SP_STATUE)) {
        return 0;
    }
    if (((sp_test_fn)(UINT_PTR)SP_PREFERS)((void *)(record + SP_DISLIKES), NULL, SP_ROCKS)
        && (int)(sp_next() % 100u) > SP_KEEP_DISLIKED) {
        return 0;
    }
    return 1;
}

static int sp_count(const unsigned char *villager, int *list, int count) {
    if (count < 0 || count >= SP_LIST_CAP || !sp_may_polish(villager)) {
        return count;
    }
    list[count] = SP_OPTION;
    ++g_offered;
    return count + 1;
}

static int __cdecl sp_offer(const unsigned char *villager, int *list, int count) {
    int n = count;
    __try {
        n = sp_count(villager, list, count);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        n = count;
    }
    return n;
}

static void __cdecl sp_counted(void) {
    ++g_started;
}

/* The empty Building list: 1 to polish instead of doing nothing. */
static int __cdecl sp_empty(const unsigned char *villager) {
    int go = 0;
    __try {
        go = sp_may_polish(villager);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        go = 0;
    }
    if (go) {
        ++g_started;
        ++g_empty;
    }
    return go;
}

/* At 0x46CAE2: esi the villager, edi the count, the list at [esp+0x58]. */
__declspec(naked) static void sp_list_stub(void) {
    __asm {
        pushfd
        pushad
        lea eax, [esp + 0x24 + 0x58]
        push edi
        push eax
        push esi
        call sp_offer
        add esp, 12
        mov [esp], eax                  /* pushad's edi slot: the new count */
        popad
        popfd
        push edi
        mov eax, SP_RAND
        call eax
        push SP_LIST_BACK
        ret
    }
}

/* At 0x46CAF2: eax the picked option - 1. */
__declspec(naked) static void sp_pick_stub(void) {
    __asm {
        cmp eax, SP_OPTION - 1
        je polish
        cmp eax, 0x0B
        ja nothing
        push SP_PICK_ON
        ret
    nothing:                            /* the stock "nothing", past the empty-list site (not an empty list) */
        pop edi
        pop ebx
        pop esi
        xor al, al
        push SP_NOTHING_ON
        ret
    polish:
        pushad
        call sp_counted
        popad
        lea edx, [esp + 0x1D]
        push edx
        mov byte ptr [esp + 0x21], 0
        push SP_POLISHING
        push SP_SET_BEHAVIOR
        ret
    }
}

/* At 0x46CDF7, the dispatcher's "nothing" end: esi the villager, [esp+0xA8] the skill.  The Building case's empty
   list may polish (as option 13 starts it); everything else ends as stock. */
__declspec(naked) static void sp_empty_stub(void) {
    __asm {
        cmp dword ptr [esp + SP_SKILL_ARG], SP_BUILDING
        jne stock
        pushfd
        pushad
        push esi
        call sp_empty
        add esp, 4
        mov g_go, eax
        popad
        popfd
        cmp g_go, 0
        je stock
        lea edx, [esp + 0x1D]
        push edx
        mov byte ptr [esp + 0x21], 0
        push SP_POLISHING
        push SP_SET_BEHAVIOR
        ret
    stock:
        pop edi
        pop ebx
        pop esi
        xor al, al
        push SP_NOTHING_ON
        ret
    }
}

/* 1 when all three sites are installed, else 0 (VVFP Heathen Life.dll asks it; the tests' emulation too). */
int __stdcall VvfpStatuePolishingInstalled(void) {
    return g_installed;
}

/* Lists given the option (which 0), polishings started (which 1) or, of those, started from an empty list (which
   2) this session (for the tests' emulation). */
unsigned int __stdcall VvfpStatuePolishingCount(int which) {
    return which == 2 ? g_empty : which ? g_started : g_offered;
}

/* Called once by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write sites[3];
    (void)shipped;
    if (g_installed || game != SP_GAME) {
        return;
    }
    g_seed ^= GetTickCount() ^ (GetCurrentProcessId() << 16);
    if (g_seed == 0u) {
        g_seed = 0x2545F491u;
    }
    vvfp_site_branch(&sites[0], SP_LIST_SITE, (int)sizeof LIST_STOCK, LIST_STOCK, 0xE9, (const void *)sp_list_stub);
    vvfp_site_branch(&sites[1], SP_PICK_SITE, (int)sizeof PICK_STOCK, PICK_STOCK, 0xE9, (const void *)sp_pick_stub);
    vvfp_site_branch(&sites[2], SP_NOTHING, (int)sizeof NOTHING_STOCK, NOTHING_STOCK, 0xE9,
                     (const void *)sp_empty_stub);
    if (vvfp_install_sites(sites, 3)) {
        g_installed = 1;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
