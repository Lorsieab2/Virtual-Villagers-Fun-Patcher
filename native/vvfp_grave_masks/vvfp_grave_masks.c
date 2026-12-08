/* VVFP Grave Masks -- New Believers: a grave's portrait wears the mask its villager wore in life.

   Two rows, one companion (the owner, 2026-12-07):
     "Heathen Masks on the Shrine to the Ancestors" (flag "VVFP Shrine Grave Masks.txt"): "in owners defaults toggle
         heathen masks on for shrine to ancestors" -- what it does, the owner chose: "Mask on the portrait".  Each
         Heathen grave at the mud hut ("VVFP Heathen Mausoleum.dll"'s table) is drawn wearing the mask they wore.
     "Masks on the Mausoleum's Graves" (flag "VVFP Mausoleum Grave Masks.txt"): "i also wanted a toggle for the
         mausoleum too. for people who wore masks to wear them or not".  Each grave in the believers' own Roster of
         the Dead 0x5481A8 whose villager wore a mask (a former Heathen who kept it through "Heathens Keep Their Masks
         When Converted", a mask chosen with Change Appearance, an older Heathen grave there) wears it.
   Without either flag nothing is installed.  With one, the other roster's graves are the game's own.

   THE STOCK GAME (read from the stock executable).
     The Mausoleum screen's row draw (0x43F749..0x43F93B, ebp the grave, ebx the screen's renderer) draws each grave's
     figure: the body (fetch 0x451D00 at 0x43F85C, draw 0x409CA0 at 0x43F8AE), then the head -- the head fetch
     0x451DA0 at 0x43F8DF (thiscall on the sprite manager 0x5258B8: out, turn 5, sex, the grave's head +0x20, the
     float scale, &sheet, 0; it answers the cell's offset), x and y less that offset, and the draw `call 0x409CA0`
     at 0x43F910 (sheet, x, y, row = the head, column = 5, + 8 for a grave of 1100 or more, the integer scale, 0).
     The float scale is the row's own local, [esp+0x14] at 0x43F8B3 -- [esp+0x34] when 0x409CA0 is entered from
     0x43F910.
     The village draws a Heathen's mask the same way (0x472919..0x47298F): the same fetch with head 0x1E + the mask
     (0 Blue, 1 Orange, 2 Red, 3 Purple, 4 the Tribal Chief's; 0x4728C6..0x472915), which answers the mask sheet
     (vv5_heathenheads, 8 facings x 5 masks) and its offset, then the mask drawn at the head's place with the head's
     offset put back and the mask's taken off, row = the mask, column = the facing.
     The roster writer 0x464C70 (thiscall (record, burier id), ret 8; ecx the roster: the believers' 0x5481A8, or
     the Heathens' table "VVFP Heathen Mausoleum.dll" routes a Heathen's burial to) copies the record's name +0x1B9C
     (0x19 bytes), age +0x1B8C, head +0x1BB8 and body +0x1BBC into the grave's +0, +0x1C, +0x20 and +0x24.

   WHAT THIS DOES (run-time sites, both or none, stock bytes checked first: native/shared/install_sites.h):
     0x43F910  the head draw: the game's own draw first, then, for a grave of a ticked roster whose mask is proven
               (below), the game's own mask: the fetch with head 0x1E + the mask, facing 5 (the portrait's: the
               front, as the head's), the float scale the head's fetch was given, and the draw 0x409CA0 on the same
               renderer at the head's place (its offset put back, the mask's taken off), row = the mask, column 5,
               the head's integer scale -- as the village draws a Heathen's mask.  The game's own art, nothing else.
     0x464C70  the roster writer's entry: THE MASK AT DEATH.  The record the writer is given is still the one who
               died (the burial and every grave Cause of Death lays): the mask drawn on them then (mask_line.h
               vv_mask_value: a Heathen's own -- the game's choice or the one "Heathens Keep Their Masks When
               Converted" draws on them -- else the Origins companion's mask) is kept with the grave's name, age,
               head and body and its roster, so a record slot reused after the death never changes it.  Then the
               writer's own first instructions, and on.

   WHICH MASK A GRAVE WEARS -- only one that is proven, never a guess (the owner: "never invent one"):
     1. what this companion kept at the death: its own file, "Virtual Villagers Fun Patcher\Save <S>\Data\Grave
        Masks\Grave Masks - Save <S>.dat" (written at each grave, so a grave is never left without it), the newest
        entry of the same roster, name, age, head and body;
     2. else the Deaths log of the save ("...\Save <S>\Logs\Deaths and Disappearances\Virtual Villagers 5 Deaths
        Log <n>.txt", and the older "Virtual Villagers Fun Patcher Logs\Save <S>\..." folders): a "Death" record
        of the same name, "Age at death", "Head" and "Body" whose "Grave:" is that roster's ("the Shrine to the
        Ancestors (...)" the Heathens', any other grave the believers'), and its "Mask:" line.  Every such record
        must name the same mask; records that disagree prove nothing.
     Otherwise the grave keeps the game's own portrait, unmasked.

   THE FILE: header 'VGM1', version 1, game 5, count, slot (five little-endian u32s; the slot at +16 as every
   per-save .dat), then count entries of GM_ENTRY bytes (roster 0 the believers' / 1 the Shrine's, mask 0 none /
   1 Blue .. 5 the Tribal Chief's, two bytes 0, age, head, body, the name char[32] ended by a NUL), oldest first,
   GM_MAX at most (the newest kept).  Read and written through sidecar_io.h: a file that is not exactly that is set
   aside, never overwritten; a locked one is never written, and what waits for it is written once it opens.

   SAFETY.  Our steps run under structured exception handling; a fault leaves the stock behaviour (the head is
   always drawn first).  No debug output; no text is shown; nothing is written to a save. */
