/* Custom Island Event: the engine.  Included by vvfp_story_upgrades.c before
   the per-game adapters (story_c1.inc .. story_c5.inc).

   QUEUE.  The player builds an event in plain dialogs (story_custom_ui.inc).
   Buying it (0 tech points) makes the island event due exactly as the
   Origins Island Event purchase does -- the same fields, so the same pending
   lock as Pick Island Event: one island event, pick or custom event at a
   time -- and remembers the event.

   DELIVERY.  When the game's own scheduler fires the island event, each
   game's delivery hook (its adapter) runs this engine at the point where the
   game builds the event it is about to show: the changes are applied and the
   game's own island-event popup is filled with the custom title and
   description (and the food / tech lines the game's own events print), and
   the game shows it, reschedules the next event and counts it as stock.
   Never one of a new village's two opening island events: those are the
   game's own, and the custom event comes after them (ce_held).

   APPLYING.  Every change goes through the adapter, which writes only what
   that game's own code was traced to write for the same effect (see each
   story_c*.inc).  A villager is changed only if its record still holds the
   same villager (living; same name, sex, appearance, likes and dislikes) as
   when the event was queued; new
   villagers and babies are made only while the game's own room predicate
   says the village has room, one at a time, so the population cap of the
   installed mode is never passed. */

/* A food source or store the event can set to an amount (CAP_VALUES):
   its name, the range the game itself keeps it in, and what to know. */
typedef struct {
    const char *name;
    int min;
    int max;
    const char *note;
} ce_value_def;

/* A puzzle the event can mark solved / unsolved (CAP_PUZZLES): which way is
   offered (the other is refused, with the reason in `note`). */
typedef struct {
    const char *name;
    int can_solve;
    int can_unsolve;
    const char *note;
} ce_puzzle_def;

/* One field of a record as a new villager has it (ce_room_left): `size`
   1 or 4 bytes, `value` for a villager, `heathen_value` for a New Believers
   Heathen. */
typedef struct {
    unsigned int offset;
    int size;
    int value;
    int heathen_value;
} ce_probe_field;
#define CE_PROBE_FIELDS 6

typedef struct {
    unsigned int caps;
    const char *game_name;
    int adult_age;                 /* the game's own adult boundary, age units */
    /* The oldest a villager lives, age units: the old-age death 160 x
       Medicine + 940 units with Medicine at its ceiling 3 is certain 10 years
       past it (1620), so 80 years.  A new villager is 0 up to this. */
    int max_spawn_age;
    int record_count;
    int name_bytes;                /* the record's name field, NUL included */
    int name_room;                 /* the longest name the game holds, characters (VV1 27, VV2-VV5 23) */
    unsigned int off_name;
    unsigned int off_sex;
    unsigned int off_age;
    unsigned int off_head;
    unsigned int off_body;
    unsigned int off_likes;
    unsigned int off_dislikes;
    unsigned int off_skills;
    int sex_male;
    int sex_female;
    int pref_slots;                /* the likes / dislikes array length */
    int pref_count;                /* valid preference indices 0..pref_count-1 */
    const char *pref_list;         /* the game's own list, comma separated */
    int head_count;                /* valid heads 0..head_count-1 */
    int body_count;
    int skill_count;
    int skills_float;
    const char *const *skill_names;
    /* This villager's own parents (VV2-VV5), 0 = not on the record. */
    unsigned int off_father_name;
    unsigned int off_mother_name;
    unsigned int off_father_head;
    unsigned int off_father_body;
    unsigned int off_mother_head;
    unsigned int off_mother_body;
    const char *const *statuses;   /* CAP_STATUS: the faction / status choices */
    int status_count;
    const ce_action *behaviours;   /* CAP_BEHAVIOUR */
    int behaviour_count;
    const char *const *villages;   /* CAP_VILLAGE */
    int village_count;
    const char *omitted;           /* what this game does not offer, and why */
    /* The popup panel (the game's own island-event text box). */
    int text_width;                /* characters per line */
    int text_lines;                /* lines, title included */
    int title_width;               /* the title's characters (one line) */
    int title_separate;            /* 1 = the title is its own string (VV3-VV5) */
    const char *refill_note;       /* what "Refill the food sources" refills here */
    /* The game's own wording of a food / tech outcome line (%d = amount). */
    const char *food_gain;
    const char *food_loss;
    const char *tech_gain;
    const char *tech_loss;

    unsigned char *(*record)(int index);
    int (*listed)(const unsigned char *record);
    const char *(*arm_refusal)(void);         /* why an event cannot be queued now, or NULL */
    int (*room)(void);                         /* the game's own "room for one more" */
    int (*spawn)(const ce_spawn *spawn);       /* the new record index, or -1 */
    int (*kill)(int index);
    int (*vanish)(int index);
    int (*sicken)(int index);
    int (*conceive)(int index, int litter, int father, ce_result *result);
    int (*set_status)(int index, int status);
    int (*behave)(int index, int behaviour);
    int (*village)(int which);
    int (*food)(void);                          /* the food store, for the result */
    int (*tech)(void);
    void (*change_food)(int op, int amount);
    void (*change_tech)(int op, int amount);
    int (*refill)(void);
    int (*parents_supported)(void);            /* CAP_PARENTS needs the game's / companion's store */
    int (*set_parents)(int index, const ce_change *change);
    /* CAP_VALUES: whether the store is there yet (0 = not, e.g. a farm not
       built), with its current amount in *now -- which may be below 0, as
       the game's own counts can be -- and the write (0 = refused). */
    const ce_value_def *values;
    int value_count;
    int (*value_get)(int which, int *now);
    int (*value_set)(int which, int amount);
    /* CAP_PUZZLES. */
    const ce_puzzle_def *puzzles;
    int puzzle_count;
    int (*puzzle_solved)(int which);
    int (*puzzle_set)(int which, int solved);   /* 0 = refused right now */
    /* CAP_CANCEL / CAP_RELITTER / CAP_UNBORN. */
    int (*cancel)(int index);
    int (*relitter)(int index, int litter, ce_result *result);
    int (*unborn)(int index, const ce_change *change);
    /* CAP_REVIVE: a record the game shows as a skeleton that may come back,
       and the revival (0 = refused). */
    int (*skeleton)(const unsigned char *record);
    int (*revive)(int index, int health, int cure);   /* 1 done, -1 no room (the game's
                                                         own predicate), 0 refused */
    int faction_count;             /* CAP_SPAWN_FACTION: statuses[0..n-1] are factions */
    unsigned int off_pregnant;     /* non-zero while expecting (every game's own test) */
    /* Two-choice events (CAP_CHOICE), set by the game's delivery hook.  A
       field left 0 takes the conservative default named. */
    int question_width;            /* the question popup's characters a line (0 = text_width) */
    int question_lines;            /* its lines, title included as text_lines (0 = text_lines) */
    int result_width;              /* the result popup's characters a line (0 = the question's) */
    int result_lines;              /* its lines (0 = the question's) */
    int result_has_title;          /* 1 = the result text starts with the title and four line
                                      breaks, as the plain popup of a one-string game does */
    int label_width;               /* a button label's characters (0 = CE_LABEL_DEFAULT_WIDTH) */
    int (*rand_below)(int n);      /* the game's own random routine, 0..n-1 (NULL = the
                                      companion's own generator) */
    int (*featurable)(const unsigned char *record);   /* a listed villager the question's
                                      picture may show (NULL = any) */
    /* What the game itself makes of a listed villager, read live: returns
       its STORY_KIND_* and sets *words to the list's label for it (NULL =
       none).  NULL = the game keeps no such role. */
    int (*role)(const unsigned char *record, const char **words);
    /* ce_room_left: the fields that make a free record one more living
       villager (new, not expecting) to the game's own room predicate and
       record count; probe[0] is the byte that marks a record taken. */
    const ce_probe_field *probe;
    int probe_count;
    void (*set_faith)(int index, int faith);   /* CAP_FAITH */
    const char *status_note;       /* a warning beside the status choices, or NULL */
    int status_risky_from;         /* the first status the note is asked for (0 = every one) */
    /* A living villager's health set to 1..CE_HEALTH_MAX: the same write each
       game's revive makes (its own health field or setter), without the
       revive's clock and stop.  Health 0 is the adapter's kill. */
    void (*set_health)(int index, int health);
    /* cie-v6-binary.md 23: a nursing parent's babies born now by the game's own delivery (ce_birth_now): the
       babies made, 0 when the parent was not nursing, -1 when the game did not deliver (nothing changed); *early
       = 1 when the nursing was cut short.  NULL = not offered. */
    int (*deliver)(int index, int *early);
    /* The work rush (cie-v6-binary.md 42): behaviour `behaviour` done at the place behaviour `job` walks to first
       (the job's own first walk step, its site), with no step of the job kept.  NULL = not offered. */
    int (*behave_at)(int index, int job, int behaviour);
} ce_adapter;

static const ce_adapter C5_ADAPTER;   /* story_c5.inc: New Believers' adapter */
static int cg_guardians_on(void);      /* story_graph.inc: New Believers with Guardians of Isola's rewrite on */

/* While a work rush is applied: its job behaviour (-1 none).  Every other behaviour of that event is the busy
   state, done at the job's site through behave_at. */
static int ce_site_job = -1;

/* A step queue `q` (`cap` steps of `size` bytes, type the first dword, 0 = the end) rebuilt for the work rush: every
   walk step (type `walk`) taken out, the rest kept in order, and the walk `w` put first. */
static void ce_queue_at_site(unsigned char *q, unsigned int size, int cap, int walk, const unsigned char *w) {
    int i, n = 0, used = 0;
    while (used < cap && *(const int *)(q + (unsigned int)used * size) != 0) {
        ++used;
    }
    for (i = 0; i < used; ++i) {
        if (*(const int *)(q + (unsigned int)i * size) != walk) {
            if (n != i) {
                memmove(q + (unsigned int)n * size, q + (unsigned int)i * size, size);
            }
            ++n;
        }
    }
    if (n >= cap) {
        n = cap - 1;
    }
    memmove(q + size, q, (unsigned int)n * size);
    memcpy(q, w, size);
    /* cleared after the new last step: the end marker right after it -- also when no walk was taken out and the
       queue grew one past its old end marker -- and every old step left behind */
    for (i = n + 1; i < cap && (i < used || i == n + 1); ++i) {
        memset(q + (unsigned int)i * size, 0, size);
    }
}

/* The first walk step (type `walk`) of queue `q`, copied to `w`: 0 when there is none. */
static int ce_queue_walk(const unsigned char *q, unsigned int size, int cap, int walk, unsigned char *w) {
    int i;
    for (i = 0; i < cap && *(const int *)(q + (unsigned int)i * size) != 0; ++i) {
        if (*(const int *)(q + (unsigned int)i * size) == walk) {
            memcpy(w, q + (unsigned int)i * size, size);
            return 1;
        }
    }
    return 0;
}

/* Each game's step queue in a villager record: where it is, a step's size, how many, the walk step's type and its
   target's x and y (A New Home 0x4399F0 / 0x439470, The Lost Children 0x449B70 / 0x4492A0, The Secret City 0x460E30 /
   0x460F70, The Tree of Life 0x468B20 / 0x468C60, New Believers' stop 0x473440; the walk adders 0x4611B0, 0x468FC0). */
typedef struct {
    unsigned int queue, size;
    int cap, walk;
    unsigned int x, y;
} ce_queue_shape;
static const ce_queue_shape CE_QUEUE[6] = {
    { 0, 0, 0, 0, 0, 0 },
    { 0x44, 0x18, 29, 3, 4, 8 }, { 0x4C, 0x18, 49, 3, 4, 8 }, { 0, 0x2C, 80, 3, 8, 0xC },
    { 0, 0x58, 80, 3, 8, 0xC }, { 0, 0x58, 80, 4, 8, 0xC },
};
#define CE_STEP_MAX 0x58

/* The work rush's sites taken so far (the workers' first, then each busy villager's): a spot is crowded when one of
   them is within CE_SITE_ROOM pixels.  A crowded busy villager is given the nearest free spot among up to
   CE_SITE_DRAWS of the job's own picks (its starter run again: the place it would give another worker); when every
   pick is crowded (a job with one place) the first, as close as the game allows. */
#define CE_SITE_MAX 256
#define CE_SITE_ROOM 20
#define CE_SITE_DRAWS 8
static int ce_site_taken[CE_SITE_MAX][2];
static int ce_site_count;

static void ce_site_note(int x, int y) {
    if (ce_site_count < CE_SITE_MAX) {
        ce_site_taken[ce_site_count][0] = x;
        ce_site_taken[ce_site_count][1] = y;
        ++ce_site_count;
    }
}

static int ce_site_crowded(int x, int y) {
    int i;
    for (i = 0; i < ce_site_count; ++i) {
        int dx = x - ce_site_taken[i][0], dy = y - ce_site_taken[i][1];
        if (dx * dx + dy * dy < CE_SITE_ROOM * CE_SITE_ROOM) {
            return 1;
        }
    }
    return 0;
}

/* A worker's site, noted once the job is started (its first walk). */
static void ce_site_worker(const ce_adapter *a, int game, int index) {
    const ce_queue_shape *s = &CE_QUEUE[game >= 1 && game <= 5 ? game : 0];
    unsigned char w[CE_STEP_MAX];
    unsigned char *r = a->record(index);
    if (s->size != 0 && r != NULL && ce_queue_walk(r + s->queue, s->size, s->cap, s->walk, w)) {
        ce_site_note(*(const int *)(w + s->x), *(const int *)(w + s->y));
    }
}

/* The site of job `job` for busy villager `index`: the job's own first walk step copied to `w` (the job started by
   the adapter's behave, its steps then replaced by the caller), 0 when the job walks nowhere (done where they stand). */
static int ce_site_pick(const ce_adapter *a, int game, int index, int job, unsigned char *w) {
    const ce_queue_shape *s = &CE_QUEUE[game >= 1 && game <= 5 ? game : 0];
    unsigned char cand[CE_STEP_MAX];
    int k, have = 0, fx = 0, fy = 0;
    double best = -1.0;
    for (k = 0; s->size != 0 && k < CE_SITE_DRAWS; ++k) {
        unsigned char *r;
        int x, y;
        if (!a->behave(index, job) || (r = a->record(index)) == NULL
            || !ce_queue_walk(r + s->queue, s->size, s->cap, s->walk, cand)) {
            break;
        }
        x = *(const int *)(cand + s->x);
        y = *(const int *)(cand + s->y);
        if (k == 0) {
            fx = x;
            fy = y;
            memcpy(w, cand, s->size);
            have = 1;
            if (!ce_site_crowded(x, y)) {
                break;
            }
        } else if (!ce_site_crowded(x, y)) {
            double d = (double)(x - fx) * (x - fx) + (double)(y - fy) * (y - fy);
            if (best < 0.0 || d < best) {
                best = d;
                memcpy(w, cand, s->size);
            }
        }
    }
    if (have) {
        ce_site_note(*(const int *)(w + s->x), *(const int *)(w + s->y));
    }
    return have;
}

static const ce_adapter *ce_adapter_for(int game);

/* ---- The baby is born now (cie-v6-binary.md 23) --------------------------------------------------------------

   In every game the nursing time is one field on the parent: the processed-age counter copied at the conception.
   The game's own villager catch-up, once per age unit while the processed age is below the age and the health
   above 0, makes the babies -- new villager records at 40 units, by the game's own creators -- once the processed
   age is more than 40 units past it, and clears the field and the litter.  So the birth comes now when the field is
   made due and the parent is credited one age unit (a one-villager, one-unit Time Warp) and the game's own
   catch-up runs: it processes that unit -- every other villager is caught up already (each game's update runs the
   catch-up before its island-event trigger) -- and its delivery makes the babies with every patch's birth hooks. */
typedef struct {
    unsigned int age;              /* i32: the age, in units (20 a year) */
    unsigned int processed;        /* i32: the age the catch-up has processed */
    unsigned int nursing;          /* i32: the processed age at the conception; 0 = not nursing */
    unsigned int health;           /* i32: the health (1..100 while alive) */
    void (*catch_up)(void);        /* the game's own catch-up, once */
} ce_birth_layout;

