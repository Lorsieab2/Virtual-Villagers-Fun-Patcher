/* Custom Island Event: the dialogs.  Included by vvfp_story_upgrades.c after
   story_custom.inc.  Plain Windows dialogs (the owner's explicit choice),
   resources 302-309 in vvfp_story_upgrades.rc.

   Every control a game cannot support is disabled; "Not in this game..."
   says what is missing in that game and why.  Every value is checked when
   the dialog closes: a value outside what the game accepts is refused with
   a message naming the valid range, never silently clamped. */

enum {
    IDD_CUSTOM = 302, IDD_CHANGES = 303, IDD_SPAWN = 304, IDD_PARENTS = 305,
    IDD_VALUES = 306, IDD_PUZZLES = 307, IDD_REVIVE = 308, IDD_UNBORN = 309,
    IDC_CE_OTHER = 1131, IDC_CE_VALUES = 1132, IDC_CE_PUZZLES = 1133, IDC_CE_REVIVE = 1134,
    IDC_CE_OTHER_REMOVE = 1135, IDC_CE_QUEUE_NOTE = 1136, IDC_CE_CHOICE = 1137,
    IDC_CE_CHOICES = 1138, IDC_CE_TEXT_LABEL = 1139,
    IDC_CE_LIBRARY = 1141,              /* "From the library...": a branching event (story_graph.inc) */
    IDD_CHOICES = 310,
    IDC_CC_LABEL_FIRST = 3701, IDC_CC_LIST_FIRST = 3711, IDC_CC_ADD_FIRST = 3721,
    IDC_CC_EDIT_FIRST = 3731, IDC_CC_REMOVE_FIRST = 3741, IDC_CC_CHANCE_FIRST = 3751,
    IDC_CC_NOTE_FIRST = 3761, IDC_CC_LIMIT = 3771, IDC_CC_FEATURED = 3781, IDC_CC_FEATURED_NOTE = 3782,
    IDC_VA_LIST = 3301, IDC_VA_AMOUNT = 3302, IDC_VA_NOTE = 3303, IDC_VA_SET = 3304,
    IDC_VA_KEEP = 3305,
    IDC_PZ_LIST = 3401, IDC_PZ_SOLVE = 3402, IDC_PZ_UNSOLVE = 3403, IDC_PZ_KEEP = 3404,
    IDC_PZ_NOTE = 3405,
    IDC_RV_LIST = 3501, IDC_RV_HEALTH = 3502, IDC_RV_CURE = 3503, IDC_RV_NOTE = 3504,
    IDC_RV_ALL = 3505,
    IDC_UB_NAME = 3601, IDC_UB_HEAD = 3602, IDC_UB_BODY = 3603, IDC_UB_RANGE = 3604,
    IDC_CH_UNBORN = 2082, IDC_CH_UNBORN_NOTE = 2083,
    IDC_CE_TITLE = 1101, IDC_CE_TEXT = 1102, IDC_CE_FOOD_OP = 1103, IDC_CE_FOOD = 1104,
    IDC_CE_TECH_OP = 1105, IDC_CE_TECH = 1106, IDC_CE_REFILL = 1107, IDC_CE_VILLAGE = 1108,
    IDC_CE_TEXT_NOTE = 1109, IDC_CE_NOTE = 1110, IDC_CE_SPAWNS = 1111, IDC_CE_SPAWN_ADD = 1112,
    IDC_CE_SPAWN_REMOVE = 1113, IDC_CE_OMITTED = 1114, IDC_CE_CHANGES = 1121,
    IDC_CE_CHANGE_ADD = 1122, IDC_CE_CHANGE_REMOVE = 1123, IDC_CE_TITLE_COUNT = 1124,
    IDC_CH_LIST = 2001, IDC_CH_TOGGLE_FIRST = 2002, IDC_CH_COUNT = 2007,
    IDC_CH_FATE = 2010, IDC_CH_SICK = 2011, IDC_CH_PREGNANCY = 2012, IDC_CH_FATHER = 2013,
    IDC_CH_HEAD = 2020, IDC_CH_BODY = 2021, IDC_CH_LOOK_RANGE = 2022,
    IDC_CH_LIKE_ADD = 2030, IDC_CH_LIKE_REMOVE = 2031, IDC_CH_DISLIKE_ADD = 2032,
    IDC_CH_DISLIKE_REMOVE = 2033, IDC_CH_SKILL_FIRST = 2040, IDC_CH_SKILL_LABEL_FIRST = 2050,
    IDC_CH_TITLE = 2060, IDC_CH_TITLE_CLEAR = 2061, IDC_CH_MASK = 2070, IDC_CH_STATUS = 2071,
    IDC_CH_BEHAVIOUR = 2074, IDC_CH_FAITH = 2075, IDC_CH_FAITH_LABEL = 2076, IDC_CH_FAITH_NOTE = 2077, IDC_CH_PARENTS = 2080, IDC_CH_PARENTS_NOTE = 2081, IDC_CH_NOTE = 2090,
    IDC_SP_COUNT = 3101, IDC_SP_SEX = 3102, IDC_SP_AGE = 3103, IDC_SP_AGE_RANGE = 3104,
    IDC_SP_NAME = 3105, IDC_SP_HEAD = 3106, IDC_SP_BODY = 3107, IDC_SP_LOOK_RANGE = 3108,
    IDC_SP_LIKE_FIRST = 3110, IDC_SP_DISLIKE_FIRST = 3113, IDC_SP_SKILL_FIRST = 3120,
    IDC_SP_SKILL_LABEL_FIRST = 3130, IDC_SP_TITLE = 3140, IDC_SP_MASK = 3141,
    IDC_SP_FACTION = 3142, IDC_SP_NOTE = 3150,
    IDC_SP_UNITS = 3160, IDC_SP_YEARS = 3161, IDC_SP_COUNT_RANGE = 3162,
    IDC_PA_FATHER = 3201, IDC_PA_FATHER_HEAD = 3202, IDC_PA_FATHER_BODY = 3203,
    IDC_PA_MOTHER = 3204, IDC_PA_MOTHER_HEAD = 3205, IDC_PA_MOTHER_BODY = 3206,
    IDC_PA_RANGE = 3207,
    /* Health, parents of new villagers, and Edit (the owner, 2026-10-10). */
    IDC_CE_SPAWN_EDIT = 1115, IDC_CE_CHANGE_EDIT = 1125, IDC_CE_OTHER_EDIT = 1140,
    IDC_CH_HEALTH = 2084, IDC_CH_HEALTH_NOTE = 2085,
    IDC_SP_HEALTH = 3163, IDC_SP_HEALTH_NOTE = 3164, IDC_SP_PARENTS = 3165, IDC_SP_PARENTS_NOTE = 3166,
    IDC_PA_FATHER_FROM = 3208, IDC_PA_FATHER_LAST = 3209, IDC_PA_MOTHER_FROM = 3210,
    IDC_PA_MOTHER_LAST = 3211, IDC_PA_NOTE = 3212
};

/* A Parents choice's item data: a CE_PARENT_* kind, or a villager's record
   index plus this. */
#define UI_PARENT_RECORD 1000

/* The health warning under both Health boxes (the owner: "a warning under it
   that 0 kills the villager"). */
#define UI_HEALTH_WARNING "Warning: health 0 kills the villager (they die and leave a skeleton)."

#define UI_ROSTER_MAX 256

static struct {
    int game;
    const ce_adapter *a;
    ce_event draft;                       /* kept between openings until queued */
    int draft_game;
    story_member roster[UI_ROSTER_MAX];
    char names[UI_ROSTER_MAX][CE_NAME_BYTES];
    int roster_count;
    ce_spawn spawn;                       /* the spawn dialog's result */
    ce_change parents;                    /* the parents dialog's result */
    int parents_chosen;
    ce_change unborn;                     /* the unborn baby's father dialog's result */
    int unborn_chosen;
    int values[CE_MAX_VALUES];            /* the amounts dialog's choices, CE_KEEP = none */
    int puzzles[CE_MAX_PUZZLES];          /* the puzzles dialog's: -1 none, 0 / 1 */
    /* Two choices: the draft's buttons and outcomes, kept with the draft.
       While an outcome is edited the main dialog runs again on `draft`
       holding that outcome's changes; the event's own draft waits in
       `main_draft`. */
    ce_choice choice;
    ce_event main_draft;
    int outcome_button;                   /* the outcome being edited */
    int outcome_index;
    int filling;                          /* the choices dialog is setting its own controls */
    /* Edit: the entry an Add dialog reopened for (-1: a new one). */
    int spawn_editing;
    int change_editing;
    int other_select;                     /* the Food sources / Puzzles row to show chosen, -1 none */
    int parents_for_spawn;                /* the Parents dialog is for new villagers (no "No change") */
} ui;

/* The main dialog's two uses, its DialogBoxParam argument. */
enum { UI_MODE_EVENT = 0, UI_MODE_OUTCOME = 1 };

/* The group toggles (named in the dialog template): the eight of every game,
   then from UI_HEATHEN_TOGGLE on New Believers' Heathen toggles, shown only
   in a game whose villagers can be Heathens. */
#define UI_TOGGLES 17
#define UI_HEATHEN_TOGGLE 10
#define UI_SKELETONS_TOGGLE 9
static const int UI_TOGGLE_IDS[UI_TOGGLES] = {
    2002, 2003, 2004, 2005, 2006, 2107, 2108, 2109, 2110, 2111,
    2100, 2101, 2102, 2103, 2104, 2105, 2106
};
static const unsigned int UI_TOGGLE_BITS[UI_TOGGLES] = {
    STORY_T_ADULT_WOMEN, STORY_T_ADULT_MEN, STORY_T_FEMALES, STORY_T_MALES, STORY_T_CHILDREN,
    STORY_T_EVERYONE, STORY_T_FEMALE_CHILDREN, STORY_T_MALE_CHILDREN, STORY_T_NURSING,
    STORY_T_SKELETONS,
    STORY_T_HEATHENS, STORY_T_BLUE_HEATHENS, STORY_T_RED_HEATHENS, STORY_T_ORANGE_HEATHENS,
    STORY_T_PURPLE_HEATHENS, STORY_T_CHIEF_HEATHENS, STORY_T_HEATHEN_MOMMIES
};

/* Whether control id is one of the group toggles. */
static int ui_is_toggle(int id) {
    int i;
    for (i = 0; i < UI_TOGGLES; ++i) {
        if (UI_TOGGLE_IDS[i] == id) {
            return 1;
        }
    }
    return 0;
}

/* A "do this at your own risk" question: `text`, then the owner's own words
   (2026-10-06), OK / Cancel with Cancel the default.  1 when the player
   chose OK. */
#define UI_RISK_ADVICE \
    "Recommended to make a backup of the save. May cause issues with gameplay. " \
    "Continue at your own risk!"
static int ui_risk(HWND owner, const char *text) {
    static char message[1024];
    wsprintfA(message, "%s\r\n\r\n" UI_RISK_ADVICE, text);
    return MessageBoxA(owner, message, "Custom Island Event: do at your own risk",
                       MB_OKCANCEL | MB_ICONWARNING | MB_DEFBUTTON2 | MB_TOPMOST) == IDOK;
}