#include <windows.h>
#include <shlobj.h>
#include <string.h>
#include "../shared/install_sites.h"
#include "../shared/patcher_files.h"
#include "../shared/sidecar_io.h"
#include "../shared/save_data_path.h"   /* paths measured, never guessed */
#include "../shared/game_save_slot.h"
#include "../shared/heathen_mausoleum.h"
#include "../shared/mask_line.h"

#define GM_GAME 5
#define GM_FLAG_SHRINE "VVFP Shrine Grave Masks.txt"
#define GM_FLAG_MAUSOLEUM "VVFP Mausoleum Grave Masks.txt"

/* The game. */
#define G_ROSTER 0x5481A8u           /* the believers' Roster of the Dead: 500 entries of 0x5C */
#define G_GRAVES 500u
#define G_GRAVE 0x5Cu
#define G_SPRITES 0x5258B8u          /* the sprite manager the row draw's fetches are called on */
#define G_HEAD_FETCH 0x451DA0u       /* thiscall (out, turn, sex, head, float scale, &sheet, &base); ret 0x1C */
#define G_DRAW 0x409CA0u             /* thiscall on &renderer (sheet, x, y, row, column, scale, 0); ret 0x1C */
#define G_WRITER 0x464C70u
#define G_WRITER_NEXT 0x464C77u
#define G_HEAD_DRAW 0x43F910u
#define PORTRAIT_TURN 5              /* the row draw's facing: the front */
#define MASK_HEAD 0x1E               /* the fetch's first mask: + 0 Blue .. + 4 the Tribal Chief's */
#define SCALE_FROM_ARGS 0x30u        /* the row's float scale, from the head draw's first argument */

/* The record (vv5). */
#define R_AGE 0x1B8Cu
#define R_NAME 0x1B9Cu
#define R_HEAD 0x1BB8u
#define R_BODY 0x1BBCu
#define NAME_BYTES 0x19u

/* A grave (the stock roster's layout, the Heathens' table's too). */
#define E_AGE 0x1Cu
#define E_HEAD 0x20u
#define E_BODY 0x24u
#define E_SEX 0x33u                  /* 1 when the record's sex was 0 (the writer, 0x464D11) */

#define ROSTER_BELIEVERS 0
#define ROSTER_SHRINE 1

typedef int *(__fastcall *fetch_fn)(void *self, void *unused_edx, int *out, int turn, int sex, int head,
                                    float scale, void **sheet, int *base);
