/* "Arrived" records: every villager who joins the village without being born
   into it, in the Births and Conceptions log, every game.  Included by
   vvfp_cause_of_death.c.  native/shared/arrival_backfill.h has the record's
   format and the owner's words.

   WHO ARRIVES.  Every villager the game's own creators make is reported here
   (roster_created, cod_roster_sites.inc): a birth, an island event's
   newcomer, the Barrel O' Babies, the Custom Island Event's new villagers.
   A birth is not an arrival: the path that made it says so (a marker of the
   delivery, cod_arrival_sites.inc), and so does the Births and Conceptions
   log (VvfpCauseNoteArrival, from the birth hook right after the creator, in
   the same frame).  A record the game makes and takes away again (The Lost
   Children's stranger, the ghosts, the stand-ins) is not one either.
   Everything else the creators make is an arrival.

   New Believers: a Heathen is never a villager (the owner), but the logs
   record the Heathens too (the owner, 2026-11-22: "do the logs log heathens
   too? they should"): a Heathen the creator makes -- the camp with the
   village's founders ("Founder"), Barrel O' Babies! (heathens), a Custom
   Island Event's -- gets an Arrived record like anyone, and the Parentage
   Export marks it "  Faction: Heathen" ("Isolan" with Guardians of Isola)
   from the record's faction byte, so every reader that counts the village
   leaves it out (Heathens never count).  A Heathen converted to a believer
   IS one of the tribe from that moment, and the faction byte (+0x1CEC) is
   cleared in place (the setter 0x466880): the tick sees a record it saw as a
   Heathen become a believer, and that is an arrival of the tribe, "Converted
   from the Heathens" (no Faction line: a believer).  The Heathens already in
   a village before this record existed are not backfilled (the History
   snapshots list them, each with its Faction line).

   HOW THEY CAME (the owner's words for the "How:" line).  The path's marker
   names it: "Founder" (the new-village seeding), the island event's title,
   "Barrel of Babies" (natural or bought: the purchase runs the game's own
   barrel); "Custom Island Event" when the Story / Cheat Upgrades companion
   says its event made them (VvfpCauseArrivedBy); "Converted from the
   Heathens"; "added outside a recorded event" on any other path (a creator's
   villager no listed path made: never a guess, and never "unknown", which
   the backfill keeps for the villagers it finds with no record at all).

   WHEN.  The arrival is decided at the first tick after the creator (the
   birth note has come by then, the event has written the villager's name,
   age and looks), and its age then is the age at arrival.  The record is
   written at the next save of the slot it was made in, where the logs are
   named.  A founder is written only at a save with no village saved in the
   slot before (the reconciliation's have_previous), and only from the
   seeding's new-village callers: the startup scan's and the no-save-yet
   seeding run ahead of a load that overwrites what they made, so theirs
   are temporary (cod_arrival_sites.inc) -- an existing village saved for
   the first time by this build has no Village Roster file either.  A villager
   who arrived and leaves (a burial, a disappearance) before that save gets
   the record at the departure, while the record still holds them.  Either
   way the arrival is reported to the reconciliation, so the Unaccounted
   Villagers log never lists them.

   THE BACKFILL.  VvfpCauseScanArrivals / VvfpCauseRepairArrivals (and
   ...Now), for the cross-check, like the graves': the village's villagers (believers,
   and in The Lost Children to New Believers only those with no parents on
   their record -- a villager with parents was born) are handed to
   RecordArrivalsMissingFromLog, which counts those with no Birth or Arrived
   record; after Repair, at the next save, each gets an Arrived record marked
   "Recorded afterwards" -- "How: Founder" when the village's first Village
   History snapshot lists them, else "unknown" -- and once all are on disk the
   slot's marker says it is done, for good.  A new village's founders this
   companion did not see made (made before this record existed, or by a
   build that installed it only once a village was shown) are found the same
   way. */

#define ARRIVAL_NONE 0
#define ARRIVAL_MADE 1          /* made by a creator, not yet decided */
#define ARRIVAL_PENDING 2       /* an arrival, its record written at the next save */

#define ARRIVAL_HOW 48
#define ARRIVAL_PARENTS 256

static vv_arrival_fact arrival_facts[RECORDS_MAX];
static int arrival_fact_index[RECORDS_MAX];

static struct {
    signed char tag;            /* report_tag() when made: the slot it counts for */
    unsigned char state;
    unsigned char born;         /* a birth: the Births log's note, or a birth path's marker */
    unsigned char founder;      /* made by the new-village seeding */
    unsigned char heathen;      /* New Believers: a Heathen when decided (marked a Heathen when written) */
    int age;                    /* at arrival */
    char how[ARRIVAL_HOW];
    /* The parents the Custom Island Event chose (VvfpCauseArrivedParents):
       the "  Parents:" block, as every Village History record prints it. */
    char parents[ARRIVAL_PARENTS];
} arrivals[RECORDS_MAX];

/* New Believers: -1 unknown, 0 a believer, 1 a Heathen -- as the tick last
   saw the record. */
static signed char faction_seen[RECORDS_MAX];
static int faction_ready;

/* The player's answer to the backfill, per slot, this session. */
static signed char arrivals_repair[6];
/* ...and to the Birth records' backfill (The Lost Children to New Believers). */
static signed char births_repair[6];

/* The Births and Conceptions log recorded a birth into `index`. */
static void arrival_noted_birth(int index) {
    if (index >= 0 && index < RECORDS_MAX && arrivals[index].state == ARRIVAL_MADE) {
        arrivals[index].born = 1;
    }
}

#include "cod_arrival_sites.inc"

/* The return address in the stack slot `offset` above the hook's esp: the
   game's own, even while a Story / Cheat Upgrades scope call has its own
   there (cod_arrival_sites.inc) -- that companion says whose it is. */
typedef unsigned int (__stdcall *story_caller_fn)(unsigned int slot);
#ifdef VVFP_TEST
static story_caller_fn test_story_caller;
#endif

static story_caller_fn arrival_story_caller(void) {
    HMODULE story;
#ifdef VVFP_TEST
    if (test_story_caller != NULL) {
        return test_story_caller;
    }
#endif
    story = GetModuleHandleA("VVFP Story Upgrades.dll");
    return story != NULL ? (story_caller_fn)GetProcAddress(story, "VvfpStoryCallerReturn") : NULL;
}

