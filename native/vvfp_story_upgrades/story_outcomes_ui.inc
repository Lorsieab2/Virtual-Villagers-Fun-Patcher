/* Pick Island Event: the chooser, with each event's settings.  Included by
   vvfp_story_upgrades.c.

   The owner: each event gets an Outcome setting defaulting to "Random
   (original game)", offering only what was traced for that event in that
   game; a two-choice event's popup still appears and the player still
   clicks, the clicked choice's result being the one set here; settings whose
   condition fails right now say so and can not be bought.

   The dialog (resource 301): the events on the left; on the right the
   event's description, its settings (one row per setting, "label: value"),
   and the editor of the selected row -- a dropdown, a number box for an
   amount with a wide range, and a villager list (Ctrl / Shift extended
   selection) for "Choose who".

   Pick Gong of Wonder Outcome uses the same dialog in the same way (the
   owner, v1.35.80: "I like the format of the 'Pick Island Events' better"):
   the list on the left holds what the Gong does -- "Random (original game)"
   first, then all 23 results under their tiers A, B and C in the game's own
   words -- and choosing one shows, on the right, the settings that result
   has (its amount, who falls sick, the skill, the babies, the villager who
   rang it).  Random shows every setting, and while it is chosen with any
   setting made the window says plainly that the effect itself is still
   random.

   Every list's entries wrap (nothing is cut off), the window is resizable
   (native/shared/vvfp_dialog_kit.h), and a villager list or drop-down has a
   sort selector: the game's own order, age or name, kept per game for the
   session. */

enum {
    IDC_PICK_SETTINGS = 3003,
    IDC_PICK_VALUE = 3004,
    IDC_PICK_AMOUNT = 3005,
    IDC_PICK_RANGE = 3006,
    IDC_PICK_WHO = 3007,
    IDC_PICK_NOTE = 3009,
    IDC_PICK_HEADING = 3010,
    IDC_PICK_WARN = 3012,
    IDC_PICK_SORT = 3013,
    IDC_PICK_SORT_LABEL = 3014,
    IDC_PICK_OVERRIDE = 3015
};

/* The villager sort order chosen in each game this session (the owner:
   "remember the player's choice for the session (per game)"). */
static int story_sort_mode[6];

/* ---- The Gong of Wonder's results: tiers and the settings of each ---------

   The 23 results of "What the Gong does" (control 0 of the Gong's settings)
   in the order of scripts/story_outcomes_gong.py: tier A (6), tier B (9),
   tier C (8).  Its other settings, by control: 1-3 the technology gained
   (tiers A, B, C), 4 the technology lost, 5-6 the food gained (B, C), 7-8
   who falls sick (B 30%, C 15%), 9 the skill, 10 the babies, 11 the villager
   who rang it.  OC_GONG_ROWS names the settings each result has. */
#define OC_GONG_RESULTS 23
#define OC_GONG_CONTROLS 12
static const struct { int first; int count; const char *heading; } OC_GONG_TIERS[3] = {
    { 0, 6, "Tier A - the rarest: 1 ring in 20 once the Gong has given a tier C result" },
    { 6, 9, "Tier B - about 1 ring in 4 once the Gong has given a tier C result" },
    { 15, 8, "Tier C - every other ring, and always a village's first ring" },
};
static const signed char OC_GONG_ROWS[OC_GONG_RESULTS][3] = {
    { -1 }, { -1 }, { 1, -1 }, { -1 }, { 10, -1 }, { 11, -1 },
    { 7, -1 }, { -1 }, { 2, -1 }, { 5, -1 }, { 11, -1 }, { -1 }, { -1 }, { 11, -1 }, { 11, -1 },
    { -1 }, { 6, -1 }, { -1 }, { -1 }, { 3, -1 }, { 4, -1 }, { 8, -1 }, { 9, 11, -1 },
};

#define OC_GONG_WARNING "The effect itself is still random - pick it in 'What the Gong does' (the list on the left)."

#define OC_AMOUNT_TYPED (-2)        /* "Type a number": the edit box holds it */
#define OC_AMOUNT_INVALID (-3)      /* the typed text is not a valid number */
#define OC_LIST_LIMIT 101           /* amounts with more values are typed */
#define OC_ROSTER_MAX 256

/* OC_POSSIBLE_OVERRIDE: possible only because the picker's override is ticked (story_override.inc). */
enum { OC_POSSIBLE_NO = 0, OC_POSSIBLE_YES = 1, OC_POSSIBLE_UNLOCK = 2, OC_POSSIBLE_OVERRIDE = 3 };
#define OV_WHY_BYTES 400

static struct {
    const story_game *game;
    int gid;
    int possible[STORY_MAX_EVENTS];
    int base[STORY_MAX_EVENTS];         /* the possibility without the override */
    int override;                       /* the override is ticked (off each time the picker opens) */
    int buy_override[STORY_MAX_EVENTS]; /* the event is bought with the override (story_override.inc) */
    char why[STORY_MAX_EVENTS][OV_WHY_BYTES];   /* with the override: why it is still not possible ("" = its own needs) */
    int listed[STORY_MAX_EVENTS];       /* the event is offered (event_listed) */
    int chosen;
    int current;                        /* the event shown, or -1 */
    int row;                            /* the settings row being edited, or -1 */
    int filling;                        /* the editor is being filled (ignore its notifications) */
    int gong;                           /* the dialog picks the Gong of Wonder's outcome */
    int shown[OC_MAX_CONTROLS + 1];     /* the settings list's rows: shown[list index] = row */
    int shown_count;
    oc_settings settings[STORY_MAX_EVENTS];
    story_member roster[OC_ROSTER_MAX];
    char names[OC_ROSTER_MAX][CE_NAME_BYTES];
    int roster_count;
} chooser;

static void label_of(const story_event *e, char *out, size_t size);

/* Whether `e`, whose own condition does not hold, can be picked anyway: it
   is unlockable (a timing or story condition, or a developer-dead event,
   proven safe to pass), and what it still needs is there -- A New Home / The
   Lost Children: what every island event needs (an adult; the first event
   is an encounter / a two-choice event); the other games: the villager its
   own condition picked, read from the event object after asking it. */
static int oc_unlock_possible(int game, const story_event *e) {
    unsigned int table, world;
    getter_fn getter;
    void *object;
    if (!oc_event_unlockable(game, e->slot)) {
        return 0;
    }
    switch (game) {
    case 1: return vv1_base_possible(e);
    case 2: return vv2_base_possible(e);
    case 3: table = VV3_EVENT_TABLE; getter = (getter_fn)(uintptr_t)VV3_EVENT_GETTER; world = VV3_MANAGER_GLOBAL; break;
    case 4: table = VV4_EVENT_TABLE; getter = (getter_fn)(uintptr_t)VV4_EVENT_GETTER; world = VV4_WORLD_GLOBAL; break;
    case 5: table = VV5_EVENT_TABLE; getter = (getter_fn)(uintptr_t)VV5_EVENT_GETTER; world = VV5_WORLD_GLOBAL; break;
    default: return 0;
    }
    object = *(void **)(uintptr_t)(table + 4u * (unsigned int)e->slot);
    /* the event manager is built only once the game object exists (table_event_object) */
    if (object == NULL && *(void *volatile *)(uintptr_t)world != NULL) {
        getter();
        object = *(void **)(uintptr_t)(table + 4u * (unsigned int)e->slot);
    }
    if (object == NULL) {
        return 0;
    }
    oc_unlock_prepare(game, e->slot, object);
    can_fire_with_retries(object);       /* its own condition picks the villager */
    return oc_unlock_ready(game, e->slot, object);
}

static const oc_event *chooser_oc(int index) {
    if (index < 0 || index >= chooser.game->event_count) {
        return NULL;
    }
    return oc_find_event(chooser.gid, chooser.game->events[index].slot);
}

static const oc_control *chooser_control(const oc_event *e, int i) {
    return &OC_GAMES[chooser.gid].controls[e->control_first + i];
}

/* Rows: the controls, then the strength (A New Home / The Lost Children). */
static int chooser_rows(const oc_event *e) {
    if (e == NULL) {
        return 0;
    }
    return e->control_count + (e->strength ? 1 : 0);
}

static int chooser_is_strength_row(const oc_event *e, int row) {
    return e != NULL && e->strength && row == e->control_count;
}

/* Whether the Gong's settings are the ones OC_GONG_ROWS describes. */
static int chooser_gong_known(const oc_event *e) {
    const oc_game *g = &OC_GAMES[2];
    return e != NULL && e->control_count == OC_GONG_CONTROLS
           && g->controls[e->control_first].kind == OC_ENUM
           && g->controls[e->control_first].option_count == OC_GONG_RESULTS
           && g->controls[e->control_first + OC_GONG_CONTROLS - 1].kind == OC_RINGER;
}

/* Whether settings row `row` is listed on the right: every row, but for the
   Gong the result (row 0) is the list on the left and, once a result is
   chosen, only that result's own settings are listed. */
static int chooser_row_listed(const oc_event *e, int row) {
    int result;
    int k;
    if (!chooser.gong || e == NULL) {
        return 1;
    }
    if (row == 0) {
        return 0;
    }
    result = chooser.settings[0].choice[0];
    if (!chooser_gong_known(e) || result < 0 || result >= OC_GONG_RESULTS) {
        return 1;
    }
    for (k = 0; k < 3 && OC_GONG_ROWS[result][k] >= 0; ++k) {
        if (OC_GONG_ROWS[result][k] == row) {
            return 1;
        }
    }
    return 0;
}

/* chooser.shown: the rows listed, in order. */
static void chooser_list_rows(const oc_event *e) {
    int i;
    chooser.shown_count = 0;
    for (i = 0; i < chooser_rows(e) && chooser.shown_count <= OC_MAX_CONTROLS; ++i) {
        if (chooser_row_listed(e, i)) {
            chooser.shown[chooser.shown_count++] = i;
        }
    }
}

static int chooser_list_index_of(int row) {
    int i;
    for (i = 0; i < chooser.shown_count; ++i) {
        if (chooser.shown[i] == row) {
            return i;
        }
    }
    return -1;
}

/* The Gong with its result left Random while another setting is made: the
   effect itself is still the game's own roll (the owner, v1.35.80). */
