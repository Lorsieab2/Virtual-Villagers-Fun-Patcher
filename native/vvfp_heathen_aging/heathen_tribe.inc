/* heathen_tribe.inc -- part of vvfp_heathen_aging.c (included once, after the births' helpers): "Heathen Tribe
   Expansion and Evolution"'s visible embraces, visible nursing, the tribe's size and its masks (the owner,
   2026-11-27/28).  Only with the row's flag (g_evo).

   THE STOCK GAME (read from the stock executable with capstone).
     The believers' embrace.  The job dispatcher's embrace case (0x46CC93) asks the partner search 0x470A10 (a
     living believer, +0x1CEC 0, not sick, not expecting, of the other sex, 18 or older -- 0x470A53 -- and the
     partner under 50, 0x470A8F); the partner is stopped and given behaviour 6 ("Waiting for someone", 0x45CFD0:
     gesture 0x3C of animation 0), the seeker walks to the partner's spot +10 down (0x4745A0, distance 300) and is
     given behaviour 5 (0x45D010: "Embracing", string 0x193; the embrace step 0x474CE0, type 0x10; gesture 1).  The
     embrace step's case of the step runner (0x473853) calls 0x4689A0: whoever stands at the seeker's spot
     (0x4705D0), the checks of 0x468A00 (both healthy, not sick, 18 or older, not expecting, of two sexes; the Love
     Shack, project 23, built, else "The love shack has not been completed!"), the seeker's Parenting skill check
     0x46B270, and then both are given behaviour 7 (0x458060: walk area 0x19 into the Love Shack, step 0x0F, a stay
     of rand(100) % 3 + 5, step 0x11) and the believers' conception gate: rand(300) + 50 - 50 x Medicine <= the
     seeker's Parenting (the first baby's tip skips it), neither a woman 50 or older, then 0x467D20 -> the conception
     0x465E00 with the woman as the carrier.  The load-time catch-up does the same at once (0x46E078..0x46E19B).
     0x467D20's baby skill: the woman's best skill (0x4755C0), on 1 in 50 the man's; its value rand(3) + 5, or + 4
     when both bests are the same.
     The conception 0x465E00 (forced: its seventh argument 1 skips the room check 0x472BD0 and the statistics' births
     0x51D360) sets the litter by MEDICINE (0x465EC6..0x465F2D): one; at Medicine 3, rand(100) < 7 a multiple birth,
     of which rand(100) < 25 triplets (0x51D384 counted), else twins (0x51D380 counted).  It adds Parenting to the
     carrier (0x475730).  The birth comes 40 units later (0x4730AF: conception + 0x28 < processed age), the child
     made at age 40 (two years: "A mother cares for her child until age two"); until then the carrier NURSES: at
     every queue's end a carrier holds the baby (0x473563: carry 3; a believer through 0x466470), and the believers'
     action picker (0x46F0FD) gives a carrier the mothers' routine 0x46A1D0 -- in the rain behaviour 0x2B or 0x4A
     (by the rain preference 0x42), else on 80% of the picks one of 0x43 ("Taking care of her baby"), 0x42, 0x7E
     (once game +0x17D58 is over 15), 0x76, 0x77, 0xD4, 0xD5 (washing, changing, showing baby the beach, the herbs,
     the statue, the stream ...).  Those scripts hold only the game's look steps (walks, gestures, animations, the
     types 3, 9, 0x0B, 0x0F, 0x11, 0x18, 0x1C, 0x23-0x25, 0x28, 0x2C -- never the work step 0x14, the skill check 0x0A
     or the job types 0x12, 0x13, 0x1F-0x22 the catch-up's 0x473B30 does): nothing of the believers is touched.  The
     Heathen AI 0x46E9E0 gives a Heathen carrier only the carry (0x46EAB8..0x46EAC8) and its camp role.
     Medicine's other nursing effect is none: the 40 units are fixed (0x4730BA).

   WHAT THIS DOES.
     EMBRACES (in place of the old invisible roll).  With "Heathen tribe size" on or off (the owner, 2026-12-11:
     "it's independent of the population growth rules"; off, only the room kept for believers bounds them):
     THE BIRTHS' TIMER (the owner, 2026-12-06: "make it like 4-8 hours. something visibly
     obvious but not explosive"; heathen_evo.h section 2) waits 40-80 units of the village's clock at 1x (10 units an hour), then 1 or
     2 conceptions are due, then it waits again; it stands still in a famine (food 0 or less) and while a
     conception is due.  Each due conception picks, at random (a pair Heathen Life says embraces now first), one
     pair who may have a baby: a Heathen couple of a woman and a man, or a Heathen whose title says Parent (the Details
     panel's rule: the highest skill by 0x4755C0, or the job's +0x1C74, is Parenting at 20 or more; the owner: "heathens
     whose skill says Parent can embrace eligible heathen candidates too") with any Heathen of the other sex who is
     not their kin; the woman 14 to 45 and not expecting, the man an adult; both living aging Heathens, not sick, not
     held, not already embracing, not the Heathen Mommy, and a puzzle Heathen only once that puzzle is solved (until
     then they keep their stock life).  The partner is given the believers' behaviour 6 ("Waiting for someone"),
     the seeker the believers' embrace look without its embrace step (stopped, "Embracing", the walk to the partner's
     spot +10 down at distance 300, gesture 1 of animation 0): the step 0x10 would run 0x468A00's believer checks,
     messages and the statistics' births.  At each look after (every 250 ms), when the two stand within
     EMBRACE_NEAR pixels: the conception, then both the believers' behaviour 7 into the Love Shack once it is built
     (project 23), else an embrace look where they stand (stopped, "Embracing", gesture 1, a wait, gesture 1).  An
     embrace that has not met in EMBRACE_UNITS units, or whose pair is no longer free, is given up, and its
     conception is due again (an embrace never adds a conception: the timer alone gives them).  A look that
     brings more than CATCH_UP_UNITS units (the load-time catch-up) conceives at once, as the game's catch-up does.
     The CONCEPTION is the game's own 0x465E00, forced, with 0x467D20's baby skill and value, the woman the carrier:
     the litter is the believers' own Medicine rule (single below Medicine 3; 5.25% twins and 1.75% triplets at
     Medicine 3), as many as the room and the tribe size let in; the statistics' twins and triplets put back; the
     mother kept as expecting; its Conception record written (WriteParentageRecordWithFather) -- births are never
     logged as conceptions are, only by the Birth record at the birth (deliver).  The believers' Parenting gate is
     not applied: the owner's rate is the rate.  A same-sex couple has babies only through island events.
     NURSING.  A Heathen carrier of a baby this companion conceived (never a puzzle Heathen: the Heathen Mommy keeps
     her stock infant) is given the believers' mothers' routine 0x46A1D0 by the Heathen AI (the splice at 0x46EAB8),
     holding the baby as the stock Heathen carry does, until the birth 40 units after the conception, as believers.
     THE TRIBE'S SIZE (heathen_evo.h: tribe_max, room_kept, change_tenths).  Conceptions and arrivals add only while
     the camp (living Heathens and babies on the way) is under tribe_max and room_kept records stay free; a group
     is cut to what fits and none comes at the limit; nobody is removed.  ARRIVALS (the owner, 2026-12-05: "new
     heathens can spawn in groups of 3-5, every 6-8 hours"): the arrivals' timer waits 60-80 units at 1x, then a
     group of 3-5 comes (heathen_evo.h section 2).  CHILDREN: while the camp holds fewer children (under 14, babies
     on the way counted) than a tenth of its size (tribe_max, or the camp itself; at least 2), with the tribe size
     on an arrival is a family with children.
     MASKS: the caps (vvfp_heathen_aging.c mask_free); every orange or red Heathen child is labelled "Rascal" (the
     panel's child title, the splice at 0x4430C6: the stock tests only the orange byte); PURPLE MASTERS: a Heathen of
     the camp's own roles (0-11, no role for show) whose skill reaches 100 takes that skill's purple mask, the first
     to master it, one a skill, through the Origins mask store (store_mask: only with "VVFP Origins Icons.dll" and
     "VVFP Heathens Keep Masks.dll" in the game); when they die, convert or leave, the next master of the skill may.
     Taking the mask, and giving it up at a death or a disappearance, each has its "Mask changed" record
     (VvfpCauseHeathenMask, marked a Heathen, the skill named); a convert keeps it as a believer (Heathens Keep
     Their Masks), the conversion's own records saying so.
     Titles are the game's: a Heathen master of the camp shows "Master <skill>" by the panel's rank (with Esteemed
     Elders' row a Heathen is never an Esteemed Elder), the puzzle Heathens their own titles -- except the purple
     Devotion master's, set through Story Upgrades (devotee_titled below): "Esteemed Isolan Devotee" for the first
     one ever, "Isolan Master Devotee" later; "Esteemed Heathen Devotee" and "Heathen Master Devotee" without the
     Guardians of Isola Rewrite.

   The tribe file: Data\Heathen Tribe\Heathen Tribe - Save <S>.dat (heathen_evo.h section 5), written through
   sidecar_io.h; the Rascal caps drawn once from this companion's own numbers; the timers' waits left and the
   conceptions due (version 2), so a reload goes on where the village was. */

