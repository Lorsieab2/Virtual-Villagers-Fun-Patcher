/* PUZZLE HEATHENS STAY STOCK UNTIL THEIR PUZZLE IS SOLVED (the owner, 2026-12-05; included by vvfp_heathen_aging.c
   after heathen_tribe.inc).  The owner: "puzzle heathens are immune to everything and behave as vanilla until their
   puzzles have been solved. Then new replacements without the puzzles can take their place with the same rules as
   the normal heathens"; "The sick puzzle heathen should never be cured by heathens or anyone automatically"; "Before
   heathen puzzles are complete, if something happens to the puzzle heathens anyway a new replacement of the same
   gender immediately spawns"; "the game should keep all puzzle heathens in their normal conditions if they detect
   any changes from normal spawning conditions (age change etc - only applies before the puzzle is complete)";
   "Mommy can spawn as either gender".

   A GUARDED Heathen (puzzle_guarded): a Heathen present in the table, not a look-alike, in a puzzle role 12..17 whose
   puzzle (puzzle_of_role) is not solved yet: the Heathen Doctor 12 (The Sick Heathen, 1), the Heathen Chief 13 (The
   Heathen Chief, 16), the Master Scientist 14 (13), the Master Builder 15 (9), the Master Farmer 16 (The Hydroponic
   Farm, 5), the Heathen Mommy 17 (The Heathen Parent, 17).  Once the puzzle is solved none of this applies and the
   Heathen lives by the tribe's ordinary rules (the elders retire, a solved role's holder is replaced by an ordinary
   Heathen, pass_role for the Chief and the Masters).

   IMMUNE.  ages() answers 0 for a guarded Heathen, so this companion never ages them (the age credit, a Time Warp
   through VvfpHeathenAgingAges), never runs their life tick unit (no old age, no birth, no "VVFP Heathen Life.dll"
   unit: no sickness, no starving, no cure, no job), never retires them, never pairs them (couples_refresh ends a
   couple one of them is in) and never makes them a parent (random_man, VvfpHeathenAgingEventPregnancy); an island
   event's death or disappearance is never carried for them (VvfpHeathenAgingEventGone answers 0; the events never
   pick them: story_graph.inc cg_puzzle_heathen, adv_core.inc).  Their sick byte is the stock skip's (0x472CC0..
   0x472CD2 clears it every pass): the Sick Heathen's sickness is his role, which only the stock drop cure (0x443D1A
   -> 0x443D23, the cure 0x468C10) answers, so no one cures him automatically.

   THE GUARD.  At every throttled look (the age credit's, every 250 ms) each guarded Heathen is put back to the stock
   spawn values whenever one has drifted -- the stock camp's set-up 0x424AC0 calling the Heathen creator 0x46FD20,
   and the restored Heathen Mommy's (docs/vv5-heathen-mommy-research.md):
     role  age (+0x1B8C, and the processed age +0x1C3C with it)       skill (+0x1C5C + 4 x skill)
     12    400 units (push 0x190 at 0x424E37)                         Healing (2) 70.0 (push 0x46 at 0x424E3E)
     13    1,000 units (push 0x3E8 at 0x424D65)                       all six 100.0 (0x4980D4, 0x424D87..0x424DAF)
     14    540 units (push 0x21C at 0x424DB9)                         Research (3) 90.0 (push 0x5A at 0x424DC0)
     15    540 units (push 0x21C at 0x424E0D)                         Building (4) 90.0 (push 0x5A at 0x424E14)
     16    540 units (push 0x21C at 0x424DE3)                         Farming (0) 90.0 (push 0x5A at 0x424DEA)
     17    400 units (the restored creator call)                      Parenting (1) 70.0
   and for every one: health 90 (the health block's set-up 0x475860: +0xC = 0x5A at 0x47588A; a Heathen's health is
   never moved by the stock game), the sick byte 0 (0x47587B), the orange and red mask bytes 0 (pushed 0 for every
   puzzle role); no pregnancy but the Mommy's, who always carries her one puzzle infant (litter 1; a lost infant is
   given again by mommy_infant).  The sex is never changed (later holders are of either sex: the owner), nor the Faith
   (every puzzle's solution sets it -- the cure 0x468CFB, The Hydroponic Farm's +80, the Chief's 100 at 0x4360EE --
   and that conversion is the stock solve), nor the place: the camp's Heathens walk where the stock AI 0x46E9E0 takes
   them and the stock set-up keeps no spawn spot.

   THE RESPAWN.  Each puzzle role's holder is watched: the living Heathen holding it is remembered (identity, record,
   sex).  When none holds it any more while its puzzle is unsolved:
     * the one remembered became a believer (a conversion): every puzzle's solution converts its Heathen, the solve
       written by the same routine or its own update, so nothing is made unless the puzzle is still unsolved
       PG_GRACE_MS after the conversion was first seen (a conversion that did not solve it -- then the puzzle would be
       left without its Heathen);
     * otherwise (dead, removed, its record reused): at once; a body the game keeps loses the role, as gone() does,
       so the role finder 0x470690 finds the new one.
   The new Heathen is the remembered one's sex, made by the creator with the role's stock set-up (create_role: its
   skill, age and Faith; the Heathen Mommy with her puzzle infant, its other parent named as before), with an Arrived
   record "Replaced a puzzle Heathen before the puzzle was solved" ("... a puzzle Isolan ..." in the Guardians of Isola
   wording).  No free record: tried again at the next look.  A role nobody held since the village was opened is never
   made from nothing here (an older save that lost one: the Repair below); the Heathen Mommy only where the restored
   Mommy puzzle makes her.

   REPAIR SAVES & LOGS, "Fix the Heathen puzzles" (src/vv5_heathen_puzzles.py): the save folder backed up first, the
   request file
       <Documents>\LDW\<game>\Virtual Villagers Fun Patcher\Save <S>\Data\Heathen Tribe\Heathen Puzzles - Save <S>.dat
       header 'VHP1', version 1, game 5, count 1, slot   (five little-endian words), then one word: the roles asked for
       (bit 12..17 set: that role)
   is read when the slot is first seen; each role asked for whose puzzle is unsolved and whom no living Heathen holds
   is made by the stock set-up (any body still holding the role losing it), tried again at each look while there is
   no room, and the file is deleted once every role asked for is made or no longer needed (the stock sex rule: the Chief and the Master Farmer men,
   the others either), the Heathen Mommy only with the restored Mommy puzzle in the game (PG_MOMMY_SITE no longer the
   stock bytes).  The guard then keeps them stock. */

