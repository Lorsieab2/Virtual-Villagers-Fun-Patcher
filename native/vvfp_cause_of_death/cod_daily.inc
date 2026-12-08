/* Daily changes: the slow everyday changes nothing else logs -- skills rising (or falling) with practice, health going
   up and down, sickness starting and ending -- in ONE "Daily changes" record per villager per game day, only for a
   villager whose values changed that day.  Every game, the same record.  Included by vvfp_cause_of_death.c.

   The owner (2026-12-06): "everything is important and must be logged for everything in all vv and vf games", and,
   asked whether everyday skill and health changes should be logged too: "yes".  New Believers' Devotion (faith) is
   not here: the faith changes are logged on their own.

   THE GAME DAY.  Every game keeps a clock in seconds that runs with the village -- real time at normal speed,
   faster on the speed buttons, forward by a Time Warp -- and stamps each living villager's record with it at the
   villager tick: the last-update time (A New Home +0x340, The Lost Children +0x528, The Secret City +0xE70, The Tree
   of Life and New Believers +0x1C38).  The tick ages a villager by the clock's time since that stamp (the Story /
   Cheat Upgrades' revive sets it to the clock first, or "the first living tick ages the villager by the time spent
   dead"), and the puzzle completions count the hours since the village began from the same clock, so it is the
   village's own and the save keeps it across a quit and a load.  A game day is 86,400 seconds of it: the village's
   day is the newest stamp among its living villagers, over 86,400.

   WHEN.  At every save -- the game's autosave every 600 s, a Change Tribe, the quit -- right after the save-time
   reconciliation (cod_roster.inc) has matched each villager kept at the last save to one in the village now, by who
   they are, and written the roster for the next save.  The first save of a new game day ends the day before: each
   villager's values at the start of their day (the save that began it, or the save that first saw them) against
   now.  A save several game days after the last -- time away, a Time Warp, a Time Skip -- ends one day: ONE record
   covering the whole jump, "Game days: <n>".  A villager who left (died, disappeared, left with no record) gets
   their record at the save that finds them gone, with their values as last seen; one who came starts their day
   then ("(arrived)").

   SICKNESS.  The tick (once a draw pass) looks at every villager's sick flag twice a second (A New Home +0x354 and
   The Lost Children +0x53C, i32; The Secret City +0xE89 and the later two +0x1C48, a byte -- the one New Believers'
   Heathen Life writes for a Heathen too) and keeps the time it turned on or off.  A change it did not see (the game
   catching up on time away before the first frame) is the difference between the two saves, "between" their times.

   WHO.  Everyone the roster keeps: living villagers, bodies not yet buried, New Believers' Heathens and puzzle
   Heathens (marked "Faction: Heathen" by the exporter, so no reader counts them).

   THE NUMBERS are whole, as the Details screen shows them (the later two keep floats: cut to whole numbers, as every
   log prints them); a skill's word is the game's own, given by "VVFP Parentage Export.dll" (KIND_DAILY).

   KEPT.  <save folder>\Virtual Villagers Fun Patcher Data\Daily Changes\
              Virtual Villagers N Daily Changes - Save S.dat
   (format below), written atomically at each save BEFORE any record of that save: a record is written only once its
   day's end is kept, so a quit and a load neither lose a day nor write one twice.  Its entries follow the roster's
   kept beside it, one to one; an entry that does not name the roster's villager in that place (a roster written
   without it) starts that villager's day from the roster's own copy of them.  Start Over deletes it with the village
   (VvfpCauseVillageReset).  Without "VVFP Parentage Export.dll" only the records stop: the day goes on being kept.

   NEVER TWICE.  A change a feature made and logged in its own record -- an Origins purchase's "Skills changed" or
   "Health changed" (VillagerChangesEnd) -- is not the day's: the exporter hands out what each such record told
   (VillagerChangesLogged, native/shared/village_changes_logged.h), read every frame and at the save, and that
   villager's day goes on from where the feature left them: a skill practiced from 40 to 43 that an Origins mastery
   then set to 100 and that rose to 101 after says "40 -> 43" and "100 -> 101", never the jump itself; a sickness a
   feature started or ended is the state from then on, never written as "Became sick" or "Recovered".  So a record
   never repeats what another already says.  (Two features the same day: the practice between them goes with the
   second's start, the values' sum kept.)

   THE LINES are the exporter's change lines: "  <What>: <old> -> <new>" (the skill by the game's own word), the
   sickness times, and "  Changed by: Everyday life". */