static unsigned int arrival_slot(const unsigned int *regs, unsigned int offset, story_caller_fn caller) {
    unsigned int game_return = caller != NULL ? caller(regs[R_ESP] + offset) : 0u;
    return game_return != 0u ? game_return : reg_stack(regs, offset);
}

/* The marker naming the path that made the villager at the hook `site_va`:
   each is read at its own fixed place in the stack (cod_arrival_sites.inc),
   never searched for.  NULL when none matches. */
static const struct arrival_marker *arrival_marker_of(unsigned int site_va, const unsigned int *regs) {
    const struct arrival_marker *table = NULL;
    story_caller_fn caller;
    int count = 0;
    int k;
    if (regs == NULL) {
        return NULL;
    }
    caller = arrival_story_caller();
    arrival_markers(&table, &count);
    for (k = 0; k < count; ++k) {
        const struct arrival_marker *m = &table[k];
        if (m->site != site_va || arrival_slot(regs, m->offset, caller) != m->value) {
            continue;
        }
        if (m->need_offset != 0u && arrival_slot(regs, m->need_offset, caller) != m->need_value) {
            continue;
        }
        return m;
    }
    return NULL;
}

/* A creator made `index`, at the hook `site_va` with `regs` (NULL: not
   known). */
static void arrival_created(int index, unsigned int site_va, const unsigned int *regs) {
    const struct arrival_marker *m;
    if (index < 0 || index >= RECORDS_MAX) {
        return;
    }
    m = arrival_marker_of(site_va, regs);
    arrivals[index].tag = report_tag();
    arrivals[index].state = ARRIVAL_MADE;
    arrivals[index].born = (unsigned char)(m != NULL && (m->kind == MARK_BIRTH || m->kind == MARK_TEMPORARY));
    arrivals[index].founder = (unsigned char)(m != NULL && m->kind == MARK_FOUNDER);
    /* A new village's founders are seeded before the game gives the village
       its slot: the slot the host reports then is a stale one (live, The
       Lost Children with a fresh profile: 5, the village then saved in 1), so
       their records were never written.  They count for the slot of the
       first save instead -- which writes them only when no village was saved
       there before (arrival_save), so a seeding a load replaces still writes
       nothing. */
    if (arrivals[index].founder) {
        arrivals[index].tag = REPORT_EARLY;
        if (arrived[index] != REPORT_NONE) {
            arrived[index] = REPORT_EARLY;    /* the reconciliation's report, likewise */
        }
    }
    arrivals[index].age = 0;
    arrivals[index].heathen = 0;
    arrivals[index].how[0] = '\0';
    arrivals[index].parents[0] = '\0';
    if (m != NULL && m->label != NULL) {
        lstrcpynA(arrivals[index].how, m->label, ARRIVAL_HOW);
    }
    faction_seen[index] = -1;
}

static int arrival_heathen(const unsigned char *record) {
    return REC[g_game].heathen != 0u && record[REC[g_game].heathen] != 0;
}

/* Born in the village: the record keeps their parents' names (The Lost
   Children on; A New Home keeps none). */
static int arrival_parented(const unsigned char *record) {
    static const unsigned int PARENTS[6][2] = {
        { 0, 0 }, { 0, 0 }, { 0x57Du, 0x596u }, { 0xDF8u, 0xE11u },
        { 0x1BC0u, 0x1BD9u }, { 0x1BC0u, 0x1BD9u },
    };
    return PARENTS[g_game][0] != 0u
        && (record[PARENTS[g_game][0]] != 0 || record[PARENTS[g_game][1]] != 0);
}

/* Born in the village, by what the patcher keeps: the parents on the record
   (The Lost Children on), or A New Home's in Show Parents in Details
   Screen's Parentage Records (vv1_parent_names, cod_roster.inc): never an
   arrival (the owner, 2026-11-03). */
static int arrival_born_here(int index, const unsigned char *record) {
    char father[ROSTER_PARENT_NAME], mother[ROSTER_PARENT_NAME];
    return g_game == 1 ? vv1_parent_names(index, father, mother, (int)sizeof father)
                       : arrival_parented(record);
}

/* Decide a made record: a birth or gone -> nothing; otherwise an arrival,
   aged as it is now -- a Heathen too, whose record the exporter marks a
   Heathen (above).  A "founder" whose record keeps parents was born in a
   village a load put there (the seeding ran ahead of it): never an arrival
   (the owner's v1.35.58 live pass, Miki and Mem). */
static void arrival_decide(int index) {
    const unsigned char *record = cod_record(index);
    if (arrivals[index].state != ARRIVAL_MADE) {
        return;
    }
    if (arrivals[index].born || record == NULL || !roster_member(record)
        || (arrivals[index].founder && arrival_parented(record))) {
        arrivals[index].state = ARRIVAL_NONE;
        return;
    }
    arrivals[index].state = ARRIVAL_PENDING;
    arrivals[index].age = rec_age(record);
    arrivals[index].heathen = (unsigned char)arrival_heathen(record);
    if (arrivals[index].how[0] == '\0') {
        /* A creator's villager on no listed path: the game made them, and no
           path the patcher can prove says how (cod_arrival_sites.inc). */
        lstrcpynA(arrivals[index].how, "added outside a recorded event", ARRIVAL_HOW);
    }
}