static void ui_message(HWND owner, const char *text) {
    MessageBoxA(owner, text, "Custom Island Event",
                MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
}

/* A number typed in an edit box: CE_KEEP when blank, -1 when not a number. */
static int ui_number(HWND window, int id) {
    char text[32];
    long long value = 0;
    int i;
    GetDlgItemTextA(window, id, text, sizeof text);
    if (text[0] == '\0') {
        return CE_KEEP;
    }
    for (i = 0; text[i] != '\0'; ++i) {
        if (text[i] < '0' || text[i] > '9') {
            return -1;
        }
        value = value * 10 + (text[i] - '0');
        if (value > 0x7FFFFFFF) {
            return -1;
        }
    }
    return (int)value;
}

/* A number that may start with '-': CE_KEEP when blank; anything that is
   not a number of at most six digits as CE_FAITH_MAX + 1 (out of range). */
static int ui_signed_number(HWND window, int id) {
    char text[32];
    int value = 0;
    int i = 0;
    int negative = 0;
    GetDlgItemTextA(window, id, text, sizeof text);
    if (text[0] == '\0') {
        return CE_KEEP;
    }
    if (text[0] == '-') {
        negative = 1;
        i = 1;
    }
    if (text[i] == '\0') {
        return CE_FAITH_MAX + 1;
    }
    for (; text[i] != '\0'; ++i) {
        if (text[i] < '0' || text[i] > '9' || value > 99999) {
            return CE_FAITH_MAX + 1;
        }
        value = value * 10 + (text[i] - '0');
    }
    return negative ? -value : value;
}

static void ui_enable(HWND window, int id, int enable) {
    EnableWindow(GetDlgItem(window, id), enable ? TRUE : FALSE);
}

/* The index-th entry of a comma-separated list. */
static int ui_list_entry(const char *list, int index, char *out, int size) {
    int current = 0;
    int n = 0;
    while (*list != '\0' && current < index) {
        if (*list++ == ',') {
            ++current;
        }
    }
    if (current != index || *list == '\0') {
        return 0;
    }
    while (*list != '\0' && *list != ',' && n < size - 1) {
        out[n++] = *list++;
    }
    out[n] = '\0';
    return n > 0;
}

/* A preference combo: first entry `first` (item data -1), then the game's
   own list (item data = the game's index). */
static void ui_fill_prefs(HWND window, int id, const char *first) {
    char word[64];
    int i;
    int row = (int)SendDlgItemMessageA(window, id, CB_ADDSTRING, 0, (LPARAM)first);
    SendDlgItemMessageA(window, id, CB_SETITEMDATA, (WPARAM)row, (LPARAM)-1);
    for (i = 0; i < ui.a->pref_count; ++i) {
        if (ui_list_entry(ui.a->pref_list, i, word, sizeof word)) {
            row = (int)SendDlgItemMessageA(window, id, CB_ADDSTRING, 0, (LPARAM)word);
            SendDlgItemMessageA(window, id, CB_SETITEMDATA, (WPARAM)row, (LPARAM)i);
        }
    }
    SendDlgItemMessageA(window, id, CB_SETCURSEL, 0, 0);
}

static int ui_combo_data(HWND window, int id) {
    int sel = (int)SendDlgItemMessageA(window, id, CB_GETCURSEL, 0, 0);
    if (sel < 0) {
        return -1;
    }
    return (int)SendDlgItemMessageA(window, id, CB_GETITEMDATA, (WPARAM)sel, 0);
}

static void ui_combo_add(HWND window, int id, const char *text, int data) {
    int row = (int)SendDlgItemMessageA(window, id, CB_ADDSTRING, 0, (LPARAM)text);
    SendDlgItemMessageA(window, id, CB_SETITEMDATA, (WPARAM)row, (LPARAM)data);
}

/* New Believers' own table words (statuses, actions, notes) in the Guardians of Isola wording with the rewrite on (the
   owner's pairs, shared/isolan_words.h); any other game's as they are.  Never a player's own text. */
static const char *ui_w(const char *text) {
    return ui.a == &C5_ADAPTER ? vv5_isolan(cg_guardians_on(), text) : text;
}

/* The same for a word a control or a message shows whole (a list's row, a note's own line).  "VVFP Translations.dll"
   finds a window's texts by their English, and its rows hold the table's words, not the Isolan ones: a word it has a
   translation for is given as it is, and shown translated; any other in the Isolan wording. */
static const char *ui_w_whole(const char *text) {
    typedef const char *(__stdcall *translate_fn)(const char *text);
    const char *worded = ui_w(text);
    HMODULE m;
    translate_fn translate;
    if (worded == text || (m = GetModuleHandleW(L"VVFP Translations.dll")) == NULL) {
        return worded;
    }
    translate = (translate_fn)(void *)GetProcAddress(m, "VvfpTranslateText");
    return translate != NULL && translate(text) != text ? text : worded;
}

/* A list of choices with a "No change" first entry (data CE_KEEP). */
static void ui_fill_choices(HWND window, int id, const char *const *names, int count) {
    int i;
    ui_combo_add(window, id, "No change", CE_KEEP);
    for (i = 0; i < count; ++i) {
        ui_combo_add(window, id, ui_w_whole(names[i]), i);
    }
    SendDlgItemMessageA(window, id, CB_SETCURSEL, 0, 0);
}

/* Villager Changes' actions: "No change", then every action as "Group:
   label", sorted by group and then label (each row's data stays its table
   index, which a queued purchase stores).  The dropped list is as wide as
   its longest row and scrolls. */
static void ui_fill_behaviours(HWND window, const ce_adapter *a) {
    static int order[512];
    char text[192];
    int count = a->behaviour_count < 512 ? a->behaviour_count : 512;
    int widest = 0;
    int i, j;
    RECT extent;
    for (i = 0; i < count; ++i) {
        order[i] = i;
    }
    for (i = 1; i < count; ++i) {
        int k = order[i];
        const ce_action *x = &a->behaviours[k];
        for (j = i; j > 0; --j) {
            const ce_action *y = &a->behaviours[order[j - 1]];
            if (y->group < x->group || (y->group == x->group && lstrcmpiA(y->label, x->label) <= 0)) {
                break;
            }
            order[j] = order[j - 1];
        }
        order[j] = k;
    }
    ui_combo_add(window, IDC_CH_BEHAVIOUR, "No change", CE_KEEP);
    for (i = 0; i < count; ++i) {
        const ce_action *x = &a->behaviours[order[i]];
        int group = x->group >= 0 && x->group < CE_GROUPS ? x->group : CE_GROUP_GENERAL;
        wsprintfA(text, "%s: %s", CE_GROUP_NAMES[group], ui_w(x->label));
        ui_combo_add(window, IDC_CH_BEHAVIOUR, text, order[i]);
        if (lstrlenA(text) > widest) {
            widest = lstrlenA(text);
        }
    }
    SetRect(&extent, 0, 0, widest * 4 + 16, 0);
    MapDialogRect(window, &extent);
    SendDlgItemMessageA(window, IDC_CH_BEHAVIOUR, CB_SETDROPPEDWIDTH, (WPARAM)extent.right, 0);
    SendDlgItemMessageA(window, IDC_CH_BEHAVIOUR, CB_SETCURSEL, 0, 0);
}

static void ui_fill_masks(HWND window, int id, const char *keep) {
    int i;
    int count = story_mask_count(ui.game);
    ui_combo_add(window, id, keep, CE_KEEP);
    ui_combo_add(window, id, "No mask", 0);
    for (i = 1; i <= count; ++i) {
        ui_combo_add(window, id, story_mask_name(ui.game, i), i);
    }
    SendDlgItemMessageA(window, id, CB_SETCURSEL, 0, 0);
}

static const char *ui_years(int units, char *out) {
    wsprintfA(out, "%d", units / 20);
    return out;
}

static void ui_load_roster(void) {
    int i;
    ui.roster_count = ce_picker_roster(ui.a, ui.roster, UI_ROSTER_MAX);
    for (i = 0; i < ui.roster_count; ++i) {
        const unsigned char *record = ui.a->record(ui.roster[i].index);
        ce_copy_name(ui.names[i], CE_NAME_BYTES, record + ui.a->off_name, ui.a->name_bytes);
    }
}

static int ui_roster_position(int index) {
    int i;
    for (i = 0; i < ui.roster_count; ++i) {
        if (ui.roster[i].index == index) {
            return i;
        }
    }
    return -1;
}

static const char *ui_name_of(int index) {
    int position = ui_roster_position(index);
    return position < 0 ? "(gone)" : ui.names[position];
}

/* ---- Villager sorting (the owner, v1.35.80) -------------------------------

   Every villager list and drop-down of these dialogs has a sort selector
   above or beside it (IDC_UI_SORT): the game's own order, "Age (oldest at
   top)" or "Alphabetical (first name, then last name)", one choice per game
   for the session (story_sort_mode, shared with the Pick Island Event and
   Gong pickers).  Each list says what its item data is. */
#define IDC_UI_SORT 3990

enum {
    UI_SORT_POSITION = 0,        /* a place in ui.roster */
    UI_SORT_RECORD = 1,          /* a record index; negative: not a villager */
    UI_SORT_RECORD_PLUS_ONE = 2, /* a record index + 1; 0: not a villager */
    UI_SORT_PARENT = 3           /* UI_PARENT_RECORD + a record index; less: not a villager */
};

static char ui_sort_names[VK_SORT_MAX][CE_NAME_BYTES];
static int ui_sort_used;

static int ui_villager_about(void *context, LPARAM data, vk_villager *out) {
    int kind = *(const int *)context;
    int index;
    int position;
    const unsigned char *record;
    if (kind == UI_SORT_POSITION) {
        position = (int)data;
        if (position < 0 || position >= ui.roster_count) {
            return 0;
        }
        index = ui.roster[position].index;
    } else {
        index = kind == UI_SORT_RECORD_PLUS_ONE ? (int)data - 1
                : kind == UI_SORT_PARENT ? ((int)data >= UI_PARENT_RECORD ? (int)data - UI_PARENT_RECORD : -1)
                : (int)data;
        if (index < 0) {
            return 0;
        }
        position = ui_roster_position(index);
    }
    if (position >= 0) {
        out->name = ui.names[position];
        out->age = ui.roster[position].age;
        out->rank = position;
        return 1;
    }
    /* not in the roster (a body the list was made from itself): its record */
    if (index >= ui.a->record_count || ui_sort_used >= VK_SORT_MAX) {
        return 0;
    }
    record = ui.a->record(index);
    if (record == NULL) {
        return 0;
    }
    ce_copy_name(ui_sort_names[ui_sort_used], CE_NAME_BYTES, record + ui.a->off_name, ui.a->name_bytes);
    out->name = ui_sort_names[ui_sort_used++];
    out->age = ce_age(ui.a, record);
    out->rank = UI_ROSTER_MAX + index;
    return 1;
}

/* The order of this game's selector (`with_game` 0: a list made oldest
   first, which has no other "own" order). */
static int ui_sort_mode(int with_game) {
    int mode = story_sort_mode[ui.game];
    return !with_game && mode == VK_SORT_GAME ? VK_SORT_AGE : mode;
}

/* List `id` (`combo`: a drop-down) of item kind `kind` in the chosen order. */
static void ui_sort_list(HWND window, int id, int combo, int kind, int with_game) {
    ui_sort_used = 0;
    vk_sort_control(GetDlgItem(window, id), combo, ui_sort_mode(with_game), ui_villager_about, &kind);
}

static void ui_fill_sort(HWND window, int with_game) {
    vk_fill_sort_selector(GetDlgItem(window, IDC_UI_SORT), with_game, ui_sort_mode(with_game));
}

/* The selector changed: kept for this game; nonzero when it was it. */
static int ui_sort_changed(WPARAM wparam, HWND window) {
    if (LOWORD(wparam) != IDC_UI_SORT || HIWORD(wparam) != CBN_SELCHANGE) {
        return 0;
    }
    story_sort_mode[ui.game] = vk_sort_selected(GetDlgItem(window, IDC_UI_SORT));
    return 1;
}

/* ---- The parents dialog ------------------------------------------------ */

static void ui_select_data(HWND window, int id, int data);

/* The owner (2026-10-10): each parent is a villager of the village (living,
   or a body awaiting burial), Unknown, Joey (the default father The Tree of
   Life and New Believers give their seeded pregnancies) or Custom (a typed
   first and last name, head and body; 0 is a real head and body).  The
   Villager changes' Parents adds "No change".  A villager is read when OK
   is pressed: the parents are frozen then, as a birth records its own. */

/* Joey is in The Tree of Life and New Believers only (the "Joey" their
   seeding passes to the conception routine; no other game has the name). */
static int ui_has_joey(void) {
    return ui.game == 4 || ui.game == 5;
}

/* Joey's name: "Joey", or "Joey Joerson" when the village's villagers get
   last names ("VVFP Last Names.dll" is loaded; the owner). */
static const char *ui_joey_name(void) {
    return GetModuleHandleA("VVFP Last Names.dll") != NULL ? CE_JOEY_FULL_NAME : CE_JOEY_NAME;
}

static void ui_fill_parent_choices(HWND window, int id, int kind, int record) {
    char text[96];
    char years[16];
    int i;
    if (!ui.parents_for_spawn) {
        ui_combo_add(window, id, "No change", CE_PARENT_KEEP);
    }
    ui_combo_add(window, id, "Unknown", CE_PARENT_UNKNOWN);
    if (ui_has_joey()) {
        wsprintfA(text, "%s (the game's default father)", ui_joey_name());
        ui_combo_add(window, id, text, CE_PARENT_JOEY);
    }
    ui_combo_add(window, id, "Custom (type the name and looks below)", CE_PARENT_CUSTOM);
    for (i = 0; i < ui.roster_count; ++i) {
        wsprintfA(text, "%s (%s, %s%s)", ui.names[i], ui.roster[i].sex == STORY_SEX_MALE ? "male" : "female",
                  ui_years(ui.roster[i].age, years), ui.roster[i].dead ? ", dead" : "");
        ui_combo_add(window, id, text, UI_PARENT_RECORD + ui.roster[i].index);
    }
    SendDlgItemMessageA(window, id, CB_SETCURSEL, 0, 0);
    if (kind == CE_PARENT_VILLAGER && record >= 0 && ui_roster_position(record) >= 0) {
        ui_select_data(window, id, UI_PARENT_RECORD + record);
    } else if (kind == CE_PARENT_JOEY && !ui_has_joey()) {
        ui_select_data(window, id, CE_PARENT_CUSTOM);
    } else if (kind != CE_PARENT_VILLAGER) {
        ui_select_data(window, id, kind);
    } else {
        ui_select_data(window, id, CE_PARENT_CUSTOM);   /* the villager is gone: their name and looks, typed */
    }
}

/* The typed boxes of one parent: on for Custom only. */
static void ui_parent_boxes(HWND window, int from, int first, int last, int head, int body) {
    int custom = ui_combo_data(window, from) == CE_PARENT_CUSTOM;
    ui_enable(window, first, custom);
    ui_enable(window, last, custom);
    ui_enable(window, head, custom);
    ui_enable(window, body, custom);
}

/* A name into the first and last name boxes, split at its first space. */
static void ui_put_name(HWND window, int first, int last, const char *name) {
    char text[CE_NAME_BYTES];
    int i;
    lstrcpynA(text, name, sizeof text);
    for (i = 0; text[i] != '\0' && text[i] != ' '; ++i) {
    }
    if (text[i] == ' ') {
        text[i] = '\0';
        SetDlgItemTextA(window, last, text + i + 1);
    }
    SetDlgItemTextA(window, first, text);
}

static void ui_put_number(HWND window, int id, int value) {
    if (value != CE_KEEP) {
        SetDlgItemInt(window, id, (UINT)value, FALSE);
    }
}

/* Read one parent; 0 (after saying why) when refused.  `who` names it. */
static int ui_read_parent(HWND window, const char *who, int from, int first_id, int last_id, int head_id,
                          int body_id, char *name, int *head, int *body, int *kind, int *record) {
    char text[160];
    int data = ui_combo_data(window, from);
    name[0] = '\0';
    *head = *body = CE_KEEP;
    *record = -1;
    if (data >= UI_PARENT_RECORD) {
        const unsigned char *r = ui.a->record(data - UI_PARENT_RECORD);
        if (r == NULL || ui_roster_position(data - UI_PARENT_RECORD) < 0) {
            wsprintfA(text, "The %s chosen is no longer in the village.", who);
            ui_message(window, text);
            return 0;
        }
        ce_copy_name(name, CE_NAME_BYTES, r + ui.a->off_name, ui.a->name_bytes);
        if (lstrlenA(name) > ui.a->name_room) {
            name[ui.a->name_room] = '\0';      /* never: a villager's own name fits */
        }
        *head = *(const int *)(r + ui.a->off_head);
        *body = *(const int *)(r + ui.a->off_body);
        *kind = CE_PARENT_VILLAGER;
        *record = data - UI_PARENT_RECORD;
        return 1;
    }
    *kind = data < 0 ? CE_PARENT_KEEP : data;
    if (*kind == CE_PARENT_JOEY) {
        lstrcpynA(name, ui_joey_name(), CE_NAME_BYTES);
        *head = CE_JOEY_HEAD;
        *body = CE_JOEY_BODY;
        return 1;
    }
    if (*kind == CE_PARENT_CUSTOM) {
        char first[CE_NAME_BYTES];
        char last[CE_NAME_BYTES];
        GetDlgItemTextA(window, first_id, first, sizeof first);
        GetDlgItemTextA(window, last_id, last, sizeof last);
        if (!ce_text_ok(first, 0) || !ce_text_ok(last, 0)) {
            ui_message(window, "A name may use letters, numbers, spaces and . , ! ? : - ' only.");
            return 0;
        }
        if (first[0] == '\0' && last[0] != '\0') {
            wsprintfA(text, "Type the %s's first name too.", who);
            ui_message(window, text);
            return 0;
        }
        if (lstrlenA(first) + (last[0] ? 1 + lstrlenA(last) : 0) > ui.a->name_room) {
            wsprintfA(text, "The %s's whole name may be at most %d characters in this game.", who,
                      ui.a->name_room);
            ui_message(window, text);
            return 0;
        }
        wsprintfA(name, last[0] ? "%s %s" : "%s", first, last);
        *head = ui_number(window, head_id);
        *body = ui_number(window, body_id);
        if ((*head != CE_KEEP && (*head < 0 || *head >= ui.a->head_count))
            || (*body != CE_KEEP && (*body < 0 || *body >= ui.a->body_count))) {
            wsprintfA(text, "Heads are 0-%d and bodies 0-%d in this game.", ui.a->head_count - 1,
                      ui.a->body_count - 1);
            ui_message(window, text);
            return 0;
        }
        /* A new villager's parent is recorded whole, as a birth records one:
           a name, a head and a body (0 is a real head and body). */
        if (ui.parents_for_spawn && (name[0] == '\0' || *head == CE_KEEP || *body == CE_KEEP)) {
            wsprintfA(text, "Type the %s's first name, head and body (0 is a real head and body), "
                            "or choose Unknown.", who);
            ui_message(window, text);
            return 0;
        }
        return 1;
    }
    return 1;                                  /* No change / Unknown: nothing typed */
}

static INT_PTR CALLBACK ui_parents_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    char text[200];
    ce_change *p = &ui.parents;
    (void)lparam;
    if (message == WM_INITDIALOG) {
        int legacy;
        ui_load_roster();
        SendDlgItemMessageA(window, IDC_PA_FATHER, EM_LIMITTEXT, (WPARAM)ui.a->name_room, 0);
        SendDlgItemMessageA(window, IDC_PA_MOTHER, EM_LIMITTEXT, (WPARAM)ui.a->name_room, 0);
        SendDlgItemMessageA(window, IDC_PA_FATHER_LAST, EM_LIMITTEXT, (WPARAM)ui.a->name_room, 0);
        SendDlgItemMessageA(window, IDC_PA_MOTHER_LAST, EM_LIMITTEXT, (WPARAM)ui.a->name_room, 0);
        wsprintfA(text, "Heads 0-%d, bodies 0-%d.", ui.a->head_count - 1, ui.a->body_count - 1);
        SetDlgItemTextA(window, IDC_PA_RANGE, text);
        /* An entry made before these choices (a name or looks with no kind)
           is shown as Custom. */
        legacy = p->father_kind == CE_PARENT_KEEP
                 && (p->father_name[0] || p->father_head != CE_KEEP || p->father_body != CE_KEEP);
        ui_fill_parent_choices(window, IDC_PA_FATHER_FROM, legacy ? CE_PARENT_CUSTOM : p->father_kind,
                               p->father_record);
        legacy = p->mother_kind == CE_PARENT_KEEP
                 && (p->mother_name[0] || p->mother_head != CE_KEEP || p->mother_body != CE_KEEP);
        ui_fill_parent_choices(window, IDC_PA_MOTHER_FROM, legacy ? CE_PARENT_CUSTOM : p->mother_kind,
                               p->mother_record);
        if (ui_combo_data(window, IDC_PA_FATHER_FROM) == CE_PARENT_CUSTOM) {
            ui_put_name(window, IDC_PA_FATHER, IDC_PA_FATHER_LAST, p->father_name);
            ui_put_number(window, IDC_PA_FATHER_HEAD, p->father_head);
            ui_put_number(window, IDC_PA_FATHER_BODY, p->father_body);
        }
        if (ui_combo_data(window, IDC_PA_MOTHER_FROM) == CE_PARENT_CUSTOM) {
            ui_put_name(window, IDC_PA_MOTHER, IDC_PA_MOTHER_LAST, p->mother_name);
            ui_put_number(window, IDC_PA_MOTHER_HEAD, p->mother_head);
            ui_put_number(window, IDC_PA_MOTHER_BODY, p->mother_body);
        }
        ui_parent_boxes(window, IDC_PA_FATHER_FROM, IDC_PA_FATHER, IDC_PA_FATHER_LAST, IDC_PA_FATHER_HEAD,
                        IDC_PA_FATHER_BODY);
        ui_parent_boxes(window, IDC_PA_MOTHER_FROM, IDC_PA_MOTHER, IDC_PA_MOTHER_LAST, IDC_PA_MOTHER_HEAD,
                        IDC_PA_MOTHER_BODY);
        ui_fill_sort(window, 1);
        ui_sort_list(window, IDC_PA_FATHER_FROM, 1, UI_SORT_PARENT, 1);
        ui_sort_list(window, IDC_PA_MOTHER_FROM, 1, UI_SORT_PARENT, 1);
        vk_fit_dropped_width(GetDlgItem(window, IDC_PA_FATHER_FROM));
        vk_fit_dropped_width(GetDlgItem(window, IDC_PA_MOTHER_FROM));
        SetDlgItemTextA(window, IDC_PA_NOTE,
                        ui.parents_for_spawn
                            ? "Recorded as a birth records its parents: in the logs, the Family Tree and the "
                              "Matchmaker. A buried villager: choose Custom and type their name and looks."
                            : "Custom: a blank box is no change. Unknown clears that parent. A buried "
                              "villager: choose Custom and type their name and looks.");
        return TRUE;
    }
    if (message == WM_COMMAND && ui_sort_changed(wparam, window)) {
        ui_sort_list(window, IDC_PA_FATHER_FROM, 1, UI_SORT_PARENT, 1);
        ui_sort_list(window, IDC_PA_MOTHER_FROM, 1, UI_SORT_PARENT, 1);
        return TRUE;
    }
    if (message == WM_COMMAND && HIWORD(wparam) == CBN_SELCHANGE
        && (LOWORD(wparam) == IDC_PA_FATHER_FROM || LOWORD(wparam) == IDC_PA_MOTHER_FROM)) {
        ui_parent_boxes(window, IDC_PA_FATHER_FROM, IDC_PA_FATHER, IDC_PA_FATHER_LAST, IDC_PA_FATHER_HEAD,
                        IDC_PA_FATHER_BODY);
        ui_parent_boxes(window, IDC_PA_MOTHER_FROM, IDC_PA_MOTHER, IDC_PA_MOTHER_LAST, IDC_PA_MOTHER_HEAD,
                        IDC_PA_MOTHER_BODY);
        return TRUE;
    }
    if (message == WM_COMMAND && LOWORD(wparam) == IDOK) {
        ce_change read = *p;
        if (!ui_read_parent(window, "father", IDC_PA_FATHER_FROM, IDC_PA_FATHER, IDC_PA_FATHER_LAST,
                            IDC_PA_FATHER_HEAD, IDC_PA_FATHER_BODY, read.father_name, &read.father_head,
                            &read.father_body, &read.father_kind, &read.father_record)
            || !ui_read_parent(window, "mother", IDC_PA_MOTHER_FROM, IDC_PA_MOTHER, IDC_PA_MOTHER_LAST,
                               IDC_PA_MOTHER_HEAD, IDC_PA_MOTHER_BODY, read.mother_name, &read.mother_head,
                               &read.mother_body, &read.mother_kind, &read.mother_record)) {
            return TRUE;
        }
        read.parents_set = read.father_kind != CE_PARENT_KEEP || read.mother_kind != CE_PARENT_KEEP;
        if (read.father_kind == CE_PARENT_CUSTOM && read.father_name[0] == '\0'
            && read.father_head == CE_KEEP && read.father_body == CE_KEEP) {
            read.father_kind = CE_PARENT_KEEP;    /* Custom with nothing typed: no change */
        }
        if (read.mother_kind == CE_PARENT_CUSTOM && read.mother_name[0] == '\0'
            && read.mother_head == CE_KEEP && read.mother_body == CE_KEEP) {
            read.mother_kind = CE_PARENT_KEEP;
        }
        read.parents_set = read.father_kind != CE_PARENT_KEEP || read.mother_kind != CE_PARENT_KEEP;
        *p = read;
        EndDialog(window, IDOK);
        return TRUE;
    }
    if ((message == WM_COMMAND && LOWORD(wparam) == IDCANCEL) || message == WM_CLOSE) {
        EndDialog(window, IDCANCEL);
        return TRUE;
    }
    return FALSE;
}

/* What the chosen parents are, for a dialog's note and the lists: "father
   Joey, mother Ana" -- "unknown" for Unknown, nothing for No change. */
static void ui_parents_words(const ce_change *p, char *out) {
    char *at = out;
    out[0] = '\0';
    if (!p->parents_set) {
        return;
    }
    if (p->father_kind == CE_PARENT_UNKNOWN) {
        at += wsprintfA(at, "father unknown");
    } else if (p->father_name[0] != '\0' || p->father_head != CE_KEEP || p->father_body != CE_KEEP) {
        at += wsprintfA(at, "father %s", p->father_name[0] ? p->father_name : "(looks)");
    }
    if (p->mother_kind == CE_PARENT_UNKNOWN) {
        at += wsprintfA(at, "%smother unknown", at != out ? ", " : "");
    } else if (p->mother_name[0] != '\0' || p->mother_head != CE_KEEP || p->mother_body != CE_KEEP) {
        at += wsprintfA(at, "%smother %s", at != out ? ", " : "", p->mother_name[0] ? p->mother_name : "(looks)");
    }
}

/* ---- The unborn baby's father dialog ------------------------------------ */

static INT_PTR CALLBACK ui_unborn_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    char text[96];
    (void)lparam;
    if (message == WM_INITDIALOG) {
        SendDlgItemMessageA(window, IDC_UB_NAME, EM_LIMITTEXT, (WPARAM)ui.a->name_room, 0);
        wsprintfA(text, "Heads 0-%d, bodies 0-%d.", ui.a->head_count - 1, ui.a->body_count - 1);
        SetDlgItemTextA(window, IDC_UB_RANGE, text);
        return TRUE;
    }
    if (message == WM_COMMAND && LOWORD(wparam) == IDOK) {
        ce_change *u = &ui.unborn;
        int head = ui_number(window, IDC_UB_HEAD);
        int body = ui_number(window, IDC_UB_BODY);
        GetDlgItemTextA(window, IDC_UB_NAME, u->unborn_name, CE_NAME_BYTES);
        if (!ce_text_ok(u->unborn_name, 0)) {
            ui_message(window, "A name may use letters, numbers, spaces and . , ! ? : - ' only.");
            return TRUE;
        }
        if (lstrlenA(u->unborn_name) > ui.a->name_room) {
            wsprintfA(text, "A name may be at most %d characters in this game.", ui.a->name_room);
            ui_message(window, text);
            return TRUE;
        }
        if ((head != CE_KEEP && (head < 0 || head >= ui.a->head_count))
            || (body != CE_KEEP && (body < 0 || body >= ui.a->body_count))) {
            ui_message(window, "A head or body is out of range for this game.");
            return TRUE;
        }
        u->unborn_head = head;
        u->unborn_body = body;
        u->unborn_set = u->unborn_name[0] != '\0' || head != CE_KEEP || body != CE_KEEP;
        EndDialog(window, IDOK);
        return TRUE;
    }
    if ((message == WM_COMMAND && LOWORD(wparam) == IDCANCEL) || message == WM_CLOSE) {
        EndDialog(window, IDCANCEL);
        return TRUE;
    }
    return FALSE;
}

