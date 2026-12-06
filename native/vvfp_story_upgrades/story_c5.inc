/* Custom Island Event: New Believers.  Included by vvfp_story_upgrades.c.

   Every address below was traced in the stock executable and is identical in
   the three renders (docs/story-cheat-upgrades.md).  The villager manager is
   0x554148; record i at 0x554190 + i*0x2F44, 150 records -- or, with 256
   Villagers (Experimental), 0x800000 and 256 records: both are read from the
   executable (native/shared/vv5_villager_table.h), so this one DLL serves
   either build.  A Heathen is a record with the faction byte +0x1CEC set.

   DELIVERY.  The island-event selector 0x418870 has chosen at 0x41895B (the
   Pick Island Event site, after the Origins Barrel stub and the stock
   Chutes override): with a custom event armed, the changes are made and the
   presenter is handed the custom event object (story_objects.inc, a copy of
   Blessings Day's simple-event vtable 0x49762C).  Its strings are ids 0x3AD
   / 0x3AE, string-table slots (0x5240A8) the game leaves empty and no code
   names. */

#include "../shared/vv5_villager_table.h"

static unsigned int c5_table_manager;
static int c5_table_count;

/* The manager and its slot count, as the executable names them; read once.
   The image is not relocatable, so its base is 0x400000. */
static void c5_locate(void) {
    unsigned int rva, slots;
    if (c5_table_manager != 0) {
        return;
    }
    vv5_villager_table((const unsigned char *)(uintptr_t)0x400000u, &rva, &slots);
    c5_table_count = (int)slots;
    c5_table_manager = 0x400000u + rva;
}

static unsigned int c5_manager(void) {
    c5_locate();
    return c5_table_manager;
}

static int c5_count(void) {
    c5_locate();
    return c5_table_count;
}

#define C5_MANAGER c5_manager()
#define C5_RECORDS (c5_manager() + 0x48u)
#define C5_STRIDE 0x2F44u
#define C5_COUNT c5_count()
/* The adapter's record count at compile time: the stock table.  The adapter
   handed out at run time (c5_adapter) carries the executable's own count. */
#define C5_STOCK_COUNT 150
#define C5_FOOD 0x51D34Cu
#define C5_TECH 0x51D5F8u
#define C5_TITLE_ID 0x3AD
#define C5_BODY_ID 0x3AE
#define C5_STRING_TABLE 0x5240A8u

static unsigned char *c5_record(int index) {
    if (index < 0 || index >= C5_COUNT) {
        return NULL;
    }
    return (unsigned char *)(uintptr_t)(C5_RECORDS + (unsigned int)index * C5_STRIDE);
}

/* Active, health above 0, not a Reanimate spirit (+0x1CE1, which 0x466170
   excludes too). */
static int c5_listed(const unsigned char *r) {
    return r[0x1CD4] != 0 && *(const int *)(r + 0x1C40) > 0 && r[0x1CE1] == 0;
}

static int c5_heathen(const unsigned char *r) {
    return r[0x1CEC] != 0;
}

/* The Heathens of the game's own puzzles (roles 0xC..0x11, the Heathen
   Mommy among them) keep their faction: the puzzles depend on them. */
static int c5_puzzle_heathen(const unsigned char *r) {
    int role = *(const int *)(r + 0x1CFC);
    return role >= 0xC && role <= 0x11;
}

static int c5_demand(void) {
    int i;
    int n = 0;
    for (i = 0; i < C5_COUNT; ++i) {
        unsigned char *r = c5_record(i);
        if (r[0x1CD4] != 0) {
            ++n;
            if (*(int *)(r + 0x1C4C) != 0) {
                n += *(int *)(r + 0x1C50);
            }
        }
    }
    return n;
}

static int cg_guardians_on(void);   /* story_graph.inc: Guardians of Isola Rewrite on */

static const char *c5_arm_refusal(void) {
    int i;
    for (i = 0; i < C5_COUNT; ++i) {
        unsigned char *r = c5_record(i);
        if (c5_listed(r) && !c5_heathen(r) && *(int *)(r + 0x1B8C) >= 0x118) {
            return NULL;
        }
    }
    /* With Guardians of Isola Rewrite: "a living adult tribe member" (the owner, 2026-11-22). */
    return ce_empty_refusal(5, cg_guardians_on()
        ? "A question needs a living adult tribe member in the village to ask it. Untick \"Ask a question with two choices\" to send this event anyway."
        : "A question needs a living adult believer in the village to ask it. Untick \"Ask a question with two choices\" to send this event anyway.");
}

/* The game's own room predicate 0x472BD0 (believers below the mode's cap,
   the housing gates) and the physical records (150, or 256). */
static int c5_room(void) {
    return (TC0(0x472BD0u, C5_MANAGER) & 0xFF) != 0 && c5_demand() < C5_COUNT;
}

static const ce_adapter C5_ADAPTER;
static const ce_adapter *c5_adapter(void);

/* 0x471E20 (thiscall on the manager: lineage, skill, value, sex, age; ret
   0x14) -- the believer creator the Barrel, Chutes and News From Another
   Tribe use (lineage 1, as they pass it); sex 0 male, 1 female.  A new
   Heathen comes from the game's one Heathen creator 0x46FD20 (ret 0x24),
   called exactly as Barrel O' Babies! (heathens) calls it (0x4152B0):
   lineage 1, no starting skill, sex, age, no camp flags, an ordinary
   Heathen (status 0), faith -55 -- each only while the room predicate says
   there is room, as that event rations its babies. */
static int c5_spawn(const ce_spawn *s) {
    int index;
    int sex = s->sex == STORY_SEX_MALE ? 0 : 1;
    if (!c5_room()) {
        return -1;
    }
    if (s->faction == 1) {
        index = TC9(0x46FD20u, C5_MANAGER, 1, 0, 0, sex, s->age, 0, 0, 0, -55);
    } else {
        index = TC5(0x471E20u, C5_MANAGER, 1, 0, 0, sex, s->age);
    }
    if (index < 0 || index >= C5_COUNT) {
        return -1;
    }
    ce_apply_spawn_record(c5_adapter(), c5_record(index), s);
    return index;
}

/* The game's own death: the activity stops (0x473440), then SetHealth
   0x4758B0 (thiscall on the health block +0x1C34: 0, cause; ret 8), which
   writes health 0 and the cause.  The cause is -1, "Unknown causes", what the
   other games' stock island-event deaths record -- not 2, Old age (the
   owner saw a ten-year-old "die of old age" from an event's Dies). */
static int c5_kill(int index) {
    unsigned char *r = c5_record(index);
    TC0(0x473440u, r);
    TC2(0x4758B0u, r + 0x1C34, 0, -1);
    return 1;
}

/* Health through SetHealth (value, cause -1, as c5_revive writes it); a
   living villager's activity goes on. */
static void c5_set_health(int index, int health) {
    TC2(0x4758B0u, c5_record(index) + 0x1C34, health, -1);
}

/* Disappearance is the game's own removal of a record without a body: the
   presence byte +0x1CD4 cleared, as the stock code clears it for a living
   villager it takes away (0x420142, 0x46723E) and for a body it removes
   (0x473F8F).  The activity stops first (0x473440, as the death does), and
   the selection is dropped when it is this villager, as the body's removal
   does (0x473F7A: 0x4653D0 is "is selected", 0x470800 clears it). */
static int c5_vanish(int index) {
    unsigned char *r = c5_record(index);
    TC0(0x473440u, r);
    if ((TC0(0x4653D0u, r) & 0xFF) != 0) {
        TC0(0x470800u, C5_MANAGER);
    }
    r[0x1CD4] = 0;
    return 1;
}

/* Sick is the byte +0x1C48, as Missing Kids (0x4161FA) writes it; the game
   clears it on Heathens every tick, so a Heathen is refused. */
static int c5_sicken(int index) {
    unsigned char *r = c5_record(index);
    if (c5_heathen(r)) {
        return ce_because(CE_WHY_HEATHEN);
    }
    r[0x1C48] = 1;
    return 1;
}

/* A pregnancy through the conception routine 0x465E00 (thiscall on the
   carrier: father attribute, skill, value, father's name, head, body,
   force; ret 0x1C) with force = 1, which writes every pregnancy field
   without its own room check, Babies Made and log, so the litter can be the
   chosen one: the litter set (each baby only while there is room), Babies
   Made [0x51D360] += babies as force = 0 adds it, and the parentage log as
   the routine's own trampoline writes it.  An unknown father is "Unknown"
   with the carrier's own head and body.  There is no sex, age or faith
   check in the conception or the delivery (0x4730AF): a man carries as the
   Heathen Mommy's male mother does, and a Heathen carries as the Heathen
   Mommy does -- the life tick skips every Heathen (0x472CB7), so the birth
   waits until they are a believer again, then comes as usual.  A Heathen
   carrier is not one of the village's statistics (the owner: Heathens never
   count), so their babies are not counted as made. */
static int c5_conceive(int index, int litter, int father, ce_result *result) {
    unsigned char *r = c5_record(index);
    unsigned char *f = father >= 0 ? c5_record(father) : NULL;
    const unsigned char *source = f != NULL ? f : r;
    int twins = *(volatile int *)(uintptr_t)0x51D380u;
    int triplets = *(volatile int *)(uintptr_t)0x51D384u;
    int babies;
    if (*(int *)(r + 0x1C4C) != 0) {
        ce_refuse(result, CE_WHY_EXPECTING);
        return 0;
    }
    if (!c5_room()) {
        result->no_room_babies += litter;
        return 0;
    }
    TC7(0x465E00u, r, *(int *)(source + 0x1B98), 0, 0,
        (int)(uintptr_t)(f != NULL ? (const char *)(f + 0x1B9C) : "Unknown"),
        *(int *)(source + 0x1BB8), *(int *)(source + 0x1BBC), 1);
    /* The routine marks the pregnancy with the carrier's processed age
       (+0x1C3C); a newborn carrier's is 0, which reads as "not expecting",
       so 1 then, as A New Home's conception does for its own. */
    if (*(int *)(r + 0x1C4C) == 0) {
        *(int *)(r + 0x1C4C) = 1;
    }
    /* The routine rolls twins and triplets whatever `force` says and counts
       them as it rolls them (Twins Birthed [0x51D380] at 0x465F2D, Triplets
       Birthed [0x51D384] at 0x465F1A, the statistics row's Heathen guard
       deciding for a Heathen carrier): what it counted is taken back and the
       chosen litter counted once, as a natural one is -- for a believer. */
    *(volatile int *)(uintptr_t)0x51D380u = twins;
    *(volatile int *)(uintptr_t)0x51D384u = triplets;
    *(int *)(r + 0x1C50) = 1;
    babies = 1;
    while (babies < litter && c5_room()) {
        ++babies;
        *(int *)(r + 0x1C50) = babies;
    }
    result->no_room_babies += litter - babies;
    if (!c5_heathen(r)) {
        if (babies == 2) {
            ++*(int *)(uintptr_t)0x51D380u;
        } else if (babies == 3) {
            ++*(int *)(uintptr_t)0x51D384u;
        }
        *(int *)(uintptr_t)0x51D360u += babies;
    }
    story_log_conception(5, (const void *)(uintptr_t)C5_MANAGER, r, f);
    return babies;
}