typedef void (__fastcall *draw_fn)(void *renderer, void *unused_edx, void *sheet, int x, int y, int row, int column,
                                   int scale, int flags);

static int g_installed;
static int g_shrine;                 /* the rows ticked */
static int g_mausoleum;

/* ---- what is kept -------------------------------------------------------------------------------------------- */

#define GM_MAGIC 0x314D4756u         /* 'VGM1' */
#define GM_VERSION 1u
#define GM_HEADER 20u
#define GM_NAME 32
#define GM_MAX 4096
#define GM_PENDING_MAX 256

typedef struct {
    unsigned char roster;            /* ROSTER_* */
    unsigned char mask;              /* 0 none, 1 Blue .. 5 the Tribal Chief's (mask_line.h) */
    unsigned char zero[2];
    int age, head, body;
    char name[GM_NAME];
} gm_entry;

#define GM_ENTRY ((unsigned int)sizeof(gm_entry))

/* One grave's key: its roster, name, age, head and body. */
typedef struct {
    int roster;
    char name[NAME_BYTES + 1];
    int age, head, body;
} gm_key;

static int key_matches(const gm_key *k, int roster, const char *name, int age, int head, int body) {
    return k->roster == roster && k->age == age && k->head == head && k->body == body
        && lstrcmpA(k->name, name) == 0;
}

/* ---- the paths ------------------------------------------------------------------------------------------------ */

#define GM_RESERVE ((int)sizeof(".unreadable-4294967295-999"))

/* "<Documents>\LDW\<the exe's name>", 0 when it does not fit with `room` more. */
static int base_path(char *out, int room) {
    char docs[MAX_PATH], exe[MAX_PATH];
    char *base = exe, *p, *dot = NULL;
    DWORD n;
    if (!SHGetSpecialFolderPathA(NULL, docs, CSIDL_PERSONAL, FALSE)) {
        return 0;
    }
    n = GetModuleFileNameA(NULL, exe, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) {
        return 0;
    }
    for (p = exe; *p != '\0'; ++p) {
        if (*p == '\\') {
            base = p + 1;
            dot = NULL;
        } else if (*p == '.') {
            dot = p;
        }
    }
    if (dot != NULL) {
        *dot = '\0';
    }
    if (base[0] == '\0' || lstrlenA(docs) + (int)sizeof("\\LDW\\") - 1 + lstrlenA(base) + room >= MAX_PATH) {
        return 0;
    }
    wsprintfA(out, "%s\\LDW\\%s", docs, base);
    return 1;
}

/* This companion's file for `slot` (its folders made when `make`). */
static int data_path(int slot, char *out, int make) {
    /* Built and MEASURED (native/shared/save_data_path.h), never a guessed slack: "120 characters more" refused a
       legal path under a long Documents folder, as the Shrine's own file was (the owner, 2026-12-07). */
    return vv_save_data_path(slot, "Grave Masks", "Grave Masks - Save %d.dat", GM_RESERVE, make, out);
}

/* ---- the file ------------------------------------------------------------------------------------------------- */

static vv_sidecar_gate g_gate;
static unsigned int g_buffer[(GM_HEADER + GM_MAX * sizeof(gm_entry)) / 4u + 1u];
static gm_entry g_merge[GM_MAX];

static int entry_valid(const gm_entry *e) {
    int i;
    if (e->roster > ROSTER_SHRINE || e->mask > 5 || e->zero[0] != 0 || e->zero[1] != 0 || e->age <= 0) {
        return 0;
    }
    for (i = 0; i < GM_NAME; ++i) {
        if (e->name[i] == '\0') {
            return i > 0 && i <= (int)NAME_BYTES;
        }
    }
    return 0;
}

