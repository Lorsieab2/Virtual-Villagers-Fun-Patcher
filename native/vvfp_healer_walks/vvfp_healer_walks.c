/* VVFP Healer Walks -- part of "Fix Vanilla Bugs" (The Tree of Life, New Believers).

   THE STOCK BUG.  A healer the work dispatcher sends to heal (the Healing case: VV4 0x4641FC, VV5 0x46CD14) picks a
   sick villager at random (VV4 0x466EB0, VV5 0x470B40: alive, sick, not a Heathen, not standing on the healer's own
   spot -- nothing about whether the healer can get there), stops the patient, and queues a walk (VV4 0x469050, VV5
   0x4745A0) to the patient's spot plus 10 pixels down, at distance 150:

       VV5 0x46CD7C  lea eax, [esp+0x9C] / push eax / mov ecx, edi / call 0x466350   ; the patient's spot
           0x46CD8B  mov ecx, [eax] / mov eax, [eax+4] / push ebx (0) / push 0x96 / add eax, 0xA / push eax / push ecx
           0x46CD9B  mov ecx, [esi+0x1B88] / call 0x4745A0                            ; the healer walks there

   Nothing checks that point.  When the patient stands within 10 pixels north of ground the walk map blocks --
   the foot of a rock, a building's footprint, the island's edge -- the goal cell is blocked, the walk's router
   (VV4 0x4706B0, VV5 0x47B640), asked when the walk starts, answers "no route", and the walk is given up at once
   (VV5 writes "<name> cannot get from x, y (isBlocking=false) to x, y+10 (isBlocking=true)" to ldwLog.txt,
   0x469502, and clears the healer's queue, 0x473440; VV4 clears it at 0x468C60).  The healer is idle again; the
   next time the dispatcher runs Healing the same patient is the only one sick, the same blocked point is chosen,
   and the healer fails again -- every healer in the village, every few seconds, until the patient gets well by
   itself or moves.  (Seen in the owner's New Believers village, 2026-12-07: nine healers failing to reach 996, 1334
   for ten minutes, 210 lines in ldwLog.txt.)  The Secret City has the same Healing case (0x45B688, its walk
   0x4611B0 called at 0x45B720), but its walk reached such a point in emulation, so it is left alone.

   THE FIX.  The healer's walk call (VV4 0x464289, VV5 0x46CDA1; five bytes, `call <walk>`) is retargeted to this
   companion.  It asks what the walk step will ask when it starts (VV4 0x461294..0x4612F8, VV5 0x469424..0x46948F):
   the healer already in the goal's 8-pixel cell walks nowhere; otherwise the game's own router is asked, from the
   healer's spot (VV4 0x45ED00, VV5 0x466350) with the walk step's own arguments (VV5 adds the record's +0x2F40;
   adult = age >= 280, as the walk step reads it), whether it can route to the stock point.  When it can -- every
   ordinary case -- nothing changes: the stock walk is queued with the stock arguments.  When it cannot, the router
   is asked for points on rings of 8, 16, 24, 32, 48, 64, 96 and 128 pixels round the stock point (16 directions
   each, nearest ring first); the first the router can route to becomes the walk's goal, so the healer walks to the
   nearest reachable spot beside the patient and heals there (the healing step that follows does not measure the
   distance to the patient).  Only when no point is reachable at all -- the healer or the patient is walled in --
   does the stock point stay, and the walk gives up as before (the owner's rule: route round anything, give up only
   when there is truly no way).  The speed, the flag, the patient, the healing and every other step are the game's own.

   Asking the router has two side effects, and both are undone.  It draws the game's rand (about 20 draws for one
   route: the route's own jitter), so every later roll in the game would move on -- in emulation a reachable spot
   asked about first was walked a pixel apart and five frames sooner.  The rand's state (the C runtime's per-thread
   seed, [_getptd() + 0x14]; VV4 _getptd 0x476715, VV5 0x4817B5, the ones the game's rand calls) is saved before
   the first question and put back after the last, so the game's next roll is the one it would have been.  And it
   writes the healer's router object (the route's points and three counters, 0xFB0 bytes, no pointers), which is
   copied before and put back after too, so the walk step finds it as the game left it.

   INSTALLING.  VvfpStartup(game, shipped), called by "VVFP Window Restore.dll" (Fix Vanilla Bugs) at game start,
   outside DllMain.  The site's five stock bytes are checked and replaced by the shared all-or-none writer
   (native/shared/install_sites.h); another build of the game installs nothing.  A fault while choosing the point
   leaves the stock point.  Nothing is written to a save, a record field or a file; no text is shown; no debug
   output.  The probes below exist only in the TEST build (VVFP_TEST, tests/test_dlls/). */
