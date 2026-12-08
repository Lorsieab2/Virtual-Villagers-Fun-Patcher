/* VVFP Healer Walks -- part of "Fix Vanilla Bugs" (A New Home, The Lost Children, The Tree of Life, New Believers).

   THE STOCK BUG.  A healer the work dispatcher sends to heal walks to a point just below the patient, and nothing
   checks that point:

     A New Home         job 5 of the dispatcher 0x4472C0 (0x447894) takes the first sick villager from index 0 and,
                        on the village screen, queues a walk (0x4399F0, called at 0x447979) to the patient's record
                        x + 0x14, y + 0x46: the patient's feet plus 5 pixels down.
     The Lost Children  job 3 of the dispatcher 0x45FBF0 (0x46045A): the same, its walk 0x449B70 called at 0x460525.
     The Tree of Life   the Healing case 0x4641FC picks a sick villager at random (0x466EB0) and queues the walk
                        0x469050 (called at 0x464289) to the patient's spot (0x45ED00) plus 10 pixels down.
     New Believers      the Healing case 0x46CD14, the same (picker 0x470B40, spot 0x466350, walk 0x4745A0 called at
                        0x46CDA1):

       VV5 0x46CD7C  lea eax, [esp+0x9C] / push eax / mov ecx, edi / call 0x466350   ; the patient's spot
           0x46CD8B  mov ecx, [eax] / mov eax, [eax+4] / push ebx (0) / push 0x96 / add eax, 0xA / push eax / push ecx
           0x46CD9B  mov ecx, [esi+0x1B88] / call 0x4745A0                            ; the healer walks there

   When the patient stands just above ground the walk map blocks -- the foot of a rock, a building's footprint, the
   island's edge -- the goal lies on a blocked cell and the walk is given up:
     A New Home         its walk has no router: it heads straight for the goal, sidesteps a blocked cell (0x43DFC0)
                        and, past 15 sidesteps, clears the healer's queue, the healing with it (0x43DFEE): about 42
                        seconds of walking, never within reach of the patient;
     The Lost Children  at the first blocked cell the walk asks its router (0x41A700, at 0x45EA3D / 0x45EC16), which
                        refuses a blocked goal at once (0x418390) and the queue is cleared (0x45EA49 / 0x45EC22);
     The Tree of Life and New Believers: the router (0x4706B0 / 0x47B640), asked when the walk starts, answers "no
                        route" and the walk is given up at once (New Believers writes "<name> cannot get from x, y
                        (isBlocking=false) to x, y+10 (isBlocking=true)" to ldwLog.txt, 0x469502, and clears the
                        queue, 0x473440; The Tree of Life clears it at 0x468C60).
   The patient is left waiting, still sick; the next time the dispatcher runs the job the same patient is chosen (the
   first by index, or the only one sick) on the same spot, and the healer fails again, for as long as the patient
   stays there.  (Seen in the owner's New Believers village, 2026-12-07: nine healers failing to reach 996, 1334 for
   ten minutes, 210 lines in ldwLog.txt.)  The Secret City has the same Healing case (0x45B688, its walk 0x4611B0
   called at 0x45B720), but its walk reached such a point in emulation, so it is left alone.

   THE FIX.  The healer's walk call (five bytes, `call <walk>`, at the sites above) is retargeted to this companion,
   which may move the walk's goal before the game's own walk adder runs with the same arguments:
     The Tree of Life and New Believers: the goal goes to rg_reachable_goal (native/shared/reachable_goal.h): the
       game's own router is asked, from the healer's spot with the walk step's own arguments, whether it can reach
       the point.  When it can -- every ordinary case -- nothing changes.  When it cannot, the nearest point within
       128 pixels the router can reach becomes the goal (the healing step that follows does not measure the distance
       to the patient); blocked cells are skipped by the map's own cell test and the router is asked about at most
       four open points, so a fenced-in patient costs at most five route searches.  The router's rand draws and its route object are put back, so a reachable spot runs frame
       for frame as before.
     A New Home and The Lost Children: these walks have no router to ask before they start, and the healing step
       (0x439350 / 0x449160) heals only a patient whose box holds the healer.  So the goal stays where it is when every
       cell within 10 pixels of it is open (the walk's arrival window and the step that overshoots it); otherwise the
       nearest point within 24 pixels with every such cell open becomes the goal -- the healer stands beside the
       patient, inside the box.
       The open test is the game's own: A New Home's walk sidesteps cells 1..14 and leaves the map at 0x2A (its map
       read 0x414200 on the manager's +0x3E014); The Lost Children's router refuses cells 1..0x17 and 0x18, and off
       the map (0x4181D0 on the manager's +0xE574D8; its test 0x418390).  Only the map is read.
   Only when no point is open or reachable does the stock goal stay, and the walk gives up as before (the owner's
   rule: route round anything, give up only when there is truly no way).  The speed, the patient, the healing and
   every other step are the game's own.

   INSTALLING.  VvfpStartup(game, shipped), called by "VVFP Window Restore.dll" (Fix Vanilla Bugs) at game start,
   outside DllMain.  The site's five stock bytes are checked and replaced by the shared all-or-none writer
   (native/shared/install_sites.h); another build of the game installs nothing.  A fault while choosing the point
   leaves the stock point.  Nothing is written to a save, a record field or a file; no text is shown; no debug
   output.  The probes below exist only in the TEST build (VVFP_TEST, tests/test_dlls/). */
