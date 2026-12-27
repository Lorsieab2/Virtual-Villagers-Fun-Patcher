/* QUEUED STORY PURCHASES SURVIVE A QUIT -- included by vvfp_story_upgrades.c
   after the time skip.

   What this companion queues lived in its own memory only, while what the
   purchase paid for and armed in the game is saved with the village:

     Pick Island Event        pick_slot / pick_event, and the outcome
                              settings (`oc`); the island event made due in
                              the game's own (saved) timer
     Custom Island Event      ce_armed_event, a question's ce_choice; the same
                              saved timer (and Choose Time Skip Amount's
                              closing notice, armed the same way); and a
                              two-choice question already ON SCREEN, waiting
                              for a click (SQ_ASKED, below)
     Pick Gong of Wonder      oc_gong (The Lost Children)
     Choose Time Skip Amount  the years still to go and those done (each step
                              made is in the save already)

   A quit before the delivery kept the charge and the due timer -- which then
   gave the next load a RANDOM island event in place of the one bought -- and
   lost the rest of a time skip.

   So the queue is kept per slot beside the barrel's file:
     <save folder>\Virtual Villagers Fun Patcher Data\Paid Purchases\
         Virtual Villagers N Story Purchases - Save S.dat
   with the village's roster, each item with the moment it became what it is.
   It is rewritten (atomically, native/shared/paid_purchases.h) whenever the
   queue changes and deleted when it is empty -- delivered, refused, lapsed or
   cut short in the village it was queued in.  Another village never deletes
   it (it waits for its village); Start Over does (VvfpStoryVillageReset, and
   native/shared/save_reset.c).

   WHAT IS RESTORED, AND WHEN.  When a village is on screen with nothing
   queued in memory, the slot's file is read once for that village, and an
   item is put back -- with no new charge, and without making the island
   event due again (the save holds the timer the purchase set) -- only when
     - the file is this game's and slot's, of this build's layout;
     - its roster shares a strict majority with the village (the same
       village);
     - the slot's save was written after the item became what it is: the
       save holds its charge and its timer.  An item newer than the save on
       disk (a crash lost that save) is dropped, never delivered for nothing
       -- the file then says what the save holds.
   This is the file's consistency with the save: it is written as the queue
   changes, and only what a later save holds is believed, which is what
   writing it at the save would give, without missing the quit's save (the
   process ends right after it).

   A QUESTION ON SCREEN WHEN YOU QUIT.  A two-choice Custom Island Event is
   armed, then ASKED: the game shows its popup and the event is spent (the
   save's timer is no longer due) while the player has not yet clicked.  The
   charge is in every later save, so a quit right there kept the points and
   lost the question.  An asked question therefore stays in the queue --
   SQ_CUSTOM with SQ_ASKED, the event in ce_asked_event and the choices in
   the asked store -- until the click answers it (or its village goes).  Put
   back, it is armed again (the same item, the same moment it was bought, so
   the same "only what a save paid for" rule) and the island event is made
   due as the purchase makes it (GAMES[game].arm), so the question comes up
   again soon, not at some later random event.  A purchase armed while a
   question is up takes the item: the question on screen is the older one and
   the new purchase is the one the queue keeps.

   NO EXTRA RANDOM EVENT.  The save's timer may fire on the first frames after
   the load, before the village's first tick.  So the restore is also made
   where the game asks for an armed pick or custom event -- drop_lapsed_pick
   and ce_drop_lapsed, which every selector and delivery hook of the five
   games calls before it decides -- so the saved timer delivers the purchase
   itself, never a random event in its place. */

#define SQ_MAGIC   0x31515356u              /* 'V' 'S' 'Q' '1' */
/* Version 2 (the owner, 2026-11-17: the simple editor's text and labels practically unlimited with Scrolling Popups):
   ce_event's text is CE_TEXT_STORE bytes and ce_choice's labels CE_LABEL_STORE, so the record is larger; every field
   is otherwise where it was.  A version 1 file (written before) is still read -- its event, its question and its
   labels put into this layout (sq_from_v1) -- so an event queued before the upgrade is never lost. */
/* Version 3 (Codex, #836): the Breaking Point's Island Events log entry, who left (story_faith_notice.inc
   faith_notice_log), follows the record -- an armed popup put back after a quit logs its names, never "Changes:
   none".  Version 2's record is this one's beginning, up to `log_len` (SQ_V2_BYTES): a version 2 file is still read,
   with no entry. */
/* Version 4 (the owner, 2026-12-11: "sure go ahead and refund"): what the pick's purchase took (pick_paid) follows
   the record, so a paid pick put back after a quit and then not coming -- or one that can not be put back at all --
   gives back exactly that (story_pick_log.inc pl_give_back).  Version 3's record is this one's beginning, up to
   `pick_paid` (SQ_V3_BYTES): a version 3 file is still read, with no price (nothing given back for it). */
#define SQ_VERSION 4u
#define SQ_VERSION_3 3u
#define SQ_VERSION_2 2u
#define SQ_VERSION_1 1u
#define SQ_PICK   1u
#define SQ_CUSTOM 2u
#define SQ_GONG   4u
#define SQ_SKIP   8u
#define SQ_ASKED  16u                       /* with SQ_CUSTOM: the question is on screen, not just armed */
/* With the custom event's item (its moment, when[1]): a bought or picked island event was waiting when it
   was bought, and comes right after it (story_custom_ui.inc ce_requeue_tick) -- with SQ_CUSTOM armed, it
   is still to go first; without it, or with its question on screen, it has come and the waiting one is
   to be made due now (Codex, #745: a quit in between lost the bought event). */
#define SQ_REQUEUE 32u
/* With the custom event's item: a Barrel of Babies was on its way when it was bought (The Tree of Life,
   New Believers: the same trigger), so the barrel comes first and the custom event is made due right
   after it (story_custom_ui.inc ce_behind_barrel; Codex, #745: a quit in between left the custom event
   for the next natural island event). */
