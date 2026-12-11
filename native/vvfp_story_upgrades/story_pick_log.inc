/* PICK ISLAND EVENT IN THE LOGS -- included by vvfp_story_upgrades.c after label_of.

   The owner, 2026-12-06: "everything is important and must be logged for everything in all vv and vf games" -- the
   logs are a second source of truth.  Pick Island Event wrote nothing of its own: the event it brought is in the
   Island Events log when it comes, but not that it was bought, that a purchase was refused, or that a bought pick
   never came.  Each of those is now one "Village changed" record in the Births and Conceptions log, the record the
   Origins Island Event purchase writes ("  Island Event: on its way"), through the same writer
   (native/shared/village_change_log.h, the Parentage Export's village-wide record): held until the next save like
   every record, so the log never runs ahead of the save, and nothing at all without the Parentage Export (its row
   off).  The same in all five games, for every kind of event the picker lists (the game's own, More Island Events',
   the Isola Grand Event Collection's and the procedural ones):

     Bought (the purchase confirmed, the event armed, the price taken):
         Village changed
           Pick Island Event: on its way
           Event: The Strange Berries
           Setting: Result: The berries are sweet          (each setting not left Random, as the confirmation
                                                             listed it)
           Override: on                                     (bought with the override ticked)
           Tech points: 45000 -> 15000                      (only while the upgrades cost Tech Points)
           Changed by: Pick Island Event

     Not bought (the player tried to buy and was refused; nothing armed, nothing charged):
           Pick Island Event: not bought
           Event: The Climb                                 (left out when no event had been chosen yet)
           Reason: The Climb needs a villager of 18 or more ...   (what the player was told)
           Changed by: Pick Island Event

     Cancelled (bought, then not delivered within ten minutes -- the picker's own word for it, "so it was
     cancelled"):
           Pick Island Event: cancelled
           Event: The Strange Berries
           Reason: It did not happen within ten minutes.
           Changed by: Pick Island Event

     Could not happen (bought, due, and the event's own condition no longer held: the game's own choice ran):
           Pick Island Event: could not happen
           Event: The Strange Berries
           Reason: It was due, but it could not happen then. It needs ... The island event the game chose happened
                   instead.
           Changed by: Pick Island Event

   Nothing is written for what did not happen: the player closing the picker or answering Cancel (nothing was bought
   or refused), a natural island event the collection put in a natural one's place (pick_natural: not the player's
   pick), a pick set aside while another village is loaded (it waits for its own village: story_queue.inc), or one
   thrown away by Start Over or a deleted tribe (that village and its logs are gone). */

#include "../shared/village_change_log.h"

/* The purchase under way (VvfpStoryPickIslandEvent): its game and the event chosen, "" before one is. */
static int pl_game;
static char pl_title[240];
static char pl_settings[1400];          /* "  Setting: ...\n" lines */
static int pl_override;

#ifdef VVFP_TEST
static int pl_test_logged;              /* the records handed over (the harness counts them) */
static char pl_test_lines[2048];        /* ...and the last one's lines */
#endif

/* The event's title as the game shows it, in English (the logs' language): "Title (variant)", New Believers' titles
   in the Guardians of Isola wording when that rewrite is on (the Island Events log's "Event:" names it so). */
static void pl_title_of(int game, const story_event *e, char *out, int size) {
    int n, k;
    const char *title = e->title != NULL ? e->title : "";
    if (game == 5 && cg_guardians_on()) {
        for (k = 0; k < (int)(sizeof VV5_GUARDIANS_TITLES / sizeof VV5_GUARDIANS_TITLES[0]); ++k) {
            if (lstrcmpA(title, VV5_GUARDIANS_TITLES[k][0]) == 0) {
                title = VV5_GUARDIANS_TITLES[k][1];
                break;
            }
        }
    }
    lstrcpynA(out, title, size);
    n = lstrlenA(out);
    while (n > 0 && out[n - 1] == ' ') {
        out[--n] = '\0';
    }
    if (e->variant != NULL && e->variant[0] != '\0' && n + lstrlenA(e->variant) + 4 <= size) {
        wsprintfA(out + n, " (%s)", e->variant);
    }
}

/* One "Village changed" record: "  Pick Island Event: <what>", the event, then `rest` (each "  Label: value\n"). */
static void pl_write(int game, const char *what, const char *title, const char *rest) {
    char lines[2048];
    int n;
    if (game < 1 || game > 5) {
        return;
    }
    n = wsprintfA(lines, "  Pick Island Event: %s\n", what);
    if (title != NULL && title[0] != '\0' && n + lstrlenA(title) + 16 < (int)sizeof lines) {
        n += wsprintfA(lines + n, "  Event: %s\n", title);
    }
    if (rest != NULL && n + lstrlenA(rest) < (int)sizeof lines - 40) {
        lstrcpyA(lines + n, rest);
        n += lstrlenA(rest);
    }
    lstrcpyA(lines + n, "  Changed by: Pick Island Event\n");
#ifdef VVFP_TEST
    ++pl_test_logged;
    lstrcpynA(pl_test_lines, lines, (int)sizeof pl_test_lines);
#endif
    (void)vv_change_log_village(game, VV_KIND_VILLAGE, lines);
}