#ifndef R_SICK
#define R_SICK 0x1C48u
#endif
#define R_HELD 0x1CD6u
#define R_BEHAVIOUR 0x1D10u
#define R_DOING 0x1D14u
#define R_DOING_CAP 0x27u
#define R_JOB_SKILL 0x1C74u             /* the ticked job's skill, -1 none (the panel 0x442E96) */

#define G_BEHAVIOUR 0x465580u           /* thiscall on the record: (behaviour, char *); ret 8 */
#define G_POSITION 0x466350u            /* thiscall on the record: (int out[2]) -> out; ret 4 */
#define G_TEXTS 0x450D40u               /* cdecl: the string table */
#define G_TEXT 0x4506D0u                /* thiscall on it: (id) -> char *; ret 4 */
#define G_WALK_POINT 0x4745A0u          /* (x, y, distance, 0); ret 0x10 */
#define G_GESTURE 0x474450u             /* (count, animation); ret 8 */
#define G_WAIT 0x4747E0u                /* (seconds); ret 4 */
#define G_START 0x473590u               /* start the queue */
#define G_MOTHERS 0x46A1D0u             /* thiscall on the AI object: al, a mothers' behaviour given */
#define B_WAITING 6                     /* 0x45CFD0 */
#define B_LOVE_SHACK 7                  /* 0x458060 */
#define T_EMBRACING 0x193
#define P_LOVE_SHACK 23
#define CAMP_WANDER 0x9C                /* the Heathens' own behaviour id (0x46F00C), as Heathen Life's looks */
#define CARRY_BABY 3
#define SKILL_PARENTING 1
#define PARENT_TITLE_FROM 20            /* the panel's skill title from 20 (0x442F01) */

#define EMBRACE_MAX 4                   /* embraces under way at once */
#define EMBRACE_NEAR 40                 /* pixels: met */
#define EMBRACE_UNITS 3                 /* given up after this many units of the village's clock */
#define CATCH_UP_UNITS 20               /* more units in one look: the load-time catch-up, conceived at once */

typedef int (__fastcall *tc3_fn)(void *self, void *unused_edx, int a, int b, int c);
typedef int (__fastcall *tc4_fn)(void *self, void *unused_edx, int a, int b, int c, int d);
typedef int *(__fastcall *position_fn)(void *self, void *unused_edx, int *out);
typedef void *(__cdecl *texts_fn)(void);
typedef const char *(__fastcall *text_fn)(void *self, void *unused_edx, int id);

/* ---- the tribe file ----------------------------------------------------------------------------------------- */

static unsigned int g_tribe_words[HE_TRIBE_WORDS];   /* 0 the orange Rascals' cap, 1 the red, 2..7 the masters,
                                                        8..10 the timers (heathen_evo.h section 5) */
static int g_tribe_slot;
static int g_tribe_blocked;
static int g_tribe_dirty;
static vv_sidecar_gate g_tribe_gate;
static DWORD g_tribe_synced_at;
#define TRIBE_MASTERS_END 8u            /* words 2..7: the purple masters' identities */
static unsigned int g_tribe_buffer[HE_TRIBE_HEADER / 4u + HE_TRIBE_WORDS + 1u];

static int tribe_path(int slot, char *out, int make) {
    return data_path(slot, out, make, HE_TRIBE_FOLDER, HE_TRIBE_FILE);
}