#define SQ_BARREL_FIRST 64u
/* With the pick's item (v1.35.101): the game's own event was bought with Pick Island Event's override ticked
   (story_override.inc), and comes back so.  A file written before has the bit clear (no override); a build before
   reads the bit as nothing, its pick then a plain one -- the record's layout is unchanged.  (A More Island Events
   pick keeps its override in its pick_index: story_more_events.inc SM_QUEUE_OVER_BASE.) */
#define SQ_PICK_OVERRIDE 128u
#define SQ_ITEMS  4

typedef struct {
    unsigned int magic;
    unsigned int version;
    unsigned int game;
    unsigned int slot;
    unsigned int layout[4];                 /* sizeof oc_settings, ce_event, ce_choice, this */
    unsigned int roster[256];
    unsigned int have;                      /* SQ_* */
    unsigned __int64 when[SQ_ITEMS];        /* each item's moment (FILETIME units) */
    /* Pick Island Event */
    int pick_slot;
    int pick_index;                         /* into GAMES[game].events */
    int pick_outcome;                       /* 1: `oc` armed with pick_settings */
    oc_settings pick_settings;
    /* Custom Island Event (its question, when any, follows the record) */
    int ce_is_choice;
    int ce_is_notice;
    ce_event ce;
    /* Pick Gong of Wonder Outcome */
    oc_settings gong;
    /* Choose Time Skip Amount */
    int skip_remaining;
    int skip_done;
    int skip_notice;                        /* years the closing popup is to tell, when no step is left */
    /* Version 3: with an armed Breaking Point (SQ_CUSTOM, ce_is_notice), its log entry (0: none) */
    unsigned int log_len;
    char log[FAITH_LOG_BYTES];
    /* Version 4: with the pick's item, the tech points its purchase took (0: free, or not the player's) */
    int pick_paid;
} sq_file;

/* Version 2's record: this one up to log_len, padded as that struct was (it ended with ints after 8-byte fields). */
#define SQ_V2_BYTES ((unsigned int)((offsetof(sq_file, log_len) + 7u) & ~(size_t)7u))
/* Version 3's record: this one up to pick_paid, padded the same way. */
#define SQ_V3_BYTES ((unsigned int)((offsetof(sq_file, pick_paid) + 7u) & ~(size_t)7u))

/* ---- Version 1 (read only) ----------------------------------------------------------------------------------
   The layout before the simple editor's text grew: ce_event's text was CE_TEXT_BYTES (600) bytes and ce_choice's
   labels CE_BUTTON_BYTES (40); everything after the text is ce_event's own fields, unchanged (`rest`).  A version 1
   file names these sizes in its own header (layout[]), which sq_parse checks before it reads one. */
typedef struct {
    int game;
    char title[CE_TITLE_BYTES];
    char text[CE_TEXT_BYTES];
    unsigned char rest[sizeof(ce_event) - offsetof(ce_event, food_op)];   /* food_op .. revives, as now */
} ce_event_v1;

typedef struct {
    int chance;
    ce_event_v1 effects;
} ce_outcome_v1;

typedef struct {
    int enabled;
    char labels[2][CE_BUTTON_BYTES];
    int outcome_count[2];
    ce_outcome_v1 outcomes[2][CE_MAX_OUTCOMES];
    int featured_record;
    unsigned int featured_identity;
} ce_choice_v1;

typedef struct {
    unsigned int magic;
    unsigned int version;
    unsigned int game;
    unsigned int slot;
    unsigned int layout[4];
    unsigned int roster[256];
    unsigned int have;
    unsigned __int64 when[SQ_ITEMS];
    int pick_slot;
    int pick_index;
    int pick_outcome;
    oc_settings pick_settings;
    int ce_is_choice;
    int ce_is_notice;
    ce_event_v1 ce;
    oc_settings gong;
    int skip_remaining;
    int skip_done;
    int skip_notice;
} sq_file_v1;

/* A version 1 event in this layout: its title, its text (at most CE_TEXT_BYTES - 1 characters) and every other
   field as it was. */
static void sq_event_from_v1(ce_event *out, const ce_event_v1 *in) {
    memset(out, 0, sizeof *out);
    out->game = in->game;
    memcpy(out->title, in->title, sizeof out->title);
    out->title[sizeof out->title - 1] = '\0';
    memcpy(out->text, in->text, sizeof in->text);
    out->text[sizeof in->text - 1] = '\0';
    memcpy(&out->food_op, in->rest, sizeof in->rest);
}

static void sq_choice_from_v1(ce_choice *out, const ce_choice_v1 *in) {
    int b, k;
    memset(out, 0, sizeof *out);
    out->enabled = in->enabled;
    for (b = 0; b < 2; ++b) {
        memcpy(out->labels[b], in->labels[b], sizeof in->labels[b]);
        out->labels[b][sizeof in->labels[b] - 1] = '\0';
        out->outcome_count[b] = in->outcome_count[b];
        for (k = 0; k < CE_MAX_OUTCOMES; ++k) {
            out->outcomes[b][k].chance = in->outcomes[b][k].chance;
            sq_event_from_v1(&out->outcomes[b][k].effects, &in->outcomes[b][k].effects);
        }
    }
    out->featured_record = in->featured_record;
    out->featured_identity = in->featured_identity;
}

static void sq_header(sq_file *f, int game, int slot);

/* A version 1 file's record in this layout (its header made this build's, its game and slot kept). */
static void sq_file_from_v1(sq_file *out, const sq_file_v1 *in) {
    memset(out, 0, sizeof *out);
    sq_header(out, (int)in->game, (int)in->slot);
    memcpy(out->roster, in->roster, sizeof out->roster);
    out->have = in->have;
    memcpy(out->when, in->when, sizeof out->when);
    out->pick_slot = in->pick_slot;
    out->pick_index = in->pick_index;
    out->pick_outcome = in->pick_outcome;
    out->pick_settings = in->pick_settings;
    out->ce_is_choice = in->ce_is_choice;
    out->ce_is_notice = in->ce_is_notice;
    sq_event_from_v1(&out->ce, &in->ce);
    out->gong = in->gong;
    out->skip_remaining = in->skip_remaining;
    out->skip_done = in->skip_done;
    out->skip_notice = in->skip_notice;
}