#define PG_FIRST 12
#define PG_ROLES 6
#define PG_HEALTH 90                          /* 0x475860: health +0xC = 0x5A (0x47588A) */
#define PG_GRACE_MS 10000u                    /* a conversion's solve has this long to be written */
#define PG_FLOAT_70 0x428C0000u
#define PG_MOMMY_SITE 0x424F69u               /* the stock camp set-up's tail: mov ecx, 0x554148 (B9 48 41 55 00) */
#define PG_MAGIC 0x31504856u                  /* 'VHP1' */
#define PG_VERSION 1u
#define PG_HEADER 20u
#define PG_FILE "Heathen Puzzles - Save %d.dat"
#define PG_ROLE_BITS 0x3F000u                 /* bits 12..17 */

static const struct {
    int age, skill;                           /* skill -1: all six (the Chief) */
    unsigned int value;
} PG_STOCK[PG_ROLES] = {
    { 400, 2, PG_FLOAT_70 },                  /* 12 the Heathen Doctor */
    { 1000, -1, FLOAT_100 },                  /* 13 the Heathen Chief */
    { 540, 3, FLOAT_90 },                     /* 14 the Master Scientist */
    { 540, 4, FLOAT_90 },                     /* 15 the Master Builder */
    { 540, 0, FLOAT_90 },                     /* 16 the Master Farmer */
    { 400, 1, PG_FLOAT_70 },                  /* 17 the Heathen Mommy */
};
static const unsigned char PG_MOMMY_STOCK[5] = { 0xB9, 0x48, 0x41, 0x55, 0x00 };