#define CE_NURSING_UNITS 40         /* the creators' age for a baby: the nursing time (every delivery's push 0x28) */
#define CE_EARLY_DEFICIT_MAX 50     /* the owner: "a health deficit" for an early birth; scaled (a judgement call) */
#define CE_EARLY_DEFICIT_MIN 5

/* The health an early-born baby loses: round(50 * the share of the nursing time still to come), 5..50. */
static int ce_early_deficit(int elapsed) {
    int deficit = (CE_EARLY_DEFICIT_MAX * (CE_NURSING_UNITS - elapsed) + CE_NURSING_UNITS / 2) / CE_NURSING_UNITS;
    return deficit < CE_EARLY_DEFICIT_MIN ? CE_EARLY_DEFICIT_MIN
         : deficit > CE_EARLY_DEFICIT_MAX ? CE_EARLY_DEFICIT_MAX : deficit;
}

/* cie-v6-binary.md 30: the health each new baby loses beyond the early birth's own deficit (deliver_early's roll;
   0 for birth_then_die), set by the graph around the adapter's deliver. */
static int ce_birth_extra;

static int ce_birth_now(const ce_adapter *a, const ce_birth_layout *b, int index, int *early) {
    static unsigned char was[CE_MAX_RECORDS];
    unsigned char *parent = a->record(index);
    int count = a->record_count < CE_MAX_RECORDS ? a->record_count : CE_MAX_RECORDS;
    int nursing, processed, age, elapsed, i, babies = 0;
    *early = 0;
    if (parent == NULL) {
        return -1;
    }
    nursing = *(int *)(parent + b->nursing);
    processed = *(int *)(parent + b->processed);
    age = *(int *)(parent + b->age);
    if (nursing == 0) {
        return 0;
    }
    if (processed - CE_NURSING_UNITS - 1 <= 0 || age < processed) {
        return -1;                 /* never the case for a nursing parent the game made */
    }
    elapsed = processed - nursing;
    elapsed = elapsed < 0 ? 0 : elapsed > CE_NURSING_UNITS ? CE_NURSING_UNITS : elapsed;
    for (i = 0; i < count; ++i) {
        const unsigned char *r = a->record(i);
        was[i] = (unsigned char)(r != NULL && a->listed(r));
    }
    *(int *)(parent + b->nursing) = processed - CE_NURSING_UNITS - 1;   /* due: 40 units past it, and one */
    *(int *)(parent + b->age) = age + 1;                                 /* the one unit the catch-up processes */
    __try {
        b->catch_up();
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
    if (*(int *)(parent + b->nursing) != 0) {
        /* Not delivered: as it was (the age too, unless the unit was processed). */
        *(int *)(parent + b->nursing) = nursing;
        if (*(int *)(parent + b->processed) == processed) {
            *(int *)(parent + b->age) = age;
        }
        return -1;
    }
    for (i = 0; i < count; ++i) {
        unsigned char *r = a->record(i);
        if (was[i] || r == NULL || !a->listed(r)) {
            continue;
        }
        ++babies;              /* a record free before the catch-up holding a living villager now: a baby */
        {
            /* Born early (the owner): the age the nursing reached (0 would be the creators' "a random age"), and
               the health deficit; a frail newborn (section 30) loses ce_birth_extra more. */
            int loss = (elapsed < CE_NURSING_UNITS ? ce_early_deficit(elapsed) : 0) + ce_birth_extra;
            int left = *(const int *)(r + b->health) - loss;
            if (elapsed < CE_NURSING_UNITS) {
                int keep = elapsed > 0 ? elapsed : 1;
                *(int *)(r + b->age) = keep;
                *(int *)(r + b->processed) = keep;
            }
            if (loss > 0 && a->set_health != NULL) {
                a->set_health(i, left < 1 ? 1 : left);     /* the game's own health write (the adapters') */
            }
        }
    }
    *early = babies > 0 && elapsed < CE_NURSING_UNITS;
    return babies;
}

/* ---- The armed event ----------------------------------------------------- */

static ce_event ce_armed_event;
static int ce_armed;               /* 1 while an event is queued and not yet delivered */
/* A player's custom event bought while a bought or picked island event was on its way goes first
   (story_custom_ui.inc ce_purchase_locked): the game it did so in, and -- once it has been
   delivered -- the game whose waiting event is made due again (ce_requeue_tick), in its village. */
static int ce_requeue_game;
static int ce_requeue_due;
static int ce_behind_barrel;        /* the game whose waiting barrel this event let go first */
static story_village ce_requeue_village;
static story_village ce_armed_village;   /* the village it was queued in */
static ce_result ce_last_result;

/* ---- Why a change was refused ---------------------------------------------- */

/* The reason the last adapter call that refused gave (ce_because), or -1
   when it gave none: ce_refuse_as then counts the caller's own. */
static int ce_why_given = -1;

/* For an adapter: refuse (returns 0) because of `why`. */
static int ce_because(int why) {
    ce_why_given = why;
    return 0;
}

/* Count one refused change, under `why`. */
static void ce_refuse(ce_result *r, int why) {
    ++r->refused;
    ++r->why[why >= 0 && why < CE_WHY_COUNT ? why : CE_WHY_OTHER];
}

/* Count one refused change under the reason the adapter gave, else `why`. */
static void ce_refuse_as(ce_result *r, int why) {
    ce_refuse(r, ce_why_given >= 0 ? ce_why_given : why);
    ce_why_given = -1;
}

/* Each reason as the popup words it, after "because". */
static const char *const CE_WHY_WORDS[CE_WHY_COUNT] = {
    "the game's own rules did not allow it",
    "a likes or dislikes list was full",
    "the villager was already expecting",
    "the villager was not expecting",
    "the game cures a Heathen at once",
    "a Tribal Chief already lives",
    "there was no room for another totem",
    "a puzzle could not be changed that way now",
    "an amount could not be set now",
    "a village change was not possible now",
    "a skeleton could not be brought back",
    "a custom title could not be saved",
    "the parents could not be changed",
    "parents need Show Parents in Details Screen",
    "a mask could not be set",
    "the villager could not do that now",
};

/* 1 while ce_compose_in words each refusal's reason (the popup has room),
   0 for the count alone. */
static int ce_compose_reasons = 1;

/* A line the island event popup shows, in the player's language (native/shared/vvfp_translate.h): the row's
   English filled in, then its translation with the same values when "VVFP Translations.dll" has one that fits
   `cap` bytes; else the English line. */
static void ce_tr_done(char *out, int cap, const char *stem, const char *english, const char *filled) {
    const char *shown = vvfp_trf(stem, english, filled, out, (unsigned int)cap);
    if (shown != out) {
        lstrcpynA(out, filled, cap);
    }
}

/* ce_tr_printf(out, cap, stem, english, values...): the English filled in by wsprintfA, then translated. */
#define ce_tr_printf(out, cap, stem, english, ...)                                                          \
    do {                                                                                                     \
        char ce_filled_[1024];                                                                               \
        wsprintfA(ce_filled_, english, __VA_ARGS__);                                                         \
        ce_tr_done((out), (int)(cap), (stem), (english), ce_filled_);                                        \
    } while (0)

/* One of the reasons below in the player's language (its row: story_custom.CE_WHY_WORDS.<k>). */
static const char *ce_why_word(int k) {
    char stem[64];
    wsprintfA(stem, "vvfp.story/story_custom.CE_WHY_WORDS.%d", k);
    /* New Believers' own reason (a Heathen) in the Guardians of Isola wording with the rewrite on */
    return k == CE_WHY_HEATHEN ? vv5_isolan(cg_guardians_on(), vvfp_tr(stem, CE_WHY_WORDS[k], 72))
                               : vvfp_tr(stem, CE_WHY_WORDS[k], 72);
}

static int ce_adapter_game(const ce_adapter *a);

/* The outcome's food / tech line of the adapter's game (rows story_c<N>.C<N>_ADAPTER.43 .. 46). */
static void ce_amount_line(char *out, int cap, const ce_adapter *a, int which, const char *english, int value) {
    char stem[64];
    int game = ce_adapter_game(a);
    wsprintfA(stem, "vvfp.story/story_c%d.C%d_ADAPTER.%d", game, game, 43 + which);
    ce_tr_printf(out, cap, stem, english, value);
}

/* The refusals with their reasons, into `out` (CE_WHY_COUNT * 72 + 48
   bytes: every reason at its longest): "58 changes could not be made: 52
   because ..., 6 because ...", or "... because ..." for one reason.  0 when
   no reason was counted. */
static int ce_why_line(const ce_result *r, char *out) {
    char part[96];
    int kinds = 0;
    int shown = 0;
    int k;
    for (k = 0; k < CE_WHY_COUNT; ++k) {
        kinds += r->why[k] > 0;
    }
    if (kinds == 0) {
        return 0;
    }
    if (kinds == 1) {
        for (k = 0; r->why[k] == 0; ++k) {
        }
        if (r->refused == 1) {
            ce_tr_printf(out, CE_WHY_COUNT * 72 + 48, "vvfp.story/story_custom.ce_why_line.s0",
                         "1 change could not be made because %s.", ce_why_word(k));
        } else {
            ce_tr_printf(out, CE_WHY_COUNT * 72 + 48, "vvfp.story/story_custom.ce_why_line.s1",
                         "%d changes could not be made because %s.", r->refused, ce_why_word(k));
        }
        return 1;
    }
    ce_tr_printf(out, CE_WHY_COUNT * 72 + 48, "vvfp.story/story_custom.ce_why_line.s2",
                 "%d changes could not be made: ", r->refused);
    for (k = 0; k < CE_WHY_COUNT; ++k) {
        if (r->why[k] > 0) {
            ce_tr_printf(part, sizeof part, "vvfp.story/story_custom.ce_why_line.s3", "%d because %s%s", r->why[k],
                         ce_why_word(k), ++shown == kinds ? "." : ", ");
            if (lstrlenA(out) + lstrlenA(part) < CE_WHY_COUNT * 72 + 48) {
                lstrcatA(out, part);
            }
        }
    }
    return 1;
}
/* Two-choice events.  Two stores, so a question the game is showing (asked,
   waiting for a click) is never overwritten by the next event armed: the
   armed choice is ce_choice_store[ce_armed_store] when ce_armed_is_choice,
   the asked one ce_choice_store[ce_asked_store] while ce_asked. */
static ce_choice ce_choice_store[2];
static int ce_armed_is_choice;
static int ce_armed_store;
static int ce_asked;                /* 1 while the question waits for a click */
static int ce_asked_store;
static int ce_asked_game;
static story_village ce_asked_village;
static char ce_asked_title[CE_TITLE_BYTES];
static ce_event ce_asked_event;     /* the event the question belongs to (kept across a quit, story_queue.inc) */
static int ce_last_button = -1;     /* the last resolved button and its rolled outcome */
static int ce_last_outcome = -1;

/* An armed event for a village the player has left is dropped.  It never
   lapses with time (the owner, 2026-10-06): it waits until the game runs
   an island event, however long that takes.  Returns 1 when one was
   dropped. */
static void sq_lazy(void);

static int ce_drop_lapsed(void) {
    sq_lazy();                      /* a queued purchase kept across a quit (story_queue.inc) */
    if (ce_armed && !story_village_is(ce_armed_event.game, &ce_armed_village)) {
        /* Another village: the event was for the one the player left. */
        ce_armed = 0;
        STORY_COUNT(discarded);
        return 1;
    }
    return 0;
}

/* Whether a custom event is armed for `game` (not consumed). */
static int ce_pending(int game) {
    ce_drop_lapsed();
    return ce_armed && ce_armed_event.game == game;
}

/* Whether a two-choice event is armed for `game`: its delivery hook asks
   the question (ce_choice_begin) instead of showing the plain popup. */
static int ce_choice_pending(int game) {
    return ce_pending(game) && ce_armed_is_choice;
}

/* Whether a plain (one-popup) custom event is armed for `game`. */
static int ce_plain_pending(int game) {
    return ce_pending(game) && !ce_armed_is_choice;
}

/* 1 while the armed plain event is Choose Time Skip Amount's closing notice
   (story_time_skip.inc), not a player's own Custom Island Event. */
static int ce_armed_is_notice;

/* The game whose popup the custom-event path filled last was given Choose
   Time Skip Amount's closing notice (0: the last one filled was a player's
   own event, or none yet).  "VVFP Island Events.dll" asks it
   (VvfpStoryTimeSkipNoticeShown) so the notice -- not an island event -- is
   not written to the Island Events log and takes no event number (live,
   v1.35.66: "Island event 20 / Event: Time Skip / Changes: none"). */
static int ce_notice_shown;

/* How many popups the custom-event path has filled (a plain event, a question, a branching page), counted up at
   each.  "VVFP Island Events.dll" reads it before and after a watched event (VvfpStoryCustomState): when it
   moved, or a custom question was waiting for its click, the popup was this engine's -- whatever its title -- and
   Village Solidarity takes no stock event's tag from it (the engine tags its own pages; the owner, 2026-11-20). */
static unsigned int ce_custom_serial;

/* Each game's Island Events Seen counter (its own eNumCrisis, the Village
   Statistics row) goes up by one in the island-event trigger just before it
   builds the event an armed custom event is delivered into -- every caller
   of the event builder does it:

     A New Home        0x42392F / 0x423965 / 0x4239F2  ++world+0x9E40      -> 0x4286B0
     The Lost Children 0x42F03F / 0x42F078 / 0x42F0E3  ++world+0x2E51C     -> 0x4348E0
     The Secret City   0x468862                        ++[0x5824C4]        -> 0x419B30
     The Tree of Life  0x43FBD6                        add [0x4D6E04], 1   -> 0x418000
     New Believers     0x442849                        add [0x51D37C], 1   -> 0x418870

   The time skip's notice is not an island event, so its delivery takes that
   one back (ce_uncount_notice): the row keeps counting island events only.
   The sites are checked byte for byte first.  A path whose count differs
   but which still calls the builder (`call` at `call_site`) is one this
   companion does not know, and the counter is left as it is.  A path that
   no longer calls the builder at all builds no event, so no notice comes
   through it and it does not matter: The Lost Children's Restore Missing
   Island Events rewrites the first of its trigger's three paths
   (0x42F032..0x42F062) into one that never reaches 0x4348E0, while the
   other two still count and build. */
typedef struct {
    int game;
    unsigned int site;
    unsigned char bytes[14];
    int length;
    unsigned int call_site;            /* the path's `call <builder>` */
    unsigned int builder;              /* the event builder it calls */
} ce_count_site;

static const ce_count_site CE_COUNT_SITES[] = {
    { 1, 0x42392Fu, { 0x8B, 0x88, 0x40, 0x9E, 0x00, 0x00, 0x41, 0x57, 0x89, 0x88, 0x40, 0x9E, 0x00, 0x00 }, 14,
      0x423942u, 0x4286B0u },
    { 1, 0x423965u, { 0x8B, 0x88, 0x40, 0x9E, 0x00, 0x00, 0x41, 0x57, 0x89, 0x88, 0x40, 0x9E, 0x00, 0x00 }, 14,
      0x423979u, 0x4286B0u },
    { 1, 0x4239F2u, { 0x8B, 0x88, 0x40, 0x9E, 0x00, 0x00, 0x41, 0x57, 0x89, 0x88, 0x40, 0x9E, 0x00, 0x00 }, 14,
      0x423A06u, 0x4286B0u },
    { 2, 0x42F03Fu, { 0x8B, 0x88, 0x1C, 0xE5, 0x02, 0x00, 0x41, 0x57, 0x89, 0x88, 0x1C, 0xE5, 0x02, 0x00 }, 14,
      0x42F052u, 0x4348E0u },
    { 2, 0x42F078u, { 0x8B, 0x88, 0x1C, 0xE5, 0x02, 0x00, 0x41, 0x57, 0x89, 0x88, 0x1C, 0xE5, 0x02, 0x00 }, 14,
      0x42F08Cu, 0x4348E0u },
    { 2, 0x42F0E3u, { 0x8B, 0x88, 0x1C, 0xE5, 0x02, 0x00, 0x41, 0x57, 0x89, 0x88, 0x1C, 0xE5, 0x02, 0x00 }, 14,
      0x42F0F7u, 0x4348E0u },
    { 3, 0x468862u, { 0x8B, 0x0D, 0xC4, 0x24, 0x58, 0x00, 0x41, 0x56, 0x89, 0x0D, 0xC4, 0x24, 0x58, 0x00 }, 14,
      0x468877u, 0x419B30u },
    { 4, 0x43FBD6u, { 0x83, 0x05, 0x04, 0x6E, 0x4D, 0x00, 0x01 }, 7, 0x43FBE5u, 0x418000u },
    { 5, 0x442849u, { 0x83, 0x05, 0x7C, 0xD3, 0x51, 0x00, 0x01 }, 7, 0x442858u, 0x418870u },
};

/* Whether `at` holds `call target` (E8 rel32). */
static int ce_calls(unsigned int at, unsigned int target) {
    int rel;
    if (!mem_readable(at, 5) || *(const unsigned char *)(uintptr_t)at != 0xE8) {
        return 0;
    }
    rel = *(const int *)(uintptr_t)(at + 1);
    return at + 5u + (unsigned int)rel == target;
}

/* The counter of `game`, or NULL (no village, or a build whose trigger is
   not the stock one). */
static int *ce_event_counter(int game) {
    int i, found = 0;
    unsigned char *world;
    for (i = 0; i < (int)(sizeof CE_COUNT_SITES / sizeof CE_COUNT_SITES[0]); ++i) {
        const ce_count_site *s = &CE_COUNT_SITES[i];
        if (s->game != game) {
            continue;
        }
        if (!mem_matches(s->site, s->bytes, s->length)) {
            if (ce_calls(s->call_site, s->builder)) {
                return NULL;           /* builds an event, counted in a way not known here */
            }
            continue;                  /* builds no event: no notice comes through it */
        }
        ++found;
    }
    if (found == 0) {
        return NULL;
    }
    switch (game) {
    case 1:
        world = *(unsigned char **)(uintptr_t)VV1_WORLD_GLOBAL;
        return world != NULL ? (int *)(world + VV1_EVENT_COUNT_FIELD) : NULL;
    case 2:
        world = *(unsigned char **)(uintptr_t)VV2_WORLD_GLOBAL;
        return world != NULL ? (int *)(world + VV2_EVENT_COUNT_FIELD) : NULL;
    case 3: return (int *)(uintptr_t)0x5824C4u;
    case 4: return (int *)(uintptr_t)0x4D6E04u;
    case 5: return (int *)(uintptr_t)0x51D37Cu;
    default: return NULL;
    }
}

/* The notice was delivered: the trigger's count of it is taken back. */
static void ce_uncount_notice(int game) {
    int *counter = ce_event_counter(game);
    if (counter != NULL && *counter > 0) {
        --*counter;
    }
}

/* ---- A new village's two opening island events --------------------------

   The owner (v1.35.73): "ALL VV GAMES WILL ALWAYS SHOW TWO ISLAND EVENTS WHEN
   STARTING A NEW TRIBE GAME!!! THIS IS BASE-GAME".  Each game's own village
   start sets the counter above to 0 and makes the first island event due
   900 seconds later (`clock + 0x384`):

     A New Home        0x41C000  counter 0 at 0x41C3EB, countdown at 0x41C4AE
     The Lost Children 0x424C80  counter 0 at 0x4251D5, countdown at 0x4252A2
     The Secret City   0x427F70  statistics reset 0x426450 (0x98 bytes of 0,
                                 the counter is +0x24), countdown at 0x4280B9
     The Tree of Life  0x41F1E0  statistics reset 0x41D9D0, countdown 0x41F322
     New Believers     0x4246A0  statistics reset 0x41EBF0, countdown 0x42485B

   and each trigger, while its counter is still 0, makes the next one due 30
   minutes later (`add countdown, 0x708`: 0x423A37, 0x42F147, 0x468899,
   0x43FB9D, 0x442801) where every later one is hours apart.  (A New Home and
   The Lost Children also make that first one a visitor: 0x42382C, 0x42EF3C.)

   So a player's Custom Island Event never takes one of those two.  While the
   counter says fewer than two island events have been made, every place that
   would deliver it -- the family rolls and the quicker villager draw before
   the trigger counts the event (`counted` 0), each game's delivery hook after
   (`counted` 1) -- lets the game make its own event, and the custom event
   stays queued: the same lock, nothing charged again, nothing lost.  Bought
   then, the purchase does not make the island event due either (that would
   bring the first opening event forward); once the second one has been made,
   the island event is made due exactly as the purchase does (ce_opening_tick,
   story_custom_ui.inc), so the custom event is the third.  The time skip's
   closing notice is not an island event and takes its count back, so it never
   uses one of the two up and is not held. */
#define CE_OPENING_EVENTS 2

/* 1 while the armed event's island event is still to be made due because the
   opening events held it (ce_opening_tick makes it due once they are over). */
static int ce_wait_arm;

/* Whether the island event `game` is making is one of the village's two
   opening events.  0 when the counter is not known (no village, or a trigger
   this companion does not know). */
static int ce_opening(int game, int counted) {
    const int *counter = ce_event_counter(game);
    return counter != NULL && *counter - counted < CE_OPENING_EVENTS;
}

/* Whether the armed event of `game` (a player's own, not the notice) waits for
   the opening events; it is then still to be made due. */
static int ce_dead_firing;               /* story_empty_village.inc */
static int ce_dead_first;
static int ce_village_empty(int game);
static const char *ce_empty_refusal(int game, const char *refusal);

/* A PLAYER'S OWN EVENT IS NEVER HELD (the owner, 2026-11-09: "a Custom Island Event comes FIRST, even
   before a brand-new village's two opening visitor events.  Don't hold it for them, and make sure the
   opening events still come afterwards, unchanged and not skipped").  It is delivered as soon as it is
   due, and a village's opening events still come after it, as the game makes them: a custom event
   delivered before the village's first island event is not counted (ce_first_before: Island Events
   Seen stays 0, so A New Home's and The Lost Children's first one is still the game's visitor, and
   every game's 30-minute second one still follows it), A New Home's and The Lost Children's trigger
   goes on past its visitor check for it (story_empty_village.inc ce_trigger_bypass), and the island
   timer's keeper puts the opening event's own time back after it (island_timer_keep.h).  The Time
   Skip and Faith notices keep waiting for the opening events as before (A New Home's and The Lost
   Children's arm refusal for a notice).  Kept as a function for its callers; it holds only a branching event from
   the library whose roles the village cannot fill now (the owner, 2026-11-12: keep waiting rather than run broken;
   story_graph.inc cg_holds), made due again once it can (ce_opening_tick). */
static int ce_held(int game, int counted) {
    (void)counted;
    return cg_holds(game);
}

/* The game whose trigger, on this run, found its Island Events Seen count still 0 -- set by the count
   stub before the trigger counts the event it makes (story_empty_village.inc ce_trigger_bypass), so a
   player's event delivered on this run takes that count back (ce_deliver, ce_choice_begin). */
static int ce_first_before;

/* Whether the armed event of `game` is to be delivered by this island event:
   armed for this village and not held by the opening events. */
static int ce_due(int game, int counted) {
    return ce_pending(game) && !ce_held(game, counted);
}

/* ---- Record helpers ------------------------------------------------------ */

/* The name alone: what a custom title is bound to (story_titles.inc). */
static unsigned int ce_fingerprint(const ce_adapter *a, const unsigned char *record) {
    return vv_title_fingerprint(record + a->off_name, (unsigned int)a->name_bytes);
}

static unsigned int ce_mix(unsigned int h, int value) {
    int k;
    for (k = 0; k < 4; ++k) {
        h = (h ^ ((unsigned int)value >> (8 * k) & 0xFFu)) * 16777619u;
    }
    return h;
}

/* Who a queued change is for: the name plus every field the game never
   changes on its own -- sex, head, body, likes and dislikes.  Names repeat
   (they come from a fixed pool), so a record freed and reused by a new
   villager of the same name must not inherit the change. */
static unsigned int ce_identity(const ce_adapter *a, const unsigned char *record) {
    unsigned int h = ce_fingerprint(a, record);
    int k;
    h = ce_mix(h, *(const int *)(record + a->off_sex));
    h = ce_mix(h, *(const int *)(record + a->off_head));
    h = ce_mix(h, *(const int *)(record + a->off_body));
    for (k = 0; k < a->pref_slots; ++k) {
        h = ce_mix(h, ((const int *)(record + a->off_likes))[k]);
        h = ce_mix(h, ((const int *)(record + a->off_dislikes))[k]);
    }
    return h ? h : 1u;
}

static int ce_sex(const ce_adapter *a, const unsigned char *record) {
    int raw = *(const int *)(record + a->off_sex);
    if (raw == a->sex_male) {
        return STORY_SEX_MALE;
    }
    if (raw == a->sex_female) {
        return STORY_SEX_FEMALE;
    }
    return 0;
}

static int ce_age(const ce_adapter *a, const unsigned char *record) {
    return *(const int *)(record + a->off_age);
}

/* The record `index` if it holds the same living villager as `identity`
   (ce_identity when the change was queued). */
static unsigned char *ce_same_villager(const ce_adapter *a, int index, unsigned int identity) {
    unsigned char *record;
    if (index < 0 || index >= a->record_count) {
        return NULL;
    }
    record = a->record(index);
    if (record == NULL || !a->listed(record) || ce_identity(a, record) != identity) {
        return NULL;
    }
    return record;
}

/* What the game itself makes of `record` (STORY_KIND_*), and the list's
   label for it in *words when `words` is not NULL (NULL: none). */
static int ce_role(const ce_adapter *a, const unsigned char *record, const char **words) {
    const char *said = NULL;
    int kind = a->role != NULL ? a->role(record, &said) : STORY_KIND_NONE;
    if (words != NULL) {
        /* New Believers' list label ("Heathen, blue") in the Guardians of Isola wording with the rewrite on. */
        *words = said != NULL && a == &C5_ADAPTER ? vv5_isolan(cg_guardians_on(), said) : said;
    }
    return kind;
}

/* The roster the target list shows: every listed villager, in record order. */
static int ce_roster(const ce_adapter *a, story_member *out, int cap) {
    int i;
    int n = 0;
    for (i = 0; i < a->record_count && n < cap; ++i) {
        const unsigned char *record = a->record(i);
        if (record == NULL || !a->listed(record)) {
            continue;
        }
        out[n].index = i;
        out[n].sex = ce_sex(a, record);
        out[n].age = ce_age(a, record);
        out[n].kind = ce_role(a, record, NULL);
        /* Carrying or nursing a baby: the game's own "expecting" field,
           whoever the carrier is. */
        out[n].nursing = *(const int *)(record + a->off_pregnant) != 0;
        out[n].dead = 0;
        ++n;
    }
    return n;
}

/* The villager picker's roster: the living (ce_roster), then every body
   awaiting burial the game can bring back (CAP_REVIVE), marked dead -- a
   chosen one is revived before its changes. */
static int ce_picker_roster(const ce_adapter *a, story_member *out, int cap) {
    int n = ce_roster(a, out, cap);
    int i;
    if (!(a->caps & CAP_REVIVE)) {
        return n;
    }
    for (i = 0; i < a->record_count && n < cap; ++i) {
        const unsigned char *record = a->record(i);
        if (record == NULL || !a->skeleton(record)) {
            continue;
        }
        out[n].index = i;
        out[n].sex = ce_sex(a, record);
        out[n].age = ce_age(a, record);
        out[n].kind = ce_role(a, record, NULL);
        out[n].nursing = 0;
        out[n].dead = 1;
        ++n;
    }
    return n;
}

/* ---- How old, how many ------------------------------------------------------ */

/* The oldest age a new villager may have, age units: the game's own
   oldest living age (max_spawn_age). */
static int ce_oldest_age(const ce_adapter *a) {
    return a->max_spawn_age;
}

/* The first record with nothing in it (its taken byte 0). */
static unsigned char *ce_free_record(const ce_adapter *a) {
    int i;
    for (i = 0; i < a->record_count; ++i) {
        unsigned char *record = a->record(i);
        if (record[a->probe[0].offset] == 0) {
            return record;
        }
    }
    return NULL;
}

/* How many new villagers (Heathens when `heathen`) the village has room for
   now: the number the delivery would make, one after another, before the
   game's own room predicate -- the installed mode's cap, the housing gates,
   the population with every expecting carrier's babies -- or the records
   (the living, the bodies awaiting burial and, The Lost Children and A New
   Home included, the babies those carriers will need) say no.  Asked of the
   game itself: each free record in turn is made to look like a new villager
   (a.probe) and the adapter's room() asked again; every byte is put back
   before this returns, on the game's own thread, so nothing else ever sees
   them. */
static int ce_room_left(const ce_adapter *a, int heathen) {
    static struct {
        unsigned char *record;
        unsigned char kept[CE_PROBE_FIELDS][4];
    } taken[CE_MAX_RECORDS];
    int n = 0;
    int k;
    for (;;) {
        unsigned char *record;
        if (n >= a->record_count || !a->room()) {
            break;
        }
        /* Never NULL while room() says yes: every adapter's room() wants a
           free record of its own (a record nobody takes, A New Home and The
           Lost Children; the records less every taken one and expected baby,
           the later games). */
        record = ce_free_record(a);
        if (record == NULL) {
            break;                 /* (never while room() says yes; never trusted) */
        }
        taken[n].record = record;
        for (k = 0; k < a->probe_count && k < CE_PROBE_FIELDS; ++k) {
            const ce_probe_field *f = &a->probe[k];
            int value = heathen ? f->heathen_value : f->value;
            memcpy(taken[n].kept[k], record + f->offset, (size_t)f->size);
            if (f->size == 1) {
                record[f->offset] = (unsigned char)value;
            } else {
                *(int *)(record + f->offset) = value;
            }
        }
        ++n;
    }
    for (k = n - 1; k >= 0; --k) {
        int f;
        for (f = 0; f < a->probe_count && f < CE_PROBE_FIELDS; ++f) {
            memcpy(taken[k].record + a->probe[f].offset, taken[k].kept[f], (size_t)a->probe[f].size);
        }
    }
    return n;
}

static void ce_copy_name(char *out, int size, const unsigned char *field, int capacity) {
    int i;
    for (i = 0; i < size - 1 && i < capacity && field[i] != 0; ++i) {
        out[i] = (char)field[i];
    }
    out[i] = '\0';
}

/* `name` into a `capacity`-byte field (NUL included), the rest zeroed.  A
   name that does not fit is refused (0) and nothing is written -- never
   cut short. */
static int ce_write_name(unsigned char *field, int capacity, const char *name) {
    int i;
    if (capacity < 1 || lstrlenA(name) > capacity - 1) {
        return 0;
    }
    for (i = 0; name[i] != '\0'; ++i) {
        field[i] = (unsigned char)name[i];
    }
    for (; i < capacity; ++i) {
        field[i] = 0;
    }
    return 1;
}

/* A villager's own name field (`source_bytes`) copied to a pregnancy's
   father-name field of `capacity` bytes: read no further than the source
   field and kept to the destination's bound, so the copy always fits and is
   never refused part-way through a conception. */
static void ce_copy_record_name(unsigned char *field, int capacity, const unsigned char *source,
                                int source_bytes) {
    char name[CE_NAME_BYTES];
    ce_copy_name(name, capacity < CE_NAME_BYTES ? capacity : CE_NAME_BYTES, source, source_bytes);
    (void)ce_write_name(field, capacity, name);
}

/* ---- Preferences, appearance, skills ------------------------------------- */

/* Add `value` to a preference array: nothing if it is already there, the
   first empty (-1) slot otherwise.  0 when the array is full. */
static int ce_pref_add(int *slots, int count, int value) {
    int i;
    int empty = -1;
    for (i = 0; i < count; ++i) {
        if (slots[i] == value) {
            return 1;
        }
        if (slots[i] == -1 && empty < 0) {
            empty = i;
        }
    }
    if (empty < 0) {
        return 0;
    }
    slots[empty] = value;
    return 1;
}

static void ce_pref_remove(int *slots, int count, int value) {
    int i;
    for (i = 0; i < count; ++i) {
        if (slots[i] == value) {
            slots[i] = -1;
        }
    }
}

static int ce_valid_pref(const ce_adapter *a, int value) {
    return value >= 0 && value < a->pref_count;
}

static void ce_set_skill(const ce_adapter *a, unsigned char *record, int skill, int value) {
    unsigned char *field = record + a->off_skills + 4u * (unsigned int)skill;
    if (value < 0) {
        value = 0;
    }
    if (value > 100) {
        value = 100;
    }
    if (a->skills_float) {
        *(float *)field = (float)value;
    } else {
        *(int *)field = value;
    }
}

/* Every per-villager change that is a plain record write, as the Origins
   upgrades of the same game already write it (Change Appearance: head and
   body; Grant Running: likes; Full Mastery: skills).  A like or dislike a
   full list has no room for is a refused change. */
static void ce_apply_fields(const ce_adapter *a, unsigned char *record, const ce_change *c, ce_result *r) {
    int i;
    if ((a->caps & CAP_APPEARANCE) && c->head != CE_KEEP && c->head >= 0 && c->head < a->head_count) {
        *(int *)(record + a->off_head) = c->head;
    }
    if ((a->caps & CAP_APPEARANCE) && c->body != CE_KEEP && c->body >= 0 && c->body < a->body_count) {
        *(int *)(record + a->off_body) = c->body;
    }
    if (a->caps & CAP_PREFS) {
        int *likes = (int *)(record + a->off_likes);
        int *dislikes = (int *)(record + a->off_dislikes);
        /* Every like and dislike change of the villager, in the order the
           entries were added: two entries that each add a like both add it. */
        for (i = 0; i < c->pref_op_count && i < CE_MAX_PREF_OPS; ++i) {
            int op = c->pref_ops[i];
            int value = CE_PREF_VALUE(op);
            int *list = (op & CE_PREF_DISLIKE) ? dislikes : likes;
            if (!ce_valid_pref(a, value)) {
                continue;
            }
            if (op & CE_PREF_REMOVE) {
                ce_pref_remove(list, a->pref_slots, value);
            } else if (!ce_pref_add(list, a->pref_slots, value)) {
                ce_refuse(r, CE_WHY_PREFS_FULL);
            }
        }
    }
    if (a->caps & CAP_SKILLS) {
        for (i = 0; i < a->skill_count && i < CE_SKILLS; ++i) {
            if (c->skills[i] != CE_KEEP) {
                ce_set_skill(a, record, i, c->skills[i]);
            }
        }
    }
}

/* ---- Text ------------------------------------------------------------------ */

/* The characters a custom title, description, name or villager title may
   hold: what every game's font draws and no game's text routines treat as a
   format or placeholder (VV1 runs event text and names through sprintf and
   expands * ^ & + = $ | ~). */
static int ce_text_char_ok(char c) {
    if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) {
        return 1;
    }
    /* Only the punctuation A New Home's own strings use outside its
       placeholders (its font is not proven to draw ( ) ; " or %). */
    return c == ' ' || c == '.' || c == ',' || c == '!' || c == '?' || c == ':'
        || c == '-' || c == '\'';
}

