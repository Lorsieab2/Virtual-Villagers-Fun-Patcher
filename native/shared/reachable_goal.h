/* A walk's goal the game's own router can reach (The Tree of Life, New Believers).

   Several walks go to "the other villager's spot plus 10 pixels down" without checking that point: the believers'
   healer (stock), and our Heathen doctors and Heathen embraces.  When that cell is blocked -- a rock, a building's
   footprint, the island's edge -- the walk step's router (VV4 0x4706B0, VV5 0x47B640) answers "no route" when the
   walk starts and the walk is given up at once (VV5 logs "cannot get from ... (isBlocking=true)", 0x469502).

   rg_reachable_goal(game, record, &x, &y) asks the router what the walk step will ask when it starts (VV4
   0x461294..0x4612F8, VV5 0x469424..0x46948F): a record already in the goal's 8-pixel cell walks nowhere; otherwise
   the router is asked, from the record's spot with the walk step's own arguments, whether it can route to (x, y).
   When it can, (x, y) stays.  When it cannot, points on rings of 8, 16, 24, 32, 48, 64, 96 and 128 pixels round it
   (16 directions each, nearest ring first) are tried; the first the router can reach replaces (x, y).  A point off
   the map, or on a cell the walk map marks blocked (the game's own cell test, the one the router itself asks first:
   VV4 0x46C3B0 on the map 0x6C4658, VV5 0x4781E0 on 0x718EE8; it only reads the map), is skipped without asking the
   router.  The router is asked about at most RG_MAX_ASKS open points: a router "no" for an open cell is a full
   search of the island (in emulation about 680,000 blocks for New Believers), so a goal walled in by open ground
   costs at most 1 + RG_MAX_ASKS searches, not 129.  When none can be reached (the record or the point walled in)
   (x, y) stays and the walk gives up as before.

   Asking the router has two side effects, and both are undone.  It draws the game's rand (about 20 draws for one
   route: the route's own jitter), so the rand's state (the C runtime's per-thread seed, [_getptd() + 0x14]; VV4
   _getptd 0x476715, VV5 0x4817B5, the ones the game's rand calls) is saved first and put back after the last
   question: the game's next roll is the one it would have been.  And it writes the record's router object (the
   route's points and three counters, 0xFB0 bytes, no pointers), which is copied first and put back too.

   Only on the game's own thread (the walk adders' callers); one question at a time (one static copy).  A fault
   leaves (x, y) as they were.  Returns RG_STOCK, RG_MOVED, RG_UNREACHABLE or RG_FAULT. */
#ifndef VVFP_REACHABLE_GOAL_H
#define VVFP_REACHABLE_GOAL_H

#include <windows.h>
#include <string.h>

#define RG_STOCK 0
#define RG_MOVED 1
#define RG_UNREACHABLE 2
#define RG_FAULT 3

#define RG_ADULT_AGE 0x118                  /* 280 units, 14 years: the walk step's adult test */
#define RG_ROUTER_SIZE 0xFB0                /* the router object: points, then counters at +0xFA4..+0xFAC */
#define RG_SEED_OFF 0x14                    /* the C runtime's rand seed in its per-thread data */

typedef struct rg_game {
    unsigned int position;                  /* thiscall(int out[2]) -> out, ret 4: the record's spot */
    unsigned int router;                    /* thiscall on the record + router_off; 5 or 6 arguments */
    int router_off;
    int args;                               /* 5 (VV4): x, y, goal x, goal y, adult; 6 (VV5): ..., +0x2F40, adult */
    int age_off;
    int map_off;                            /* VV5: the record field the walk step passes before `adult` */
    unsigned int getptd;                    /* the C runtime's _getptd, as the game's rand calls it */
    int map_px;                             /* the walk map's width and height in pixels (square) */
    unsigned int cells;                     /* the walk map object */
    unsigned int blocked;                   /* thiscall on `cells` (x, y[, layer]) -> al 1 when the cell is blocked */
} rg_game;

/* The walk maps: VV4 256 x 256 cells of 8 pixels (0x46C260 clamps a cell to 0..0xFF), VV5 320 x 320 (0x4776D0,
   0..0x13F). */
static const rg_game RG_VV4 = { 0x45ED00u, 0x4706B0u, 0x1E78, 5, 0x1B8C, 0, 0x476715u, 256 * 8,
                                 0x6C4658u, 0x46C3B0u };
static const rg_game RG_VV5 = { 0x466350u, 0x47B640u, 0x1F74, 6, 0x1B8C, 0x2F40, 0x4817B5u, 320 * 8,
                                 0x718EE8u, 0x4781E0u };

