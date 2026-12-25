/* VVFP All Children Collect -- "All Children Collect a Dropped-On Item" (all five games).

   The owner (2026-12-07): "new default off patch except in owners defaults: dropping one child on a mushroom or
   collectible makes all of them run over and collect it. even if it disappears, all the children will run over and
   collect that item exactly once."  "dropping a child on another item makes all the children grab it instantly."
   "the running over and collecting it part is cosmetic but they already have it. incase they get interrupted it
   still counts when dropped".

   The owner (2026-12-11): "when i drop a child onto a collectible in vv5 it disappears and i cant drop any other
   child on it like normal."  "the item itself should visually still be able to be picked up by children as normal
   (stock game)".

   WHAT IT DOES.  When the player drops a child on a mushroom or collectible and the game accepts the drop (its own
   test, its own job for that child), then, at that instant:
     1. the item stays on the island, as in the game: the dropped child's own pick (the game's, unchanged) takes it
        when the child bends down, and while it is there more children can be dropped on it as the game allows;
     2. every child the game lets pick items -- the drop's own tests, below -- is credited with one of that item,
        exactly once, by the game's own award (food, Mushrooms Found, the collection piece or its tech points, the
        tips, the golden mushroom's 100 food): the dropped child and every other.  The item is remembered with the
        children it credited: the dropped child's own delivery, the load of any of them who picks that item later
        (dropped on it again, or picking it up any other way) and a later drop on it pay nothing more, so it is never
        counted twice.  A child that was not credited (one that only became able to pick since) is the game's own;
     3. every other such child whose hands are empty is given the game's own pick job for that item with a walk to
        the item's place in front of it (the game's own walk and router), so it runs over, bends down, carries it to
        the store and puts it down.  That job is cosmetic: its pick removes nothing and its delivery awards nothing,
        so an interrupted run (a drop, danger, a new job) loses nothing and a finished one adds nothing.
   A child already carrying something keeps its own job and is credited only.

   THE GAMES (research: the stock executables; tests/test_all_children_collect.py runs it by emulation):

   A New Home (one mushroom at a time, in the world: top-left +0xACA4/+0xACA8, end time +0xACAC (0 none, 1 taken),
   kind +0xACB0, 1 the rare one).  The drop on the mushroom's map area 0x21 calls the job 0x444500 (thiscall
   (villagers, slot)) at 0x4251CC (the job's only caller); that call comes here.  The job (stock) is run for the
   dropped child; its award steps (step 0xE, callback 0x20 + the kind: 0x20 / 0x21, or the golden mushroom's 0x22) are taken out of its queue (record +0x44, 29
   entries of 24 bytes; step 0 is empty) and its pick (step 0xE, callback 42: end time 1 and the map update 0x416380)
   is kept, so the mushroom goes when the child picks it; and each child is credited by the dispatcher 0x43A230
   (thiscall (villagers, slot, callback 0x20 + kind): 8 or 45 food, the golden mushroom's 100, Mushrooms Found, the
   food tip; it reads neither the slot nor the place).  The mushroom is known by its top-left and its end time (the clock + 0x3C at
   0x423534, fixed while it is up).  A later drop on that mushroom: a child it credited gets the job without the award
   steps, any other the stock job.  Picked Up Collectibles Stay Collected pays at the pick itself, not by an award step:
   its companion asks VvfpAllChildrenCollectPaid first, and a child credited for that mushroom is paid nothing more.
   Who: in use (+0x28), not in the hand (+0x2A), alive (+0x344 > 0), under 0x118
   (+0x348), not holding a baby (+0x358): the drop's own tests.  The others with empty hands (+0x3C = 0x13) get the
   job 0x444500 too, every step 0xE (pick and award) taken out, a walk (step 3, speed 100) to the mushroom pushed in
   front (0x4399F0 mode 2) and the queue started again (0x43DEF0).

   The Lost Children (one item at a time: [villagers+0xE574F4], active +0, x +4, y +8, kind +0x28: 0..0x2F a
   collectible, 0x30 / 0x31 a mushroom, 0x32 the Super-Secret Golden Mushroom's).  The drops on the map areas 0x2F /
   0x30 call the mushroom job 0x45BCA0 (0x430CC9) and the collectible job 0x45BF10 (0x430D0A), their only callers;
   those calls come here.  The job runs for the dropped child; its award step (step 0x11 calling 39, 40 or 41) is
   taken out of its queue (record +0x4C, 49 entries) and its pick (step 0x11 calling 0x3E or 0x3F: the game's own
   removal 0x415280) is kept, so the item goes when the child picks it; each child is credited by the dispatcher
   0x461B10 (thiscall (villagers, slot, callback)) with its carried field (+0x44) set to the item's kind + 0x1E for
   the call, as the job's own carry step sets it (the awards read it: the golden mushroom's 100 food, the
   collectible's found flag), and put back after.  The item is known by its kind, place and end time (+0x24, fixed
   while it is up; the removal clears it).  A later drop on it: a
   child it credited gets the job without the award step, any other the stock job.  Who: in use (+0x30), alive
   (+0x52C > 0), +0x558 = 0, not holding a baby (+0x540), under 0x118 (+0x530).  The others with empty hands (0x1A)
   get the job, its pick and award steps out, a walk (step 3, speed 100) in front (0x449B70 mode 2), the queue started
   again (0x44FBB0).  The stock pick then stops the first other child whose status is still "Picking a mushroom" (or
   the collectible's), as it stops a second child dropped on one item: that may be one of the runs, which were only
   for show.

   The Secret City, The Tree of Life, New Believers.  The collectible manager (VV3 0x58F428, VV4 0x4CC838, VV5
   0x4DBFC8; vtable VV3 0x482938, VV4 0x48C4D8, VV5 0x4974F8: vf0 the pickup, vf1 the award, vf2 the drop's hit
   test) is reached only through that vtable.  The drop handler's call of the item dispatcher (VV3 0x46991A ->
   0x42D2E0, VV4 0x441024 -> 0x4131A0, VV5 0x4441C9 -> 0x413660) comes here: the dispatcher runs (it asks vf2,
   clears the child's queue and starts the pick action, 0x2F / 0x30, 0x1E / 0x1F, 0x23 / 0x24); vf2 here notes the
   slot the drop hit (the one whose reservation, +0x14 / +0x18, it stamped).  When it hit, the child is a child (age
   below 0x118) and the action is the pick (in The Tree of Life a mushroom taken to the stew while that quest is on,
   action 0x90, is left to the game), and the slot is not one this companion already credited: the slot stays, and
   is remembered (its id and place) with the children credited; each child is credited through the game's own vf1,
   given a stand-in record (zeroed, adult, its feet on a point of the item's delivery area found by the game's own
   map: VV3 0x4202F0 / 0x4205B0, VV4 0x46C660 / 0x46C3F0, VV5 0x477B90 / 0x477840): vf1 reads nothing of a villager
   but its feet.  Every child given the cosmetic run is marked with the item's id (a child already carrying something
   is credited only, its own load untouched); vf0 for a marked child with that id removes nothing and answers 1 (the
   child carries the picture), vf1 for it credits nothing and clears the mark.  The dropped child is not marked: its
   vf0 is the game's own and takes the item.  Whenever the game's own vf0 takes a remembered slot for a child that
   slot credited, that child's load is marked paid: its vf1 credits nothing.  A drop on a remembered slot still there
   is the game's own (its reservation rules included).  A drop clears the dropped child's run mark; a pickup clears its
   paid mark.  Who: in use, not in the hand, alive, not nursing, under 0x118 (and New Believers: not a
   Heathen, not on the healer's stretcher +0x1CE1; The Tree of Life: not a body +0x1CC7).  The others with empty
   hands get the game's own pick action (VV3 0x455570, VV4 0x45DEC0, VV5 0x465580), a walk (VV3 0x4611B0, VV4
   0x469050, VV5 0x4745A0, speed 100) pushed in front and the queue started again (VV3 0x461BF0, VV4 0x46A030, VV5
   0x473590).  The entries this companion puts in the vtable call whatever the vtable held before (Fix Vanilla
   Bugs' "VVFP Exact Pickups.dll" included) for everything else.

   SAFETY.  Every site and every routine called is checked against the stock bytes first (pins.inc), and all are
   written or none (native/shared/install_sites.h).  If no point of the delivery area is found, the drop is left
   exactly as the game plays it.  Reservations are the game's own (only a dropped child's drop reserves).  No item is
   ever taken off the island except by the game's own pick of a dropped child (or any pick the game makes).  Nothing
   is written to a save, a file or a villager record except through the game's own routines and, in The Lost
   Children, the carried field for the length of one award call.  No text, no debug output. */