/* The file's bytes (`size` of them) into f (and its question into `choice`): 1 read (this layout, or version 1's put
   into it -- the header check is the caller's), 2 malformed (not exactly a record of either version, with its
   question when it has one). */
static int sq_parse(const unsigned char *data, unsigned int size, sq_file *f, ce_choice *choice) {
    unsigned int version;
    if (size < 8u) {
        return 2;
    }
    version = ((const unsigned int *)data)[1];
    if (version == SQ_VERSION_1) {
        const sq_file_v1 *old = (const sq_file_v1 *)data;
        int asks;
        if (size < sizeof *old || old->layout[0] != sizeof(oc_settings) || old->layout[1] != sizeof(ce_event_v1)
            || old->layout[2] != sizeof(ce_choice_v1) || old->layout[3] != sizeof(sq_file_v1)) {
            return 2;                       /* not version 1's layout either */
        }
        asks = (old->have & SQ_CUSTOM) && old->ce_is_choice;
        if (size != sizeof *old + (asks ? sizeof(ce_choice_v1) : 0u)) {
            return 2;
        }
        sq_file_from_v1(f, old);
        if (old->magic != SQ_MAGIC) {
            f->magic = 0u;                  /* (refused by the caller's header check) */
        }
        if (asks) {
            sq_choice_from_v1(choice, (const ce_choice_v1 *)(data + sizeof *old));
        }
        return 1;
    }
    if (version == SQ_VERSION_2) {
        /* Version 2: this record's beginning, with no log entry; its header made this build's. */
        const sq_file *old = (const sq_file *)data;
        if (size < SQ_V2_BYTES || old->layout[0] != sizeof(oc_settings) || old->layout[1] != sizeof(ce_event)
            || old->layout[2] != sizeof(ce_choice) || old->layout[3] != SQ_V2_BYTES) {
            return 2;
        }
        memset(f, 0, sizeof *f);
        memcpy(f, data, offsetof(sq_file, log_len));
        if (size == SQ_V2_BYTES + sizeof *choice) {
            memcpy(choice, data + SQ_V2_BYTES, sizeof *choice);
        } else if (size != SQ_V2_BYTES) {
            return 2;
        }
        if ((f->have & SQ_CUSTOM) && f->ce_is_choice && size != SQ_V2_BYTES + sizeof *choice) {
            return 2;
        }
        {
            unsigned int magic = f->magic;
            sq_header(f, (int)f->game, (int)f->slot);
            if (magic != SQ_MAGIC) {
                f->magic = 0u;              /* (refused by the caller's header check) */
            }
        }
        return 1;
    }
    if (version == SQ_VERSION_3) {
        /* Version 3: this record's beginning, with no price kept for the pick; its header made this build's. */
        const sq_file *old = (const sq_file *)data;
        if (size < SQ_V3_BYTES || old->layout[0] != sizeof(oc_settings) || old->layout[1] != sizeof(ce_event)
            || old->layout[2] != sizeof(ce_choice) || old->layout[3] != SQ_V3_BYTES) {
            return 2;
        }
        memset(f, 0, sizeof *f);
        memcpy(f, data, offsetof(sq_file, pick_paid));
        if (size == SQ_V3_BYTES + sizeof *choice) {
            memcpy(choice, data + SQ_V3_BYTES, sizeof *choice);
        } else if (size != SQ_V3_BYTES) {
            return 2;
        }
        if (f->log_len >= sizeof f->log || f->log[f->log_len] != '\0') {
            return 2;
        }
        if ((f->have & SQ_CUSTOM) && f->ce_is_choice && size != SQ_V3_BYTES + sizeof *choice) {
            return 2;
        }
        {
            unsigned int magic = f->magic;
            sq_header(f, (int)f->game, (int)f->slot);
            if (magic != SQ_MAGIC) {
                f->magic = 0u;              /* (refused by the caller's header check) */
            }
        }
        return 1;
    }
    if (size < sizeof *f) {
        return 2;
    }
    memcpy(f, data, sizeof *f);
    if (size == sizeof *f + sizeof *choice) {
        memcpy(choice, data + sizeof *f, sizeof *choice);
    } else if (size != sizeof *f) {
        return 2;
    }
    if (f->log_len >= sizeof f->log || f->log[f->log_len] != '\0') {
        return 2;                           /* its log entry is not one string */
    }
    if ((f->have & SQ_CUSTOM) && f->ce_is_choice && size != sizeof *f + sizeof *choice) {
        return 2;                           /* its question is missing */
    }
    return 1;
}

static int sq_slot;                         /* the village tracked: its slot ... */
static unsigned int sq_generation;          /* ... its reset generation ... */
static unsigned int sq_roster[256];         /* ... and its roster */
static int sq_have_village;
static int sq_blocked;                      /* its file is there and cannot be read: hands off */
static sq_file sq_now_state;                /* the queue as captured, and as last written */
static sq_file sq_written;
static int sq_written_known;
static int sq_foreign;                      /* the file is ANOTHER village's: this array is not where the purchase was bought */
static sq_file sq_inherited;                /* ...and what was already queued in memory when that array came on screen */
static unsigned int sq_inherited_bits;      /* those items while they are still unchanged: never this array's */
static ce_choice sq_choice_buf;            /* a question, read or written with the record */

static const char *const SQ_SAVE_STEMS[6] = {
    "", "Virtual Villagers", "Virtual Villagers - The Lost Children", "Virtual Villagers - The Secret City",
    "Virtual Villagers - The Tree of Life", "Virtual Villagers - New Believers",
};

/* ---- The file (a test build keeps it in memory) ---------------------------- */

#ifdef VVFP_TEST
static unsigned char sq_test_file[sizeof(sq_file) + sizeof(ce_choice)];
static unsigned int sq_test_size;           /* 0 = no file */
static int sq_test_unreadable;
static unsigned __int64 sq_test_save_time;  /* 0 = no save */

static unsigned __int64 sq_clock(void) {
    return (unsigned __int64)STORY_TICK() + 1u;
}