/* ---- The villager changes dialog --------------------------------------- */

static unsigned int ui_toggles(HWND window) {
    unsigned int toggles = 0;
    int i;
    for (i = 0; i < UI_TOGGLES; ++i) {
        if (IsDlgButtonChecked(window, UI_TOGGLE_IDS[i]) == BST_CHECKED) {
            toggles |= UI_TOGGLE_BITS[i];
        }
    }
    return toggles;
}

/* The chosen villagers: the list's selection combined with the toggles,
   each villager once (story_resolve_targets). */
static int ui_targets(HWND window, int *out) {
    unsigned char picked[UI_ROSTER_MAX];
    int i;
    memset(picked, 0, sizeof picked);
    for (i = 0; i < ui.roster_count; ++i) {
        if (SendDlgItemMessageA(window, IDC_CH_LIST, LB_GETSEL, (WPARAM)i, 0) > 0) {
            int position = (int)SendDlgItemMessageA(window, IDC_CH_LIST, LB_GETITEMDATA, (WPARAM)i, 0);
            if (position >= 0 && position < ui.roster_count) {
                picked[position] = 1;
            }
        }
    }
    return story_resolve_targets(ui.roster, ui.roster_count, picked, ui_toggles(window),
                                 ui.a->adult_age, out, UI_ROSTER_MAX);
}

/* The draft's entry for villager `index`, NULL when the event has none. */
static const ce_change *ui_draft_entry(int index) {
    int i;
    for (i = 0; i < ui.draft.change_count; ++i) {
        if (ui.draft.changes[i].index == index) {
            return &ui.draft.changes[i];
        }
    }
    return NULL;
}

/* Whether the entry already ends the villager: dies, disappears or health 0. */
static int ui_entry_is_final(const ce_change *c) {
    return c->fate != CE_FATE_NONE || c->health == 0;
}

static void ui_show_count(HWND window) {
    int targets[UI_ROSTER_MAX];
    char text[256];
    int n = ui_targets(window, targets);
    int dead = 0;
    int combined = 0;
    int final = 0;
    int i;
    for (i = 0; i < n; ++i) {
        int position = ui_roster_position(targets[i]);
        const ce_change *entry = ui_draft_entry(targets[i]);
        dead += position >= 0 && ui.roster[position].dead;
        combined += entry != NULL;
        final += entry != NULL && ui_entry_is_final(entry);
    }
    if (dead > 0) {
        wsprintfA(text, dead == 1 ? "%d chosen (1 skeleton will be revived first)."
                                  : "%d chosen (%d skeletons will be revived first).", n, dead);
    } else {
        wsprintfA(text, n == 1 ? "1 villager chosen." : "%d villagers chosen.", n);
    }
    /* A villager who already has changes in this event: the new ones are
       combined with them (nothing is lost). */
    if (combined > 0 && ui.change_editing < 0) {
        char *p = text + lstrlenA(text);
        p += wsprintfA(p, combined == 1 ? " 1 already has changes in this event: they are combined, "
                                          "and a later entry overrides the same field."
                                        : " %d already have changes in this event: they are combined, "
                                          "and a later entry overrides the same field.", combined);
        if (final > 0) {
            p += wsprintfA(p, final == 1 ? " 1 already dies or disappears: other changes to them are ignored."
                                         : " %d already die or disappear: other changes to them are ignored.", final);
        }
    }
    SetDlgItemTextA(window, IDC_CH_COUNT, text);
}

static int ui_change_is_empty(const ce_change *c) {
    int i;
    if (c->fate != CE_FATE_NONE || c->sick || c->litter != 0 || c->unborn_set || c->head != CE_KEEP
        || c->body != CE_KEEP || c->pref_op_count > 0 || c->title_op != CE_TITLE_KEEP
        || c->mask != CE_KEEP || c->status != CE_KEEP || c->behaviour != CE_KEEP
        || c->faith != CE_KEEP || c->health != CE_KEEP || c->parents_set) {
        return 0;
    }
    for (i = 0; i < CE_SKILLS; ++i) {
        if (c->skills[i] != CE_KEEP) {
            return 0;
        }
    }
    return 1;
}

static void ce_change_init(ce_change *c) {
    int i;
    memset(c, 0, sizeof *c);
    c->index = -1;
    c->father = -1;
    c->head = c->body = CE_KEEP;
    c->pref_op_count = 0;
    for (i = 0; i < CE_SKILLS; ++i) {
        c->skills[i] = CE_KEEP;
    }
    c->mask = c->status = c->behaviour = CE_KEEP;
    c->father_head = c->father_body = c->mother_head = c->mother_body = CE_KEEP;
    c->unborn_head = c->unborn_body = CE_KEEP;
    c->unborn_skill = c->unborn_skill_value = CE_KEEP;
    c->faith = CE_KEEP;
    c->health = CE_KEEP;
    c->father_kind = c->mother_kind = CE_PARENT_KEEP;
    c->father_record = c->mother_record = -1;
}

static void ce_merge_into(ce_change *c, const ce_change *t, unsigned int fingerprint);

/* The index of the last like/dislike change in `c` of one kind (a like or
   dislike, an add or a removal), -1 for none. */
static int ce_pref_last(const ce_change *c, int dislike, int remove) {
    int i;
    for (i = c->pref_op_count - 1; i >= 0; --i) {
        if (((c->pref_ops[i] & CE_PREF_DISLIKE) != 0) == (dislike != 0)
            && ((c->pref_ops[i] & CE_PREF_REMOVE) != 0) == (remove != 0)) {
            return i;
        }
    }
    return -1;
}

/* The preference of that last change, -1 for none (the dialogs' combos). */
static int ce_pref_last_value(const ce_change *c, int dislike, int remove) {
    int i = ce_pref_last(c, dislike, remove);
    return i < 0 ? -1 : CE_PREF_VALUE(c->pref_ops[i]);
}

static void ce_pref_drop(ce_change *c, int at) {
    memmove(&c->pref_ops[at], &c->pref_ops[at + 1], (size_t)(c->pref_op_count - at - 1) * sizeof(int));
    --c->pref_op_count;
    c->pref_ops[c->pref_op_count] = 0;        /* (the emptied place reads as nothing) */
}

/* Append one like/dislike change.  The same list and preference changed
   again replaces the earlier change (the later entry wins), so one villager
   holds at most one change per preference.  0 when there is no room for
   another (CE_MAX_PREF_OPS). */
static int ce_pref_put(ce_change *c, int dislike, int remove, int value) {
    int i;
    if (value < 0) {
        return 1;
    }
    for (i = c->pref_op_count - 1; i >= 0; --i) {
        if (CE_PREF_VALUE(c->pref_ops[i]) == value
            && ((c->pref_ops[i] & CE_PREF_DISLIKE) != 0) == (dislike != 0)) {
            ce_pref_drop(c, i);
        }
    }
    if (c->pref_op_count >= CE_MAX_PREF_OPS) {
        return 0;
    }
    c->pref_ops[c->pref_op_count++] = CE_PREF_OP(dislike, remove, value);
    return 1;
}

/* The dialog's own like/dislike choices (each combo's one preference), in
   the order the game has always applied them: removals, then additions. */
static int ce_pref_merge(ce_change *c, const ce_change *t) {
    int ok = 1;
    int i;
    for (i = 0; i < t->pref_op_count; ++i) {
        int op = t->pref_ops[i];
        ok &= ce_pref_put(c, (op & CE_PREF_DISLIKE) != 0, (op & CE_PREF_REMOVE) != 0, CE_PREF_VALUE(op));
    }
    return ok;
}

/* Merge `t` (the dialog's changes) into the draft's entry for villager
   `index`, creating it.  The same villager's earlier entries all stay: a
   like or dislike is added to the ones already there, and a field `t` sets
   replaces the earlier value of that same field (the later entry wins).
   0 (and nothing changed) when the event or the villager has no room. */
static int ce_merge(ce_event *e, const ce_change *t, int index, unsigned int fingerprint) {
    ce_change *c = NULL;
    ce_change before;
    int created = 0;
    int i;
    for (i = 0; i < e->change_count; ++i) {
        if (e->changes[i].index == index) {
            c = &e->changes[i];
            break;
        }
    }
    if (c == NULL) {
        if (e->change_count >= CE_MAX_CHANGES) {
            return 0;
        }
        c = &e->changes[e->change_count++];
        ce_change_init(c);
        c->index = index;
        created = 1;
    }
    before = *c;
    if (!ce_pref_merge(c, t)) {
        *c = before;
        if (created) {
            --e->change_count;
        }
        return 0;
    }
    ce_merge_into(c, t, fingerprint);
    return 1;
}

/* Edit: the draft's entry `position` replaced by `t`, in place (the owner:
   "OK replaces the entry in place").  The dialog shows the last like,
   remove-a-like, dislike and remove-a-dislike change of a combined entry,
   so those four are what t's choices replace; the entry's other like and
   dislike changes (from earlier entries that were combined) stay.  All four
   replacements are worked out from the ORIGINAL list, then applied and
   de-duplicated together (a later change of a preference wins), so no
   change is lost to the order the four are visited in.  0 (the entry left
   exactly as it was) when the result needs more than CE_MAX_PREF_OPS. */
static int ce_replace(ce_event *e, int position, const ce_change *t, unsigned int fingerprint) {
    ce_change *c = &e->changes[position];
    int ops[CE_MAX_PREF_OPS + 4];
    int shown[4];
    int chosen[4];
    int count = 0;
    int k;
    int i;
    int j;
    for (k = 0; k < 4; ++k) {
        shown[k] = ce_pref_last(c, k >> 1, k & 1);
        chosen[k] = ce_pref_last_value(t, k >> 1, k & 1);
    }
    for (i = 0; i < c->pref_op_count; ++i) {
        int op = c->pref_ops[i];
        for (k = 0; k < 4 && shown[k] != i; ++k) {
        }
        if (k < 4) {
            if (chosen[k] < 0) {
                continue;                              /* cleared in the dialog */
            }
            op = CE_PREF_OP(k >> 1, k & 1, chosen[k]); /* changed: in the same place */
        }
        ops[count++] = op;
    }
    for (k = 0; k < 4; ++k) {
        if (shown[k] < 0 && chosen[k] >= 0) {
            ops[count++] = CE_PREF_OP(k >> 1, k & 1, chosen[k]);   /* newly chosen: last */
        }
    }
    /* One change per list and preference: the last one wins. */
    for (i = 0; i < count; ++i) {
        for (j = i + 1; j < count; ++j) {
            if (((ops[i] ^ ops[j]) & (CE_PREF_DISLIKE | 0xFF)) == 0) {
                break;
            }
        }
        if (j < count) {
            memmove(&ops[i], &ops[i + 1], (size_t)(count - i - 1) * sizeof(int));
            --count;
            --i;
        }
    }
    if (count > CE_MAX_PREF_OPS) {
        return 0;
    }
    {
        int index = c->index;
        ce_change_init(c);
        c->index = index;
    }
    c->pref_op_count = count;
    memcpy(c->pref_ops, ops, (size_t)count * sizeof(int));
    ce_merge_into(c, t, fingerprint);
    return 1;
}
static void ce_merge_into(ce_change *c, const ce_change *t, unsigned int fingerprint) {
    int i;
    c->fingerprint = fingerprint;
    if (t->fate != CE_FATE_NONE) c->fate = t->fate;
    if (t->sick) c->sick = 1;
    if (t->litter != 0) {
        c->litter = t->litter;
        c->father = t->father;
        c->father_fingerprint = t->father_fingerprint;
    }
    if (t->unborn_set) {
        c->unborn_set = 1;
        if (t->unborn_name[0]) lstrcpynA(c->unborn_name, t->unborn_name, CE_NAME_BYTES);
        if (t->unborn_head != CE_KEEP) c->unborn_head = t->unborn_head;
        if (t->unborn_body != CE_KEEP) c->unborn_body = t->unborn_body;
    }
    if (t->head != CE_KEEP) c->head = t->head;
    if (t->body != CE_KEEP) c->body = t->body;
    for (i = 0; i < CE_SKILLS; ++i) {
        if (t->skills[i] != CE_KEEP) c->skills[i] = t->skills[i];
    }
    if (t->title_op != CE_TITLE_KEEP) {
        c->title_op = t->title_op;
        memset(c->title, 0, sizeof c->title);
        lstrcpynA(c->title, t->title, sizeof c->title);
    }
    if (t->mask != CE_KEEP) c->mask = t->mask;
    if (t->status != CE_KEEP) c->status = t->status;
    if (t->faith != CE_KEEP) c->faith = t->faith;
    if (t->behaviour != CE_KEEP) c->behaviour = t->behaviour;
    if (t->health != CE_KEEP) c->health = t->health;
    if (t->parents_set) {
        c->parents_set = 1;
        /* Each parent the dialog chose replaces the earlier choice whole
           (a villager, Joey or Unknown is one choice, never mixed). */
        if (t->father_kind != CE_PARENT_KEEP && t->father_kind != CE_PARENT_CUSTOM) {
            c->father_name[0] = '\0';
            c->father_head = c->father_body = CE_KEEP;
        }
        if (t->mother_kind != CE_PARENT_KEEP && t->mother_kind != CE_PARENT_CUSTOM) {
            c->mother_name[0] = '\0';
            c->mother_head = c->mother_body = CE_KEEP;
        }
        if (t->father_kind != CE_PARENT_KEEP) {
            c->father_kind = t->father_kind;
            c->father_record = t->father_record;
        }
        if (t->mother_kind != CE_PARENT_KEEP) {
            c->mother_kind = t->mother_kind;
            c->mother_record = t->mother_record;
        }
        if (t->father_name[0]) lstrcpynA(c->father_name, t->father_name, CE_NAME_BYTES);
        if (t->mother_name[0]) lstrcpynA(c->mother_name, t->mother_name, CE_NAME_BYTES);
        if (t->father_head != CE_KEEP) c->father_head = t->father_head;
        if (t->father_body != CE_KEEP) c->father_body = t->father_body;
        if (t->mother_head != CE_KEEP) c->mother_head = t->mother_head;
        if (t->mother_body != CE_KEEP) c->mother_body = t->mother_body;
    }
}

/* Read the changes dialog into `t`; 0 (after saying why) when a value is
   refused. */
static int ui_read_changes(HWND window, ce_change *t, const int *targets, int count) {
    char text[64];
    int i;
    ce_change_init(t);
    t->fate = ui_combo_data(window, IDC_CH_FATE);
    if (t->fate < 0) t->fate = CE_FATE_NONE;
    t->sick = IsDlgButtonChecked(window, IDC_CH_SICK) == BST_CHECKED;
    t->litter = ui_combo_data(window, IDC_CH_PREGNANCY);
    if (t->litter < CE_LITTER_CANCEL || t->litter > 3) t->litter = 0;
    t->father = ui_combo_data(window, IDC_CH_FATHER);
    if (t->litter > 0 && t->father >= 0) {
        const unsigned char *father = ui.a->record(t->father);
        t->father_fingerprint = father != NULL ? ce_identity(ui.a, father) : 0;
    } else {
        t->father = -1;
    }
    t->head = ui_number(window, IDC_CH_HEAD);
    t->body = ui_number(window, IDC_CH_BODY);
    if ((t->head != CE_KEEP && (t->head < 0 || t->head >= ui.a->head_count))
        || (t->body != CE_KEEP && (t->body < 0 || t->body >= ui.a->body_count))) {
        wsprintfA(text, "Heads are 0-%d and bodies 0-%d in this game.",
                  ui.a->head_count - 1, ui.a->body_count - 1);
        ui_message(window, text);
        return 0;
    }
    /* removals, then additions (the order the game has always applied them) */
    (void)ce_pref_put(t, 0, 1, ui_combo_data(window, IDC_CH_LIKE_REMOVE));
    (void)ce_pref_put(t, 1, 1, ui_combo_data(window, IDC_CH_DISLIKE_REMOVE));
    (void)ce_pref_put(t, 0, 0, ui_combo_data(window, IDC_CH_LIKE_ADD));
    (void)ce_pref_put(t, 1, 0, ui_combo_data(window, IDC_CH_DISLIKE_ADD));
    for (i = 0; i < ui.a->skill_count && i < CE_SKILLS; ++i) {
        t->skills[i] = ui_number(window, IDC_CH_SKILL_FIRST + i);
        if (t->skills[i] != CE_KEEP && (t->skills[i] < 0 || t->skills[i] > 100)) {
            ui_message(window, "Skills are 0-100.");
            return 0;
        }
    }
    if (IsDlgButtonChecked(window, IDC_CH_TITLE_CLEAR) == BST_CHECKED) {
        t->title_op = CE_TITLE_CLEAR;
    } else {
        GetDlgItemTextA(window, IDC_CH_TITLE, t->title, sizeof t->title);
        if (t->title[0] != '\0') {
            if (!ce_text_ok(t->title, 0) || !vv_title_valid(t->title)) {
                ui_message(window, "A title is 1-31 letters, numbers, spaces and . , ! ? : - ' only.");
                return 0;
            }
            t->title_op = CE_TITLE_SET;
        }
    }
    t->mask = ui_combo_data(window, IDC_CH_MASK);
    if (!(ui.a->caps & CAP_MASK)) t->mask = CE_KEEP;
    t->status = ui_combo_data(window, IDC_CH_STATUS);
    if (!(ui.a->caps & CAP_STATUS)) t->status = CE_KEEP;
    if (t->litter > 0) {
        /* A New Home's Golden Child in a pregnancy (the owner: risky actions
           allowed, "Do this at your own risk"). */
        int golden = t->father >= 0 && ui_roster_position(t->father) >= 0
                     && ui.roster[ui_roster_position(t->father)].kind == STORY_KIND_GOLDEN_CHILD;
        int i;
        for (i = 0; i < count && !golden; ++i) {
            int position = ui_roster_position(targets[i]);
            golden = position >= 0 && ui.roster[position].kind == STORY_KIND_GOLDEN_CHILD;
        }
        if (golden && !ui_risk(window, "The Golden Child never carries or fathers a baby in the game. "
                                  "A baby with the Golden Child as a parent is born as another Golden "
                                  "Child, which can confuse the Golden Child's puzzle.")) {
            return 0;
        }
    }
    if (t->status != CE_KEEP && ui.a->status_note != NULL) {
        /* The owner (2026-10-06): purple, the Heathen Chief and the Heathen
           Mommy for anyone, a puzzle's own Heathen included, "with a 'do at
           your own risk' message": the statuses past the masks, or any type
           for a Heathen the game itself made one of those. */
        int risky = t->status >= ui.a->status_risky_from;
        int i;
        /* Any change but "Becomes a Heathen" (which a Heathen already is) to
           one of the game's own purple, Chief or Mommy Heathens. */
        for (i = 0; i < count && !risky && t->status != 1; ++i) {
            int position = ui_roster_position(targets[i]);
            int kind = position >= 0 ? ui.roster[position].kind : STORY_KIND_NONE;
            risky = kind == STORY_KIND_HEATHEN_PURPLE || kind == STORY_KIND_HEATHEN_CHIEF
                    || kind == STORY_KIND_HEATHEN_MOMMY;
        }
        if (risky && !ui_risk(window, ui_w_whole(ui.a->status_note))) {
            return 0;
        }
    }
    if (ui.a->caps & CAP_FAITH) {
        t->faith = ui_signed_number(window, IDC_CH_FAITH);
        if (t->faith != CE_KEEP && (t->faith < CE_FAITH_MIN || t->faith > CE_FAITH_MAX)) {
            ui_message(window, "Faith is -100 to 100.");
            return 0;
        }
    }
    t->behaviour = ui_combo_data(window, IDC_CH_BEHAVIOUR);
    if (!(ui.a->caps & CAP_BEHAVIOUR)) t->behaviour = CE_KEEP;
    if (t->behaviour >= 0 && t->behaviour < ui.a->behaviour_count
        && ui.a->behaviours[t->behaviour].unsafe != NULL) {
        /* The owner (2026-10-21): an (Unsafe) action is offered with its
           reason and the advice to back up the save first. */
        static char reason[768];
        const ce_action *act = &ui.a->behaviours[t->behaviour];
        wsprintfA(reason, "\"%s\": %s.%s\r\n\r\nBack up the save first (Back Up Saves in the patcher).",
                  ui_w(act->label), ui_w(act->unsafe),
                  act->supply != NULL || act->kind == ACT_DROP ? " If what it needs is not there when the event happens, the "
                                                "villager is not changed instead of the game crashing." : "");
        if (!ui_risk(window, reason)) {
            return 0;
        }
    }
    if (ui.unborn_chosen && ui.unborn.unborn_set && (ui.a->caps & CAP_UNBORN)) {
        t->unborn_set = 1;
        lstrcpynA(t->unborn_name, ui.unborn.unborn_name, CE_NAME_BYTES);
        t->unborn_head = ui.unborn.unborn_head;
        t->unborn_body = ui.unborn.unborn_body;
    }
    t->health = ui_number(window, IDC_CH_HEALTH);
    if (t->health != CE_KEEP && (t->health < 0 || t->health > CE_HEALTH_MAX)) {
        ui_message(window, "Health is 0-100 (0 kills the villager).");
        return 0;
    }
    if (ui.parents_chosen && ui.parents.parents_set) {
        t->parents_set = 1;
        lstrcpynA(t->father_name, ui.parents.father_name, CE_NAME_BYTES);
        lstrcpynA(t->mother_name, ui.parents.mother_name, CE_NAME_BYTES);
        t->father_head = ui.parents.father_head;
        t->father_body = ui.parents.father_body;
        t->mother_head = ui.parents.mother_head;
        t->mother_body = ui.parents.mother_body;
        t->father_kind = ui.parents.father_kind;
        t->mother_kind = ui.parents.mother_kind;
        t->father_record = ui.parents.father_record;
        t->mother_record = ui.parents.mother_record;
        for (i = 0; i < count; ++i) {
            if ((t->father_kind == CE_PARENT_VILLAGER && t->father_record == targets[i])
                || (t->mother_kind == CE_PARENT_VILLAGER && t->mother_record == targets[i])) {
                /* The logs' family trees would hold a villager as their own
                   parent. */
                ui_message(window, "A villager can not be their own parent.");
                return 0;
            }
        }
    }
    if (count == 0) {
        ui_message(window, "Choose at least one villager (or tick a group).");
        return 0;
    }
    if (ui_change_is_empty(t)) {
        ui_message(window, "Choose at least one change.");
        return 0;
    }
    if (t->litter > 0) {
        for (i = 0; i < count; ++i) {
            if (t->father == targets[i]) {
                /* The logs' family trees would hold a villager as their own
                   parent. */
                ui_message(window, "A villager can not be the father of their own baby.");
                return 0;
            }
        }
    }
    return 1;
}