static int chooser_gong_still_random(void) {
    const oc_event *e;
    int i;
    if (!chooser.gong || chooser.current != 0) {
        return 0;
    }
    e = chooser_oc(0);
    if (e == NULL || chooser.settings[0].choice[0] != OC_RANDOM) {
        return 0;
    }
    for (i = 1; i < e->control_count && i < OC_MAX_CONTROLS; ++i) {
        if (chooser.settings[0].choice[i] != OC_RANDOM) {
            return 1;
        }
    }
    return 0;
}

/* A (possibly translated) text set on control `id`, or added to list `id` (at `at`, -1: the end), as UTF-16:
   never read in the ANSI code page (vvfp_to_wide). */
static void chooser_set_text(HWND window, int id, const char *text) {
    WCHAR wide[1200];
    vvfp_to_wide(text, wide, 1200);
    SetDlgItemTextW(window, id, wide);
}

static void chooser_add_row(HWND window, int id, int at, const char *text) {
    WCHAR wide[1200];
    vvfp_to_wide(text, wide, 1200);
    SendDlgItemMessageW(window, id, at < 0 ? LB_ADDSTRING : LB_INSERTSTRING, (WPARAM)(at < 0 ? 0 : at), (LPARAM)wide);
}

/* A table text in the player's language, by its own row: story_tables.VV<game>_<table>.<index>.<field>. */
static const char *oc_table_text(const char *table, int index, const char *field, const char *english, unsigned int cap) {
    char stem[96];
    if (english == NULL || english[0] == '\0') {
        return english;
    }
    wsprintfA(stem, "vvfp.story/story_tables.VV%d_%s.%d.%s", chooser.gid, table, index, field);
    return vv5_words(chooser.gid, vvfp_tr(stem, english, cap));   /* New Believers: Isolan with Guardians */
}

static const char *oc_gong_warning(void) {
    return vvfp_tr("vvfp.story/story_outcomes_ui.OC_GONG_WARNING", OC_GONG_WARNING, 400);
}

static void chooser_show_warning(HWND window) {
    int on = chooser_gong_still_random();
    chooser_set_text(window, IDC_PICK_WARN, on ? oc_gong_warning() : "");
    ShowWindow(GetDlgItem(window, IDC_PICK_WARN), on ? SW_SHOW : SW_HIDE);
}

/* The Gong's settings a chosen result does not have go back to Random, so
   only what that result uses is bought (and listed when buying). */
static void chooser_gong_drop_unlisted(void) {
    const oc_event *e = chooser_oc(0);
    int i;
    if (!chooser.gong || e == NULL || chooser.settings[0].choice[0] == OC_RANDOM) {
        return;
    }
    for (i = 1; i < e->control_count && i < OC_MAX_CONTROLS; ++i) {
        if (!chooser_row_listed(e, i)) {
            chooser.settings[0].choice[i] = OC_RANDOM;
            memset(chooser.settings[0].who[i], 0, OC_WHO_BYTES);
        }
    }
}

/* Entry `k` of the Gong's left list: Random, then each tier's heading and
   its results in the game's own words.  0 past the end. */
static int chooser_gong_entry(int k, const char **text, int *data) {
    const oc_event *e = chooser_oc(0);
    const oc_game *g = &OC_GAMES[2];
    int t;
    if (k == 0) {
        *text = "Random (original game)";
        *data = OC_RANDOM;
        return 1;
    }
    --k;
    if (e == NULL) {
        return 0;
    }
    if (!chooser_gong_known(e)) {     /* never: the tables are the ones described */
        if (k >= g->controls[e->control_first].option_count) {
            return 0;
        }
        *text = g->options[g->controls[e->control_first].option_first + k].label;
        *data = k;
        return 1;
    }
    for (t = 0; t < 3; ++t) {
        if (k == 0) {
            *text = OC_GONG_TIERS[t].heading;
            *data = VK_LB_HEADER;
            return 1;
        }
        --k;
        if (k < OC_GONG_TIERS[t].count) {
            *data = OC_GONG_TIERS[t].first + k;
            *text = g->options[g->controls[e->control_first].option_first + *data].label;
            return 1;
        }
        k -= OC_GONG_TIERS[t].count;
    }
    return 0;
}

/* The Gong's left list. */
static void chooser_fill_gong_results(HWND window) {
    const char *text;
    int data;
    int k;
    SendDlgItemMessageA(window, IDC_PICK_LIST, LB_RESETCONTENT, 0, 0);
    for (k = 0; chooser_gong_entry(k, &text, &data); ++k) {
        int at = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_ADDSTRING, 0, (LPARAM)text);
        SendDlgItemMessageA(window, IDC_PICK_LIST, LB_SETITEMDATA, (WPARAM)at, (LPARAM)data);
    }
}

/* Selects the Gong's chosen result in the left list. */
static void chooser_select_gong_result(HWND window) {
    int n = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETCOUNT, 0, 0);
    int i;
    for (i = 0; i < n; ++i) {
        if ((int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETITEMDATA, (WPARAM)i, 0)
            == chooser.settings[0].choice[0]) {
            SendDlgItemMessageA(window, IDC_PICK_LIST, LB_SETCURSEL, (WPARAM)i, 0);
            return;
        }
    }
}

/* ---- Villager sorting ------------------------------------------------------ */

static int chooser_villager_about(void *context, LPARAM data, vk_villager *out) {
    int i;
    (void)context;
    for (i = 0; i < chooser.roster_count; ++i) {
        if ((LPARAM)chooser.roster[i].index == data) {
            out->name = chooser.names[i];
            out->age = chooser.roster[i].age;
            out->rank = i;
            return 1;
        }
    }
    return 0;
}

/* The sort selector shown (and the order applied) while the editor is a
   villager list or a villager drop-down. */
static void chooser_sort_villagers(HWND window, int villager_combo, int villager_list) {
    int show = villager_combo || villager_list;
    int mode = story_sort_mode[chooser.gid];
    ShowWindow(GetDlgItem(window, IDC_PICK_SORT), show ? SW_SHOW : SW_HIDE);
    ShowWindow(GetDlgItem(window, IDC_PICK_SORT_LABEL), show ? SW_SHOW : SW_HIDE);
    if (!show) {
        return;
    }
    vk_fill_sort_selector(GetDlgItem(window, IDC_PICK_SORT), 1, mode);
    if (mode == VK_SORT_GAME) {
        return;                         /* filled in the game's own order */
    }
    if (villager_combo) {
        vk_sort_control(GetDlgItem(window, IDC_PICK_VALUE), 1, mode, chooser_villager_about, NULL);
    }
    if (villager_list) {
        vk_sort_control(GetDlgItem(window, IDC_PICK_WHO), 0, mode, chooser_villager_about, NULL);
    }
}

/* Whether a condition an option needs holds now. */
static int oc_condition_holds(int game, int cond) {
    const ce_adapter *a = ce_adapter_for(game);
    switch (cond) {
    case 0:
        return 1;
    case 1:
        return a != NULL && a->room();
    default:
        return 0;
    }
}

static const char *oc_name_of(int index) {
    int i;
    for (i = 0; i < chooser.roster_count; ++i) {
        if (chooser.roster[i].index == index) {
            return chooser.names[i];
        }
    }
    return "(gone)";
}

static int oc_who_count(const unsigned char *who) {
    int i;
    int n = 0;
    for (i = 0; i < chooser.roster_count; ++i) {
        if (oc_who_has(who, chooser.roster[i].index)) {
            ++n;
        }
    }
    return n;
}

static void oc_strength_text(const oc_event *e, int value, char *out) {
    if (value == 0) {
        lstrcpyA(out, vvfp_tr("vvfp.story/story_outcomes_ui.oc_strength_text.s0", "Normal (from the population)", 200));
    } else if (e->strength == 2) {
        wsprintfA(out, "%s", value >= 8 ? vvfp_tr("vvfp.story/story_outcomes_ui.oc_strength_text.s1", "8-10 (three babies)", 200)
                             : value >= 5 ? vvfp_tr("vvfp.story/story_outcomes_ui.oc_strength_text.s2", "5-7 (two babies)", 200)
                                          : vvfp_tr("vvfp.story/story_outcomes_ui.oc_strength_text.s3", "1-4 (one baby)", 200));
    } else {
        wsprintfA(out, "%d", value);
    }
}

/* The text of control `c` with setting `choice`. */
static void oc_value_text(const oc_control *c, int ci, const oc_settings *s, char *out, int size) {
    int choice = s->choice[ci];
    const oc_game *g = &OC_GAMES[chooser.gid];
    if (choice == OC_RANDOM) {
        lstrcpynA(out, vvfp_tr("vvfp.story/story_outcomes_ui.oc_value_text.s0", "Random (original game)", 200), size);
        return;
    }
    switch (c->kind) {
    case OC_ENUM:
        lstrcpynA(out, oc_table_text("OC_OPTIONS", c->option_first + choice, "label",
                                     g->options[c->option_first + choice].label, 400), size);
        return;
    case OC_AMOUNT:
        if (choice < 0) {
            lstrcpynA(out, vvfp_tr("vvfp.story/story_outcomes_ui.oc_value_text.s1", "(type a number)", 200), size);
        } else {
            wsprintfA(out, "%d %s", c->base + c->step * choice,
                      c->text != NULL ? oc_table_text("OC_CONTROLS", (int)(c - g->controls), "text", c->text, 400) : "");
        }
        return;
    case OC_LOOP:
        if (choice == OC_LOOP_NOBODY) {
            lstrcpynA(out, vvfp_tr("vvfp.story/story_outcomes_ui.oc_value_text.s2", "Nobody", 200), size);
        } else if (choice == OC_LOOP_EVERYONE) {
            lstrcpynA(out, vvfp_tr("vvfp.story/story_outcomes_ui.oc_value_text.s3", "Everyone", 200), size);
        } else {
            wsprintfA(out, vvfp_tr("vvfp.story/story_outcomes_ui.oc_value_text.s4", "The chosen villagers (%d)", 200), oc_who_count(s->who[ci]));
        }
        return;
    case OC_VICTIM:
    case OC_RINGER:
        lstrcpynA(out, oc_name_of(choice), size);
        return;
    default:
        lstrcpynA(out, "", size);
    }
}