/* Version 3 (12 words), 2 (11 words: no first Devotee yet) or 1 (8 words: no timers yet). */
static int valid_tribe(const unsigned char *data, DWORD len, void *ctx) {
    const unsigned int *u = (const unsigned int *)data;
    int v3 = len == HE_TRIBE_HEADER + HE_TRIBE_WORDS * 4u && u[1] == HE_TRIBE_VERSION && u[3] == HE_TRIBE_WORDS;
    int v2 = v3 || (len == HE_TRIBE_HEADER + HE_TRIBE_WORDS_2 * 4u && u[1] == HE_TRIBE_VERSION_2
                    && u[3] == HE_TRIBE_WORDS_2);
    int v1 = len == HE_TRIBE_HEADER + HE_TRIBE_WORDS_1 * 4u && u[1] == HE_TRIBE_VERSION_1
        && u[3] == HE_TRIBE_WORDS_1;
    if ((!v1 && !v2) || u[0] != HE_TRIBE_MAGIC || u[2] != HA_GAME || u[4] != (unsigned int)*(const int *)ctx) {
        return 0;
    }
    if (v2 && u[5 + HE_TRIBE_BIRTHS_DUE] > HE_BIRTHS_DUE_MAX) {
        return 0;
    }
    return u[5] >= HE_RASCAL_CAP_MIN && u[5] <= HE_RASCAL_CAP_MAX && u[6] >= HE_RASCAL_CAP_MIN
        && u[6] <= HE_RASCAL_CAP_MAX;
}

static void tribe_caps_follow(void) {
    g_rascal_cap[0] = (int)g_tribe_words[0];
    g_rascal_cap[1] = (int)g_tribe_words[1];
}

static void read_tribe(int slot) {
    char path[MAX_PATH];
    DWORD got = 0;
    int status;
    vv_sidecar_gate_bind(&g_tribe_gate, slot);
    g_tribe_blocked = 0;
    memset(g_tribe_words, 0, sizeof g_tribe_words);
    if (!tribe_path(slot, path, 0)) {
        vv_sidecar_gate_block(&g_tribe_gate);
        g_tribe_blocked = 1;
        return;
    }
    status = vv_sidecar_load(&g_tribe_gate, path, (unsigned char *)g_tribe_buffer, sizeof g_tribe_buffer, &got,
                             valid_tribe, &slot);
    g_tribe_blocked = status == VV_SIDECAR_LOAD_BLOCKED;
    if (status == VV_SIDECAR_LOAD_VALID) {
        memcpy(g_tribe_words, g_tribe_buffer + 5, g_tribe_buffer[3] * 4u);   /* an older file: the words it lacks 0 */
        if (g_tribe_buffer[1] != HE_TRIBE_VERSION) {
            g_tribe_dirty = 1;                          /* written back as version 3 */
        }
    } else if (!g_tribe_blocked) {
        /* A village seen for the first time (or its file set aside): its Rascal caps, fixed from now on. */
        g_tribe_words[0] = (unsigned int)(HE_RASCAL_CAP_MIN + he_below(HE_RASCAL_CAP_MAX - HE_RASCAL_CAP_MIN + 1));
        g_tribe_words[1] = (unsigned int)(HE_RASCAL_CAP_MIN + he_below(HE_RASCAL_CAP_MAX - HE_RASCAL_CAP_MIN + 1));
        g_tribe_dirty = 1;
    }
    if (!g_tribe_blocked) {
        tribe_caps_follow();
    }
    g_tribe_synced_at = GetTickCount() - HA_WRITE_MS;
}

static int g_embrace_count;            /* the embraces under way (below) */

static void write_tribe(int slot, int now) {
    unsigned int header[5], words[HE_TRIBE_WORDS];
    const void *parts[2];
    DWORD sizes[2];
    char path[MAX_PATH];
    if (!g_tribe_dirty || slot == 0 || slot != g_tribe_slot || g_tribe_blocked
        || !vv_sidecar_gate_ready(&g_tribe_gate, slot) || (!now && GetTickCount() - g_tribe_synced_at < HA_WRITE_MS)
        || !tribe_path(slot, path, 1)) {
        return;
    }
    g_tribe_synced_at = GetTickCount();
    header[0] = HE_TRIBE_MAGIC;
    header[1] = HE_TRIBE_VERSION;
    header[2] = HA_GAME;
    header[3] = HE_TRIBE_WORDS;
    header[4] = (unsigned int)slot;
    parts[0] = header;
    sizes[0] = sizeof header;
    /* The conceptions whose embraces are under way are still owed (Codex, PR #929): the file keeps them as due, so
       a quit or a village switch mid-walk never loses one (within the file's HE_BIRTHS_DUE_MAX). */
    memcpy(words, g_tribe_words, sizeof words);
    words[HE_TRIBE_BIRTHS_DUE] += (unsigned int)g_embrace_count;
    if (words[HE_TRIBE_BIRTHS_DUE] > HE_BIRTHS_DUE_MAX) {
        words[HE_TRIBE_BIRTHS_DUE] = HE_BIRTHS_DUE_MAX;
    }
    parts[1] = words;
    sizes[1] = sizeof words;
    if (vv_sidecar_publish(&g_tribe_gate, path, parts, sizes, 2)) {
        g_tribe_dirty = 0;
    }
}

/* The slot's tribe file read when the village's slot is first seen (a lock retried on the gate's throttle); changes
   written at most once a second. */
static void keep_tribe(void) {
    if (g_file_slot == 0) {
        return;
    }
    if (g_tribe_slot != g_file_slot) {
        g_tribe_slot = g_file_slot;
        g_tribe_dirty = 0;
        read_tribe(g_tribe_slot);
    } else if (g_tribe_blocked && !vv_sidecar_gate_throttled(&g_tribe_gate)) {
        read_tribe(g_tribe_slot);
    }
    write_tribe(g_tribe_slot, 0);
}

/* The last village's tribe file written now (a Change Tribe, before its pieces are forgotten). */
static void flush_tribe(void) {
    write_tribe(g_tribe_slot, 1);
}

/* A master's identity follows the villager (follow_identities' rekey). */
static void tribe_rekey(unsigned int from, unsigned int to) {
    unsigned int k;
    for (k = 2; k < HE_TRIBE_WORDS; ++k) {
        if ((k < TRIBE_MASTERS_END || k == HE_TRIBE_FIRST_DEVOTEE) && g_tribe_words[k] == from && from != 0u) {
            g_tribe_words[k] = to;              /* the purple masters, and the first Devotee (Codex, #936) */
            g_tribe_dirty = 1;
        }
    }
}

/* ---- the game's look steps (the believers' scripts' own adders) ------------------------------------------------ */