static void ui_setup_changes(HWND window) {
    const ce_adapter *a = ui.a;
    char text[256];
    char years[16];
    int i;
    int widest = 0;
    RECT extent;
    ui_load_roster();
    for (i = 0; i < ui.roster_count; ++i) {
        int row;
        const unsigned char *record = a->record(ui.roster[i].index);
        const char *custom = titles_lookup(ui.game, record);
        const char *role = NULL;
        /* The label is read live, as the list opens: the game's own role
           (Golden Child, Esteemed Elder and totem, Tribal Chief, faction). */
        ce_role(a, record, &role);
        if (ui.roster[i].dead) {
            role = "skeleton";              /* revived first if chosen */
        }
        wsprintfA(text, "%s (%s, %s)%s%s%s%s%s", ui.names[i],
                  ui.roster[i].sex == STORY_SEX_MALE ? "male" : "female",
                  ui_years(ui.roster[i].age, years),
                  role != NULL ? " [" : "", role != NULL ? role : "", role != NULL ? "]" : "",
                  custom != NULL ? " - " : "", custom != NULL ? custom : "");
        row = (int)SendDlgItemMessageA(window, IDC_CH_LIST, LB_ADDSTRING, 0, (LPARAM)text);
        SendDlgItemMessageA(window, IDC_CH_LIST, LB_SETITEMDATA, (WPARAM)row, (LPARAM)i);
        if (lstrlenA(text) > widest) {
            widest = lstrlenA(text);
        }
    }
    /* A long role label (VV2's "Esteemed Elder, totem: ...") is wider than
       the list: it scrolls sideways to the end of the longest row.  Four
       dialog units are the dialog font's average character, and Segoe UI
       is narrower than average for the lower-case text the rows hold, so
       a generous 5 per character reaches the end. */
    SetRect(&extent, 0, 0, widest * 5 + 8, 0);
    MapDialogRect(window, &extent);
    SendDlgItemMessageA(window, IDC_CH_LIST, LB_SETHORIZONTALEXTENT, (WPARAM)extent.right, 0);
    /* The Heathen toggles: New Believers only, the one game with Heathens. */
    ShowWindow(GetDlgItem(window, UI_TOGGLE_IDS[UI_SKELETONS_TOGGLE]),
               (a->caps & CAP_REVIVE) ? SW_SHOW : SW_HIDE);
    for (i = UI_HEATHEN_TOGGLE; i < UI_TOGGLES; ++i) {
        ShowWindow(GetDlgItem(window, UI_TOGGLE_IDS[i]), ui.game == 5 ? SW_SHOW : SW_HIDE);
    }
    ui_combo_add(window, IDC_CH_FATE, "No change", CE_FATE_NONE);
    if (a->caps & CAP_KILL) ui_combo_add(window, IDC_CH_FATE, "Dies (leaves a skeleton)", CE_FATE_KILL);
    if (a->caps & CAP_VANISH) ui_combo_add(window, IDC_CH_FATE, "Disappears (no skeleton)", CE_FATE_VANISH);
    SendDlgItemMessageA(window, IDC_CH_FATE, CB_SETCURSEL, 0, 0);
    ui_combo_add(window, IDC_CH_PREGNANCY, "No change", 0);
    if (a->caps & CAP_CANCEL) {
        ui_combo_add(window, IDC_CH_PREGNANCY, "Not pregnant (0 babies)", CE_LITTER_CANCEL);
    }
    ui_combo_add(window, IDC_CH_PREGNANCY, "Pregnant with a baby", 1);
    ui_combo_add(window, IDC_CH_PREGNANCY, "Pregnant with twins", 2);
    ui_combo_add(window, IDC_CH_PREGNANCY, "Pregnant with triplets", 3);
    SendDlgItemMessageA(window, IDC_CH_PREGNANCY, CB_SETCURSEL, 0, 0);
    ui_combo_add(window, IDC_CH_FATHER, "Unknown", -1);
    /* Any living villager may be named the father: the conception copies
       his name, looks and family, whatever his sex or age. */
    for (i = 0; i < ui.roster_count; ++i) {
        if (!ui.roster[i].dead) {
            ui_combo_add(window, IDC_CH_FATHER, ui.names[i], ui.roster[i].index);
        }
    }
    SendDlgItemMessageA(window, IDC_CH_FATHER, CB_SETCURSEL, 0, 0);
    wsprintfA(text, "heads 0-%d, bodies 0-%d", a->head_count - 1, a->body_count - 1);
    SetDlgItemTextA(window, IDC_CH_LOOK_RANGE, text);
    ui_fill_prefs(window, IDC_CH_LIKE_ADD, "No change");
    ui_fill_prefs(window, IDC_CH_LIKE_REMOVE, "No change");
    ui_fill_prefs(window, IDC_CH_DISLIKE_ADD, "No change");
    ui_fill_prefs(window, IDC_CH_DISLIKE_REMOVE, "No change");
    for (i = 0; i < CE_SKILLS; ++i) {
        int shown = (a->caps & CAP_SKILLS) && i < a->skill_count;
        SetDlgItemTextA(window, IDC_CH_SKILL_LABEL_FIRST + i, shown ? a->skill_names[i] : "");
        ShowWindow(GetDlgItem(window, IDC_CH_SKILL_FIRST + i), shown ? SW_SHOW : SW_HIDE);
    }
    SendDlgItemMessageA(window, IDC_CH_TITLE, EM_LIMITTEXT, VV_TITLE_MAX, 0);
    if (a->caps & CAP_MASK) {
        ui_fill_masks(window, IDC_CH_MASK, "No change");
    }
    ui_fill_choices(window, IDC_CH_STATUS, a->statuses, a->status_count);
    ui_fill_behaviours(window, a);

    ui_enable(window, IDC_CH_FATE, (a->caps & (CAP_KILL | CAP_VANISH)) != 0);
    ui_enable(window, IDC_CH_SICK, (a->caps & CAP_SICK) != 0);
    ui_enable(window, IDC_CH_PREGNANCY, (a->caps & CAP_PREGNANT) != 0);
    ui_enable(window, IDC_CH_FATHER, (a->caps & CAP_PREGNANT) != 0);
    ui_enable(window, IDC_CH_HEAD, (a->caps & CAP_APPEARANCE) != 0);
    ui_enable(window, IDC_CH_BODY, (a->caps & CAP_APPEARANCE) != 0);
    ui_enable(window, IDC_CH_LIKE_ADD, (a->caps & CAP_PREFS) != 0);
    ui_enable(window, IDC_CH_LIKE_REMOVE, (a->caps & CAP_PREFS) != 0);
    ui_enable(window, IDC_CH_DISLIKE_ADD, (a->caps & CAP_PREFS) != 0);
    ui_enable(window, IDC_CH_DISLIKE_REMOVE, (a->caps & CAP_PREFS) != 0);
    ui_enable(window, IDC_CH_TITLE, (a->caps & CAP_TITLE) != 0);
    ui_enable(window, IDC_CH_TITLE_CLEAR, (a->caps & CAP_TITLE) != 0);
    ui_enable(window, IDC_CH_MASK, (a->caps & CAP_MASK) != 0);
    ui_enable(window, IDC_CH_STATUS, (a->caps & CAP_STATUS) != 0);
    ShowWindow(GetDlgItem(window, IDC_CH_FAITH), (a->caps & CAP_FAITH) ? SW_SHOW : SW_HIDE);
    ShowWindow(GetDlgItem(window, IDC_CH_FAITH_LABEL), (a->caps & CAP_FAITH) ? SW_SHOW : SW_HIDE);
    ShowWindow(GetDlgItem(window, IDC_CH_FAITH_NOTE), (a->caps & CAP_FAITH) ? SW_SHOW : SW_HIDE);
    ui_enable(window, IDC_CH_BEHAVIOUR, (a->caps & CAP_BEHAVIOUR) != 0);
    ui_enable(window, IDC_CH_PARENTS, (a->caps & CAP_PARENTS) != 0 && a->parents_supported());
    ui_enable(window, IDC_CH_UNBORN, (a->caps & CAP_UNBORN) != 0);
    SetDlgItemTextA(window, IDC_CH_NOTE,
                    "A villager who dies or disappears gets no other change. A pregnancy that "
                    "is already on its way changes its number of babies. \"Not in this "
                    "game...\" lists what is unavailable.");
    SendDlgItemMessageA(window, IDC_CH_HEALTH, EM_LIMITTEXT, 3, 0);
    SetDlgItemTextA(window, IDC_CH_HEALTH_NOTE, UI_HEALTH_WARNING);
    ui.parents_chosen = 0;
    ui.unborn_chosen = 0;
    ce_change_init(&ui.parents);
    ce_change_init(&ui.unborn);
    ui_show_count(window);
}

/* Edit: the dialog's controls set to the draft's entry `c`. */
static void ui_prefill_changes(HWND window, const ce_change *c) {
    char text[128];
    int i;
    ui_select_data(window, IDC_CH_FATE, c->fate);
    CheckDlgButton(window, IDC_CH_SICK, c->sick ? BST_CHECKED : BST_UNCHECKED);
    ui_select_data(window, IDC_CH_PREGNANCY, c->litter);
    ui_select_data(window, IDC_CH_FATHER, c->litter > 0 ? c->father : -1);
    ui_put_number(window, IDC_CH_HEAD, c->head);
    ui_put_number(window, IDC_CH_BODY, c->body);
    ui_select_data(window, IDC_CH_LIKE_ADD, ce_pref_last_value(c, 0, 0));
    ui_select_data(window, IDC_CH_LIKE_REMOVE, ce_pref_last_value(c, 0, 1));
    ui_select_data(window, IDC_CH_DISLIKE_ADD, ce_pref_last_value(c, 1, 0));
    ui_select_data(window, IDC_CH_DISLIKE_REMOVE, ce_pref_last_value(c, 1, 1));
    for (i = 0; i < CE_SKILLS; ++i) {
        ui_put_number(window, IDC_CH_SKILL_FIRST + i, c->skills[i]);
    }
    if (c->title_op == CE_TITLE_SET) {
        SetDlgItemTextA(window, IDC_CH_TITLE, c->title);
    }
    CheckDlgButton(window, IDC_CH_TITLE_CLEAR, c->title_op == CE_TITLE_CLEAR ? BST_CHECKED : BST_UNCHECKED);
    ui_select_data(window, IDC_CH_MASK, c->mask);
    ui_select_data(window, IDC_CH_STATUS, c->status);
    ui_select_data(window, IDC_CH_BEHAVIOUR, c->behaviour);
    if (c->faith != CE_KEEP) {
        wsprintfA(text, "%d", c->faith);
        SetDlgItemTextA(window, IDC_CH_FAITH, text);
    }
    ui_put_number(window, IDC_CH_HEALTH, c->health);
    if (c->parents_set) {
        ui.parents = *c;
        ui.parents_chosen = 1;
        ui_parents_words(c, text);
        SetDlgItemTextA(window, IDC_CH_PARENTS_NOTE, text);
    }
    if (c->unborn_set) {
        ui.unborn = *c;
        ui.unborn_chosen = 1;
        SetDlgItemTextA(window, IDC_CH_UNBORN_NOTE, "The baby's father will change.");
    }
}