/* 1 when every character of `text` is allowed (newlines too when
   `multiline`). */
static int ce_text_ok(const char *text, int multiline) {
    for (; *text != '\0'; ++text) {
        if (multiline && (*text == '\r' || *text == '\n')) {
            continue;
        }
        if (!ce_text_char_ok(*text)) {
            return 0;
        }
    }
    return 1;
}

typedef struct {
    char *out;
    int size;
    int used;
    int lines;
    int width;
    int max_lines;
    int overflow;
} ce_writer;

static void ce_put(ce_writer *w, char c) {
    if (w->used + 1 >= w->size) {
        w->overflow = 1;
        return;
    }
    w->out[w->used++] = c;
    w->out[w->used] = '\0';
}

static void ce_newline(ce_writer *w) {
    if (w->lines >= w->max_lines) {
        w->overflow = 1;
        return;
    }
    ce_put(w, '\n');
    ++w->lines;
}

/* Word-wrap `text` into lines of at most w->width characters (a word longer
   than a line is cut).  The player's own line breaks are kept. */
static void ce_wrap(ce_writer *w, const char *text) {
    int column = 0;
    while (*text != '\0' && !w->overflow) {
        int length = 0;
        if (*text == '\r') {
            ++text;
            continue;
        }
        if (*text == '\n') {
            ce_newline(w);
            column = 0;
            ++text;
            continue;
        }
        if (*text == ' ') {
            if (column > 0 && column < w->width) {
                ce_put(w, ' ');
                ++column;
            }
            ++text;
            continue;
        }
        while (text[length] != '\0' && text[length] != ' ' && text[length] != '\n'
               && text[length] != '\r') {
            ++length;
        }
        if (column > 0 && column + length > w->width) {
            /* drop a trailing space before the break */
            if (w->used > 0 && w->out[w->used - 1] == ' ') {
                w->out[--w->used] = '\0';
            }
            ce_newline(w);
            column = 0;
        }
        while (length > 0 && !w->overflow) {
            if (column >= w->width) {
                ce_newline(w);
                column = 0;
            }
            ce_put(w, *text++);
            ++column;
            --length;
        }
    }
}