#define DAILY_MAGIC 0x31434456u          /* 'VDC1' */
#define DAILY_VERSION 1u
#define DAILY_HEADER 32u
#define DAILY_SKILLS 6
#define DAILY_EVENTS 8
#define DAILY_FIELDS 7                   /* the skills, then health (DAILY_HEALTH) */
#define DAILY_HEALTH 6
#define DAILY_SECONDS 86400u
#define DAILY_SAMPLE_MS 500u
#define DAILY_ORPHANS 64
#define DAILY_SUB "Daily Changes"
#define LOG_DAILY VV_KIND_DAILY           /* "VVFP Parentage Export.dll" KIND_DAILY (26) */

/* SET_SICK / SET_WELL: a feature's change its own record tells -- the state from then on, never written */
enum { DAILY_SICK = 1, DAILY_WELL = 2, DAILY_SET_SICK = 3, DAILY_SET_WELL = 4 };
enum { DAILY_ARRIVED = 1 };

/* Each game's skills (offset, how many are logged, floats), sick flag (offset, a byte) and last-update time. */
static const struct {
    unsigned int skills, count, is_float, sick, sick_byte, clock;
} DAILY_AT[6] = {
    { 0, 0, 0, 0, 0, 0 },
    { 0x3BCu, 5, 0, 0x354u, 0, 0x340u },
    { 0x7E4u, 5, 0, 0x53Cu, 0, 0x528u },
    { 0xEACu, 5, 0, 0xE89u, 1, 0xE70u },
    { 0x1C5Cu, 5, 1, 0x1C48u, 1, 0x1C38u },
    { 0x1C5Cu, 5, 1, 0x1C48u, 1, 0x1C38u },   /* the sixth, Devotion, is faith: not here */
};

/* FORMAT (little-endian), exactly 32 + count * sizeof(struct daily_entry) bytes:
       u32 magic 'VDC1', u32 version 1, u32 game, u32 count, u32 the game day the entries' days began in,
       u32 0, u64 when written (FILETIME, local time),
       count x struct daily_entry, in the roster's order. */
#pragma pack(push, 1)
struct daily_event {
    unsigned __int64 when;               /* FILETIME, local time */
    unsigned __int64 since;              /* 0: seen when it happened; else it happened between `since` and `when` */
    unsigned int what;                   /* DAILY_SICK, DAILY_WELL, DAILY_SET_SICK, DAILY_SET_WELL */
    unsigned int spare;
};
struct daily_entry {
    unsigned short index;                /* the record, as in the roster's entry */
    unsigned char flags;                 /* DAILY_ARRIVED: the day began when they came */
    unsigned char count;                 /* events kept */
    unsigned int who;                    /* the name's hash (cod_name_hash) */
    int health;                          /* at the start of the day */
    int sick;
    int skills[DAILY_SKILLS];
    unsigned __int64 from;               /* when the day began for them */
    unsigned int more;                   /* sickness changes beyond the events kept */
    struct daily_event events[DAILY_EVENTS];
    /* A feature changed the value that day (its own record says so): the day's part before it, early_from ->
       early_to, and the value above is where the feature left it.  Bits 0-5 the skills, bit 6 health. */
    unsigned int early;
    int early_from[DAILY_FIELDS];
    int early_to[DAILY_FIELDS];
};
#pragma pack(pop)

/* ---- The tick: when each villager fell sick or got well ---------------------------------------------------------- */

static unsigned int ds_who[RECORDS_MAX];            /* whose sick flag was looked at in each record; 0 nobody */
static signed char ds_sick[RECORDS_MAX];
static unsigned char ds_count[RECORDS_MAX];
static unsigned int ds_more[RECORDS_MAX];
static struct daily_event ds_events[RECORDS_MAX][DAILY_EVENTS];
/* A record's changes when its villager left it (or another took it), until the next save hands them on. */
static struct {
    unsigned int who;
    unsigned char count;
    unsigned int more;
    struct daily_event events[DAILY_EVENTS];
} ds_orphans[DAILY_ORPHANS];
/* What features' own records told of each record's villager since the last save (VillagerChangesLogged): how far
   their skills and health moved, taken off the day. */
static struct {
    unsigned int who;
    unsigned int mask;                 /* bits as daily_entry.early */
    int was[DAILY_FIELDS];             /* before the first such change */
    int now[DAILY_FIELDS];             /* after the last */
} ds_moved[RECORDS_MAX];
static unsigned int ds_serial;                     /* the newest VillagerChangesLogged serial read */
static int ds_serial_known;
static int ds_slot = -1;
static int ds_started;
static DWORD ds_last;
#ifdef VVFP_TEST
static int daily_test_every_tick;                  /* the harness: look at every call, not twice a second */
#endif