static INT_PTR CALLBACK ui_changes_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    if (message == WM_INITDIALOG) {
        ui_setup_changes(window);
        ui_fill_sort(window, 1);
        ui_sort_list(window, IDC_CH_LIST, 0, UI_SORT_POSITION, 1);
        ui_sort_list(window, IDC_CH_FATHER, 1, UI_SORT_RECORD, 1);
        if (lparam != 0 && ui.change_editing >= 0 && ui.change_editing < ui.draft.change_count) {
            /* Edit: the entry's own villager, fixed (one entry is one
               villager), and every change it holds. */
            const ce_change *c = &ui.draft.changes[ui.change_editing];
            int position = ui_roster_position(c->index);
            int rows = (int)SendDlgItemMessageA(window, IDC_CH_LIST, LB_GETCOUNT, 0, 0);
            int i;
            for (i = 0; i < rows; ++i) {
                if ((int)SendDlgItemMessageA(window, IDC_CH_LIST, LB_GETITEMDATA, (WPARAM)i, 0) == position) {
                    SendDlgItemMessageA(window, IDC_CH_LIST, LB_SETSEL, TRUE, (LPARAM)i);
                    SendDlgItemMessageA(window, IDC_CH_LIST, LB_SETTOPINDEX, (WPARAM)i, 0);
                }
            }
            ui_enable(window, IDC_CH_LIST, 0);
            for (i = 0; i < UI_TOGGLES; ++i) {
                ui_enable(window, UI_TOGGLE_IDS[i], 0);
            }
            ui_prefill_changes(window, c);
            SetWindowTextA(window, "Villager changes (edit)");
            SetDlgItemTextA(window, IDOK, "OK");
            ui_show_count(window);
        }
        return TRUE;
    }
    if (message == WM_COMMAND && ui_sort_changed(wparam, window)) {
        ui_sort_list(window, IDC_CH_LIST, 0, UI_SORT_POSITION, 1);
        ui_sort_list(window, IDC_CH_FATHER, 1, UI_SORT_RECORD, 1);
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        if ((id == IDC_CH_LIST && HIWORD(wparam) == LBN_SELCHANGE)
            || ui_is_toggle(id)) {
            ui_show_count(window);
            return TRUE;
        }
        if (id == IDC_CH_UNBORN) {
            ce_change kept = ui.unborn;
            ce_change_init(&ui.unborn);
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_UNBORN), window,
                                ui_unborn_dialog, 0) == IDOK) {
                ui.unborn_chosen = ui.unborn.unborn_set;
                SetDlgItemTextA(window, IDC_CH_UNBORN_NOTE,
                                ui.unborn_chosen ? "The baby's father will change." : "");
            } else {
                ui.unborn = kept;              /* Cancel: as it was */
            }
            return TRUE;
        }
        if (id == IDC_CH_PARENTS) {
            char words[160];
            /* The choices already made are shown again (Edit, or a second
               opening); Cancel leaves them as they were. */
            ui.parents_for_spawn = 0;
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_PARENTS), window,
                                ui_parents_dialog, 0) == IDOK) {
                ui.parents_chosen = ui.parents.parents_set;
                ui_parents_words(&ui.parents, words);
                SetDlgItemTextA(window, IDC_CH_PARENTS_NOTE, ui.parents_chosen ? words : "");
            }
            return TRUE;
        }
        if (id == IDOK) {
            int targets[UI_ROSTER_MAX];
            int editing = ui.change_editing >= 0 && ui.change_editing < ui.draft.change_count;
            int count = editing ? 1 : ui_targets(window, targets);
            ce_change t;
            int i;
            if (editing) {
                targets[0] = ui.draft.changes[ui.change_editing].index;
            }
            if (!ui_read_changes(window, &t, targets, count)) {
                return TRUE;
            }
            {
                int dead_chief = 0;
                int live_chief = 0;
                for (i = 0; i < ui.roster_count; ++i) {
                    int chief = ui.roster[i].kind == STORY_KIND_TRIBAL_CHIEF;
                    live_chief |= chief && !ui.roster[i].dead;
                }
                for (i = 0; i < count; ++i) {
                    int position = ui_roster_position(targets[i]);
                    dead_chief |= position >= 0 && ui.roster[position].dead
                                  && ui.roster[position].kind == STORY_KIND_TRIBAL_CHIEF;
                }
                if (dead_chief && live_chief
                    && !ui_risk(window, "A dead Tribal Chief is chosen: they come back to life while another "
                                   "chief lives, so the village would have two chiefs.")) {
                    return TRUE;
                }
            }
            for (i = 0; i < count; ++i) {
                const unsigned char *record = ui.a->record(targets[i]);
                int position = ui_roster_position(targets[i]);
                ce_change mine = t;
                if (record != NULL && position >= 0 && ui.roster[position].dead) {
                    /* A skeleton: revived first (the owner, 2026-10-06), so a
                       fate is not for it. */
                    int k;
                    for (k = 0; k < ui.draft.revive_count && ui.draft.revives[k].index != targets[i]; ++k) {
                    }
                    if (k == ui.draft.revive_count) {
                        if (ui.draft.revive_count >= CE_MAX_REVIVES) {
                            ui_message(window, "The event can bring back 256 skeletons at most.");
                            break;
                        }
                        ui.draft.revives[k].index = targets[i];
                        ui.draft.revives[k].identity = ce_identity(ui.a, record);
                        ui.draft.revives[k].health = 100;
                        ui.draft.revives[k].cure = 1;
                        ++ui.draft.revive_count;
                    }
                    mine.fate = CE_FATE_NONE;
                }
                if (editing) {
                    /* In place; a villager gone since keeps the identity
                       queued (the delivery then skips them). */
                    if (!ce_replace(&ui.draft, ui.change_editing, &mine,
                                    record != NULL && position >= 0 ? ce_identity(ui.a, record)
                                                                    : ui.draft.changes[ui.change_editing].fingerprint)) {
                        /* The entry is left as it was and the dialog stays open. */
                        ui_message(window, "This entry already holds 64 likes and dislikes changes, so that "
                                           "change has no room. Clear one first, or delete the entry.");
                        return TRUE;
                    }
                    break;
                }
                if (record == NULL || !ce_merge(&ui.draft, &mine, targets[i], ce_identity(ui.a, record))) {
                    ui_message(window, "The event can hold changes for 256 villagers at most, and 64 likes and "
                                    "dislikes changes for each villager.");
                    break;
                }
            }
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

/* ---- The new villagers dialog ------------------------------------------ */

/* How many more new villagers (Heathens when `heathen`) this event can make:
   the game's own room now (ce_room_left) less the ones already in the draft
   that the same room counts.  In New Believers a Heathen takes a record but
   not a place under the believers' cap, so drafted Heathens do not shrink
   the believers' room (the delivery still asks the game for each one, and
   the records' own limit holds there). */
static int ui_spawn_room(int heathen) {
    int room = ce_room_left(ui.a, heathen);
    int i;
    for (i = 0; i < ui.draft.spawn_groups; ++i) {
        int drafted_heathen = (ui.a->caps & CAP_SPAWN_FACTION) && ui.draft.spawns[i].faction == 1;
        if (i == ui.spawn_editing) {
            continue;                     /* the entry being edited is replaced, not added to */
        }
        if (heathen || !drafted_heathen) {
            room -= ui.draft.spawns[i].count;
        }
    }
    return room > 0 ? room : 0;
}

static INT_PTR CALLBACK ui_spawn_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    const ce_adapter *a = ui.a;
    char text[128];
    int i;
    (void)lparam;
    if (message == WM_INITDIALOG) {
        SetDlgItemTextA(window, IDC_SP_COUNT, "1");
        wsprintfA(text, "1-%d (the room the village has now)", ui_spawn_room(0));
        SetDlgItemTextA(window, IDC_SP_COUNT_RANGE, text);
        /* Years by default (the owner, v1.35.64); Game units is the other choice. */
        CheckRadioButton(window, IDC_SP_UNITS, IDC_SP_YEARS, IDC_SP_YEARS);
        ui_combo_add(window, IDC_SP_SEX, "Male", STORY_SEX_MALE);
        ui_combo_add(window, IDC_SP_SEX, "Female", STORY_SEX_FEMALE);
        SendDlgItemMessageA(window, IDC_SP_SEX, CB_SETCURSEL, 0, 0);
        wsprintfA(text, "0-%d years / 0-%d units", ce_oldest_age(a) / 20, ce_oldest_age(a));
        SetDlgItemTextA(window, IDC_SP_AGE_RANGE, text);
        /* The default age in years, as the default choice is (an adult, four
           years past the game's adult age). */
        SetDlgItemInt(window, IDC_SP_AGE, (UINT)((a->adult_age + 80) / 20), FALSE);
        SendDlgItemMessageA(window, IDC_SP_NAME, EM_LIMITTEXT, (WPARAM)a->name_room, 0);
        wsprintfA(text, "0-%d / 0-%d", a->head_count - 1, a->body_count - 1);
        SetDlgItemTextA(window, IDC_SP_LOOK_RANGE, text);
        for (i = 0; i < CE_SPAWN_PREFS; ++i) {
            ui_fill_prefs(window, IDC_SP_LIKE_FIRST + i, i == 0 ? "(game's choice)" : "(none)");
            ui_fill_prefs(window, IDC_SP_DISLIKE_FIRST + i, i == 0 ? "(game's choice)" : "(none)");
            if (!(a->caps & CAP_PREFS)) {
                ui_enable(window, IDC_SP_LIKE_FIRST + i, 0);
                ui_enable(window, IDC_SP_DISLIKE_FIRST + i, 0);
            }
        }
        for (i = 0; i < CE_SKILLS; ++i) {
            int shown = (a->caps & CAP_SKILLS) && i < a->skill_count;
            SetDlgItemTextA(window, IDC_SP_SKILL_LABEL_FIRST + i, shown ? a->skill_names[i] : "");
            ShowWindow(GetDlgItem(window, IDC_SP_SKILL_FIRST + i), shown ? SW_SHOW : SW_HIDE);
        }
        SendDlgItemMessageA(window, IDC_SP_TITLE, EM_LIMITTEXT, VV_TITLE_MAX, 0);
        if (a->caps & CAP_MASK) {
            ui_fill_masks(window, IDC_SP_MASK, "(none)");
        }
        ui_enable(window, IDC_SP_MASK, (a->caps & CAP_MASK) != 0);
        ui_combo_add(window, IDC_SP_FACTION, "(the game's own)", CE_KEEP);
        if (a->caps & CAP_SPAWN_FACTION) {
            for (i = 0; i < a->faction_count && i < a->status_count; ++i) {
                ui_combo_add(window, IDC_SP_FACTION, ui_w_whole(a->statuses[i]), i);
            }
        }
        SendDlgItemMessageA(window, IDC_SP_FACTION, CB_SETCURSEL, 0, 0);
        ui_enable(window, IDC_SP_FACTION, (a->caps & CAP_SPAWN_FACTION) != 0);
        ui_enable(window, IDC_SP_NAME, (a->caps & CAP_SPAWN_NAME) != 0);
        ui_enable(window, IDC_SP_HEAD, (a->caps & CAP_APPEARANCE) != 0);
        ui_enable(window, IDC_SP_BODY, (a->caps & CAP_APPEARANCE) != 0);
        ui_enable(window, IDC_SP_TITLE, (a->caps & CAP_TITLE) != 0);
        SetDlgItemTextA(window, IDC_SP_NOTE, "New villagers are made only while the village has room.");
        SendDlgItemMessageA(window, IDC_SP_HEALTH, EM_LIMITTEXT, 3, 0);
        SetDlgItemTextA(window, IDC_SP_HEALTH_NOTE, UI_HEALTH_WARNING);
        /* The parents: where the game (A New Home: the Show Parents sidecar)
           keeps a born villager's. */
        ce_change_init(&ui.parents);
        ui.parents_chosen = 0;
        ui_enable(window, IDC_SP_PARENTS, (a->caps & CAP_PARENTS) != 0 && a->parents_supported());
        SetDlgItemTextA(window, IDC_SP_PARENTS_NOTE,
                        (a->caps & CAP_PARENTS) != 0 && a->parents_supported()
                            ? "Unknown" : "Needs Show Parents in Details Screen");
        if (lparam != 0 && ui.spawn_editing >= 0 && ui.spawn_editing < ui.draft.spawn_groups) {
            /* Edit: the entry's own values. */
            const ce_spawn *e = &ui.draft.spawns[ui.spawn_editing];
            ce_change parents;
            char words[160];
            SetDlgItemInt(window, IDC_SP_COUNT, (UINT)e->count, FALSE);
            ui_select_data(window, IDC_SP_SEX, e->sex);
            if (e->age % 20 == 0) {
                SetDlgItemInt(window, IDC_SP_AGE, (UINT)(e->age / 20), FALSE);
            } else {
                /* An age that is no whole number of years: shown in game units. */
                CheckDlgButton(window, IDC_SP_YEARS, BST_UNCHECKED);
                CheckDlgButton(window, IDC_SP_UNITS, BST_CHECKED);
                SetDlgItemInt(window, IDC_SP_AGE, (UINT)e->age, FALSE);
            }
            SetDlgItemTextA(window, IDC_SP_NAME, e->name);
            ui_put_number(window, IDC_SP_HEAD, e->head);
            ui_put_number(window, IDC_SP_BODY, e->body);
            if (e->prefs_set) {
                for (i = 0; i < CE_SPAWN_PREFS; ++i) {
                    ui_select_data(window, IDC_SP_LIKE_FIRST + i, e->likes[i]);
                    ui_select_data(window, IDC_SP_DISLIKE_FIRST + i, e->dislikes[i]);
                }
            }
            for (i = 0; i < CE_SKILLS; ++i) {
                ui_put_number(window, IDC_SP_SKILL_FIRST + i, e->skills[i]);
            }
            SetDlgItemTextA(window, IDC_SP_TITLE, e->title);
            ui_select_data(window, IDC_SP_MASK, e->mask);
            ui_select_data(window, IDC_SP_FACTION, e->faction);
            ui_put_number(window, IDC_SP_HEALTH, e->health);
            if (e->parents_set) {
                ce_spawn_parents(e, &parents);
                ui.parents = parents;
                ui.parents_chosen = 1;
                ui_parents_words(&parents, words);
                SetDlgItemTextA(window, IDC_SP_PARENTS_NOTE, words);
            }
            SetWindowTextA(window, "New villagers (edit)");
            SetDlgItemTextA(window, IDOK, "OK");
        }
        return TRUE;
    }
    if (message == WM_COMMAND && LOWORD(wparam) == IDC_SP_PARENTS) {
        char words[160];
        ui.parents_for_spawn = 1;
        if (!ui.parents_chosen) {
            ce_change_init(&ui.parents);
            ui.parents.father_kind = ui.parents.mother_kind = CE_PARENT_UNKNOWN;
        }
        if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_PARENTS), window, ui_parents_dialog, 0)
            == IDOK) {
            ui.parents_chosen = 1;
            ui_parents_words(&ui.parents, words);
            SetDlgItemTextA(window, IDC_SP_PARENTS_NOTE, words[0] ? words : "Unknown");
        }
        return TRUE;
    }
    if (message == WM_COMMAND && LOWORD(wparam) == IDOK) {
        ce_spawn *s = &ui.spawn;
        int years;
        memset(s, 0, sizeof *s);
        s->health = ui_number(window, IDC_SP_HEALTH);
        if (s->health != CE_KEEP && (s->health < 0 || s->health > CE_HEALTH_MAX)) {
            ui_message(window, "Health is 0-100 (0 kills the new villager).");
            return TRUE;
        }
        s->father_record = s->mother_record = -1;
        s->father_head = s->father_body = s->mother_head = s->mother_body = CE_KEEP;
        if (ui.parents_chosen && ui.parents.parents_set && (a->caps & CAP_PARENTS)) {
            const ce_change *p = &ui.parents;
            s->parents_set = p->father_kind != CE_PARENT_UNKNOWN || p->mother_kind != CE_PARENT_UNKNOWN
                             || p->father_name[0] || p->mother_name[0];
            lstrcpynA(s->father_name, p->father_name, CE_NAME_BYTES);
            lstrcpynA(s->mother_name, p->mother_name, CE_NAME_BYTES);
            s->father_head = p->father_head;
            s->father_body = p->father_body;
            s->mother_head = p->mother_head;
            s->mother_body = p->mother_body;
            s->father_kind = p->father_kind;
            s->mother_kind = p->mother_kind;
            s->father_record = p->father_record;
            s->mother_record = p->mother_record;
        }
        s->faction = (a->caps & CAP_SPAWN_FACTION) ? ui_combo_data(window, IDC_SP_FACTION) : CE_KEEP;
        s->count = ui_number(window, IDC_SP_COUNT);
        {
            /* The village's room now (the game's own room predicate and its
               records), less the new villagers this event already makes; the
               delivery asks the game again for each one. */
            int room = ui_spawn_room(s->faction == 1);
            if (s->count < 1 || s->count > room) {
                if (room < 1) {
                    ui_message(window, "The village has no room for more villagers now (counting the ones this event already makes).");
                } else {
                    wsprintfA(text, "The village has room for 1-%d more villagers now (counting the ones this event already makes).", room);
                    ui_message(window, text);
                }
                return TRUE;
            }
        }
        s->sex = ui_combo_data(window, IDC_SP_SEX);
        /* Years (the default) or Game units (20 a year); 0 is a full
           villager made by the game's own creator, not a carried baby. */
        years = ui_number(window, IDC_SP_AGE);
        if (IsDlgButtonChecked(window, IDC_SP_YEARS) == BST_CHECKED) {
            if (years == CE_KEEP || years < 0 || years > ce_oldest_age(a) / 20) {
                wsprintfA(text, "The age must be 0-%d years.", ce_oldest_age(a) / 20);
                ui_message(window, text);
                return TRUE;
            }
            s->age = years * 20;
        } else {
            if (years == CE_KEEP || years < 0 || years > ce_oldest_age(a)) {
                wsprintfA(text, "The age must be 0-%d game units (20 a year).", ce_oldest_age(a));
                ui_message(window, text);
                return TRUE;
            }
            s->age = years;
        }
        GetDlgItemTextA(window, IDC_SP_NAME, s->name, CE_NAME_BYTES);
        if (!ce_text_ok(s->name, 0)) {
            ui_message(window, "A name may use letters, numbers, spaces and . , ! ? : - ' only.");
            return TRUE;
        }
        if (lstrlenA(s->name) > a->name_room) {
            wsprintfA(text, "A name may be at most %d characters in this game.", a->name_room);
            ui_message(window, text);
            return TRUE;
        }
        s->head = ui_number(window, IDC_SP_HEAD);
        s->body = ui_number(window, IDC_SP_BODY);
        if ((s->head != CE_KEEP && (s->head < 0 || s->head >= a->head_count))
            || (s->body != CE_KEEP && (s->body < 0 || s->body >= a->body_count))) {
            wsprintfA(text, "Heads are 0-%d and bodies 0-%d in this game.", a->head_count - 1,
                      a->body_count - 1);
            ui_message(window, text);
            return TRUE;
        }
        s->prefs_set = 0;
        for (i = 0; i < CE_SPAWN_PREFS; ++i) {
            s->likes[i] = (a->caps & CAP_PREFS) ? ui_combo_data(window, IDC_SP_LIKE_FIRST + i) : -1;
            s->dislikes[i] = (a->caps & CAP_PREFS) ? ui_combo_data(window, IDC_SP_DISLIKE_FIRST + i) : -1;
            if (s->likes[i] >= 0 || s->dislikes[i] >= 0) {
                s->prefs_set = 1;
            }
        }
        for (i = 0; i < CE_SKILLS; ++i) {
            s->skills[i] = (i < a->skill_count && (a->caps & CAP_SKILLS))
                ? ui_number(window, IDC_SP_SKILL_FIRST + i) : CE_KEEP;
            if (s->skills[i] != CE_KEEP && (s->skills[i] < 0 || s->skills[i] > 100)) {
                ui_message(window, "Skills are 0-100.");
                return TRUE;
            }
        }
        GetDlgItemTextA(window, IDC_SP_TITLE, s->title, sizeof s->title);
        if (s->title[0] != '\0' && (!ce_text_ok(s->title, 0) || !vv_title_valid(s->title))) {
            ui_message(window, "A title is 1-31 letters, numbers, spaces and . , ! ? : - ' only.");
            return TRUE;
        }
        s->mask = (a->caps & CAP_MASK) ? ui_combo_data(window, IDC_SP_MASK) : CE_KEEP;
        EndDialog(window, IDOK);
        return TRUE;
    }
    if ((message == WM_COMMAND && LOWORD(wparam) == IDCANCEL) || message == WM_CLOSE) {
        EndDialog(window, IDCANCEL);
        return TRUE;
    }
    return FALSE;
}

/* ---- The amounts dialog ------------------------------------------------ */

static void ui_values_fill(HWND window) {
    char text[200];
    int i;
    int sel = (int)SendDlgItemMessageA(window, IDC_VA_LIST, LB_GETCURSEL, 0, 0);
    SendDlgItemMessageA(window, IDC_VA_LIST, LB_RESETCONTENT, 0, 0);
    for (i = 0; i < ui.a->value_count && i < CE_MAX_VALUES; ++i) {
        const ce_value_def *d = &ui.a->values[i];
        int now = 0;
        int there = ui.a->value_get(i, &now);
        char *p = text;
        p += wsprintfA(p, "%s (%d-%d): ", d->name, d->min, d->max);
        p += there ? wsprintfA(p, "now %d", now) : wsprintfA(p, "not there yet");
        if (ui.values[i] != CE_KEEP) {
            wsprintfA(p, "  ->  %d", ui.values[i]);
        }
        SendDlgItemMessageA(window, IDC_VA_LIST, LB_ADDSTRING, 0, (LPARAM)text);
    }
    if (sel >= 0) {
        SendDlgItemMessageA(window, IDC_VA_LIST, LB_SETCURSEL, (WPARAM)sel, 0);
    }
}