/* The Arrived record of `index`, from its live record. */
static void arrival_write(int index) {
    const unsigned char *record = cod_record(index);
    char before[VV_ARRIVAL_BEFORE];
    char after[96 + 128 + ARRIVAL_PARENTS];
    char own[128];
    if (record == NULL) {
        return;
    }
    wsprintfA(before, "  Age at arrival: %d\n  Sex: %s\n", arrivals[index].age,
              roster_sex(*(const int *)(record + REC[g_game].sex)));
    /* A Heathen's record the exporter marks from the faction byte; one who arrived a Heathen and has converted
       since (arrival_tick writes that one first) is marked here, as they arrived. */
    if (arrivals[index].heathen && !arrival_heathen(record)) {
        lstrcatA(before, "  Faction: ");
        lstrcatA(before, vv5_heathen_word());
        lstrcatA(before, "\n");
    }
    /* A New Home keeps no parents on the record: the Show Parents companion's, where it knows them,
       in the place the other games' exporter prints the record's own -- before "How:", and never
       beside the Custom Island Event's chosen ones (cod_roster.inc vv1_parents_block). */
    own[0] = '\0';
    if (arrivals[index].parents[0] == '\0') {
        vv1_parents_block(own, (int)sizeof own, index);
    }
    wsprintfA(after, "%s  How: %s\n%s", own, arrivals[index].how, arrivals[index].parents);
    COD_COUNT(arrivals);
    cod_write(LOG_ARRIVED, record, 1, before, after, 2);
}

/* New Believers: a believer the tick saw become a Heathen -- The Mask's
   "...and is a believer no more" (string 0xA41B8), the Custom Island Event's
   "Becomes a Heathen", any path -- leaves the tribe (the owner: a Heathen is
   never a villager), the mirror of "Converted from the Heathens": a
   "Disappeared" record in the Deaths and Disappearances log, "Left the
   tribe: became a Heathen".  The record is still theirs and still in the
   Village Roster (Heathens are kept there too), so no departure is reported
   to the reconciliation -- which would make the next save call them an
   unaccounted arrival -- and they are never Unaccounted.  An Arrived record
   not yet written is written first, so the two read in order.  Converted
   back, the tick writes their Arrived record as for any Heathen. */
/* New Believers with Guardians of Isola Rewrite (the owner, 2026-11-22): the record says "Left the tribe: became
   an Isolan".  The rewrite is seen as the Faith popup sees it (story_faith_notice.inc faith_notice_left_the_tribe):
   the game's own eSayStoppedBelieving (string 0x48, table 0x5240A8: { id, name, built-in, loaded }) says "left the
   tribe". */