static unsigned __int64 daily_now(void) {
    SYSTEMTIME st;
    FILETIME ft;
    GetLocalTime(&st);
    SystemTimeToFileTime(&st, &ft);
    return (unsigned __int64)ft.dwHighDateTime << 32 | ft.dwLowDateTime;
}

static void daily_forget(void) {
    memset(ds_who, 0, sizeof ds_who);
    memset(ds_count, 0, sizeof ds_count);
    memset(ds_more, 0, sizeof ds_more);
    memset(ds_orphans, 0, sizeof ds_orphans);
    memset(ds_moved, 0, sizeof ds_moved);
    ds_serial_known = 0;
}

static void daily_add(unsigned char *count, unsigned int *more, struct daily_event *events, unsigned int what,
                      unsigned __int64 when, unsigned __int64 since) {
    if (*count >= DAILY_EVENTS) {
        ++*more;
        return;
    }
    events[*count].when = when;
    events[*count].since = since;
    events[*count].what = what;
    events[*count].spare = 0;
    ++*count;
}

/* Record `index`'s villager is gone from it: their changes wait for the save under their name. */
static void daily_orphan(int index) {
    int k;
    if (ds_count[index] != 0 || ds_more[index] != 0) {
        for (k = 0; k < DAILY_ORPHANS; ++k) {
            if (ds_orphans[k].who == 0) {
                ds_orphans[k].who = ds_who[index];
                ds_orphans[k].count = ds_count[index];
                ds_orphans[k].more = ds_more[index];
                memcpy(ds_orphans[k].events, ds_events[index], sizeof ds_events[index]);
                break;
            }
        }
    }
    ds_who[index] = 0;
    ds_count[index] = 0;
    ds_more[index] = 0;
}

static int daily_sick(const unsigned char *p, int kept) {
    const unsigned char *field = id_field(p, kept, DAILY_AT[g_game].sick);
    return DAILY_AT[g_game].sick_byte ? field[0] != 0 : *(const int *)field != 0;
}

/* A skill field as the Details screen shows it, from the bits the game holds. */
static int daily_whole(unsigned int bits) {
    if (DAILY_AT[g_game].is_float) {
        float f;
        memcpy(&f, &bits, sizeof f);
        if (f != f || f > 100000.0f || f < -100000.0f) {
            return 0;
        }
        return (int)f;
    }
    return (int)bits;
}

/* A feature moved field `k` of record `i`'s villager from `was` to `now`. */
static void daily_moved(unsigned int i, unsigned int k, int was, int now) {
    if (was == now) {
        return;
    }
    if (!(ds_moved[i].mask & (1u << k))) {
        ds_moved[i].mask |= 1u << k;
        ds_moved[i].was[k] = was;
    }
    ds_moved[i].now[k] = now;
}

/* What the features' own records told since the last look (VillagerChangesLogged): each villager's move, and a
   sickness a feature started or ended kept as the state from then on. */
static void daily_poll(unsigned char *records) {
    static struct vv_logged_change told[64];
    const struct game_records *r = &REC[g_game];
    int n, j;
    if (!cod_log_ready() || changes_logged == NULL) {
        return;
    }
    do {
        n = changes_logged(g_game, ds_serial, told, (int)(sizeof told / sizeof told[0]));
        for (j = 0; j < n; ++j) {
            const struct vv_logged_change *c = &told[j];
            unsigned int i = c->slot, k, who;
            const unsigned char *record;
            ds_serial = c->serial;
            if (!ds_serial_known || i >= r->slots || i >= RECORDS_MAX) {
                continue;             /* told before this village was looked at: not this village's */
            }
            record = records + (size_t)i * r->stride;
            if (!roster_member(record)) {
                continue;
            }
            who = cod_name_hash(record);
            if (ds_moved[i].who != who) {
                memset(&ds_moved[i], 0, sizeof ds_moved[i]);
                ds_moved[i].who = who;
            }
            if (c->what & VV_LOGGED_SKILLS) {
                for (k = 0; k < DAILY_AT[g_game].count && k < VV_LOGGED_SKILL_FIELDS; ++k) {
                    daily_moved(i, k, daily_whole(c->skills_was[k]), daily_whole(c->skills_now[k]));
                }
            }
            if (c->what & VV_LOGGED_HEALTH) {
                daily_moved(i, DAILY_HEALTH, c->health_was, c->health_now);
                if (c->sick_was != c->sick_now) {
                    if (ds_who[i] != who) {
                        if (ds_who[i] != 0) {
                            daily_orphan((int)i);
                        }
                        ds_who[i] = who;
                    }
                    daily_add(&ds_count[i], &ds_more[i], ds_events[i], c->sick_now ? DAILY_SET_SICK : DAILY_SET_WELL,
                              daily_now(), 0);
                    ds_sick[i] = (signed char)(c->sick_now != 0);
                }
            }
        }
    } while (n == (int)(sizeof told / sizeof told[0]));
    ds_serial_known = 1;
}