#include <windows.h>
#include "../shared/install_sites.h"
#include "../shared/vv3_villager_table.h"
#include "../shared/vv4_villager_table.h"
#include "../shared/vv5_villager_table.h"

typedef struct ac_pin {
    unsigned int va;
    unsigned char bytes[8];
} ac_pin;

#include "pins.inc"

typedef int (__fastcall *tc0_fn)(void *self, void *edx);
typedef int (__fastcall *tc1_fn)(void *self, void *edx, int a);
typedef int (__fastcall *tc2_fn)(void *self, void *edx, int a, int b);
typedef int (__fastcall *tc3_fn)(void *self, void *edx, int a, int b, int c);
typedef int (__fastcall *tc4_fn)(void *self, void *edx, int a, int b, int c, int d);
typedef int (__fastcall *tc7_fn)(void *self, void *edx, int a, int b, int c, int d, int e, int f, int g);
typedef char (__fastcall *vf0_fn)(void *mgr, void *edx, void *villager, int id);
typedef void (__fastcall *vf1_fn)(void *mgr, void *edx, void *villager, int id);
typedef int (__fastcall *vf2_fn)(void *mgr, void *edx, void *villager, int x, int y);

#define AC_CHILD_AGE 0x118
#define AC_MAX 256
#define AC_SPEED 100
#define AC_REACH 0x384                   /* the drop's own reach: distance squared below 30 pixels */
#define AC_TRIES 32