static INT_PTR CALLBACK ui_values_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    int i;
    (void)lparam;
    if (message == WM_INITDIALOG) {
        for (i = 0; i < CE_MAX_VALUES; ++i) {
            ui.values[i] = CE_KEEP;
        }
        for (i = 0; i < ui.draft.value_count; ++i) {
            ui.values[ui.draft.values[i].which] = ui.draft.values[i].amount;
        }
        ui_values_fill(window);
        if (ui.other_select >= 0 && ui.other_select < ui.a->value_count && ui.other_select < CE_MAX_VALUES) {
            /* Edit: that row chosen, its amount typed in. */
            SendDlgItemMessageA(window, IDC_VA_LIST, LB_SETCURSEL, (WPARAM)ui.other_select, 0);
            if (ui.values[ui.other_select] != CE_KEEP) {
                SetDlgItemInt(window, IDC_VA_AMOUNT, (UINT)ui.values[ui.other_select], FALSE);
            }
            SetDlgItemTextA(window, IDC_VA_NOTE, ui.a->values[ui.other_select].note != NULL
                                                     ? ui.a->values[ui.other_select].note : "");
        }
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        int sel = (int)SendDlgItemMessageA(window, IDC_VA_LIST, LB_GETCURSEL, 0, 0);
        if (id == IDC_VA_LIST && HIWORD(wparam) == LBN_SELCHANGE) {
            SetDlgItemTextA(window, IDC_VA_NOTE,
                            sel >= 0 && ui.a->values[sel].note != NULL ? ui.a->values[sel].note : "");
            return TRUE;
        }
        if (id == IDC_VA_SET || id == IDC_VA_KEEP) {
            char text[96];
            int amount;
            if (sel < 0 || sel >= ui.a->value_count) {
                ui_message(window, "Choose a food source or store first.");
                return TRUE;
            }
            if (id == IDC_VA_KEEP) {
                ui.values[sel] = CE_KEEP;
            } else {
                amount = ui_number(window, IDC_VA_AMOUNT);
                if (amount == CE_KEEP || amount < ui.a->values[sel].min || amount > ui.a->values[sel].max) {
                    wsprintfA(text, "Type an amount from %d to %d.", ui.a->values[sel].min,
                              ui.a->values[sel].max);
                    ui_message(window, text);
                    return TRUE;
                }
                ui.values[sel] = amount;
            }
            ui_values_fill(window);
            return TRUE;
        }
        if (id == IDOK) {
            ui.draft.value_count = 0;
            for (i = 0; i < ui.a->value_count && i < CE_MAX_VALUES; ++i) {
                if (ui.values[i] != CE_KEEP) {
                    ui.draft.values[ui.draft.value_count].which = i;
                    ui.draft.values[ui.draft.value_count].amount = ui.values[i];
                    ++ui.draft.value_count;
                }
            }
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

/* ---- The puzzles dialog ------------------------------------------------- */

static void ui_puzzles_fill(HWND window) {
    char text[200];
    int i;
    int top = (int)SendDlgItemMessageA(window, IDC_PZ_LIST, LB_GETTOPINDEX, 0, 0);
    int count = ui.a->puzzle_count < CE_MAX_PUZZLES ? ui.a->puzzle_count : CE_MAX_PUZZLES;
    unsigned char selected[CE_MAX_PUZZLES];
    for (i = 0; i < count; ++i) {
        selected[i] = SendDlgItemMessageA(window, IDC_PZ_LIST, LB_GETSEL, (WPARAM)i, 0) > 0;
    }
    SendDlgItemMessageA(window, IDC_PZ_LIST, LB_RESETCONTENT, 0, 0);
    for (i = 0; i < count; ++i) {
        const ce_puzzle_def *d = &ui.a->puzzles[i];
        wsprintfA(text, "%s: %s%s", d->name, ui.a->puzzle_solved(i) ? "solved" : "unsolved",
                  ui.puzzles[i] == 1 ? "  ->  solved" : ui.puzzles[i] == 0 ? "  ->  unsolved" : "");
        SendDlgItemMessageA(window, IDC_PZ_LIST, LB_ADDSTRING, 0, (LPARAM)text);
        if (selected[i]) {
            SendDlgItemMessageA(window, IDC_PZ_LIST, LB_SETSEL, TRUE, (LPARAM)i);
        }
    }
    SendDlgItemMessageA(window, IDC_PZ_LIST, LB_SETTOPINDEX, (WPARAM)top, 0);
}

static INT_PTR CALLBACK ui_puzzles_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    int i;
    int count = ui.a->puzzle_count < CE_MAX_PUZZLES ? ui.a->puzzle_count : CE_MAX_PUZZLES;
    (void)lparam;
    if (message == WM_INITDIALOG) {
        for (i = 0; i < CE_MAX_PUZZLES; ++i) {
            ui.puzzles[i] = -1;
        }
        for (i = 0; i < ui.draft.puzzle_count; ++i) {
            ui.puzzles[ui.draft.puzzles[i].which] = ui.draft.puzzles[i].solved;
        }
        ui_puzzles_fill(window);
        if (ui.other_select >= 0 && ui.other_select < count) {
            /* Edit: that puzzle chosen. */
            SendDlgItemMessageA(window, IDC_PZ_LIST, LB_SETSEL, TRUE, (LPARAM)ui.other_select);
            SendDlgItemMessageA(window, IDC_PZ_LIST, LB_SETCARETINDEX, (WPARAM)ui.other_select, FALSE);
            SetDlgItemTextA(window, IDC_PZ_NOTE, ui.a->puzzles[ui.other_select].note != NULL
                                                     ? ui.a->puzzles[ui.other_select].note : "");
        }
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        if (id == IDC_PZ_LIST && HIWORD(wparam) == LBN_SELCHANGE) {
            int caret = (int)SendDlgItemMessageA(window, IDC_PZ_LIST, LB_GETCARETINDEX, 0, 0);
            SetDlgItemTextA(window, IDC_PZ_NOTE, caret >= 0 && caret < count
                            && ui.a->puzzles[caret].note != NULL ? ui.a->puzzles[caret].note : "");
            return TRUE;
        }
        if (id == IDC_PZ_SOLVE || id == IDC_PZ_UNSOLVE || id == IDC_PZ_KEEP) {
            int refused = 0;
            for (i = 0; i < count; ++i) {
                if (SendDlgItemMessageA(window, IDC_PZ_LIST, LB_GETSEL, (WPARAM)i, 0) <= 0) {
                    continue;
                }
                if (id == IDC_PZ_KEEP) {
                    ui.puzzles[i] = -1;
                } else if (id == IDC_PZ_SOLVE ? ui.a->puzzles[i].can_solve : ui.a->puzzles[i].can_unsolve) {
                    ui.puzzles[i] = id == IDC_PZ_SOLVE ? 1 : 0;
                } else {
                    ++refused;
                }
            }
            ui_puzzles_fill(window);
            if (refused > 0) {
                ui_message(window, id == IDC_PZ_SOLVE
                    ? "Some of the chosen puzzles can not be marked solved here (see each one's note)."
                    : "Some of the chosen puzzles can not be marked unsolved here (see each one's note).");
            }
            return TRUE;
        }
        if (id == IDOK) {
            ui.draft.puzzle_count = 0;
            for (i = 0; i < count; ++i) {
                if (ui.puzzles[i] >= 0) {
                    ui.draft.puzzles[ui.draft.puzzle_count].which = i;
                    ui.draft.puzzles[ui.draft.puzzle_count].solved = ui.puzzles[i];
                    ++ui.draft.puzzle_count;
                }
            }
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

/* ---- The revive dialog --------------------------------------------------- */

/* The skeletons, oldest first (the owner's rule for any villager list the
   patcher builds), each with its record index as the row's data. */
static int ui_skeletons(int *out, int cap) {
    int n = 0;
    int i;
    int j;
    for (i = 0; i < ui.a->record_count && n < cap; ++i) {
        const unsigned char *r = ui.a->record(i);
        if (r != NULL && ui.a->skeleton(r)) {
            out[n++] = i;
        }
    }
    for (i = 1; i < n; ++i) {
        int index = out[i];
        int age = ce_age(ui.a, ui.a->record(index));
        for (j = i; j > 0 && ce_age(ui.a, ui.a->record(out[j - 1])) < age; --j) {
            out[j] = out[j - 1];
        }
        out[j] = index;
    }
    return n;
}

static INT_PTR CALLBACK ui_revive_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    (void)lparam;
    if (message == WM_INITDIALOG) {
        int skeletons[UI_ROSTER_MAX];
        int n = ui_skeletons(skeletons, UI_ROSTER_MAX);
        char name[CE_NAME_BYTES];
        char years[16];
        char text[96];
        int i;
        int k;
        for (i = 0; i < n; ++i) {
            const unsigned char *r = ui.a->record(skeletons[i]);
            int row;
            ce_copy_name(name, sizeof name, r + ui.a->off_name, ui.a->name_bytes);
            wsprintfA(text, "%s (%s, %s)", name, ce_sex(ui.a, r) == STORY_SEX_MALE ? "male" : "female",
                      ui_years(ce_age(ui.a, r), years));
            row = (int)SendDlgItemMessageA(window, IDC_RV_LIST, LB_ADDSTRING, 0, (LPARAM)text);
            SendDlgItemMessageA(window, IDC_RV_LIST, LB_SETITEMDATA, (WPARAM)row, (LPARAM)skeletons[i]);
            for (k = 0; k < ui.draft.revive_count; ++k) {
                if (ui.draft.revives[k].index == skeletons[i]) {
                    SendDlgItemMessageA(window, IDC_RV_LIST, LB_SETSEL, TRUE, (LPARAM)row);
                }
            }
        }
        if (n == 0) {
            SendDlgItemMessageA(window, IDC_RV_LIST, LB_ADDSTRING, 0, (LPARAM)"(no skeletons right now)");
            ui_enable(window, IDC_RV_LIST, 0);
            ui_enable(window, IDC_RV_ALL, 0);
        }
        ui_load_roster();
        ui_fill_sort(window, 0);             /* made oldest first: no other own order */
        ui_sort_list(window, IDC_RV_LIST, 0, UI_SORT_RECORD, 0);
        SetDlgItemInt(window, IDC_RV_HEALTH, (UINT)(ui.draft.revive_count > 0 ? ui.draft.revives[0].health : 100),
                      FALSE);
        CheckDlgButton(window, IDC_RV_CURE,
                       ui.draft.revive_count == 0 || ui.draft.revives[0].cure ? BST_CHECKED : BST_UNCHECKED);
        SetDlgItemTextA(window, IDC_RV_NOTE,
                        "Only a villager who is still a skeleton can come back (a buried one is gone). "
                        "No room is needed: a skeleton keeps their own place in the village. Without the "
                        "cure a sick or very old villager can die again within moments.");
        return TRUE;
    }
    if (message == WM_COMMAND && ui_sort_changed(wparam, window)) {
        ui_sort_list(window, IDC_RV_LIST, 0, UI_SORT_RECORD, 0);
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        int rows = (int)SendDlgItemMessageA(window, IDC_RV_LIST, LB_GETCOUNT, 0, 0);
        int i;
        if (id == IDC_RV_ALL) {
            SendDlgItemMessageA(window, IDC_RV_LIST, LB_SETSEL, TRUE, (LPARAM)-1);
            return TRUE;
        }
        if (id == IDOK) {
            int health = ui_number(window, IDC_RV_HEALTH);
            int cure = IsDlgButtonChecked(window, IDC_RV_CURE) == BST_CHECKED;
            if (health == CE_KEEP || health < 1 || health > 100) {
                ui_message(window, "Health is 1-100.");
                return TRUE;
            }
            {
                /* The Secret City keeps one chief: a dead Tribal Chief brought
                   back while another lives makes two (the owner: allowed,
                   "with a message saying 'do this at your own risk'"). */
                int dead_chief = 0;
                int live_chief = 0;
                ui_load_roster();          /* live now, whichever dialog came first */
                for (i = 0; i < rows; ++i) {
                    const unsigned char *r = ui.a->record((int)SendDlgItemMessageA(window, IDC_RV_LIST,
                                                          LB_GETITEMDATA, (WPARAM)i, 0));
                    if (r != NULL && SendDlgItemMessageA(window, IDC_RV_LIST, LB_GETSEL, (WPARAM)i, 0) > 0
                        && ce_role(ui.a, r, NULL) == STORY_KIND_TRIBAL_CHIEF) {
                        dead_chief = 1;
                    }
                }
                for (i = 0; i < ui.roster_count; ++i) {
                    live_chief |= !ui.roster[i].dead && ui.roster[i].kind == STORY_KIND_TRIBAL_CHIEF;
                }
                if (dead_chief && live_chief
                    && !ui_risk(window, "A Tribal Chief is chosen to come back while another chief lives: "
                                   "the village would have two chiefs.")) {
                    return TRUE;
                }
            }
            ui.draft.revive_count = 0;
            for (i = 0; i < rows && ui.draft.revive_count < CE_MAX_REVIVES; ++i) {
                int index;
                const unsigned char *r;
                if (SendDlgItemMessageA(window, IDC_RV_LIST, LB_GETSEL, (WPARAM)i, 0) <= 0) {
                    continue;
                }
                index = (int)SendDlgItemMessageA(window, IDC_RV_LIST, LB_GETITEMDATA, (WPARAM)i, 0);
                r = ui.a->record(index);
                if (r == NULL || !ui.a->skeleton(r)) {
                    continue;
                }
                ui.draft.revives[ui.draft.revive_count].index = index;
                ui.draft.revives[ui.draft.revive_count].identity = ce_identity(ui.a, r);
                ui.draft.revives[ui.draft.revive_count].health = health;
                ui.draft.revives[ui.draft.revive_count].cure = cure;
                ++ui.draft.revive_count;
            }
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

/* ---- The main dialog --------------------------------------------------- */

static void ui_describe_change(const ce_change *c, char *out) {
    char *p = out;
    int i;
    p += wsprintfA(p, "%s:", ui_name_of(c->index));
    if (c->fate == CE_FATE_KILL) p += wsprintfA(p, " dies");
    if (c->fate == CE_FATE_VANISH) p += wsprintfA(p, " disappears");
    if (c->sick) p += wsprintfA(p, " sick");
    if (c->litter == CE_LITTER_CANCEL) p += wsprintfA(p, " not pregnant");
    if (c->litter == 1) p += wsprintfA(p, " pregnant");
    if (c->litter == 2) p += wsprintfA(p, " twins");
    if (c->litter == 3) p += wsprintfA(p, " triplets");
    if (c->head != CE_KEEP) p += wsprintfA(p, " head %d", c->head);
    if (c->body != CE_KEEP) p += wsprintfA(p, " body %d", c->body);
    if (c->pref_op_count > 0)
        p += wsprintfA(p, " likes/dislikes");
    for (i = 0; i < CE_SKILLS; ++i) {
        if (c->skills[i] != CE_KEEP) {
            p += wsprintfA(p, " skills");
            break;
        }
    }
    if (c->title_op == CE_TITLE_SET) p += wsprintfA(p, " title \"%s\"", c->title);
    if (c->title_op == CE_TITLE_CLEAR) p += wsprintfA(p, " no title");
    if (c->mask != CE_KEEP) p += wsprintfA(p, " mask");
    if (c->status != CE_KEEP) p += wsprintfA(p, " %s", ui_w(ui.a->statuses[c->status]));
    if (c->faith != CE_KEEP) p += wsprintfA(p, " faith %d", c->faith);
    if (c->behaviour != CE_KEEP) p += wsprintfA(p, " %s", ui_w(ui.a->behaviours[c->behaviour].label));
    if (c->health != CE_KEEP) p += wsprintfA(p, c->health == 0 ? " health 0 (dies)" : " health %d", c->health);
    if (c->parents_set) {
        char words[160];
        ui_parents_words(c, words);
        p += wsprintfA(p, " (%s)", words[0] ? words : "parents");
    }
    if (c->unborn_set) p += wsprintfA(p, " baby's father");
}

/* The amounts, puzzles and revivals the draft holds, one row each. */
static int ui_other_rows(void) {
    return ui.draft.value_count + ui.draft.puzzle_count + (ui.draft.revive_count > 0 ? 1 : 0);
}

static void ui_refresh_other(HWND window) {
    char text[256];
    int i;
    SendDlgItemMessageA(window, IDC_CE_OTHER, LB_RESETCONTENT, 0, 0);
    for (i = 0; i < ui.draft.value_count; ++i) {
        const ce_value *v = &ui.draft.values[i];
        wsprintfA(text, "%s: set to %d", ui.a->values[v->which].name, v->amount);
        SendDlgItemMessageA(window, IDC_CE_OTHER, LB_ADDSTRING, 0, (LPARAM)text);
    }
    for (i = 0; i < ui.draft.puzzle_count; ++i) {
        const ce_puzzle *z = &ui.draft.puzzles[i];
        wsprintfA(text, "%s: %s", ui.a->puzzles[z->which].name, z->solved ? "solved" : "unsolved");
        SendDlgItemMessageA(window, IDC_CE_OTHER, LB_ADDSTRING, 0, (LPARAM)text);
    }
    if (ui.draft.revive_count > 0) {
        wsprintfA(text, ui.draft.revive_count == 1 ? "1 skeleton comes back to life"
                                                   : "%d skeletons come back to life",
                  ui.draft.revive_count);
        SendDlgItemMessageA(window, IDC_CE_OTHER, LB_ADDSTRING, 0, (LPARAM)text);
    }
}

static void ui_refresh_lists(HWND window) {
    /* ui_describe_change can reach ~270 characters (a 28-character name, a
       31-character title, the longest status and action labels and every
       flag), so this holds twice that. */
    char text[512];
    char years[16];
    int i;
    ui_refresh_other(window);
    SendDlgItemMessageA(window, IDC_CE_SPAWNS, LB_RESETCONTENT, 0, 0);
    for (i = 0; i < ui.draft.spawn_groups; ++i) {
        const ce_spawn *s = &ui.draft.spawns[i];
        char *p = text;
        p += wsprintfA(p, "%d x %s, %s years (%d units)%s%s", s->count,
                       s->sex == STORY_SEX_MALE ? "male" : "female", ui_years(s->age, years), s->age,
                       s->name[0] ? ", " : "", s->name);
        if (s->health != CE_KEEP) {
            p += wsprintfA(p, s->health == 0 ? ", health 0 (dies)" : ", health %d", s->health);
        }
        if (s->parents_set) {
            ce_change parents;
            char words[160];
            ce_spawn_parents(s, &parents);
            ui_parents_words(&parents, words);
            if (words[0]) {
                wsprintfA(p, ", %s", words);
            }
        }
        SendDlgItemMessageA(window, IDC_CE_SPAWNS, LB_ADDSTRING, 0, (LPARAM)text);
    }
    SendDlgItemMessageA(window, IDC_CE_CHANGES, LB_RESETCONTENT, 0, 0);
    for (i = 0; i < ui.draft.change_count; ++i) {
        ui_describe_change(&ui.draft.changes[i], text);
        SendDlgItemMessageA(window, IDC_CE_CHANGES, LB_ADDSTRING, 0, (LPARAM)text);
    }
}

static void ui_fill_amount(HWND window, int id) {
    ui_combo_add(window, id, "No change", CE_AMOUNT_NONE);
    ui_combo_add(window, id, "Add", CE_AMOUNT_ADD);
    ui_combo_add(window, id, "Subtract", CE_AMOUNT_SUBTRACT);
    ui_combo_add(window, id, "Set to 0", CE_AMOUNT_ZERO);
}

static void ui_select_data(HWND window, int id, int data) {
    int count = (int)SendDlgItemMessageA(window, id, CB_GETCOUNT, 0, 0);
    int i;
    for (i = 0; i < count; ++i) {
        if ((int)SendDlgItemMessageA(window, id, CB_GETITEMDATA, (WPARAM)i, 0) == data) {
            SendDlgItemMessageA(window, id, CB_SETCURSEL, (WPARAM)i, 0);
            return;
        }
    }
}

static int ui_mode(HWND window) {
    return (int)GetWindowLongPtrA(window, DWLP_USER);
}

/* The event itself asks a question: its changes live in the outcomes. */
static int ui_asks(HWND window) {
    return ui_mode(window) == UI_MODE_EVENT && ui.choice.enabled;
}

static int ui_read_main(HWND window) {
    ce_event *e = &ui.draft;
    int i;
    if (ui_mode(window) == UI_MODE_OUTCOME) {
        e->title[0] = '\0';                 /* an outcome has the event's title */
    } else {
        GetDlgItemTextA(window, IDC_CE_TITLE, e->title, sizeof e->title);
    }
    GetDlgItemTextA(window, IDC_CE_TEXT, e->text, sizeof e->text);
    if (ui_asks(window)) {
        /* The village controls are off: every change is an outcome's. */
        e->food_op = e->tech_op = CE_AMOUNT_NONE;
        e->food_amount = e->tech_amount = 0;
        e->refill = 0;
        e->village = 0;
        return 1;
    }
    e->food_op = (ui.a->caps & CAP_FOOD) ? ui_combo_data(window, IDC_CE_FOOD_OP) : CE_AMOUNT_NONE;
    e->tech_op = (ui.a->caps & CAP_TECH) ? ui_combo_data(window, IDC_CE_TECH_OP) : CE_AMOUNT_NONE;
    if (e->food_op < 0) e->food_op = CE_AMOUNT_NONE;
    if (e->tech_op < 0) e->tech_op = CE_AMOUNT_NONE;
    e->food_amount = ui_number(window, IDC_CE_FOOD);
    e->tech_amount = ui_number(window, IDC_CE_TECH);
    if ((e->food_op == CE_AMOUNT_ADD || e->food_op == CE_AMOUNT_SUBTRACT)
        && (e->food_amount == CE_KEEP || e->food_amount < 1 || e->food_amount > CE_MAX_AMOUNT)) {
        char limit[96];
        wsprintfA(limit, "Type an amount of food from 1 to %d.", CE_MAX_AMOUNT);
        ui_message(window, limit);
        return 0;
    }
    if ((e->tech_op == CE_AMOUNT_ADD || e->tech_op == CE_AMOUNT_SUBTRACT)
        && (e->tech_amount == CE_KEEP || e->tech_amount < 1 || e->tech_amount > CE_MAX_AMOUNT)) {
        char limit[96];
        wsprintfA(limit, "Type an amount of tech points from 1 to %d.", CE_MAX_AMOUNT);
        ui_message(window, limit);
        return 0;
    }
    if (e->food_amount < 0) e->food_amount = 0;
    if (e->tech_amount < 0) e->tech_amount = 0;
    e->refill = (ui.a->caps & CAP_REFILL) && IsDlgButtonChecked(window, IDC_CE_REFILL) == BST_CHECKED;
    e->village = 0;
    for (i = 0; i < ui.a->village_count && i < 32; ++i) {
        if (SendDlgItemMessageA(window, IDC_CE_VILLAGE, LB_GETSEL, (WPARAM)i, 0) > 0) {
            e->village |= 1u << i;
        }
    }
    return 1;
}

/* The popup the text box is written for: the plain island event, the
   question of a two-choice event, or an outcome's result. */
static ce_layout ui_layout(HWND window) {
    if (ui_mode(window) == UI_MODE_OUTCOME) {
        return ce_result_layout(ui.a);
    }
    return ui_asks(window) ? ce_question_layout(ui.a) : ce_plain_layout(ui.a);
}

/* The live word / character counter under the title and the text box.
   Lines are counted with that popup's own layout (ce_lines_used_in), so the
   counter agrees with the check made when the event is queued. */
static void ui_update_counts(HWND window) {
    const ce_adapter *a = ui.a;
    ce_layout l = ui_layout(window);
    char title[CE_TITLE_BYTES];
    static char body[CE_TEXT_STORE];
    char out[200];
    int title_chars;
    int lines;
    GetDlgItemTextA(window, IDC_CE_TITLE, title, sizeof title);
    GetDlgItemTextA(window, IDC_CE_TEXT, body, sizeof body);
    title_chars = lstrlenA(title);
    wsprintfA(out, title_chars > a->title_width ? "%d / %d characters - too long" : "%d / %d characters",
              title_chars, a->title_width);
    SetDlgItemTextA(window, IDC_CE_TITLE_COUNT, out);
    if (cg_scrolls()) {
        /* The owner (2026-11-17): with Scrolling Popups the popup scrolls, so the text is practically unlimited. */
        wsprintfA(out, "%d words, %d characters - the popup scrolls (Scrolling Popups): no line limit",
                  ce_word_count(body), ce_char_count(body));
    } else {
        lines = ce_lines_used_in(&l, title, body);
        wsprintfA(out, "%d words, %d characters - %d of %d lines used (%d characters a line)%s",
                  ce_word_count(body), ce_char_count(body), lines, l.lines, l.width,
                  lines > l.lines ? " - too long without Scrolling Popups" : "");
    }
    SetDlgItemTextA(window, IDC_CE_TEXT_NOTE, out);
}

/* Which controls are live: what the game offers, and in a question every
   change is an outcome's (the Remove buttons stay, so changes made before
   the box was ticked can be taken out). */
static void ui_apply_mode(HWND window) {
    const ce_adapter *a = ui.a;
    int outcome = ui_mode(window) == UI_MODE_OUTCOME;
    int own = !ui_asks(window);
    ui_enable(window, IDC_CE_VILLAGE, own && (a->caps & CAP_VILLAGE) != 0);
    ui_enable(window, IDC_CE_FOOD_OP, own && (a->caps & CAP_FOOD) != 0);
    ui_enable(window, IDC_CE_FOOD, own && (a->caps & CAP_FOOD) != 0);
    ui_enable(window, IDC_CE_TECH_OP, own && (a->caps & CAP_TECH) != 0);
    ui_enable(window, IDC_CE_TECH, own && (a->caps & CAP_TECH) != 0);
    ui_enable(window, IDC_CE_REFILL, own && (a->caps & CAP_REFILL) != 0);
    ui_enable(window, IDC_CE_SPAWN_ADD, own && (a->caps & CAP_SPAWN) != 0);
    ui_enable(window, IDC_CE_CHANGE_ADD, own);
    ui_enable(window, IDC_CE_VALUES, own && (a->caps & CAP_VALUES) != 0);
    ui_enable(window, IDC_CE_PUZZLES, own && (a->caps & CAP_PUZZLES) != 0);
    ui_enable(window, IDC_CE_REVIVE, own && (a->caps & CAP_REVIVE) != 0);
    ui_enable(window, IDC_CE_TITLE, !outcome);
    ui_enable(window, IDC_CE_CHOICE, !outcome && ce_choice_available(a));
    ui_enable(window, IDC_CE_CHOICES, !outcome && ui.choice.enabled);
    ShowWindow(GetDlgItem(window, IDC_CE_CHOICE), outcome ? SW_HIDE : SW_SHOW);
    ShowWindow(GetDlgItem(window, IDC_CE_CHOICES), outcome ? SW_HIDE : SW_SHOW);
    SetDlgItemTextA(window, IDC_CE_TEXT_LABEL,
                    outcome ? "Result text:" : ui_asks(window) ? "Question:" : "Description:");
    SetDlgItemTextA(window, IDC_CE_QUEUE_NOTE,
                    outcome ? "The result text and these changes, when this outcome is rolled."
                    : ui_asks(window) ? "It happens shortly. Each button's outcomes are under Choices..."
                                      : "It happens shortly, as a bought Island Event does.");
    ui_update_counts(window);
}

static INT_PTR CALLBACK ui_choices_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam);

static INT_PTR CALLBACK ui_main_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    const ce_adapter *a = ui.a;
    if (message == WM_INITDIALOG) {
        int i;
        SetWindowLongPtrA(window, DWLP_USER, (LONG_PTR)lparam);
        SendDlgItemMessageA(window, IDC_CE_TITLE, EM_LIMITTEXT, CE_TITLE_BYTES - 1, 0);
        /* Practically unlimited with Scrolling Popups, else the panel's old cap (ce_text_cap). */
        SendDlgItemMessageA(window, IDC_CE_TEXT, EM_LIMITTEXT, (WPARAM)(ce_text_cap() - 1), 0);
        if (lparam == UI_MODE_OUTCOME) {
            char caption[128];
            char label[48];
            lstrcpynA(label, ui.choice.labels[ui.outcome_button], sizeof label);   /* a long label's start */
            if (lstrlenA(ui.choice.labels[ui.outcome_button]) >= (int)sizeof label) {
                lstrcpyA(label + sizeof label - 4, "...");
            }
            wsprintfA(caption, "Outcome %d of the \"%s\" button", ui.outcome_index + 1, label);
            SetWindowTextA(window, caption);
            SetDlgItemTextA(window, IDOK, "OK");
            SetDlgItemTextA(window, IDC_CE_TITLE, ui.main_draft.title);
        } else {
            SetDlgItemTextA(window, IDC_CE_TITLE, ui.draft.title);
            CheckDlgButton(window, IDC_CE_CHOICE, ui.choice.enabled ? BST_CHECKED : BST_UNCHECKED);
        }
        SetDlgItemTextA(window, IDC_CE_TEXT, ui.draft.text);
        ui_fill_amount(window, IDC_CE_FOOD_OP);
        ui_fill_amount(window, IDC_CE_TECH_OP);
        ui_select_data(window, IDC_CE_FOOD_OP, ui.draft.food_op);
        ui_select_data(window, IDC_CE_TECH_OP, ui.draft.tech_op);
        if (ui.draft.food_amount > 0) SetDlgItemInt(window, IDC_CE_FOOD, (UINT)ui.draft.food_amount, FALSE);
        if (ui.draft.tech_amount > 0) SetDlgItemInt(window, IDC_CE_TECH, (UINT)ui.draft.tech_amount, FALSE);
        CheckDlgButton(window, IDC_CE_REFILL, ui.draft.refill ? BST_CHECKED : BST_UNCHECKED);
        for (i = 0; i < a->village_count; ++i) {
            SendDlgItemMessageA(window, IDC_CE_VILLAGE, LB_ADDSTRING, 0, (LPARAM)a->villages[i]);
            if (ui.draft.village & (1u << i)) {
                SendDlgItemMessageA(window, IDC_CE_VILLAGE, LB_SETSEL, TRUE, (LPARAM)i);
            }
        }
        if (a->village_count == 0) {
            SendDlgItemMessageA(window, IDC_CE_VILLAGE, LB_ADDSTRING, 0,
                                (LPARAM)"(none are safe in this game)");
        }
        SetDlgItemTextA(window, IDC_CE_NOTE, a->refill_note);
        ui_apply_mode(window);
        ui_refresh_lists(window);
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        if ((id == IDC_CE_TITLE || id == IDC_CE_TEXT) && HIWORD(wparam) == EN_CHANGE) {
            ui_update_counts(window);
            return TRUE;
        }
        if (id == IDC_CE_CHOICE) {
            ui.choice.enabled = IsDlgButtonChecked(window, IDC_CE_CHOICE) == BST_CHECKED;
            ui_apply_mode(window);
            return TRUE;
        }
        if (id == IDC_CE_CHOICES) {
            /* The outcomes' result-text check reads the event's title. */
            GetDlgItemTextA(window, IDC_CE_TITLE, ui.draft.title, sizeof ui.draft.title);
            GetDlgItemTextA(window, IDC_CE_TEXT, ui.draft.text, sizeof ui.draft.text);
            DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_CHOICES), window, ui_choices_dialog, 0);
            return TRUE;
        }
        if (id == IDC_CE_LIBRARY) {
            /* The owner (2026-11-12): an event from the patcher's library, queued as it is; the editor stays. */
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(312), window, cg_library_dialog,
                                (LPARAM)ui.game) == IDOK) {
                GetDlgItemTextA(window, IDC_CE_TITLE, ui.draft.title, sizeof ui.draft.title);
                GetDlgItemTextA(window, IDC_CE_TEXT, ui.draft.text, sizeof ui.draft.text);
                EndDialog(window, IDC_CE_LIBRARY);
            }
            return TRUE;
        }
        if (id == IDC_CE_OMITTED) {
            MessageBoxA(window, ui_w_whole(a->omitted), "Not in this game",
                        MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
            return TRUE;
        }
        if (id == IDC_CE_SPAWN_ADD) {
            ui.spawn_editing = -1;
            if (ui.draft.spawn_groups >= CE_MAX_SPAWN_GROUPS) {
                ui_message(window, "The event can hold eight kinds of new villagers.");
            } else if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_SPAWN), window,
                                       ui_spawn_dialog, 0) == IDOK) {
                ui.draft.spawns[ui.draft.spawn_groups++] = ui.spawn;
                ui_refresh_lists(window);
            }
            return TRUE;
        }
        /* Edit (the owner, 2026-10-10): the same dialog, filled in with the
           chosen entry; OK replaces it in place, Cancel leaves it. */
        if (id == IDC_CE_SPAWN_EDIT || (id == IDC_CE_SPAWNS && HIWORD(wparam) == LBN_DBLCLK)) {
            int sel = (int)SendDlgItemMessageA(window, IDC_CE_SPAWNS, LB_GETCURSEL, 0, 0);
            if (sel < 0 || sel >= ui.draft.spawn_groups) {
                ui_message(window, "Choose a kind of new villager in the list first.");
                return TRUE;
            }
            ui.spawn_editing = sel;
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_SPAWN), window, ui_spawn_dialog, 1)
                == IDOK) {
                ui.draft.spawns[sel] = ui.spawn;
                ui_refresh_lists(window);
                SendDlgItemMessageA(window, IDC_CE_SPAWNS, LB_SETCURSEL, (WPARAM)sel, 0);
            }
            ui.spawn_editing = -1;
            return TRUE;
        }
        if (id == IDC_CE_CHANGE_EDIT || (id == IDC_CE_CHANGES && HIWORD(wparam) == LBN_DBLCLK)) {
            int sel = (int)SendDlgItemMessageA(window, IDC_CE_CHANGES, LB_GETCURSEL, 0, 0);
            if (sel < 0 || sel >= ui.draft.change_count) {
                ui_message(window, "Choose a villager's changes in the list first.");
                return TRUE;
            }
            ui.change_editing = sel;
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_CHANGES), window, ui_changes_dialog, 1)
                == IDOK) {
                ui_refresh_lists(window);
                SendDlgItemMessageA(window, IDC_CE_CHANGES, LB_SETCURSEL, (WPARAM)sel, 0);
            }
            ui.change_editing = -1;
            return TRUE;
        }
        if (id == IDC_CE_OTHER_EDIT || (id == IDC_CE_OTHER && HIWORD(wparam) == LBN_DBLCLK)) {
            int sel = (int)SendDlgItemMessageA(window, IDC_CE_OTHER, LB_GETCURSEL, 0, 0);
            int dialog;
            DLGPROC proc;
            if (sel < 0 || sel >= ui_other_rows()) {
                ui_message(window, "Choose a food source, puzzle or revival in the list first.");
                return TRUE;
            }
            if (sel < ui.draft.value_count) {
                ui.other_select = ui.draft.values[sel].which;
                dialog = IDD_VALUES;
                proc = ui_values_dialog;
            } else if (sel < ui.draft.value_count + ui.draft.puzzle_count) {
                ui.other_select = ui.draft.puzzles[sel - ui.draft.value_count].which;
                dialog = IDD_PUZZLES;
                proc = ui_puzzles_dialog;
            } else {
                ui.other_select = -1;
                dialog = IDD_REVIVE;
                proc = ui_revive_dialog;
            }
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(dialog), window, proc, 0) == IDOK) {
                ui_refresh_other(window);
                SendDlgItemMessageA(window, IDC_CE_OTHER, LB_SETCURSEL, (WPARAM)sel, 0);
            }
            ui.other_select = -1;
            return TRUE;
        }
        if (id == IDC_CE_SPAWN_REMOVE) {
            int sel = (int)SendDlgItemMessageA(window, IDC_CE_SPAWNS, LB_GETCURSEL, 0, 0);
            if (sel >= 0 && sel < ui.draft.spawn_groups) {
                memmove(&ui.draft.spawns[sel], &ui.draft.spawns[sel + 1],
                        (size_t)(ui.draft.spawn_groups - sel - 1) * sizeof(ce_spawn));
                --ui.draft.spawn_groups;
                ui_refresh_lists(window);
            }
            return TRUE;
        }
        if (id == IDC_CE_VALUES) {
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_VALUES), window,
                                ui_values_dialog, 0) == IDOK) {
                ui_refresh_other(window);
            }
            return TRUE;
        }
        if (id == IDC_CE_PUZZLES) {
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_PUZZLES), window,
                                ui_puzzles_dialog, 0) == IDOK) {
                ui_refresh_other(window);
            }
            return TRUE;
        }
        if (id == IDC_CE_REVIVE) {
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_REVIVE), window,
                                ui_revive_dialog, 0) == IDOK) {
                ui_refresh_other(window);
            }
            return TRUE;
        }
        if (id == IDC_CE_OTHER_REMOVE) {
            int sel = (int)SendDlgItemMessageA(window, IDC_CE_OTHER, LB_GETCURSEL, 0, 0);
            if (sel >= 0 && sel < ui.draft.value_count) {
                memmove(&ui.draft.values[sel], &ui.draft.values[sel + 1],
                        (size_t)(ui.draft.value_count - sel - 1) * sizeof(ce_value));
                --ui.draft.value_count;
            } else if (sel >= ui.draft.value_count && sel < ui.draft.value_count + ui.draft.puzzle_count) {
                int k = sel - ui.draft.value_count;
                memmove(&ui.draft.puzzles[k], &ui.draft.puzzles[k + 1],
                        (size_t)(ui.draft.puzzle_count - k - 1) * sizeof(ce_puzzle));
                --ui.draft.puzzle_count;
            } else if (sel >= 0 && sel < ui_other_rows()) {
                ui.draft.revive_count = 0;
            }
            ui_refresh_other(window);
            return TRUE;
        }
        if (id == IDC_CE_CHANGE_ADD) {
            ui.change_editing = -1;
            /* Everyone has died and every body is gone (story_empty_village.inc):
               there is nobody to change. */
            ui_load_roster();
            if (ui.roster_count == 0) {
                ui_message(window, "There is nobody in the village to change: everyone has died. "
                                   "Add new villagers instead, under New villagers.");
                return TRUE;
            }
            if (DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_CHANGES), window,
                                ui_changes_dialog, 0) == IDOK) {
                ui_refresh_lists(window);
            }
            return TRUE;
        }
        if (id == IDC_CE_CHANGE_REMOVE) {
            int sel = (int)SendDlgItemMessageA(window, IDC_CE_CHANGES, LB_GETCURSEL, 0, 0);
            if (sel >= 0 && sel < ui.draft.change_count) {
                memmove(&ui.draft.changes[sel], &ui.draft.changes[sel + 1],
                        (size_t)(ui.draft.change_count - sel - 1) * sizeof(ce_change));
                --ui.draft.change_count;
                ui_refresh_lists(window);
            }
            return TRUE;
        }
        if (id == IDOK) {
            const char *refusal;
            if (!ui_read_main(window)) {
                return TRUE;
            }
            if (ui_mode(window) == UI_MODE_OUTCOME) {
                refusal = ce_result_refusal(ui.a, &ui.draft, ui.main_draft.title);
            } else if (ui.choice.enabled) {
                refusal = ce_choice_refusal(ui.game, &ui.draft, &ui.choice);
            } else {
                refusal = ce_refusal(ui.game, &ui.draft);
            }
            if (refusal != NULL) {
                ui_message(window, refusal);
                return TRUE;
            }
            EndDialog(window, IDOK);
            return TRUE;
        }
        if (id == IDCANCEL) {
            /* The event: keep the words typed for next time; nothing is
               checked.  An outcome: its changes are left as they were. */
            if (ui_mode(window) == UI_MODE_EVENT) {
                GetDlgItemTextA(window, IDC_CE_TITLE, ui.draft.title, sizeof ui.draft.title);
                GetDlgItemTextA(window, IDC_CE_TEXT, ui.draft.text, sizeof ui.draft.text);
            }
            EndDialog(window, IDCANCEL);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        EndDialog(window, IDCANCEL);
        return TRUE;
    }
    return FALSE;
}