static void chooser_row_text(const oc_event *e, int row, char *out) {
    char value[1100];
    const oc_settings *s = &chooser.settings[chooser.current];
    if (chooser_is_strength_row(e, row)) {
        oc_strength_text(e, s->strength, value);
        wsprintfA(out, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_row_text.s0", "Strength: %s", 200), value);
        return;
    }
    oc_value_text(chooser_control(e, row), row, s, value, sizeof value);
    wsprintfA(out, "%s: %s",
              oc_table_text("OC_CONTROLS", (int)(chooser_control(e, row) - OC_GAMES[chooser.gid].controls), "label",
                            chooser_control(e, row)->label, 300), value);
}

static void chooser_combo_add(HWND window, const char *text, int data) {
    int at = (int)SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_ADDSTRING, 0, (LPARAM)text);
    SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_SETITEMDATA, (WPARAM)at, (LPARAM)data);
}

static void chooser_select_data(HWND window, int data) {
    int n = (int)SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_GETCOUNT, 0, 0);
    int i;
    for (i = 0; i < n; ++i) {
        if ((int)SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_GETITEMDATA, (WPARAM)i, 0) == data) {
            SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_SETCURSEL, (WPARAM)i, 0);
            return;
        }
    }
    SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_SETCURSEL, 0, 0);
}

static void chooser_show_editor(HWND window, int value, int amount, int who) {
    ShowWindow(GetDlgItem(window, IDC_PICK_VALUE), value ? SW_SHOW : SW_HIDE);
    ShowWindow(GetDlgItem(window, IDC_PICK_AMOUNT), amount ? SW_SHOW : SW_HIDE);
    ShowWindow(GetDlgItem(window, IDC_PICK_RANGE), amount ? SW_SHOW : SW_HIDE);
    ShowWindow(GetDlgItem(window, IDC_PICK_WHO), who ? SW_SHOW : SW_HIDE);
}

/* The sort selector for the editor now shown, its order applied. */
static void chooser_editor_sort(HWND window) {
    const oc_event *e = chooser_oc(chooser.current);
    int combo = 0;
    int list = (GetWindowLongA(GetDlgItem(window, IDC_PICK_WHO), GWL_STYLE) & WS_VISIBLE) != 0;
    if (e != NULL && chooser.row >= 0 && chooser.row < e->control_count) {
        int kind = chooser_control(e, chooser.row)->kind;
        combo = kind == OC_VICTIM || kind == OC_RINGER;
    }
    chooser_sort_villagers(window, combo, list);
    vk_fit_dropped_width(GetDlgItem(window, IDC_PICK_VALUE));
}

/* Fills the villager list for loop row `row` and selects its villagers. */
static void chooser_fill_who(HWND window, int row) {
    const unsigned char *who = chooser.settings[chooser.current].who[row];
    int i;
    SendDlgItemMessageA(window, IDC_PICK_WHO, LB_RESETCONTENT, 0, 0);
    for (i = 0; i < chooser.roster_count; ++i) {
        char text[64];
        int at;
        wsprintfA(text, "%s (%s, %d)", chooser.names[i],
                  chooser.roster[i].sex == STORY_SEX_FEMALE ? "female" : "male",
                  chooser.roster[i].age / 20);
        at = (int)SendDlgItemMessageA(window, IDC_PICK_WHO, LB_ADDSTRING, 0, (LPARAM)text);
        SendDlgItemMessageA(window, IDC_PICK_WHO, LB_SETITEMDATA, (WPARAM)at, (LPARAM)chooser.roster[i].index);
        if (oc_who_has(who, chooser.roster[i].index)) {
            SendDlgItemMessageA(window, IDC_PICK_WHO, LB_SETSEL, TRUE, at);
        }
    }
}

/* The note under the settings for row `row` of event `e` (row -1: none
   chosen; for the Gong, what its results are). */
static void chooser_note(const oc_event *e, int row, char *out, int size) {
    const oc_control *c;
    out[0] = '\0';
    if (e == NULL) {
        return;
    }
    if (row < 0 || row >= chooser_rows(e)) {
        if (chooser.gong && e->control_count > 0 && chooser_control(e, 0)->note != NULL) {
            lstrcpynA(out, chooser_control(e, 0)->note, size);
        }
        return;
    }
    if (chooser_is_strength_row(e, row)) {
        lstrcpynA(out, "The strength the game normally takes from the population (a third of it, 1 to 10).", size);
        return;
    }
    c = chooser_control(e, row);
    if (c->note != NULL && (c->kind == OC_ENUM || c->kind == OC_AMOUNT || c->kind == OC_RINGER)) {
        lstrcpynA(out, c->note, size);
    } else if (c->kind == OC_LOOP && c->text != NULL && size >= 1100) {
        wsprintfA(out, chooser.gong ? "Each villager the game checks: %s. If none of the chosen "
                                      "villagers is still in the village when the Gong rings, "
                                      "the game decides as usual."
                                    : "Each villager the game checks: %s.", c->text);
    } else if (c->kind == OC_VICTIM && c->text != NULL && size >= 1100) {
        wsprintfA(out, "The game picks among: %s. A villager it would not pick leaves the "
                       "choice to the game.", c->text);
    }
}

/* The description of event `index` as the picker shows it. */
static void chooser_description(int index, char *out, int size) {
    const story_event *ev = &chooser.game->events[index];
    /* the Gong's "events" are the OC_GONG_GAME table's own, not a game's island events */
    const char *description = chooser.gong ? ev->description
                                           : event_text(ev, EVENT_DESCRIPTION, ev->description, 500);
    if (chooser.gong) {
        lstrcpynA(out, description, size);
    } else if (chooser.possible[index] == OC_POSSIBLE_YES) {
        lstrcpynA(out, description, size);
    } else if (chooser.possible[index] == OC_POSSIBLE_UNLOCK) {
        const oc_event *e = chooser_oc(index);
        if (size >= 1100) {
            wsprintfA(out, "%s\r\n\r\n%s", description,
                      e != NULL && e->dead_note != NULL
                          ? oc_table_text("OC_EVENTS", (int)(e - OC_GAMES[chooser.gid].events), "dead_note",
                                          e->dead_note, 500)
                          : vvfp_tr("vvfp.story/story_outcomes_ui.chooser_description.s0",
                                    "Normally not possible right now; picking it makes it happen anyway.", 300));
        }
    } else if (chooser.possible[index] == OC_POSSIBLE_OVERRIDE) {
        if (size >= 1100) {
            char text[1100];
            wsprintfA(text, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_description.s2",
                                    "Normally not possible right now (it needs %s). With the override it happens anyway, with the villagers the village has: it may not make story sense, and its effects happen.", 400),
                      event_requires(ev));
            wsprintfA(out, "%s\r\n\r\n%s", description, text);
        }
    } else if (chooser.override && chooser.why[index][0] != '\0' && size >= 1100) {
        wsprintfA(out, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_description.s3",
                               "%s\r\n\r\nNot possible even with the override: %s", 200),
                  description, chooser.why[index]);
    } else if (size >= 1100) {
        wsprintfA(out, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_description.s1", "%s\r\n\r\nNot possible right now: %s", 200),
                  description, event_requires(ev));
    }
}

/* The editor of the selected row. */
static void chooser_fill_editor(HWND window) {
    const oc_event *e = chooser_oc(chooser.current);
    const oc_settings *s;
    char text[1100];                    /* wsprintfA writes at most 1024 */
    int row = chooser.row;
    chooser.filling = 1;
    SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_RESETCONTENT, 0, 0);
    chooser_note(e, row, text, sizeof text);
    SetDlgItemTextA(window, IDC_PICK_NOTE, text);
    if (e == NULL || row < 0 || row >= chooser_rows(e)) {
        chooser_show_editor(window, 0, 0, 0);
        chooser_editor_sort(window);
        chooser.filling = 0;
        return;
    }
    s = &chooser.settings[chooser.current];
    if (chooser_is_strength_row(e, row)) {
        chooser_combo_add(window, "Normal (from the population)", 0);
        if (e->strength == 2) {
            chooser_combo_add(window, "1-4 (one baby)", 1);
            chooser_combo_add(window, "5-7 (two babies)", 5);
            chooser_combo_add(window, "8-10 (three babies)", 8);
        } else {
            int v;
            for (v = 1; v <= 10; ++v) {
                wsprintfA(text, "%d", v);
                chooser_combo_add(window, text, v);
            }
        }
        chooser_select_data(window, s->strength);
        chooser_show_editor(window, 1, 0, 0);
    } else {
        const oc_control *c = chooser_control(e, row);
        const oc_game *g = &OC_GAMES[chooser.gid];
        int i;
        int choice = s->choice[row];
        int typed = 0;
        int who = 0;
        chooser_combo_add(window, "Random (original game)", OC_RANDOM);
        switch (c->kind) {
        case OC_ENUM:
            for (i = 0; i < c->option_count; ++i) {
                const oc_option *o = &g->options[c->option_first + i];
                if (o->cond && !oc_condition_holds(chooser.gid, o->cond)) {
                    wsprintfA(text, "%s - not possible right now (%s)", o->label,
                              o->condition != NULL ? o->condition : "its condition");
                } else {
                    lstrcpynA(text, o->label, sizeof text);
                }
                chooser_combo_add(window, text, i);
            }
            break;
        case OC_AMOUNT:
            if (c->bound <= OC_LIST_LIMIT) {
                for (i = 0; i < c->bound; ++i) {
                    wsprintfA(text, "%d %s", c->base + c->step * i, c->text != NULL ? c->text : "");
                    chooser_combo_add(window, text, i);
                }
            } else {
                int lo = c->base;
                int hi = c->base + c->step * (c->bound - 1);
                chooser_combo_add(window, "Type a number", OC_AMOUNT_TYPED);
                typed = choice != OC_RANDOM;
                wsprintfA(text, "%d to %d %s", lo < hi ? lo : hi, lo < hi ? hi : lo,
                          c->text != NULL ? c->text : "");
                SetDlgItemTextA(window, IDC_PICK_RANGE, text);
                if (choice >= 0) {
                    wsprintfA(text, "%d", c->base + c->step * choice);
                    SetDlgItemTextA(window, IDC_PICK_AMOUNT, text);
                } else if (choice == OC_RANDOM) {
                    SetDlgItemTextA(window, IDC_PICK_AMOUNT, "");
                }
            }
            break;
        case OC_LOOP:
            if (c->nobody >= 0) {
                chooser_combo_add(window, "Nobody", OC_LOOP_NOBODY);
            }
            if (c->everyone >= 0) {
                chooser_combo_add(window, c->warn != NULL ? "Everyone (see the warning)" : "Everyone",
                                  OC_LOOP_EVERYONE);
            }
            if (c->reg >= 0 && c->nobody >= 0 && c->everyone >= 0) {
                chooser_combo_add(window, "Choose who", OC_LOOP_CHOOSE);
                who = choice == OC_LOOP_CHOOSE;
            }
            break;
        case OC_RINGER:
            /* the living adults: the ones the game's own search could answer */
            for (i = 0; i < chooser.roster_count; ++i) {
                if (chooser.roster[i].age > OC_RINGER_ADULT) {
                    chooser_combo_add(window, chooser.names[i], chooser.roster[i].index);
                }
            }
            break;
        case OC_VICTIM:
            for (i = 0; i < chooser.roster_count; ++i) {
                chooser_combo_add(window, chooser.names[i], chooser.roster[i].index);
            }
            break;
        default:
            break;
        }
        if (c->kind == OC_AMOUNT && c->bound > OC_LIST_LIMIT) {
            chooser_select_data(window, typed ? OC_AMOUNT_TYPED : OC_RANDOM);
        } else {
            chooser_select_data(window, choice);
        }
        if (who) {
            chooser_fill_who(window, row);
        }
        chooser_show_editor(window, 1, c->kind == OC_AMOUNT && typed, who);
    }
    chooser_editor_sort(window);
    chooser.filling = 0;
}