static int sq_save_time(int game, int slot, unsigned __int64 *out) {
    (void)game;
    (void)slot;
    *out = sq_test_save_time;
    return sq_test_save_time != 0u;
}

/* 1 read (header checked by the caller), 0 absent, -1 unreadable. */
static int sq_read(int game, int slot, sq_file *f, ce_choice *choice) {
    (void)game;
    (void)slot;
    if (sq_test_unreadable) {
        return -1;
    }
    if (sq_test_size == 0u) {
        return 0;
    }
    return sq_parse(sq_test_file, sq_test_size, f, choice);
}

static int sq_store(int game, int slot, const sq_file *f, const ce_choice *choice) {
    (void)game;
    (void)slot;
    memcpy(sq_test_file, f, sizeof *f);
    sq_test_size = sizeof *f;
    if (choice != NULL) {
        memcpy(sq_test_file + sizeof *f, choice, sizeof *choice);
        sq_test_size += sizeof *choice;
    }
    return 1;
}

static void sq_remove(int game, int slot) {
    (void)game;
    (void)slot;
    sq_test_size = 0;
}
#else
#include "../shared/paid_purchases.h"

static unsigned __int64 sq_clock(void) {
    FILETIME t;
    GetSystemTimeAsFileTime(&t);
    return ((unsigned __int64)t.dwHighDateTime << 32) | t.dwLowDateTime;
}

static int sq_save_time(int game, int slot, unsigned __int64 *out) {
    FILETIME t;
    if (game < 1 || game > 5 || !vv_paid_stem_time(SQ_SAVE_STEMS[game], slot, &t)) {
        return 0;
    }
    *out = ((unsigned __int64)t.dwHighDateTime << 32) | t.dwLowDateTime;
    return 1;
}

/* 1 read, 0 absent, 2 malformed, -1 present but unreadable. */
static int sq_read(int game, int slot, sq_file *f, ce_choice *choice) {
    char path[MAX_PATH];
    HANDLE h;
    DWORD size, got = 0;
    BOOL ok;
    unsigned char *data;
    int result;
    if (!vv_paid_named_path(game, slot, "Story Purchases", path, 0)) {
        return -1;
    }
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        DWORD err = GetLastError();
        return (err == ERROR_FILE_NOT_FOUND || err == ERROR_PATH_NOT_FOUND) ? 0 : -1;
    }
    /* Read whole (either version: sq_parse), never more than the larger version's record with its question. */
    size = GetFileSize(h, NULL);
    if (size == INVALID_FILE_SIZE || size == 0u || size > sizeof(sq_file) + sizeof(ce_choice)) {
        CloseHandle(h);
        return size == INVALID_FILE_SIZE ? -1 : 2;
    }
    data = (unsigned char *)HeapAlloc(GetProcessHeap(), 0, size);
    if (data == NULL) {
        CloseHandle(h);
        return -1;                          /* not now: never written over */
    }
    ok = ReadFile(h, data, size, &got, NULL);
    CloseHandle(h);
    if (!ok || got != size) {
        HeapFree(GetProcessHeap(), 0, data);
        return got == 0u ? -1 : 2;
    }
    result = sq_parse(data, size, f, choice);
    HeapFree(GetProcessHeap(), 0, data);
    return result;
}

static int sq_store(int game, int slot, const sq_file *f, const ce_choice *choice) {
    char path[MAX_PATH];
    const void *parts[2];
    DWORD sizes[2];
    if (!vv_paid_named_path(game, slot, "Story Purchases", path, 1)) {
        return 0;
    }
    parts[0] = f;
    sizes[0] = sizeof *f;
    parts[1] = choice;
    sizes[1] = sizeof *choice;
    return vv_paid_write_parts(path, parts, sizes, choice != NULL ? 2 : 1);
}

static void sq_remove(int game, int slot) {
    char path[MAX_PATH];
    if (vv_paid_named_path(game, slot, "Story Purchases", path, 0)) {
        DeleteFileA(path);
    }
}
#endif

/* ---- The village ------------------------------------------------------------- */

/* The roster of the village on screen; how many villagers it has. */
static int sq_roster_now(int game, unsigned int *out) {
    int i, n = 0, count = story_record_count(game);
    memset(out, 0, 256 * sizeof *out);
    for (i = 0; i < count && i < 256; ++i) {
        const unsigned char *record = story_record(game, i);
        if (record != NULL && story_record_present(game, record)) {
            out[i] = story_title_identity(game, record);
            if (out[i] == 0u) {
                out[i] = 1u;
            }
            ++n;
        }
    }
    return n;
}

/* A strict majority of the villagers in `was` are in `now`. */
static int sq_same_village(const unsigned int *was, const unsigned int *now) {
    int i, k, had = 0, kept = 0;
    for (i = 0; i < 256; ++i) {
        if (was[i] == 0u) {
            continue;
        }
        ++had;
        for (k = 0; k < 256; ++k) {
            if (now[k] == was[i]) {
                ++kept;
                break;
            }
        }
    }
    return had > 0 && kept * 2 > had;
}

/* ---- The queue ------------------------------------------------------------- */

static void sq_header(sq_file *f, int game, int slot) {
    f->magic = SQ_MAGIC;
    f->version = SQ_VERSION;
    f->game = (unsigned int)game;
    f->slot = (unsigned int)slot;
    f->layout[0] = sizeof(oc_settings);
    f->layout[1] = sizeof(ce_event);
    f->layout[2] = sizeof(ce_choice);
    f->layout[3] = sizeof(sq_file);
}

/* What is queued for the village on screen (slot, generation), into f
   (items only; the roster and the moments are the caller's). */