static void say(unsigned char *record, int text) {
    void *table = ((texts_fn)(UINT_PTR)G_TEXTS)();
    const char *words = ((text_fn)(UINT_PTR)G_TEXT)(table, NULL, text);
    unsigned int i = 0;
    if (words != NULL) {
        for (; i + 1u < R_DOING_CAP && words[i] != '\0'; ++i) {
            record[R_DOING + i] = (unsigned char)words[i];
        }
    }
    record[R_DOING + i] = 0;
}

static void give_behaviour(unsigned char *record, int behaviour) {
    char flag = 0;                                  /* the stock callers' local byte, 0 */
    ((tc0_fn)(UINT_PTR)G_STOP)(record, NULL);
    ((tc2_fn)(UINT_PTR)G_BEHAVIOUR)(record, NULL, behaviour, (int)(UINT_PTR)&flag);
}

static void spot_of(const unsigned char *record, int *x, int *y) {
    int at[2] = { 0, 0 };
    int *p = ((position_fn)(UINT_PTR)G_POSITION)((void *)record, NULL, at);
    *x = p[0];
    *y = p[1];
}

/* 0x45D010's look, without its embrace step: walk to the partner's spot +10 down -- or, when the game's router cannot
   reach that point, to the nearest point beside it it can reach (native/shared/reachable_goal.h) -- and gesture. */
static void look_embrace_walk(unsigned char *seeker, const unsigned char *partner) {
    int x, y;
    spot_of(partner, &x, &y);
    ((tc0_fn)(UINT_PTR)G_STOP)(seeker, NULL);
    *(int *)(seeker + R_BEHAVIOUR) = CAMP_WANDER;
    say(seeker, T_EMBRACING);
    y += 10;
    rg_reachable_goal(&RG_VV5, seeker, &x, &y);
    ((tc4_fn)(UINT_PTR)G_WALK_POINT)(seeker, NULL, x, y, 300, 0);
    ((tc2_fn)(UINT_PTR)G_GESTURE)(seeker, NULL, 1, 0);
    ((tc0_fn)(UINT_PTR)G_START)(seeker, NULL);
}

/* No Love Shack yet: the embrace where they stand. */
static void look_embrace_here(unsigned char *record) {
    ((tc0_fn)(UINT_PTR)G_STOP)(record, NULL);
    *(int *)(record + R_BEHAVIOUR) = CAMP_WANDER;
    say(record, T_EMBRACING);
    ((tc2_fn)(UINT_PTR)G_GESTURE)(record, NULL, 1, 0);
    ((tc1_fn)(UINT_PTR)G_WAIT)(record, NULL, 3);
    ((tc2_fn)(UINT_PTR)G_GESTURE)(record, NULL, 1, 0);
    ((tc0_fn)(UINT_PTR)G_START)(record, NULL);
}

/* ---- who may embrace ---------------------------------------------------------------------------------------- */

typedef struct {
    int seeker, partner;
    unsigned int seeker_who, partner_who;
    unsigned int units;
} he_embrace;
static he_embrace g_embrace[EMBRACE_MAX];

static int embracing(int index) {
    int k;
    for (k = 0; k < g_embrace_count; ++k) {
        if (g_embrace[k].seeker == index || g_embrace[k].partner == index) {
            return 1;
        }
    }
    return 0;
}

/* A living aging adult Heathen free to embrace now. */
static int free_to_embrace(const unsigned char *r) {
    int role = i32(r, R_ROLE), puzzle = puzzle_of_role(role);
    return r[R_FACTION] != 0 && living(r) && ages(r) && i32(r, R_AGE) >= ADULT && !mommy_waits(r)
        && (puzzle == 0 || puzzle_done(puzzle)) && r[R_SICK] == 0 && r[R_HELD] == 0 && i32(r, R_PREGNANT) == 0
        && !embracing(rec_index(r));
}

/* The panel's skill title (0x442E8B..0x442F01): the ticked job's skill, else the highest by 0x4755C0 (a skill
   wins when above the best so far cut to a whole number); a title only from 20. */
static int titled_parent(const unsigned char *r) {
    const float *skills = (const float *)(r + R_SKILLS);
    int best = -1, whole = 0, k, job = i32(r, R_JOB_SKILL);
    for (k = 0; k < 6; ++k) {
        if (skills[k] > (float)whole) {
            whole = (int)skills[k];
            best = k;
        }
    }
    if (job >= 0 && job < 6) {
        best = job;
        whole = (int)skills[job];
    }
    return best == SKILL_PARENTING && whole >= PARENT_TITLE_FROM;
}

/* 1 when the two may have a baby now: a woman who could conceive and a man (either order), not kin. */
static int baby_pair(const unsigned char *a, const unsigned char *b) {
    const unsigned char *woman = i32(a, R_SEX) == 1 ? a : b, *man = woman == a ? b : a;
    return i32(woman, R_SEX) == 1 && i32(man, R_SEX) != 1 && could_conceive(woman) && !kin(a, b);
}

#define PAIRS_MAX 512

/* A pair already embracing (the owner, 2026-12-05: "parent heathens can autonomously embrace ~20% of the time
   following the heathen conception rule"; Heathen Life shows those look-only embraces and, when it exports
   HE_LIFE_EMBRACING_EXPORT, says who embraces whom): when the births' timer is due, the first of the eligible pairs
   who embrace now, else `k` (the random pick).  Only which pair, never whether: the timer alone gives conceptions. */
static int embracing_pair(const int *first, const int *second, int n, int k) {
    HMODULE life = GetModuleHandleA(HE_LIFE_DLL);
    he_embracing_fn embracing_now = life != NULL
        ? (he_embracing_fn)(void *)GetProcAddress(life, HE_LIFE_EMBRACING_EXPORT) : NULL;
    int j;
    if (embracing_now == NULL) {
        return k;
    }
    for (j = 0; j < n; ++j) {
        if (embracing_now(first[j]) == second[j] || embracing_now(second[j]) == first[j]) {
            return j;
        }
    }
    return k;
}

/* One pair who may embrace, at random: a couple of a woman and a man, or a Heathen titled Parent with any free
   Heathen of the other sex who is not their kin.  0 none. */