static int valid_file(const unsigned char *data, DWORD len, void *ctx) {
    const unsigned int *u = (const unsigned int *)data;
    unsigned int count, i;
    if (len < GM_HEADER || u[0] != GM_MAGIC || u[1] != GM_VERSION || u[2] != GM_GAME
        || u[4] != (unsigned int)*(const int *)ctx) {
        return 0;
    }
    count = u[3];
    if (count > (unsigned int)GM_MAX || len != GM_HEADER + count * GM_ENTRY) {
        return 0;
    }
    for (i = 0; i < count; ++i) {
        if (!entry_valid((const gm_entry *)(data + GM_HEADER + i * GM_ENTRY))) {
            return 0;
        }
    }
    return 1;
}

/* `slot`'s file into g_buffer: sidecar_io.h's load status. */
static int read_file(int slot, DWORD *got) {
    char path[MAX_PATH];
    vv_sidecar_gate_bind(&g_gate, slot);
    *got = 0;
    if (!data_path(slot, path, 0)) {
        vv_sidecar_gate_block(&g_gate);
        return VV_SIDECAR_LOAD_BLOCKED;
    }
    return vv_sidecar_load(&g_gate, path, (unsigned char *)g_buffer, sizeof g_buffer, got, valid_file, &slot);
}

/* Kept at a death and not in the file yet (the file was locked a moment, or not written yet). */
static struct {
    int slot;
    gm_entry e;
} g_pending[GM_PENDING_MAX];
static int g_pending_count;
static int g_cache_slot = -1;        /* the slot g_cache holds (-1: read it again) */
static DWORD g_cache_tick;

/* What waits for `slot` written after its file's entries.  1 when nothing waits for it any more. */
static int flush(int slot) {
    char path[MAX_PATH];
    unsigned int header[5];
    const void *parts[2];
    DWORD sizes[2], got;
    int have = 0, count, i, kept;
    int status = read_file(slot, &got);
    if (status == VV_SIDECAR_LOAD_BLOCKED || !data_path(slot, path, 1)) {
        return 0;
    }
    if (status == VV_SIDECAR_LOAD_VALID) {
        have = (int)g_buffer[3];
        memcpy(g_merge, (const unsigned char *)g_buffer + GM_HEADER, (size_t)have * GM_ENTRY);
    }
    count = have;
    for (i = 0; i < g_pending_count; ++i) {
        if (g_pending[i].slot != slot) {
            continue;
        }
        if (count == GM_MAX) {       /* the newest kept */
            memmove(&g_merge[0], &g_merge[1], (GM_MAX - 1) * sizeof g_merge[0]);
            --count;
        }
        g_merge[count++] = g_pending[i].e;
    }
    header[0] = GM_MAGIC;
    header[1] = GM_VERSION;
    header[2] = GM_GAME;
    header[3] = (unsigned int)count;
    header[4] = (unsigned int)slot;
    parts[0] = header;
    sizes[0] = sizeof header;
    parts[1] = g_merge;
    sizes[1] = (DWORD)count * GM_ENTRY;
    if (!vv_sidecar_publish(&g_gate, path, parts, sizes, count > 0 ? 2 : 1)) {
        return 0;
    }
    for (i = 0, kept = 0; i < g_pending_count; ++i) {
        if (g_pending[i].slot != slot) {
            g_pending[kept++] = g_pending[i];
        }
    }
    g_pending_count = kept;
    g_cache_slot = -1;
    return 1;
}

/* What waits, for every slot it waits for. */
static void flush_all(void) {
    int tried[6] = { 0 }, i;
    for (i = 0; i < g_pending_count; ++i) {
        int slot = g_pending[i].slot;
        if (slot >= 1 && slot <= 5 && !tried[slot]) {
            tried[slot] = 1;
            if (flush(slot)) {
                i = -1;              /* the list changed: from the start (each slot is tried once) */
            }
        }
    }
}

/* ---- the Deaths log ------------------------------------------------------------------------------------------- */

#define LOG_MAX GM_MAX
#define LOG_FILES 64
#define LOG_FILE_MAX (8u * 1024u * 1024u)

typedef struct {
    gm_key key;
    int mask;
} gm_logged;

static gm_logged g_logged[LOG_MAX];
static int g_logged_count;

static int starts(const char *line, const char *with) {
    int n = lstrlenA(with);
    return strncmp(line, with, (size_t)n) == 0;
}