static const char *const C5_STATUSES[] = {
    "Becomes a believer", "Becomes a Heathen",
    "Heathen: blue", "Heathen: orange (aggressive)", "Heathen: red (scary)",
    "Heathen: purple", "Heathen: Chief", "Heathen: the Heathen Mommy",
};
#define C5_STATUS_COUNT ((int)(sizeof C5_STATUSES / sizeof C5_STATUSES[0]))

/* What a conversion to a believer counts (owner, 2026-10-02: the Maker's
   faction changes are not the player's conversions and must not count).
   Emulated on the stock code and the full catalog render, 0x4668B0 writes
   exactly two things outside the record that are not the screen's: the
   trophy table 0x4DB358 (0x413450 adds 1 to "A Heathen's Prerogative" 0x13,
   3 to earn, and "If You Can't Beat 'Em..." 0x14, 10 to earn; earning one
   sets its byte, stamps it, queues the "Trophy earned" popup at +0x318 and
   adds to the Over-Achiever / Unachievable trophies 0x40 / 0x41) and the
   patcher's Heathens Converted total 0x51D3A4 (build_statistics_features.py
   conversion_stat_va, its detour on 0x4668B0's entry).  Both are memory
   only -- the table reaches a file only inside the slot's save, the popup
   is drawn by a later frame, the total is exported later -- so the whole
   table and the total are put back on this same game thread before
   anything can read them.  To a Heathen (0x4669E0) and the Heathen creator
   write neither (emulated), so they need nothing. */
#define C5_TROPHIES 0x4DB358u
#define C5_TROPHY_BYTES 0x428          /* 66 entries of 12, the popup queue, its timer */
#define C5_HEATHENS_CONVERTED 0x51D3A4u

static void c5_convert_uncounted(unsigned char *r) {
    unsigned char trophies[C5_TROPHY_BYTES];
    int converted = *(volatile int *)(uintptr_t)C5_HEATHENS_CONVERTED;
    memcpy(trophies, (const void *)(uintptr_t)C5_TROPHIES, sizeof trophies);
    TC0(0x4668B0u, r);
    memcpy((void *)(uintptr_t)C5_TROPHIES, trophies, sizeof trophies);
    *(volatile int *)(uintptr_t)C5_HEATHENS_CONVERTED = converted;
}

/* The game's own conversions -- 0x4668B0 to a believer (what SetFaith
   0x467F90 calls when faith rises above 0; The Defector) and 0x4669E0 to a
   Heathen (when it falls to 0 or below; The Mask) -- with the faith they
   leave (+0x1CF0: 55, the floor SetFaith gives a convert; -10, The Mask's).
   Neither touches a pregnancy (+0x1C4C, the litter, the father): a carrier
   keeps the baby as a Heathen and gives birth once a believer again (the
   owner: "They would not lose their babies or any status, they would just
   never give birth until converted").

   2..7 are the Heathen types the game draws (the mask's art, 0x4728C6, and
   its jump table 0x472B60): the role +0x1CFC 0xC purple, 0xD the Chief, 0x11
   the Heathen Mommy; any other role by the kind bytes the Heathen AI reads,
   +0x1CED orange ("an aggressive heathen"), +0x1CEE red ("a scary
   heathen"), neither blue.  A believer becomes a Heathen first (as
   "Becomes a Heathen").  The puzzles' roles are offered too -- the owner,
   for the Chief, the purple Heathens and the Heathen Mommy: "Yes, this
   involves a risk but I don't care. if people want to do it let them." */
static int c5_set_status(int index, int status) {
    static const struct {
        int role;
        unsigned char orange;
        unsigned char red;
    } TYPES[6] = {
        { 0, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 }, { 0xC, 0, 0 }, { 0xD, 0, 0 }, { 0x11, 0, 0 },
    };
    unsigned char *r = c5_record(index);
    if (status == 0) {
        if (c5_heathen(r)) {
            c5_convert_uncounted(r);
            *(int *)(r + 0x1CF0) = 55;
        }
        return !c5_heathen(r);
    }
    if (status < 1 || status >= C5_STATUS_COUNT) {
        return 0;
    }
    if (!c5_heathen(r)) {
        TC0(0x4669E0u, r);
        *(int *)(r + 0x1CF0) = -10;
    }
    if (status >= 2) {
        *(int *)(r + 0x1CFC) = TYPES[status - 2].role;
        r[0x1CED] = TYPES[status - 2].orange;
        r[0x1CEE] = TYPES[status - 2].red;
    }
    return c5_heathen(r);
}

/* Faith, written as it is (-100..100, the range SetFaith keeps): the owner,
   "I could set a villager's faith to 0 or a heathen to 100 and they'd stay
   the same faction".  The game's own SetFaith converts only when faith
   moves later in play. */
static void c5_set_faith(int index, int faith) {
    *(int *)(c5_record(index) + 0x1CF0) = faith;
}

/* Every action is started by the game's DoBehaviour 0x465580 (thiscall on
   the record: behaviour id, a pointer to its argument; ret 8) after the stop
   0x473440, as every stock caller does, with an argument of zeros.  The
   owner (2026-10-21): every registered behaviour is offered, labelled with
   the text the Details screen then shows; one that may harm the game or the
   save (puzzle steps, conversions, the Heathens' camp life, the guards, a
   spot only the game can pass) ends " (Unsafe)" with its reason (shown
   before it is confirmed), "Celebrating" is behaviour 49, the village
   celebration's own (place 0), and 179 (the build-off's).  What an action needs that the game passes (the body to bury, ...) is found
   when the event happens, the way the game finds it; with none there the
   change is refused.  Nothing is left out (the owner, 2026-10-21). */