static int pick_pair(int *seeker, int *partner) {
    static int first[PAIRS_MAX], second[PAIRS_MAX];
    unsigned int i, j;
    int n = 0, k;
    for (i = 0; i < g_slots && i < 256u; ++i) {
        unsigned char *r = rec_at((int)i), *m;
        if (!free_to_embrace(r)) {
            continue;
        }
        if (i32(r, R_SEX) == 1 && (m = partner_man(r)) != NULL && free_to_embrace(m) && baby_pair(r, m)
            && n < PAIRS_MAX) {
            int her_first = he_below(2) != 0;                    /* either of the couple seeks the other */
            first[n] = her_first ? (int)i : rec_index(m);
            second[n] = her_first ? rec_index(m) : (int)i;
            ++n;
        }
        if (!titled_parent(r)) {
            continue;
        }
        for (j = 0; j < g_slots && j < 256u && n < PAIRS_MAX; ++j) {
            const unsigned char *c = rec_at((int)j);
            if (j != i && free_to_embrace(c) && i32(c, R_SEX) != i32(r, R_SEX) && baby_pair(r, c)
                && partner_of(r) != c) {
                first[n] = (int)i;
                second[n++] = (int)j;
            }
        }
    }
    if (n == 0) {
        return 0;
    }
    k = he_below((unsigned int)n);
    k = embracing_pair(first, second, n, k);
    *seeker = first[k];
    *partner = second[k];
    return 1;
}

/* ---- the conception ----------------------------------------------------------------------------------------- */

static int best_skill(const unsigned char *r) {          /* 0x4755C0 */
    const float *skills = (const float *)(r + R_SKILLS);
    int best = -1, whole = 0, k;
    for (k = 0; k < 6; ++k) {
        if (skills[k] > (float)whole) {
            whole = (int)skills[k];
            best = k;
        }
    }
    return best;
}

/* In a catch-up, how many units before the catch-up's end the conception being made fell due (growth), and the
   catch-up's units: the conception is dated then, so its birth comes when the same time played would bring it
   ("catch up is the most important thing"). */
static unsigned int g_conceive_ago, g_conceive_units;

/* A woman's age at the end of the catch-up under way: her age, plus the catch-up's units her own age credit has not
   given her yet (the game credits each record in turn, in any order; Codex, PR #929). */
static int age_at_catch_up_end(const unsigned char *woman) {
    int index = rec_index(woman);
    unsigned int had = index >= 0 && index < 256 ? g_credit_since[index] : g_conceive_units;
    return i32(woman, R_AGE) + (int)(had >= g_conceive_units ? 0u : g_conceive_units - had);
}

/* The woman conceives by the man: the game's own conception, forced, with 0x467D20's baby skill and value; the
   litter its Medicine rule, as many as fit; the statistics' counters put back; the Conception record.  1 done. */
static int conceive(unsigned char *woman, unsigned char *man) {
    int twins, triplets, babies, wb, mb, skill, value, fit = tribe_fit(3);
    if (!could_conceive(woman) || fit < 1) {
        return 0;
    }
    wb = best_skill(woman);
    mb = best_skill(man);
    skill = he_below(50) == 0 ? mb : wb;
    value = he_below(3) + (wb == mb && mb != -1 ? 4 : 5);
    twins = *(volatile int *)(UINT_PTR)G_TWINS;
    triplets = *(volatile int *)(UINT_PTR)G_TRIPLETS;
    ((tc7_fn)(UINT_PTR)G_CONCEIVE)(woman, NULL, i32(man, R_LINEAGE), skill, value, (int)(UINT_PTR)(man + R_NAME),
                                   i32(man, R_HEAD), i32(man, R_BODY), 1);
    *(volatile int *)(UINT_PTR)G_TWINS = twins;
    *(volatile int *)(UINT_PTR)G_TRIPLETS = triplets;
    if (i32(woman, R_PREGNANT) == 0) {
        *(int *)(woman + R_PREGNANT) = i32(woman, R_PROCESSED) > 0 ? i32(woman, R_PROCESSED) : 1;
    }
    if (g_conceive_units > 0u) {
        /* the catch-up's own time, from her age at its end (never her age before it): born as played */
        int dated = age_at_catch_up_end(woman) - (int)g_conceive_ago;
        *(int *)(woman + R_PREGNANT) = dated > 0 ? dated : 1;
    }
    babies = i32(woman, R_LITTER);
    babies = babies < 1 ? 1 : babies > 3 ? 3 : babies;
    *(int *)(woman + R_LITTER) = babies < fit ? babies : fit;   /* as many as the room and the tribe size let in */
    known_put(identity(woman), KIND_EXPECTING);
    log_conception(woman, man);
    return 1;
}

static int conceive_pair(int a, int b) {
    unsigned char *x = rec_at(a), *y = rec_at(b);
    return i32(x, R_SEX) == 1 ? conceive(x, y) : conceive(y, x);
}

/* ---- the embraces under way --------------------------------------------------------------------------------- */

static void embrace_drop(int k) {
    memmove(&g_embrace[k], &g_embrace[k + 1], sizeof g_embrace[0] * (size_t)(g_embrace_count - k - 1));
    --g_embrace_count;
    g_tribe_dirty = 1;                                  /* the conceptions owed in the file follow (write_tribe) */
}

/* A due conception: one pair embraces (live: the walk, then the conception when they meet; in the catch-up at once).
   1 when it was made or its embrace began, 0 no pair may now. */
static int embrace_one(int at_once) {
    int a, b;
    if (g_embrace_count >= EMBRACE_MAX || !pick_pair(&a, &b)) {
        return 0;
    }
    if (at_once) {
        return conceive_pair(a, b);
    }
    give_behaviour(rec_at(b), B_WAITING);
    look_embrace_walk(rec_at(a), rec_at(b));
    g_embrace[g_embrace_count].seeker = a;
    g_embrace[g_embrace_count].partner = b;
    g_embrace[g_embrace_count].seeker_who = identity(rec_at(a));
    g_embrace[g_embrace_count].partner_who = identity(rec_at(b));
    g_embrace[g_embrace_count].units = 0;
    ++g_embrace_count;
    return 1;
}

static void birth_due_again(void);

/* One embrace's pair still free for it (the same two, living, not sick, held or expecting, a baby pair). */
static int embrace_holds(const he_embrace *e) {
    const unsigned char *a = rec_at(e->seeker), *b = rec_at(e->partner);
    return identity(a) == e->seeker_who && identity(b) == e->partner_who && a[R_FACTION] != 0 && b[R_FACTION] != 0
        && living(a) && living(b) && a[R_SICK] == 0 && b[R_SICK] == 0 && a[R_HELD] == 0 && b[R_HELD] == 0
        && i32(a, R_PREGNANT) == 0 && i32(b, R_PREGNANT) == 0 && baby_pair(a, b);
}