static void ce_line(ce_writer *w, const char *text) {
    ce_newline(w);
    ce_wrap(w, text);
}

/* A popup's text panel: characters a line, lines (title included when it
   shares the text), whether the title leads the text, and whether the title
   must fit its one line. */
typedef struct {
    int width;
    int lines;
    int with_title;
    int check_title;
} ce_layout;

/* The plain island-event popup. */
static ce_layout ce_plain_layout(const ce_adapter *a) {
    ce_layout l;
    l.width = a->text_width;
    l.lines = a->text_lines;
    l.with_title = !a->title_separate;
    l.check_title = 1;
    return l;
}

/* The two-choice question popup: the title and the question. */
static ce_layout ce_question_layout(const ce_adapter *a) {
    ce_layout l = ce_plain_layout(a);
    if (a->question_width > 0) {
        l.width = a->question_width;
    }
    if (a->question_lines > 0) {
        l.lines = a->question_lines;
    }
    return l;
}

/* The popup after a button: the rolled outcome's result text. */
static ce_layout ce_result_layout(const ce_adapter *a) {
    ce_layout l = ce_question_layout(a);
    if (a->result_width > 0) {
        l.width = a->result_width;
    }
    if (a->result_lines > 0) {
        l.lines = a->result_lines;
    }
    l.with_title = a->result_has_title != 0;
    l.check_title = 0;
    return l;
}

/* A button label's characters. */
static int ce_label_width(const ce_adapter *a) {
    return a->label_width > 0 ? a->label_width : CE_LABEL_DEFAULT_WIDTH;
}

/* PRACTICALLY UNLIMITED TEXT IN THE SIMPLE EDITOR (the owner, 2026-11-17).  The bytes (NUL included) a description,
   question or result text may hold: with Scrolling Popups practically any (CE_TEXT_STORE: every popup scrolls, the
   owner 2026-11-16); without it the island event panel's old cap (CE_TEXT_BYTES), and the editor says why. */
static int ce_text_cap(void) {
    return cg_scrolls() ? CE_TEXT_STORE : CE_TEXT_BYTES;
}

/* A button label's characters at most: with Scrolling Popups practically any (the simple question runs in ONE popup
   whose choice rows grow to as many lines as a label needs, native/shared/one_popup.h); without it the game's own
   button (ce_label_width, under CE_BUTTON_BYTES). */
static int ce_label_cap(const ce_adapter *a) {
    int width = ce_label_width(a);
    if (cg_scrolls()) {
        return CE_LABEL_STORE - 1;
    }
    return width > CE_BUTTON_BYTES - 1 ? CE_BUTTON_BYTES - 1 : width;
}

/* Why `text` (the event's `what`: "description", "question", "result text") is too long now, or NULL. */
static const char *ce_text_cap_refusal(const char *text, const char *what) {
    static char reason[400];
    int cap = ce_text_cap() - 1;
    if (lstrlenA(text) <= cap) {
        return NULL;
    }
    if (cg_scrolls()) {
        wsprintfA(reason, "The %s is longer than %d characters. Shorten it.", what, cap);
    } else {
        wsprintfA(reason, "The %s is longer than %d characters: without the Scrolling Popups patch that is all the "
                          "island event panel holds. Shorten it, or install Scrolling Popups: with it the popup "
                          "scrolls and the text can be practically unlimited.", what, cap);
    }
    return reason;
}

/* For the editor's counter: the panel lines the title and text take when
   laid out exactly as ce_compose_in lays them out with `l` (outcome lines
   aside), counted past the panel's limit. */
static int ce_lines_used_in(const ce_layout *l, const char *title, const char *text) {
    static char scratch[CE_LONG_BUF];
    ce_writer w;
    memset(&w, 0, sizeof w);
    w.out = scratch;
    w.size = sizeof scratch;
    w.width = l->width;
    w.max_lines = 1000;
    scratch[0] = '\0';
    if (text[0] == '\0' && (!l->with_title || title[0] == '\0')) {
        return 0;
    }
    if (l->with_title) {
        ce_wrap(&w, title);
        ce_newline(&w);
        ce_newline(&w);
        ce_newline(&w);
        ce_newline(&w);
    }
    ce_wrap(&w, text);
    return w.used == 0 ? 0 : w.lines + 1;
}

/* Words in `text`: runs of characters between spaces, tabs and line breaks. */
static int ce_word_count(const char *text) {
    int words = 0;
    int inside = 0;
    for (; *text != '\0'; ++text) {
        int space = *text == ' ' || *text == '\t' || *text == '\r' || *text == '\n';
        if (!space && !inside) {
            ++words;
        }
        inside = !space;
    }
    return words;
}

/* Characters as the panel shows them: the player's line breaks are not
   characters (Windows stores each as CR LF). */
static int ce_char_count(const char *text) {
    int n = 0;
    for (; *text != '\0'; ++text) {
        if (*text != '\r' && *text != '\n') {
            ++n;
        }
    }
    return n;
}

/* The popup text laid out with `l`: the title on the first line (when it
   leads the text), then (as every stock event does) three empty lines and
   the event's text, then the outcome lines.  Returns 0 when it does not fit
   the game's panel. */
static int ce_compose_in_once(const ce_adapter *a, const ce_layout *l, const char *title,
                              const ce_event *e, const ce_result *r, char *out, int size);

/* As ce_compose_in_once; when the refusals' reasons do not fit the panel,
   again with the count alone, before a caller falls back to no outcome
   lines at all. */
static int ce_compose_in(const ce_adapter *a, const ce_layout *l, const char *title,
                         const ce_event *e, const ce_result *r, char *out, int size) {
    int fits = ce_compose_in_once(a, l, title, e, r, out, size);
    if (!fits && r != NULL && r->refused > 0 && ce_compose_reasons) {
        ce_compose_reasons = 0;
        fits = ce_compose_in_once(a, l, title, e, r, out, size);
        ce_compose_reasons = 1;
    }
    return fits;
}

/* ONE popup (the owner, 2026-11-14, as a library event's cg_op_lead): the label of the choice just picked, set by
   ce_choice_resolve while it composes a simple question's result in the same popup -- its own first line after the
   title, then a blank line, then the result. */
static const char *ce_compose_lead;

/* THE OWNER (2026-11-23): "ANYTHING FLAVOR OR NO EFFECT outcome in an island event MUST HAVE (no effect) at the
   end."  Set while an event's outcome is composed (a plain event delivered -- never a notice --, a question's result,
   and the tallest result it is sized by): an outcome whose event changes nothing (ce_has_effects) ends with the line
   "(no effect)" after its words, as the branching engine's (story_graph.inc cg_no_effect_mark). */
static int ce_compose_outcome;
static int ce_has_effects(const ce_event *e);
static int ce_game_of(const ce_adapter *a);

/* Whether `text` ends with "(no effect)" (any case, its parentheses written \( \) or not; spaces, line breaks and a
   full stop after it allowed): it is never said twice. */
static int ce_ends_no_effect(const char *text) {
    static const char want[] = "(no effect)";
    int n = lstrlenA(text), k = (int)sizeof want - 1;
    while (n > 0 && (text[n - 1] == ' ' || text[n - 1] == '\n' || text[n - 1] == '\r' || text[n - 1] == '\t'
                     || text[n - 1] == '.')) {
        --n;
    }
    while (k > 0 && n > 0) {
        char c = text[n - 1];
        if (c == '\\') {
            --n;                       /* an escape before a parenthesis */
            continue;
        }
        if (c >= 'A' && c <= 'Z') {
            c = (char)(c - 'A' + 'a');
        }
        if (c != want[k - 1]) {
            return 0;
        }
        --n;
        --k;
    }
    return k == 0;
}

/* The Heathens' own event (ce_heathens_only): what it would have done to the village, told as the Heathens' village's
   ("the Isolans' village" with Guardians of Isola Rewrite), each line ending "(no effect)" (the owner, 2026-11-23).
   0 when a line was written (the outcome lines' blank line is then made), else 1. */
static int cg_guardians_on(void);
static void ce_heathens_line(ce_writer *w, int *first, char *line, int cap, const char *stem, const char *words,
                             int amount) {
    if (*first) {
        ce_newline(w);
        *first = 0;
    }
    if (amount >= 0) {
        ce_tr_printf(line, cap, stem, words, amount);
    } else {
        ce_tr_done(line, cap, stem, words, words);
    }
    ce_line(w, line);
}

static int ce_heathens_lines(const ce_adapter *a, const ce_event *e, ce_writer *w, char *line, int cap) {
    /* [food 0 / tech 1][Isolans][gain 0 / loss 1 / all 2] */
    static const char *const WORDS[2][2][3] = {
        { { "The Heathens' village gains %d food. (no effect)", "The Heathens' village loses %d food. (no effect)",
            "The Heathens' village loses all its food. (no effect)" },
          { "The Isolans' village gains %d food. (no effect)", "The Isolans' village loses %d food. (no effect)",
            "The Isolans' village loses all its food. (no effect)" } },
        { { "The Heathens' village gains %d tech points. (no effect)",
            "The Heathens' village loses %d tech points. (no effect)",
            "The Heathens' village loses all its tech points. (no effect)" },
          { "The Isolans' village gains %d tech points. (no effect)",
            "The Isolans' village loses %d tech points. (no effect)",
            "The Isolans' village loses all its tech points. (no effect)" } } };
    static const char *const KEYS[2][2][3] = {
        { { "vvfp.story/story_custom.ce_heathens_lines.s0", "vvfp.story/story_custom.ce_heathens_lines.s1",
            "vvfp.story/story_custom.ce_heathens_lines.s2" },
          { "vvfp.story/story_custom.ce_heathens_lines.s3",
            "vvfp.story/story_custom.ce_heathens_lines.s4",
            "vvfp.story/story_custom.ce_heathens_lines.s5" } },
        { { "vvfp.story/story_custom.ce_heathens_lines.s6", "vvfp.story/story_custom.ce_heathens_lines.s7",
            "vvfp.story/story_custom.ce_heathens_lines.s8" },
          { "vvfp.story/story_custom.ce_heathens_lines.s9",
            "vvfp.story/story_custom.ce_heathens_lines.s10",
            "vvfp.story/story_custom.ce_heathens_lines.s11" } } };
    int isolans = cg_guardians_on() != 0, first = 1, k;
    for (k = 0; k < 2; ++k) {
        int op = k == 0 ? e->food_op : e->tech_op, amount = k == 0 ? e->food_amount : e->tech_amount;
        int which = op == CE_AMOUNT_ZERO ? 2 : op == CE_AMOUNT_SUBTRACT ? 1 : 0;
        if (op == CE_AMOUNT_NONE || !(a->caps & (k == 0 ? CAP_FOOD : CAP_TECH))) {
            continue;
        }
        ce_heathens_line(w, &first, line, cap, KEYS[k][isolans][which], WORDS[k][isolans][which],
                         which == 2 ? -1 : amount);
    }
    if (((a->caps & CAP_REFILL) && e->refill) || ((a->caps & CAP_VILLAGE) && e->village != 0)
        || ((a->caps & CAP_VALUES) && e->value_count > 0) || ((a->caps & CAP_PUZZLES) && e->puzzle_count > 0)) {
        ce_heathens_line(w, &first, line, cap, isolans ? "vvfp.story/story_custom.ce_heathens_lines.s12"
                                                       : "vvfp.story/story_custom.ce_heathens_lines.s13",
                         isolans ? "The Isolans' village's buildings and stores change. (no effect)"
                                 : "The Heathens' village's buildings and stores change. (no effect)", -1);
    }
    return first;
}