static int arrival_guardians_on(void) {
    static const char WORDS[] = "left the tribe";
    int found = 0;
    __try {
        const unsigned int *entry = *(const unsigned int *const *)(UINT_PTR)(0x5240A8u + 4u * 0x48u);
        const char *text;
        int i, k;
        if (entry != NULL && entry[0] == 0x48u) {
            text = (const char *)(UINT_PTR)(entry[3] != 0 ? entry[3] : entry[2]);
            for (i = 0; text != NULL && text[i] != '\0' && i < 256 && !found; ++i) {
                for (k = 0; WORDS[k] != '\0'; ++k) {
                    char c = text[i + k];
                    if (c >= 'A' && c <= 'Z') {
                        c = (char)(c - 'A' + 'a');
                    }
                    if (c != WORDS[k]) {
                        break;
                    }
                }
                found = WORDS[k] == '\0';
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        found = 0;
    }
    return found;
}

static void arrival_left_for_the_heathens(int index, const unsigned char *record) {
    char before[256];
    if (arrivals[index].state != ARRIVAL_NONE) {
        arrival_departed(index);
    }
    wsprintfA(before, "  Age: %d\n  Sex: %s\n  What happened: Left the tribe: became %s\n",
              rec_age(record), roster_sex(*(const int *)(record + REC[g_game].sex)),
              g_game == 5 && arrival_guardians_on() ? "an Isolan" : "a Heathen");
    COD_COUNT(left_tribe);
    cod_write(LOG_DISAPPEARED, record, 1, before, NULL, 1);
}

/* New Believers: the leaving seen where it happens, the faction setter
   0x466880 (thiscall on the record; [esp+4] = the new faction byte; ret 4),
   before it writes +0x1CEC.  The tick alone cannot see a believer who
   becomes a Heathen between two of its looks: the life tick 0x472C90 runs
   for every age unit, live and in the load-time catch-up (and a Time
   Warp), and its belief drift 0x468040 can bring faith to 0, which
   converts (0x467F90 -> 0x4669E0) -- in the catch-up inside the load, so
   the tick's first look already finds a Heathen (faction_seen -1) and the
   roster, which keeps Heathens, never calls her Unaccounted: she left with
   no record.  Every setter call that makes a believer a Heathen, by its
   return address (all seven callers enumerated in the stock executable):
     0x466A04  to a Heathen, 0x4669E0 -- its one caller is SetFaith
               0x467F90 at faith 0 or below (the belief drift, preaching,
               The Spa, The Cracked Mask, every faith change) and the
               Custom Island Event's "Becomes a Heathen";
     0x415D11  The Spa, "Enjoy the pools" (after its SetFaith(-10));
     0x416C60  The Cracked Mask, "Trick" (likewise).
   Not leavings: 0x46697D the conversion to a believer (0), 0x41699F (0),
   0x466BEA a load copying the saved byte into a record the reset emptied,
   0x46FC4E the Heathen creator's new record.  A record that is already a
   Heathen (The Spa's second call) is no change.  The tick then knows her
   as a Heathen, so it writes nothing more. */
static void vv5_faction_set(int site, const unsigned int *regs) {
    unsigned char *record = (unsigned char *)(uintptr_t)regs[R_ECX];
    unsigned int from = reg_stack(regs, 0);
    int index;
    (void)site;
    if ((reg_stack(regs, 4) & 0xFFu) == 0
        || (from != 0x466A04u && from != 0x415D11u && from != 0x416C60u)) {
        return;
    }
    index = cod_index_of(record);
    if (index < 0 || index >= RECORDS_MAX || !roster_member(record) || arrival_heathen(record)) {
        return;
    }
    if (!faction_ready) {
        memset(faction_seen, -1, sizeof faction_seen);
        faction_ready = 1;
    }
    arrival_left_for_the_heathens(index, record);
    faction_seen[index] = 1;
}

static void faction_sites(void) {
    if (g_game == 5) {
        cod_add(0x466880u, "8A442404" "8AD0", vv5_faction_set);
    }
}

/* ---- A report stays with the villager it was made for ------------------------

   An arrival is reported by its record (the creator hands it over), and the record is all the
   save-time reconciliation and the Arrived record have to go on.  A record holds another villager
   once the village is loaded again with no save between (the identity audit, case 4): the save
   was refused, or the game was closed, and the slot was loaded again as its last save holds it --
   the newcomer is gone, and whoever that save kept in the record is back in it.  The report would
   then write that villager an Arrived record, or call a real newcomer in the record reported.

   So each record's report also keeps who it was made for -- name, sex, head, body, likes and
   dislikes, taken at the first frame after the creator, when the game has named the villager --
   and every frame (and at the save) follows them: one thing at a time may change in place (Last
   Names or Rename, Change Appearance or an island event's new head, new likes or dislikes) and the
   report goes on with them; a record emptied with no departure reported, or holding a villager of
   the other sex or different in two of those at once, holds somebody else, and the report is
   dropped -- that villager is matched by who they are at the save, never by the record.  (The
   struct is in cod_roster.inc: every new report starts it afresh.) */
static unsigned int who_hash(const unsigned char *p, unsigned int n, int to_terminator) {
    unsigned int h = 2166136261u, k;
    for (k = 0; k < n; ++k) {
        if (to_terminator && p[k] == 0) {
            break;
        }
        h = (h ^ p[k]) * 16777619u;
    }
    return h;
}

static void who_take(struct report_who *w, const unsigned char *record) {
    const struct game_records *r = &REC[g_game];
    w->known = 1;
    w->sex = *(const int *)(record + r->sex);
    w->head = *(const int *)(record + r->head);
    w->body = *(const int *)(record + r->body);
    w->age = rec_age(record);
    w->name = who_hash(record + r->name, r->name_capacity, 1);
    w->prefs = PREFS[g_game][2] != 0u
        ? who_hash(record + PREFS[g_game][0], 4u * PREFS[g_game][2], 0)
              ^ (who_hash(record + PREFS[g_game][1], 4u * PREFS[g_game][2], 0) * 31u)
        : 0u;
}

/* Whether `record` is still the villager `w` was taken from: the same sex, and nothing of name, looks,
   likes-and-dislikes changed -- or exactly one of them, changed IN PLACE: her age the same as at the
   last look or one unit on (Codex, #601).  A load with no save between can put the saved occupant
   straight into the newcomer's record, sharing two of those with her; that is another villager, of
   her own age, and the report is never carried to her. */
static int who_still(const struct report_who *w, const unsigned char *record) {
    struct report_who now;
    int changed;
    who_take(&now, record);
    if (now.sex != w->sex) {
        return 0;
    }
    changed = (now.name != w->name) + (now.head != w->head || now.body != w->body) + (now.prefs != w->prefs);
    if (changed == 0) {
        return 1;
    }
    /* ...or, the NAME the same, the looks AND the likes-and-dislikes changed in place together: The
       Secret City's new Tribal Chief takes the robe's body and loses a dislike of dancing in one moment
       (the owner, v1.35.80 update: a change of looks or title never means a villager left). */
    if (changed == 2 && now.name == w->name) {
        changed = 1;
    }
    return changed == 1 && now.age - w->age >= 0 && now.age - w->age <= 1;
}

/* A SEX CHANGE in play (native/shared/sex_change.h): the arrival reported for the record is still theirs. */
static int report_sex_changed(int index, const unsigned char *record, const unsigned char *before) {
    if (index < 0 || index >= RECORDS_MAX || !report_who[index].known
        || report_who[index].sex != *(const int *)(before + REC[g_game].sex)) {
        return 0;
    }
    report_who[index].sex = *(const int *)(record + REC[g_game].sex);
    return 1;
}

/* VvfpVillagerSexChanged (native/shared/sex_change.h): `record` live (the new sex), `before` as it was.  The
   villager is the same one: an arrival reported for their record stays theirs, and New Believers' Former Heathens
   roster follows them.  The save-to-save roster needs nothing now: at the save the slot's "Sex Changes" log says
   whose sex changed (cod_roster.inc roster_sex_follow).  1 when anything was carried. */
int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    int index, carried;
    if (game != g_game || record == NULL || before == NULL || slot <= 0 || slot != cod_slot()) {
        return 0;
    }
    index = cod_index_of((const unsigned char *)record);
    carried = report_sex_changed(index, (const unsigned char *)record, (const unsigned char *)before);
    carried |= former_sex_changed(index, (const unsigned char *)record);
    return carried;
}

static void report_follow(void) {
    unsigned char *records = cod_records();
    int i;
    if (records == NULL) {
        return;
    }
    for (i = 0; i < RECORDS_MAX && (unsigned int)i < REC[g_game].slots; ++i) {
        const unsigned char *record = records + (size_t)i * REC[g_game].stride;
        if (arrived[i] == REPORT_NONE && arrivals[i].state == ARRIVAL_NONE) {
            report_who[i].known = 0;
            continue;
        }
        if (!roster_member(record)) {
            if (report_who[i].known) {
                /* Emptied with no departure reported (a departure clears the report): the village
                   was loaded again, without the villager the report was made for. */
                arrived[i] = REPORT_NONE;
                arrivals[i].state = ARRIVAL_NONE;
                report_who[i].known = 0;
            }
            continue;
        }
        if (!report_who[i].known) {
            who_take(&report_who[i], record);   /* the first look after the creator */
            continue;
        }
        if (!who_still(&report_who[i], record)) {
            arrived[i] = REPORT_NONE;           /* somebody else in the record now */
            arrivals[i].state = ARRIVAL_NONE;
            report_who[i].known = 0;
            continue;
        }
        who_take(&report_who[i], record);       /* changed in place: the report goes on with them */
    }
}

/* Every frame: decide what was made, and see New Believers' conversions. */
static void arrival_tick(void) {
    unsigned char *records = cod_records();
    int i;
    report_follow();
    for (i = 0; i < RECORDS_MAX && (unsigned int)i < REC[g_game].slots; ++i) {
        arrival_decide(i);
    }
    if (REC[g_game].heathen == 0u || records == NULL) {
        return;
    }
    if (!faction_ready) {
        memset(faction_seen, -1, sizeof faction_seen);
        faction_ready = 1;
    }
    former_follow(records);           /* a former Heathen whose likes changed stays one */
    for (i = 0; i < RECORDS_MAX && (unsigned int)i < REC[g_game].slots; ++i) {
        const unsigned char *record = records + (size_t)i * REC[g_game].stride;
        int heathen;
        if (!roster_member(record)) {
            faction_seen[i] = -1;
            former_forget(i);
            continue;
        }
        heathen = arrival_heathen(record);
        former_tick(i, record, heathen, faction_seen[i]);
        if (faction_seen[i] == 0 && heathen) {
            arrival_left_for_the_heathens(i, record);
        }
        if (faction_seen[i] == 1 && !heathen && arrivals[i].state == ARRIVAL_PENDING && arrivals[i].heathen) {
            /* A Heathen whose own Arrived record is not written yet converted: that record first, marked a
               Heathen, then the tribe's "Converted from the Heathens", in order. */
            if (cod_slot() > 0 && report_counts(arrivals[i].tag, cod_slot())) {
                arrival_write(i);
            }
            arrivals[i].state = ARRIVAL_NONE;
        }
        if (faction_seen[i] == 1 && !heathen && arrivals[i].state == ARRIVAL_NONE) {
            arrivals[i].tag = report_tag();
            arrivals[i].state = ARRIVAL_PENDING;
            arrivals[i].born = 0;
            arrivals[i].heathen = 0;          /* a believer now: the tribe's arrival, never marked */
            arrivals[i].age = rec_age(record);
            lstrcpynA(arrivals[i].how, vv5_word_converted(), ARRIVAL_HOW);   /* "...the Isolans" with Guardians of Isola */
            arrivals[i].parents[0] = '\0';
            roster_arrived(i);
        }
        faction_seen[i] = (signed char)heathen;
    }
}

/* `index` leaves the village: an arrival not yet written is written now,
   while the record still holds them. */
static void arrival_departed(int index) {
    if (index < 0 || index >= RECORDS_MAX) {
        return;
    }
    arrival_decide(index);
    if (arrivals[index].state == ARRIVAL_PENDING && cod_slot() > 0
        && report_counts(arrivals[index].tag, cod_slot())) {
        arrival_write(index);
    }
    arrivals[index].state = ARRIVAL_NONE;
    faction_seen[index] = -1;
}

/* At a save of `slot`, before the reconciliation lists anyone: the
   arrivals made for it get their records.  A founder -- made by the
   new-village seeding -- only at a save with no village saved in the slot
   before (`same_village` 0: the new village's first save): the seeding also
   runs ahead of a load that then overwrites what it made (The Lost
   Children's startup scan), and those were never this village's. */
static void arrival_save(int slot, int same_village) {
    int i;
    for (i = 0; i < RECORDS_MAX && (unsigned int)i < REC[g_game].slots; ++i) {
        if (arrivals[i].state == ARRIVAL_NONE || !report_counts(arrivals[i].tag, slot)) {
            continue;
        }
        arrival_decide(i);
        if (arrivals[i].state == ARRIVAL_PENDING && (!arrivals[i].founder || !same_village)) {
            arrival_write(i);
        }
        arrivals[i].state = ARRIVAL_NONE;
    }
}

static void arrival_reset(int slot) {
    int i;
    for (i = 0; i < RECORDS_MAX; ++i) {
        if (arrivals[i].tag == slot) {
            arrivals[i].state = ARRIVAL_NONE;
        }
    }
    memset(faction_seen, -1, sizeof faction_seen);
    former_reset(slot);
    if (slot >= 1 && slot <= 5) {
        arrivals_repair[slot] = 0;
        births_repair[slot] = 0;
    }
}

/* ---- The backfill ---------------------------------------------------------- */

/* Whether this install writes Birth records for every birth: in A New Home
   only with Show Parents in Details Screen ("VVFP VV1 Parentage.dll"). */
static int births_are_logged(void) {
    if (g_game != 1) {
        return 1;
    }
#ifdef VVFP_TEST
    if (test_vv1_births != 0) {
        return test_vv1_births > 0;
    }
#endif
    return vvfp_patcher_file_exists("VVFP VV1 Parentage.dll");
}

/* The village's villagers, members and believers, every one of them: the
   ones this backfill records -- `births` 0: with no parents on their record
   (who could have arrived); 1: with parents there (The Lost Children on:
   born in the village) -- and the others marked VV_ARRIVAL_CONTEXT, which
   are only counted (a name they share decides nothing).  -1 when the
   records are not there. */
static int arrival_gather(int births) {
    unsigned char *records = cod_records();
    int n = 0;
    unsigned int i;
    if (records == NULL) {
        return -1;
    }
    for (i = 0; i < REC[g_game].slots && i < RECORDS_MAX; ++i) {
        const unsigned char *record = records + (size_t)i * REC[g_game].stride;
        vv_arrival_fact *f;
        if (!roster_member(record) || arrival_heathen(record)) {
            continue;
        }
        f = &arrival_facts[n];
        memset(f, 0, sizeof *f);
        f->record = record;
        /* Born here: their parents are kept (on the record, or in A New
           Home's Parentage Records). */
        if (arrival_born_here((int)i, record) != births) {
            f->outcome = VV_ARRIVAL_CONTEXT;
        }
        /* Made by a creator this session, its own record not written yet:
           the live record is theirs (arrival_save, right after the backfill
           at the same save), never the backfill's as well.  The owner's
           v1.35.58 preview gave a Custom Island Event's villager both. */
        if (arrivals[i].state != ARRIVAL_NONE) {
            f->outcome = VV_ARRIVAL_CONTEXT;
        }
        wsprintfA(f->before, "  Age at arrival: (unknown)\n  Age when recorded: %d\n  Sex: %s\n",
                  rec_age(record), roster_sex(*(const int *)(record + REC[g_game].sex)));
        arrival_fact_index[n] = (int)i;
        ++n;
    }
    return n;
}

/* The village in `slot` for its backfill markers: its "Village: <name>
   (Save S)" line read from its save file by "VVFP Save Reset.dll"
   (SavedVillageHeader, as the Deaths log's grave backfill reads it); 0 when
   that cannot be told. */
static unsigned int cod_marker_village(int slot) {
    typedef int (__stdcall *saved_header_fn)(int, int, char *, int);
    char header[256];
    saved_header_fn get;
    HMODULE module = GetModuleHandleA("VVFP Save Reset.dll");
    if (module == NULL) {
        module = vvfp_patcher_dll("VVFP Save Reset.dll");
    }
    get = module != NULL ? (saved_header_fn)GetProcAddress(module, "SavedVillageHeader") : NULL;
    if (get == NULL || !get(g_game, slot, header, (int)sizeof header)) {
        return 0u;
    }
    return vv_backfill_village_id(header);
}

static int arrival_backfill_ready(void) {
    return cod_log_ready() && record_arrivals != NULL && births_are_logged();
}

/* At a save of `slot`, after Repair: each villager the log has no record
   for gets one; the marker once every one is on disk.  `save_buffer` NULL:
   right after the quit save (VvfpCauseRepairArrivalsNow), the header read
   back from the saved file. */
static void arrival_backfill_at_save(int slot, const void *save_buffer) {
    int count;
    int i;
    int done = 1;
    if (install_state != 1 || slot < 1 || slot > 5 || !arrivals_repair[slot]
        || !arrival_backfill_ready() || vv_arrival_marker_present(g_game, slot, cod_marker_village(slot))) {
        return;
    }
    count = arrival_gather(0);
    if (count < 0) {
        return;
    }
    if (count > 0 && record_arrivals(g_game, save_buffer, slot, arrival_facts, count, VV_ARRIVAL_APPLY) < 0) {
        return;
    }
    for (i = 0; i < count; ++i) {
        int outcome = arrival_facts[i].outcome;
        if (outcome == VV_ARRIVAL_CONTEXT) {
            continue;                 /* not this backfill's */
        }
        if (outcome == VV_ARRIVAL_RECORDED || outcome == VV_ARRIVAL_QUEUED) {
            roster_arrived(arrival_fact_index[i]);   /* never Unaccounted now */
            COD_COUNT(arrivals_backfilled);
        }
        if (outcome != VV_ARRIVAL_IN_LOG && outcome != VV_ARRIVAL_RECORDED) {
            done = 0;                 /* held, or undecided: the next save looks again */
        }
    }
    if (done && vv_arrival_marker_write(g_game, slot, cod_marker_village(slot))) {
        arrivals_repair[slot] = 0;
    }
}

/* ---- For the cross-check (native/shared/crosscheck_bridge.h) ---------------

   VvfpCauseScanArrivals(game, slot): how many of the village's villagers
   have neither a Birth nor an Arrived record in its Births and Conceptions
   log, writing nothing -- 0 once the slot's marker is there, -1 when that
   cannot be told now.  Call it once the village is loaded.
   VvfpCauseRepairArrivals(game, slot, repair): the player's go-ahead, given
   before a save.  1 (Repair): at the village's next save each gets an
   Arrived record marked "Recorded afterwards (arrived before this log
   existed)", how they came unknown; 0: nothing. */
__declspec(dllexport) int __stdcall VvfpCauseScanArrivals(int game, int slot) {
    int count;
    if (install_state == -1 || game < 1 || game > 5 || (g_game != 0 && game != g_game)
        || slot < 1 || slot > 5) {
        return -1;
    }
    if (install_state == 0) {
        g_game = game;
        cod_locate_table();
    }
    if (!cod_log_ready() || record_arrivals == NULL) {
        return -1;
    }
    if (!births_are_logged() || vv_arrival_marker_present(game, slot, cod_marker_village(slot))) {
        return 0;
    }
    count = arrival_gather(0);
    if (count <= 0) {
        return count;
    }
    return record_arrivals(g_game, NULL, slot, arrival_facts, count, VV_ARRIVAL_COUNT);
}

__declspec(dllexport) void __stdcall VvfpCauseRepairArrivals(int game, int slot, int repair) {
    if (game < 1 || game > 5 || (g_game != 0 && game != g_game) || slot < 1 || slot > 5) {
        return;
    }
    arrivals_repair[slot] = (signed char)(repair != 0);
}

/* VvfpCauseRepairArrivalsNow(game, slot): Repair, answered right after the
   game's quit save (native/shared/crosscheck_bridge.h): the Arrived records
   are written now from the villagers that save just wrote, as the next save
   would write them (the header read back from the saved file), and the
   marker once all are on disk.  1 when nothing is left to record. */
__declspec(dllexport) int __stdcall VvfpCauseRepairArrivalsNow(int game, int slot) {
    if (install_state != 1 || game != g_game || slot < 1 || slot > 5) {
        return 0;
    }
    arrivals_repair[slot] = 1;
    arrival_backfill_at_save(slot, NULL);
    /* Done only when every record is on disk: the marker is written only
       then.  The scan would also count a record merely held in the
       parentage DLL's queue for a save that never comes -- the game is
       closing -- as there (Codex, #542). */
    return vv_arrival_marker_present(g_game, slot, cod_marker_village(slot));
}

/* VvfpCauseVillager(game, index, name, cap, looks): the village's villager in
   record `index`, read only, for the cross-check's missing last names
   (native/shared/crosscheck_bridge.h; the owner, v1.35.66: "if repair logs
   detects a missing last name, please prompt the player to add one").
   1: a living villager of the village -- their name in name[cap], their head
   in looks[0] and body in looks[1] (0 is a real head and body); 0: no
   villager there (an empty record, a body, a statue, ghost or stand-in, a
   Heathen); -1: past the last record, or the table is not there. */
__declspec(dllexport) int __stdcall VvfpCauseVillager(int game, int index, char *name, int cap, int *looks) {
    const struct game_records *r;
    const unsigned char *record;
    unsigned char *records;
    if (install_state == -1 || game < 1 || game > 5 || (g_game != 0 && game != g_game)
        || name == NULL || cap < 2 || looks == NULL) {
        return -1;
    }
    if (install_state == 0) {
        g_game = game;
        cod_locate_table();
    }
    r = &REC[g_game];
    if (index < 0 || index >= RECORDS_MAX || (unsigned int)index >= r->slots
        || (records = cod_records()) == NULL) {
        return -1;
    }
    record = records + (size_t)index * r->stride;
    if (!roster_member(record) || arrival_heathen(record) || rec_lookalike(record) || rec_health(record) <= 0
        || record[r->name] == 0) {
        return 0;
    }
    lstrcpynA(name, (const char *)(record + r->name), cap < (int)r->name_capacity + 1 ? cap : (int)r->name_capacity + 1);
    looks[0] = *(const int *)(record + r->head);
    looks[1] = *(const int *)(record + r->body);
    return 1;
}

/* The Story / Cheat Upgrades companion: its Custom Island Event made the
   villager in `index` (right after the creator, in the same frame). */
__declspec(dllexport) void __stdcall VvfpCauseArrivedBy(int game, int index, const char *how) {
    if (install_state != 1 || game != g_game || index < 0 || index >= RECORDS_MAX || how == NULL
        || arrivals[index].state != ARRIVAL_MADE) {
        return;
    }
    lstrcpynA(arrivals[index].how, how, ARRIVAL_HOW);
}

/* New Believers' "VVFP Heathen Aging.dll": the Heathen creator has just made the Heathen in record `index`, who
   replaces a Heathen who died of old age.  The creator's record would be written as "added outside a recorded
   event" (no marker names the companion's path); the owner (2026-11-22) asked for an Arrived record of each
   replacement: one Arrived record with its age and sex and "How: " `how` (at most ARRIVAL_HOW - 1 characters
   kept), written now and marked a Heathen by the exporter (above), the creator's own dropped, the roster told (the
   save-time reconciliation never calls the newcomer Unaccounted) and the tick knowing them as a Heathen. */
__declspec(dllexport) void __stdcall VvfpCauseHeathenArrived(int game, int index, const char *how) {
    char before[96];
    char after[ARRIVAL_HOW + 16];
    char words[ARRIVAL_HOW];
    unsigned char *record;
    if (install_state != 1 || game != g_game || game != 5 || how == NULL || index < 0 || index >= RECORDS_MAX) {
        return;
    }
    record = cod_record(index);
    if (record == NULL || !rec_present(record) || rec_health(record) <= 0 || !arrival_heathen(record)) {
        return;
    }
    lstrcpynA(words, how, ARRIVAL_HOW);
    wsprintfA(before, "  Age at arrival: %d\n  Sex: %s\n", rec_age(record),
              roster_sex(*(const int *)(record + REC[g_game].sex)));
    wsprintfA(after, "  How: %s\n", words);
    arrivals[index].state = ARRIVAL_NONE;
    roster_arrived(index);
    faction_seen[index] = 1;
    COD_COUNT(arrivals);
    cod_write(LOG_ARRIVED, record, 1, before, after, 2);
}

/* New Believers' Heathen Tribe Expansion and Evolution (decision 16; native/shared/heathen_evo.h section 4): "VVFP
   Heathen Aging.dll" has just made the Heathen in record `index` the camp's `role` -- 13 the Chief, 14 the Master
   Scientist, 15 the Master Builder, 16 the Master Farmer -- after the one before died or converted (the real role,
   or for show while The Last Heathen is unsolved).  A "Took the role" record in the Births and Conceptions log,
   beside the Arrived records: the name, the age and sex, "Role: " the game's own name for it ("Heathen Chief",
   ..., or the Guardians of Isola Rewrite's, "Chief of the Native Isola Tribe", ...), the villager's identity, and
   "Faction: Heathen" ("Isolan") from the exporter.  A believer or an empty record writes nothing. */
/* The camp role's name in the Took the role and Retired to the encampment records: a puzzle role's own (12-17),
   else the camp's ordinary work (roles 1-11, which the game never names). */
#define COD_CAMP_ROLE_WORDS "a place in the camp's work"

static const char *cod_heathen_role_title(int role) {
    if (role >= 12 && role <= 17) {
        return (vv5_guardians_of_isola() ? VV5_ROLE_TITLES_ISOLAN : VV5_ROLE_TITLES_HEATHEN)[role - 12];
    }
    return COD_CAMP_ROLE_WORDS;
}

static void cod_heathen_role_record(int kind, int game, int index, int role) {
    char before[160];
    unsigned char *record;
    if (install_state != 1 || game != g_game || game != 5 || role < 1 || role > 17 || index < 0
        || index >= RECORDS_MAX) {
        return;
    }
    record = cod_record(index);
    if (record == NULL || !rec_present(record) || rec_health(record) <= 0 || !arrival_heathen(record)) {
        return;
    }
    wsprintfA(before, "  Age: %d\n  Sex: %s\n  Role: %s\n", rec_age(record),
              roster_sex(*(const int *)(record + REC[g_game].sex)), cod_heathen_role_title(role));
    faction_seen[index] = 1;
    cod_write(kind, record, 1, before, NULL, 1);
}

/* (Since the owner's retirement rule, 2026-11-26, also a retiring elder's successor: any camp role 1-17.) */
__declspec(dllexport) void __stdcall VvfpCauseHeathenRole(int game, int index, int role) {
    cod_heathen_role_record(LOG_ROLE, game, index, role);
}

/* The owner (2026-11-26): "above elderly age, heathens will "retire" and go to the encampment where younger ones
   will take their place" -- "VVFP Heathen Aging.dll" has just retired the elder Heathen in record `index` from
   `role` (the Chief, 13, only once his own puzzle is solved: the owner, 2026-12-06, "after the solve and the
   chief's puzzle is done, they can be an ordinary heathen too"): a "Retired to the encampment" record in the
   Births and Conceptions log, beside the successor's Took the role record, the same lines ("Role: " what they gave
   up), marked a Heathen. */
__declspec(dllexport) void __stdcall VvfpCauseHeathenRetired(int game, int index, int role) {
    cod_heathen_role_record(LOG_RETIRED, game, index, role);
}

/* The owner (2026-11-28; mask changes are logged): "VVFP Heathen Aging.dll" has just given the Heathen in record
   `index` the purple mask of the camp's master of `skill` (0 Farming .. 5 Devotion), `worn` 1, or taken it off at
   their death or disappearance, `worn` 0: a "Mask changed" record in the Births and Conceptions log, beside the
   Took the role records -- the age and sex, "Mask: " the change, "Master of: " the skill -- marked a Heathen by the
   exporter.  A believer or an empty record writes nothing. */
static const char *const COD_MASTER_SKILLS[6] = { "Farming", "Parenting", "Healing", "Research", "Building",
                                                  "Devotion" };

__declspec(dllexport) void __stdcall VvfpCauseHeathenMask(int game, int index, int skill, int worn) {
    char before[200];
    unsigned char *record;
    if (install_state != 1 || game != g_game || game != 5 || skill < 0 || skill > 5 || index < 0
        || index >= RECORDS_MAX) {
        return;
    }
    record = cod_record(index);
    if (record == NULL || !rec_present(record) || rec_health(record) <= 0 || !arrival_heathen(record)) {
        return;
    }
    wsprintfA(before, "  Age: %d\n  Sex: %s\n  Mask change: %s\n  Master of: %s\n", rec_age(record),
              roster_sex(*(const int *)(record + REC[g_game].sex)),
              worn ? "took the purple mask of the camp's master" : "gave up the purple mask of the camp's master",
              COD_MASTER_SKILLS[skill]);
    faction_seen[index] = 1;
    cod_write(LOG_MASK, record, 1, before, NULL, 1);
}

/* ---- Birth records, backfilled (The Lost Children to New Believers) -------

   native/shared/arrival_backfill.h.  The same shape as the Arrived records'
   backfill above: the villagers whose record keeps parents -- born in the
   village -- with no Birth or Arrived record in its Births and Conceptions
   log get a Birth record from their own record, marked "Recorded afterwards
   (born before this log existed)", at the next save after Repair; the slot's
   marker ("...Data\Births\...") once every one is on disk.  A New Home keeps
   no parents on the record: nothing to backfill there. */
static int births_backfill_ready(void) {
    return g_game >= 2 && cod_log_ready() && record_births != NULL;
}

static void births_backfill_at_save(int slot, const void *save_buffer) {
    int count;
    int i;
    int done = 1;
    if (install_state != 1 || slot < 1 || slot > 5 || !births_repair[slot]
        || !births_backfill_ready() || vv_backfill_marker_present(VV_BACKFILL_BIRTHS, g_game, slot, cod_marker_village(slot))) {
        return;
    }
    count = arrival_gather(1);
    if (count < 0) {
        return;
    }
    if (count > 0 && record_births(g_game, save_buffer, slot, arrival_facts, count, VV_ARRIVAL_APPLY) < 0) {
        return;
    }
    for (i = 0; i < count; ++i) {
        int outcome = arrival_facts[i].outcome;
        if (outcome == VV_ARRIVAL_CONTEXT) {
            continue;
        }
        if (outcome == VV_ARRIVAL_RECORDED || outcome == VV_ARRIVAL_QUEUED) {
            roster_arrived(arrival_fact_index[i]);   /* never Unaccounted now */
            COD_COUNT(births_backfilled);
        }
        if (outcome != VV_ARRIVAL_IN_LOG && outcome != VV_ARRIVAL_RECORDED) {
            done = 0;
        }
    }
    if (done && vv_backfill_marker_write(VV_BACKFILL_BIRTHS, g_game, slot, cod_marker_village(slot))) {
        births_repair[slot] = 0;
    }
}

/* VvfpCauseScanBirths(game, slot): how many of the village's villagers born
   there (their record keeps parents) have neither a Birth nor an Arrived
   record in its Births and Conceptions log, writing nothing -- 0 in A New
   Home and once the slot's marker is there, -1 when that cannot be told now.
   VvfpCauseRepairBirths(game, slot, repair): the player's answer, as for the
   arrivals. */
__declspec(dllexport) int __stdcall VvfpCauseScanBirths(int game, int slot) {
    int count;
    if (install_state == -1 || game < 1 || game > 5 || (g_game != 0 && game != g_game)
        || slot < 1 || slot > 5) {
        return -1;
    }
    if (game == 1) {
        return 0;
    }
    if (install_state == 0) {
        g_game = game;
        cod_locate_table();
    }
    if (!cod_log_ready() || record_births == NULL) {
        return -1;
    }
    if (vv_backfill_marker_present(VV_BACKFILL_BIRTHS, game, slot, cod_marker_village(slot))) {
        return 0;
    }
    count = arrival_gather(1);
    if (count <= 0) {
        return count;
    }
    return record_births(g_game, NULL, slot, arrival_facts, count, VV_ARRIVAL_COUNT);
}

__declspec(dllexport) void __stdcall VvfpCauseRepairBirths(int game, int slot, int repair) {
    if (game < 2 || game > 5 || (g_game != 0 && game != g_game) || slot < 1 || slot > 5) {
        return;
    }
    births_repair[slot] = (signed char)(repair != 0);
}

/* VvfpCauseRepairBirthsNow(game, slot): the same for the Birth records
   written from the save (The Lost Children to New Believers).  1 when
   nothing is left to record. */
__declspec(dllexport) int __stdcall VvfpCauseRepairBirthsNow(int game, int slot) {
    if (install_state != 1 || game < 2 || game != g_game || slot < 1 || slot > 5) {
        return 0;
    }
    births_repair[slot] = 1;
    births_backfill_at_save(slot, NULL);
    /* As for the arrivals: the marker, written only once every record is on
       disk, never a record merely held for a save that never comes. */
    return vv_backfill_marker_present(VV_BACKFILL_BIRTHS, g_game, slot, cod_marker_village(slot));
}

/* ...and the parents it chose for that villager (the owner, 2026-10-10:
   "the Births log's Arrived record ... must show the chosen parents"): the
   "  Parents:" block with each known parent's name, head and body, written
   after "How:" -- the block every Village History and Population record
   has, which the Family Tree and the Matchmaker read.  Right after
   VvfpCauseArrivedBy, in the same frame. */
__declspec(dllexport) void __stdcall VvfpCauseArrivedParents(int game, int index, const char *parents) {
    if (install_state != 1 || game != g_game || index < 0 || index >= RECORDS_MAX || parents == NULL
        || arrivals[index].state != ARRIVAL_MADE) {
        return;
    }
    lstrcpynA(arrivals[index].parents, parents, ARRIVAL_PARENTS);
}