#include <windows.h>
#include <string.h>
#include "../shared/install_sites.h"

#define GAME_VV4 4
#define GAME_VV5 5
#define ADULT_AGE 0x118                     /* 280 units, 14 years: the walk step's adult test */
#define ROUTER_SIZE 0xFB0                   /* the router object: points, then counters at +0xFA4..+0xFAC */

typedef struct hw_game {
    unsigned int site;                      /* the Healing case's `call <walk>` */
    unsigned char stock[5];
    unsigned int walk;                      /* the walk-to-a-point adder: thiscall(x, y, speed, flag), ret 0x10 */
    unsigned int position;                  /* thiscall(int out[2]) -> out, ret 4 */
    unsigned int router;                    /* thiscall on the record + router_off; 5 or 6 arguments */
    int router_off;
    int args;                               /* 5 (VV4): x, y, goal x, goal y, adult; 6 (VV5): ..., +0x2F40, adult */
    int age_off;
    int map_off;                            /* VV5: the record field the walk step passes before `adult` */
    unsigned int getptd;                    /* the C runtime's _getptd, as the game's rand calls it; seed at +0x14 */
} hw_game;

static const hw_game HW_VV4 = { 0x464289u, { 0xE8, 0xC2, 0x4D, 0x00, 0x00 }, 0x469050u, 0x45ED00u, 0x4706B0u,
                                0x1E78, 5, 0x1B8C, 0, 0x476715u };
static const hw_game HW_VV5 = { 0x46CDA1u, { 0xE8, 0xFA, 0x77, 0x00, 0x00 }, 0x4745A0u, 0x466350u, 0x47B640u,
                                0x1F74, 6, 0x1B8C, 0x2F40, 0x4817B5u };
#define RAND_SEED_OFF 0x14

typedef unsigned char *(__cdecl *getptd_t)(void);

static const hw_game *g_game;
static unsigned int g_walk;                 /* the stub's tail jump: the game's own walk adder */
static int g_installed;
static unsigned char g_router_saved[ROUTER_SIZE];   /* the game's one thread: one question at a time */

#ifdef VVFP_TEST
/* Counters the tests read (never in a shipped build). */
struct {
    int calls, stock, moved, unreachable;
} VvfpHealerWalksStats;
#define COUNT(field) (++VvfpHealerWalksStats.field)
#else
#define COUNT(field) ((void)0)
#endif

typedef int *(__fastcall *position_t)(void *record, void *edx, int *out);
typedef int (__fastcall *router5_t)(void *obj, void *edx, int a, int b, int c, int d, int e);
typedef int (__fastcall *router6_t)(void *obj, void *edx, int a, int b, int c, int d, int e, int f);

#define HW_RINGS 8
static const int HW_RING_PIXELS[HW_RINGS] = { 8, 16, 24, 32, 48, 64, 96, 128 };
static const int HW_DIR_X[16] = { 1000, 924, 707, 383, 0, -383, -707, -924, -1000, -924, -707, -383, 0, 383, 707, 924 };
static const int HW_DIR_Y[16] = { 0, 383, 707, 924, 1000, 924, 707, 383, 0, -383, -707, -924, -1000, -924, -707, -383 };

/* A pixel coordinate's 8-pixel cell, rounded toward zero as the walk step's cdq / and 7 / add / sar 3 does. */
static int hw_cell(int v) {
    return v < 0 ? -((-v) >> 3) : v >> 3;
}

/* The game's router, asked as the walk step asks it: 1 when it can route from `from` to (gx, gy). */
static int hw_routes(const hw_game *g, unsigned char *record, const int *from, int gx, int gy) {
    void *obj = record + g->router_off;
    int adult = *(const int *)(record + g->age_off) >= ADULT_AGE ? 1 : 0;
    if (g->args == 6) {
        return ((router6_t)(UINT_PTR)g->router)(obj, NULL, from[0], from[1], gx, gy,
                                                 *(const int *)(record + g->map_off), adult) & 0xFF;
    }
    return ((router5_t)(UINT_PTR)g->router)(obj, NULL, from[0], from[1], gx, gy, adult) & 0xFF;
}