/* ---- The choices dialog ---------------------------------------------------- */

/* Edit outcome `index` of `button` (index == the count: a new one) in the
   main dialog's outcome mode, on the outcome's own changes.  1 when kept. */
static void ui_choice_read_labels(HWND window);

static int ui_edit_outcome(HWND owner, int button, int index) {
    ce_outcome *o = &ui.choice.outcomes[button][index];
    int is_new = index >= ui.choice.outcome_count[button];
    INT_PTR answer;
    /* The outcome dialog's caption names the button by the label typed in
       the Choices dialog (`owner`), which is otherwise read only on OK. */
    ui_choice_read_labels(owner);
    ui.main_draft = ui.draft;
    if (is_new) {
        memset(&ui.draft, 0, sizeof ui.draft);
    } else {
        ui.draft = o->effects;
    }
    ui.outcome_button = button;
    ui.outcome_index = index;
    answer = DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_CUSTOM), owner, ui_main_dialog,
                             UI_MODE_OUTCOME);
    if (answer == IDOK) {
        o->effects = ui.draft;
        o->effects.title[0] = '\0';
        if (is_new) {
            o->chance = 50;
            ++ui.choice.outcome_count[button];
        }
    }
    ui.draft = ui.main_draft;
    return answer == IDOK;
}

/* A percentage to one place: chance of total, rounded. */
static int ui_percent(int chance, int total) {
    return total > 0 ? (chance * 100 + total / 2) / total : 0;
}

/* One button's outcomes list (each row: its share and its result text) and
   the note under it; `select` is the row to select after (-1 none). */