static int g_game;
static int g_installed;

/* A child's place round the item: small steps, so the children do not stand on one point. */
static void spread(int k, int *dx, int *dy) {
    *dx = (k % 5 - 2) * 6;
    *dy = (k / 5 % 3 - 1) * 5;
}

/* ---- A New Home and The Lost Children: the job-step queue ---------------------------------------------------- */

typedef struct old_game {
    unsigned int stride, queue, entries;
    UINT_PTR push, start, dispatch;
} old_game;

static const old_game OLD1 = { 0x3D8u, 0x44u, 29u, 0x4399F0u, 0x43DEF0u, 0x43A230u };
static const old_game OLD2 = { 0xE48Cu, 0x4Cu, 49u, 0x449B70u, 0x44FBB0u, 0x461B10u };

static unsigned char *old_record(const old_game *g, unsigned char *array, int i) {
    return array + (size_t)i * g->stride;
}

/* An item this companion credited, with the children it credited (A New Home and The Lost Children: the one item
   up; the later games: one per slot).  id -1: none. */
typedef struct credited {
    int id, x, y, when;
    unsigned int who[AC_MAX / 32];
} credited;

static void credited_add(credited *c, int i) {
    c->who[i >> 5] |= 1u << (i & 31);
}

static int credited_has(const credited *c, int i) {
    return (int)(c->who[i >> 5] >> (i & 31)) & 1;
}

static void credited_set(credited *c, int id, int x, int y, int when) {
    memset(c, 0, sizeof *c);
    c->id = id;
    c->x = x;
    c->y = y;
    c->when = when;
}

static credited g_old_item = { -1 };
static unsigned char g_old_prepaid[AC_MAX];     /* A New Home: the child's trip under way was credited at its drop */

/* The award steps (pick 0: the dropped child, who picks the item itself) or the pick and award steps (pick 1: a
   cosmetic run) out of a child's queue: A New Home step 0xE (a job-step callback: in a pick job only 42, the pick,
   and 0x20 / 0x21 / 0x22, the award), The Lost Children step 0x11 with the pick (0x3E, 0x3F) or award (39, 40, 41)
   callbacks.  The rest keep their order; the queue's end is emptied. */
static void old_strip(const old_game *g, unsigned char *array, int i, int pick) {
    int *q = (int *)(old_record(g, array, i) + g->queue);
    unsigned int from, to = 0;
    for (from = 0; from < g->entries; ++from) {
        int *e = q + 6 * from;
        int drop;
        if (g == &OLD1) {
            drop = e[0] == 0xE && (pick || (e[5] >= 0x20 && e[5] <= 0x22));
        } else {
            drop = e[0] == 0x11
                   && ((pick && (e[5] == 0x3E || e[5] == 0x3F)) || e[5] == 39 || e[5] == 40 || e[5] == 41);
        }
        if (!drop) {
            if (to != from) {
                memcpy(q + 6 * to, e, 24);
            }
            ++to;
        }
    }
    for (; to < g->entries; ++to) {
        memset(q + 6 * to, 0, 24);
    }
}

/* The cosmetic run: the job, its pick and award out, a walk to the item in front, the queue started again. */
static void old_run(const old_game *g, UINT_PTR job, unsigned char *array, int i, int x, int y) {
    ((tc1_fn)job)(array, NULL, i);
    old_strip(g, array, i, 1);
    ((tc7_fn)g->push)(array, NULL, i, 3, x, y, 0, 2, AC_SPEED);
    ((tc1_fn)g->start)(array, NULL, i);
}

/* A New Home: the drop's own tests (0x424F57..0x4251CC) and the pickup's (alive). */
static int vv1_collector(const unsigned char *r) {
    return r[0x28] != 0 && r[0x2A] == 0 && *(const int *)(r + 0x344) > 0 && *(const int *)(r + 0x348) < AC_CHILD_AGE
           && *(const int *)(r + 0x358) == 0;
}