/* args: the walk's x and y (then its speed and flag), as the Healing case pushed them; changed in place only to a
   point the router can reach when it cannot reach the stock one. */
static void hw_choose(const hw_game *g, unsigned char *record, int *args) {
    int spot[2];
    int *from;
    int r, k;
    COUNT(calls);
    from = ((position_t)(UINT_PTR)g->position)(record, NULL, spot);
    spot[0] = from[0];
    spot[1] = from[1];
    if ((hw_cell(spot[0]) == hw_cell(args[0]) && hw_cell(spot[1]) == hw_cell(args[1]))
        || hw_routes(g, record, spot, args[0], args[1])) {
        COUNT(stock);
        return;
    }
    for (r = 0; r < HW_RINGS; ++r) {
        for (k = 0; k < 16; ++k) {
            int cx = args[0] + HW_RING_PIXELS[r] * HW_DIR_X[k] / 1000;
            int cy = args[1] + HW_RING_PIXELS[r] * HW_DIR_Y[k] / 1000;
            if (cx < 0 || cy < 0) {
                continue;
            }
            if (hw_routes(g, record, spot, cx, cy)) {
                args[0] = cx;
                args[1] = cy;
                COUNT(moved);
                return;
            }
        }
    }
    COUNT(unreachable);
}

static void __stdcall hw_entry(unsigned char *record, int *args) {
    int x = args[0];
    int y = args[1];
    unsigned char *router = record + g_game->router_off;
    unsigned char *ptd;
    unsigned int seed;
    __try {
        ptd = ((getptd_t)(UINT_PTR)g_game->getptd)();
        seed = *(unsigned int *)(ptd + RAND_SEED_OFF);
        memcpy(g_router_saved, router, ROUTER_SIZE);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return;                             /* nothing asked: the stock walk */
    }
    __try {
        hw_choose(g_game, record, args);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        args[0] = x;                        /* a fault: the stock point */
        args[1] = y;
    }
    __try {
        memcpy(router, g_router_saved, ROUTER_SIZE);
        *(unsigned int *)(ptd + RAND_SEED_OFF) = seed;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

/* Entered from the site's `call`: ecx the healer's record, [esp] the return, [esp+4] x, y, speed, flag.  The
   point may be changed in place; then on to the game's own walk adder with the same stack and ecx. */
static __declspec(naked) void hw_stub(void) {
    __asm {
        push ecx
        lea eax, [esp + 8]
        push eax
        push ecx
        call hw_entry
        pop ecx
        jmp dword ptr [g_walk]
    }
}

static const hw_game *hw_for(int game) {
    return game == GAME_VV4 ? &HW_VV4 : (game == GAME_VV5 ? &HW_VV5 : NULL);
}

/* Called once by VVFP Window Restore.dll at game start, outside DllMain. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write w;
    const hw_game *g = hw_for(game);
    (void)shipped;
    if (g_installed || g == NULL) {
        return;
    }
    g_game = g;
    g_walk = g->walk;
    vvfp_site_branch(&w, g->site, 5, g->stock, 0xE8, (const void *)hw_stub);
    if (vvfp_install_sites(&w, 1)) {
        g_installed = 1;
    }
}

/* 1 when the site went in, 0 when it did not (or this game has none). */
int __stdcall VvfpHealerWalksInstalled(void) {
    return g_installed;
}

#ifdef VVFP_TEST
/* What VvfpStartup would write at the site, so a test can lay it into an emulated game (and the game's tables
   chosen as VvfpStartup chooses them). */
int __stdcall VvfpHealerWalksProbeSite(int game, unsigned int *va, unsigned char *bytes) {
    vvfp_site_write w;
    const hw_game *g = hw_for(game);
    if (g == NULL) {
        return 0;
    }
    g_game = g;
    g_walk = g->walk;
    memset(&VvfpHealerWalksStats, 0, sizeof VvfpHealerWalksStats);
    vvfp_site_branch(&w, g->site, 5, g->stock, 0xE8, (const void *)hw_stub);
    *va = w.va;
    memcpy(bytes, w.bytes, 5);
    return 5;
}
#endif /* VVFP_TEST */

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