static void sq_capture(int game, sq_file *f) {
    int slot = story_current_slot(game);
    memset(&f->have, 0, sizeof *f - offsetof(sq_file, have));
    if (pick_slot >= 0 && pick_game == game && story_village_is(game, &pick_village) && pick_event != NULL
        && pick_event >= GAMES[game].events && pick_event < GAMES[game].events + GAMES[game].event_count) {
        f->have |= SQ_PICK;
        f->pick_slot = pick_slot;
        f->pick_index = (int)(pick_event - GAMES[game].events);
        if (pick_override_event != NULL && pick_override_event == pick_event) {
            f->have |= SQ_PICK_OVERRIDE;
        }
        if (oc.state == OC_ARMED && oc.game == game) {
            f->pick_outcome = 1;
            f->pick_settings = oc.set;
        }
        f->pick_paid = pick_natural ? 0 : pick_paid;
    } else if (sm_armed(game) >= 0 && story_village_is(game, &pick_village)) {
        f->have |= SQ_PICK;                 /* a More Island Events event (story_more_events.inc) */
        f->pick_slot = pick_slot;
        f->pick_index = sm_queue_index(game);
        f->pick_paid = pick_natural ? 0 : pick_paid;
    }
    /* A branching event's page or question is never written here: its own file keeps the whole run
       (story_graph.inc), so this file's layout is unchanged. */
    if (ce_armed && ce_armed_event.game == game && story_village_is(game, &ce_armed_village)
        && !cg_owns_armed(game)) {
        f->have |= SQ_CUSTOM;
        f->ce = ce_armed_event;
        f->ce_is_choice = ce_armed_is_choice;
        f->ce_is_notice = ce_armed_is_notice;
        if (ce_armed_is_notice && faith_notice_log_armed && game == FAITH_NOTICE_GAME
            && lstrcmpA(ce_armed_event.title, faith_notice_event.title) == 0) {
            /* the armed Breaking Point's log entry, who left (story_faith_notice.inc) */
            f->log_len = (unsigned int)lstrlenA(faith_notice_log);
            if (f->log_len >= sizeof f->log) {
                f->log_len = sizeof f->log - 1u;
            }
            memcpy(f->log, faith_notice_log, f->log_len);
            f->log[f->log_len] = '\0';
        }
    } else if (ce_asked && ce_asked_game == game && ce_asked_event.game == game
               && story_village_is(game, &ce_asked_village) && !cg_owns_asked(game)) {
        f->have |= SQ_CUSTOM | SQ_ASKED;    /* the question waiting for a click */
        f->ce = ce_asked_event;
        f->ce_is_choice = 1;
        f->ce_is_notice = 0;
    }
    if ((ce_requeue_game == game && (f->have & SQ_CUSTOM) && !(f->have & SQ_ASKED))
        || (ce_requeue_due == game && story_village_is(game, &ce_requeue_village))) {
        f->have |= SQ_REQUEUE;              /* the island event it went ahead of, still to come */
    }
    if (ce_behind_barrel == game && (f->have & SQ_CUSTOM) && !(f->have & SQ_ASKED)) {
        f->have |= SQ_BARREL_FIRST;         /* a barrel goes first; this event right after it */
    }
    if (game == 2 && oc_gong.state == OC_ARMED && oc_gong.game == 2 && oc_gong.save_slot == slot) {
        f->have |= SQ_GONG;
        f->gong = oc_gong.set;
    }
    if (time_skip.game == game && story_village_is(game, &time_skip.village)
        && (time_skip.active || time_skip.finishing || time_skip.notice > 0)) {
        f->have |= SQ_SKIP;
        f->skip_remaining = time_skip.active ? time_skip.remaining : 0;
        f->skip_done = time_skip.done;
        f->skip_notice = time_skip.active ? 0 : (time_skip.finishing ? time_skip.done : time_skip.notice);
    }
}

/* Whether item `bit`'s own fields differ between a and b. */
static int sq_item_differs(const sq_file *a, const sq_file *b, unsigned int bit) {
    /* SQ_BARREL_FIRST is written with its custom event and never moves its moment: left in the file once the
       barrel has come, it only makes an event already due due again (ce_requeue_tick checks). */
    if (bit == SQ_CUSTOM && (a->have & SQ_REQUEUE) != (b->have & SQ_REQUEUE)) {
        return 1;
    }
    if ((a->have & bit) != (b->have & bit)) {
        return 1;
    }
    if (!(a->have & bit)) {
        return 0;
    }
    switch (bit) {
    case SQ_PICK:
        return a->pick_slot != b->pick_slot || a->pick_index != b->pick_index
            || (a->have & SQ_PICK_OVERRIDE) != (b->have & SQ_PICK_OVERRIDE)
            || a->pick_outcome != b->pick_outcome || a->pick_paid != b->pick_paid
            || memcmp(&a->pick_settings, &b->pick_settings, sizeof a->pick_settings) != 0;
    case SQ_CUSTOM:
        return (a->have & SQ_ASKED) != (b->have & SQ_ASKED)
            || a->ce_is_choice != b->ce_is_choice || a->ce_is_notice != b->ce_is_notice
            || memcmp(&a->ce, &b->ce, sizeof a->ce) != 0
            || a->log_len != b->log_len || memcmp(a->log, b->log, a->log_len) != 0;
    case SQ_GONG:
        return memcmp(&a->gong, &b->gong, sizeof a->gong) != 0;
    default:
        return a->skip_remaining != b->skip_remaining || a->skip_done != b->skip_done
            || a->skip_notice != b->skip_notice;
    }
}

static int sq_bit_index(unsigned int bit) {
    return bit == SQ_PICK ? 0 : bit == SQ_CUSTOM ? 1 : bit == SQ_GONG ? 2 : 3;
}

/* The question queued with a custom event, for the file. */
static const ce_choice *sq_choice_now(const sq_file *f) {
    if (!(f->have & SQ_CUSTOM) || !f->ce_is_choice) {
        return NULL;
    }
    return &ce_choice_store[(f->have & SQ_ASKED) ? ce_asked_store : ce_armed_store];
}

/* Whether a and b hold the same custom event and differ only in whether its
   question is on screen: the purchase is the same moment, only asked now. */
static int sq_custom_only_asked_differs(const sq_file *a, const sq_file *b) {
    return (a->have & SQ_CUSTOM) && (b->have & SQ_CUSTOM) && (a->have & SQ_ASKED) != (b->have & SQ_ASKED)
        && a->ce_is_choice == b->ce_is_choice && a->ce_is_notice == b->ce_is_notice
        && memcmp(&a->ce, &b->ce, sizeof a->ce) == 0;
}