static void chooser_fill_rows(HWND window) {
    const oc_event *e = chooser_oc(chooser.current);
    int i;
    char text[1100];
    SendDlgItemMessageA(window, IDC_PICK_SETTINGS, LB_RESETCONTENT, 0, 0);
    chooser_list_rows(e);
    for (i = 0; i < chooser.shown_count; ++i) {
        chooser_row_text(e, chooser.shown[i], text);
        chooser_add_row(window, IDC_PICK_SETTINGS, -1, text);
    }
    if (chooser.shown_count == 0) {
        SendDlgItemMessageA(window, IDC_PICK_SETTINGS, LB_ADDSTRING, 0,
                            (LPARAM)(chooser.gong ? "(nothing more to set: this result is always the same)"
                                                  : "(nothing to set: the game decides this event the same way every time)"));
        chooser.row = -1;
    } else {
        if (chooser_list_index_of(chooser.row) < 0) {
            chooser.row = chooser.shown[0];
        }
        SendDlgItemMessageA(window, IDC_PICK_SETTINGS, LB_SETCURSEL, (WPARAM)chooser_list_index_of(chooser.row), 0);
    }
    chooser_fill_editor(window);
    chooser_show_warning(window);
}

static void chooser_refresh_row(HWND window) {
    const oc_event *e = chooser_oc(chooser.current);
    char text[1100];
    int at = chooser_list_index_of(chooser.row);
    if (e == NULL || chooser.row < 0 || at < 0) {
        return;
    }
    chooser_row_text(e, chooser.row, text);
    SendDlgItemMessageA(window, IDC_PICK_SETTINGS, LB_DELETESTRING, (WPARAM)at, 0);
    chooser_add_row(window, IDC_PICK_SETTINGS, at, text);
    SendDlgItemMessageA(window, IDC_PICK_SETTINGS, LB_SETCURSEL, (WPARAM)at, 0);
    chooser_show_warning(window);
}

/* The typed amount of the current row: its roll value, or OC_AMOUNT_INVALID. */
static int chooser_typed_value(HWND window, const oc_control *c) {
    char text[32];
    int i = 0;
    int sign = 1;
    int shown = 0;
    int digits = 0;
    int v;
    GetDlgItemTextA(window, IDC_PICK_AMOUNT, text, sizeof text);
    while (text[i] == ' ') {
        ++i;
    }
    if (text[i] == '-') {
        sign = -1;
        ++i;
    }
    for (; text[i] >= '0' && text[i] <= '9'; ++i) {
        if (shown > 100000000) {
            return OC_AMOUNT_INVALID;
        }
        shown = shown * 10 + (text[i] - '0');
        ++digits;
    }
    while (text[i] == ' ') {
        ++i;
    }
    if (digits == 0 || text[i] != '\0' || c->step == 0) {
        return OC_AMOUNT_INVALID;
    }
    shown *= sign;
    if ((shown - c->base) % c->step != 0) {
        return OC_AMOUNT_INVALID;
    }
    v = (shown - c->base) / c->step;
    return v >= 0 && v < c->bound ? v : OC_AMOUNT_INVALID;
}

static void chooser_value_changed(HWND window) {
    const oc_event *e = chooser_oc(chooser.current);
    oc_settings *s;
    int sel = (int)SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_GETCURSEL, 0, 0);
    int data;
    if (e == NULL || chooser.row < 0 || sel < 0) {
        return;
    }
    s = &chooser.settings[chooser.current];
    data = (int)SendDlgItemMessageA(window, IDC_PICK_VALUE, CB_GETITEMDATA, (WPARAM)sel, 0);
    if (chooser_is_strength_row(e, chooser.row)) {
        s->strength = data;
    } else {
        const oc_control *c = chooser_control(e, chooser.row);
        if (c->kind == OC_AMOUNT && data == OC_AMOUNT_TYPED) {
            s->choice[chooser.row] = chooser_typed_value(window, c);
            chooser_show_editor(window, 1, 1, 0);
        } else {
            s->choice[chooser.row] = data;
            chooser_show_editor(window, 1, 0, c->kind == OC_LOOP && data == OC_LOOP_CHOOSE);
            if (c->kind == OC_LOOP && data == OC_LOOP_CHOOSE) {
                chooser_fill_who(window, chooser.row);
            }
        }
        if (c->kind == OC_LOOP) {
            chooser.filling = 1;
            chooser_editor_sort(window);
            chooser.filling = 0;
        }
    }
    chooser_refresh_row(window);
}

static void chooser_who_changed(HWND window) {
    unsigned char *who;
    int n = (int)SendDlgItemMessageA(window, IDC_PICK_WHO, LB_GETCOUNT, 0, 0);
    int i;
    if (chooser.current < 0 || chooser.row < 0 || chooser.row >= OC_MAX_CONTROLS) {
        return;
    }
    who = chooser.settings[chooser.current].who[chooser.row];
    memset(who, 0, OC_WHO_BYTES);
    for (i = 0; i < n; ++i) {
        if (SendDlgItemMessageA(window, IDC_PICK_WHO, LB_GETSEL, (WPARAM)i, 0) > 0) {
            int index = (int)SendDlgItemMessageA(window, IDC_PICK_WHO, LB_GETITEMDATA, (WPARAM)i, 0);
            if (index >= 0 && index < OC_WHO_BYTES * 8) {
                who[index >> 3] |= (unsigned char)(1u << (index & 7));
            }
        }
    }
    chooser_refresh_row(window);
}

/* The Gong: the result chosen in the left list (a tier heading is never
   chosen: the choice stays where it was). */
static void chooser_show_gong(HWND window) {
    int sel = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETCURSEL, 0, 0);
    int data = sel < 0 ? OC_RANDOM : (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETITEMDATA, (WPARAM)sel, 0);
    if (data == VK_LB_HEADER) {
        chooser_select_gong_result(window);
    } else {
        chooser.settings[0].choice[0] = data;
    }
    if (chooser.current != 0) {
        chooser.current = 0;
        chooser.row = -1;
    }
    chooser_set_text(window, IDC_PICK_DESC, chooser.game->events[0].description);
    EnableWindow(GetDlgItem(window, IDOK), TRUE);
    chooser_fill_rows(window);
}

static void chooser_show(HWND window) {
    int sel = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETCURSEL, 0, 0);
    int index;
    char text[1100];
    if (chooser.gong) {
        chooser_show_gong(window);
        return;
    }
    if (sel < 0) {
        SetDlgItemTextA(window, IDC_PICK_DESC, "");
        EnableWindow(GetDlgItem(window, IDOK), FALSE);
        chooser.current = -1;
        chooser_fill_rows(window);
        return;
    }
    index = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETITEMDATA, (WPARAM)sel, 0);
    if (index >= SM_ROW) {
        /* A More Island Events event: no settings; what it needs when it can not happen now. */
        int m = index - SM_ROW;
        if (sm_list.possible[m] && sm_list.over[m]) {
            wsprintfA(text, "%s\r\n\r\n%s", sm_list.description[m],
                      vvfp_tr("vvfp.story/story_outcomes_ui.chooser_show.s0",
                              "Normally not possible right now. With the override it happens anyway, with the villagers the village has: it may not make story sense, and its effects happen.", 400));
        } else if (sm_list.possible[m]) {
            lstrcpynA(text, sm_list.description[m], sizeof text);
        } else if (chooser.override) {
            wsprintfA(text, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_description.s3",
                                    "%s\r\n\r\nNot possible even with the override: %s", 200),
                      sm_list.description[m], sm_list.needs[m]);
        } else {
            wsprintfA(text, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_description.s1",
                                    "%s\r\n\r\nNot possible right now: %s", 200),
                      sm_list.description[m], sm_list.needs[m]);
        }
        chooser.current = -1;
        chooser.row = -1;
        chooser_set_text(window, IDC_PICK_DESC, text);
        EnableWindow(GetDlgItem(window, IDOK), TRUE);   /* OK says plainly why it can not be picked */
        chooser_fill_rows(window);
        return;
    }
    if (index != chooser.current) {
        chooser.current = index;
        chooser.row = 0;
    }
    chooser_description(index, text, sizeof text);
    chooser_set_text(window, IDC_PICK_DESC, text);
    EnableWindow(GetDlgItem(window, IDOK), chooser.possible[index] != OC_POSSIBLE_NO);
    chooser_fill_rows(window);
}