static int read_int(const char *text, int *out) {
    int v = 0, sign = 1, digits = 0;
    if (*text == '-') {
        sign = -1;
        ++text;
    }
    while (*text >= '0' && *text <= '9' && digits < 9) {
        v = v * 10 + (*text++ - '0');
        ++digits;
    }
    if (digits == 0 || (*text != '\0' && *text != ' ')) {
        return 0;
    }
    *out = v * sign;
    return 1;
}

/* One "Death" record's lines, [from, to): kept when its name, age at death, head, body and grave are there. */
static void log_record(char *const *lines, int from, int to) {
    gm_logged g;
    int i, have_name = 0, have_age = 0, have_head = 0, have_body = 0, roster = -1, mask = 0;
    memset(&g, 0, sizeof g);
    for (i = from; i < to; ++i) {
        const char *l = lines[i];
        if (starts(l, "  Name: ")) {
            lstrcpynA(g.key.name, l + 8, (int)sizeof g.key.name);    /* the grave keeps 0x19 bytes of it */
            have_name = g.key.name[0] != '\0';
        } else if (starts(l, "  Age at death: ")) {
            have_age = read_int(l + 16, &g.key.age);
        } else if (starts(l, "  Head: ")) {
            have_head = read_int(l + 8, &g.key.head);
        } else if (starts(l, "  Body: ")) {
            have_body = read_int(l + 8, &g.key.body);
        } else if (starts(l, "  Grave: ")) {
            roster = starts(l + 9, HM_GRAVE_PREFIX) ? ROSTER_SHRINE
                : starts(l + 9, "no grave") ? -1 : ROSTER_BELIEVERS;
        } else if (starts(l, "  Mask: ")) {
            int k;
            for (k = 1; k <= 5; ++k) {
                if (lstrcmpA(l + 8, VV_MASK_NAMES[k]) == 0) {
                    mask = k;
                }
            }
        }
    }
    if (!have_name || !have_age || !have_head || !have_body || roster < 0 || g_logged_count >= LOG_MAX) {
        return;
    }
    g.key.roster = roster;
    g.mask = mask;
    g_logged[g_logged_count++] = g;
}

/* One log file's text (NUL-ended, changed in place): its Death records. */
static void log_parse(char *text) {
    static char *lines[65536];
    int n = 0, i, start = -1;
    char *p = text;
    while (*p != '\0' && n < 65536) {
        char *end = p;
        lines[n++] = p;
        while (*end != '\0' && *end != '\n') {
            ++end;
        }
        if (end > p && end[-1] == '\r') {
            end[-1] = '\0';
        }
        if (*end == '\0') {
            break;
        }
        *end = '\0';
        p = end + 1;
    }
    for (i = 0; i <= n; ++i) {
        int head = i == n || lines[i][0] != ' ';
        if (head) {
            if (start >= 0) {
                log_record(lines, start + 1, i);
            }
            start = i < n && starts(lines[i], "Death ") ? i : -1;
        }
    }
}

static void log_file(const char *path) {
    HANDLE file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL,
                              OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    DWORD size, got = 0;
    char *text;
    if (file == INVALID_HANDLE_VALUE) {
        return;
    }
    size = GetFileSize(file, NULL);
    if (size == INVALID_FILE_SIZE || size == 0 || size > LOG_FILE_MAX) {
        CloseHandle(file);
        return;
    }
    text = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1u);
    if (text != NULL && ReadFile(file, text, size, &got, NULL) && got == size) {
        text[size] = '\0';
        log_parse(text);
    }
    if (text != NULL) {
        HeapFree(GetProcessHeap(), 0, text);
    }
    CloseHandle(file);
}