static unsigned int g_pg_who[PG_ROLES];       /* the holder last seen alive, 0 none */
static int g_pg_at[PG_ROLES];                 /* its record */
static int g_pg_sex[PG_ROLES];                /* its sex */
static DWORD g_pg_converted_at[PG_ROLES];     /* when its conversion was first seen */
static int g_pg_converting[PG_ROLES];         /* 1 while that conversion's grace runs */
static int g_pg_slot;                         /* the village these belong to */
static int g_pg_request_slot;                 /* the slot whose request file was last looked for */
static unsigned int g_pg_pending;             /* the roles its request asks for, not made yet (bits 12..17) */
static char g_pg_request_path[MAX_PATH];      /* the request file, deleted once nothing is pending */

static int puzzle_guarded(const unsigned char *r) {
    int role = *(const int *)(r + R_ROLE);
    return r[R_FACTION] != 0 && r[R_PRESENT] != 0 && r[R_LOOKALIKE] == 0 && role >= PG_FIRST
        && role < PG_FIRST + PG_ROLES && !puzzle_done(puzzle_of_role(role));
}

/* Everything watched belongs to one village: forgotten when it changes (a load of another slot, Start Over). */
static void pg_forget(void) {
    memset(g_pg_who, 0, sizeof g_pg_who);
    memset(g_pg_converting, 0, sizeof g_pg_converting);
    g_pg_request_slot = 0;
    g_pg_pending = 0u;
    g_pg_request_path[0] = 0;
}

/* Every body (a present Heathen no longer living) still holding `role` loses it: the stock role finder 0x470690 takes
   the first present Heathen with the role, so a body before the living holder would hide them (Codex, #935). */
static void pg_clear_bodies(int role) {
    unsigned int i;
    for (i = 0; i < g_slots; ++i) {
        unsigned char *r = rec_at((int)i);
        if (r[R_PRESENT] != 0 && r[R_FACTION] != 0 && !living(r) && i32(r, R_ROLE) == role) {
            *(int *)(r + R_ROLE) = 0;
        }
    }
}

/* The first living Heathen holding `role`, or NULL. */
static unsigned char *pg_holder(int role) {
    unsigned int i;
    for (i = 0; i < g_slots; ++i) {
        unsigned char *r = rec_at((int)i);
        if (r[R_FACTION] != 0 && living(r) && i32(r, R_ROLE) == role) {
            return r;
        }
    }
    return NULL;
}

/* The restored Heathen Mommy puzzle is in the game: the new-game set-up's tail jumps to the cave that makes her. */
static int pg_mommy_restored(void) {
    return !vvfp_site_holds(PG_MOMMY_SITE, PG_MOMMY_STOCK, sizeof PG_MOMMY_STOCK);
}