static void daily_tick(void) {
    unsigned char *records = cod_records();
    const struct game_records *r = &REC[g_game];
    unsigned __int64 stamp = 0;
    unsigned int i;
    DWORD now;
    if (records == NULL || DAILY_AT[g_game].count == 0) {
        return;
    }
    if (cod_slot() != ds_slot) {
        daily_forget();               /* another village: nothing seen of the last one is this one's */
        ds_slot = cod_slot();
    }
    daily_poll(records);              /* first: a feature's change is never the tick's */
    now = GetTickCount();
#ifdef VVFP_TEST
    if (!daily_test_every_tick)
#endif
    if (ds_started && now - ds_last < DAILY_SAMPLE_MS) {
        return;
    }
    ds_started = 1;
    ds_last = now;
    for (i = 0; i < r->slots && i < RECORDS_MAX; ++i) {
        const unsigned char *record = records + (size_t)i * r->stride;
        unsigned int who;
        int sick;
        if (!roster_member(record)) {
            if (ds_who[i] != 0) {
                daily_orphan((int)i);
            }
            continue;
        }
        who = cod_name_hash(record);
        sick = daily_sick(record, 0);
        if (who != ds_who[i]) {
            if (ds_who[i] != 0) {
                daily_orphan((int)i);
            }
            ds_who[i] = who;
            ds_sick[i] = (signed char)sick;
            continue;
        }
        if (sick != ds_sick[i]) {
            if (stamp == 0) {
                stamp = daily_now();
            }
            daily_add(&ds_count[i], &ds_more[i], ds_events[i], sick ? DAILY_SICK : DAILY_WELL, stamp, 0);
            ds_sick[i] = (signed char)sick;
        }
    }
}

/* ---- The save: the day's end ------------------------------------------------------------------------------------- */

static struct {
    int slot;
    vv_sidecar_gate gate;
    char path[MAX_PATH];
} daily;
static unsigned char *daily_file;                  /* the file read: header + entries */
static unsigned char *daily_next;                  /* the file written */
static struct daily_entry daily_kept[RECORDS_MAX];  /* each kept villager's day so far */
static struct daily_entry daily_carried[RECORDS_MAX];   /* ...by their place among the villagers now */
static unsigned char daily_carry[RECORDS_MAX];
static unsigned char daily_write[RECORDS_MAX];     /* a record for kept villager k at this save */
static int daily_live_of[RECORDS_MAX];             /* each record's place among the villagers now, or -1 */

static unsigned int daily_max_bytes(void) {
    return DAILY_HEADER + REC[g_game].slots * (unsigned int)sizeof(struct daily_entry);
}

static int daily_validate(const unsigned char *data, DWORD length, void *context) {
    unsigned int count, i;
    (void)context;
    if (length < DAILY_HEADER) {
        return 0;
    }
    count = *(const unsigned int *)(data + 12);
    if (*(const unsigned int *)data != DAILY_MAGIC || *(const unsigned int *)(data + 4) != DAILY_VERSION
        || *(const unsigned int *)(data + 8) != (unsigned int)g_game || count > REC[g_game].slots
        || length != DAILY_HEADER + count * (unsigned int)sizeof(struct daily_entry)) {
        return 0;
    }
    for (i = 0; i < count; ++i) {
        const struct daily_entry *e = (const struct daily_entry *)(data + DAILY_HEADER) + i;
        unsigned int k;
        if (e->index >= REC[g_game].slots || e->count > DAILY_EVENTS || (e->flags & ~DAILY_ARRIVED) != 0
            || (e->early & ~0x7Fu) != 0) {
            return 0;
        }
        for (k = 0; k < e->count; ++k) {
            if (e->events[k].what < DAILY_SICK || e->events[k].what > DAILY_SET_WELL) {
                return 0;
            }
        }
    }
    return 1;
}