/* 0x4251CC: thiscall (villagers, slot), ret 4. */
static int __fastcall vv1_job(void *self, void *edx, int slot) {
    unsigned char *array = (unsigned char *)self;
    unsigned char *world = *(unsigned char **)(array + 0x3E010);
    int result, i, k = 0, callback, x, y, when, kind;
    (void)edx;
    if (world == NULL || *(const int *)(world + 0xACAC) <= 1 || slot < 0 || slot >= AC_MAX) {
        return ((tc1_fn)0x444500u)(array, NULL, slot);          /* no mushroom up: the game's own */
    }
    x = *(const int *)(world + 0xACA4);
    y = *(const int *)(world + 0xACA8);
    when = *(const int *)(world + 0xACAC);
    kind = *(const int *)(world + 0xACB0);
    callback = kind == 0 ? 0x20 : kind == 2 ? 0x22 : 0x21;      /* 2: the golden mushroom's own award */
    result = ((tc1_fn)0x444500u)(array, NULL, slot);
    g_old_prepaid[slot] = 0;
    if (g_old_item.id == kind && g_old_item.x == x && g_old_item.y == y && g_old_item.when == when) {
        if (credited_has(&g_old_item, slot)) {
            old_strip(&OLD1, array, slot, 0);                   /* credited at the first drop: it only picks */
            g_old_prepaid[slot] = 1;
        }
        return result;
    }
    credited_set(&g_old_item, kind, x, y, when);
    old_strip(&OLD1, array, slot, 0);                           /* its own pick (callback 42) takes the mushroom */
    g_old_prepaid[slot] = 1;
    for (i = 0; i < AC_MAX; ++i) {
        unsigned char *r = old_record(&OLD1, array, i);
        if (i != slot && vv1_collector(r) && *(const int *)(r + 0x3C) == 0x13) {
            int dx, dy;
            spread(k++, &dx, &dy);
            old_run(&OLD1, 0x444500u, array, i, x + 25 + dx, y + 30 + dy);
        }
    }
    for (i = 0; i < AC_MAX; ++i) {
        if (i == slot || vv1_collector(old_record(&OLD1, array, i))) {
            credited_add(&g_old_item, i);
            ((tc2_fn)OLD1.dispatch)(array, NULL, i, callback);
        }
    }
    return result;
}

/* A New Home, asked by "VVFP Collectibles Stay Collected.dll" when a villager picks the mushroom (that companion pays
   at the pick): 1 when the drop that sent this child already credited it, else 0.  Asked once a trip: the answer is used
   up, so a later pick no drop sent it on (a Custom Island Event's "Picking a mushroom") is paid.  That companion also
   asks as each new trip's job runs, which drops a mark left by a trip cut short.  The pick has set the end time to 1
   by then, so the mushroom is known by its kind and place. */
int __stdcall VvfpAllChildrenCollectPaid(void *villagers, int slot) {
    const unsigned char *world;
    if (!g_installed || g_game != 1 || villagers == NULL || slot < 0 || slot >= AC_MAX) {
        return 0;
    }
    if (!g_old_prepaid[slot]) {
        return 0;
    }
    g_old_prepaid[slot] = 0;
    world = *(unsigned char *const *)((const unsigned char *)villagers + 0x3E010);
    return world != NULL && g_old_item.id != -1 && g_old_item.id == *(const int *)(world + 0xACB0)
           && g_old_item.x == *(const int *)(world + 0xACA4) && g_old_item.y == *(const int *)(world + 0xACA8)
           && credited_has(&g_old_item, slot);
}

/* The Lost Children: the drop's tests (0x4308D0) and the grab's (alive). */
static int vv2_collector(const unsigned char *r) {
    return r[0x30] == 1 && *(const int *)(r + 0x52C) > 0 && *(const int *)(r + 0x558) == 0
           && *(const int *)(r + 0x540) == 0 && *(const int *)(r + 0x530) < AC_CHILD_AGE;
}

static int vv2_job(unsigned char *array, int slot, UINT_PTR job, int mushroom) {
    unsigned char *item = *(unsigned char **)(array + 0xE574F4u);
    int result, i, k = 0, kind, callback, x, y, when;
    if (item == NULL || item[0] == 0 || slot < 0 || slot >= AC_MAX
        || (*(const int *)(item + 0x28) >= 0x30) != mushroom) {
        return ((tc1_fn)job)(array, NULL, slot);
    }
    kind = *(const int *)(item + 0x28);
    x = *(const int *)(item + 4);
    y = *(const int *)(item + 8);
    when = *(const int *)(item + 0x24);                         /* its end time, fixed while it is up */
    callback = !mushroom ? 41 : kind == 0x30 ? 39 : 40;
    result = ((tc1_fn)job)(array, NULL, slot);
    if (g_old_item.id == kind && g_old_item.x == x && g_old_item.y == y && g_old_item.when == when) {
        if (credited_has(&g_old_item, slot)) {
            old_strip(&OLD2, array, slot, 0);                   /* credited at the first drop: it only picks */
        }
        return result;
    }
    credited_set(&g_old_item, kind, x, y, when);
    old_strip(&OLD2, array, slot, 0);                           /* its own pick (0x3E / 0x3F) takes the item */
    for (i = 0; i < AC_MAX; ++i) {
        unsigned char *r = old_record(&OLD2, array, i);
        if (i != slot && vv2_collector(r) && *(const int *)(r + 0x44) == 0x1A) {
            int dx, dy;
            spread(k++, &dx, &dy);
            old_run(&OLD2, job, array, i, x + 20 + dx, y + 10 + dy);
        }
    }
    for (i = 0; i < AC_MAX; ++i) {
        unsigned char *r = old_record(&OLD2, array, i);
        if (i == slot || vv2_collector(r)) {
            int carried = *(int *)(r + 0x44);
            credited_add(&g_old_item, i);
            *(int *)(r + 0x44) = kind + 0x1E;
            ((tc2_fn)OLD2.dispatch)(array, NULL, i, callback);
            *(int *)(r + 0x44) = carried;
        }
    }
    return result;
}

static int __fastcall vv2_mushroom_job(void *self, void *edx, int slot) {
    (void)edx;
    return vv2_job((unsigned char *)self, slot, 0x45BCA0u, 1);
}