/* Why the settings of event `index` can not be bought now, or NULL. */
static const char *chooser_refusal(int index, char *buffer) {
    const oc_event *e = chooser_oc(index);
    const oc_settings *s = &chooser.settings[index];
    const oc_game *g = &OC_GAMES[chooser.gid];
    int i;
    if (e == NULL) {
        return NULL;
    }
    for (i = 0; i < e->control_count; ++i) {
        const oc_control *c = chooser_control(e, i);
        int choice = s->choice[i];
        if (choice == OC_RANDOM) {
            continue;
        }
        if (c->kind == OC_AMOUNT && choice < 0) {
            wsprintfA(buffer, "\"%s\": type a whole number from %d to %d, or choose Random.", c->label,
                      c->step >= 0 ? c->base : c->base + c->step * (c->bound - 1),
                      c->step >= 0 ? c->base + c->step * (c->bound - 1) : c->base);
            return buffer;
        }
        if (c->kind == OC_ENUM) {
            const oc_option *o = &g->options[c->option_first + choice];
            if (o->cond && !oc_condition_holds(chooser.gid, o->cond)) {
                wsprintfA(buffer, "\"%s: %s\" is not possible right now (%s).", c->label, o->label,
                          o->condition != NULL ? o->condition : "its condition does not hold");
                return buffer;
            }
        }
        if (c->kind == OC_LOOP && choice == OC_LOOP_CHOOSE && oc_who_count(s->who[i]) == 0) {
            wsprintfA(buffer, "\"%s\": choose at least one villager, or choose Nobody.", c->label);
            return buffer;
        }
    }
    return NULL;
}

/* The warning of a setting that ends the tribe, or NULL. */
static const char *chooser_warning(int index) {
    const oc_event *e = chooser_oc(index);
    const oc_settings *s = &chooser.settings[index];
    int i;
    if (e == NULL) {
        return NULL;
    }
    for (i = 0; i < e->control_count; ++i) {
        const oc_control *c = chooser_control(e, i);
        if (c->kind != OC_LOOP || c->warn == NULL) {
            continue;
        }
        if (s->choice[i] == OC_LOOP_EVERYONE
            || (s->choice[i] == OC_LOOP_CHOOSE && oc_who_count(s->who[i]) >= chooser.roster_count)) {
            return c->warn;
        }
    }
    return NULL;
}

/* "label: value" lines of every setting that is not Random. */
static void chooser_summary(int index, char *out, int size) {
    const oc_event *e = chooser_oc(index);
    int saved = chooser.current;
    int i;
    out[0] = '\0';
    if (e == NULL) {
        return;
    }
    chooser.current = index;
    for (i = 0; i < chooser_rows(e); ++i) {
        char line[1100];
        if (chooser_is_strength_row(e, i) ? chooser.settings[index].strength == 0
                                          : chooser.settings[index].choice[i] == OC_RANDOM) {
            continue;
        }
        chooser_row_text(e, i, line);
        if (lstrlenA(out) + lstrlenA(line) + 4 < size) {
            lstrcatA(out, "\r\n");
            lstrcatA(out, line);
        }
    }
    chooser.current = saved;
}

/* Event `index`'s row in the list: its name and variant (label_of, at most
   300 bytes with the brackets), then why it is marked (at most 100); each
   part its own row's translation.  `label` holds CHOOSER_LABEL bytes. */