static int ce_compose_in_once(const ce_adapter *a, const ce_layout *l, const char *title,
                              const ce_event *e, const ce_result *r, char *out, int size) {
    ce_writer w;
    char line[160];
    memset(&w, 0, sizeof w);
    w.out = out;
    w.size = size;
    w.width = l->width;
    /* With Scrolling Popups every popup scrolls (the owner, 2026-11-16): the text is as tall as it is, limited only
       by the bytes `out` holds; without it the panel's lines, as before. */
    w.max_lines = cg_scrolls() ? 0x7FFFFFFF : l->lines - 1;
    out[0] = '\0';
    if (l->check_title && lstrlenA(title) > a->title_width) {
        return 0;                      /* the title is one line */
    }
    if (l->with_title) {
        /* As every stock event: the title, then four line breaks. */
        ce_wrap(&w, title);
        ce_newline(&w);
        ce_newline(&w);
        ce_newline(&w);
        ce_newline(&w);
    }
    if (ce_compose_lead != NULL && ce_compose_lead[0] != '\0') {
        ce_wrap(&w, ce_compose_lead);
        ce_newline(&w);
        ce_newline(&w);
    }
    ce_wrap(&w, e->text);
    if (r != NULL) {
        /* The outcome lines, after a blank line, as the stock events print
           theirs. */
        int first = 1;
        if (r->heathens_only) {
            first = ce_heathens_lines(a, e, &w, line, sizeof line);
        }
        if (e->food_op != CE_AMOUNT_NONE && (a->caps & CAP_FOOD) && r->food_after != r->food_before) {
            int delta = r->food_after - r->food_before;
            ce_newline(&w);
            first = 0;
            ce_amount_line(line, sizeof line, a, delta < 0 ? 1 : 0, delta < 0 ? a->food_loss : a->food_gain,
                           delta < 0 ? -delta : delta);
            ce_line(&w, line);
        }
        if (e->tech_op != CE_AMOUNT_NONE && (a->caps & CAP_TECH) && r->tech_after != r->tech_before) {
            int delta = r->tech_after - r->tech_before;
            if (first) {
                ce_newline(&w);
                first = 0;
            }
            ce_amount_line(line, sizeof line, a, delta < 0 ? 3 : 2, delta < 0 ? a->tech_loss : a->tech_gain,
                           delta < 0 ? -delta : delta);
            ce_line(&w, line);
        }
        if ((r->no_room_spawns > 0 || r->no_room_babies > 0 || r->no_room_revives > 0
             || r->skipped > 0 || r->refused > 0)
            && first) {
            ce_newline(&w);
        }
        if (r->no_room_spawns > 0 || r->no_room_babies > 0) {
            ce_tr_printf(line, sizeof line, "vvfp.story/story_custom.ce_compose_in_once.s0",
                         "The village had no room for %d of the new villagers.", r->no_room_spawns + r->no_room_babies);
            ce_line(&w, line);
        }
        if (r->no_room_revives > 0) {
            ce_tr_printf(line, sizeof line, "vvfp.story/story_custom.ce_compose_in_once.s1",
                         "The village had no room for %d of the villagers brought back.", r->no_room_revives);
            ce_line(&w, line);
        }
        if (r->skipped > 0) {
            ce_tr_printf(line, sizeof line, "vvfp.story/story_custom.ce_compose_in_once.s2",
                         "%d of the chosen villagers were no longer here.", r->skipped);
            ce_line(&w, line);
            /* The owner (2026-11-09): changes that need a villager, with nobody to apply them to, are
               skipped and the popup says so; everything else in the event still happens. */
            ce_tr_done(line, sizeof line, "vvfp.story/story_custom.ce_compose_in_once.s5",
                       "Their changes were skipped: there was nobody to apply them to.",
                       "Their changes were skipped: there was nobody to apply them to.");
            ce_line(&w, line);
        }
        if (r->refused > 0) {
            /* What the game's own rules did not allow -- and, while the popup
               has room, why (ce_why_line). */
            char reasons[CE_WHY_COUNT * 72 + 48];
            if (!ce_compose_reasons || !ce_why_line(r, reasons)) {
                if (r->refused == 1) {
                    ce_tr_done(reasons, sizeof reasons, "vvfp.story/story_custom.ce_compose_in_once.s3",
                               "1 change could not be made.", "1 change could not be made.");
                } else {
                    ce_tr_printf(reasons, sizeof reasons, "vvfp.story/story_custom.ce_compose_in_once.s4",
                                 "%d changes could not be made.", r->refused);
                }
            }
            ce_line(&w, reasons);
        }
    }
    if (ce_compose_outcome && !ce_has_effects(e) && !ce_ends_no_effect(e->text)) {
        /* the owner (2026-11-23): an outcome that changes nothing says so, last, after a blank line as the outcome
           lines are.  Whatever `r` is: an event that changes nothing has no outcome lines, so the text checked when
           it is queued (r NULL, ce_refusal / ce_result_refusal, which set ce_compose_outcome too) is the text it
           shows, line for line -- it always fits, and the fallback without outcome lines keeps it as well (Codex,
           #853). */
        ce_newline(&w);
        ce_tr_done(line, sizeof line, "vvfp.story/story_custom.ce_compose_in_once.s6", "(no effect)",
                   "(no effect)");
        if (ce_game_of(a) <= 2 && GetModuleHandleW(L"VVFP Unicode Text.dll") == NULL
            && GetModuleHandleW(L"VVFP Unicode Font.dll") == NULL) {
            /* A New Home and The Lost Children draw ( ) only through the Unicode Text companion: "-" without it,
               as the branching engine's glyph fallback (story_graph.inc cg_glyph_fallback) */
            char *c;
            for (c = line; *c != '\0'; ++c) {
                if (*c == '(' || *c == ')') {
                    *c = '-';
                }
            }
        }
        ce_line(&w, line);
    }
    return !w.overflow;
}

/* The plain popup text. */
static int ce_compose(const ce_adapter *a, const ce_event *e, const ce_result *r,
                      char *out, int size) {
    ce_layout l = ce_plain_layout(a);
    return ce_compose_in(a, &l, e->title, e, r, out, size);
}

/* ---- Record writes the adapters share ------------------------------------ */

/* This villager's own parents, on the record (VV2-VV5): the names (blank =
   no change) and heads / bodies (CE_KEEP = no change, else within the
   game's own ranges) the game itself writes once at birth and only the
   Details portrait and the patcher's logs read.  A name longer than the
   game's `room` refuses the whole change before anything is written. */
static int ce_set_record_parents(unsigned char *r, unsigned int father_name, unsigned int mother_name,
                                 int name_bytes, int room, unsigned int father_head,
                                 unsigned int father_body, unsigned int mother_head,
                                 unsigned int mother_body, int heads, int bodies, const ce_change *c) {
    if (r == NULL) {
        return 0;
    }
    if ((c->father_head != CE_KEEP && (c->father_head < 0 || c->father_head >= heads))
        || (c->mother_head != CE_KEEP && (c->mother_head < 0 || c->mother_head >= heads))
        || (c->father_body != CE_KEEP && (c->father_body < 0 || c->father_body >= bodies))
        || (c->mother_body != CE_KEEP && (c->mother_body < 0 || c->mother_body >= bodies))
        || lstrlenA(c->father_name) > room || lstrlenA(c->mother_name) > room) {
        return 0;
    }
    /* "Unknown": no parent, as a founder's record has none -- the name field
       empty (what every reader takes as no parent) and the looks 0. */
    if (c->father_kind == CE_PARENT_UNKNOWN) {
        memset(r + father_name, 0, (size_t)name_bytes);
        *(int *)(r + father_head) = 0;
        *(int *)(r + father_body) = 0;
    }
    if (c->mother_kind == CE_PARENT_UNKNOWN) {
        memset(r + mother_name, 0, (size_t)name_bytes);
        *(int *)(r + mother_head) = 0;
        *(int *)(r + mother_body) = 0;
    }
    /* Both names were measured against the room above, so neither write is
       refused part-way through the change. */
    if (c->father_name[0] != '\0') {
        (void)ce_write_name(r + father_name, name_bytes, c->father_name);
    }
    if (c->mother_name[0] != '\0') {
        (void)ce_write_name(r + mother_name, name_bytes, c->mother_name);
    }
    if (c->father_head != CE_KEEP) *(int *)(r + father_head) = c->father_head;
    if (c->father_body != CE_KEEP) *(int *)(r + father_body) = c->father_body;
    if (c->mother_head != CE_KEEP) *(int *)(r + mother_head) = c->mother_head;
    if (c->mother_body != CE_KEEP) *(int *)(r + mother_body) = c->mother_body;
    return 1;
}

/* A new villager's details, written over what the game's own creator chose:
   the name, head and body, the likes and dislikes (replaced as a whole when
   any is given), and the skills -- the fields the Origins upgrades of the
   same game already write. */
static void ce_apply_spawn_record(const ce_adapter *a, unsigned char *r, const ce_spawn *s) {
    int i;
    if (r == NULL) {
        return;
    }
    if ((a->caps & CAP_SPAWN_NAME) && s->name[0] != '\0') {
        /* The delivery refused any name longer than name_room before the
           game made this villager, so this write is never refused. */
        (void)ce_write_name(r + a->off_name, a->name_room + 1, s->name);
    }
    if ((a->caps & CAP_APPEARANCE) && s->head != CE_KEEP && s->head >= 0 && s->head < a->head_count) {
        *(int *)(r + a->off_head) = s->head;
    }
    if ((a->caps & CAP_APPEARANCE) && s->body != CE_KEEP && s->body >= 0 && s->body < a->body_count) {
        *(int *)(r + a->off_body) = s->body;
    }
    if ((a->caps & CAP_PREFS) && s->prefs_set) {
        int *likes = (int *)(r + a->off_likes);
        int *dislikes = (int *)(r + a->off_dislikes);
        for (i = 0; i < a->pref_slots; ++i) {
            likes[i] = -1;
            dislikes[i] = -1;
        }
        for (i = 0; i < CE_SPAWN_PREFS; ++i) {
            if (ce_valid_pref(a, s->likes[i])) {
                ce_pref_add(likes, a->pref_slots, s->likes[i]);
            }
            if (ce_valid_pref(a, s->dislikes[i]) && s->dislikes[i] != s->likes[0]
                && s->dislikes[i] != s->likes[1] && s->dislikes[i] != s->likes[2]) {
                ce_pref_add(dislikes, a->pref_slots, s->dislikes[i]);
            }
        }
    }
    if (a->caps & CAP_SKILLS) {
        for (i = 0; i < a->skill_count && i < CE_SKILLS; ++i) {
            if (s->skills[i] != CE_KEEP) {
                ce_set_skill(a, r, i, s->skills[i]);
            }
        }
    }
}

/* ---- Applying ---------------------------------------------------------- */

static void ce_amount(int op, int amount, int current, int *out) {
    long long value = current;
    if (op == CE_AMOUNT_ADD) {
        value += amount;
    } else if (op == CE_AMOUNT_SUBTRACT) {
        value -= amount;
    } else if (op == CE_AMOUNT_ZERO) {
        value = 0;
    }
    if (value < 0) {
        value = 0;
    }
    if (value > CE_MAX_AMOUNT) {
        value = CE_MAX_AMOUNT;
    }
    *out = (int)value;
}

/* 1 while a purchase's price is given back (story_pick_log.inc pl_give_back): the village's own points coming back
   are not points gathered, so no lifetime total counts them. */
static int ce_refunding;

/* A lifetime total (food or tech gathered) the stock adders count a gain
   into: the gain added, the total held at CE_MAX_AMOUNT so it never wraps. */
static void ce_count_gain(int *total, int gain) {
    long long value = (long long)*total + gain;
    if (ce_refunding) {
        return;
    }
    if (value > CE_MAX_AMOUNT) {
        value = *total > CE_MAX_AMOUNT ? *total : CE_MAX_AMOUNT;
    }
    *total = (int)value;
}

/* Apply `e` to the village.  Runs on the game's own thread, inside the
   game's island-event construction, where the stock events make their own
   changes. */
/* "VVFP Cause of Death.dll" logs every disappearance in the Deaths log
   ("Disappeared in a custom island event"); this event's own "Disappears"
   is the one it cannot see for itself, so it is told, after the villager
   has gone (the record still holds them).  Absent (its row off): nothing. */
static void ce_tell_cause_of_death(int game, int index) {
    typedef void (__stdcall *vanished_fn)(int, int);
    HMODULE module = GetModuleHandleA("VVFP Cause of Death.dll");
    vanished_fn vanished = module != NULL
        ? (vanished_fn)GetProcAddress(module, "VvfpCauseVanished") : NULL;
    if (vanished != NULL) {
        vanished(game, index);
    }
}

/* ...and its "Dies" (and health 0, and a new villager made with health 0):
   the game's own death, which the logs could not tell from a stock island
   event's ("Unknown causes"), so it is told, right after the kill (the
   record holds the body), and the Death record says "Died in a custom island
   event".  Never written into the game: the later games' grave keeps their
   own words.  Absent (its row off): nothing. */
static void ce_tell_killed(int game, int index) {
    typedef void (__stdcall *killed_fn)(int, int);
    HMODULE module = GetModuleHandleA("VVFP Cause of Death.dll");
    killed_fn killed = module != NULL
        ? (killed_fn)GetProcAddress(module, "VvfpCauseKilled") : NULL;
    if (killed != NULL) {
        killed(game, index);
    }
}

/* ...and its new villagers, which are not births: each gets an "Arrived"
   record, "Custom Island Event", in the Births and Conceptions log
   (cod_arrivals.inc).  Told right after the game's creator made them, in the
   same frame.  Absent (its row off): nothing. */
/* A new villager's chosen parents as a ce_change the adapters' set_parents
   take (only the parents' fields are read). */
static void ce_spawn_parents(const ce_spawn *s, ce_change *c) {
    memset(c, 0, sizeof *c);
    c->index = -1;
    c->father = -1;
    c->parents_set = s->parents_set;
    lstrcpynA(c->father_name, s->father_name, CE_NAME_BYTES);
    lstrcpynA(c->mother_name, s->mother_name, CE_NAME_BYTES);
    c->father_head = s->father_head;
    c->father_body = s->father_body;
    c->mother_head = s->mother_head;
    c->mother_body = s->mother_body;
    c->father_kind = s->father_kind;
    c->mother_kind = s->mother_kind;
    c->father_record = s->father_record;
    c->mother_record = s->mother_record;
    c->head = c->body = CE_KEEP;
    c->mask = c->status = c->behaviour = c->faith = c->health = CE_KEEP;
}

/* A parent who is known: a name with both looks (0 is a real head and body). */
static int ce_parent_known(const char *name, int head, int body) {
    return name[0] != '\0' && head != CE_KEEP && body != CE_KEEP;
}

/* The new villager's parents as the Births and Conceptions log's Arrived
   record prints them -- the "Parents:" block every Village History and
   Population record has (population_export.c), which the Family Tree and
   the Matchmaker read: each known parent, father first.  "" when neither
   is known. */
static void ce_parents_block(const ce_spawn *s, char *out, int size) {
    char line[160];
    out[0] = '\0';
    if (s == NULL || !s->parents_set || (!ce_parent_known(s->father_name, s->father_head, s->father_body)
                            && !ce_parent_known(s->mother_name, s->mother_head, s->mother_body))) {
        return;
    }
    lstrcpynA(out, "  Parents:\n", size);
    if (ce_parent_known(s->father_name, s->father_head, s->father_body)) {
        wsprintfA(line, "    Father: %s\n      Head: %d\n      Body: %d\n", s->father_name, s->father_head,
                  s->father_body);
        if (lstrlenA(out) + lstrlenA(line) < size) lstrcatA(out, line);
    }
    if (ce_parent_known(s->mother_name, s->mother_head, s->mother_body)) {
        wsprintfA(line, "    Mother: %s\n      Head: %d\n      Body: %d\n", s->mother_name, s->mother_head,
                  s->mother_body);
        if (lstrlenA(out) + lstrlenA(line) < size) lstrcatA(out, line);
    }
}