static int __fastcall vv2_collectible_job(void *self, void *edx, int slot) {
    (void)edx;
    return vv2_job((unsigned char *)self, slot, 0x45BF10u, 0);
}

/* ---- The Secret City, The Tree of Life, New Believers ---------------------------------------------------------- */

typedef struct kind_range {
    int first, last, area, action;      /* area -1: the award has no place test */
} kind_range;

typedef struct new_game {
    UINT_PTR dispatcher, vtable, manager, remove, act, walk, start, point, area_at, map;
    int slots;
    unsigned int stride, records_from;
    unsigned int in_use, held, health, age, nursing, carried, action, x, y;
    int adult_dx, adult_dy;              /* an adult's feet from its record's point */
    kind_range kinds[3];
} new_game;

static const new_game NEW3 = {
    0x42D2E0u, 0x482938u, 0x58F428u, 0x42D520u, 0x455570u, 0x4611B0u, 0x461BF0u, 0x4202F0u, 0x4205B0u, 0x4B8700u,
    2, 0x1F8Cu, 0x14u, 0xF10u, 0xF12u, 0xE78u, 0xDC4u, 0xE8Cu, 0xF20u, 0xF24u, 0xEE0u, 0xEE4u, 20, 55,
    { { 0x34, 0x63, 0x19, 0x30 }, { 0x64, 0x66, 0x0E, 0x2F }, { 0, -1, 0, 0 } },
};
static const new_game NEW4 = {
    0x4131A0u, 0x48C4D8u, 0x4CC838u, 0x4138C0u, 0x45DEC0u, 0x469050u, 0x46A030u, 0x46C660u, 0x46C3F0u, 0x6C4658u,
    2, 0x2E3Cu, 0x44u, 0x1CC4u, 0x1CC5u, 0x1C40u, 0x1B8Cu, 0x1C4Cu, 0x1CDCu, 0x1CE0u, 0x1C94u, 0x1C98u, 20, 55,
    { { 0x46, 0x75, -1, 0x1F }, { 0x76, 0x78, 0x08, 0x1E }, { 0, -1, 0, 0 } },
};
static const new_game NEW5 = {
    0x413660u, 0x4974F8u, 0x4DBFC8u, 0x413CE0u, 0x465580u, 0x4745A0u, 0x473590u, 0x477B90u, 0x477840u, 0x718EE8u,
    0x3E, 0x2F44u, 0x48u, 0x1CD4u, 0x1CD5u, 0x1C40u, 0x1B8Cu, 0x1C4Cu, 0x1D0Cu, 0x1D10u, 0x1C98u, 0x1C9Cu, 0, 0,
    { { 0x50, 0x67, 0x0D, 0x24 }, { 0x68, 0x7F, 0x36, 0x24 }, { 0x80, 0x82, 0x05, 0x23 } },
};

static const new_game *g_new;
static UINT_PTR g_prev[3];               /* what the vtable held: vf0, vf1, vf2 */
static unsigned char g_prev_bytes[3][4];
static unsigned char *g_records;
static int g_count;

static void *g_dropping;                 /* the child the dispatcher is asked about, else NULL */
static int g_hit_slot, g_hit_id, g_hit_x, g_hit_y, g_hit_when;

#define AC_SLOTS 0x3E                    /* the most item slots a manager has (New Believers) */

static int g_run[AC_MAX];                /* the id each credited child's cosmetic job carries; -1 none */
static int g_paid[AC_MAX];               /* the id of a load the drop already credited; -1 none */
static int g_claim[AC_MAX];              /* a credited child dropped on that item: its id until it picks; -1 none */
static credited g_items[AC_SLOTS];       /* the items a drop credited, by slot */

static unsigned char g_stand_in[0x3000]; /* the adult whose feet stand in the delivery area */

static int new_index(const void *villager) {
    UINT_PTR at = (UINT_PTR)villager, base = (UINT_PTR)g_records;
    if (g_records == NULL || at < base || (at - base) % g_new->stride != 0) {
        return -1;
    }
    if ((at - base) / g_new->stride >= (UINT_PTR)g_count) {
        return -1;
    }
    return (int)((at - base) / g_new->stride);
}

static unsigned char *new_record(int i) {
    return g_records + (size_t)i * g_new->stride;
}

/* 1 while slot s still holds the credited item: up, its id, its end time (+8, fixed while it is up) and its place. */
static int slot_holds(int s, const credited *c) {
    const unsigned char *at = (const unsigned char *)g_new->manager + 4 + 0x1C * s;
    return c->id != -1 && at[0] != 0 && *(const int *)(at + 4) == c->id && *(const int *)(at + 8) == c->when
           && *(const int *)(at + 0xC) == c->x && *(const int *)(at + 0x10) == c->y;
}