#define CHOOSER_LABEL 400
static void chooser_list_label(int index, char *label) {
    const oc_event *e = chooser_oc(index);
    label_of(&chooser.game->events[index], label, 300);
    if (chooser.possible[index] == OC_POSSIBLE_UNLOCK) {
        lstrcatA(label, e != NULL && e->dead_note != NULL
                            ? vvfp_tr("vvfp.story/story_outcomes_ui.chooser_dialog.s3",
                                      " (never happens in the original game)", 100)
                            : vvfp_tr("vvfp.story/story_outcomes_ui.chooser_dialog.s4",
                                      " (normally not possible right now)", 100));
    } else if (chooser.possible[index] == OC_POSSIBLE_OVERRIDE) {
        lstrcatA(label, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_list_label.s0", " (only with the override)", 100));
    } else if (!chooser.possible[index]) {
        lstrcatA(label, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_dialog.s5", " - not possible right now", 100));
    }
}

/* ---- The override (story_override.inc) ------------------------------------ */

#define OV_WARNING "With the override ticked you can pick island events the game would not run right now. Such an " \
                   "event happens anyway, with the villagers your village has: it may not make story sense, and its " \
                   "effects (losses, sickness, villagers leaving, and so on) happen as the event says.\r\n\r\n" \
                   "Events that are truly impossible (no villager the event's own code needs, or no room left in " \
                   "the game's villager records) stay closed.\r\n\r\nPress OK to turn the override on, or Cancel."

static const char *chooser_override_warning(void) {
    return vvfp_tr("vvfp.story/story_outcomes_ui.OV_WARNING.s0", OV_WARNING, 900);
}

/* The list's rows (sm_list) as this opening of the picker filled them, strict [0] and with the override [1]: the
   village can not change while the picker is open, so ticking the override again (or unticking it) shows them again
   instead of checking every event once more.  Each row's words in one pool (CHOOSER_SNAP_UNIT bytes a unit). */
#define CHOOSER_SNAP_UNIT 256
typedef struct {
    int valid, game, count, cap, units;
    story_village village;
    int *k, *possible;
    unsigned int *title_at, *desc_at, *needs_at;
    char *pool;
    unsigned int pool_used;
} chooser_snap;
static chooser_snap chooser_snaps[2];

static void chooser_snaps_drop(void) {
    chooser_snaps[0].valid = 0;
    chooser_snaps[1].valid = 0;
}

/* `text` added to snapshot `s`'s pool: its offset, or 0xFFFFFFFF when the pool can not grow. */
static unsigned int chooser_snap_text(chooser_snap *s, const char *text) {
    unsigned int n = (unsigned int)lstrlenA(text) + 1u, at = s->pool_used;
    int need = (int)((at + n + CHOOSER_SNAP_UNIT - 1u) / CHOOSER_SNAP_UNIT);
    if (!story_grow((void **)&s->pool, &s->units, need, CHOOSER_SNAP_UNIT)) {
        return 0xFFFFFFFFu;
    }
    memcpy(s->pool + at, text, n);
    s->pool_used = at + n;
    return at;
}

/* The list as the fill just left it, kept as `mode`'s (0 strict, 1 the override). */
static void chooser_snap_save(int mode) {
    chooser_snap *s = &chooser_snaps[mode];
    int i, c1, c2, c3, c4;
    s->valid = 0;
    s->pool_used = 0;
    c1 = c2 = c3 = c4 = s->cap;
    if (!story_grow((void **)&s->k, &s->cap, sm_list.count, sizeof(int))
        || !story_grow((void **)&s->possible, &c1, sm_list.count, sizeof(int))
        || !story_grow((void **)&s->title_at, &c2, sm_list.count, sizeof(unsigned int))
        || !story_grow((void **)&s->desc_at, &c3, sm_list.count, sizeof(unsigned int))
        || !story_grow((void **)&s->needs_at, &c4, sm_list.count, sizeof(unsigned int))) {
        return;                         /* not kept: the next tick checks every event again */
    }
    for (i = 0; i < sm_list.count; ++i) {
        s->k[i] = sm_list.k[i];
        s->possible[i] = sm_list.possible[i];
        if ((s->title_at[i] = chooser_snap_text(s, sm_list.title[i])) == 0xFFFFFFFFu
            || (s->desc_at[i] = chooser_snap_text(s, sm_list.description[i])) == 0xFFFFFFFFu
            || (s->needs_at[i] = chooser_snap_text(s, sm_list.needs[i])) == 0xFFFFFFFFu) {
            return;
        }
    }
    s->count = sm_list.count;
    s->game = chooser.gid;
    s->village = story_village_now(chooser.gid);
    s->valid = 1;
}

/* `mode`'s list back in sm_list, as its fill left it: 1 when it was kept for this opening and this village. */
static int chooser_snap_restore(int mode) {
    const chooser_snap *s = &chooser_snaps[mode];
    int i;
    if (!s->valid || s->game != chooser.gid || !story_village_is(chooser.gid, &s->village) || !sm_reserve(s->count)) {
        return 0;
    }
    for (i = 0; i < s->count; ++i) {
        sm_list.k[i] = s->k[i];
        sm_list.possible[i] = s->possible[i];
        lstrcpynA(sm_list.title[i], s->pool + s->title_at[i], SM_TEXT);
        lstrcpynA(sm_list.description[i], s->pool + s->desc_at[i], SM_TEXT);
        lstrcpynA(sm_list.needs[i], s->pool + s->needs_at[i], SM_TEXT);
    }
    sm_list.count = s->count;
    STORY_PERF(list_restores);
    return 1;
}

/* sm_list filled for this opening of the picker with the override (`mode` 1) or strict (0): the kept list when there
   is one, else every event checked (sm_fill) and the list kept. */
static void chooser_fill_mode(int mode) {
    sc_pick_override = mode;
    if (!chooser_snap_restore(mode)) {
        sm_fill(chooser.gid);
        chooser_snap_save(mode);
    }
}

/* Each event's possibility with the override ticked (`on`) or not: an event whose own condition fails (and that no
   unlock makes possible) is possible with the override when its entry allows it now; otherwise its reason is kept
   for the description.  Settings made so far are kept; each event's override flag follows. */
static void chooser_set_override(int on) {
    int i;
    chooser.override = on;
    for (i = 0; i < chooser.game->event_count && i < STORY_MAX_EVENTS; ++i) {
        const story_event *ev = &chooser.game->events[i];
        int over = 0;
        chooser.why[i][0] = '\0';
        if (on && chooser.base[i] != OC_POSSIBLE_YES && chooser.game == &GAMES[chooser.gid]) {
            over = ov_possible(chooser.gid, ev, chooser.why[i], OV_WHY_BYTES);
        }
        chooser.possible[i] = chooser.base[i] == OC_POSSIBLE_NO && over ? OC_POSSIBLE_OVERRIDE : chooser.base[i];
        /* an unlocked event bought with the override is cast as well when its own condition picks nobody */
        chooser.buy_override[i] = over;
    }
    if (chooser.game == &GAMES[chooser.gid]) {
        /* The collection's rows (story_more_events.inc sc_pick_override): listed again, strict, then -- ticked -- as
           the library casts them; a row possible only then is marked.  More Island Events' own rows are as they
           were (their requirements are its companion's). */
        int k;
        chooser_fill_mode(0);
        for (k = 0; k < sm_list.count; ++k) {
            sm_list.over[k] = sm_list.possible[k];       /* strict, for now */
        }
        if (on) {
            chooser_fill_mode(1);
        }
        for (k = 0; k < sm_list.count; ++k) {
            sm_list.over[k] = on && sm_list.possible[k] && !sm_list.over[k];
        }
    }
}

/* The left list's rows measured while chooser_fill_list adds them (thousands with the collection): the list's
   device context, font and wrapping width taken once for them all, as the dialog kit's vk_wrap_height takes them
   for each row (the width with the scroll bar shown, so its arrival never changes it), and a row whose words fit
   on one line given that line's height without laying it out -- the height vk_wrap_height gives it.  Only plain
   Latin words take that shortcut; any other row is laid out as the kit lays it out. */
static struct {
    HWND list;
    HDC dc;
    HGDIOBJ old;
    int width, line;
} chooser_measure;

static int chooser_wrap_height(const WCHAR *text) {
    RECT r;
    int height, n = 0, plain = 1;
    if (text == NULL || text[0] == 0) {
        return chooser_measure.line;
    }
    for (; text[n] != 0; ++n) {
        plain &= text[n] >= 0x20 && text[n] < 0x250;
    }
    if (plain) {
        SIZE size;
        if (GetTextExtentPoint32W(chooser_measure.dc, text, n, &size) && size.cx < chooser_measure.width) {
            return chooser_measure.line;
        }
    }
    r.left = r.top = r.bottom = 0;
    r.right = chooser_measure.width;
    DrawTextW(chooser_measure.dc, text, -1, &r, DT_CALCRECT | DT_WORDBREAK | DT_NOPREFIX | DT_EDITCONTROL);
    height = r.bottom + 2 * VK_PAD_Y;
    return height > 255 ? 255 : height;
}

static void chooser_measure_begin(HWND list) {
    HFONT font = (HFONT)SendMessageA(list, WM_GETFONT, 0, 0);
    RECT client;
    SCROLLBARINFO info;
    chooser_measure.dc = GetDC(list);
    if (chooser_measure.dc == NULL) {
        return;                         /* the kit measures each row */
    }
    chooser_measure.list = list;
    chooser_measure.old = font != NULL ? SelectObject(chooser_measure.dc, font) : NULL;
    GetClientRect(list, &client);
    chooser_measure.width = client.right - 2 * VK_PAD_X;
    info.cbSize = sizeof info;
    if (!(GetScrollBarInfo(list, OBJID_VSCROLL, &info) && !(info.rgstate[0] & STATE_SYSTEM_INVISIBLE))) {
        chooser_measure.width -= GetSystemMetrics(SM_CXVSCROLL);
    }
    if (chooser_measure.width < 40) {
        chooser_measure.width = 40;
    }
    chooser_measure.line = 0;
    {
        RECT r;
        r.left = r.top = r.bottom = 0;
        r.right = chooser_measure.width;
        DrawTextW(chooser_measure.dc, L" ", -1, &r, DT_CALCRECT | DT_WORDBREAK | DT_NOPREFIX | DT_EDITCONTROL);
        chooser_measure.line = r.bottom + 2 * VK_PAD_Y > 255 ? 255 : r.bottom + 2 * VK_PAD_Y;
    }
}

static void chooser_measure_end(void) {
    if (chooser_measure.dc != NULL) {
        if (chooser_measure.old != NULL) {
            SelectObject(chooser_measure.dc, chooser_measure.old);
        }
        ReleaseDC(chooser_measure.list, chooser_measure.dc);
    }
    chooser_measure.dc = NULL;
    chooser_measure.list = NULL;
}

/* WM_MEASUREITEM for the left list while it is filled (chooser_measure_begin): 1 when measured here. */
static int chooser_measure_item(HWND window, MEASUREITEMSTRUCT *m) {
    WCHAR text[1200];
    int length;
    if (chooser_measure.dc == NULL || m->CtlType != ODT_LISTBOX || m->CtlID != IDC_PICK_LIST
        || GetDlgItem(window, IDC_PICK_LIST) != chooser_measure.list) {
        return 0;
    }
    text[0] = 0;
    length = (int)SendMessageW(chooser_measure.list, LB_GETTEXTLEN, (WPARAM)m->itemID, 0);
    if (length > 0 && length < (int)(sizeof text / sizeof text[0])) {
        SendMessageW(chooser_measure.list, LB_GETTEXT, (WPARAM)m->itemID, (LPARAM)text);
    }
    m->itemHeight = (UINT)chooser_wrap_height(text);
    return 1;
}

/* The left list: the game's events (each marked), then More Island Events' and the collection's; the selection
   kept (by its event) when the list is filled again. */
static void chooser_fill_list_rows(HWND window);

static void chooser_fill_list(HWND window) {
    HWND list = GetDlgItem(window, IDC_PICK_LIST);
    /* Thousands of rows: the list is not drawn again for each (WM_SETREDRAW), its room is made once
       (LB_INITSTORAGE, chooser_fill_list_rows), and each row measured with one device context
       (chooser_measure_begin). */
    SendMessageA(list, WM_SETREDRAW, FALSE, 0);
    chooser_measure_begin(list);
    chooser_fill_list_rows(window);
    chooser_measure_end();
    SendMessageA(list, WM_SETREDRAW, TRUE, 0);
    InvalidateRect(list, NULL, TRUE);
}

static void chooser_fill_list_rows(HWND window) {
    int i;
    int sel = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETCURSEL, 0, 0);
    int keep = sel >= 0 ? (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETITEMDATA, (WPARAM)sel, 0) : -1;
    char label[CHOOSER_LABEL];
    WCHAR wide[CHOOSER_LABEL];
    SendDlgItemMessageA(window, IDC_PICK_LIST, LB_RESETCONTENT, 0, 0);
    SendDlgItemMessageA(window, IDC_PICK_LIST, LB_INITSTORAGE, (WPARAM)(chooser.game->event_count + sm_list.count),
                        (LPARAM)(chooser.game->event_count + sm_list.count) * 96);
    for (i = 0; i < chooser.game->event_count; ++i) {
        int row;
        if (i < STORY_MAX_EVENTS && !chooser.listed[i]) {
            continue;                   /* its event is not in this game (event_listed) */
        }
        chooser_list_label(i, label);
        vvfp_to_wide(label, wide, CHOOSER_LABEL);   /* never read in the ANSI code page */
        row = (int)SendDlgItemMessageW(window, IDC_PICK_LIST, LB_ADDSTRING, 0, (LPARAM)wide);
        SendDlgItemMessageA(window, IDC_PICK_LIST, LB_SETITEMDATA, (WPARAM)row, (LPARAM)i);
        if (i == keep) {
            SendDlgItemMessageA(window, IDC_PICK_LIST, LB_SETCURSEL, (WPARAM)row, 0);
        }
    }
    for (i = 0; i < sm_list.count; ++i) {     /* More Island Events' events (story_more_events.inc) */
        int row;
        lstrcpynA(label, sm_list.title[i], 300);
        if (!sm_list.possible[i]) {
            lstrcatA(label, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_dialog.s5", " - not possible right now", 100));
        } else if (sm_list.over[i]) {
            lstrcatA(label, vvfp_tr("vvfp.story/story_outcomes_ui.chooser_list_label.s0", " (only with the override)", 100));
        }
        vvfp_to_wide(label, wide, CHOOSER_LABEL);
        row = (int)SendDlgItemMessageW(window, IDC_PICK_LIST, LB_ADDSTRING, 0, (LPARAM)wide);
        SendDlgItemMessageA(window, IDC_PICK_LIST, LB_SETITEMDATA, (WPARAM)row, (LPARAM)(SM_ROW + i));
        if (SM_ROW + i == keep) {
            SendDlgItemMessageA(window, IDC_PICK_LIST, LB_SETCURSEL, (WPARAM)row, 0);
        }
    }
}

static INT_PTR CALLBACK chooser_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    /* The list's rows are measured here (one context for the whole fill); everything else goes to the kit. */
    if (message == WM_MEASUREITEM && chooser_measure_item(window, (MEASUREITEMSTRUCT *)lparam)) return TRUE;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    if (message == WM_INITDIALOG && chooser.gong) {
        ShowWindow(GetDlgItem(window, IDC_PICK_OVERRIDE), SW_HIDE);   /* the Gong has no conditions to pass */
        SetWindowTextA(window, "Pick Gong of Wonder Outcome");
        SetDlgItemTextA(window, IDC_PICK_HEADING,
                        "What the Gong does the next time it is rung (Random is the original game's own choice):");
        SetDlgItemTextA(window, IDC_PICK_SORT_LABEL, "Villagers sorted by:");
        SendDlgItemMessageA(window, IDC_PICK_AMOUNT, EM_LIMITTEXT, 12, 0);
        chooser_fill_gong_results(window);
        chooser_select_gong_result(window);
        chooser.current = -1;
        chooser.row = -1;
        chooser_show(window);
        return TRUE;
    }
    if (message == WM_INITDIALOG) {
        CheckDlgButton(window, IDC_PICK_OVERRIDE, BST_UNCHECKED);
        chooser_set_text(window, IDC_PICK_OVERRIDE,
                         vvfp_tr("vvfp.story/story_outcomes_ui.chooser_dialog.s7",
                                 "Override: allow events that are normally not possible", 200));
        chooser_fill_list(window);
        SendDlgItemMessageA(window, IDC_PICK_AMOUNT, EM_LIMITTEXT, 12, 0);
        chooser.current = -1;
        chooser.row = -1;
        chooser_show(window);
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        int code = HIWORD(wparam);
        if (id == IDC_PICK_OVERRIDE && code == BN_CLICKED && !chooser.gong) {
            int on = IsDlgButtonChecked(window, IDC_PICK_OVERRIDE) == BST_CHECKED;
            if (on && vvfp_message_box(window, chooser_override_warning(), "Pick Island Event",
                                       MB_OKCANCEL | MB_ICONWARNING | MB_DEFBUTTON2) != IDOK) {
                CheckDlgButton(window, IDC_PICK_OVERRIDE, BST_UNCHECKED);
                on = 0;
            }
            if (on != chooser.override) {
                chooser_set_override(on);
                chooser_fill_list(window);
                chooser_show(window);
            }
            return TRUE;
        }
        if (id == IDC_PICK_LIST && code == LBN_SELCHANGE) {
            chooser_show(window);
            return TRUE;
        }
        if (id == IDC_PICK_LIST && code == LBN_DBLCLK) {
            int sel = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETCURSEL, 0, 0);
            if (IsWindowEnabled(GetDlgItem(window, IDOK))
                && !(chooser.gong && sel >= 0
                     && (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETITEMDATA, (WPARAM)sel, 0) == VK_LB_HEADER)) {
                PostMessageA(window, WM_COMMAND, IDOK, 0);
            }
            return TRUE;
        }
        if (id == IDC_PICK_SETTINGS && code == LBN_SELCHANGE) {
            const oc_event *e = chooser_oc(chooser.current);
            int sel = (int)SendDlgItemMessageA(window, IDC_PICK_SETTINGS, LB_GETCURSEL, 0, 0);
            chooser.row = (e != NULL && sel >= 0 && sel < chooser.shown_count) ? chooser.shown[sel] : -1;
            chooser_fill_editor(window);
            return TRUE;
        }
        if (id == IDC_PICK_SORT && code == CBN_SELCHANGE) {
            story_sort_mode[chooser.gid] = vk_sort_selected(GetDlgItem(window, IDC_PICK_SORT));
            chooser_fill_editor(window);      /* refilled in the game's order, then sorted */
            return TRUE;
        }
        if (id == IDC_PICK_VALUE && code == CBN_SELCHANGE && !chooser.filling) {
            chooser_value_changed(window);
            return TRUE;
        }
        if (id == IDC_PICK_AMOUNT && code == EN_CHANGE && !chooser.filling) {
            const oc_event *e = chooser_oc(chooser.current);
            if (e != NULL && chooser.row >= 0 && !chooser_is_strength_row(e, chooser.row)) {
                const oc_control *c = chooser_control(e, chooser.row);
                if (c->kind == OC_AMOUNT && chooser.settings[chooser.current].choice[chooser.row] != OC_RANDOM) {
                    chooser.settings[chooser.current].choice[chooser.row] = chooser_typed_value(window, c);
                    chooser_refresh_row(window);
                }
            }
            return TRUE;
        }
        if (id == IDC_PICK_WHO && code == LBN_SELCHANGE && !chooser.filling) {
            chooser_who_changed(window);
            return TRUE;
        }
        if (id == IDOK) {
            int sel = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETCURSEL, 0, 0);
            int index;
            char why[400];
            const char *refusal;
            if (chooser.gong) {
                index = 0;
                chooser_gong_drop_unlisted();
            } else if (sel < 0) {
                return TRUE;
            } else {
                index = (int)SendDlgItemMessageA(window, IDC_PICK_LIST, LB_GETITEMDATA, (WPARAM)sel, 0);
            }
            if (!chooser.gong && index >= SM_ROW) {
                int m = index - SM_ROW;
                if (!sm_list.possible[m]) {
                    sm_refusal_of(m, why, sizeof why);
                    MessageBoxA(window, why, "Pick Island Event", MB_OK | MB_ICONINFORMATION);
                    return TRUE;
                }
                chooser.chosen = index;
                EndDialog(window, IDOK);
                return TRUE;
            }
            if (chooser.possible[index] == OC_POSSIBLE_NO) {
                return TRUE;
            }
            refusal = chooser_refusal(index, why);
            if (refusal != NULL) {
                MessageBoxA(window, refusal, chooser.gong ? "Pick Gong of Wonder Outcome" : "Pick Island Event",
                            MB_OK | MB_ICONINFORMATION);
                return TRUE;
            }
            chooser.chosen = index;
            EndDialog(window, IDOK);
            return TRUE;
        }
        if (id == IDCANCEL) {
            EndDialog(window, IDCANCEL);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, IDCANCEL);
        return TRUE;
    }
    return FALSE;
}