static int daily_build_path(int slot, char *out) {
    char name[80];
    if (!vv_save_subfolder(out, VV_DATA_FOLDER,
                           (int)sizeof("\\" DAILY_SUB "\\Virtual Villagers 1 Daily Changes - Save 0.dat"))) {
        return 0;
    }
    wsprintfA(name, "Virtual Villagers %d Daily Changes - Save %d.dat", g_game, slot);
    return vv_data_file_path(out, MAX_PATH, DAILY_SUB, name, VV_DATA_RESERVE) != VV_DATA_PATH_FAILED;
}

/* A skill as the Details screen shows it: the whole number. */
static int daily_skill(const unsigned char *p, int kept, unsigned int k) {
    const unsigned char *field = id_field(p, kept, DAILY_AT[g_game].skills + 4u * k);
    if (DAILY_AT[g_game].is_float) {
        float f = *(const float *)field;
        if (f != f || f > 100000.0f || f < -100000.0f) {
            return 0;
        }
        return (int)f;
    }
    return *(const int *)field;
}

/* A villager's day beginning now (`p` a live record, or a kept roster entry). */
static void daily_begin(struct daily_entry *e, const unsigned char *p, int kept, unsigned int index,
                        unsigned __int64 from, unsigned char flags) {
    unsigned int k;
    memset(e, 0, sizeof *e);
    e->index = (unsigned short)index;
    e->flags = flags;
    e->who = cod_fingerprint(id_field(p, kept, REC[g_game].name), REC[g_game].name_capacity, 0);
    e->health = id_int(p, kept, REC[g_game].health);
    e->sick = daily_sick(p, kept);
    for (k = 0; k < DAILY_AT[g_game].count; ++k) {
        e->skills[k] = daily_skill(p, kept, k);
    }
    e->from = from;
}

/* The tick's changes for `who` -- from record `index` while it still holds them, and from what they left behind --
   added to `e`.  How many there were. */
static int daily_gather(struct daily_entry *e, int index, unsigned int who) {
    int found = 0, k;
    unsigned int n;
    if (index >= 0 && ds_who[index] == who && (ds_count[index] != 0 || ds_more[index] != 0)) {
        for (n = 0; n < ds_count[index]; ++n) {
            daily_add(&e->count, &e->more, e->events, ds_events[index][n].what, ds_events[index][n].when,
                      ds_events[index][n].since);
        }
        e->more += ds_more[index];
        found += ds_count[index] + (int)ds_more[index];
    }
    for (k = 0; k < DAILY_ORPHANS; ++k) {
        if (ds_orphans[k].who != 0 && ds_orphans[k].who == who) {
            for (n = 0; n < ds_orphans[k].count; ++n) {
                daily_add(&e->count, &e->more, e->events, ds_orphans[k].events[n].what, ds_orphans[k].events[n].when,
                          ds_orphans[k].events[n].since);
            }
            e->more += ds_orphans[k].more;
            found += ds_orphans[k].count + (int)ds_orphans[k].more;
        }
    }
    return found;
}

/* The tick's changes since the last save (`seen`) added to the day `e`, with any it missed put in: sick at the last
   save (`was_sick`) and sick now (`now_sick`, -1 not known: gone) bound the changes between, so a change the tick did
   not see -- before it first looked at the villager, while the game caught up -- is the one between the changes it
   saw ("between" their times). */
static void daily_merge(struct daily_entry *e, const struct daily_entry *seen, int was_sick, int now_sick,
                        unsigned __int64 saved, unsigned __int64 now) {
    unsigned int n;
    int state = was_sick;
    unsigned __int64 last = saved;
    for (n = 0; n < seen->count; ++n) {
        const struct daily_event *ev = &seen->events[n];
        int to = ev->what == DAILY_SICK || ev->what == DAILY_SET_SICK;
        if (to == state) {
            daily_add(&e->count, &e->more, e->events, to ? DAILY_WELL : DAILY_SICK, ev->when, last);
        }
        daily_add(&e->count, &e->more, e->events, ev->what, ev->when, ev->since);
        state = to;
        last = ev->when;
    }
    e->more += seen->more;
    if (now_sick >= 0 && now_sick != state && seen->more == 0) {
        daily_add(&e->count, &e->more, e->events, now_sick ? DAILY_SICK : DAILY_WELL, now, last);
    }
}