typedef int *(__fastcall *rg_position_t)(void *record, void *edx, int *out);
typedef int (__fastcall *rg_router5_t)(void *obj, void *edx, int a, int b, int c, int d, int e);
typedef int (__fastcall *rg_router6_t)(void *obj, void *edx, int a, int b, int c, int d, int e, int f);
typedef unsigned char *(__cdecl *rg_getptd_t)(void);
typedef int (__fastcall *rg_blocked2_t)(void *map, void *edx, int x, int y);
typedef int (__fastcall *rg_blocked3_t)(void *map, void *edx, int x, int y, int layer);

#define RG_MAX_ASKS 4                       /* router questions about open ring points */
#define RG_RINGS 8
static const int RG_RING_PIXELS[RG_RINGS] = { 8, 16, 24, 32, 48, 64, 96, 128 };
static const int RG_DIR_X[16] = { 1000, 924, 707, 383, 0, -383, -707, -924, -1000, -924, -707, -383, 0, 383, 707, 924 };
static const int RG_DIR_Y[16] = { 0, 383, 707, 924, 1000, 924, 707, 383, 0, -383, -707, -924, -1000, -924, -707, -383 };

static unsigned char g_rg_router_saved[RG_ROUTER_SIZE];

/* A pixel coordinate's 8-pixel cell, rounded toward zero as the walk step's cdq / and 7 / add / sar 3 does. */
static int rg_cell(int v) {
    return v < 0 ? -((-v) >> 3) : v >> 3;
}

/* The game's router, asked as the walk step asks it: 1 when it can route from `from` to (gx, gy). */
static int rg_routes(const rg_game *g, unsigned char *record, const int *from, int gx, int gy) {
    void *obj = record + g->router_off;
    int adult = *(const int *)(record + g->age_off) >= RG_ADULT_AGE ? 1 : 0;
    if (g->args == 6) {
        return ((rg_router6_t)(UINT_PTR)g->router)(obj, NULL, from[0], from[1], gx, gy,
                                                    *(const int *)(record + g->map_off), adult) & 0xFF;
    }
    return ((rg_router5_t)(UINT_PTR)g->router)(obj, NULL, from[0], from[1], gx, gy, adult) & 0xFF;
}

/* The walk map's own test, as the router asks it about its start: 1 when (x, y) is on a blocked cell. */
static int rg_blocked(const rg_game *g, unsigned char *record, int x, int y) {
    void *map = (void *)(UINT_PTR)g->cells;
    if (g->args == 6) {
        return ((rg_blocked3_t)(UINT_PTR)g->blocked)(map, NULL, x, y, *(const int *)(record + g->map_off)) & 0xFF;
    }
    return ((rg_blocked2_t)(UINT_PTR)g->blocked)(map, NULL, x, y) & 0xFF;
}

static int rg_choose(const rg_game *g, unsigned char *record, int *x, int *y) {
    int spot[2];
    int *from = ((rg_position_t)(UINT_PTR)g->position)(record, NULL, spot);
    int r, k, asks = 0;
    spot[0] = from[0];
    spot[1] = from[1];
    if ((rg_cell(spot[0]) == rg_cell(*x) && rg_cell(spot[1]) == rg_cell(*y)) || rg_routes(g, record, spot, *x, *y)) {
        return RG_STOCK;
    }
    for (r = 0; r < RG_RINGS; ++r) {
        for (k = 0; k < 16; ++k) {
            int cx = *x + RG_RING_PIXELS[r] * RG_DIR_X[k] / 1000;
            int cy = *y + RG_RING_PIXELS[r] * RG_DIR_Y[k] / 1000;
            if (cx < 0 || cy < 0 || cx >= g->map_px || cy >= g->map_px) {
                continue;                   /* off the map: never asked */
            }
            if (rg_blocked(g, record, cx, cy)) {
                continue;                   /* a blocked cell: no route ends there */
            }
            if (++asks > RG_MAX_ASKS) {
                return RG_UNREACHABLE;      /* open ground the router cannot reach: the goal is walled in */
            }
            if (rg_routes(g, record, spot, cx, cy)) {
                *x = cx;
                *y = cy;
                return RG_MOVED;
            }
        }
    }
    return RG_UNREACHABLE;
}

static int rg_reachable_goal(const rg_game *g, unsigned char *record, int *x, int *y) {
    int x0 = *x, y0 = *y, result;
    unsigned char *router = record + g->router_off;
    unsigned char *ptd;
    unsigned int seed;
    __try {
        ptd = ((rg_getptd_t)(UINT_PTR)g->getptd)();
        seed = *(unsigned int *)(ptd + RG_SEED_OFF);
        memcpy(g_rg_router_saved, router, RG_ROUTER_SIZE);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return RG_FAULT;                    /* nothing asked */
    }
    __try {
        result = rg_choose(g, record, x, y);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        *x = x0;
        *y = y0;
        result = RG_FAULT;
    }
    __try {
        memcpy(router, g_rg_router_saved, RG_ROUTER_SIZE);
        *(unsigned int *)(ptd + RG_SEED_OFF) = seed;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    return result;
}

#endif