#ifdef VVFP_TEST
static char test_arrival_parents[CE_MAX_SPAWN_GROUPS * 4][256];   /* TEST build: the last blocks told */
static int test_arrival_told;
#endif

/* The "How:" of a new villager's Arrived record: a Custom Island Event's, or what made them instead (Revive
   Buried/Disappeared Villagers says "Returned from the dead" while it makes its villager, story_revive.inc). */
#define CE_ARRIVAL_HOW "Custom Island Event"
static const char *ce_arrival_how = CE_ARRIVAL_HOW;

static void ce_tell_arrival(int game, int index, const ce_spawn *s) {
    typedef void (__stdcall *arrived_fn)(int, int, const char *);
    typedef void (__stdcall *parents_fn)(int, int, const char *);
    char block[256];
    HMODULE module = GetModuleHandleA("VVFP Cause of Death.dll");
    arrived_fn arrived = module != NULL
        ? (arrived_fn)GetProcAddress(module, "VvfpCauseArrivedBy") : NULL;
    parents_fn parents = module != NULL
        ? (parents_fn)GetProcAddress(module, "VvfpCauseArrivedParents") : NULL;
    ce_parents_block(s, block, (int)sizeof block);
#ifdef VVFP_TEST
    if (test_arrival_told < (int)(sizeof test_arrival_parents / sizeof test_arrival_parents[0])) {
        lstrcpynA(test_arrival_parents[test_arrival_told++], block, 256);
    }
#endif
    if (arrived != NULL) {
        arrived(game, index, ce_arrival_how);
    }
    if (parents != NULL && block[0] != '\0') {
        parents(game, index, block);
    }
}

/* Did the event change this villager's age or a skill (as a custom title keeps
   them: the skills as the corrupted-skill reset leaves them)? */
static int ce_age_or_skills_changed(int game, const unsigned char *record, const vv_title_looks *before) {
    vv_title_looks now;
    int k;
    story_title_looks(game, record, &now);
    if (now.age != before->age) {
        return 1;
    }
    for (k = 0; k < VV_TITLE_SKILLS; ++k) {
        if (vv_title_skill_normalised(now.skills[k], story_title_skills_float(game))
            != vv_title_skill_normalised(before->skills[k], story_title_skills_float(game))) {
            return 1;
        }
    }
    return 0;
}

/* The owner (2026-11-23): "If only heathens or outsiders are involved in any island event ... Food and tech points
   gain loss to the heathen tribe = acceptable but flavor text only.  Our tribe doesnt get altered."  A Custom Island
   Event whose villagers (every change still for the villager it was queued for, `same`) are New Believers' Heathens
   alone -- "All Heathens", a pick of Heathens -- changes the Heathens' village, never the tribe: its food, tech
   points, refill, structures, amounts and puzzles are made nowhere, and the popup says so (ce_compose_in_once). */
static int ce_heathens_only(const ce_adapter *a, const ce_event *e, const unsigned char *same) {
    int i, heathens = 0;
    for (i = 0; i < e->change_count && i < CE_MAX_CHANGES; ++i) {
        const unsigned char *record;
        if (!same[i]) {
            continue;                  /* gone or replaced since, or a skeleton revived first (below) */
        }
        record = a->record(e->changes[i].index);
        if (record == NULL || !story_is_heathen(ce_role(a, record, NULL))) {
            return 0;                  /* a villager of the tribe is in it: its changes are the tribe's */
        }
        ++heathens;
    }
    /* Codex on #859: the skeletons this event brings back (before its villagers' changes) are in it too, by the
       faction they come back as -- the revive keeps it -- so a believer's skeleton revived is the tribe's own. */
    for (i = 0; (a->caps & CAP_REVIVE) && i < e->revive_count && i < CE_MAX_REVIVES; ++i) {
        const ce_revive *v = &e->revives[i];
        const unsigned char *record = v->index >= 0 && v->index < a->record_count ? a->record(v->index) : NULL;
        if (record == NULL || !a->skeleton(record) || ce_identity(a, record) != v->identity || v->health < 1
            || v->health > 100) {
            continue;                  /* not revived (ce_apply skips or refuses it) */
        }
        if (!story_is_heathen(ce_role(a, record, NULL))) {
            return 0;
        }
        ++heathens;
    }
    /* ... and the new villagers it makes: a newcomer joins the tribe unless the event makes them a Heathen. */
    for (i = 0; i < e->spawn_groups && i < CE_MAX_SPAWN_GROUPS; ++i) {
        if (e->spawns[i].count <= 0) {
            continue;
        }
        if (!((a->caps & CAP_SPAWN_FACTION) && e->spawns[i].faction == 1)) {
            return 0;
        }
        ++heathens;
    }
    return heathens > 0;
}

static void ce_apply(const ce_adapter *a, const ce_event *e, ce_result *r) {
    int i;
    int j;
    /* Who is still the villager the change was queued for, decided once
       before anything is changed: this event may itself change a target's
       appearance or likes, which would otherwise make it look like someone
       else to the pregnancies below. */
    unsigned char same[CE_MAX_CHANGES];
    unsigned char father_same[CE_MAX_CHANGES];
    for (i = 0; i < e->change_count && i < CE_MAX_CHANGES; ++i) {
        const ce_change *c = &e->changes[i];
        same[i] = ce_same_villager(a, c->index, c->fingerprint) != NULL;
        father_same[i] = c->father >= 0 && ce_same_villager(a, c->father, c->father_fingerprint) != NULL;
    }
    memset(r, 0, sizeof *r);
    r->food_before = r->food_after = (a->caps & CAP_FOOD) ? a->food() : 0;
    r->tech_before = r->tech_after = (a->caps & CAP_TECH) ? a->tech() : 0;
    r->heathens_only = ce_heathens_only(a, e, same);

    /* The village (the Heathens' own event: theirs, flavor only -- nothing of the tribe's food, tech points,
       refill, structures, amounts or puzzles is changed; ce_compose_in_once tells them). */
    if (!r->heathens_only && (a->caps & CAP_FOOD) && e->food_op != CE_AMOUNT_NONE) {
        a->change_food(e->food_op, e->food_amount);
    }
    if (!r->heathens_only && (a->caps & CAP_TECH) && e->tech_op != CE_AMOUNT_NONE) {
        a->change_tech(e->tech_op, e->tech_amount);
    }
    if (!r->heathens_only && (a->caps & CAP_REFILL) && e->refill) {
        a->refill();
    }
    if (!r->heathens_only && (a->caps & CAP_VILLAGE)) {
        for (i = 0; i < a->village_count && i < 32; ++i) {
            if ((e->village & (1u << i)) && !a->village(i)) {
                ce_refuse_as(r, CE_WHY_VILLAGE);
            }
        }
    }
    /* Amounts, after the refill so a chosen amount is what stays. */
    if (!r->heathens_only && (a->caps & CAP_VALUES)) {
        for (i = 0; i < e->value_count && i < CE_MAX_VALUES; ++i) {
            const ce_value *v = &e->values[i];
            if (v->which < 0 || v->which >= a->value_count || v->amount < a->values[v->which].min
                || v->amount > a->values[v->which].max || !a->value_set(v->which, v->amount)) {
                ce_refuse_as(r, CE_WHY_AMOUNT);
            }
        }
    }
    if (!r->heathens_only && (a->caps & CAP_PUZZLES)) {
        for (i = 0; i < e->puzzle_count && i < CE_MAX_PUZZLES; ++i) {
            const ce_puzzle *p = &e->puzzles[i];
            const ce_puzzle_def *d = p->which >= 0 && p->which < a->puzzle_count
                ? &a->puzzles[p->which] : NULL;
            if (d == NULL || (p->solved ? !d->can_solve : !d->can_unsolve)) {
                ce_refuse(r, CE_WHY_PUZZLE);
                continue;
            }
            /* Already so: nothing to write (a second completion would stamp
               a new solve time and run the puzzle's completion again). */
            if ((a->puzzle_solved(p->which) != 0) == (p->solved != 0)) {
                continue;
            }
            if (!a->puzzle_set(p->which, p->solved ? 1 : 0)) {
                ce_refuse_as(r, CE_WHY_PUZZLE);
            }
        }
    }

    /* Skeletons brought back, each while the record still holds the same
       dead villager (no room is needed: the body keeps its own record). */
    if (a->caps & CAP_REVIVE) {
        for (i = 0; i < e->revive_count && i < CE_MAX_REVIVES; ++i) {
            const ce_revive *v = &e->revives[i];
            unsigned char *record = v->index >= 0 && v->index < a->record_count ? a->record(v->index) : NULL;
            if (record == NULL || !a->skeleton(record) || ce_identity(a, record) != v->identity) {
                ++r->skipped;
                continue;
            }
            if (v->health < 1 || v->health > 100) {
                ce_refuse(r, CE_WHY_REVIVE);
                continue;
            }
            switch (a->revive(v->index, v->health, v->cure)) {
            case 1: ++r->revived; break;
            case -1: ++r->no_room_revives; break;
            default: ce_refuse_as(r, CE_WHY_REVIVE); break;
            }
        }
        /* A skeleton chosen in Villager changes is revived first (the owner,
           2026-10-06): its changes were not "the same villager" before the
           revive (a body is not a listed villager), so look again now. */
        for (i = 0; i < e->change_count && i < CE_MAX_CHANGES; ++i) {
            if (!same[i]) {
                same[i] = ce_same_villager(a, e->changes[i].index, e->changes[i].fingerprint) != NULL;
            }
        }
    }

    /* The villagers, in the order they were added.  A fate is final: a
       villager who dies or disappears gets nothing else. */
    for (i = 0; i < e->change_count && i < CE_MAX_CHANGES; ++i) {
        const ce_change *c = &e->changes[i];
        unsigned char *record = same[i] ? a->record(c->index) : NULL;
        vv_title_looks looks_before;
        if (record == NULL) {
            ++r->skipped;
            continue;
        }
        ++r->changed;
        /* Health 0 kills (the owner: "0 kills the villager"): the game's own
           death, exactly as "Dies". */
        if ((c->fate == CE_FATE_KILL || (c->fate == CE_FATE_NONE && c->health == 0)) && (a->caps & CAP_KILL)) {
            if (a->kill(c->index)) {
                ++r->died;
                ce_tell_killed(e->game, c->index);
            }
            continue;
        }
        if (c->fate == CE_FATE_VANISH && (a->caps & CAP_VANISH)) {
            if (a->vanish(c->index)) {
                ++r->vanished;
                ce_tell_cause_of_death(e->game, c->index);
            }
            continue;
        }
        story_title_looks(e->game, record, &looks_before);
        if (c->pref_op_count > 0) {
            unsigned int titled_as = story_title_identity(e->game, record);
            story_preferences_changing(e->game, 0);
            ce_apply_fields(a, record, c, r);
            story_preferences_changing(e->game, 1);
            /* A custom title is bound to the likes and dislikes too: it
               follows its villager through this change. */
            if ((a->caps & CAP_TITLE) && !titles_rebind(e->game, c->index, titled_as)) {
                ce_refuse(r, CE_WHY_TITLE);
            }
        } else {
            ce_apply_fields(a, record, c, r);
        }
        /* A lowered age or skill is a real change the patcher made: the
           title's stored looks follow it, or the next load would find nobody
           "no younger, no less skilled" and the title would go pending. */
        if ((a->caps & CAP_TITLE) && ce_age_or_skills_changed(e->game, record, &looks_before)
            && !titles_rebase(e->game, c->index)) {
            ce_refuse(r, CE_WHY_TITLE);
        }
        if ((a->caps & CAP_PARENTS) && c->parents_set) {
            if (!a->parents_supported()) {
                ce_refuse(r, CE_WHY_SHOW_PARENTS);
            } else {
                /* The parents' names are part of the identity the masks are kept by (The Lost Children, The
                   Tree of Life, New Believers): the stores are told, and the mask stays (story_common.inc). */
                story_identity_before(e->game, record, NULL);
                if (!a->set_parents(c->index, c)) {
                    ce_refuse_as(r, CE_WHY_PARENTS);
                }
                story_identity_after(e->game);
            }
        }
        if ((a->caps & CAP_SICK) && c->sick && !a->sicken(c->index)) {
            ce_refuse_as(r, CE_WHY_OTHER);
        }
        /* The faction or Heathen type first, then the faith: the faith the
           player chose wins over the one a conversion leaves. */
        if ((a->caps & CAP_STATUS) && c->status != CE_KEEP && !a->set_status(c->index, c->status)) {
            ce_refuse_as(r, CE_WHY_OTHER);
        }
        if ((a->caps & CAP_FAITH) && c->faith != CE_KEEP) {
            a->set_faith(c->index, c->faith);
        }
        if ((a->caps & CAP_MASK) && c->mask != CE_KEEP && !story_set_mask(e->game, record, c->mask)) {
            ce_refuse(r, CE_WHY_MASK);
        }
        if ((a->caps & CAP_TITLE) && c->title_op != CE_TITLE_KEEP
            && !titles_set(e->game, c->index, c->title_op == CE_TITLE_SET ? c->title : NULL)) {
            ce_refuse(r, CE_WHY_TITLE);
        }
        if ((a->caps & CAP_BEHAVIOUR) && c->behaviour != CE_KEEP
            && !(ce_site_job >= 0 && c->behaviour != ce_site_job && a->behave_at != NULL
                     ? a->behave_at(c->index, ce_site_job, c->behaviour)
                     : a->behave(c->index, c->behaviour))) {
            ce_refuse_as(r, CE_WHY_BEHAVIOUR);
        } else if (ce_site_job >= 0 && c->behaviour == ce_site_job) {
            ce_site_worker(a, e->game, c->index);
        }
        if (c->health != CE_KEEP && c->health >= 1 && c->health <= CE_HEALTH_MAX && a->set_health != NULL) {
            a->set_health(c->index, c->health);
        }
    }

    /* Pregnancies, then new villagers: each baby and each villager only
       while the game's own predicate says the village has room. */
    if (a->caps & CAP_PREGNANT) {
        for (i = 0; i < e->change_count && i < CE_MAX_CHANGES; ++i) {
            const ce_change *c = &e->changes[i];
            int father = -1;
            const unsigned char *mother = same[i] ? a->record(c->index) : NULL;
            const unsigned char *sire = father_same[i] ? a->record(c->father) : NULL;
            if (c->litter == 0 || c->fate != CE_FATE_NONE || c->health == 0 || mother == NULL || !a->listed(mother)) {
                continue;
            }
            if (c->litter == CE_LITTER_CANCEL) {
                /* "0 babies": no pregnancy (a pregnancy always delivers one
                   baby in every game, so this is the only way to 0). */
                if (!(a->caps & CAP_CANCEL) || !a->cancel(c->index)) {
                    ce_refuse_as(r, CE_WHY_NOT_EXPECTING);
                }
                continue;
            }
            if (c->litter < 1) {
                ce_refuse(r, CE_WHY_OTHER);
                continue;
            }
            if (*(const int *)(mother + a->off_pregnant) != 0) {
                /* Already expecting: the number of babies changes. */
                if (!(a->caps & CAP_RELITTER)) {
                    ce_refuse(r, CE_WHY_EXPECTING);
                } else {
                    r->conceived += a->relitter(c->index, c->litter > 3 ? 3 : c->litter, r);
                }
                continue;
            }
            if (sire != NULL && a->listed(sire)) {
                father = c->father;
            }
            r->conceived += a->conceive(c->index, c->litter > 3 ? 3 : c->litter, father, r);
        }
    }
    /* The unborn baby's father, on every carrier now expecting. */
    if (a->caps & CAP_UNBORN) {
        for (i = 0; i < e->change_count && i < CE_MAX_CHANGES; ++i) {
            const ce_change *c = &e->changes[i];
            const unsigned char *mother = same[i] ? a->record(c->index) : NULL;
            if (!c->unborn_set || c->fate != CE_FATE_NONE || c->health == 0) {
                continue;
            }
            if (mother == NULL || !a->listed(mother) || *(const int *)(mother + a->off_pregnant) == 0) {
                ce_refuse(r, CE_WHY_NOT_EXPECTING);
            } else if (!a->unborn(c->index, c)) {
                ce_refuse_as(r, CE_WHY_OTHER);
            }
        }
    }
    if (a->caps & CAP_SPAWN) {
        for (i = 0; i < e->spawn_groups && i < CE_MAX_SPAWN_GROUPS; ++i) {
            const ce_spawn *s = &e->spawns[i];
            /* A name longer than the game holds makes nobody (never a
               villager under a name cut short). */
            if ((a->caps & CAP_SPAWN_NAME) && lstrlenA(s->name) > a->name_room) {
                ce_refuse(r, CE_WHY_OTHER);
                continue;
            }
            for (j = 0; j < s->count; ++j) {
                /* Each game's spawn asks the game's own room predicate (and
                   for a free record) first and makes nobody without room. */
                int index = a->spawn(s);
                if (index < 0) {
                    r->no_room_spawns += s->count - j;
                    break;
                }
                ++r->born;
                ce_tell_arrival(e->game, index, s);
                /* The parents, where the game (or A New Home's Show Parents
                   sidecar) keeps a born villager's: the same writes as the
                   Villager changes' Parents. */
                if ((a->caps & CAP_PARENTS) && s->parents_set) {
                    ce_change parents;
                    ce_spawn_parents(s, &parents);
                    if (!a->parents_supported()) {
                        ce_refuse(r, CE_WHY_SHOW_PARENTS);
                    } else if (!a->set_parents(index, &parents)) {
                        ce_refuse_as(r, CE_WHY_PARENTS);
                    }
                }
                if ((a->caps & CAP_TITLE) && s->title[0] != '\0'
                    && !titles_set(e->game, index, s->title)) {
                    ce_refuse(r, CE_WHY_TITLE);
                }
                if ((a->caps & CAP_MASK) && s->mask != CE_KEEP) {
                    unsigned char *record = a->record(index);
                    if (record == NULL || !story_set_mask(e->game, record, s->mask)) {
                        ce_refuse(r, CE_WHY_MASK);
                    }
                }
                /* Health last: 0 is the game's own death, a skeleton that
                   keeps everything above. */
                if (s->health == 0 && (a->caps & CAP_KILL)) {
                    if (a->kill(index)) {
                        ++r->died;
                        ce_tell_killed(e->game, index);
                    }
                } else if (s->health >= 1 && s->health <= CE_HEALTH_MAX && a->set_health != NULL) {
                    a->set_health(index, s->health);
                }
            }
        }
    }
    if (a->caps & CAP_FOOD) {
        r->food_after = a->food();
    }
    if (a->caps & CAP_TECH) {
        r->tech_after = a->tech();
    }
}