/* Put back what the file holds and the save paid for.  Returns the items
   restored. */
static unsigned int sq_restore(int game, int slot, sq_file *f, const ce_choice *choice, int lazy) {
    unsigned __int64 saved = 0;
    unsigned int restored = 0;
    int have_save = sq_save_time(game, slot, &saved);
    unsigned int bit;
    for (bit = SQ_PICK; bit <= SQ_SKIP; bit <<= 1) {
        if ((f->have & bit) && (!have_save || f->when[sq_bit_index(bit)] > saved)) {
            f->have &= ~bit;                /* newer than the save: never paid for there */
        }
    }
    if (!(f->have & SQ_CUSTOM)) {
        f->have &= ~SQ_ASKED;
    }
    if ((f->have & SQ_REQUEUE) && (!have_save || f->when[sq_bit_index(SQ_CUSTOM)] > saved)) {
        f->have &= ~SQ_REQUEUE;             /* newer than the save: the save still holds the bought event's own timer */
    }
    if (!(f->have & SQ_CUSTOM)) {
        f->have &= ~SQ_BARREL_FIRST;        /* only ever with its custom event */
    }
    /* A pick and a custom event can both be queued: the custom event goes first and the pick
       follows it (story_custom_ui.inc ce_purchase_locked), so each comes back on its own. */
    if ((f->have & SQ_PICK) && pick_slot < 0
        && f->pick_index >= 0 && f->pick_index < GAMES[game].event_count
        && GAMES[game].events[f->pick_index].slot == f->pick_slot) {
        pick_slot = f->pick_slot;
        pick_game = game;
        pick_event = &GAMES[game].events[f->pick_index];
        pick_tick = STORY_TICK();           /* its ten minutes start again */
        pick_village = story_village_now(game);
        pick_override_event = (f->have & SQ_PICK_OVERRIDE) ? pick_event : NULL;   /* bought with the override */
        if (f->pick_outcome) {
            oc_arm(game, pick_slot, &f->pick_settings);
        }
        restored |= SQ_PICK;
    } else if ((f->have & SQ_PICK) && pick_slot < 0 && f->pick_index <= SM_QUEUE_BASE
               && sm_queue_restore(game, f->pick_index, f->pick_slot)) {
        restored |= SQ_PICK;                /* a More Island Events event (story_more_events.inc) */
    }
    if (restored & SQ_PICK) {
        pick_paid = f->pick_paid > 0 ? f->pick_paid : 0;   /* given back if it still never comes */
    } else if ((f->have & SQ_PICK) && pick_slot < 0 && f->pick_paid > 0) {
        /* The save paid for it, and it can not be put back (its event is gone from this build, or More Island
           Events is off): what it took is given back now, once (story_pick_log.inc). */
        pick_paid = f->pick_paid;
        (void)pl_not_restored(game);
    }
    if ((f->have & SQ_CUSTOM) && !ce_armed && f->ce.game == game
        && (!f->ce_is_choice || choice != NULL)) {
        ce_armed_event = f->ce;
        ce_armed_is_choice = f->ce_is_choice;
        ce_armed_is_notice = f->ce_is_notice;
        if (f->ce_is_notice && f->log_len > 0u && f->log_len < sizeof f->log && game == FAITH_NOTICE_GAME) {
            /* The Breaking Point put back: its log entry, who left, waits for its showing again. */
            memcpy(faith_notice_log, f->log, (size_t)f->log_len + 1u);
            lstrcpynA(faith_notice_event.title, f->ce.title, sizeof faith_notice_event.title);
            faith_notice_log_armed = 1;
        }
        if (f->ce_is_choice) {
            ce_armed_store = ce_asked ? 1 - ce_asked_store : 0;
            ce_choice_store[ce_armed_store] = *choice;
        }
        ce_armed_village = story_village_now(game);
        ce_armed = 1;
        ce_wait_arm = 0;                /* held again by ce_opening_tick if the village is that new */
        restored |= SQ_CUSTOM;
        if ((pick_slot >= 0 && pick_game == game) || ((f->have & SQ_REQUEUE) && !(f->have & SQ_ASKED))) {
            ce_requeue_game = game;     /* the pick or bought event it went ahead of comes after it */
            ce_requeue_village = ce_armed_village;
        }
        if ((f->have & SQ_BARREL_FIRST) && !(f->have & SQ_ASKED)) {
            ce_behind_barrel = game;    /* the barrel it let go first: made due once that has come */
        }
        if ((f->have & SQ_ASKED) && !lazy) {
            /* The question was on screen at the quit, so the save's timer is
               spent: make the island event due as the purchase did, once. */
#ifndef VVFP_TEST
            if (!GAMES[game].island_pending()) {
                (void)GAMES[game].arm();
            }
#endif
            restored |= SQ_ASKED;
        }
    }
    /* The custom event has come (or its question is on screen): the island event it went ahead of is
       made due on the next frame (ce_requeue_tick), as if no quit had come between. */
    if ((f->have & SQ_REQUEUE) && (!(f->have & SQ_CUSTOM) || (f->have & SQ_ASKED)) && ce_requeue_due == 0) {
        ce_requeue_due = game;
        ce_requeue_village = story_village_now(game);
        restored |= SQ_REQUEUE;
    }
    if ((f->have & SQ_GONG) && game == 2 && oc_gong.state == OC_IDLE) {
        oc_arm_set(&oc_gong, 2, OC_GONG_SLOT, &f->gong);
        oc_gong.save_slot = slot;
        restored |= oc_gong.state == OC_ARMED ? SQ_GONG : 0u;
    }
    if ((f->have & SQ_SKIP) && !(time_skip.game == game && story_village_is(game, &time_skip.village)
                                  && (time_skip.active || time_skip.finishing || time_skip.notice > 0))) {
        time_skip.game = game;
        time_skip.village = story_village_now(game);
        time_skip.remaining = f->skip_remaining > 0 ? f->skip_remaining : 0;
        time_skip.done = f->skip_done;
        time_skip.waiting = 0;
        time_skip.finishing = 0;
        time_skip.active = time_skip.remaining > 0;
        time_skip.notice = time_skip.active ? 0 : f->skip_notice;
        restored |= SQ_SKIP;
    }
    return restored;
}