static int new_collector(const unsigned char *r) {
    const new_game *g = g_new;
    if (r[g->in_use] == 0 || r[g->held] != 0 || *(const int *)(r + g->health) <= 0
        || *(const int *)(r + g->age) >= AC_CHILD_AGE || *(const int *)(r + g->nursing) != 0) {
        return 0;
    }
    if (g == &NEW5) {
        return r[0x1CEC] == 0 && r[0x1CE1] == 0;              /* not a Heathen, not on the stretcher */
    }
    if (g == &NEW4) {
        return r[0x1CC7] == 0;                                 /* not a body */
    }
    return 1;
}

static const kind_range *new_kind(int id) {
    int k;
    for (k = 0; k < 3; ++k) {
        if (id >= g_new->kinds[k].first && id <= g_new->kinds[k].last) {
            return &g_new->kinds[k];
        }
    }
    return NULL;
}

/* A point of the item's delivery area, as the game's own walk there picks one (and its award reads it); 0 none. */
static int delivery_point(const kind_range *kind, int *px, int *py) {
    int tries;
    if (kind->area < 0) {
        *px = g_hit_x;
        *py = g_hit_y;
        return 1;
    }
    for (tries = 0; tries < AC_TRIES; ++tries) {
        int point[2] = { 0, 0 };
        if (g_new == &NEW5) {
            ((tc4_fn)g_new->point)((void *)g_new->map, NULL, (int)(UINT_PTR)point, kind->area, 0, 0);
        } else if (g_new == &NEW4) {
            ((tc3_fn)g_new->point)((void *)g_new->map, NULL, (int)(UINT_PTR)point, kind->area, 0);
        } else {
            ((tc2_fn)g_new->point)((void *)g_new->map, NULL, (int)(UINT_PTR)point, kind->area);
        }
        if ((point[0] != 0 || point[1] != 0)
            && ((tc2_fn)g_new->area_at)((void *)g_new->map, NULL, point[0], point[1]) == kind->area) {
            *px = point[0];
            *py = point[1];
            return 1;
        }
    }
    return 0;
}

/* One credit: the game's own award, for the stand-in standing on the delivery point. */
static void credit(int id, int px, int py) {
    const new_game *g = g_new;
    memset(g_stand_in, 0, sizeof g_stand_in);
    *(int *)(g_stand_in + g->age) = AC_CHILD_AGE;
    *(int *)(g_stand_in + g->x) = px - g->adult_dx;
    *(int *)(g_stand_in + g->y) = py - g->adult_dy;
    ((vf1_fn)g_prev[1])((void *)g->manager, NULL, g_stand_in, id);
}

static void new_run(unsigned char *r, const kind_range *kind, int id, int x, int y) {
    const new_game *g = g_new;
    int param = id;
    ((tc2_fn)g->act)(r, NULL, kind->action, (int)(UINT_PTR)&param);
    ((tc4_fn)g->walk)(r, NULL, x, y, AC_SPEED, 1);
    if (g == &NEW3) {
        ((tc1_fn)g->start)(r, NULL, (int)(UINT_PTR)r);
    } else {
        ((tc0_fn)g->start)(r, NULL);
    }
}

/* The drop handler's call of the item dispatcher: thiscall (registry, villager), ret 4; al: an item took it. */
static int __fastcall new_drop(void *registry, void *edx, int villager) {
    unsigned char *child = (unsigned char *)(UINT_PTR)villager;
    const kind_range *kind;
    credited *c;
    int result, dropped, i, k = 0, id, px, py, credits;
    (void)edx;
    g_dropping = child;
    g_hit_slot = -1;
    result = ((tc1_fn)g_new->dispatcher)(registry, NULL, villager);
    g_dropping = NULL;
    dropped = new_index(child);
    if ((result & 0xFF) != 0 && dropped >= 0) {
        g_run[dropped] = -1;                                   /* the game gave it a new job: not a run any more */
        g_claim[dropped] = -1;
    }
    if ((result & 0xFF) == 0 || g_hit_slot < 0 || g_hit_slot >= AC_SLOTS || dropped < 0
        || *(const int *)(child + g_new->age) >= AC_CHILD_AGE) {
        return result;
    }
    id = g_hit_id;
    kind = new_kind(id);
    if (kind == NULL || *(const int *)(child + g_new->action) != kind->action) {
        return result;                                         /* The Tree of Life's stew quest */
    }
    c = &g_items[g_hit_slot];
    if (c->id == id && c->x == g_hit_x && c->y == g_hit_y && c->when == g_hit_when && slot_holds(g_hit_slot, c)) {
        if (credited_has(c, dropped)) {
            g_claim[dropped] = id;                             /* credited already: its own pick, its load unpaid */
        }
        return result;
    }
    if (!delivery_point(kind, &px, &py)) {
        return result;                                         /* no place: the game's own */
    }
    credited_set(c, id, g_hit_x, g_hit_y, g_hit_when);
    credited_add(c, dropped);
    g_claim[dropped] = id;
    credits = 1;
    for (i = 0; i < g_count; ++i) {
        unsigned char *r = new_record(i);
        if (i != dropped && new_collector(r)) {
            ++credits;
            credited_add(c, i);
            if (*(const int *)(r + g_new->carried) == -1) {
                int dx, dy;
                g_run[i] = id;
                spread(k++, &dx, &dy);
                new_run(r, kind, id, g_hit_x + dx, g_hit_y + dy);
            }
        }
    }
    while (credits-- > 0) {
        credit(id, px, py);
    }
    return result;
}