/* Called by a game's delivery hook: if a custom event is armed for `game`,
   take it, apply it and write the popup text into `text` (`size` bytes).
   Returns 1 when the custom event was delivered (the caller must then NOT
   run the game's own event choice), 0 otherwise -- also when the armed
   event asks a question: that one is delivered by ce_choice_begin. */
static int ce_deliver(int game, char *text, int size) {
    const ce_adapter *a = ce_adapter_for(game);
    int notice;
    int first;
    int graph;
    int counted = 0;
    if (a == NULL || !ce_plain_pending(game) || ce_held(game, 1)) {
        return 0;
    }
    /* A page of a branching event from the library (story_graph.inc): its roles bound first; only the event's
       own first page is the island event, every other page a notice. */
    graph = cg_owns_armed(game);
    if (graph && !cg_prepare(game)) {
        return 0;
    }
    notice = graph ? !cg_counted_next() : ce_armed_is_notice;
    /* An empty village's event before its first island event: not counted,
       so that first one is still the game's visitor (story_empty_village.inc). */
    first = ce_dead_first == game || (!notice && ce_first_before == game);
    ce_dead_first = 0;
    ce_first_before = 0;
    ce_armed = 0;
    ce_armed_is_notice = 0;
    ce_dead_firing = 0;
    ce_notice_shown = notice ? game : 0;
    ++ce_custom_serial;
    if (ce_requeue_game == game) {
        ce_requeue_due = game;           /* the event it went ahead of comes next */
        ce_requeue_game = 0;
    }
    if (graph) {
        (void)cg_deliver(game, text, size, &counted);   /* its page (and, on its first, every effect) */
    } else {
        ce_apply(a, &ce_armed_event, &ce_last_result);
        ce_compose_outcome = !notice;  /* a notice (the time skip's, the faith notice) is no outcome */
        if (!ce_compose(a, &ce_armed_event, &ce_last_result, text, size)) {
            /* The outcome lines do not fit: the title and description were
               checked when the event was queued, so show those alone. */
            ce_compose(a, &ce_armed_event, NULL, text, size);
        }
        ce_compose_outcome = 0;
    }
    if (notice || first) {
        ce_uncount_notice(game);   /* the time skip's notice is not an island event */
    }
    STORY_COUNT(delivered);
    return 1;
}

/* ---- Queueing ---------------------------------------------------------- */

/* Why the changes of `e` cannot be made right now: new villagers or babies
   in a village the game's own predicate says is full.  NULL otherwise. */
static const char *ce_room_refusal(const ce_adapter *a, const ce_event *e) {
    int i;
    for (i = 0; i < e->spawn_groups; ++i) {
        if (e->spawns[i].count > 0 && !a->room()) {
            return "The village is full: there is no room for new villagers.";
        }
    }
    for (i = 0; i < e->change_count; ++i) {
        if (e->changes[i].litter > 0 && !a->room()) {
            return "The village is full: there is no room for babies.";
        }
    }
    return NULL;
}

/* Why `e` cannot be queued in `game` right now, or NULL.  The checks the
   dialogs make, repeated here because the village may have moved on while
   the dialogs were open. */
static const char *ce_refusal(int game, const ce_event *e) {
    const ce_adapter *a = ce_adapter_for(game);
    int fits;
    const char *reason;
    static char text[CE_LONG_BUF];
    if (a == NULL) {
        return "Custom Island Event is not available in this game.";
    }
    if (e->title[0] == '\0') {
        return "Give the event a title.";
    }
    if (!ce_text_ok(e->title, 0) || !ce_text_ok(e->text, 1)) {
        return "The title and description may use letters, numbers, spaces and . , ! ? : - ' only.";
    }
    reason = ce_text_cap_refusal(e->text, "description");
    if (reason != NULL) {
        return reason;
    }
    ce_compose_outcome = 1;            /* its "(no effect)" checked with it, as it is delivered (ce_deliver) */
    fits = ce_compose(a, e, NULL, text, sizeof text);
    ce_compose_outcome = 0;
    if (!fits) {
        return cg_scrolls() ? "The title must fit on one line. Shorten it."
                            : "The title must fit on one line and the description must fit the island event panel. "
                              "Shorten them, or install the Scrolling Popups patch: with it the popup scrolls and "
                              "the text can be practically unlimited.";
    }
    reason = a->arm_refusal();
    if (reason != NULL) {
        return reason;
    }
    return ce_room_refusal(a, e);
}

/* ---- Two-choice events ------------------------------------------------------

   ARMING.  A two-choice event is armed exactly as a plain one (ce_arm_with
   in story_custom_ui.inc): the same lock, no lapse with time, bound to the
   same save slot and reset generation.  ce_deliver leaves it alone.

   ASKING.  The game's delivery hook calls ce_choice_begin where it would
   call ce_deliver: the event is taken (so the lock is released as for a
   delivered event), the question popup's text is written and the two labels
   are ce_choice_label(game, 0 / 1).  Nothing in the village changes yet.

   ANSWERING.  When the player clicks a button the hook calls
   ce_choice_resolve(game, button, ...) on the game's own thread: one of
   that button's outcomes is rolled, weighted by the chances, through the
   game's own random routine (ce_adapter.rand_below); its changes are
   applied by ce_apply exactly as a plain event's are, and the result text
   (the outcome's text plus the usual outcome lines) is written for the
   game's result popup. */

/* 1 while ce_choice_refusal asks the adapter's arm_refusal: the event is a
   question (A New Home / The Lost Children then allow the first event). */
static int ce_refusal_for_choice;
/* 1 while a notice (the Time Skip's, the Faith popup) asks it: A New Home /
   The Lost Children keep a new village's first island event the game's own
   visitor for it.  A player's plain event is queued then too, and held until
   the two opening island events are over (ce_held). */
static int ce_refusal_for_notice;

#ifdef VVFP_TEST
static int test_choice_cap;        /* TEST build: every game may ask (the hooks are tested apart) */
static int test_roll = -1;         /* TEST build: the next roll, -1 = the real source */
static int test_rolls[64];         /* TEST build: the next rolls, in order, before test_roll */
static int test_roll_count;
static int test_roll_next;
static int test_roll_tail = -1;    /* TEST build: every roll after the list (-1 = the real source) */
#endif

/* Whether `game` can ask a question: its delivery hook is in place. */
static int ce_choice_available(const ce_adapter *a) {
#ifdef VVFP_TEST
    if (test_choice_cap) {
        return 1;
    }
#endif
    return (a->caps & CAP_CHOICE) != 0;
}

/* Whether `e` changes anything at all. */
static int ce_has_effects(const ce_event *e) {
    return e->food_op != CE_AMOUNT_NONE || e->tech_op != CE_AMOUNT_NONE || e->refill || e->village != 0
        || e->spawn_groups > 0 || e->change_count > 0 || e->value_count > 0 || e->puzzle_count > 0
        || e->revive_count > 0;
}

/* The game of adapter `a` (1..5), 0 when none. */
static int ce_game_of(const ce_adapter *a) {
    int g;
    for (g = 1; g <= 5; ++g) {
        if (ce_adapter_for(g) == a) {
            return g;
        }
    }
    return 0;
}

/* `label` measured as the game measures it in its story font (story_label_widths.h): a label may be wider than
   its button (the owner, 2026-11-13), the two buttons are one above the other, so only the screen limits it. */
static int ce_label_px(const ce_adapter *a, const char *label) {
    int g = ce_game_of(a), n = 0, total = 0;
    if (g == 0) {
        return 0;
    }
    for (; *label != '\0'; ++label, ++n) {
        unsigned char c = (unsigned char)*label;
        total += CE_LABEL_PX[g - 1][(c >= 32 && c < 127 ? c : 'A') - 32];
    }
    return n > 0 ? total + CE_LABEL_SPACING[g - 1] * (n - 1) : 0;
}

static int ce_label_max_px(const ce_adapter *a) {
    int g = ce_game_of(a);
    return g == 0 ? 0x7FFFFFFF : CE_LABEL_MAX_PX[g - 1];
}

/* Why `label` cannot be a button's label in this game, or NULL. */
/* The widest word of `label` (runs between spaces), measured as ce_label_px measures a label. */
static int ce_label_widest_word_px(const ce_adapter *a, const char *label) {
    static char word[CE_LABEL_STORE];
    int widest = 0, n;
    while (*label != '\0') {
        while (*label == ' ') {
            ++label;
        }
        for (n = 0; label[n] != '\0' && label[n] != ' ' && n < (int)sizeof word - 1; ++n) {
            word[n] = label[n];
        }
        word[n] = '\0';
        label += n;
        while (*label != '\0' && *label != ' ') {
            ++label;                    /* (never: a label is shorter than the buffer) */
        }
        if (n > 0 && ce_label_px(a, word) > widest) {
            widest = ce_label_px(a, word);
        }
    }
    return widest;
}

static const char *ce_label_refusal(const ce_adapter *a, const char *label) {
    static char reason[400];
    if (ce_word_count(label) == 0) {
        return "Give both buttons a label.";
    }
    if (!ce_text_ok(label, 0)) {
        return "A button label may use letters, numbers, spaces and . , ! ? : - ' only.";
    }
    if (cg_scrolls()) {
        /* With Scrolling Popups the question runs in ONE popup whose choice rows grow to as many lines as a label
           needs (native/shared/one_popup.h): only its length is free -- a single word wider than the screen cannot
           wrap (as src/vv_cie_graph.py checks a library event's labels). */
        if (lstrlenA(label) > ce_label_cap(a)) {
            wsprintfA(reason, "A button label is %d characters at most.", ce_label_cap(a));
            return reason;
        }
        if (ce_label_widest_word_px(a, label) > ce_label_max_px(a)) {
            return "A word in that button label is wider than the screen in this game. Shorten it.";
        }
        return NULL;
    }
    if (lstrlenA(label) > ce_label_cap(a)) {
        wsprintfA(reason, "A button label is %d characters at most in this game without the Scrolling Popups patch "
                          "(with it, labels can be practically unlimited).", ce_label_cap(a));
        return reason;
    }
    if (ce_label_px(a, label) > ce_label_max_px(a)) {
        return "That button label is wider than the screen in this game. Shorten it.";
    }
    return NULL;
}

/* Why `e` cannot be an outcome (its result text and changes) of an event
   titled `title`, or NULL. */
static const char *ce_result_refusal(const ce_adapter *a, const ce_event *e, const char *title) {
    static char text[CE_LONG_BUF];
    ce_layout l = ce_result_layout(a);
    const char *why;
    int fits;
    if (ce_word_count(e->text) == 0) {
        return "Give each outcome a result text.";
    }
    if (!ce_text_ok(e->text, 1)) {
        return "The result text may use letters, numbers, spaces and . , ! ? : - ' only.";
    }
    why = ce_text_cap_refusal(e->text, "result text");
    if (why != NULL) {
        return why;
    }
    ce_compose_outcome = 1;            /* its "(no effect)" checked with it, as it is shown (ce_choice_resolve) */
    fits = ce_compose_in(a, &l, title, e, NULL, text, sizeof text);
    ce_compose_outcome = 0;
    if (!fits) {
        return "The result text must fit the island event panel. Shorten it, or install the Scrolling Popups "
               "patch: with it the popup scrolls and the text can be practically unlimited.";
    }
    return ce_room_refusal(a, e);
}

/* Why outcome `o` cannot be part of an event titled `title`, or NULL. */
static const char *ce_outcome_refusal(const ce_adapter *a, const ce_outcome *o, const char *title) {
    if (o->chance < 1 || o->chance > CE_MAX_CHANCE) {
        return "Each outcome's chance is 1 to 100.";
    }
    return ce_result_refusal(a, &o->effects, title);
}

/* Why the two buttons of `c` (labels and outcomes) cannot be queued with an
   event titled `title`, or NULL; the reason names the button and outcome. */
static const char *ce_buttons_refusal(const ce_adapter *a, const ce_choice *c, const char *title) {
    static const char *const BUTTON[2] = { "First button", "Second button" };
    static char reason[400];
    const char *why;
    int b;
    int k;
    for (b = 0; b < 2; ++b) {
        why = ce_label_refusal(a, c->labels[b]);
        if (why != NULL) {
            wsprintfA(reason, "%s: %s", BUTTON[b], why);
            return reason;
        }
        if (c->outcome_count[b] < 1 || c->outcome_count[b] > CE_MAX_OUTCOMES) {
            wsprintfA(reason, "%s: give it one to %d outcomes.", BUTTON[b], CE_MAX_OUTCOMES);
            return reason;
        }
        for (k = 0; k < c->outcome_count[b]; ++k) {
            why = ce_outcome_refusal(a, &c->outcomes[b][k], title);
            if (why != NULL) {
                wsprintfA(reason, "%s, outcome %d: %s", BUTTON[b], k + 1, why);
                return reason;
            }
        }
    }
    return NULL;
}

/* Why the two-choice event (`e`: the title and the question; `c`: the
   buttons) cannot be queued in `game` right now, or NULL.  A choice that is
   not enabled is a plain event (ce_refusal). */