/* A village is on screen: the first time this village is seen, put back
   what its file holds; afterwards keep the file what the queue is. */
static DWORD sq_roster_written;              /* when the roster in the file was last refreshed */
#ifdef VVFP_TEST
static unsigned int sq_test_restored;        /* the items the last restore put back */
#endif

static void sq_sync(int game, int lazy) {
    static unsigned int roster[256];
    static sq_file file;
    unsigned __int64 now;
    unsigned int bit;
    int slot, read, changed = 0;
    if (game < 1 || game > 5 || !story_installed(game)) {
        return;
    }
    slot = story_current_slot(game);
    if (slot < 1 || slot > 5 || sq_roster_now(game, roster) == 0) {
        return;
    }
    if (!sq_have_village || slot != sq_slot || sq_generation != story_village_generation
        || (memcmp(sq_roster, roster, sizeof roster) != 0 && !sq_same_village(sq_roster, roster))) {
        /* Another village on screen: its own file, if any, is its own. */
        sq_have_village = 1;
        sq_slot = slot;
        sq_generation = story_village_generation;
        memcpy(sq_roster, roster, sizeof roster);
        sq_blocked = 0;
        sq_foreign = 0;
        sq_inherited_bits = 0u;
        memset(&sq_written, 0, sizeof sq_written);
        sq_written_known = 1;
        read = sq_read(game, slot, &file, &sq_choice_buf);
        if (read < 0) {
            sq_blocked = 1;                 /* there and unreadable: never written over */
        } else if (read == 1 && file.magic == SQ_MAGIC && file.version == SQ_VERSION
                   && file.game == (unsigned int)game && file.slot == (unsigned int)slot
                   && file.layout[0] == sizeof(oc_settings) && file.layout[1] == sizeof(ce_event)
                   && file.layout[2] == sizeof(ce_choice) && file.layout[3] == sizeof(sq_file)) {
            /* Not this village (or a frame of the last one while the slot is
               switched): nothing is put back, and the file stays until this
               village queues something of its own. */
            if (sq_same_village(file.roster, roster)) {
                unsigned int had = file.have;
                unsigned int restored = sq_restore(game, slot, &file,
                                                   (file.have & SQ_CUSTOM) && file.ce_is_choice ? &sq_choice_buf : NULL,
                                                   lazy);
#ifdef VVFP_TEST
                sq_test_restored = restored;
#endif
                (void)restored;
                /* The file as it was: what was not put back (newer than the save,
                   or already queued anew) differs from memory, and the file is
                   rewritten below without it. */
                sq_written = file;
                sq_written.have = had;
            } else {
                /* ANOTHER VILLAGE'S PURCHASE IS NEVER REPLACED (the same rule as
                   the Barrel of Babies' file, native/shared/paid_purchases.h): a
                   purchase still queued in memory when the records show another
                   array with the slot unchanged -- the title screen's seeded
                   founders after a quit to the menu -- is not that array's, and
                   the file of the village it was bought in stays as it is until
                   this array queues something of its own. */
                sq_foreign = 1;
                sq_capture(game, &sq_inherited);
                sq_inherited_bits = sq_inherited.have & (SQ_PICK | SQ_CUSTOM | SQ_GONG | SQ_SKIP);
            }
        } else if (read != 0) {
            sq_remove(game, slot);          /* malformed or another layout: nothing it says can be used */
        }
        cg_village_seen(game, slot, roster);   /* a branching event's run, put back (story_graph.inc) */
    }
    if (!lazy) {
        cg_flush_file(game, slot, roster);
    }
    if (lazy || sq_blocked) {
        return;
    }
    memcpy(sq_roster, roster, sizeof roster);
    sq_capture(game, &sq_now_state);
    /* Only an item this array queued itself is its own: what was in memory
       when it came on screen is the other village's, and is never written --
       not while the file is still the other village's, and not once this array
       queues something of its own and the file becomes its (review of #585:
       the file then took both villages' items, and the first village's paid
       purchase could be restored or delivered in the second).  An item stops
       being inherited once it changes or goes. */
    for (bit = SQ_PICK; bit <= SQ_SKIP; bit <<= 1) {
        if (!(sq_inherited_bits & bit)) {
            continue;
        }
        if ((sq_now_state.have & bit)
            && (!sq_item_differs(&sq_now_state, &sq_inherited, bit)
                || (bit == SQ_CUSTOM && sq_custom_only_asked_differs(&sq_now_state, &sq_inherited)))) {
            sq_now_state.have &= ~bit;      /* still the other village's purchase */
            if (bit == SQ_CUSTOM) {
                sq_now_state.have &= ~SQ_ASKED;
            }
        } else {
            sq_inherited_bits &= ~bit;
        }
    }
    if (sq_foreign) {
        if (sq_now_state.have == 0u) {
            return;                         /* nothing of its own: the file stays the other village's */
        }
        sq_foreign = 0;                     /* it queued something: the file is its own now */
    }
    now = sq_clock();
    for (bit = SQ_PICK; bit <= SQ_SKIP; bit <<= 1) {
        int k = sq_bit_index(bit);
        if (sq_item_differs(&sq_now_state, &sq_written, bit)) {
            /* The question coming on screen (or being put back) is still the
               purchase of its moment: only a save after THAT paid for it. */
            sq_now_state.when[k] = bit == SQ_CUSTOM && sq_custom_only_asked_differs(&sq_now_state, &sq_written)
                ? sq_written.when[k] : now;
            changed = 1;
        } else {
            sq_now_state.when[k] = sq_written.when[k];
        }
    }
    if (!changed) {
        /* A long wait while the village changes: the file keeps knowing it. */
        if (sq_now_state.have != 0u && memcmp(sq_written.roster, roster, sizeof roster) != 0
            && STORY_TICK() - sq_roster_written >= 30000u) {
            memcpy(sq_written.roster, roster, sizeof roster);
            if (sq_store(game, slot, &sq_written, sq_choice_now(&sq_written))) {
                sq_roster_written = STORY_TICK();
            }
        }
        return;
    }
    if (sq_now_state.have == 0u) {
        sq_remove(game, slot);              /* delivered, refused, lapsed or cut short */
        sq_written = sq_now_state;
        return;
    }
    sq_header(&sq_now_state, game, slot);
    memcpy(sq_now_state.roster, roster, sizeof roster);
    if (sq_store(game, slot, &sq_now_state, sq_choice_now(&sq_now_state))) {
        sq_written = sq_now_state;
        sq_roster_written = STORY_TICK();
    }
}
/* Where the game asks for an armed pick or custom event (drop_lapsed_pick,
   ce_drop_lapsed): put back a queued purchase first, so the saved timer
   delivers it rather than a random event. */