/* vf0, the pickup: a run's cosmetic pick removes nothing; the game's own pick by a credited child dropped on that
   item, or of a credited item by a child it credited, marks the load paid -- unless the game's pickup took another
   item (its own was gone; the stock pickup takes the nearest of the kind), which is the game's own load. */
static char __fastcall new_pick(void *mgr, void *edx, void *villager, int id) {
    int i = new_index(villager), s, n = g_new->slots < AC_SLOTS ? g_new->slots : AC_SLOTS;
    unsigned char held[AC_SLOTS], up[AC_SLOTS];
    char result;
    (void)edx;
    if (i >= 0) {
        g_paid[i] = g_claim[i] == id ? id : -1;                /* its item may be gone already (the cheat) */
        g_claim[i] = -1;
        if (g_run[i] != -1) {
            if (g_run[i] == id) {
                return 1;
            }
            g_run[i] = -1;
        }
    }
    for (s = 0; s < n; ++s) {
        held[s] = (unsigned char)(g_items[s].id == id && slot_holds(s, &g_items[s]));
        up[s] = ((const unsigned char *)mgr)[4 + 0x1C * s];
    }
    result = ((vf0_fn)g_prev[0])(mgr, NULL, villager, id);
    for (s = 0; s < n; ++s) {
        if (up[s] && ((const unsigned char *)mgr)[4 + 0x1C * s] == 0 && !held[s] && i >= 0) {
            g_paid[i] = -1;                                    /* it took another item: the game's own load */
        }
    }
    for (s = 0; s < n; ++s) {
        if (held[s] && !slot_holds(s, &g_items[s])) {
            if (i >= 0 && credited_has(&g_items[s], i)) {
                g_paid[i] = id;
            }
            g_items[s].id = -1;
        }
    }
    return result;
}

/* vf1, the award: a run's delivery (or dropped load), or a load the drop already credited, credits nothing. */
static void __fastcall new_award(void *mgr, void *edx, void *villager, int id) {
    int i = new_index(villager);
    (void)edx;
    if (i >= 0 && (g_run[i] == id || g_paid[i] == id)) {
        g_run[i] = -1;
        g_paid[i] = -1;
        return;
    }
    ((vf1_fn)g_prev[1])(mgr, NULL, villager, id);
}

/* vf2, the drop's hit test: while the dispatcher is asked about a drop, the slot it took: the one whose reservation
   it stamped, else (no stamp) the first within reach, as the hit test looks. */
static int __fastcall new_hit(void *mgr, void *edx, void *villager, int x, int y) {
    int stamp[AC_SLOTS][2];
    int s, n = g_new->slots < AC_SLOTS ? g_new->slots : AC_SLOTS, result;
    const unsigned char *items = (const unsigned char *)mgr + 4;
    (void)edx;
    for (s = 0; s < n; ++s) {
        stamp[s][0] = *(const int *)(items + 0x1C * s + 0x14);
        stamp[s][1] = *(const int *)(items + 0x1C * s + 0x18);
    }
    result = ((vf2_fn)g_prev[2])(mgr, NULL, villager, x, y);
    if (villager == g_dropping && result != -1 && g_hit_slot < 0) {
        int fallback = -1;
        for (s = 0; s < n; ++s) {
            const unsigned char *at = items + 0x1C * s;
            int dx = x - *(const int *)(at + 0xC), dy = y - *(const int *)(at + 0x10);
            if (at[0] == 0 || *(const int *)(at + 4) != result || dx * dx + dy * dy >= AC_REACH) {
                continue;
            }
            if (*(const int *)(at + 0x14) != stamp[s][0] || *(const int *)(at + 0x18) != stamp[s][1]) {
                g_hit_slot = s;
                break;
            }
            if (fallback < 0) {
                fallback = s;
            }
        }
        if (g_hit_slot < 0) {
            g_hit_slot = fallback;
        }
        if (g_hit_slot >= 0) {
            const unsigned char *at = items + 0x1C * g_hit_slot;
            g_hit_id = result;
            g_hit_when = *(const int *)(at + 8);
            g_hit_x = *(const int *)(at + 0xC);
            g_hit_y = *(const int *)(at + 0x10);
        }
    }
    return result;
}

/* ---- install --------------------------------------------------------------------------------------------------- */

/* Every pinned routine is only called, never written.  Its stock first bytes, or another row's jump at its entry
   (A New Home's school lessons and The Lost Children's teaching and hospital rows put one at the job-step
   dispatcher, handle their own callbacks and run the rest as stock) followed by the stock bytes after it. */
static int pins_hold(const ac_pin *pins, int n) {
    int i;
    for (i = 0; i < n; ++i) {
        if (vvfp_site_holds(pins[i].va, pins[i].bytes, AC_PIN_BYTES)) {
            continue;
        }
        if (!vvfp_site_holds(pins[i].va + 5, pins[i].bytes + 5, AC_PIN_BYTES - 5)
            || *(const unsigned char *)(UINT_PTR)pins[i].va != 0xE9) {
            return 0;
        }
    }
    return 1;
}