static void embraces_follow(void) {
    int k;
    for (k = g_embrace_count; k-- > 0;) {
        he_embrace *e = &g_embrace[k];
        int ax, ay, bx, by;
        if (!embrace_holds(e)) {
            embrace_drop(k);
            birth_due_again();                          /* its conception is still the timer's to give */
            continue;
        }
        spot_of(rec_at(e->seeker), &ax, &ay);
        spot_of(rec_at(e->partner), &bx, &by);
        if ((ax - bx) * (ax - bx) + (ay - by) * (ay - by) <= EMBRACE_NEAR * EMBRACE_NEAR) {
            unsigned char *a = rec_at(e->seeker), *b = rec_at(e->partner);
            embrace_drop(k);
            if (!conceive_pair(rec_index(a), rec_index(b))) {
                birth_due_again();                      /* the tribe filled meanwhile: due again */
            }
            if (puzzle_done(P_LOVE_SHACK)) {
                give_behaviour(a, B_LOVE_SHACK);        /* 0x468B50..0x468B76: both into the Love Shack */
                give_behaviour(b, B_LOVE_SHACK);
            } else {
                look_embrace_here(a);
                look_embrace_here(b);
            }
            continue;
        }
        e->units += g_clock_units;
        if (e->units > EMBRACE_UNITS) {
            embrace_drop(k);                            /* never met: given up, the conception due again */
            birth_due_again();
        }
    }
}

/* ---- the births' timer (heathen_evo.h section 2; the owner, 2026-12-05) --------------------------------------- */

/* `base` units at 1x, scaled by a slider's tenths and, while the tribe size is on, by "How often the tribe changes"
   (2x: half as long), at least one unit.  With the size off that control is grayed out in Settings and its kept
   value never counts (only the births reach here then: arrivals roll instead). */
static unsigned int scaled_wait(unsigned int base, unsigned int tenths) {
    unsigned int change = g_tribe_max > 0 ? g_change_tenths : HE_CHANGE_DEFAULT;
    unsigned int scale = tenths * change;                   /* 100 at 1x of both */
    unsigned int wait = scale == 0u ? base : (base * 100u + scale / 2u) / scale;
    return wait < 1u ? 1u : wait;
}

/* "make it like 4-8 hours" (the owner, 2026-12-06): 40..80 units at 1x of the births slider. */
static unsigned int draw_birth_wait(void) {
    return scaled_wait(HE_BIRTH_WAIT_MIN + (unsigned int)he_below(HE_BIRTH_WAIT_MAX - HE_BIRTH_WAIT_MIN + 1u),
                       g_births_tenths);
}

/* The births' timer runs while the village has food (a famine: no conception, and the timer waits), with the tribe
   size on or off (the owner, 2026-12-11: "i would like to see actual babies and conceptions made by heathens!!!!!
   please!!!!! it's independent of the population growth rules", in place of 2026-11-28's "heathen tribe growth off
   = no conceptions").  Off, the only limit is the records kept free for believers (tribe_fit: heathens_fit). */
static int births_run(void) {
    return village_food() > 0;
}

/* A due conception that was not made after all (its embrace never met, its pair stopped being free, or the tribe
   was full when they met) is due again: the timer only ever gives the conceptions, an embrace never adds one. */
static void birth_due_again(void) {
    unsigned int *due = &g_tribe_words[HE_TRIBE_BIRTHS_DUE];
    if (*due < HE_BIRTHS_DUE_MAX) {
        ++*due;
        g_tribe_dirty = 1;
    }
}

/* The conceptions due, each as soon as a pair may (pick_pair: the couple and kinship rules), the tribe size and the
   room kept for believers let one in, and the village has food; live by a visible embrace, in a catch-up at once.
   When the last is made, the next wait is drawn. */
static int pay_births(int at_once) {
    unsigned int *due = &g_tribe_words[HE_TRIBE_BIRTHS_DUE];
    int made = 0;
    while (*due > 0u && births_run() && tribe_fit(1) >= 1 && embrace_one(at_once)) {
        --*due;
        ++made;
        g_tribe_dirty = 1;
    }
    if (*due == 0u && g_tribe_words[HE_TRIBE_BIRTH_WAIT] == 0u && births_run()) {
        g_tribe_words[HE_TRIBE_BIRTH_WAIT] = draw_birth_wait();
        g_tribe_dirty = 1;
    }
    return made;
}

/* One unit of the village's clock for the births' timer: when its wait runs out, 1 or 2 conceptions are due. */
static void birth_clock(void) {
    unsigned int *wait = &g_tribe_words[HE_TRIBE_BIRTH_WAIT];
    if (g_tribe_words[HE_TRIBE_BIRTHS_DUE] != 0u || !births_run()) {
        return;                                         /* a due conception, or a famine: the timer waits */
    }
    if (*wait == 0u) {
        *wait = draw_birth_wait();
    }
    if (--*wait == 0u) {
        g_tribe_words[HE_TRIBE_BIRTHS_DUE] = 1u + (unsigned int)he_below(HE_BIRTHS_DUE_MAX);
    }
    g_tribe_dirty = 1;
}

/* ---- the arrivals' timer (heathen_evo.h section 2) ------------------------------------------------------------- */

/* "new heathens can spawn in groups of 3-5, every 6-8 hours": 60..80 units at 1x of the arrivals slider. */
static unsigned int draw_arrival_wait(void) {
    return scaled_wait(HE_ARRIVE_WAIT_MIN + (unsigned int)he_below(HE_ARRIVE_WAIT_MAX - HE_ARRIVE_WAIT_MIN + 1u),
                       g_arrivals_tenths);
}

/* Fewer children (under 14, babies on the way counted) than a tenth of the camp's size (tribe_max, or the camp
   itself), at least 2: the next additions favour babies and families. */
static int children_short(void) {
    unsigned int i;
    int children = 0, size = g_tribe_max > 0 ? g_tribe_max : tribe_count(), wanted;
    for (i = 0; i < g_slots; ++i) {
        const unsigned char *r = rec_at((int)i);
        if (r[R_FACTION] != 0 && living(r)) {
            children += i32(r, R_AGE) < ADULT;
            children += i32(r, R_PREGNANT) != 0 ? (i32(r, R_LITTER) > 0 ? i32(r, R_LITTER) : 1) : 0;
        }
    }
    wanted = size / 10;
    wanted = wanted < 2 ? 2 : wanted;
    return children < wanted;
}

/* One unit of the village's clock for the arrivals: 1 when a group is due now.  Tribe size on: the arrivals' timer
   (its wait runs out); off: the old rare roll, 1 in HE_ARRIVAL_ROLL / a.  The arrivals slider at 0: none, and the
   timer stands still. */