/* Opens the chooser for `game`: fills the possibilities and the roster.
   Returns the chosen event index, or -1. */
/* Fills the chooser for `game` / `g`: the roster, each event's
   possibility, Random settings. */
static void chooser_prepare(int game, const story_game *g) {
    const ce_adapter *a = ce_adapter_for(game);
    int i;
    int k;
    chooser.game = g;
    chooser.gid = game;
    chooser.chosen = -1;
    chooser.roster_count = a != NULL ? ce_roster(a, chooser.roster, OC_ROSTER_MAX) : 0;
    sm_list.count = 0;
    sc_pick_override = 0;               /* the override is off each time the picker opens */
    chooser_snaps_drop();               /* each opening checks every event afresh (once: chooser_fill_mode) */
    if (g == &GAMES[game]) {
        sm_fill(game);                  /* More Island Events' events, when it is installed */
        chooser_snap_save(0);
    }
    for (i = 0; i < sm_list.count; ++i) {
        sm_list.over[i] = 0;
    }
    for (i = 0; i < chooser.roster_count; ++i) {
        const unsigned char *record = a->record(chooser.roster[i].index);
        ce_copy_name(chooser.names[i], CE_NAME_BYTES, record + a->off_name, a->name_bytes);
    }
    for (i = 0; i < g->event_count && i < STORY_MAX_EVENTS; ++i) {
        const oc_event *e = oc_find_event(game, g->events[i].slot);
        int possible = g->possible(&g->events[i]);
        chooser.listed[i] = g != &GAMES[game] || event_listed(game, &g->events[i]);
        chooser.possible[i] = possible ? OC_POSSIBLE_YES
                              : (e != NULL && e->unlock
                                 && oc_unlock_possible(game, &g->events[i]))
                                    ? OC_POSSIBLE_UNLOCK : OC_POSSIBLE_NO;
        memset(&chooser.settings[i], 0, sizeof chooser.settings[i]);
        for (k = 0; k < OC_MAX_CONTROLS; ++k) {
            chooser.settings[i].choice[k] = OC_RANDOM;
        }
        chooser.settings[i].unlocked = chooser.possible[i] == OC_POSSIBLE_UNLOCK;
        chooser.base[i] = chooser.possible[i];
        chooser.why[i][0] = '\0';
        chooser.buy_override[i] = 0;
    }
    chooser.override = 0;               /* off each time the picker opens */
}

static int chooser_run(int game, const story_game *g, HWND owner) {
    chooser_prepare(game, g);
    if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_PICK), owner, chooser_dialog, 0) != IDOK) {
        return -1;
    }
    return chooser.chosen;
}

/* ---- The Lost Children: Pick Gong of Wonder Outcome --------------------------

   The owner: a separate upgrade, cost 0, that lets the player pick which
   outcome the NEXT use of the Gong of Wonder produces, defaulting to
   "Random (original game)", every possible outcome offered.  The settings
   are the Gong's own rolls (scripts/story_outcomes_gong.py), answered only
   inside the gong's own use (the call at 0x461B8E that runs its outcome
   routine 0x44E8A0) and ended when that use returns -- one use.  An armed
   choice also ends after ten minutes without a ring and when the village's
   save slot changes; the next opening says so.

   The owner (2026-10-20): buying it makes the Gong ready to ring at once.
   The Gong rests after each ring (0x461B5D: village +0x2EAC8 = the clock +
   86400); the game marks it ready by writing 1 there when its fourth piece
   completes (0x4639F6, EBX = 1).  The purchase writes that same 1 when the
   Gong is resting, and is refused -- nothing written, nothing charged --
   while the Gong is not whole (+0x2E7F0, which the game's own ring test
   0x42F69B / 0x42FE12 reads first). */

static const story_event OC_GONG_EVENTS[1] = {
    { OC_GONG_SLOT, "The Gong of Wonder", "",
      "The next time a villager rings the Gong of Wonder, it does what you set here; "
      "anything left Random is the game's own choice. Buying this makes the Gong ready to "
      "ring at once (it otherwise rests about a day after each ring). Ring it within ten "
      "minutes, in this save slot, or the choice is cancelled.", "" },
};

static int oc_gong_possible(const story_event *event) {
    (void)event;
    return 1;
}

static const story_game OC_GONG_GAME = {
    NULL, 0, NULL, 0, NULL, 0, OC_GONG_EVENTS, 1, oc_gong_possible, NULL, NULL
};

static int oc_gong_lapsed_note;     /* 1 = lapsed (ten minutes), 2 = the save slot changed */

/* Ends an armed gong choice that is too old or belongs to another slot. */
static void oc_gong_check(void) {
    if (oc_gong.state != OC_ARMED) {
        return;
    }
    if (STORY_TICK() - oc_gong.tick > PICK_TIMEOUT_MS) {
        oc_arm_clear(&oc_gong);
        oc_gong_lapsed_note = 1;
    } else if (story_current_slot(2) != oc_gong.save_slot) {
        oc_arm_clear(&oc_gong);
        oc_gong_lapsed_note = 2;
    }
}

/* Whether the Gong of Wonder is resting now (village +0x2EAC8 is the time
   it can next be rung, on the game's clock 0x403200). */
static int oc_gong_resting(void) {
    unsigned char *world = *(unsigned char **)(uintptr_t)VV2_WORLD_GLOBAL;
    if (world == NULL) {
        return 0;
    }
    return *(unsigned int *)(world + 0x2EAC8)
           >= (unsigned int)((clock_fn)(uintptr_t)VV2_CLOCK)(world, NULL);
}

/* Whether this village's Gong of Wonder is whole (its four pieces in). */
static int oc_gong_whole(void) {
    unsigned char *world = *(unsigned char **)(uintptr_t)VV2_WORLD_GLOBAL;
    return world != NULL && world[0x2E7F0] != 0;
}

/* The purchase of `s`: arms it for the next ring in this save slot and
   makes the Gong ready to ring now.  0, with nothing written, while the
   Gong is not whole or nothing is set. */
static int oc_gong_buy(oc_settings *s) {
    unsigned char *world = *(unsigned char **)(uintptr_t)VV2_WORLD_GLOBAL;
    if (!oc_gong_whole() || !oc_settings_any(oc_find_event(2, OC_GONG_SLOT), s)) {
        return 0;
    }
    oc_gong_bind(s);
    oc_arm_set(&oc_gong, 2, OC_GONG_SLOT, s);
    oc_gong.save_slot = story_current_slot(2);
    if (oc_gong_resting()) {
        *(unsigned int *)(world + 0x2EAC8) = 1;       /* the game's own "ready" */
    }
    return 1;
}