/* Every Deaths log of `slot`, in its folders (the save's own, then the older per-slot ones). */
static void log_read(int slot) {
    static const char *const FOLDERS[3] = {
        "\\Virtual Villagers Fun Patcher\\Save %d\\Logs\\Deaths and Disappearances",
        "\\Virtual Villagers Fun Patcher Logs\\Save %d\\Deaths and Disappearances",
        "\\Virtual Villagers Fun Patcher Logs\\Save %d\\Deaths",
    };
    char base[MAX_PATH], path[MAX_PATH], part[160];
    int f, n;
    g_logged_count = 0;
    if (slot < 1 || slot > 5 || !base_path(base, 0)) {     /* each log's whole path is measured below */
        return;
    }
    for (f = 0; f < 3; ++f) {
        for (n = 1; n <= LOG_FILES; ++n) {
            DWORD attrs;
            wsprintfA(part, FOLDERS[f], slot);
            if (lstrlenA(base) + lstrlenA(part) + (int)sizeof("\\Virtual Villagers 5 Deaths Log 4294967295.txt") - 1
                    >= MAX_PATH) {
                break;                     /* a path too long to name: no build could have written it */
            }
            wsprintfA(path, "%s%s\\Virtual Villagers 5 Deaths Log %d.txt", base, part, n);
            attrs = GetFileAttributesA(path);
            if (attrs == INVALID_FILE_ATTRIBUTES || (attrs & FILE_ATTRIBUTE_DIRECTORY) != 0) {
                break;
            }
            log_file(path);
        }
    }
}

/* ---- the proof ------------------------------------------------------------------------------------------------ */

#define GM_REREAD_MS 2000u
static gm_entry g_cache[GM_MAX];
static int g_cache_count;

/* The file and the logs of the slot on screen, read again when the slot changed or every GM_REREAD_MS. */
static void refresh(int slot) {
    DWORD now = GetTickCount(), got;
    if (slot == g_cache_slot && (DWORD)(now - g_cache_tick) < GM_REREAD_MS) {
        return;
    }
    flush_all();
    g_cache_slot = slot;
    g_cache_tick = now;
    g_cache_count = 0;
    if (slot >= 1 && slot <= 5 && read_file(slot, &got) == VV_SIDECAR_LOAD_VALID) {
        g_cache_count = (int)g_buffer[3];
        memcpy(g_cache, (const unsigned char *)g_buffer + GM_HEADER, (size_t)g_cache_count * GM_ENTRY);
    }
    log_read(slot);
}

static int entry_is(const gm_entry *e, int roster, const char *name, int age, int head, int body) {
    return e->roster == roster && e->age == age && e->head == head && e->body == body && lstrcmpA(e->name, name) == 0;
}

/* The proven mask of the grave `roster`, `name`, `age`, `head`, `body`: 1..5, or 0 (none, or not proven). */
static int proven(int roster, const char *name, int age, int head, int body) {
    int slot = vv_game_save_slot(GM_GAME), i, mask = -1;
    refresh(slot);
    for (i = g_pending_count - 1; i >= 0; --i) {
        if (g_pending[i].slot == slot && entry_is(&g_pending[i].e, roster, name, age, head, body)) {
            return g_pending[i].e.mask;
        }
    }
    for (i = g_cache_count - 1; i >= 0; --i) {
        if (entry_is(&g_cache[i], roster, name, age, head, body)) {
            return g_cache[i].mask;
        }
    }
    for (i = 0; i < g_logged_count; ++i) {
        if (key_matches(&g_logged[i].key, roster, name, age, head, body)) {
            if (mask >= 0 && mask != g_logged[i].mask) {
                return 0;            /* the records disagree: nothing is proven */
            }
            mask = g_logged[i].mask;
        }
    }
    return mask > 0 ? mask : 0;
}

/* Which roster `grave` is an entry of: ROSTER_BELIEVERS, ROSTER_SHRINE, or -1. */
static int roster_of(const unsigned char *grave) {
    UINT_PTR at = (UINT_PTR)grave;
    int count = 0;
    const unsigned char *heathens;
    if (at >= G_ROSTER && at < G_ROSTER + G_GRAVES * G_GRAVE && (at - G_ROSTER) % G_GRAVE == 0) {
        return ROSTER_BELIEVERS;
    }
    heathens = hm_graves(&count);
    if (heathens != NULL && at >= (UINT_PTR)heathens && at < (UINT_PTR)heathens + G_GRAVES * G_GRAVE
        && (at - (UINT_PTR)heathens) % G_GRAVE == 0) {
        return ROSTER_SHRINE;
    }
    return -1;
}