static int sq_lazy_running;
static void sq_lazy(void) {
    if (sq_game != 0 && !sq_lazy_running) {
        sq_lazy_running = 1;
        sq_sync(sq_game, 1);
        sq_lazy_running = 0;
    }
}

/* Every tick of the companion (VvfpStoryInstall). */
static void sq_tick(int game) {
    sq_game = game;
    if (!sq_lazy_running) {
        sq_lazy_running = 1;
        sq_sync(game, 0);
        sq_lazy_running = 0;
    }
}

/* Start Over or a deleted tribe in `slot`: the queue belonged to the village
   that is gone. */
static void sq_village_reset(int game, int slot) {
    if (game >= 1 && game <= 5 && slot >= 1 && slot <= 5) {
        sq_remove(game, slot);
    }
    cg_village_reset(game, slot);           /* and a branching event's run (story_graph.inc) */
    sq_have_village = 0;
    sq_written_known = 0;
}

#ifdef VVFP_TEST
/* The file as the test build holds it: copies up to `size` bytes into `out`
   and returns its size (0 = none). */
__declspec(dllexport) int __stdcall VvfpStoryProbeQueueFile(void *out, int size) {
    if (out != NULL && size > 0) {
        memcpy(out, sq_test_file, (unsigned int)size < sq_test_size ? (unsigned int)size : sq_test_size);
    }
    return (int)sq_test_size;
}

/* The question of the asked custom event the queue holds (1 when one is on
   screen for `game`, 0 otherwise); a restore's made-due call is not made in
   a test build (SQ_ASKED comes back in the restored bits instead). */
__declspec(dllexport) int __stdcall VvfpStoryProbeQueueAsked(int game) {
    return ce_asked && ce_asked_game == game;
}

/* A file from an earlier session (size 0 = none), the slot's save time (0 =
   no save) and whether the file cannot be read; and every queued item of this
   session forgotten -- what a new process starts with. */
__declspec(dllexport) void __stdcall VvfpStoryProbeQueueSession(const void *file, int size,
                                                                 unsigned int save_time, int unreadable) {
    sq_test_size = 0;
    if (file != NULL && size > 0 && (unsigned int)size <= sizeof sq_test_file) {
        memcpy(sq_test_file, file, (unsigned int)size);
        sq_test_size = (unsigned int)size;
    }
    sq_test_save_time = save_time;
    sq_test_unreadable = unreadable;
    pick_slot = -1;
    ce_armed = 0;
    ce_armed_is_choice = 0;
    ce_armed_is_notice = 0;
    ce_asked = 0;                   /* a new process: no question on screen */
    oc_arm_clear(&oc);
    oc_arm_clear(&oc_gong);
    memset(&time_skip, 0, sizeof time_skip);
    sq_test_restored = 0;
    sq_have_village = 0;
    sq_written_known = 0;
    sq_blocked = 0;
}

/* The save of the slot happens now (its time = the test clock). */
__declspec(dllexport) void __stdcall VvfpStoryProbeQueueSaved(void) {
    sq_test_save_time = sq_clock() + 1u;
}

/* What is queued in memory: out[0] pick slot (-1 none), out[1] custom armed,
   out[2] custom is a question, out[3] gong armed, out[4] skip remaining,
   out[5] skip done, out[6] skip active, out[7] skip notice, out[8] the pick's
   outcome armed. */
__declspec(dllexport) void __stdcall VvfpStoryProbeQueueState(int *out) {
    out[0] = pick_slot;
    out[1] = ce_armed;
    out[2] = ce_armed_is_choice;
    out[3] = oc_gong.state == OC_ARMED;
    out[4] = time_skip.remaining;
    out[5] = time_skip.done;
    out[6] = time_skip.active;
    out[7] = time_skip.notice;
    out[8] = oc.state == OC_ARMED;
}

/* The restore made where the game asks for an armed event (sq_lazy), for the
   game VvfpStoryInstall last ran. */
__declspec(dllexport) int __stdcall VvfpStoryProbeQueueLazy(int game) {
    (void)game;                     /* the game is the one VvfpStoryInstall named */
    return drop_lapsed_pick();
}

/* The items the last restore put back (SQ_* bits). */
__declspec(dllexport) unsigned int __stdcall VvfpStoryProbeQueueRestored(void) {
    return sq_test_restored;
}

/* The layout the file is written in: out[0] sizeof(sq_file), out[1]
   offsetof have, out[2] offsetof when, out[3] offsetof pick_slot, out[4]
   offsetof ce, out[5] offsetof skip_remaining, out[6] sizeof ce_choice, out[7] offsetof pick_paid. */
__declspec(dllexport) void __stdcall VvfpStoryProbeQueueLayout(int *out) {
    out[7] = (int)offsetof(sq_file, pick_paid);
    out[0] = (int)sizeof(sq_file);
    out[1] = (int)offsetof(sq_file, have);
    out[2] = (int)offsetof(sq_file, when);
    out[3] = (int)offsetof(sq_file, pick_slot);
    out[4] = (int)offsetof(sq_file, ce);
    out[5] = (int)offsetof(sq_file, skip_remaining);
    out[6] = (int)sizeof(ce_choice);
}
#endif