/* Anything to say about `e` against the villager now (or as last seen). */
static int daily_changed(const struct daily_entry *e, const unsigned char *p, int kept) {
    unsigned int k;
    if (e->more != 0 || e->health != id_int(p, kept, REC[g_game].health)) {
        return 1;
    }
    for (k = 0; k < DAILY_FIELDS; ++k) {
        if ((e->early & (1u << k)) && e->early_from[k] != e->early_to[k]) {
            return 1;
        }
    }
    for (k = 0; k < e->count; ++k) {
        if (e->events[k].what == DAILY_SICK || e->events[k].what == DAILY_WELL) {
            return 1;                 /* a feature's own (SET_) is not the day's */
        }
    }
    for (k = 0; k < DAILY_AT[g_game].count; ++k) {
        if (e->skills[k] != daily_skill(p, kept, k)) {
            return 1;
        }
    }
    return 0;
}

/* The village's game day now: the newest last-update time among its living villagers.  0 when nobody lives. */
static int daily_day_now(unsigned char *records, unsigned int *day) {
    const struct game_records *r = &REC[g_game];
    unsigned int i, best = 0;
    int found = 0;
    for (i = 0; i < r->slots && i < RECORDS_MAX; ++i) {
        const unsigned char *record = records + (size_t)i * r->stride;
        unsigned int stamp;
        if (!roster_member(record) || rec_health(record) <= 0) {
            continue;
        }
        stamp = *(const unsigned int *)(record + DAILY_AT[g_game].clock);
        if (!found || stamp > best) {
            best = stamp;
        }
        found = 1;
    }
    *day = best / DAILY_SECONDS;
    return found;
}

static void daily_when(char *out, unsigned __int64 when) {
    unsigned char bytes[8];
    memcpy(bytes, &when, sizeof bytes);
    roster_when(out, bytes);
}

/* The record of `e` against `p` (the villager now, or `kept` as last seen at `to`), written. */
static void daily_log(const struct daily_entry *e, const unsigned char *p, int kept, const unsigned char *record,
                      int check, unsigned __int64 to, unsigned int days) {
    char before[192], after[1536], line[160], when[32], since[32];
    unsigned int k;
    daily_when(when, e->from);
    wsprintfA(before, "  From: %s%s\n", when, (e->flags & DAILY_ARRIVED) ? " (arrived)" : "");
    daily_when(when, to);
    wsprintfA(line, "  To: %s%s\n", when, kept ? " (last seen)" : "");
    cod_append(before, (int)sizeof before, line);
    if (days >= 2) {
        wsprintfA(line, "  Game days: %u\n", days);
        cod_append(before, (int)sizeof before, line);
    }
    after[0] = '\0';
    for (k = 0; k < DAILY_AT[g_game].count; ++k) {
        int now = daily_skill(p, kept, k);
        if ((e->early & (1u << k)) && e->early_from[k] != e->early_to[k]) {
            wsprintfA(line, "  Skill %u: %d -> %d\n", k, e->early_from[k], e->early_to[k]);   /* before a feature's */
            cod_append(after, (int)sizeof after, line);
        }
        if (now == e->skills[k]) {
            continue;
        }
        wsprintfA(line, "  Skill %u: %d -> %d\n", k, e->skills[k], now);
        cod_append(after, (int)sizeof after, line);
    }
    if ((e->early & (1u << DAILY_HEALTH)) && e->early_from[DAILY_HEALTH] != e->early_to[DAILY_HEALTH]) {
        wsprintfA(line, "  Health: %d -> %d\n", e->early_from[DAILY_HEALTH], e->early_to[DAILY_HEALTH]);
        cod_append(after, (int)sizeof after, line);
    }
    if (e->health != id_int(p, kept, REC[g_game].health)) {
        wsprintfA(line, "  Health: %d -> %d\n", e->health, id_int(p, kept, REC[g_game].health));
        cod_append(after, (int)sizeof after, line);
    }
    for (k = 0; k < e->count; ++k) {
        const char *what = e->events[k].what == DAILY_SICK ? "Became sick" : "Recovered";
        if (e->events[k].what != DAILY_SICK && e->events[k].what != DAILY_WELL) {
            continue;                 /* a feature's: its own record says it */
        }
        daily_when(when, e->events[k].when);
        if (e->events[k].since != 0) {
            daily_when(since, e->events[k].since);
            wsprintfA(line, "  %s: between %s and %s\n", what, since, when);
        } else {
            wsprintfA(line, "  %s: %s\n", what, when);
        }
        cod_append(after, (int)sizeof after, line);
    }
    if (e->more != 0) {
        wsprintfA(line, "  More sickness changes that day: %u\n", e->more);
        cod_append(after, (int)sizeof after, line);
    }
    if (after[0] != '\0') {
        cod_append(after, (int)sizeof after, "  Changed by: Everyday life\n");
        (void)cod_write(LOG_DAILY, record, check, before, after, 1);
    }
}