#include <windows.h>
#include <string.h>
#include "../shared/install_sites.h"
#include "../shared/reachable_goal.h"

#define GAME_VV1 1
#define GAME_VV2 2
#define GAME_VV4 4
#define GAME_VV5 5

typedef struct hw_cells {
    int map_off;                            /* the walk map's pointer in the manager (the walk adder's ecx) */
    unsigned int read;                      /* thiscall(x, y) on the map -> the cell's value, ret 8 */
    int blocked_max;                        /* 1..blocked_max are closed */
    int off_map;                            /* the read's answer off the map */
    int map_px;                             /* the map's width and height in pixels (its read takes cells 0..0xA8) */
} hw_cells;

typedef struct hw_game {
    unsigned int site;                      /* the healer's `call <walk>` */
    unsigned char stock[5];
    unsigned int walk;                      /* the game's own walk adder, entered with the stub's stack and ecx */
    const rg_game *router;                  /* VV4/VV5: the walk step's router, as reachable_goal.h asks it */
    const hw_cells *cells;                  /* VV1/VV2: the walk map's open test */
} hw_game;

static const hw_cells HW_CELLS_VV1 = { 0x3E014, 0x414200u, 14, 0x2A, 0xA9 * 10 };
static const hw_cells HW_CELLS_VV2 = { 0xE574D8, 0x4181D0u, 0x18, 0x4B, 0xA9 * 10 };

static const hw_game HW_VV1 = { 0x447979u, { 0xE8, 0x72, 0x20, 0xFF, 0xFF }, 0x4399F0u, NULL, &HW_CELLS_VV1 };
static const hw_game HW_VV2 = { 0x460525u, { 0xE8, 0x46, 0x96, 0xFE, 0xFF }, 0x449B70u, NULL, &HW_CELLS_VV2 };
static const hw_game HW_VV4 = { 0x464289u, { 0xE8, 0xC2, 0x4D, 0x00, 0x00 }, 0x469050u, &RG_VV4, NULL };
static const hw_game HW_VV5 = { 0x46CDA1u, { 0xE8, 0xFA, 0x77, 0x00, 0x00 }, 0x4745A0u, &RG_VV5, NULL };

static const hw_game *g_game;
static unsigned int g_walk;                 /* the stubs' tail jump: the game's own walk adder */
static int g_installed;

#ifdef VVFP_TEST
/* Counters the tests read (never in a shipped build). */
struct {
    int calls, stock, moved, unreachable;
} VvfpHealerWalksStats;
#endif

static void hw_count(int result) {
#ifdef VVFP_TEST
    ++VvfpHealerWalksStats.calls;
    if (result == RG_STOCK) {
        ++VvfpHealerWalksStats.stock;
    } else if (result == RG_MOVED) {
        ++VvfpHealerWalksStats.moved;
    } else if (result == RG_UNREACHABLE) {
        ++VvfpHealerWalksStats.unreachable;
    }
#else
    (void)result;
#endif
}

/* ---- The Tree of Life, New Believers ---------------------------------------------------------------------- */

/* args: the walk's x and y (then its speed and flag), as the Healing case pushed them. */
static void __stdcall hw_entry_router(unsigned char *record, int *args) {
    hw_count(rg_reachable_goal(g_game->router, record, &args[0], &args[1]));
}

/* Entered from the site's `call`: ecx what the Healing case loaded with `mov ecx, [esi+0x1B88]` (VV4 0x464283,
   VV5 0x46CD9B; esi the healer's record, +0x1B88 the record's pointer to itself, so ecx is that record -- the walk
   adder's own `this`), [esp] the return, [esp+4] x, y, speed, flag. */
static __declspec(naked) void hw_stub_router(void) {
    __asm {
        push ecx
        lea eax, [esp + 8]
        push eax
        push ecx
        call hw_entry_router
        pop ecx
        jmp dword ptr [g_walk]
    }
}