static int story_pick_gong_outcome(int game, HWND owner);

__declspec(dllexport) int __stdcall VvfpStoryPickGongOutcome(int game, HWND owner) {
    return story_charged(game, owner, story_pick_gong_outcome);
}

static int story_pick_gong_outcome(int game, HWND owner) {
    oc_settings *settings;
    char summary[1200];
    char message[1600];
    if (game != 2 || !story_installed(2)) {
        return 0;
    }
    if (!oc_gong_whole()) {
        MessageBoxA(owner,
                    "The Gong of Wonder is not whole in this village yet: its four pieces must be "
                    "restored before it can be rung. Nothing was bought.",
                    "Pick Gong of Wonder Outcome", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    oc_gong_check();
    if (oc_gong_lapsed_note) {
        MessageBoxA(owner,
                    oc_gong_lapsed_note == 1
                        ? "The Gong of Wonder outcome you picked last was not used within ten "
                          "minutes, so it was cancelled."
                        : "The Gong of Wonder outcome you picked last was for another village, so "
                          "it was cancelled.",
                    "Pick Gong of Wonder Outcome",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        oc_gong_lapsed_note = 0;
    }
    if (oc_gong.state != OC_IDLE
        && MessageBoxA(owner,
                       "A Gong of Wonder outcome is already picked for the next ring.\r\n\r\n"
                       "Press OK to pick a new one instead, or Cancel to keep it.",
                       "Pick Gong of Wonder Outcome",
                       MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND) != IDOK) {
        return 0;
    }
    chooser.gong = 1;
    if (chooser_run(2, &OC_GONG_GAME, owner) != 0) {
        chooser.gong = 0;
        return 0;
    }
    chooser.gong = 0;
    settings = &chooser.settings[0];
    if (!oc_settings_any(oc_find_event(2, OC_GONG_SLOT), settings)) {
        MessageBoxA(owner, "Every setting is Random (original game): nothing to pick.",
                    "Pick Gong of Wonder Outcome",
                    MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    chooser_summary(0, summary, sizeof summary);
    {
        char warn[600] = "";
        if (settings->choice[0] == OC_RANDOM) {
            lstrcpyA(warn, "\r\n\r\n");
            lstrcatA(warn, oc_gong_warning());
        }
        wsprintfA(message,
                  vvfp_tr("vvfp.story/story_outcomes_ui.story_pick_gong_outcome.s6",
                          "Do you want to buy Pick Gong of Wonder Outcome for %s tech points?\r\n%s%s\r\n\r\nPress OK to confirm, or Cancel.",
                          400), story_price_text(game), summary, warn);
    }
    if (MessageBoxA(owner, message, "Origins Upgrades",
                    MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND) != IDOK) {
        return 0;
    }
    if (!oc_gong_buy(settings)) {
        return 0;
    }
    MessageBoxA(owner,
                "Picked. The Gong of Wonder is ready to ring now: the next time a villager rings it "
                "(within ten minutes, in this save slot), it does what you picked.",
                "Origins Upgrades", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    return 1;
}

#ifdef VVFP_TEST
/* ---- Test build only: the chooser's logic without its window -------------- */

/* Fills the chooser for `game` as opening the dialog does; returns the
   event count.  The Gong of Wonder's when `gong`. */
__declspec(dllexport) int __stdcall VvfpStoryProbeChooserOpen(int game, int gong) {
    if (game < 1 || game > 5) {
        return 0;
    }
    chooser.gong = gong;
    chooser_prepare(game, gong ? &OC_GONG_GAME : &GAMES[game]);
    return chooser.game->event_count;
}

/* The opened chooser's override ticked (1) or not (0), as the checkbox does once its warning is answered OK. */
__declspec(dllexport) void __stdcall VvfpStoryProbeChooserOverride(int on) {
    chooser_set_override(on);
}

/* The opened chooser's event `index`: whether it is bought with the override, and its "even with the override"
   reason (into out). */
__declspec(dllexport) int __stdcall VvfpStoryProbeChooserWhy(int index, char *out, int size) {
    lstrcpynA(out, chooser.why[index], size);
    return chooser.buy_override[index];
}

/* Whether the opened chooser lists event `index` (event_listed). */
__declspec(dllexport) int __stdcall VvfpStoryProbeChooserListed(int index) {
    return index >= 0 && index < STORY_MAX_EVENTS && chooser.game != NULL && index < chooser.game->event_count
           && chooser.listed[index];
}

/* The Gong of Wonder purchase once the player has confirmed it: `count`
   control choices (OC_RANDOM = -1); returns what oc_gong_buy returns. */
__declspec(dllexport) int __stdcall VvfpStoryProbeGongBuy(const int *choices, int count) {
    oc_settings s;
    int i;
    memset(&s, 0, sizeof s);
    for (i = 0; i < OC_MAX_CONTROLS; ++i) {
        s.choice[i] = i < count ? choices[i] : OC_RANDOM;
    }
    return oc_gong_buy(&s);
}

/* Sets event `index`'s control `ci` (ci = -1: the strength) to `value`, and
   its chosen villagers to the `who_count` record indices in `who`. */
__declspec(dllexport) void __stdcall VvfpStoryProbeChooserSet(int index, int ci, int value,
                                                              const int *who, int who_count) {
    oc_settings *s = &chooser.settings[index];
    int i;
    if (ci < 0) {
        s->strength = value;
        return;
    }
    s->choice[ci] = value;
    memset(s->who[ci], 0, OC_WHO_BYTES);
    for (i = 0; i < who_count; ++i) {
        if (who[i] >= 0 && who[i] < OC_WHO_BYTES * 8) {
            s->who[ci][who[i] >> 3] |= (unsigned char)(1u << (who[i] & 7));
        }
    }
}

/* What the chooser shows or decides for event `index`: 0 the possibility
   (OC_POSSIBLE_*), 1 the summary, 2 why it can not be bought (or ""), 3 the
   tribe-ending warning (or ""), 4 + row: that settings row's text. */
__declspec(dllexport) int __stdcall VvfpStoryProbeChooserText(int index, int what, char *out, int size) {
    char buffer[1200];
    const char *text = NULL;
    out[0] = '\0';
    chooser.current = index;
    if (what == 0) {
        return chooser.possible[index];
    }
    if (what == 1) {
        chooser_summary(index, buffer, sizeof buffer);
        text = buffer;
    } else if (what == 2) {
        text = chooser_refusal(index, buffer);
    } else if (what == 3) {
        text = chooser_warning(index);
    } else if (what == -1) {
        chooser_list_label(index, buffer);     /* the row the list shows */
        text = buffer;
    } else {
        const oc_event *e = chooser_oc(index);
        if (e == NULL || what - 4 >= chooser_rows(e)) {
            return 0;
        }
        chooser_row_text(e, what - 4, buffer);
        text = buffer;
    }
    if (text != NULL) {
        lstrcpynA(out, text, size);
    }
    return 1;
}

/* Where the picker keeps the Gong's choices and its answer, so a test's
   stand-in for the dialog can choose as the player does: out[0] =
   &settings[0].choice[0], out[1] = &chosen, out[2] = &settings[0].who[0][0],
   out[3] = OC_WHO_BYTES. */
__declspec(dllexport) void __stdcall VvfpStoryProbeChooserFields(unsigned int *out) {
    out[0] = (unsigned int)(uintptr_t)&chooser.settings[0].choice[0];
    out[1] = (unsigned int)(uintptr_t)&chooser.chosen;
    out[2] = (unsigned int)(uintptr_t)&chooser.settings[0].who[0][0];
    out[3] = OC_WHO_BYTES;
}

/* Entry `k` of the Gong's left list ("text" into out, its data returned
   through *data); 0 past the end.  Open the chooser first. */
__declspec(dllexport) int __stdcall VvfpStoryProbeGongEntry(int k, char *out, int size, int *data) {
    const char *text;
    out[0] = '\0';
    if (!chooser_gong_entry(k, &text, data)) {
        return 0;
    }
    lstrcpynA(out, text, size);
    return 1;
}

/* With the Gong's result `result` chosen: the rows the right-hand list
   shows (into rows), and their count. */
__declspec(dllexport) int __stdcall VvfpStoryProbeGongRows(int result, int *rows) {
    int i;
    chooser.current = 0;
    chooser.settings[0].choice[0] = result;
    chooser_list_rows(chooser_oc(0));
    for (i = 0; i < chooser.shown_count; ++i) {
        rows[i] = chooser.shown[i];
    }
    return chooser.shown_count;
}

/* Whether the picker now says the Gong's effect is still random; then, when
   `ok`, what OK keeps (unlisted settings back to Random). */
__declspec(dllexport) int __stdcall VvfpStoryProbeGongWarning(int ok) {
    int warned;
    chooser.current = 0;
    warned = chooser_gong_still_random();
    if (ok) {
        chooser_gong_drop_unlisted();
    }
    return warned;
}

/* The villager sort orders: names `names` (count n), ages `ages`; order
   receives the sorted positions. */
__declspec(dllexport) void __stdcall VvfpStoryProbeSortOrder(int mode, int n, const char *const *names,
                                                            const int *ages, int *order) {
    vk_villager v[64];
    int i;
    for (i = 0; i < n && i < 64; ++i) {
        v[i].name = names[i];
        v[i].age = ages[i];
        v[i].rank = i;
    }
    vk_sort_order(mode, v, n < 64 ? n : 64, order);
}

/* The texts the picker shows for event `index`: what = 0 its description,
   1 the note of settings row `row` (-1: none chosen).  `size` >= 1100. */
__declspec(dllexport) void __stdcall VvfpStoryProbeChooserWords(int index, int what, int row, char *out, int size) {
    chooser.current = index;
    out[0] = '\0';
    if (what == 0) {
        chooser_description(index, out, size);
    } else {
        chooser_note(chooser_oc(index), row, out, size);
    }
}

__declspec(dllexport) int __stdcall VvfpStoryProbeNameCompare(const char *a, const char *b) {
    return vk_name_compare(a, b);
}
#endif