static int arrival_clock(void) {
    unsigned int *wait = &g_tribe_words[HE_TRIBE_ARRIVE_WAIT];
    if (g_arrivals_tenths == 0) {
        return 0;
    }
    if (g_tribe_max <= 0) {
        return (unsigned int)he_below(HE_ARRIVAL_ROLL) < g_arrivals_tenths;
    }
    if (*wait == 0u) {
        *wait = draw_arrival_wait();
    }
    g_tribe_dirty = 1;
    if (--*wait != 0u) {
        return 0;
    }
    *wait = draw_arrival_wait();
    return 1;
}

/* The units the village's clock moved since the last look, in turn: each unit one step of the arrivals' timer (a
   group when it runs out and one may come: arrival_open) and one of the births' timer, the due conceptions made as
   they come.  A long catch-up (more than CATCH_UP_UNITS) runs every due wait in turn and conceives at once, so a
   long time away brings what the same time played would, within the tribe size and the room kept.  Nothing runs
   while the tribe file is not known (its timers). */
static void growth(void) {
    unsigned int units = g_clock_units, u;
    int at_once = units > CATCH_UP_UNITS;
    if (g_tribe_slot == 0 || g_tribe_blocked) {
        return;                                         /* the units wait for the timers */
    }
    g_clock_units = 0;
    if (units > 100000u) {
        units = 100000u;
    }
    g_conceive_units = at_once ? units : 0u;
    g_conceive_ago = g_conceive_units;
    (void)pay_births(at_once);                          /* a conception due since the last look */
    for (u = 0; u < units; ++u) {
        if (arrival_clock() && arrival_open()) {
            arrive(g_tribe_max > 0 && children_short());
        }
        birth_clock();
        if (g_tribe_words[HE_TRIBE_BIRTHS_DUE] != 0u) {
            g_conceive_ago = at_once ? units - 1u - u : 0u;
            (void)pay_births(at_once);
        }
    }
    g_conceive_ago = 0u;
    g_conceive_units = 0u;
    memset(g_credit_since, 0, sizeof g_credit_since);   /* the clock's units are used: counted afresh */
}

/* ---- Repair Saves' top-up (heathen_evo.h section 5, HE_TOPUP_FILE) ----------------------------------------------- */

static int g_topup_slot;               /* the slot whose top-up file was last looked for */

static int valid_topup(const unsigned char *data, DWORD len, void *ctx) {
    const unsigned int *u = (const unsigned int *)data;
    return len == HE_TOPUP_HEADER + 4u && u[0] == HE_TOPUP_MAGIC && u[1] == HE_TOPUP_VERSION && u[2] == HA_GAME
        && u[3] == 1u && u[4] == (unsigned int)*(const int *)ctx && u[5] >= (unsigned int)HE_TOPUP_MIN
        && u[5] <= (unsigned int)HE_TOPUP_MAX;
}

/* Once a slot is first seen: its top-up file, when Repair Saves left one, adds that many Heathens as arrivals (groups
   of at most five, as far as the tribe size and the room kept for believers let in; never before The Last Heathen
   while no Heathen is alive, as an arrival), then the file is deleted.  Only with the tribe size on. */
static void keep_topup(void) {
    char path[MAX_PATH];
    unsigned int buffer[HE_TOPUP_HEADER / 4u + 2u];
    DWORD got = 0;
    HANDLE file;
    int slot = g_file_slot, wanted, made = 0, came;
    if (slot == 0 || slot == g_topup_slot) {
        return;
    }
    g_topup_slot = slot;
    if (g_tribe_max <= 0 || !data_path(slot, path, 0, HE_TRIBE_FOLDER, HE_TOPUP_FILE)) {
        return;
    }
    file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return;
    }
    if (!ReadFile(file, buffer, sizeof buffer, &got, NULL)) {
        got = 0;
    }
    CloseHandle(file);
    if (!valid_topup((const unsigned char *)buffer, got, &slot)) {
        return;                        /* not ours or not whole: left as it is, never acted on */
    }
    if (!DeleteFileA(path)) {
        return;                        /* never twice: only a file that is gone has been used */
    }
    if ((!puzzle_done(LAST_HEATHEN) && living_heathens() <= 0) || arrivals_stopped()) {
        return;
    }
    wanted = (int)buffer[5];
    while (made < wanted) {
        came = arrive_group(0, wanted - made);
        if (came <= 0) {
            break;                     /* the tribe size or the room kept for believers is reached */
        }
        made += came;
    }
}

/* ---- the purple masters (the owner, 2026-11-28) -------------------------------------------------------------- */

static unsigned char *living_heathen_of(unsigned int who) {
    unsigned int i;
    if (who == 0u) {
        return NULL;
    }
    for (i = 0; i < g_slots; ++i) {
        unsigned char *r = rec_at((int)i);
        if (r[R_FACTION] != 0 && living(r) && identity(r) == who) {
            return r;
        }
    }
    return NULL;
}

static int purple_already(unsigned int who) {
    unsigned int k;
    for (k = 2; k < TRIBE_MASTERS_END; ++k) {
        if (g_tribe_words[k] == who) {
            return 1;
        }
    }
    return 0;
}

/* Its "Mask changed" record (the logs record every mask change: "VVFP Cause of Death.dll" VvfpCauseHeathenMask),
   when that companion has the export. */
static void log_mask(const unsigned char *record, int skill, int worn) {
    HMODULE module = GetModuleHandleA(HE_CAUSE_DLL);
    he_mask_log_fn told = module != NULL ? (he_mask_log_fn)(void *)GetProcAddress(module, HE_MASK_EXPORT) : NULL;
    if (told != NULL) {
        told(HA_GAME, rec_index(record), skill, worn);
    }
}

/* THE DEVOTEE TITLES (the owner, 2026-12-05): the purple Devotion master -- the one purple master of Devotion
   above -- is titled through Story Upgrades' Custom Titles, as the later holders of the puzzle places are
   (master_title): the first the camp ever had (HE_TRIBE_FIRST_DEVOTEE) "Esteemed Isolan Devotee", anyone later in
   that place "Isolan Master Devotee", with the Guardians of Isola Rewrite; without it "Esteemed Heathen Devotee"
   and "Heathen Master Devotee".  The title is taken off when the place is given up living: a
   conversion, or the mastery lost as an ordinary Heathen; a holder who took a role has that role's title instead. */