static int grave_mask(const unsigned char *grave) {
    char name[NAME_BYTES + 1];
    int roster = roster_of(grave), age = *(const int *)(grave + E_AGE);
    if (roster < 0 || age <= 0) {
        return 0;
    }
    memcpy(name, grave, NAME_BYTES);
    name[NAME_BYTES] = '\0';
    return proven(roster, name, age, *(const int *)(grave + E_HEAD), *(const int *)(grave + E_BODY));
}

/* ---- the hooks' work ------------------------------------------------------------------------------------------ */

/* The writer's entry (ecx the roster, the record its first argument): the mask they wore, kept with the grave. */
static void __cdecl capture(unsigned int roster, const unsigned char *record) {
    __try {
        int count = 0, which, slot;
        unsigned int i;
        const unsigned char *heathens;
        gm_entry e;
        if (record == NULL) {
            return;
        }
        heathens = hm_graves(&count);
        which = roster == G_ROSTER ? ROSTER_BELIEVERS
            : heathens != NULL && roster == (unsigned int)(UINT_PTR)heathens ? ROSTER_SHRINE : -1;
        slot = vv_game_save_slot(GM_GAME);
        if (which < 0 || slot < 1 || slot > 5 || *(const int *)(record + R_AGE) <= 0) {
            return;
        }
        /* The writer's own test (0x464C77..0x464C98): a grave is written only into an entry whose age word (+0x1C) is
           0, among its 500.  With every entry taken it writes nothing, so nothing is kept either. */
        for (i = 0; i < G_GRAVES; ++i) {
            if (*(const int *)((const unsigned char *)(UINT_PTR)roster + E_AGE + i * G_GRAVE) == 0) {
                break;
            }
        }
        if (i == G_GRAVES) {
            return;
        }
        memset(&e, 0, sizeof e);
        e.roster = (unsigned char)which;
        e.mask = (unsigned char)vv_mask_value(GM_GAME, record);
        e.age = *(const int *)(record + R_AGE);
        e.head = *(const int *)(record + R_HEAD);
        e.body = *(const int *)(record + R_BODY);
        memcpy(e.name, record + R_NAME, NAME_BYTES);   /* the writer's own copy: 0x19 bytes, then a NUL */
        e.name[NAME_BYTES] = '\0';
        if (e.name[0] == '\0') {
            return;
        }
        if (g_pending_count == GM_PENDING_MAX) {
            memmove(&g_pending[0], &g_pending[1], sizeof g_pending[0] * (GM_PENDING_MAX - 1));
            --g_pending_count;
        }
        g_pending[g_pending_count].slot = slot;
        g_pending[g_pending_count].e = e;
        ++g_pending_count;
        flush(slot);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

/* The head draw's arguments (sheet, x, y, row, column, scale, 0), the grave and the renderer, kept for after it. */
static unsigned int g_args[7];
static float g_scale;
static const unsigned char *g_grave;
static void *g_renderer;

static void __cdecl keep_args(const unsigned int *args, const unsigned char *grave, void *renderer) {
    __try {
        memcpy(g_args, args, sizeof g_args);
        memcpy(&g_scale, (const unsigned char *)args + SCALE_FROM_ARGS, sizeof g_scale);
        g_grave = grave;
        g_renderer = renderer;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_grave = NULL;
    }
}

/* After the head: the grave's mask, the game's own, where the village would draw it. */
static void __cdecl after_head(void) {
    __try {
        const unsigned char *grave = g_grave;
        int roster, mask, kind, sex, head, at_head[2] = { 0, 0 }, at_mask[2] = { 0, 0 };
        void *sheet = NULL;
        g_grave = NULL;
        if (grave == NULL || g_renderer == NULL) {
            return;
        }
        roster = roster_of(grave);
        if ((roster == ROSTER_BELIEVERS && !g_mausoleum) || (roster == ROSTER_SHRINE && !g_shrine) || roster < 0) {
            return;
        }
        mask = grave_mask(grave);
        if (mask < 1 || mask > 5) {
            return;
        }
        kind = mask - 1;
        sex = grave[E_SEX] == 0 ? 1 : 0;            /* as the row gives its fetches (0x43F81C) */
        head = *(const int *)(grave + E_HEAD);
        ((fetch_fn)(UINT_PTR)G_HEAD_FETCH)((void *)(UINT_PTR)G_SPRITES, NULL, at_head, PORTRAIT_TURN, sex, head,
                                           g_scale, NULL, NULL);
        ((fetch_fn)(UINT_PTR)G_HEAD_FETCH)((void *)(UINT_PTR)G_SPRITES, NULL, at_mask, PORTRAIT_TURN, sex,
                                           MASK_HEAD + kind, g_scale, &sheet, NULL);
        if (sheet == NULL) {
            return;
        }
        ((draw_fn)(UINT_PTR)G_DRAW)(g_renderer, NULL, sheet, (int)g_args[1] + at_head[0] - at_mask[0],
                                    (int)g_args[2] + at_head[1] - at_mask[1], kind, PORTRAIT_TURN, (int)g_args[5],
                                    (int)g_args[6]);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

/* ---- the stubs ------------------------------------------------------------------------------------------------ */

static const unsigned int g_draw = G_DRAW;
static const unsigned int g_writer_next = G_WRITER_NEXT;
static void *g_draw_return;

/* 0x43F910 `call 0x409CA0` (ecx = &renderer, ebp = the grave; the seven arguments on the stack). */
__declspec(naked) static void head_draw_stub(void) {
    __asm {
        pushad
        lea eax, [esp + 0x24]
        push ecx
        push ebp
        push eax
        call keep_args
        add esp, 12
        popad
        pop dword ptr [g_draw_return]
        call dword ptr [g_draw]
        push dword ptr [g_draw_return]
        pushad
        call after_head
        popad
        ret
    }
}

/* 0x464C70 `push ecx; push ebp; push esi; mov [esp+8], ecx` (ecx = the roster, [esp+4] the record). */
__declspec(naked) static void writer_stub(void) {
    __asm {
        pushad
        push dword ptr [esp + 0x24]
        push ecx
        call capture
        add esp, 8
        popad
        push ecx
        push ebp
        push esi
        mov dword ptr [esp + 8], ecx
        jmp dword ptr [g_writer_next]
    }
}

/* ---- the exports ---------------------------------------------------------------------------------------------- */

int __stdcall VvfpGraveMasksInstalled(void) {
    return g_installed;
}

/* The proven mask of the grave at `entry` (an entry's address in either roster, as an int): 0 none or not proven,
   1 Blue .. 5 the Tribal Chief's -- whichever rows are ticked. */
int __stdcall VvfpGraveMasksProven(int entry) {
    int mask = 0;
    if (!g_installed) {
        return 0;
    }
    __try {
        mask = grave_mask((const unsigned char *)(UINT_PTR)(unsigned int)entry);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        mask = 0;
    }
    return mask;
}

/* ---- the install ---------------------------------------------------------------------------------------------- */

static const unsigned char HEAD_DRAW_STOCK[5] = { 0xE8, 0x8B, 0xA3, 0xFC, 0xFF };
static const unsigned char WRITER_STOCK[7] = { 0x51, 0x55, 0x56, 0x89, 0x4C, 0x24, 0x08 };
#define GM_SITES 2

void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write sites[GM_SITES];
    (void)shipped;
    if (g_installed || game != GM_GAME) {
        return;
    }
    g_shrine = vvfp_patcher_file_exists(GM_FLAG_SHRINE);
    g_mausoleum = vvfp_patcher_file_exists(GM_FLAG_MAUSOLEUM);
    if (!g_shrine && !g_mausoleum) {
        return;
    }
    vvfp_site_branch(&sites[0], G_HEAD_DRAW, 5, HEAD_DRAW_STOCK, 0xE8, (const void *)head_draw_stub);
    vvfp_site_branch(&sites[1], G_WRITER, 7, WRITER_STOCK, 0xE9, (const void *)writer_stub);
    if (vvfp_install_sites(sites, GM_SITES)) {
        g_installed = 1;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