/* The stock spawn values put back on a guarded Heathen whose values drifted. */
static void pg_keep(unsigned char *r) {
    int k = i32(r, R_ROLE) - PG_FIRST, s;
    unsigned int *skills = (unsigned int *)(r + R_SKILLS);
    if (i32(r, R_AGE) != PG_STOCK[k].age) {
        *(int *)(r + R_AGE) = PG_STOCK[k].age;
    }
    if (i32(r, R_PROCESSED) != PG_STOCK[k].age) {
        *(int *)(r + R_PROCESSED) = PG_STOCK[k].age;     /* as the stock skip leaves it: processed age = age */
    }
    if (i32(r, R_HEALTH) != PG_HEALTH) {
        *(int *)(r + R_HEALTH) = PG_HEALTH;
    }
    r[R_SICK] = 0;
    r[R_ORANGE] = 0;
    r[R_RED] = 0;
    for (s = 0; s < 6; ++s) {
        if ((PG_STOCK[k].skill < 0 || PG_STOCK[k].skill == s) && skills[s] != PG_STOCK[k].value) {
            skills[s] = PG_STOCK[k].value;
        }
    }
    if (k + PG_FIRST == MOMMY_PUZZLE) {
        if (i32(r, R_PREGNANT) == 0) {
            mommy_infant(r);                                 /* her puzzle infant, as the restored set-up gives it */
        }
        *(int *)(r + R_LITTER) = 1;
    } else if (i32(r, R_PREGNANT) != 0 || i32(r, R_LITTER) != 0) {
        if (i32(r, R_PREGNANT) != 0) {
            /* A real pregnancy ends without a birth: its Conception is closed with a "Lost before birth" record
               (the owner, 2026-12-06: everything is logged). */
            HMODULE cause = GetModuleHandleA(HE_CAUSE_DLL);
            he_baby_lost_fn lost = cause != NULL
                ? (he_baby_lost_fn)(void *)GetProcAddress(cause, HE_BABY_LOST_EXPORT) : NULL;
            int litter = i32(r, R_LITTER);
            if (lost != NULL) {
                lost(5, rec_index(r), litter == 2 || litter == 3 ? litter : 1,
                     "the puzzle Heathen was put back to their stock state; never born");
            }
        }
        *(int *)(r + R_PREGNANT) = 0;
        *(int *)(r + R_LITTER) = 0;
        ((tc1_fn)(UINT_PTR)G_CARRY)(r, NULL, -1);
        known_drop(identity(r), KIND_EXPECTING);
    }
}

/* A new Heathen in `role` with the stock set-up, `sex` (-1 the stock rule), and its Arrived record: 1 made. */
static int pg_spawn(int role, int sex) {
    int index = create_role(role, sex);
    if (index < 0) {
        return 0;
    }
    tell_arrived(index, vv5_word_replaced_puzzle());
    return 1;
}

/* One puzzle role's watch (its puzzle unsolved). */
static void pg_watch(int k) {
    int role = PG_FIRST + k;
    unsigned char *holder = pg_holder(role), *was;
    if (holder != NULL) {
        g_pg_who[k] = identity(holder);
        g_pg_at[k] = rec_index(holder);
        g_pg_sex[k] = i32(holder, R_SEX) == 1 ? 1 : 0;
        g_pg_converting[k] = 0;
        return;
    }
    if (g_pg_who[k] == 0u || g_pg_at[k] < 0 || (unsigned int)g_pg_at[k] >= g_slots) {
        return;                                              /* nobody held it since the village was opened */
    }
    was = rec_at(g_pg_at[k]);
    if (was[R_FACTION] == 0 && living(was) && identity(was) == g_pg_who[k]) {
        if (!g_pg_converting[k]) {
            g_pg_converting[k] = 1;                          /* first seen: the grace starts now */
            g_pg_converted_at[k] = GetTickCount();
            return;
        }
        if (GetTickCount() - g_pg_converted_at[k] < PG_GRACE_MS) {
            return;                                          /* its solve may still be on the way */
        }
    } else if (was[R_PRESENT] != 0 && was[R_FACTION] != 0 && i32(was, R_ROLE) == role) {
        *(int *)(was + R_ROLE) = 0;                          /* a body: the role finder 0x470690 finds the new one */
    }
    if (role == MOMMY_PUZZLE && identity(was) == g_pg_who[k]) {
        /* her replacement's infant is named after her own infant's other parent when nobody else is there (gone()) */
        copy_name((unsigned char *)g_mommy_parent_name, was + R_BABY_FATHER_NAME, R_PARENT_NAME_CAP + 1);
        g_mommy_parent_head = i32(was, R_BABY_FATHER_HEAD);
        g_mommy_parent_body = i32(was, R_BABY_FATHER_BODY);
    }
    if (pg_spawn(role, g_pg_sex[k])) {
        g_pg_who[k] = 0u;                                    /* the next look watches the new one */
        g_pg_converting[k] = 0;
    }
    g_mommy_parent_name[0] = 0;
}