#define SKILL_DEVOTION 5u

static void devotee_titled(unsigned char *record) {
    unsigned int who = identity(record);
    int first;
    if (g_tribe_words[HE_TRIBE_FIRST_DEVOTEE] == 0u) {
        g_tribe_words[HE_TRIBE_FIRST_DEVOTEE] = who;    /* the first one ever (an older file's master too) */
        g_tribe_dirty = 1;
    }
    first = g_tribe_words[HE_TRIBE_FIRST_DEVOTEE] == who;
    if (vv5_guardians_of_isola()) {
        set_title(record, first ? HE_DEVOTEE_FIRST_ISOLAN : HE_DEVOTEE_LATER_ISOLAN);
    } else {
        set_title(record, first ? HE_DEVOTEE_FIRST_HEATHEN : HE_DEVOTEE_LATER_HEATHEN);
    }
}

/* The Devotion master converted: the believer (the same identity, living) loses the title. */
static void devotee_converted(unsigned int who) {
    unsigned int i;
    for (i = 0; i < g_slots; ++i) {
        unsigned char *r = rec_at((int)i);
        if (r[R_FACTION] == 0 && living(r) && identity(r) == who) {
            clear_show_title(r);
        }
    }
}

static void purple_masters(void) {
    unsigned int k, i;
    if (g_tribe_slot == 0 || g_tribe_blocked) {
        return;
    }
    if (g_tribe_words[2 + SKILL_DEVOTION] != 0u && g_tribe_words[HE_TRIBE_FIRST_DEVOTEE] == 0u) {
        unsigned char *holder = living_heathen_of(g_tribe_words[2 + SKILL_DEVOTION]);
        if (holder != NULL) {
            devotee_titled(holder);                     /* a master from before the titles: the first one */
        }
    }
    for (k = 0; k < 6; ++k) {
        unsigned int *word = &g_tribe_words[2 + k];
        if (*word != 0u && living_heathen_of(*word) == NULL) {
            if (k == SKILL_DEVOTION) {
                devotee_converted(*word);
            }
            *word = 0u;                                 /* died, converted or left: the next master may */
            g_tribe_dirty = 1;
        }
        if (*word != 0u) {
            /* Still living, but no longer eligible (Codex, PR #896): taken a puzzle role or the Chief's
               (pass_role(), retire_elders()), or the skill is no longer mastered.  The skill's place is freed for
               the next master and the change logged; a new role keeps its own mask, an ordinary Heathen who lost
               the mastery goes back to blue. */
            unsigned char *holder = living_heathen_of(*word);
            int holder_role = i32(holder, R_ROLE);
            int ordinary = holder_role >= 0 && holder_role <= 11 && held_role(holder) == 0
                && master_place(holder) == 0;
            if (!ordinary || ((const float *)(holder + R_SKILLS))[k] < 100.0f) {
                log_mask(holder, (int)k, 0);
                if (ordinary) {
                    (void)store_mask(holder, MASK_STORE_BLUE);
                    if (k == SKILL_DEVOTION) {
                        clear_show_title(holder);       /* (a new role's own title stays) */
                    }
                }
                *word = 0u;
                g_tribe_dirty = 1;
            }
        }
        if (*word != 0u) {
            continue;
        }
        for (i = 0; i < g_slots; ++i) {
            unsigned char *r = rec_at((int)i);
            int role = i32(r, R_ROLE);
            if (r[R_FACTION] == 0 || !living(r) || role < 0 || role > 11 || held_role(r) != 0 || master_place(r) != 0
                || i32(r, R_AGE) < ADULT || ((const float *)(r + R_SKILLS))[k] < 100.0f
                || purple_already(identity(r))
                || r[R_ORANGE] != 0 || r[R_RED] != 0) {   /* only blue turns purple (the owner, 2026-12-06) */
                continue;
            }
            if (store_mask(r, MASK_STORE_PURPLE)) {
                r[R_ORANGE] = 0;
                r[R_RED] = 0;
                *word = identity(r);
                g_tribe_dirty = 1;
                log_mask(r, (int)k, 1);
                if (k == SKILL_DEVOTION) {
                    devotee_titled(r);
                }
            }
            break;                                      /* the first blue master of the skill, or nobody can show it */
        }
    }
}

/* A purple master is gone from the camp (gone()): the store's mask goes with them, so a record reused by a newcomer
   never shows it. */
static void purple_gone(unsigned char *record) {
    unsigned int k, who = identity(record);
    for (k = 2; k < TRIBE_MASTERS_END; ++k) {
        if (who != 0u && g_tribe_words[k] == who) {
            log_mask(record, (int)k - 2, 0);            /* before the death or the leaving is handled */
            (void)store_mask(record, MASK_STORE_BLUE);
            g_tribe_words[k] = 0u;
            g_tribe_dirty = 1;
        }
    }
}

/* Everything of one village's tribe forgotten (a Change Tribe, Start Over): never written back. */
static void forget_tribe(void) {
    memset(g_tribe_words, 0, sizeof g_tribe_words);
    g_tribe_slot = 0;
    g_tribe_dirty = 0;
    g_tribe_blocked = 0;
    g_embrace_count = 0;
    g_rascal_cap[0] = g_rascal_cap[1] = HE_RASCAL_CAP_MIN;
}

/* ---- nursing: the Heathen AI's carrier branch (0x46EAB8) --------------------------------------------------- */

typedef unsigned char (__fastcall *mothers_fn)(void *self, void *unused_edx);

/* 1 when the believers' mothers' routine gave this Heathen carrier a behaviour (the AI then returns). */
static int __cdecl nurse(unsigned char *ai) {
    int answer = 0;
    __try {
        unsigned char *r = *(unsigned char **)(ai + 0x1B88);
        int role;
        if (!g_evo || rec_index(r) < 0 || r[R_FACTION] == 0 || !living(r) || i32(r, R_PREGNANT) == 0) {
            return 0;
        }
        role = i32(r, R_ROLE);
        if ((role >= 12 && role <= 17) || known_find(identity(r), KIND_EXPECTING) < 0) {
            return 0;                                   /* the puzzle Heathens' stock life; another's pregnancy */
        }
        ((tc1_fn)(UINT_PTR)G_CARRY)(r, NULL, CARRY_BABY);   /* the stock Heathen carry (0x46EAC6) */
        answer = ((mothers_fn)(UINT_PTR)G_MOTHERS)(ai, NULL) != 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        answer = 0;
    }
    return answer;
}