/* "  Reason: <why>\n", the reason on one line as a sentence: a message box's line breaks become spaces, the first
   letter a capital, a full stop at the end. */
static void pl_reason_line(const char *why, char *out, int size) {
    int i, n, start;
    start = n = wsprintfA(out, "  Reason: ");
    for (i = 0; why != NULL && why[i] != '\0' && n + 3 < size; ++i) {
        char c = why[i] == '\r' || why[i] == '\n' || why[i] == '\t' ? ' ' : why[i];
        if (c == ' ' && out[n - 1] == ' ') {
            continue;
        }
        out[n++] = c;
    }
    while (n > start && out[n - 1] == ' ') {
        --n;
    }
    if (n > start && out[start] >= 'a' && out[start] <= 'z') {
        out[start] = (char)(out[start] - 'a' + 'A');
    }
    if (n > start && out[n - 1] != '.' && out[n - 1] != '!' && out[n - 1] != '?') {
        out[n++] = '.';
    }
    out[n++] = '\n';
    out[n] = '\0';
}

/* A purchase begins (the Pick Island Event button). */
static void pl_begin(int game) {
    pl_game = game;
    pl_title[0] = '\0';
    pl_settings[0] = '\0';
    pl_override = 0;
}

/* The event the player chose: a table event, or one named by its title (More Island Events, the collection, the
   procedural events). */
static void pl_chosen_event(int game, const story_event *e) {
    pl_title_of(game, e, pl_title, (int)sizeof pl_title);
}

static void pl_chosen(const char *title) {
    lstrcpynA(pl_title, title != NULL ? title : "", (int)sizeof pl_title);
}

/* The settings the confirmation listed (`summary`, "\r\n" before each; "" or NULL none) and the override box. */
static void pl_chosen_settings(const char *summary, int override_on) {
    const char *p = summary;
    int n = 0;
    pl_settings[0] = '\0';
    pl_override = override_on;
    while (p != NULL && *p != '\0') {
        const char *end;
        int len;
        while (*p == '\r' || *p == '\n') {
            ++p;
        }
        end = p;
        while (*end != '\0' && *end != '\r' && *end != '\n') {
            ++end;
        }
        len = (int)(end - p);
        if (len > 0 && n + len + 16 < (int)sizeof pl_settings) {
            n += wsprintfA(pl_settings + n, "  Setting: ");
            lstrcpynA(pl_settings + n, p, len + 1);
            n += len;
            pl_settings[n++] = '\n';
            pl_settings[n] = '\0';
        }
        p = end;
    }
}

/* The purchase refused, with what the player was told. */
static void pl_refused(const char *why) {
    char reason[900];
    pl_reason_line(why, reason, (int)sizeof reason);
    pl_write(pl_game, "not bought", pl_title, reason);
}

/* The purchase done: the event armed and (when the upgrades cost Tech Points) the price taken. */
static void pl_bought(int tech_before, int tech_after) {
    char rest[sizeof pl_settings + 120];
    int n;
    lstrcpyA(rest, pl_settings);
    n = lstrlenA(rest);
    if (pl_override) {
        n += wsprintfA(rest + n, "  Override: on\n");
    }
    if (tech_before != tech_after) {
        wsprintfA(rest + n, "  Tech points: %d -> %d\n", tech_before, tech_after);
    }
    pl_write(pl_game, "on its way", pl_title, rest);
}

/* A bought pick that was not delivered within ten minutes (drop_lapsed_pick). */
static void pl_lapsed(int game, const story_event *e) {
    char title[240];
    if (e == NULL) {
        return;
    }
    pl_title_of(game, e, title, (int)sizeof title);
    pl_write(game, "cancelled", title, "  Reason: It did not happen within ten minutes.\n");
}

/* A bought pick that was due but could not happen (the selector's own condition; More Island Events' draw). */
static void pl_undelivered(int game, const story_event *e) {
    char title[240], needs[400], reason[700];
    if (e == NULL) {
        return;
    }
    pl_title_of(game, e, title, (int)sizeof title);
    lstrcpynA(needs, event_requires(e), (int)sizeof needs);
    wsprintfA(reason, "  Reason: It was due, but it could not happen then. It needs %s. "
                      "The island event the game chose happened instead.\n", needs);
    pl_write(game, "could not happen", title, reason);
}

/* Refused before the picker opened, by the Origins companion's own Island Event lock (native/shared/story_bridge.h
   vvfp_story_pick_clicked): `reason` is what its box told the player. */
__declspec(dllexport) void __stdcall VvfpStoryLogPickRefused(int game, const char *reason) {
    if (game < 1 || game > 5 || !story_installed(game)) {
        return;
    }
    pl_begin(game);
    pl_refused(reason);
}

#ifdef VVFP_TEST
/* The Pick Island Event records handed over so far, and the last one's lines into `out` (`size` bytes). */
__declspec(dllexport) int __stdcall VvfpStoryProbePickLogged(char *out, int size) {
    if (out != NULL && size > 0) {
        lstrcpynA(out, pl_test_lines, size);
    }
    return pl_test_logged;
}
#endif