/* At a save, after the roster for the next save is kept (cod_roster.inc roster_reconcile): `kept` the villagers of
   the last save (`have_previous`), `kept_match` each one's place in `live` now (-1 and below: gone), `stamp` this
   save's time. */
static void daily_saved(int slot, int have_previous, const unsigned char *const *kept, unsigned int kept_count,
                        const int *kept_match, const int *live, int live_count, unsigned char *records,
                        const unsigned char *stamp) {
    const struct game_records *r = &REC[g_game];
    unsigned int span = r->snapshot_hi - r->snapshot_lo;
    unsigned __int64 now;
    unsigned int now_day = 0, day, count = 0, i, k;
    unsigned int days = 0;
    const struct daily_entry *entries;
    DWORD length = 0;
    int result, day_known, kept_ok, rollover;

    if (DAILY_AT[g_game].count == 0 || records == NULL || slot <= 0) {
        return;
    }
    if (daily_file == NULL) {
        daily_file = (unsigned char *)VirtualAlloc(NULL, daily_max_bytes() * 2u, MEM_COMMIT | MEM_RESERVE,
                                                   PAGE_READWRITE);
        if (daily_file == NULL) {
            return;
        }
        daily_next = daily_file + daily_max_bytes();
    }
    if (slot != daily.slot) {
        daily.slot = slot;
        daily.path[0] = '\0';
        vv_sidecar_gate_bind(&daily.gate, 0x700 + g_game * 16 + slot);
    }
    if (daily.path[0] == '\0' && !daily_build_path(slot, daily.path)) {
        return;
    }
    result = vv_sidecar_load(&daily.gate, daily.path, daily_file, daily_max_bytes(), &length, daily_validate, NULL);
    if (result == VV_SIDECAR_LOAD_BLOCKED) {
        return;                       /* at a later save: the changes wait in the tick's tables */
    }
    daily_poll(records);              /* a feature's change since the last frame: its own record's, not the day's */
    memcpy(&now, stamp, sizeof now);
    day_known = daily_day_now(records, &now_day);
    entries = (const struct daily_entry *)(daily_file + DAILY_HEADER);
    kept_ok = result == VV_SIDECAR_LOAD_VALID && have_previous
              && *(const unsigned int *)(daily_file + 12) == kept_count;
    day = kept_ok ? *(const unsigned int *)(daily_file + 16) : now_day;
    rollover = kept_ok && day_known && now_day > day;
    if (rollover) {
        days = now_day - day;
        day = now_day;
    }
    for (i = 0; i < RECORDS_MAX; ++i) {
        daily_live_of[i] = -1;
    }
    for (i = 0; have_previous && i < (unsigned int)live_count; ++i) {
        daily_live_of[live[i]] = (int)i;
    }
    memset(daily_carry, 0, sizeof daily_carry);
    memset(daily_write, 0, sizeof daily_write);
    /* Each villager kept at the last save: their day so far, and this save's changes. */
    for (k = 0; have_previous && k < kept_count; ++k) {
        struct daily_entry *e = &daily_kept[k];
        unsigned int index = (unsigned int)(kept[k][0] | kept[k][1] << 8);
        unsigned int who = cod_fingerprint(id_field(kept[k], 1, r->name), r->name_capacity, 0);
        int l = kept_match[k];
        const unsigned char *now_record = l >= 0 ? records + (size_t)live[l] * r->stride : NULL;
        unsigned __int64 saved;
        memcpy(&saved, kept[k] + 8, sizeof saved);
        if (kept_ok && entries[k].index == index && entries[k].who == who) {
            *e = entries[k];
        } else {
            daily_begin(e, kept[k], 1, index, saved, 0);      /* from the roster's own copy of them */
        }
        if (index < RECORDS_MAX && ds_moved[index].who != 0 && ds_moved[index].who == who) {
            /* What a feature's own record told: the day so far ends where the feature found them, and goes on from
               where it left them. */
            unsigned int s;
            for (s = 0; s < DAILY_FIELDS; ++s) {
                int *value = s == DAILY_HEALTH ? &e->health : &e->skills[s];
                if (!(ds_moved[index].mask & (1u << s)) || (s != DAILY_HEALTH && s >= DAILY_AT[g_game].count)) {
                    continue;
                }
                if (e->early & (1u << s)) {
                    *value += ds_moved[index].now[s] - ds_moved[index].was[s];   /* a second that day */
                } else {
                    e->early |= 1u << s;
                    e->early_from[s] = *value;
                    e->early_to[s] = ds_moved[index].was[s];
                    *value = ds_moved[index].now[s];
                }
            }
        }
        {
            static struct daily_entry seen;
            memset(&seen, 0, sizeof seen);
            (void)daily_gather(&seen, now_record != NULL ? live[l] : -1, who);
            daily_merge(e, &seen, daily_sick(kept[k], 1), now_record != NULL ? daily_sick(now_record, 0) : -1, saved,
                        now);
        }
        if (now_record != NULL) {
            if (rollover) {
                daily_write[k] = (unsigned char)daily_changed(e, now_record, 0);
                daily_begin(&daily_carried[l], now_record, 0, (unsigned int)live[l], now, 0);
            } else {
                daily_carried[l] = *e;
            }
            daily_carry[l] = 1;
        } else {
            daily_write[k] = (unsigned char)daily_changed(e, kept[k], 1);   /* gone: their day ends as last seen */
        }
    }
    /* The file for the next save: one entry per villager of the roster just kept, in its order. */
    for (i = 0; i < r->slots && i < RECORDS_MAX; ++i) {
        const unsigned char *record = records + (size_t)i * r->stride;
        struct daily_entry *e = (struct daily_entry *)(daily_next + DAILY_HEADER) + count;
        int l;
        if (!rec_present(record) || !roster_member(record)) {
            continue;
        }
        l = daily_live_of[i];
        if (l >= 0 && daily_carry[l]) {
            *e = daily_carried[l];
            e->index = (unsigned short)i;
            e->who = cod_name_hash(record);
        } else {
            /* Came since the last save (or the first save kept): their day begins now. */
            daily_begin(e, record, 0, i, now, have_previous ? DAILY_ARRIVED : 0);
            (void)daily_gather(e, (int)i, cod_name_hash(record));
        }
        ++count;
    }
    {
        unsigned int *head = (unsigned int *)daily_next;
        const void *parts[1];
        DWORD sizes[1];
        memset(head, 0, DAILY_HEADER);
        head[0] = DAILY_MAGIC;
        head[1] = DAILY_VERSION;
        head[2] = (unsigned int)g_game;
        head[3] = count;
        head[4] = day;
        memcpy(daily_next + 24, &now, sizeof now);
        parts[0] = daily_next;
        sizes[0] = DAILY_HEADER + count * (unsigned int)sizeof(struct daily_entry);
        if (!vv_sidecar_publish(&daily.gate, daily.path, parts, sizes, 1)) {
            return;                   /* nothing written: the next save ends the day */
        }
    }
    /* Kept: the tick's changes are in the file now, and each record ends a day the file has moved past. */
    memset(ds_count, 0, sizeof ds_count);
    memset(ds_more, 0, sizeof ds_more);
    memset(ds_orphans, 0, sizeof ds_orphans);
    memset(ds_moved, 0, sizeof ds_moved);
    /* ...and the tick goes on from what this save holds, so the next change it sees is the next one. */
    for (i = 0; i < r->slots && i < RECORDS_MAX; ++i) {
        const unsigned char *record = records + (size_t)i * r->stride;
        if (rec_present(record) && roster_member(record)) {
            ds_who[i] = cod_name_hash(record);
            ds_sick[i] = (signed char)daily_sick(record, 0);
        } else {
            ds_who[i] = 0;
        }
    }
    for (k = 0; have_previous && k < kept_count; ++k) {
        int l = kept_match[k];
        if (!daily_write[k]) {
            continue;
        }
        if (l >= 0) {
            const unsigned char *now_record = records + (size_t)live[l] * r->stride;
            daily_log(&daily_kept[k], now_record, 0, now_record, 1, now, days);
        } else {
            unsigned __int64 saved;
            memcpy(&saved, kept[k] + 8, sizeof saved);
            memset(roster_scratch, 0, r->stride);
            memcpy(roster_scratch + r->snapshot_lo, kept[k] + ROSTER_ENTRY_HEAD, span);
            daily_log(&daily_kept[k], kept[k], 1, roster_scratch, 0, saved, 0);
        }
    }
}

/* Start Over erased `slot`: its days go with it. */
static void daily_reset(int slot) {
    char path[MAX_PATH];
    if (slot == daily.slot) {
        vv_sidecar_gate_bind(&daily.gate, -1);
        daily.slot = 0;
        daily.path[0] = '\0';
    }
    if (slot >= 1 && slot <= 5 && DAILY_AT[g_game].count != 0 && daily_build_path(slot, path)) {
        DeleteFileA(path);
    }
    daily_forget();
}