/* Repair Saves & Logs' request: read when the slot is first seen; every role asked for is pending until it is made
   (where none holds it and its puzzle is unsolved) or no longer needed, tried again at each look while there is no
   room (Codex, #935); the file is deleted once nothing is pending, and a role already held is never made twice. */
static int valid_pg_request(const unsigned char *data, DWORD len, void *ctx) {
    const unsigned int *u = (const unsigned int *)data;
    return len == PG_HEADER + 4u && u[0] == PG_MAGIC && u[1] == PG_VERSION && u[2] == HA_GAME && u[3] == 1u
        && u[4] == (unsigned int)*(const int *)ctx && (u[5] & ~PG_ROLE_BITS) == 0u;
}

static void pg_request(void) {
    unsigned int buffer[PG_HEADER / 4u + 2u];
    DWORD got = 0;
    HANDLE file;
    int slot = g_file_slot, k;
    if (slot != 0 && slot != g_pg_request_slot) {
        g_pg_request_slot = slot;
        g_pg_pending = 0u;
        g_pg_request_path[0] = 0;
        if (data_path(slot, g_pg_request_path, 0, HE_TRIBE_FOLDER, PG_FILE)) {
            file = CreateFileA(g_pg_request_path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING,
                               FILE_ATTRIBUTE_NORMAL, NULL);
            if (file != INVALID_HANDLE_VALUE) {
                if (!ReadFile(file, buffer, sizeof buffer, &got, NULL)) {
                    got = 0;
                }
                CloseHandle(file);
                if (valid_pg_request((const unsigned char *)buffer, got, &slot)) {
                    g_pg_pending = buffer[5];
                }
            }
        }
        if (g_pg_pending == 0u) {
            g_pg_request_path[0] = 0;  /* none, or not ours: never acted on, left as it is */
            return;
        }
    }
    if (g_pg_pending == 0u) {
        return;
    }
    for (k = 0; k < PG_ROLES; ++k) {
        int role = PG_FIRST + k;
        if ((g_pg_pending & (1u << role)) == 0u) {
            continue;
        }
        if (puzzle_done(puzzle_of_role(role)) || pg_holder(role) != NULL
            || (role == MOMMY_PUZZLE && !pg_mommy_restored())) {
            g_pg_pending &= ~(1u << role);                   /* no longer needed */
            continue;
        }
        pg_clear_bodies(role);
        if (pg_spawn(role, role == 13 || role == 16 ? 0 : -1)) {   /* the stock set-up's sex (0x424D5D, 0x424DDB) */
            g_pg_pending &= ~(1u << role);
        }                                                    /* no room: tried again at the next look */
    }
    if (g_pg_pending == 0u && g_pg_request_path[0] != 0) {
        (void)DeleteFileA(g_pg_request_path);                /* done: a file left behind only finds them held */
        g_pg_request_path[0] = 0;
    }
}

/* The throttled look's part: the village's request, then each unsolved puzzle's Heathen kept stock and watched. */
static void puzzle_guard(void) {
    unsigned int i;
    int k;
    if (g_file_slot != g_pg_slot) {
        pg_forget();
        g_pg_slot = g_file_slot;
    }
    pg_request();
    for (i = 0; i < g_slots; ++i) {
        unsigned char *r = rec_at((int)i);
        if (puzzle_guarded(r) && living(r)) {
            pg_keep(r);
        }
    }
    for (k = 0; k < PG_ROLES; ++k) {
        if (puzzle_done(puzzle_of_role(PG_FIRST + k))) {
            g_pg_who[k] = 0u;                                /* solved: the tribe's ordinary rules from now on */
            g_pg_converting[k] = 0;
        } else {
            pg_watch(k);
        }
    }
}