/* ---- A New Home, The Lost Children ------------------------------------------------------------------------ */

typedef int (__fastcall *hw_read_t)(void *map, void *edx, int x, int y);

static int hw_open(const hw_cells *c, void *map, int x, int y) {
    int v = ((hw_read_t)(UINT_PTR)c->read)(map, NULL, x, y);
    return !(v == c->off_map || (v >= 1 && v <= c->blocked_max));
}

/* Every cell within 10 pixels of the point open (the points 10 apart touch each 10-pixel cell of that square): the
   walk's arrival window is 2 pixels each way, but its steps overshoot it by a few pixels and look a step ahead, and
   a closed cell there ends the walk too (in emulation a goal 4 pixels above a rock was given up in both games). */
#define HW_REACH 10
static int hw_open_window(const hw_cells *c, void *map, int x, int y) {
    int i, j;
    if (x < HW_REACH || y < HW_REACH || x + HW_REACH >= c->map_px || y + HW_REACH >= c->map_px) {
        return 0;                           /* at or off the map's edge: never read */
    }
    for (i = -HW_REACH; i <= HW_REACH; i += HW_REACH) {
        for (j = -HW_REACH; j <= HW_REACH; j += HW_REACH) {
            if (!hw_open(c, map, x + i, y + j)) {
                return 0;
            }
        }
    }
    return 1;
}

#define HW_CELL_RINGS 3
static const int HW_CELL_RING_PIXELS[HW_CELL_RINGS] = { 8, 16, 24 };

/* The healing step's box (A New Home 0x439350, The Lost Children 0x449160): it heals a patient whose record lies
   -10..+80 pixels across and -30..+35 down from the healer's record, and the stock goal puts the healer's record 5
   down from the patient's.  So a moved goal stays -8.. across and -33..+28 down from the stock one: inside the box
   even 2 pixels off, the walk's arrival window. */
static int hw_in_box(int dx, int dy) {
    return dx >= -8 && dx <= 78 && dy >= -33 && dy <= 28;
}

static int hw_choose_cells(const hw_cells *c, unsigned char *manager, int *x, int *y) {
    void *map = *(void **)(manager + c->map_off);
    int r, k;
    if (map == NULL || hw_open_window(c, map, *x, *y)) {
        return RG_STOCK;
    }
    for (r = 0; r < HW_CELL_RINGS; ++r) {
        for (k = 0; k < 16; ++k) {
            int dx = HW_CELL_RING_PIXELS[r] * RG_DIR_X[k] / 1000;
            int dy = HW_CELL_RING_PIXELS[r] * RG_DIR_Y[k] / 1000;
            int cx = *x + dx, cy = *y + dy;
            if (hw_in_box(dx, dy) && hw_open_window(c, map, cx, cy)) {
                *x = cx;
                *y = cy;
                return RG_MOVED;
            }
        }
    }
    return RG_UNREACHABLE;
}

/* args: the walk adder's arguments after the villager's index: 3 (a walk), x, y, 0, 2, speed. */
static void __stdcall hw_entry_cells(unsigned char *manager, int *args) {
    int x = args[1], y = args[2], result;
    __try {
        result = hw_choose_cells(g_game->cells, manager, &x, &y);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        result = RG_FAULT;
    }
    if (result == RG_MOVED) {
        args[1] = x;
        args[2] = y;
    }
    hw_count(result);
}

/* Entered from the site's `call`: ecx the manager, [esp] the return, [esp+4] the healer's index, [esp+8] 3,
   [esp+0xC] x, [esp+0x10] y, then 0, 2, speed. */
static __declspec(naked) void hw_stub_cells(void) {
    __asm {
        push ecx
        lea eax, [esp + 0xC]
        push eax
        push ecx
        call hw_entry_cells
        pop ecx
        jmp dword ptr [g_walk]
    }
}

/* ---- installing ------------------------------------------------------------------------------------------- */

static const hw_game *hw_for(int game) {
    switch (game) {
    case GAME_VV1: return &HW_VV1;
    case GAME_VV2: return &HW_VV2;
    case GAME_VV4: return &HW_VV4;
    case GAME_VV5: return &HW_VV5;
    default: return NULL;
    }
}

static const void *hw_stub_for(const hw_game *g) {
    return g->router != NULL ? (const void *)hw_stub_router : (const void *)hw_stub_cells;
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
    vvfp_site_branch(&w, g->site, 5, g->stock, 0xE8, hw_stub_for(g));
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
    vvfp_site_branch(&w, g->site, 5, g->stock, 0xE8, hw_stub_for(g));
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