static const char *ce_choice_refusal(int game, const ce_event *e, const ce_choice *c) {
    const ce_adapter *a = ce_adapter_for(game);
    const char *why;
    static char text[CE_LONG_BUF];
    if (a == NULL || !c->enabled) {
        return ce_refusal(game, e);
    }
    if (!ce_choice_available(a)) {
        return "This game can not ask a question with two choices yet.";
    }
    if (e->title[0] == '\0') {
        return "Give the event a title.";
    }
    if (!ce_text_ok(e->title, 0) || !ce_text_ok(e->text, 1)) {
        return "The title and question may use letters, numbers, spaces and . , ! ? : - ' only.";
    }
    why = ce_text_cap_refusal(e->text, "question");
    if (why != NULL) {
        return why;
    }
    {
        ce_layout l = ce_question_layout(a);
        if (!ce_compose_in(a, &l, e->title, e, NULL, text, sizeof text)) {
            return cg_scrolls() ? "The title must fit on one line. Shorten it."
                                : "The title must fit on one line and the question must fit the island event panel. "
                                  "Shorten them, or install the Scrolling Popups patch: with it the popup scrolls "
                                  "and the text can be practically unlimited.";
        }
    }
    if (ce_has_effects(e)) {
        return "With a question, every change belongs to an outcome. Remove the event's own "
               "changes, or untick \"Ask a question with two choices\".";
    }
    /* A New Home's and The Lost Children's first island event is always
       their two-choice family, which is the one a question is shown by:
       their arm_refusal lets a question be queued before it (owner,
       2026-10-02); since v1.35.73 it is asked only after the village's two
       opening island events (ce_held). */
    ce_refusal_for_choice = 1;
    why = a->arm_refusal();
    ce_refusal_for_choice = 0;
    if (why != NULL) {
        return why;
    }
    return ce_buttons_refusal(a, c, e->title);
}

/* The outcome a roll picks: `roll` is 0..(the chances' sum - 1); outcome i
   takes chances[i] of those values, in order. */
static int ce_roll_index(const int *chances, int count, int roll) {
    int i;
    for (i = 0; i < count - 1; ++i) {
        if (roll < chances[i]) {
            return i;
        }
        roll -= chances[i];
    }
    return count - 1;
}

/* The companion's own generator, for a game whose hook names no random
   routine: xorshift32, seeded once from the clock. */
static unsigned int ce_rng;

/* A random number 0..n-1: the game's own routine when the adapter names
   one.  One outcome is never rolled for (the game's own random sequence is
   left exactly as it was). */
static int ce_random_below(const ce_adapter *a, int n) {
    int r;
    if (n <= 1) {
        return 0;
    }
#ifdef VVFP_TEST
    if (test_roll_next < test_roll_count) {
        r = test_rolls[test_roll_next++] % n;
        return r < 0 ? r + n : r;
    }
    if (test_roll >= 0) {
        r = test_roll;
        test_roll = -1;
        return r % n;
    }
    if (test_roll_tail >= 0) {
        return test_roll_tail % n;
    }
#endif
    if (a->rand_below != NULL) {
        r = a->rand_below(n) % n;
        return r < 0 ? r + n : r;
    }
    if (ce_rng == 0) {
        ce_rng = (GetTickCount() * 2654435761u) ^ 0xA5A5A5A5u;
        if (ce_rng == 0) {
            ce_rng = 1;
        }
    }
    ce_rng ^= ce_rng << 13;
    ce_rng ^= ce_rng >> 17;
    ce_rng ^= ce_rng << 5;
    return (int)((ce_rng >> 8) % (unsigned int)n);
}

/* Remember the choices of the event being armed for `game` (NULL or not
   enabled: a plain event), never in the store a question still on screen
   is waiting in. */
static void ce_store_choice(int game, const ce_choice *c) {
    int b;
    int k;
    ce_armed_is_choice = c != NULL && c->enabled;
    if (!ce_armed_is_choice) {
        return;
    }
    ce_armed_store = ce_asked && ce_asked_store == 0 ? 1 : 0;
    ce_choice_store[ce_armed_store] = *c;
    for (b = 0; b < 2; ++b) {
        for (k = 0; k < CE_MAX_OUTCOMES; ++k) {
            ce_choice_store[ce_armed_store].outcomes[b][k].effects.game = game;
        }
    }
    {
        /* The picked villager's identity as the event is queued. */
        ce_choice *stored = &ce_choice_store[ce_armed_store];
        const ce_adapter *a = ce_adapter_for(game);
        unsigned char *record = NULL;
        if (a != NULL && stored->featured_record > 0) {
            record = a->record(stored->featured_record - 1);
        }
        if (record != NULL && a->listed(record)) {
            stored->featured_identity = ce_identity(a, record);
        } else {
            stored->featured_record = 0;
            stored->featured_identity = 0;
        }
    }
}

/* The choice of `game` being delivered: the armed one, or the asked one. */
static const ce_choice *ce_choice_current(int game) {
    if (ce_choice_pending(game)) {
        return &ce_choice_store[ce_armed_store];
    }
    if (ce_asked && ce_asked_game == game) {
        return &ce_choice_store[ce_asked_store];
    }
    return NULL;
}

/* A villager the question's picture may show: listed and accepted by the
   game (New Believers: a believer). */
static int ce_choice_may_show(const ce_adapter *a, const unsigned char *record) {
    return record != NULL && a->listed(record) && (a->featurable == NULL || a->featurable(record));
}

/* The record index of the villager the question of `game` shows: the
   player's pick while its record still holds that same villager (the
   identity taken when queued) and the game may show them; otherwise a
   random living one (the game's own random routine); -1 when nobody can be
   shown. */
static int ce_choice_featured(int game) {
    const ce_adapter *a = ce_adapter_for(game);
    const ce_choice *c = ce_choice_current(game);
    int count = 0;
    int pick;
    int i;
    if (a == NULL || c == NULL) {
        return -1;
    }
    if (cg_owns_armed(game) || cg_owns_asked(game)) {
        return cg_featured(game);      /* a branching event's question is about its subject */
    }
    if (c->featured_record > 0) {
        unsigned char *record = a->record(c->featured_record - 1);
        if (ce_choice_may_show(a, record) && ce_identity(a, record) == c->featured_identity) {
            return c->featured_record - 1;
        }
    }
    for (i = 0; i < a->record_count; ++i) {
        if (ce_choice_may_show(a, a->record(i))) {
            ++count;
        }
    }
    if (count == 0) {
        return -1;
    }
    pick = ce_random_below(a, count);
    for (i = 0; i < a->record_count; ++i) {
        if (ce_choice_may_show(a, a->record(i)) && pick-- == 0) {
            return i;
        }
    }
    return -1;
}

/* Roll one of `button`'s outcomes of `c`. */
static int ce_choice_roll(const ce_adapter *a, const ce_choice *c, int button) {
    int chances[CE_MAX_OUTCOMES];
    int count = c->outcome_count[button];
    int total = 0;
    int k;
    if (count < 1) {
        return -1;
    }
    if (count > CE_MAX_OUTCOMES) {
        count = CE_MAX_OUTCOMES;
    }
    for (k = 0; k < count; ++k) {
        chances[k] = c->outcomes[button][k].chance;
        if (chances[k] < 1) {
            chances[k] = 1;            /* refused when queued; never a 0 or negative share */
        }
        total += chances[k];
    }
    return ce_roll_index(chances, count, ce_random_below(a, total));
}

/* (a) THE QUESTION.  Called by a game's delivery hook where it calls
   ce_deliver: if a two-choice event is armed for `game`, take it and write
   the question popup's text (laid out with the question layout: the title
   leads it unless the game shows the title on its own, see
   ce_choice_title) into `text` (`size` bytes).  Returns 1 when the question
   is asked (the caller then shows the game's two-button popup with the
   labels ce_choice_label(game, 0) and (game, 1)), 0 otherwise. */
static int ce_choice_begin(int game, char *text, int size) {
    const ce_adapter *a = ce_adapter_for(game);
    ce_layout l;
    int graph;
    if (a == NULL || !ce_choice_pending(game) || ce_held(game, 1)) {
        return 0;
    }
    graph = cg_owns_armed(game);       /* a branching event's question (story_graph.inc) */
    if (graph && !cg_prepare(game)) {
        return 0;
    }
    if (ce_dead_first == game || ce_first_before == game) {
        ce_uncount_notice(game);      /* before the village's first island event: not counted, as a plain one */
    }
    ce_dead_first = 0;
    ce_first_before = 0;
    ce_armed = 0;
    ce_armed_is_choice = 0;
    ce_notice_shown = 0;              /* a player's own question, never the notice */
    ++ce_custom_serial;
    if (ce_requeue_game == game) {
        ce_requeue_due = game;           /* the event it went ahead of comes next */
        ce_requeue_game = 0;
    }
    ce_asked = 1;
    ce_asked_store = ce_armed_store;
    ce_asked_game = game;
    ce_asked_village = ce_armed_village;
    lstrcpynA(ce_asked_title, ce_armed_event.title, sizeof ce_asked_title);
    ce_asked_event = ce_armed_event;
    ce_op_simple = 0;
    if (graph) {
        cg_begin_question(game, text, size);
    } else {
        l = ce_question_layout(a);
        ce_compose_in(a, &l, ce_armed_event.title, &ce_armed_event, NULL, text, size);
        if (cg_scrolls()) {
            /* ONE popup (the owner, 2026-11-14 and 2026-11-17): with Scrolling Popups a simple question runs in one
               popup as a library event's does -- its choices are rows drawn after the text (so a label of any
               length wraps in its own row, native/shared/one_popup.h), the result replaces the text in the same
               popup, OK ends it.  The host takes it (cg_op_begun_take); its rows, labels and title come through
               cg_op_rows / cg_label / cg_op_title (story_graph.inc). */
            ce_op_simple = game;
            cg_op_begin_simple(game);
        }
    }
    STORY_COUNT(delivered);
    /* The question coming on screen is written to the queue file now, not at
       the companion's next 250 ms tick: the popup may stop that path, and a
       quit right after would leave the file as it was before the question. */
    sq_tick(game);
    return 1;
}

/* Whether `game`'s question is waiting for a click. */
static int ce_choice_asked(int game) {
    return ce_asked && ce_asked_game == game;
}

/* The asked question's answers: two, or a branching event's question's two to four (format version 4). */
static int ce_choice_answers(int game) {
    if (!ce_choice_asked(game)) {
        return 2;
    }
    return cg_owns_asked(game) ? cg_asked_answers() : 2;
}

/* The asked question's button label (button 0 the first, up to ce_choice_answers - 1), or NULL. */
static const char *ce_choice_label(int game, int button) {
    if (!ce_choice_asked(game) || button < 0 || button >= ce_choice_answers(game)) {
        return NULL;
    }
    return cg_owns_asked(game) ? cg_label(button) : ce_choice_store[ce_asked_store].labels[button];
}

/* The asked question's title (for a game that shows the title on its own),
   or NULL. */
static const char *ce_choice_title(int game) {
    return ce_choice_asked(game) ? ce_asked_title : NULL;
}

/* (b) THE ANSWER.  Called by the hook, on the game's own thread, when the
   player clicks button 0 or 1 of the asked question: roll that button's
   outcome, apply its changes (ce_apply, as a plain event) and write the
   result popup's text (the result layout: the outcome's result text, then
   the usual outcome lines; when those do not fit, the result text alone)
   into `text`.  Returns 1 when done.  0 (nothing applied, nothing written)
   when no question of `game` is waiting, the button is not 0 / 1, or the
   village is no longer the one the event was queued in.  Answers once. */
static int ce_choice_resolve(int game, int button, char *text, int size) {
    const ce_adapter *a = ce_adapter_for(game);
    const ce_choice *c;
    const ce_outcome *o;
    ce_layout l;
    int k;
    if (a == NULL || !ce_choice_asked(game) || button < 0 || button >= ce_choice_answers(game)) {
        return 0;
    }
    ce_asked = 0;
    /* Answered (or discarded): the file stops holding the question now, so a
       quit right after never brings an answered question back. */
    sq_tick(game);
    if (!story_village_is(game, &ce_asked_village)) {
        STORY_COUNT(discarded);
        return 0;
    }
    if (cg_answering(game)) {
        /* A branching event's answer: that button's history, every effect, its first page (story_graph.inc). */
        if (!cg_resolve(game, button, text, size)) {
            return 0;
        }
        ce_last_button = button;
        ce_last_outcome = 0;
        return 1;
    }
    c = &ce_choice_store[ce_asked_store];
    k = ce_choice_roll(a, c, button);
    if (k < 0) {
        return 0;
    }
    o = &c->outcomes[button][k];
    ce_apply(a, &o->effects, &ce_last_result);
    l = ce_result_layout(a);
    /* One popup: the choice picked leads the result (its own line, then a blank line). */
    ce_compose_lead = ce_op_simple == game && button < 2 ? c->labels[button] : NULL;
    ce_compose_outcome = 1;
    if (!ce_compose_in(a, &l, ce_asked_title, &o->effects, &ce_last_result, text, size)) {
        /* The outcome lines do not fit: the result text was checked when
           the event was queued, so show it alone. */
        ce_compose_in(a, &l, ce_asked_title, &o->effects, NULL, text, size);
    }
    ce_compose_outcome = 0;
    ce_compose_lead = NULL;
    ce_last_button = button;
    ce_last_outcome = k;
    return 1;
}

/* The lines of `text` as a popup shows them. */
static int ce_text_lines(const char *text) {
    int n = 1;
    if (text[0] == '\0') {
        return 0;
    }
    for (; *text != '\0'; ++text) {
        if (*text == '\n') {
            ++n;
        }
    }
    return n;
}

/* The TALLEST result text `button` of `game`'s asked question can show:
   each outcome's result text with every outcome line its changes could
   print (the largest numbers), laid out as ce_choice_resolve lays it out --
   or, when those lines do not fit, the text alone padded to the result
   popup's height.  Written to `out`; returns its lines (0 when nothing is
   asked).  A game that sizes its popup before the click (VV1 / VV2: from
   the question alone; VV3-VV5: from the question and both results) sizes
   it with this, so the result shown after the click always fits. */
static int ce_choice_tallest(int game, int button, char *out, int size) {
    static char scratch[4096];
    const ce_adapter *a = ce_adapter_for(game);
    const ce_choice *c;
    ce_layout l;
    int best = 0;
    int k;
    if (size > 0) {
        out[0] = '\0';
    }
    if (a == NULL || !ce_choice_asked(game) || button < 0 || button >= ce_choice_answers(game) || size <= 0) {
        return 0;
    }
    if (cg_owns_asked(game)) {
        return cg_tallest(game, button, out, size);   /* the page that button's answer shows first */
    }
    c = &ce_choice_store[ce_asked_store];
    l = ce_result_layout(a);
    for (k = 0; k < c->outcome_count[button] && k < CE_MAX_OUTCOMES; ++k) {
        const ce_event *e = &c->outcomes[button][k].effects;
        ce_result r;
        int lines;
        int i;
        int fits;
        int babies = 0;
        memset(&r, 0, sizeof r);
        for (i = 0; i < e->change_count; ++i) {
            if (e->changes[i].litter > 0) {
                babies = 1;
            }
        }
        if (e->food_op != CE_AMOUNT_NONE) {
            r.food_after = 9999999;
        }
        if (e->tech_op != CE_AMOUNT_NONE) {
            r.tech_after = 9999999;
        }
        if (e->spawn_groups > 0 || babies) {
            r.no_room_spawns = 999;
        }
        if (e->revive_count > 0) {
            r.no_room_revives = 999;
        }
        if (e->change_count > 0 || e->revive_count > 0) {
            r.skipped = 999;
        }
        if (ce_has_effects(e)) {
            r.refused = 999;
        }
        ce_compose_outcome = 1;        /* its "(no effect)" counted, as ce_choice_resolve shows it */
        fits = ce_compose_in(a, &l, ce_asked_title, e, &r, scratch, sizeof scratch);
        ce_compose_outcome = 0;
        if (fits) {
            lines = ce_text_lines(scratch);
        } else {
            /* ce_choice_resolve then shows the text alone; the popup must
               still be as tall as the outcome lines would have made it. */
            ce_compose_in(a, &l, ce_asked_title, e, NULL, scratch, sizeof scratch);
            lines = l.lines;
            while (ce_text_lines(scratch) < lines && lstrlenA(scratch) + 2 < (int)sizeof scratch) {
                lstrcatA(scratch, "\n");
            }
        }
        if (lines > best) {
            best = lines;
            lstrcpynA(out, scratch, size);
        }
    }
    return best;
}

/* Pads `text` (`size` bytes) with line breaks to `lines` lines. */
static void ce_pad_lines(char *text, int size, int lines) {
    int n = lstrlenA(text);
    int have = ce_text_lines(text);
    while (have < lines && n + 1 < size) {
        text[n++] = '\n';
        text[n] = '\0';
        ++have;
    }
}