/* ---- generated: what some actions are started with ---- */
static const int C5_ARGS_223[8] = { 360, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_224[8] = { 361, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_225[8] = { 0, 0, 0, 0, 0, 0, 0, 0 };
static const ce_supply C5_SUPPLY_230 = { CE_SUPPLY_CALL, 0, 0x470940u, 0x554148u, CE_REFUSE_MINUS1, -2, 0x547D54u };
static const int C5_ARGS_231[8] = { 0, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_232[8] = { 1, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_233[8] = { 2, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_234[8] = { 3, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_235[8] = { 4, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_236[8] = { 5, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_237[8] = { 12, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_238[8] = { 14, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_239[8] = { 15, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_240[8] = { 16, 0, 0, 0, 0, 0, 0, 0 };
static const int C5_ARGS_241[8] = { 17, 0, 0, 0, 0, 0, 0, 0 };
/* ---- end of generated ---- */

static const ce_action C5_BEHAVIOURS[] = {
    { "Stops what they are doing", ACT_STOP, 0, 0, CE_GROUP_GENERAL, NULL },
    { "Recovers fully (cured, full health)", ACT_RECOVER, 0, 0, CE_GROUP_GENERAL, NULL },
    { "Dancing", ACT_DO, 0, 0xF, CE_GROUP_CELEBRATION, NULL },
    { "Dancing (another dance)", ACT_DO, 0, 0xDF, CE_GROUP_CELEBRATION, NULL },
    { "Rain dancing", ACT_DO, 0, 0x12, CE_GROUP_CELEBRATION, NULL },
    { "Celebrating Isola Day", ACT_DO, 0, 0x2F, CE_GROUP_CELEBRATION, NULL },
    { "Celebrating mushrooms", ACT_DO, 0, 0x75, CE_GROUP_CELEBRATION, NULL },
    { "Relaxing", ACT_DO, 0, 0x13, CE_GROUP_LEISURE, NULL },
    { "Praising", ACT_DO, 0, 0x2A, CE_GROUP_DEVOTION, NULL },
    { "Watching the clouds", ACT_DO, 0, 0x86, CE_GROUP_LEISURE, NULL },
    { "Going swimming", ACT_DO, 0, 1, CE_GROUP_LEISURE, NULL },
    { "Enjoying the waterfall", ACT_DO, 0, 0x22, CE_GROUP_LEISURE, NULL },
    { "Enjoying the lake", ACT_DO, 0, 0x1E, CE_GROUP_LEISURE, NULL },
    { "Strolling around the lake", ACT_DO, 0, 0x1C, CE_GROUP_LEISURE, NULL },
    { "Bathing", ACT_DO, 0, 0x98, CE_GROUP_LEISURE, NULL },
    { "Cooling feet in the stream", ACT_DO, 0, 0x1A, CE_GROUP_LEISURE, NULL },
    { "Washing up in the stream", ACT_DO, 0, 0xD3, CE_GROUP_LEISURE, NULL },
    { "Drinking rain", ACT_DO, 0, 0x2B, CE_GROUP_HEALTH, NULL },
    { "Getting out of the rain", ACT_DO, 0, 0x4A, CE_GROUP_MOOD, NULL },
    { "Cleaning up after the rain", ACT_DO, 0, 0x6B, CE_GROUP_WORK, NULL },
    { "Washing the laundry", ACT_DO, 0, 0x2C, CE_GROUP_WORK, NULL },
    { "Honoring the dead [Day of Honor]", ACT_DO, 0, 0x11, CE_GROUP_DEVOTION, NULL },
    { "Wandering around", ACT_DO, 0, 0x37, CE_GROUP_MOOD, NULL },
    { "Unsure what to do", ACT_DO, 0, 0x48, CE_GROUP_MOOD, NULL },
    { "A little bit lonely", ACT_DO, 0, 0x41, CE_GROUP_MOOD, NULL },
    { "Nature is calling!", ACT_DO, 0, 0xA2, CE_GROUP_MOOD, NULL },
    { "Shaking head", ACT_DO, 0, 0x25, CE_GROUP_MOOD, NULL },
    { "Running away", ACT_DO, 0, 9, CE_GROUP_MOOD, NULL },
    { "Annoyed by the bees", ACT_DO, 0, 0xA, CE_GROUP_MOOD, NULL },
    { "Hiding from lightning", ACT_DO, 0, 0x9E, CE_GROUP_MOOD, NULL },
    { "Hiding in the water", ACT_DO, 0, 0xAA, CE_GROUP_MOOD, NULL },
    { "Escaping from foulness", ACT_DO, 0, 0xD1, CE_GROUP_MOOD, NULL },
    { "Playing with butterflies!", ACT_DO, 0, 0xE5, CE_GROUP_LEISURE, NULL },
    { "Chasing fish (or Looking for bits of fish)", ACT_DO, 0, 0xEA, CE_GROUP_LEISURE, NULL },
    { "Excited about the puddles", ACT_DO, 0, 0xEB, CE_GROUP_MOOD, NULL },
    { "Curious about the pools", ACT_DO, 0, 0xC8, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the hidden grove", ACT_DO, 0, 0xCA, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the aqueduct", ACT_DO, 0, 0xCB, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the cave", ACT_DO, 0, 0xCD, CE_GROUP_CURIOSITY, NULL },
    { "Doing exercise", ACT_DO, 0, 0x4E, CE_GROUP_LEISURE, NULL },
    { "Health chanting (Healing practice)", ACT_DO, 0, 0x67, CE_GROUP_WORK, NULL },
    { "Listening to a story (children)", ACT_DO, 0, 0x3C, CE_GROUP_CHILDREN, NULL },
    { "Watching people work (children)", ACT_DO, 0, 0x44, CE_GROUP_CHILDREN, NULL },
    { "Jumpy! (children)", ACT_DO, 0, 0x39, CE_GROUP_CHILDREN, NULL },
    { "Running around (children)", ACT_DO, 0, 0x4D, CE_GROUP_CHILDREN, NULL },
    { "Playing in puddles (children)", ACT_DO, 0, 0x5E, CE_GROUP_CHILDREN, NULL },
    { "Playing in the dirt (children)", ACT_DO, 0, 0x68, CE_GROUP_CHILDREN, NULL },
    { "Racing! (children)", ACT_DO, 0, 0x83, CE_GROUP_CHILDREN, NULL },
    { "Researching (Research practice, tech points)", ACT_DO, 0, 4, CE_GROUP_WORK, NULL },
    { "Harvesting noni (Farming practice, food)", ACT_DO, 0, 0x6C, CE_GROUP_WORK, NULL },
    { "Eating (uses food)", ACT_DO, 0, 0x33, CE_GROUP_HEALTH, NULL },
    { "Celebrating", ACT_DO, 0, 0x31, CE_GROUP_CELEBRATION, NULL },
    { "Celebrating (at the build-off place)", ACT_DO, 0, 0xB3, CE_GROUP_CELEBRATION, NULL },
    { "Celebrating (at a spot the game picks) (Unsafe)", ACT_DO, 0, 0xDE, CE_GROUP_CELEBRATION, "Walks to the map's top-left corner: the game passes the celebration spot, the event can not" },
    { "Celebrating (around a spot the game picks) (Unsafe)", ACT_DO, 0, 0xE0, CE_GROUP_CELEBRATION, "Walks to the map's top-left corner: the game passes the celebration spot, the event can not" },
    { "Stomping mushrooms! (Unsafe)", ACT_DO, 0, 0xE6, CE_GROUP_CELEBRATION, "Walks to the map's top-left corner: the game passes the celebration spot, the event can not" },
    { "Dancing (a third dance)", ACT_DO, 0, 0x34, CE_GROUP_CELEBRATION, NULL },
    { "Dancing (a fourth dance)", ACT_DO, 0, 0x88, CE_GROUP_CELEBRATION, NULL },
    { "Honoring the guiding hand", ACT_DO, 0, 0x2D, CE_GROUP_DEVOTION, NULL },
    { "Honoring the dead (another way)", ACT_DO, 0, 0x2E, CE_GROUP_DEVOTION, NULL },
    { "Honoring", ACT_DO, 0, 0xA0, CE_GROUP_DEVOTION, NULL },
    { "Meditating", ACT_DO, 0, 0xB, CE_GROUP_DEVOTION, NULL },
    { "Having an epiphany", ACT_DO, 0, 0x56, CE_GROUP_DEVOTION, NULL },
    { "In a trance", ACT_DO, 0, 0x57, CE_GROUP_DEVOTION, NULL },
    { "Soaking in the pools", ACT_DO, 0, 2, CE_GROUP_LEISURE, NULL },
    { "Enjoying a pool party", ACT_DO, 0, 3, CE_GROUP_LEISURE, NULL },
    { "Enjoying the lake (another spot)", ACT_DO, 0, 0x21, CE_GROUP_LEISURE, NULL },
    { "Getting a drink", ACT_DO, 0, 0x1B, CE_GROUP_HEALTH, NULL },
    { "Drinking from stream", ACT_DO, 0, 0x70, CE_GROUP_HEALTH, NULL },
    { "Reflecting", ACT_DO, 0, 0x1D, CE_GROUP_LEISURE, NULL },
    { "Sitting", ACT_DO, 0, 0x28, CE_GROUP_LEISURE, NULL },
    { "Listening", ACT_DO, 0, 0x29, CE_GROUP_LEISURE, NULL },
    { "Resting", ACT_DO, 0, 0xAB, CE_GROUP_LEISURE, NULL },
    { "Bathing (another way)", ACT_DO, 0, 0x99, CE_GROUP_LEISURE, NULL },
    { "Taking a shower", ACT_DO, 0, 0x7F, CE_GROUP_LEISURE, NULL },
    { "Strolling along the river", ACT_DO, 0, 0xD6, CE_GROUP_LEISURE, NULL },
    { "Bumbling around", ACT_DO, 0, 0x9C, CE_GROUP_MOOD, NULL },
    { "Washing face / Washing hands / Washing feet (or Cooling feet in stream)", ACT_DO, 0, 0x80, CE_GROUP_LEISURE, NULL },
    { "Telling a story", ACT_DO, 0, 0x3B, CE_GROUP_FAMILY, NULL },
    { "Listening to a story (another) [Innovation in Farming]", ACT_DO, 0, 0xDA, CE_GROUP_CHILDREN, NULL },
    { "Caring for baby (or Unsure what to do)", ACT_DO, 0, 0, CE_GROUP_MOOD, NULL },
    { "Waiting for someone", ACT_DO, 0, 6, CE_GROUP_MOOD, NULL },
    { "Going indoors", ACT_DO, 0, 7, CE_GROUP_MOOD, NULL },
    { "Thinking", ACT_DO, 0, 0xC, CE_GROUP_MOOD, NULL },
    { "Weeping", ACT_DO, 0, 0xD, CE_GROUP_MOOD, NULL },
    { "Staring into space", ACT_DO, 0, 0xE, CE_GROUP_MOOD, NULL },
    { "Running to safety", ACT_DO, 0, 0x15, CE_GROUP_MOOD, NULL },
    { "Running to safety (another way)", ACT_DO, 0, 0xA7, CE_GROUP_MOOD, NULL },
    { "Running from the scary heathen!", ACT_DO, 0, 0x16, CE_GROUP_MOOD, NULL },
    { "Worried about food", ACT_DO, 0, 0x47, CE_GROUP_MOOD, NULL },
    { "Getting out of the rain (another way)", ACT_DO, 0, 0x4B, CE_GROUP_MOOD, NULL },
    { "Nature is calling! (another spot) [The Bottle of Spicy Juice]", ACT_DO, 0, 0x3A, CE_GROUP_MOOD, NULL },
    { "Running out of the lab!", ACT_DO, 0, 0xE1, CE_GROUP_MOOD, NULL },
    { "Spring cleaning", ACT_DO, 0, 0x5C, CE_GROUP_WORK, NULL },
    { "Fumigating bedbugs", ACT_DO, 0, 0xD2, CE_GROUP_WORK, NULL },
    { "Not feeling well (only looks it)", ACT_DO, 0, 0x20, CE_GROUP_HEALTH, NULL },
    { "Trying to get warm", ACT_DO, 0, 0x38, CE_GROUP_HEALTH, NULL },
    { "Trying to get warm (another way)", ACT_DO, 0, 0x50, CE_GROUP_HEALTH, NULL },
    { "Trying to get warm (a third way)", ACT_DO, 0, 0x59, CE_GROUP_HEALTH, NULL },
    { "Feeling faint (only looks it)", ACT_DO, 0, 0x4F, CE_GROUP_HEALTH, NULL },
    { "Trying to cool off", ACT_DO, 0, 0x51, CE_GROUP_HEALTH, NULL },
    { "Itchy", ACT_DO, 0, 0x52, CE_GROUP_HEALTH, NULL },
    { "Needs to lie down", ACT_DO, 0, 0x54, CE_GROUP_HEALTH, NULL },
    { "Needs to sit down", ACT_DO, 0, 0x55, CE_GROUP_HEALTH, NULL },
    { "That tasted soapy!", ACT_DO, 0, 0x60, CE_GROUP_HEALTH, NULL },
    { "That tasted soapy! (another)", ACT_DO, 0, 0x64, CE_GROUP_HEALTH, NULL },
    { "Hic!", ACT_DO, 0, 0x61, CE_GROUP_HEALTH, NULL },
    { "Hic! (another)", ACT_DO, 0, 0x62, CE_GROUP_HEALTH, NULL },
    { "Throwing up!", ACT_DO, 0, 0x63, CE_GROUP_HEALTH, NULL },
    { "Feeling very sick (only looks it)", ACT_DO, 0, 0x94, CE_GROUP_HEALTH, NULL },
    { "Recovering at the hospital", ACT_DO, 0, 0x3D, CE_GROUP_HEALTH, NULL },
    { "Studying medicine", ACT_DO, 0, 0x65, CE_GROUP_WORK, NULL },
    { "Studying medicine (another way)", ACT_DO, 0, 0x66, CE_GROUP_WORK, NULL },
    { "Washing baby", ACT_DO, 0, 0x42, CE_GROUP_FAMILY, NULL },
    { "Changing baby", ACT_DO, 0, 0x43, CE_GROUP_FAMILY, NULL },
    { "Showing baby the herbs", ACT_DO, 0, 0x5A, CE_GROUP_FAMILY, NULL },
    { "Showing baby the statue", ACT_DO, 0, 0x76, CE_GROUP_FAMILY, NULL },
    { "Showing baby the aqueduct (or the ruined aqueduct)", ACT_DO, 0, 0x77, CE_GROUP_FAMILY, NULL },
    { "Showing baby the noni", ACT_DO, 0, 0x7E, CE_GROUP_FAMILY, NULL },
    { "Showing baby the stream", ACT_DO, 0, 0xD4, CE_GROUP_FAMILY, NULL },
    { "Showing baby the hidden grove", ACT_DO, 0, 0xD5, CE_GROUP_FAMILY, NULL },
    { "Teaching baby some words", ACT_DO, 0, 0x69, CE_GROUP_FAMILY, NULL },
    { "Looking for mommy / Looking for daddy (children)", ACT_DO, 0, 0x58, CE_GROUP_CHILDREN, NULL },
    { "Looking for mommy / Looking for daddy (children, another way)", ACT_DO, 0, 0x85, CE_GROUP_CHILDREN, NULL },
    { "Hiding something (children)", ACT_DO, 0, 0x5B, CE_GROUP_CHILDREN, NULL },
    { "Playing in puddles (children, another way) [The Missing Kids]", ACT_DO, 0, 0x5F, CE_GROUP_CHILDREN, NULL },
    { "Making sandcastles (children)", ACT_DO, 0, 0x6A, CE_GROUP_CHILDREN, NULL },
    { "Playing a joke on the adults (children)", ACT_DO, 0, 0x84, CE_GROUP_CHILDREN, NULL },
    { "Heckling the storyteller", ACT_DO, 0, 0xD7, CE_GROUP_MOOD, NULL },
    { "Curious about the dried grass", ACT_DO, 0, 0x78, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the dry wood", ACT_DO, 0, 0x79, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the herbs", ACT_DO, 0, 0x7A, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the Pain Totem", ACT_DO, 0, 0xC4, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the Knowing Totem", ACT_DO, 0, 0xC5, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the Blocking Totem", ACT_DO, 0, 0xC6, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the Hollow Totem", ACT_DO, 0, 0xC7, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the Hungry Totem", ACT_DO, 0, 0xC9, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the drawing board", ACT_DO, 0, 0xCC, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the wooden pieces", ACT_DO, 0, 0xCE, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the filthy encampment", ACT_DO, 0, 0xCF, CE_GROUP_CURIOSITY, NULL },
    { "Curious about the ruined lab area", ACT_DO, 0, 0xD0, CE_GROUP_CURIOSITY, NULL },
    { "Watching debris pile up (or Snooping around the mausoleum)", ACT_DO, 0, 0x7D, CE_GROUP_CURIOSITY, NULL },
    { "Researching (in the lab)", ACT_DO, 0, 0x96, CE_GROUP_WORK, NULL },
    { "Harvesting noni (another way)", ACT_DO, 0, 0x82, CE_GROUP_WORK, NULL },
    { "Harvesting crops", ACT_DO, 0, 0x6D, CE_GROUP_WORK, NULL },
    { "Confused (Unsafe)", ACT_DO, 0, 0x1F, CE_GROUP_MOOD, "Shows and may use up the game's one-time tip about confused villagers" },
    { "Embracing (Unsafe)", ACT_DO, 0, 5, CE_GROUP_FAMILY, "Half of the game's pairing: done alone it may look odd" },
    { "Healing someone (Unsafe)", ACT_DO, 0, 0x26, CE_GROUP_WORK, "May heal another villager: the game passes the patient" },
    { "Explaining the truth (Unsafe)", ACT_DO, 0, 0x27, CE_GROUP_DEVOTION, "Preaches to a Heathen: may convert another villager" },
    { "Spreading the word (Unsafe)", ACT_DO, 0, 0xA1, CE_GROUP_DEVOTION, "Preaches to the Heathens: may convert other villagers" },
    { "Seeing the light! (Unsafe)", ACT_DO, 0, 0xDC, CE_GROUP_DEVOTION, "A Heathen's conversion moment: may change faith or faction" },
    { "Getting new clothes! (Unsafe)", ACT_DO, 0, 0x3E, CE_GROUP_MOOD, "May change their clothes (body)" },
    { "Paralyzed (Unsafe)", ACT_DO, 0, 0x53, CE_GROUP_HEALTH, "May leave them unable to move for a long time" },
    { "Gathering dry grass (Unsafe)", ACT_DO, 0, 0x17, CE_GROUP_WORK, "A puzzle's own action: may count toward or change the fire-making puzzle" },
    { "Gathering firewood (Unsafe)", ACT_DO, 0, 0x18, CE_GROUP_WORK, "A puzzle's own action: may count toward or change the fire-making puzzle" },
    { "Starting a fire (Unsafe)", ACT_DO, 0, 0x19, CE_GROUP_WORK, "A puzzle's own action: may count toward or change the fire-making puzzle" },
    { "Depositing food (Unsafe)", ACT_DO, 0, 0x5D, CE_GROUP_WORK, "May add food to the stores" },
    { "Devouring noni (or Looking for any fallen noni) (Unsafe)", ACT_DO, 0, 0x97, CE_GROUP_HEALTH, "May eat from the noni stores" },
    { "Looking for mushrooms / Looking for collectibles (Unsafe)", ACT_DO, 0, 0x4C, CE_GROUP_CURIOSITY, "May find a mushroom or collectible: changes the collections" },
    { "Making a granary out of the fence (Unsafe)", ACT_DO, 0, 0x87, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the granary puzzle" },
    { "Building a statue (Unsafe)", ACT_DO, 0, 0x95, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the statue puzzle" },
    { "Polishing the statue (Unsafe)", ACT_DO, 0, 0x9D, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the statue puzzle" },
    { "Fixing up the mud hut (Unsafe)", ACT_DO, 0, 0xD8, CE_GROUP_WORK, "May change the mud hut" },
    { "Getting some schooling (children) (Unsafe)", ACT_DO, 0, 0x6E, CE_GROUP_CHILDREN, "Needs the nursery school, which may not be built yet" },
    { "Teaching at the nursery school (Unsafe)", ACT_DO, 0, 0x6F, CE_GROUP_WORK, "Needs the nursery school, which may not be built yet" },
    { "Going to play in the nursery (children) (Unsafe)", ACT_DO, 0, 0x81, CE_GROUP_CHILDREN, "Needs the nursery, which may not be built yet" },
    { "Jumping contest! (children) (Unsafe)", ACT_DO, 0, 0x49, CE_GROUP_CHILDREN, "Starts the children's contest: changes the contest and other children" },
    { "Playing tag (or Playing tag - \"It\") (Unsafe)", ACT_DO, 0, 0xEE, CE_GROUP_CHILDREN, "Starts a game of tag: stops and involves other children" },
    { "Dismantling the Hungry Totem (Unsafe)", ACT_DO, 0, 0x8C, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the Hungry Totem puzzle" },
    { "Dismantling the Knowing Totem (Unsafe)", ACT_DO, 0, 0x8D, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the Knowing Totem puzzle" },
    { "Dismantling the Pain Totem (Unsafe)", ACT_DO, 0, 0x8F, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the Pain Totem puzzle" },
    { "Dismantling the Blocking Totem (Unsafe)", ACT_DO, 0, 0x90, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the Blocking Totem puzzle" },
    { "Dismantling the Rainbow Totem (Unsafe)", ACT_DO, 0, 0xA3, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the Rainbow Totem puzzle" },
    { "Repairing a totem (Unsafe)", ACT_DO, 0, 0x91, CE_GROUP_STORY, "A puzzle's own action: may count toward or change a totem puzzle" },
    { "Squeezing into the Hollow Totem (Unsafe)", ACT_DO, 0, 0x9F, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the Hollow Totem puzzle" },
    { "Guarding a totem (Unsafe)", ACT_DO, 0, 0x92, CE_GROUP_STORY, "A Heathen guard duty: may not end by itself" },
    { "Guarding a totem (another) (Unsafe)", ACT_DO, 0, 0x93, CE_GROUP_STORY, "A Heathen guard duty: may not end by itself" },
    { "Guarding firewood (Unsafe)", ACT_DO, 0, 0x89, CE_GROUP_STORY, "A guard duty during a raid: may not end by itself" },
    { "Guarding the noni (Unsafe)", ACT_DO, 0, 0x8A, CE_GROUP_STORY, "A guard duty during a raid: may not end by itself" },
    { "Guarding the lab (Unsafe)", ACT_DO, 0, 0x8B, CE_GROUP_STORY, "A guard duty during a raid: may not end by itself" },
    { "Putting dye in the pools (Unsafe)", ACT_DO, 0, 0xA4, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the rainbow pools puzzle" },
    { "Putting dye in the pools (second dye) (Unsafe)", ACT_DO, 0, 0xA5, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the rainbow pools puzzle" },
    { "Putting dye in the pools (third dye) (Unsafe)", ACT_DO, 0, 0xA6, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the rainbow pools puzzle" },
    { "Burying the mausoleum (Unsafe)", ACT_DO, 0, 0x9A, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the mausoleum puzzle" },
    { "Restoring the mausoleum (Unsafe)", ACT_DO, 0, 0x9B, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the mausoleum puzzle" },
    { "Attempting the proof (Unsafe)", ACT_DO, 0, 0xAC, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the proof puzzle" },
    { "Observing the proof (Unsafe)", ACT_DO, 0, 0xB4, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the proof puzzle" },
    { "Observing the proof (another) (Unsafe)", ACT_DO, 0, 0xE2, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the proof puzzle" },
    { "Examining the proposed solution (Unsafe)", ACT_DO, 0, 0xE3, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the proof puzzle" },
    { "Examining the proposed solution (another) (Unsafe)", ACT_DO, 0, 0xE4, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the proof puzzle" },
    { "Challenging heathen to a build-off (Unsafe)", ACT_DO, 0, 0xAD, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the build-off" },
    { "Competing in a build-off (Unsafe)", ACT_DO, 0, 0xB0, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the build-off" },
    { "The heathen is impressed (Unsafe)", ACT_DO, 0, 0xB1, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the build-off" },
    { "The heathen is not impressed (Unsafe)", ACT_DO, 0, 0xB2, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the build-off" },
    { "Panning for gold (Unsafe)", ACT_DO, 0, 0xB5, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the golden eye puzzle" },
    { "Smelting the gold dust (Unsafe)", ACT_DO, 0, 0xB6, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the golden eye puzzle" },
    { "Installing the golden eye (Unsafe)", ACT_DO, 0, 0xB7, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the golden eye puzzle" },
    { "Retrieving a pan (Unsafe)", ACT_DO, 0, 0xB8, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the golden eye puzzle" },
    { "Picking up scientist's necklace piece (Unsafe)", ACT_DO, 0, 0xB9, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the necklace puzzle" },
    { "Picking up doctor's necklace piece (Unsafe)", ACT_DO, 0, 0xBA, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the necklace puzzle" },
    { "Picking up farmer's necklace piece (Unsafe)", ACT_DO, 0, 0xBB, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the necklace puzzle" },
    { "Picking up builder's necklace piece (Unsafe)", ACT_DO, 0, 0xBC, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the necklace puzzle" },
    { "Assembling the necklace (Unsafe)", ACT_DO, 0, 0xBD, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the necklace puzzle" },
    { "Bringing necklace to chief (Unsafe)", ACT_DO, 0, 0xBE, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the necklace puzzle" },
    { "Dropping something (Unsafe)", ACT_DO, 0, 0xBF, CE_GROUP_STORY, "Drops an item they may not be carrying (a puzzle step)" },
    { "Directing aqueduct repair (Unsafe)", ACT_DO, 0, 0xE7, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the aqueduct puzzle" },
    { "Repairing aqueduct (Unsafe)", ACT_DO, 0, 0xE8, CE_GROUP_STORY, "A puzzle's own action: may count toward or change the aqueduct puzzle" },
    { "Retrieving a fish (Unsafe)", ACT_DO, 0, 0xE9, CE_GROUP_STORY, "A puzzle step: carries a fish the game expects" },
    { "Consulting with the chief (Unsafe)", ACT_DO, 0, 0xEC, CE_GROUP_STORY, "Involves the Tribal Chief" },
    { "Searching for stranger (Unsafe)", ACT_DO, 0, 0xDB, CE_GROUP_STORY, "An island event's own action: may look for someone who is not there" },
    { "Taking care of her baby (Unsafe)", ACT_DO, 0, 0xC0, CE_GROUP_STORY, "The Heathen Mommy's own action (a puzzle): odd for anyone else" },
    { "Talking \"mommy to mommy\" with heathen (Unsafe)", ACT_DO, 0, 0xC1, CE_GROUP_STORY, "The Heathen Mommy puzzle: may change its progress" },
    { "Listening to the other mothers (Unsafe)", ACT_DO, 0, 0xC2, CE_GROUP_STORY, "The Heathen Mommy puzzle: may change its progress and other villagers" },
    { "Hiding her child from invaders (Unsafe)", ACT_DO, 0, 0xC3, CE_GROUP_STORY, "The Heathen Mommy's own action (a puzzle): odd for anyone else" },
    { "Munching on dirt (Unsafe)", ACT_DO, 0, 0xA8, CE_GROUP_MOOD, "A Heathen's own camp life: odd for a believer" },
    { "Scratching for roots (Unsafe)", ACT_DO, 0, 0xA9, CE_GROUP_MOOD, "A Heathen's own camp life: odd for a believer" },
    { "Refusing (Unsafe)", ACT_DO, 0, 0x45, CE_GROUP_MOOD, "A Heathen refusing to convert: touches faction state" },
    { "Picking a mushroom (children only: an adult just stops) (Unsafe)", ACT_DO, 0, 0x23, CE_GROUP_STORY, "Needs the mushroom the game passes: walks to the corner and may change the mushrooms" },
    { "Gathering herbs (Unsafe)", ACT_DO, 0, 0x46, CE_GROUP_WORK, "Walks to the map's top-left corner: the game passes the herb spot" },
    { "Fixing the hut (Unsafe)", ACT_DO, 0, 0xDD, CE_GROUP_WORK, "Walks to the map's top-left corner: the game passes the hut's spot" },
    { "Fixing the hut (the first hut) (Unsafe)", ACT_DO, 0, 0x36, CE_GROUP_WORK, "Works on the game's first building, built or not: may change that building" },
    { "Examining the hut (the first hut) (Unsafe)", ACT_DO, 0, 0x35, CE_GROUP_WORK, "Examines the game's first building, built or not, and may start fixing it" },
    { "Hay fever (animation only, no Details text) [The Allergy Season]", ACT_DO, 0, 0x40, CE_GROUP_HEALTH, NULL },
    { "Running away (action 8, with the text the game passes) (Unsafe)", ACT_DO, 0, 8, CE_GROUP_MOOD, "Shows the text a stock caller passes (Running away); the game's own wording for a scare", C5_ARGS_223, NULL },
    { "Tired of listening! (action 8) (Unsafe)", ACT_DO, 0, 8, CE_GROUP_MOOD, "Shows the text a stock caller passes (Tired of listening!) and walks off", C5_ARGS_224, NULL },
    { "Action 8 with no text [The Stinging Wasps] (Unsafe)", ACT_DO, 0, 8, CE_GROUP_MOOD, "Shows a blank Details text, as The Stinging Wasps starts it (the game passes no text)", C5_ARGS_225, NULL },
    { "Action 50 (no Details text: an empty handler) (Unsafe)", ACT_DO, 0, 0x32, CE_GROUP_GENERAL, "Does nothing; the villager just stops" },
    { "Action 63 (no Details text: an empty handler) (Unsafe)", ACT_DO, 0, 0x3F, CE_GROUP_GENERAL, "Does nothing; the villager just stops" },
    { "Curious about the herbs (id 123) (Unsafe)", ACT_DO, 0, 0x7B, CE_GROUP_CURIOSITY, "The same handler as Curious about the herbs (id 122); offered for completeness, nothing else differs" },
    { "Curious about the herbs (id 124) (Unsafe)", ACT_DO, 0, 0x7C, CE_GROUP_CURIOSITY, "The same handler as Curious about the herbs (id 122); offered for completeness, nothing else differs" },
    { "Burying the dead (Unsafe)", ACT_DO, 0, 0x30, CE_GROUP_DEVOTION, "Buries the body the game would pick next (refused when there is none): that body goes", NULL, &C5_SUPPLY_230 },
    { "Building a small hut (the first hut site) (Unsafe)", ACT_DO, 0, 0x10, CE_GROUP_WORK, "Builds at the first hut site even before the game allows it: adds building progress", C5_ARGS_231, NULL },
    { "Building a small hut (the second hut site) (Unsafe)", ACT_DO, 0, 0x10, CE_GROUP_WORK, "Builds at the second hut site even before the game allows it: adds building progress", C5_ARGS_232, NULL },
    { "Building a small hut (the third hut site) (Unsafe)", ACT_DO, 0, 0x10, CE_GROUP_WORK, "Builds at the third hut site even before the game allows it: adds building progress", C5_ARGS_233, NULL },
    { "Building a small hut (the clothing hut site; the game's own text) (Unsafe)", ACT_DO, 0, 0x10, CE_GROUP_WORK, "Builds at the clothing hut site even before the game allows it: adds building progress", C5_ARGS_234, NULL },
    { "Building a love shack (Unsafe)", ACT_DO, 0, 0x10, CE_GROUP_WORK, "Builds at the love shack site even before the game allows it: adds building progress", C5_ARGS_235, NULL },
    { "Building a small hut (the nursery site; the game's own text) (Unsafe)", ACT_DO, 0, 0x10, CE_GROUP_WORK, "Builds at the nursery site even before the game allows it: adds building progress", C5_ARGS_236, NULL },
    { "Comforting (the Heathen numbered 12) (Unsafe)", ACT_DO, 0, 0xED, CE_GROUP_STORY, "Comforts the Heathen the game numbers 12 (a Heathen puzzle step); with no such Heathen they just stop", C5_ARGS_237, NULL },
    { "Comforting (the Heathen numbered 14) (Unsafe)", ACT_DO, 0, 0xED, CE_GROUP_STORY, "Comforts the Heathen the game numbers 14 (a Heathen puzzle step); with no such Heathen they just stop", C5_ARGS_238, NULL },
    { "Comforting (the Heathen numbered 15) (Unsafe)", ACT_DO, 0, 0xED, CE_GROUP_STORY, "Comforts the Heathen the game numbers 15 (a Heathen puzzle step); with no such Heathen they just stop", C5_ARGS_239, NULL },
    { "Comforting (the Heathen numbered 16) (Unsafe)", ACT_DO, 0, 0xED, CE_GROUP_STORY, "Comforts the Heathen the game numbers 16 (a Heathen puzzle step); with no such Heathen they just stop", C5_ARGS_240, NULL },
    { "Comforting (the Heathen numbered 17) (Unsafe)", ACT_DO, 0, 0xED, CE_GROUP_STORY, "Comforts the Heathen the game numbers 17 (a Heathen puzzle step); with no such Heathen they just stop", C5_ARGS_241, NULL },
    { "Picking up what lies where they stand (a collectible or a mushroom) (Unsafe)", ACT_DROP, 0x413660u, 0x4DB790, CE_GROUP_STORY, "As if the player dropped them where they stand: picks up the object there (adds to the collections); refused when nothing is there or they are expecting" },
};

/* The stop routine 0x473440 (thiscall on the record, used by many events),
   then the behaviour; the cure (sick 0) with SetHealth(100, -1) as
   0x472F77 heals. */
static int c5_skeleton(const unsigned char *r);

static int c5_behave(int index, int behaviour) {
    unsigned char *r = c5_record(index);
    const ce_action *act;
    int block[8];
    int value = 0;
    if (behaviour < 0 || behaviour >= (int)(sizeof C5_BEHAVIOURS / sizeof C5_BEHAVIOURS[0])) {
        return 0;
    }
    act = &C5_BEHAVIOURS[behaviour];
    if (!ce_supply_value(act, index, c5_record, c5_listed, c5_skeleton, 0x554148u, c5_manager(), &value)) {
        return 0;
    }
    if (act->kind == ACT_DROP) {
        /* As the game's own drop: never for an expecting villager; 0 =
           nothing lies where they stand. */
        if (*(const int *)(r + 0x1C4C) != 0) {
            return 0;
        }
        TC0(0x473440u, r);
        return (TC1(act->routine, act->arg, (int)(uintptr_t)r) & 0xFF) != 0;
    }
    if (act->kind == ACT_RECOVER) {
        r[0x1C48] = 0;
        TC2(0x4758B0u, r + 0x1C34, 100, -1);
    }
    TC0(0x473440u, r);
    if (act->kind == ACT_DO) {
        ce_argument_block(act, value, block);
        TC2(0x465580u, r, act->arg, (int)(uintptr_t)block);
    }
    return 1;
}

/* 47 (the owner's Heathen-Exclusive Events, 2026-11-23, E9): the encampment's "Honoring the dead" and "Reflecting"
   (story_graph.inc cg_encampment_kind; never the action table's own of those words).  With "Memorial Actions Can Also Occur at the Heathen Hovel" installed -- its exact bytes, the
   two sites and both caves as scripts/build_vv5_hovel_memorial_actions.py writes them (the same check as More Island
   Events' Remembrance Ceremony, ceremony_games.inc cr_hovel_patch) -- the villager is stopped (0x473440) and started
   through that patch's own entries past its everyday rolls, as the ceremony starts them: Honoring the dead 0x494B83
   (thiscall: 17, &flag; its three grave walks go to the hovel) or Reflecting 0x494DF1 (cdecl: the villager, with
   +0x1D10 = 29 as 0x465580 writes it; its walks go to the hovel).  0 when the patch is not installed (the caller then
   has them sit where they are). */
static const unsigned char C5_HOVEL_REGISTRATION[5] = { 0x68, 0xE1, 0x4D, 0x49, 0x00 };
static const unsigned char C5_HOVEL_CHOOSER[5] = { 0xE8, 0x1A, 0x9A, 0x02, 0x00 };
static const unsigned char C5_HOVEL_CAVE_A[120] = {
    0x51, 0x6A, 0x19, 0xB9, 0x08, 0xE0, 0x51, 0x00, 0xE8, 0x33, 0x63, 0xFA, 0xFF, 0x84, 0xC0, 0x74, 0x0F, 0x6A, 0x64,
    0xE8, 0x08, 0xEB, 0xF6, 0xFF, 0x59, 0x3B, 0x44, 0x24, 0x08, 0x0F, 0x9C, 0xC0, 0x59, 0xC2, 0x04, 0x00, 0x6A, 0x19,
    0x81, 0x3D, 0x6C, 0xF7, 0x4C, 0x00, 0xD0, 0x5F, 0x4C, 0x00, 0x75, 0x03, 0xD1, 0x24, 0x24, 0xE8, 0xC6, 0xFF, 0xFF,
    0xFF, 0x84, 0xC0, 0x75, 0x05, 0xE9, 0xFD, 0x09, 0xFD, 0xFF, 0xFF, 0x74, 0x24, 0x08, 0xFF, 0x74, 0x24, 0x08, 0xE8,
    0xF0, 0x09, 0xFD, 0xFF, 0xC2, 0x08, 0x00, 0x81, 0x7C, 0x24, 0x2C, 0x90, 0x4B, 0x49, 0x00, 0x0F, 0x85, 0x1F, 0xF9,
    0xFD, 0xFF, 0xE8, 0xFA, 0x01, 0x00, 0x00, 0xFF, 0x74, 0x24, 0x0C, 0xFF, 0x74, 0x24, 0x0C, 0x52, 0x50, 0xE8, 0xEB,
    0xF9, 0xFD, 0xFF, 0xC2, 0x0C, 0x00 };
static const unsigned char C5_HOVEL_CAVE_B[92] = {
    0x51, 0x6A, 0x61, 0xE8, 0xB8, 0xE8, 0xF6, 0xFF, 0x89, 0x04, 0x24, 0x6A, 0x19, 0xE8, 0xAE, 0xE8, 0xF6, 0xFF, 0x5A,
    0x8D, 0x90, 0x28, 0x06, 0x00, 0x00, 0x58, 0x05, 0x80, 0x08, 0x00, 0x00, 0x59, 0xC3, 0x81, 0x7C, 0x24, 0x1C, 0xFA,
    0x4D, 0x49, 0x00, 0x0F, 0x85, 0xD1, 0xF7, 0xFD, 0xFF, 0xE8, 0xCC, 0xFF, 0xFF, 0xFF, 0x89, 0x44, 0x24, 0x04, 0x89,
    0x54, 0x24, 0x08, 0xE9, 0xBF, 0xF7, 0xFD, 0xFF, 0x6A, 0x19, 0xE8, 0x58, 0xFD, 0xFF, 0xFF, 0x84, 0xC0, 0x75, 0x05,
    0xE9, 0x9F, 0x30, 0xFC, 0xFF, 0xFF, 0x74, 0x24, 0x04, 0xE8, 0x96, 0x30, 0xFC, 0xFF, 0x59, 0xC3 };
#define C5_HOVEL_HONOR 0x494B83u
#define C5_HOVEL_REFLECT 0x494DF1u
typedef void (__cdecl *c5_cdecl1_fn)(void *villager);

static int c5_hovel_patch(void) {
    return vvfp_site_holds(0x46409Eu, C5_HOVEL_REGISTRATION, 5) && vvfp_site_holds(0x46B145u, C5_HOVEL_CHOOSER, 5)
        && vvfp_site_holds(0x494B40u, C5_HOVEL_CAVE_A, (int)sizeof C5_HOVEL_CAVE_A)
        && vvfp_site_holds(0x494DA0u, C5_HOVEL_CAVE_B, (int)sizeof C5_HOVEL_CAVE_B);
}

/* `reflect` 0 Honoring the dead, 1 Reflecting, at the hovel: 1 started, 0 not (no hovel patch, or nobody there). */
static int c5_encampment(int index, int reflect) {
    unsigned char *r = c5_record(index);
    int flag = 0;
    if (r == NULL || !c5_listed(r) || !c5_hovel_patch()) {
        return 0;
    }
    TC0(0x473440u, r);
    if (!reflect) {
        TC2(C5_HOVEL_HONOR, r, 17, (int)(uintptr_t)&flag);
    } else {
        *(int *)(r + 0x1D10) = 29;
        ((c5_cdecl1_fn)(uintptr_t)C5_HOVEL_REFLECT)(r);
    }
    return 1;
}

/* The work rush's busy state at the job's site (cie-v6-binary.md 42), as The Secret City's c3_behave_at; New
   Believers' walk step is type 4 (80 steps of 0x58 bytes at record +0): Harvesting noni a point of the noni area,
   Researching, Health chanting and Praising their own places; then "Needs to sit down" queues its steps, its walk is
   taken out and the job's walk put first. */
static int c5_behave_at(int index, int job, int behaviour) {
    unsigned char *r = c5_record(index);
    unsigned char w[0x58];
    if (!ce_site_pick(&C5_ADAPTER, 5, index, job, w)) {
        return c5_behave(index, behaviour);
    }
    if (!c5_behave(index, behaviour)) {
        return 0;
    }
    ce_queue_at_site(r, 0x58, 80, 4, w);
    return 1;
}

/* ---- Pregnancy: none, a different number of babies, the father --------- */

/* "0 babies": the pregnancy +0x1C4C and its litter +0x1C50 cleared, then
   the stop 0x473440, which also releases the place the pregnancy held
   (0x466420(-1)), as the delivery does.  Babies Made is left as counted. */
static int c5_cancel(int index) {
    unsigned char *r = c5_record(index);
    if (*(int *)(r + 0x1C4C) == 0) {
        return 0;
    }
    *(int *)(r + 0x1C4C) = 0;
    *(int *)(r + 0x1C50) = 0;
    TC0(0x473440u, r);
    return 1;
}

/* The litter +0x1C50 (0 or 1 one baby, 2, 3: the delivery 0x47319A tests
   > 1 and == 3); each added baby only while there is room. */
static int c5_relitter(int index, int litter, ce_result *result) {
    unsigned char *r = c5_record(index);
    int field = *(int *)(r + 0x1C50);
    int babies = field >= 3 ? 3 : field == 2 ? 2 : 1;
    int added = 0;
    if (litter < babies) {
        *(int *)(r + 0x1C50) = litter;
        return 0;
    }
    while (babies < litter && c5_room()) {
        ++babies;
        ++added;
        *(int *)(r + 0x1C50) = babies;
    }
    result->no_room_babies += litter - babies;
    return added;
}

/* The father the delivery hands the creator: name +0x1C10 (0x18 bytes),
   head +0x1C30, body +0x1C2C. */
static int c5_unborn(int index, const ce_change *c) {
    unsigned char *r = c5_record(index);
    if ((c->unborn_head != CE_KEEP && (c->unborn_head < 0 || c->unborn_head >= 30))
        || (c->unborn_body != CE_KEEP && (c->unborn_body < 0 || c->unborn_body >= 30))) {
        return 0;
    }
    if (c->unborn_name[0] != '\0' && !ce_write_name(r + 0x1C10, 0x18, c->unborn_name)) {
        return 0;
    }
    if (c->unborn_head != CE_KEEP) *(int *)(r + 0x1C30) = c->unborn_head;
    if (c->unborn_body != CE_KEEP) *(int *)(r + 0x1C2C) = c->unborn_body;
    return 1;
}

/* ---- Revive ------------------------------------------------------------- */

/* While the game's own Reanimate runs (+0x1CE1 on its villager) its
   stand-in corpse is a present, health-0 record too: nothing is offered or
   revived then. */
static int c5_reanimating(void) {
    int i;
    for (i = 0; i < C5_COUNT; ++i) {
        if (c5_record(i)[0x1CE1] != 0) {
            return 1;
        }
    }
    return 0;
}

/* A body awaiting burial: present, health 0 or less, believer or Heathen.
   (While a Reanimate runs, its stand-in corpse passes this too; the revive
   refuses then.) */
static int c5_skeleton(const unsigned char *r) {
    return r[0x1CD4] != 0 && r[0x1CE1] == 0 && *(const int *)(r + 0x1C40) <= 0;
}

/* Health again: SetHealth 0x4758B0 (cause back to -1), the last-update time
   +0x1C38 to the game clock 0x4036E0 (on 0x425950(); without it the villager
   ages by the time spent dead), then the stop.  The body keeps its own
   record, so no room is needed.  Not while the game's own Reanimate is
   under way: its stand-in corpse is a second body of the same villager. */
static int c5_revive(int index, int health, int cure) {
    unsigned char *r = c5_record(index);
    /* the game object 0x425950 keeps at 0x4DACE0: read, never the getter (which would build it) */
    unsigned char *world = *(unsigned char *volatile *)(uintptr_t)VV5_WORLD_GLOBAL;
    if (c5_reanimating()) {
        return ce_because(CE_WHY_REVIVE);
    }
    if (world == NULL) {
        return 0;
    }
    TC2(0x4758B0u, r + 0x1C34, health, -1);
    *(int *)(r + 0x1C38) = TC0(0x4036E0u, world);
    if (cure) {
        r[0x1C48] = 0;
    }
    TC0(0x473440u, r);
    return 1;
}

static int c5_food(void) { return *(int *)(uintptr_t)C5_FOOD; }
static int c5_tech(void) { return *(int *)(uintptr_t)C5_TECH; }

/* Written directly: the food adder 0x41EB40 multiplies a gain by Food
   Mastery; tech has no floor of its own, so it is kept at 0 or more as the
   stock penalties keep it (0x414D30). */
static void c5_change_food(int op, int amount) {
    int after;
    ce_amount(op, amount, c5_food(), &after);
    *(int *)(uintptr_t)C5_FOOD = after;
}

static void c5_change_tech(int op, int amount) {
    int after;
    ce_amount(op, amount, c5_tech(), &after);
    *(int *)(uintptr_t)C5_TECH = after;
}

/* The noni bushes ([world+0x17D58], ceiling 1000, 0x425F72) and, once item
   5 is done (0x43AE80 on 0x51E008), the crops (+0x17D5C, ceiling 800): the
   stores The River Breaks Its Banks and The Clumsy Heathen add to. */
static int c5_refill(void) {
    unsigned char *world = *(unsigned char **)(uintptr_t)VV5_WORLD_GLOBAL;
    if (world == NULL) {
        return 0;
    }
    if (*(int *)(world + 0x17D58) < 1000) {
        *(int *)(world + 0x17D58) = 1000;
    }
    if (TC1(0x43AE80u, 0x51E008u, 5) & 0xFF) {
        *(int *)(world + 0x17D5C) = 800;
    }
    return 1;
}

/* ---- Food sources ------------------------------------------------------- */

static const ce_value_def C5_VALUES[] = {
    { "Noni bushes", 0, 1000, "One store for every bush; the game's own ceiling is 1000." },
    { "Crops", 0, 800,
      "Only once the Hydroponic Farm is built (before it, the game would draw crops on "
      "the unbuilt farm). The ceiling is 800." },
};

static int c5_farm_built(void) {
    return (TC1(0x43AE80u, 0x51E008u, 5) & 0xFF) != 0;
}

static int c5_value_get(int which, int *now) {
    unsigned char *world = *(unsigned char **)(uintptr_t)VV5_WORLD_GLOBAL;
    if (world == NULL || which < 0 || which > 1 || (which == 1 && !c5_farm_built())) {
        return 0;
    }
    *now = *(int *)(world + (which == 0 ? 0x17D58 : 0x17D5C));
    return 1;
}

/* Plain writes, as the game's own events change them (0x414FB5, 0x41678B);
   the bushes' art is redrawn from the store every frame. */
static int c5_value_set(int which, int amount) {
    unsigned char *world = *(unsigned char **)(uintptr_t)VV5_WORLD_GLOBAL;
    int now;
    if (!c5_value_get(which, &now)) {
        return 0;
    }
    *(int *)(world + (which == 0 ? 0x17D58 : 0x17D5C)) = amount;
    return 1;
}

/* ---- Puzzles ---------------------------------------------------------------

   Item i is {progress, solve time} at 0x51E008 + 8i, done at the threshold
   0x51DF30[i] (filled when the game starts).  Solved goes through the
   game's own Advance 0x43AF80 (thiscall on 0x51E008, the id; ret 4) from
   one short of the threshold, as the item's last step does: it stamps the
   play clock, gives the hut achievements and runs the item's completion --
   or, where the research found the completion needs more than the item
   (The Prison Break, The Tribute Statue), the progress and the play clock
   (0x41ED40 on 0x51D490) written directly.  Unsolved is the game's own
   Reset 0x43AC10 (progress 0 and the item's own reset) or, for the huts and
   the nursery milestone, the progress alone; the solve time back to 0.
   Seen live: The Prison Break's fence and bin follow its progress. */
#define C5P_DIRECT 1           /* solved by the progress and clock alone */
#define C5P_RESET 2            /* unsolved through Reset */
#define C5P_HUT 4              /* refused while a builder is mid-way (handler +0x30) */
#define C5P_NURSERY 8          /* the milestone: solved only once the building is */
#define C5P_NURSERY_HUT 16     /* the building: unsolved only while the milestone is */

typedef struct {
    int id;
    int how;
    unsigned int handler;      /* C5P_HUT: the hut's own object */
} c5_puzzle;

static const ce_puzzle_def C5_PUZZLE_DEFS[] = {
    { "The Nursery School (the milestone, not on the Puzzles screen)", 1, 1,
      "Solved only once the nursery school building is built." },
    { "The Prison Break", 1, 1, NULL },
    { "The Hungry Totem", 1, 1, NULL },
    { "The Knowing Totem", 1, 1, NULL },
    { "The Buried Mausoleum", 1, 0,
      "Not offered as unsolved: graves already in the mausoleum would sit in an undug "
      "one." },
    { "The Blocking Totem", 1, 1, NULL },
    { "The Hollow Totem", 1, 1, NULL },
    { "The Lake", 1, 0,
      "Not offered as unsolved: the lake's creatures would stay in a dead lake." },
    { "The Pain Totem", 1, 1, NULL },
    { "The Rainbow Totem", 1, 1, NULL },
    { "The Tribute Statue", 1, 1, NULL },
    { "The Blind Totem", 1, 1, NULL },
    { "Hut 1 (not on the Puzzles screen)", 1, 1,
      "Refused while a builder is part way through it. Unsolved, the village keeps "
      "everyone it has, but makes no room for more." },
    { "Hut 2 (not on the Puzzles screen)", 1, 1,
      "Refused while a builder is part way through it. Unsolved, the village keeps "
      "everyone it has, but makes no room for more." },
    { "Hut 3 (not on the Puzzles screen)", 1, 1,
      "Refused while a builder is part way through it. Unsolved, the village keeps "
      "everyone it has, but makes no room for more." },
    { "The clothing hut", 1, 1, "Refused while a builder is part way through it." },
    { "The love shack", 1, 1,
      "Refused while a builder is part way through it. Unsolved, no one conceives until "
      "it is built again." },
    { "The nursery school building", 1, 1,
      "Refused while a builder is part way through it. Unsolved only while the nursery "
      "milestone is unsolved." },
};

static const c5_puzzle C5_PUZZLES[] = {
    { 0, C5P_NURSERY, 0 },
    { 2, C5P_DIRECT | C5P_RESET, 0 },
    { 3, C5P_RESET, 0 },
    { 4, C5P_RESET, 0 },
    { 6, 0, 0 },
    { 7, C5P_RESET, 0 },
    { 8, C5P_RESET, 0 },
    { 10, 0, 0 },
    { 11, C5P_RESET, 0 },
    { 12, C5P_RESET, 0 },
    { 14, C5P_DIRECT | C5P_RESET, 0 },
    { 15, C5P_RESET, 0 },
    { 19, C5P_HUT, 0x51DCD8u },
    { 20, C5P_HUT, 0x51DA28u },
    { 21, C5P_HUT, 0x51DBC8u },
    { 22, C5P_HUT, 0x51DAB0u },
    { 23, C5P_HUT, 0x51DB40u },
    { 24, C5P_HUT | C5P_NURSERY_HUT, 0x51DC50u },
};

#define C5_PUZZLE_COUNT ((int)(sizeof C5_PUZZLES / sizeof C5_PUZZLES[0]))
#define C5_PUZZLE_ENTRY(id) ((int *)(uintptr_t)(0x51E008u + 8u * (unsigned int)(id)))
#define C5_THRESHOLD(id) (*(int *)(uintptr_t)(0x51DF30u + 4u * (unsigned int)(id)))

static int c5_item_done(int id) {
    return C5_THRESHOLD(id) >= 1 && C5_PUZZLE_ENTRY(id)[0] >= C5_THRESHOLD(id);
}

static int c5_puzzle_solved(int which) {
    if (which < 0 || which >= C5_PUZZLE_COUNT) {
        return 0;
    }
    return c5_item_done(C5_PUZZLES[which].id);
}

static int c5_puzzle_set(int which, int solved) {
    const c5_puzzle *p;
    int *entry;
    int threshold;
    if (which < 0 || which >= C5_PUZZLE_COUNT) {
        return 0;
    }
    p = &C5_PUZZLES[which];
    entry = C5_PUZZLE_ENTRY(p->id);
    threshold = C5_THRESHOLD(p->id);
    if (threshold < 1) {
        return 0;                      /* the table is not filled yet */
    }
    if ((p->how & C5P_HUT) && *(unsigned char *)(uintptr_t)(p->handler + 0x30) != 0) {
        return 0;                      /* a builder is part way through it */
    }
    if (solved) {
        if ((p->how & C5P_NURSERY) && !c5_item_done(24)) {
            return 0;
        }
        if (p->how & C5P_DIRECT) {
            entry[0] = threshold;
            entry[1] = TC0(0x41ED40u, 0x51D490u);
            return 1;
        }
        entry[0] = threshold - 1;
        TC1(0x43AF80u, 0x51E008u, p->id);
        return entry[0] >= threshold;
    }
    if ((p->how & C5P_NURSERY_HUT) && c5_item_done(0)) {
        return 0;
    }
    if (p->how & C5P_RESET) {
        TC1(0x43AC10u, 0x51E008u, p->id);
    }
    entry[0] = 0;
    entry[1] = 0;
    return 1;
}

static int c5_parents_supported(void) {
    return 1;
}

static int c5_set_parents(int index, const ce_change *c) {
    return ce_set_record_parents(c5_record(index), 0x1BC0, 0x1BD9, 0x19, 23, 0x1BF4, 0x1BF8, 0x1BFC,
                                 0x1C00, 30, 30, c);
}

static const char *const C5_SKILLS[] = {
    "Farming", "Parenting", "Healing", "Research", "Building", "Devotion"
};

typedef int (__cdecl *c5_rand_fn)(int bound);

/* The game's own rand(bound) 0x403660 (cdecl, 0..bound-1). */
static int c5_rand_below(int n) {
    return ((c5_rand_fn)(uintptr_t)0x403660u)(n);
}

/* A villager a question may feature: a believer, never a Heathen. */
static int c5_believer(const unsigned char *r) {
    return !c5_heathen(r);
}

/* What the game makes of a villager: a believer (role +0x1CFC 13: the
   Retired Chief) or a Heathen (+0x1CEC) of the type the game's mask draw
   0x4728C6 shows: role 12 and 14-16 purple, 13 the Heathen Chief, otherwise
   orange +0x1CED, red +0x1CEE or blue; role 17 is the Heathen Mommy. */
static int c5_role(const unsigned char *r, const char **words) {
    int role = *(const int *)(r + 0x1CFC);
    int kind;
    if (!c5_heathen(r)) {
        kind = role == 0xD ? STORY_KIND_RETIRED_CHIEF : STORY_KIND_BELIEVER;
    } else if (role == 0xD) {
        kind = STORY_KIND_HEATHEN_CHIEF;
    } else if (role >= 0xC && role <= 0x10) {
        kind = STORY_KIND_HEATHEN_PURPLE;
    } else if (role == 0x11) {
        kind = STORY_KIND_HEATHEN_MOMMY;
    } else {
        kind = r[0x1CED] != 0 ? STORY_KIND_HEATHEN_ORANGE
             : r[0x1CEE] != 0 ? STORY_KIND_HEATHEN_RED : STORY_KIND_HEATHEN_BLUE;
    }
    switch (kind) {
    case STORY_KIND_BELIEVER: *words = "Believer"; break;
    case STORY_KIND_RETIRED_CHIEF: *words = "Believer, Retired Chief"; break;
    case STORY_KIND_HEATHEN_CHIEF: *words = "Heathen Chief"; break;
    case STORY_KIND_HEATHEN_PURPLE: *words = "Heathen, purple"; break;
    case STORY_KIND_HEATHEN_MOMMY: *words = "Heathen Mommy"; break;
    case STORY_KIND_HEATHEN_ORANGE: *words = "Heathen, orange"; break;
    case STORY_KIND_HEATHEN_RED: *words = "Heathen, red"; break;
    default: *words = "Heathen, blue"; break;
    }
    return kind;
}

/* A new villager to the room predicate and the record count (ce_room_left):
   present, alive, not a Reanimate spirit, not expecting; a believer, or a
   Heathen (the believer-only count 0x4713F0 skips one, the record count
   does not). */
static const ce_probe_field C5_PROBE[] = {
    { 0x1CD4, 1, 1, 1 }, { 0x1C40, 4, 90, 90 }, { 0x1CE1, 1, 0, 0 }, { 0x1C4C, 4, 0, 0 },
    { 0x1CEC, 1, 0, 1 },
};

/* New Believers' villager catch-up 0x472C90 on the villager manager (its one caller, the update 0x4260EB,
   right after the aging 0x46FE90): the running table's -- 0x554148 stock, 0x800000 with 256 Villagers
   (Experimental), whose catch-up walks 256 records and would run past the stock object. */
static void c5_catch_up(void) {
    TC0(0x472C90u, c5_manager());
}

static const ce_birth_layout C5_BIRTH = { 0x1B8Cu, 0x1C3Cu, 0x1C4Cu, 0x1C40u, c5_catch_up };
static int c5_deliver(int index, int *early);

static const ce_adapter C5_ADAPTER = {
    CAP_FOOD | CAP_TECH | CAP_REFILL | CAP_SPAWN | CAP_KILL | CAP_VANISH | CAP_SICK | CAP_PREGNANT | CAP_PREFS
        | CAP_APPEARANCE | CAP_SKILLS | CAP_PARENTS | CAP_TITLE | CAP_MASK | CAP_STATUS
        | CAP_BEHAVIOUR | CAP_SPAWN_NAME | CAP_MALE_PREGNANCY | CAP_SPAWN_FACTION | CAP_VALUES
        | CAP_PUZZLES | CAP_CANCEL | CAP_RELITTER | CAP_UNBORN | CAP_REVIVE | CAP_CHOICE | CAP_FAITH,
    "New Believers",
    0x118, 1600,
    C5_STOCK_COUNT, 0x19, 23,
    0x1B9C, 0x1B90, 0x1B8C, 0x1BB8, 0x1BBC, 0x1F5C, 0x1F68, 0x1C5C,
    0, 1,
    3, 79,
    STORY_PREFERENCES_79,
    30, 30,
    6, 1, C5_SKILLS,
    0x1BC0, 0x1BD9, 0x1BF4, 0x1BF8, 0x1BFC, 0x1C00,
    C5_STATUSES, C5_STATUS_COUNT,
    C5_BEHAVIOURS, (int)(sizeof C5_BEHAVIOURS / sizeof C5_BEHAVIOURS[0]),
    NULL, 0,
    "Not in New Believers:\r\n\r\n"
    "- The puzzles' own Heathens' puzzles are not offered: marked alone, the Heathen at "
    "the heart of each would stay a Heathen. The Hydroponic Farm and The Last Heathen "
    "likewise. (The Heathens themselves can be given any type, at your own risk.)\r\n"
    "- The Buried Mausoleum and The Lake as unsolved (see each one's note).\r\n"
    "- Heathens can not be made sick (the game cures them every moment).\r\n"
    "- The unborn baby's starting skill: what the baby does with it at birth was not "
    "traced to the end, so only the father's name and looks are offered.\r\n"
    "- Actions: none left out; the risky ones are offered marked (Unsafe).\r\n"
    "- Revive: nothing while the game's own Reanimate is under way; buried villagers "
    "(their record is gone) and skeletons that have already crumbled away.\r\n"
    "- Esteemed Elder and Retired Chief are worked out from skills and the chief puzzle.\r\n"
    "- Counting: \"Becomes a believer\", \"Becomes a Heathen\" and new Heathens made here "
    "are not your conversions, so they never count toward the game's trophies (A "
    "Heathen's Prerogative, If You Can't Beat 'Em...) or the Heathens Converted "
    "statistic. Heathens you convert in play count as always.",
    48, 14, 30, 1,
    "Refills the noni bushes and, once the farm is built, the crops.",
    "Your village gains %d food.", "Your village has lost %d food.",
    "Your village has gained %d tech points.", "Your village has lost %d tech points.",
    c5_record, c5_listed, c5_arm_refusal, c5_room, c5_spawn, c5_kill, c5_vanish, c5_sicken,
    c5_conceive, c5_set_status, c5_behave, NULL, c5_food, c5_tech, c5_change_food, c5_change_tech,
    c5_refill, c5_parents_supported, c5_set_parents,
    C5_VALUES, 2, c5_value_get, c5_value_set,
    C5_PUZZLE_DEFS, C5_PUZZLE_COUNT, c5_puzzle_solved, c5_puzzle_set,
    c5_cancel, c5_relitter, c5_unborn,
    c5_skeleton, c5_revive,
    2, 0x1C4C,
    /* The two-choice popup (0x418020): 48 characters, 11 lines for the
       question and 17 for a result (the tallest stock question and result:
       Innovation in Farming's), the title above the result, labels of up
       to 39 characters, as wide as the screen shows whole
       (story_label_widths.h). */
    48, 11, 48, 17, 0, 39, c5_rand_below, c5_believer, c5_role,
    C5_PROBE, (int)(sizeof C5_PROBE / sizeof C5_PROBE[0]),
    c5_set_faith,
    "Do at your own risk: purple, Chief and Heathen Mommy are the roles the game's "
    "puzzles use; giving them to anyone, or changing a puzzle's own Heathen, can change "
    "or break those puzzles.",
    5,
    c5_set_health                                /* the note is for purple, the Chief and the Mommy */,
    c5_deliver,
    c5_behave_at
};

/* ---- Delivery ----------------------------------------------------------- */

static int __fastcall c5_title_id(void *self, void *unused_edx) {
    (void)self;
    (void)unused_edx;
    return C5_TITLE_ID;
}

static int __fastcall c5_body_id(void *self, void *unused_edx) {
    (void)self;
    (void)unused_edx;
    return C5_BODY_ID;
}

/* Blessings Day (0x49762C) with: +0x08 / +0x0C the custom ids and +0x30
   apply doing nothing; its prepare (+0x38) already does nothing. */
static void *c5_custom_object(void) {
    static const int slots[3] = { 2, 3, 12 };
    void *functions[3];
    if (ce_deliver_object(5, C5_STRING_TABLE, C5_TITLE_ID, C5_BODY_ID, 0) == NULL) {
        return NULL;
    }
    functions[0] = (void *)c5_title_id;
    functions[1] = (void *)c5_body_id;
    functions[2] = (void *)ce_object_nothing;
    return ce_build_object(0x49762Cu, slots, functions, 3);
}

/* A question (story_objects.inc): a copy of the first two-choice event's
   vtable (0x497D34) with the custom ids, featuring the picked or a random living believer. */
static void *c5_choice_object(void) {
    return choice_object(5, C5_STRING_TABLE, C5_TITLE_ID, C5_BODY_ID, 0, 0x497D34u,
                         (void *)c5_title_id);
}

/* ---- Title ---------------------------------------------------------------

   The HUD 0x442CE0 builds the title in [esp+0x24] for the record in ESI and
   reaches 0x44319E `mov ecx,[ebp+0xE0]` before setting the label. */
static void __cdecl c5_title(const unsigned char *record, char *buffer) {
    const char *custom = titles_lookup(5, record);
    if (custom != NULL) {
        lstrcpynA(buffer, custom, VV_TITLE_BYTES);
    }
}

__declspec(naked) static void c5_title_stub(void) {
    __asm {
        pushad
        lea eax, [esp + 0x20 + 0x24]
        push eax
        push esi
        call c5_title
        add esp, 8
        popad
        mov ecx, dword ptr [ebp + 0xE0]
        push 0x4431A4
        ret
    }
}

/* C5_ADAPTER with the executable's own slot count (150, or 256 with 256
   Villagers). */
static const ce_adapter *c5_adapter(void) {
    static ce_adapter adapter;
    static int ready;
    if (!ready) {
        adapter = C5_ADAPTER;
        adapter.record_count = c5_count();
        ready = 1;
    }
    return &adapter;
}

/* cie-v6-binary.md 23: the babies born now by the game's own delivery (ce_birth_now). */
static int c5_deliver(int index, int *early) {
    return ce_birth_now(&C5_ADAPTER, &C5_BIRTH, index, early);
}