/* A vtable entry this companion may stand in front of: the stock routine, or one outside the game's image (another
   companion's, which is called in turn). */
static int entry_ok(UINT_PTR value, UINT_PTR stock) {
    return value == stock || value >= 0x01000000u;
}

static int install_new(const new_game *g, const ac_pin *pins, int n, const unsigned char *site_stock,
                       unsigned int site) {
    static const UINT_PTR STOCK_ENTRY[6][3] = {
        { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 },
        { 0x42D5E0u, 0x42DEB0u, 0x42DDB0u }, { 0x4139A0u, 0x414410u, 0x413A20u }, { 0x413DC0u, 0x4146B0u, 0x413E40u },
    };
    static const void *MINE[3] = { (const void *)new_pick, (const void *)new_award, (const void *)new_hit };
    vvfp_site_write sites[4];
    unsigned int rva, slots;
    int e;
    if (!pins_hold(pins, n) || !vvfp_site_holds(g->vtable, (const unsigned char *)g->vtable, 12)) {
        return 0;
    }
    for (e = 0; e < 3; ++e) {
        UINT_PTR value = ((const UINT_PTR *)g->vtable)[e];
        UINT_PTR mine = (UINT_PTR)MINE[e];
        if (!entry_ok(value, STOCK_ENTRY[g_game][e])) {
            return 0;
        }
        g_prev[e] = value;
        memcpy(g_prev_bytes[e], &value, 4);
        vvfp_site_bytes(&sites[e], (unsigned int)(g->vtable + 4u * (unsigned int)e), 4, g_prev_bytes[e],
                        (const unsigned char *)&mine);
    }
    vvfp_site_branch(&sites[3], site, 5, site_stock, 0xE8, (const void *)new_drop);
    if (g == &NEW3) {
        vv3_villager_table((const unsigned char *)(UINT_PTR)0x400000u, &rva, &slots);
    } else if (g == &NEW4) {
        vv4_villager_table((const unsigned char *)(UINT_PTR)0x400000u, &rva, &slots);
    } else {
        vv5_villager_table((const unsigned char *)(UINT_PTR)0x400000u, &rva, &slots);
    }
    g_records = (unsigned char *)(UINT_PTR)(0x400000u + rva + g->records_from);
    g_count = (int)(slots < AC_MAX ? slots : AC_MAX);
    g_new = g;
    for (e = 0; e < AC_MAX; ++e) {
        g_run[e] = -1;
        g_paid[e] = -1;
        g_claim[e] = -1;
    }
    for (e = 0; e < AC_SLOTS; ++e) {
        g_items[e].id = -1;
    }
    if (!vvfp_install_sites(sites, 4)) {
        g_new = NULL;
        g_records = NULL;
        return 0;
    }
    return 1;
}

static int install_old(int game) {
    vvfp_site_write sites[2];
    if (game == 1) {
        if (!pins_hold(AC_PINS_1, (int)(sizeof AC_PINS_1 / sizeof AC_PINS_1[0]))) {
            return 0;
        }
        vvfp_site_branch(&sites[0], 0x4251CCu, 5, AC_SITE_1_0, 0xE8, (const void *)vv1_job);
        return vvfp_install_sites(sites, 1);
    }
    if (!pins_hold(AC_PINS_2, (int)(sizeof AC_PINS_2 / sizeof AC_PINS_2[0]))) {
        return 0;
    }
    vvfp_site_branch(&sites[0], 0x430CC9u, 5, AC_SITE_2_0, 0xE8, (const void *)vv2_mushroom_job);
    vvfp_site_branch(&sites[1], 0x430D0Au, 5, AC_SITE_2_1, 0xE8, (const void *)vv2_collectible_job);
    return vvfp_install_sites(sites, 2);
}

/* 1 when the drop sites are taken over (for the tests' emulation), else 0. */
int __stdcall VvfpAllChildrenCollectInstalled(void) {
    return g_installed;
}

/* Called once by VVFP More Companions.dll (the third word) before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    int ok;
    (void)shipped;
    if (g_installed || game < 1 || game > 5) {
        return;
    }
    g_game = game;
    if (game <= 2) {
        ok = install_old(game);
    } else if (game == 3) {
        ok = install_new(&NEW3, AC_PINS_3, (int)(sizeof AC_PINS_3 / sizeof AC_PINS_3[0]), AC_SITE_3_0, 0x46991Au);
    } else if (game == 4) {
        ok = install_new(&NEW4, AC_PINS_4, (int)(sizeof AC_PINS_4 / sizeof AC_PINS_4[0]), AC_SITE_4_0, 0x441024u);
    } else {
        ok = install_new(&NEW5, AC_PINS_5, (int)(sizeof AC_PINS_5 / sizeof AC_PINS_5[0]), AC_SITE_5_0, 0x4441C9u);
    }
    if (ok) {
        g_installed = 1;
    } else {
        g_game = 0;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