static void ui_choice_fill(HWND window, int button, int select) {
    char row[96];
    char note[200];
    char *p = note;
    int count = ui.choice.outcome_count[button];
    int total = 0;
    int k;
    int i;
    for (k = 0; k < count; ++k) {
        total += ui.choice.outcomes[button][k].chance;
    }
    SendDlgItemMessageA(window, IDC_CC_LIST_FIRST + button, LB_RESETCONTENT, 0, 0);
    for (k = 0; k < count; ++k) {
        const ce_outcome *o = &ui.choice.outcomes[button][k];
        int n = wsprintfA(row, "%d%%: ", ui_percent(o->chance, total));
        for (i = 0; o->effects.text[i] != '\0' && n < (int)sizeof row - 4; ++i) {
            char c = o->effects.text[i];
            if (c == '\r') {
                continue;
            }
            row[n++] = c == '\n' ? ' ' : c;
        }
        row[n] = '\0';
        if (o->effects.text[i] != '\0') {
            lstrcpyA(row + n, "...");
        }
        SendDlgItemMessageA(window, IDC_CC_LIST_FIRST + button, LB_ADDSTRING, 0, (LPARAM)row);
    }
    if (count == 0) {
        lstrcpyA(note, "No outcomes yet: add one.");
    } else if (count == 1) {
        lstrcpyA(note, "One outcome: it always happens when this button is clicked.");
    } else {
        p += wsprintfA(p, "Chances add up to %d:", total);
        for (k = 0; k < count; ++k) {
            p += wsprintfA(p, "%s outcome %d is %d%%", k == 0 ? "" : ",", k + 1,
                           ui_percent(ui.choice.outcomes[button][k].chance, total));
        }
        lstrcpyA(p, ".");
    }
    SetDlgItemTextA(window, IDC_CC_NOTE_FIRST + button, note);
    ui.filling = 1;
    if (select >= 0 && select < count) {
        SendDlgItemMessageA(window, IDC_CC_LIST_FIRST + button, LB_SETCURSEL, (WPARAM)select, 0);
        SetDlgItemInt(window, IDC_CC_CHANCE_FIRST + button,
                      (UINT)ui.choice.outcomes[button][select].chance, FALSE);
    } else {
        SetDlgItemTextA(window, IDC_CC_CHANCE_FIRST + button, "");
    }
    ui_enable(window, IDC_CC_CHANCE_FIRST + button, select >= 0 && select < count);
    ui_enable(window, IDC_CC_EDIT_FIRST + button, select >= 0 && select < count);
    ui_enable(window, IDC_CC_REMOVE_FIRST + button, select >= 0 && select < count);
    ui_enable(window, IDC_CC_ADD_FIRST + button, count < CE_MAX_OUTCOMES);
    ui.filling = 0;
}

static int ui_choice_selection(HWND window, int button) {
    int sel = (int)SendDlgItemMessageA(window, IDC_CC_LIST_FIRST + button, LB_GETCURSEL, 0, 0);
    return sel >= 0 && sel < ui.choice.outcome_count[button] ? sel : -1;
}

static void ui_choice_read_labels(HWND window) {
    int b;
    int featured = ui_combo_data(window, IDC_CC_FEATURED);
    for (b = 0; b < 2; ++b) {
        GetDlgItemTextA(window, IDC_CC_LABEL_FIRST + b, ui.choice.labels[b], sizeof ui.choice.labels[b]);
    }
    /* The villager in the picture: record index + 1, 0 = a random one (its
       identity is taken again when the event is queued). */
    ui.choice.featured_record = featured > 0 ? featured : 0;
    ui.choice.featured_identity = featured > 0 ? ce_identity(ui.a, ui.a->record(featured - 1)) : 0;
}

/* "Villager in the picture": a random living villager, or one of the
   villagers the game may show (New Believers: believers only). */
static void ui_choice_fill_featured(HWND window) {
    char text[128];
    char years[16];
    int i;
    ui_load_roster();
    ui_combo_add(window, IDC_CC_FEATURED, "Random (a living villager)", 0);
    for (i = 0; i < ui.roster_count; ++i) {
        const unsigned char *record = ui.a->record(ui.roster[i].index);
        if (!ce_choice_may_show(ui.a, record)) {
            continue;
        }
        wsprintfA(text, "%s (%s, %s)", ui.names[i], ui.roster[i].sex == STORY_SEX_MALE ? "male" : "female",
                  ui_years(ui.roster[i].age, years));
        ui_combo_add(window, IDC_CC_FEATURED, text, ui.roster[i].index + 1);
    }
    SendDlgItemMessageA(window, IDC_CC_FEATURED, CB_SETCURSEL, 0, 0);
    ui_select_data(window, IDC_CC_FEATURED, ui.choice.featured_record);
    ui_fill_sort(window, 1);
    ui_sort_list(window, IDC_CC_FEATURED, 1, UI_SORT_RECORD_PLUS_ONE, 1);
    vk_fit_dropped_width(GetDlgItem(window, IDC_CC_FEATURED));
    SetDlgItemTextA(window, IDC_CC_FEATURED_NOTE,
                    ui.a->featurable != NULL
                        ? "Shown in the question's picture (believers only); if they are gone, a "
                          "random living believer is."
                        : "Shown in the question's picture; if they are gone, a random living "
                          "villager is.");
}

static INT_PTR CALLBACK ui_choices_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    INT_PTR handled;
    if (vk_dialog_hook(window, message, wparam, lparam, &handled)) {
        return handled;
    }
    int b;
    (void)lparam;
    if (message == WM_INITDIALOG) {
        char text[320];
        int width = ce_label_cap(ui.a);    /* practically unlimited with Scrolling Popups, else the button's */
        for (b = 0; b < 2; ++b) {
            SendDlgItemMessageA(window, IDC_CC_LABEL_FIRST + b, EM_LIMITTEXT, (WPARAM)width, 0);
            SetDlgItemTextA(window, IDC_CC_LABEL_FIRST + b, ui.choice.labels[b]);
            SendDlgItemMessageA(window, IDC_CC_CHANCE_FIRST + b, EM_LIMITTEXT, 3, 0);
            ui_choice_fill(window, b, ui.choice.outcome_count[b] > 0 ? 0 : -1);
        }
        if (cg_scrolls()) {
            wsprintfA(text, "With Scrolling Popups a label can be practically unlimited: it wraps in its own row. "
                            "A chance is 1-100: each outcome's share is its chance out of the button's total.");
        } else {
            wsprintfA(text, "A label is up to %d characters in %s without the Scrolling Popups patch (with it, "
                            "practically unlimited). A chance is 1-100: each outcome's share is its chance out of "
                            "the button's total.", width, ui.a->game_name);
        }
        SetDlgItemTextA(window, IDC_CC_LIMIT, text);
        ui_choice_fill_featured(window);
        return TRUE;
    }
    if (message == WM_COMMAND && ui_sort_changed(wparam, window)) {
        ui_sort_list(window, IDC_CC_FEATURED, 1, UI_SORT_RECORD_PLUS_ONE, 1);
        return TRUE;
    }
    if (message == WM_COMMAND) {
        int id = LOWORD(wparam);
        int code = HIWORD(wparam);
        for (b = 0; b < 2; ++b) {
            int sel = ui_choice_selection(window, b);
            if (id == IDC_CC_LIST_FIRST + b && code == LBN_SELCHANGE) {
                ui_choice_fill(window, b, sel);
                return TRUE;
            }
            if ((id == IDC_CC_LIST_FIRST + b && code == LBN_DBLCLK) || id == IDC_CC_EDIT_FIRST + b) {
                if (sel >= 0 && ui_edit_outcome(window, b, sel)) {
                    ui_choice_fill(window, b, sel);
                }
                return TRUE;
            }
            if (id == IDC_CC_ADD_FIRST + b) {
                int count = ui.choice.outcome_count[b];
                if (count >= CE_MAX_OUTCOMES) {
                    ui_message(window, "A button can have four outcomes at most.");
                } else if (ui_edit_outcome(window, b, count)) {
                    ui_choice_fill(window, b, count);
                }
                return TRUE;
            }
            if (id == IDC_CC_REMOVE_FIRST + b) {
                if (sel >= 0) {
                    memmove(&ui.choice.outcomes[b][sel], &ui.choice.outcomes[b][sel + 1],
                            (size_t)(ui.choice.outcome_count[b] - sel - 1) * sizeof(ce_outcome));
                    --ui.choice.outcome_count[b];
                    ui_choice_fill(window, b, sel < ui.choice.outcome_count[b] ? sel : sel - 1);
                }
                return TRUE;
            }
            if (id == IDC_CC_CHANCE_FIRST + b && code == EN_CHANGE && !ui.filling) {
                int chance = ui_number(window, IDC_CC_CHANCE_FIRST + b);
                if (sel >= 0 && chance >= 1 && chance <= CE_MAX_CHANCE) {
                    ui.choice.outcomes[b][sel].chance = chance;
                    /* The rows and the note, without resetting the box being typed in. */
                    ui.filling = 1;
                    ui_choice_fill(window, b, sel);
                    SendDlgItemMessageA(window, IDC_CC_CHANCE_FIRST + b, EM_SETSEL, 4, 4);
                    ui.filling = 0;
                } else if (sel >= 0) {
                    SetDlgItemTextA(window, IDC_CC_NOTE_FIRST + b, "Type a chance from 1 to 100.");
                }
                return TRUE;
            }
        }
        if (id == IDOK) {
            const char *refusal;
            ui_choice_read_labels(window);
            refusal = ce_buttons_refusal(ui.a, &ui.choice, ui.draft.title);
            if (refusal != NULL) {
                ui_message(window, refusal);
                return TRUE;
            }
            EndDialog(window, IDOK);
            return TRUE;
        }
        if (id == IDCANCEL) {
            /* As the event's own Cancel: what was typed is kept for next time. */
            ui_choice_read_labels(window);
            EndDialog(window, IDCANCEL);
            return TRUE;
        }
    } else if (message == WM_CLOSE) {
        ui_choice_read_labels(window);
        EndDialog(window, IDCANCEL);
        return TRUE;
    }
    return FALSE;
}

/* Arm `e` for `game`: make the island event due exactly as the Island Event
   purchase does and remember the event -- with its two choices when `c` is
   an enabled choice (NULL or not enabled: a plain event).  `notice` 1 for
   Choose Time Skip Amount's closing notice.  A player's own event bought
   before a new village has had its two opening island events is remembered
   without making the island event due (ce_held, story_custom.inc):
   ce_opening_tick does that once they are over.  1 on success. */
static int ce_arm_with(int game, const ce_event *e, const ce_choice *c, int notice) {
    /* An empty village never has its opening events (its trigger waits for a
       villager): nothing to wait for (story_empty_village.inc). */
    int hold = 0;                     /* a player's own event is never held (ce_held) */
    int displaces = 0;
    /* A player's own event goes first: a bought or picked event already on
       its way comes right after it (ce_requeue_tick). */
    if (!notice && !ce_purchase_locked(game, &displaces) && displaces) {
        ce_requeue_game = game;
        ce_requeue_village = story_village_now(game);
    }
    /* A Barrel of Babies on its way (The Tree of Life, New Believers) is never replaced: it comes
       first, and this event is made due again once it has (ce_requeue_tick). */
    ce_behind_barrel = !notice && ce_barrel_waiting(game) ? game : 0;
    if (!hold && !GAMES[game].arm()) {
        ce_requeue_game = 0;
        return 0;
    }
    ce_armed_event = *e;
    ce_armed_event.game = game;
    ce_store_choice(game, c);
    ce_armed = 1;
    ce_armed_is_notice = notice;
    ce_wait_arm = hold;
    ce_armed_village = story_village_now(game);
    return 1;
}

/* Every frame (VvfpStoryInstall): a player's own event held by a new
   village's two opening island events is made due, exactly as the purchase
   does, once the game has made both -- not while an island event's popup is
   open, and not when one is already on its way (the game's own then carries
   it). */
static void ce_opening_tick(int game) {
    ce_dead_firing = 0;              /* only ever set inside one trigger run */
    ce_dead_first = 0;
    ce_first_before = 0;
    if (!ce_armed) {
        ce_wait_arm = 0;
        return;
    }
    if (ce_armed_event.game != game || ce_armed_is_notice || !ce_pending(game)) {
        return;
    }
    /* An event an older build held for the opening events (ce_held holds nothing now): made due. */
    if (!ce_wait_arm || time_skip_event_open()) {
        return;
    }
    if (cg_holds(game)) {
        return;                       /* a branching event whose roles the village cannot fill yet */
    }
    ce_wait_arm = 0;
    if (!GAMES[game].island_pending()) {
        (void)GAMES[game].arm();
    }
}

/* The Custom Island Event upgrade, called by the Origins companion when its
   Custom Island Event button is clicked (the companion has already refused
   a click while the Island Event row is locked).  Returns 1 when the event
   is on its way. */
static int story_custom_island_event(int game, HWND owner);

/* The title of the Custom Island Event just bought (its record in the log: story_pick_log.inc pl_custom_bought). */
static char ce_bought_title[240];

__declspec(dllexport) int __stdcall VvfpStoryCustomIslandEvent(int game, HWND owner) {
    /* The tech points are read only where story_charged reads them: while the upgrades cost Tech Points. */
    const ce_adapter *a = VvfpStoryEventPrice(game) != 0 ? ce_adapter_for(game) : NULL;
    int before = a != NULL ? a->tech() : 0;
    int done;
    ce_bought_title[0] = '\0';
    done = story_charged(game, owner, story_custom_island_event);
    if (done) {
        /* "Custom Island Event: on its way" (the owner, 2026-12-06: everything is logged) */
        pl_custom_bought(game, ce_bought_title, before, a != NULL ? a->tech() : 0);
    }
    return done;
}

/* A CUSTOM ISLAND EVENT IS AVAILABLE AT ALL TIMES, AND GOES FIRST.

   The owner (2026-11-09): "I want the following available at all times always: Custom Island
   Events (with full functionality) ESPECIALLY THE PARTS THAT BRING NEW VILLAGERS."  So it is never
   refused for another event on its way:
     - an island event bought (the Origins row, a Story arm) or a picked one waiting: the custom
       event is armed on the same timer and the game's trigger delivers it first (each game's chooser
       takes an armed custom event before a pick); once it has come, the waiting one is made due again
       exactly as its purchase made it (ce_requeue_tick), so it still comes, with its own charge and
       nothing charged twice;
     - a Barrel of Babies waiting (The Tree of Life, New Believers ride the same trigger): the barrel
       is never replaced -- it comes first, and the custom event is made due right after it;
     - a village where nobody lives, or nobody the trigger's own draw accepts: delivered all the same
       (story_empty_village.inc ce_trigger_bypass).
   Only one custom event is queued at a time: while one is armed (it comes within seconds), the next
   waits for it.  1 = refused (another custom event armed); *displaces = 1 when a bought or picked
   island event is waiting, to be put back after this one. */
static int ce_purchase_locked(int game, int *displaces) {
    int bought;
    *displaces = 0;
    if (ce_armed || cg_busy(game)) {
        return 1;                     /* (a branching event's popups still to come: story_graph.inc) */
    }
    switch (game) {
    case 3:
        bought = *(volatile unsigned char *)(uintptr_t)VV3_ISLAND_FLAG != 0 || story_bought_on_its_way(3);
        break;
    case 4:
        /* A Barrel of Babies writes the same timer, and the keeper holds its write too: with the Barrel armed
           and no Island Event token (every Island Event purchase sets it, and the Barrel's file keeps it across
           a quit), what the keeper holds is the Barrel's -- never an island event to deliver afterwards (Codex,
           #745; the companion's own host entry says the same, vv4_story_island_on_its_way). */
        if (*(volatile unsigned char *)(uintptr_t)VV4_ISLAND_TOKEN != 0) {
            bought = 1;
        } else {
            bought = *(volatile unsigned char *)(uintptr_t)VV4_BARREL_ARMED == 0 && story_bought_on_its_way(4);
        }
        break;
    case 5:
        bought = (read_u32(VV5_PURCHASE_FLAGS) & 0x30u) != 0;   /* the island bits; the Barrel's is 0x04 */
        break;
    default:
        bought = story_bought_on_its_way(game);
        break;
    }
    *displaces = bought || (pick_slot >= 0 && pick_game == game);
    return 0;
}

/* Every frame (VvfpStoryInstall), in the village the custom event was bought in:
     - the custom event has come: the bought or picked event it went ahead of is made due again,
       exactly as its purchase made it (GAMES[game].arm, which the island timer's keeper sees, so the
       game's own next event still keeps its time) -- once nothing else is on its way;
     - the custom event is still armed behind a Barrel of Babies that has now come (the game
       rescheduled the timer for its next natural event): it is made due now. */
static int ce_barrel_waiting(int game) {
    return (game == 4 && *(volatile unsigned char *)(uintptr_t)VV4_BARREL_ARMED != 0)
        || (game == 5 && (read_u32(VV5_PURCHASE_FLAGS) & 0x0Cu) != 0);
}

static void ce_requeue_tick(int game) {
    if (ce_requeue_due == game) {
        if (!story_village_is(game, &ce_requeue_village)) {
            ce_requeue_due = 0;
        } else if (!ce_armed && !GAMES[game].island_pending() && !time_skip_event_open()) {
            ce_requeue_due = 0;
            (void)GAMES[game].arm();
        }
    }
    if (ce_requeue_game != 0 && !ce_armed && ce_requeue_due == 0) {
        ce_requeue_game = 0;               /* the custom event was dropped: the waiting one is untouched */
    }
    if (ce_behind_barrel == game && (!ce_armed || ce_armed_event.game != game)) {
        ce_behind_barrel = 0;
    } else if (ce_behind_barrel == game && !ce_barrel_waiting(game) && !ce_wait_arm && !ce_asked
               && story_village_is(game, &ce_armed_village) && !GAMES[game].island_pending()
               && !time_skip_event_open()) {
        ce_behind_barrel = 0;
        (void)GAMES[game].arm();       /* the barrel has come: this event now */
    }
}

static int story_custom_island_event(int game, HWND owner) {
    const char *refusal;
    int displaces;
    if (!story_installed(game) || ce_adapter_for(game) == NULL) {
        return 0;
    }
    drop_lapsed_pick();
    ce_drop_lapsed();
    if (ce_purchase_locked(game, &displaces)) {
        MessageBoxA(owner,
                    vvfp_tr("vvfp.story/story_custom_ui.story_custom_island_event.s10",
                            "Your last custom island event is still on its way. It arrives within seconds once you close this screen; then you can buy the next one.", 400),
                    "Not right now", MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
        return 0;
    }
    ui.game = game;
    ui.a = ce_adapter_for(game);
    ui.spawn_editing = ui.change_editing = ui.other_select = -1;
    refusal = ui.a->arm_refusal();
    if (refusal != NULL) {
        ui_message(owner, refusal);
        return 0;
    }
    if (ui.draft_game != game) {
        memset(&ui.draft, 0, sizeof ui.draft);
        memset(&ui.choice, 0, sizeof ui.choice);
        ui.draft_game = game;
    }
    {
        INT_PTR answer = DialogBoxParamA(module_instance, MAKEINTRESOURCEA(IDD_CUSTOM), owner, ui_main_dialog,
                                         UI_MODE_EVENT);
        if (answer == IDC_CE_LIBRARY) {
            return cg_library_purchase(game, owner);   /* an event from the library (story_graph.inc) */
        }
        if (answer != IDOK) {
            return 0;
        }
    }
    char prompt[600];
    wsprintfA(prompt, vvfp_tr("vvfp.story/story_custom_ui.story_custom_island_event.s3",
                              "Do you want to buy Custom Island Event for %s tech points?\r\nPress OK to confirm, or Cancel.",
                              400), story_price_text(game));
    if (MessageBoxA(owner, prompt,
                    "Origins Upgrades",
                    MB_OKCANCEL | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND) != IDOK) {
        return 0;
    }
    /* The village may have moved on while the boxes were open. */
    refusal = ce_choice_refusal(game, &ui.draft, &ui.choice);   /* plain: ce_refusal */
    if (refusal == NULL && ce_purchase_locked(game, &displaces)) {
        refusal = "Your last custom island event is still on its way.";
    }
    if (refusal != NULL || !ce_arm_with(game, &ui.draft, &ui.choice, 0)) {
        ui_message(owner, refusal != NULL ? refusal
                                          : "The event can not happen right now. No tech points have been deducted.");
        return 0;
    }
    lstrcpynA(ce_bought_title, ce_armed_event.title, (int)sizeof ce_bought_title);
    memset(&ui.draft, 0, sizeof ui.draft);     /* queued: start the next one fresh */
    memset(&ui.choice, 0, sizeof ui.choice);
    ui_message(owner, ce_wait_arm
                          ? "Your custom island event is on its way. A new village always has its "
                            "first two island events first, so it arrives right after them."
                          : displaces
                          ? vvfp_tr("vvfp.story/story_custom_ui.story_custom_island_event.s12",
                                    "Your custom island event is on its way. It comes first; the island event already on its way comes right after it.", 400)
                          : "Your custom island event is on its way.");
    return 1;
}
