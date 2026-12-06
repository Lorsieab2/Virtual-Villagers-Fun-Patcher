/* The Secret City, The Tree of Life and New Believers: the Death records,
   written at the burial (with the grave's skill line and epitaph, from the
   Roster of the Dead entry the burial has just written) and at the removal
   of an unburied body.  The cause is the game's own, kept on the record
   beside health (VV3 +0xE7C, VV4 and VV5 +0x1C44), which the grave dialog
   words.  Included by vvfp_cause_of_death.c.

   THE BURIAL.  The burial clears the body's presence byte (VV3 0x462293,
   VV4 0x46A977, VV5 0x473F8F) and then calls the Roster of the Dead writer
   (VV3 0x454FF0, VV4 0x45D470, VV5 0x464C70) with the record; the writer
   takes the first free entry of 500, fills it, and on The Secret City gives
   the first 50 a gravestone (with the epitaph) as well.  Two hooks:

     the writer's shared exit, reached only when an entry was written:
       VV3 0x4551D7  edi = the entry's slot, ebp = the record
       VV4 0x45D62E  ebp = the slot, [esp+0x10] = the record
       VV5 0x464E51  the same
     right after the writer's call, reached on every burial:
       VV3 0x4622C8  edi = the record
       VV4 0x46A996  esi = the record
       VV5 0x473FAE  esi = the record

   The record is written at the second; a burial whose writer found no free
   entry gets "no grave (the Roster of the Dead was full)".

   NEW BELIEVERS' MUD HUT ("VVFP Heathen Mausoleum.dll", heathen_mausoleum.h):
   a Heathen's grave is written by the same writer into the Heathens' own
   table, so the entry is read from the table the writer was called on (its
   saved `this`, [esp+8] at 0x464E51), and a grave there is named "the
   Shrine to the Ancestors (<the skill line>)" -- the Heathen Mausoleum's
   in-game name (the owner, 2026-11-26), in either wording; a Heathen whose
   burial found that table full gets "no grave (the Shrine to the Ancestors
   was full)".  An epitaph edited on that screen names the same grave.

   THE UNBURIED BODY.  After 240 minutes the game removes a body nobody
   buried:
       VV3 0x45F437  the `div` whose quotient (the minutes) decides it: the
                     removal follows when it is 0xF0 or more; esi = record +
                     0xF10
       VV4 0x4664B4  `lea edi, [esi-0x1cc7]`, reached only once it is due
       VV5 0x46FF12  the store itself, esi = the record */
#include "heathen_mausoleum.h"

struct v345_layout {
    unsigned int roster;         /* the Roster of the Dead's first entry */
    unsigned int entry_stride;
    unsigned int e_age, e_job, e_value, e_cause, e_epitaph;   /* e_epitaph 0: on the gravestone */
    unsigned int cause;          /* the record's own cause */
};

static const struct v345_layout V345[6] = {
    { 0 }, { 0 }, { 0 },
    /* VV3: entries 0x5973F0 + 0x974, 0x30 each; gravestones 0x5973F0, 0x2C
       each (+4 value, +8 epitaph char[0x20]) for the first 50. */
    { 0x5973F0u + 0x974u, 0x30u, 0x1Cu, 0x20u, 0x24u, 0x2Cu, 0u, 0xE7Cu },
    { 0x5025C8u, 0x5Cu, 0x1Cu, 0x28u, 0x2Cu, 0x34u, 0x38u, 0x1C44u },
    { 0x5481A8u, 0x5Cu, 0x1Cu, 0x28u, 0x2Cu, 0x34u, 0x38u, 0x1C44u },
};

#define V345_ENTRIES 500
#define VV3_GRAVESTONES 0x5973F0u
#define VV3_GRAVESTONE_STRIDE 0x2Cu

/* The grave dialog's profession words (VV3 0x41E6D0, VV4 0x41BBA0, VV5
   0x41C3F0); New Believers adds the Devotee. */
static const char *const V345_JOBS[6] = {
    "Farmer", "Parent", "Doctor", "Scientist", "Builder", "Devotee"
};

static unsigned char *v345_entry(int slot) {
    if (slot < 0 || slot >= V345_ENTRIES) {
        return NULL;
    }
    return (unsigned char *)(uintptr_t)(V345[g_game].roster + (unsigned int)slot * V345[g_game].entry_stride);
}

/* The skill line the dialog shows under "Job", as it builds it:
   "Untrained" with no profession or a best skill under 20; otherwise the
   rank -- "Trainee" under 50, "Adept" under 88, "Master" -- and the
   profession; The Tree of Life calls everyone under 280 age units with a
   skill of 20 or more an "Apprentice", and so do The Secret City and New
   Believers with "Children's Graves Say Apprentice" (cod_apprentice_patched). */
static void v345_title(const unsigned char *entry, char *out) {
    const struct v345_layout *l = &V345[g_game];
    int job = *(const int *)(entry + l->e_job);
    int value = *(const int *)(entry + l->e_value);
    int age = *(const int *)(entry + l->e_age);
    const char *rank;
    if (job < 0 || job > (g_game == 5 ? 5 : 4) || value < 20) {
        lstrcpyA(out, "Untrained");
        return;
    }
    if (age < 0x118 && cod_apprentice_patched()) {
        rank = "Apprentice";
    } else {
        rank = value < 50 ? "Trainee" : value < 88 ? "Adept" : "Master";
    }
    wsprintfA(out, "%s %s", rank, V345_JOBS[job]);
}

/* How much of an entry's name is the villager's: the villager's own name
   field, which the writer copies, and never past the age at +0x1C. */
static unsigned int v345_name_capacity(void) {
    return REC[g_game].name_capacity < V345[g_game].e_age ? REC[g_game].name_capacity
                                                          : V345[g_game].e_age;
}

/* An entry's name and age at death, as cod_backfill.inc keeps a grave. */
static unsigned int v345_fingerprint(const unsigned char *entry) {
    return cod_fingerprint(entry, v345_name_capacity(), *(const int *)(entry + V345[g_game].e_age));
}

/* What the writer's exit reported: the entry it wrote and for whom, and (New
   Believers) the table it wrote it in -- the Roster of the Dead, or the
   Heathens' own at the mud hut. */
static const unsigned char *written_record;
static int written_slot = -1;
static unsigned int written_table;

static void v345_written(int site, const unsigned int *regs) {
    (void)site;
    written_table = 0;
    if (g_game == 3) {
        written_record = (const unsigned char *)(uintptr_t)regs[R_EBP];
        written_slot = (int)regs[R_EDI];
    } else {
        written_record = (const unsigned char *)(uintptr_t)reg_stack(regs, 0x10);
        written_slot = (int)regs[R_EBP];
        if (g_game == 5) {
            written_table = reg_stack(regs, 8);
        }
    }
}

/* The entry the writer reported: in the table it wrote (New Believers), else the Roster of the Dead. */
static const unsigned char *v345_written_entry(void) {
    if (g_game == 5 && written_table != 0u && written_table != V345[5].roster) {
        if (written_slot < 0 || written_slot >= V345_ENTRIES) {
            return NULL;
        }
        return (const unsigned char *)(uintptr_t)(written_table + (unsigned int)written_slot * V345[5].entry_stride);
    }
    return v345_entry(written_slot);
}

/* The grave's words (the skill line): "the mud hut memorial (...)" for a Heathen's grave there. */
static void v345_grave_words(const unsigned char *entry, char *title, int size) {
    char line[64];
    v345_title(entry, line);
    if (g_game == 5 && hm_is_heathen_grave(entry)) {
        wsprintfA(title, "%s (%s)", HM_GRAVE_PREFIX, line);
    } else {
        lstrcpynA(title, line, size);
    }
}

/* NEW BELIEVERS: EVERY DEAD HEATHEN HAS A PLACE AT THE SHRINE (the owner, 2026-12-06: "every villager heathen of
   believer needs to be logged so Revive works!!!!!! all 5 games").  A Heathen whose death leaves no body to bury --
   one "VVFP Heathen Aging.dll" takes with nothing left (VvfpCauseDiedAmongHeathens), or a body the game removes
   unburied (v345_decayed_record) -- is laid in the Shrine to the Ancestors by the game's own roster writer
   (0x464C70, thiscall (record, burier id); ret 8) called on the Heathens' table, exactly as the Heathen Mausoleum
   companion routes a burial (its 0x473FA9 splice): the writer's exit hook (v345_written) reports the entry.  The
   record's own cause is the grave's (`cause`, -1..4; any other is -1, the game's "unknown"); no burier (-1: the
   burier ids are never saved).  Only while the Shrine is installed; a believer is never given a grave the stock game
   would not make.  The entry written, or NULL (not a Heathen, no Shrine, or *full set: the Shrine was full). */
#define VV5_ROSTER_WRITER 0x464C70u
typedef int (__fastcall *v5_roster_writer_fn)(void *roster, void *edx, const void *record, int burier);

static const unsigned char *v345_enshrine(unsigned char *record, int cause, int *full) {
    const unsigned char *entry = NULL;
    HMODULE module;
    hm_table_fn table_of;
    void *table;
    *full = 0;
    if (g_game != 5 || record[REC[5].heathen] == 0 || !hm_installed()) {
        return NULL;
    }
    module = GetModuleHandleA(HE_MAUSOLEUM_DLL);
    table_of = module != NULL ? (hm_table_fn)(void *)GetProcAddress(module, HM_TABLE_EXPORT) : NULL;
    table = table_of != NULL ? (void *)table_of() : NULL;
    if (table == NULL) {
        return NULL;
    }
    *(int *)(record + V345[5].cause) = cause >= -1 && cause <= 4 ? cause : -1;
    written_record = NULL;
    __try {
        (void)((v5_roster_writer_fn)(UINT_PTR)VV5_ROSTER_WRITER)(table, NULL, record, -1);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        written_record = NULL;
    }
    if (written_record == record) {
        entry = v345_written_entry();
    }
    written_record = NULL;
    *full = entry == NULL;
    return entry;
}

/* The Death record's grave and epitaph for the Shrine entry v345_enshrine wrote (`entry`), or for none: `fallback`
   when there is no Shrine, HM_GRAVE_FULL when it was full. */
static void v345_shrine_words(const unsigned char *entry, int full, const char *fallback, char *title, int size,
                              char *epitaph, int epitaph_size) {
    epitaph[0] = '\0';
    if (entry != NULL) {
        v345_grave_words(entry, title, size);
        cod_printable(epitaph, epitaph_size, (const char *)entry + V345[5].e_epitaph, EPITAPH_TEXT);
    } else {
        lstrcpynA(title, full ? HM_GRAVE_FULL : fallback, size);
    }
}

static void v345_buried(int site, const unsigned int *regs) {
    const unsigned char *record = (const unsigned char *)(uintptr_t)regs[g_game == 3 ? R_EDI : R_ESI];
    const unsigned char *entry = NULL;
    char title[96];
    char epitaph[64];
    int index = cod_index_of(record);
    (void)site;
    if (index < 0 || cod_temporary(index, record) || rec_lookalike(record)) {
        written_record = NULL;
        return;
    }
    COD_COUNT(burials);
    roster_departed(index, record);
    if (written_record == record) {
        entry = v345_written_entry();
    }
    written_record = NULL;
    if (entry == NULL) {
        /* New Believers: a Heathen's burial went to the mud hut's table (the faction at death decides). */
        int heathen = g_game == 5 && record[REC[5].heathen] != 0 && hm_installed();
        cod_log_death(record, cie_taken(record, *(const int *)(record + V345[g_game].cause)),
                      !heathen ? "no grave (the Roster of the Dead was full)"
                      : HM_GRAVE_FULL, NULL);
        return;
    }
    v345_grave_words(entry, title, (int)sizeof title);
    if (g_game != 3) {
        cod_printable(epitaph, sizeof epitaph, (const char *)entry + V345[g_game].e_epitaph, EPITAPH_TEXT);
    } else if (written_slot < 50) {
        cod_printable(epitaph, sizeof epitaph,
                      (const char *)(uintptr_t)(VV3_GRAVESTONES + (unsigned int)written_slot * VV3_GRAVESTONE_STRIDE + 8u),
                      EPITAPH_TEXT);
    } else {
        lstrcpyA(epitaph, "(none: only the first 50 graves get a gravestone)");
    }
    /* The cause the entry keeps: the record's own, copied by the writer --
       or, for a body the Custom Island Event's "Dies" left, that event's
       words (cod_cie.inc; the entry keeps the game's own -1). */
    cod_log_death(record, cie_taken(record, *(const int *)(entry + V345[g_game].e_cause)), title, epitaph);
}

static void v345_decayed_record(unsigned char *record) {
    int index = cod_index_of(record);
    int cause, full;
    const unsigned char *entry;
    char title[96];
    char epitaph[64];
    if (index < 0 || cod_temporary(index, record) || rec_lookalike(record) || !rec_present(record)
        || rec_health(record) > 0) {
        return;
    }
    cause = *(const int *)(record + V345[g_game].cause);
    /* New Believers: a Heathen's body nobody buried still goes to the Shrine to the Ancestors (v345_enshrine). */
    entry = v345_enshrine(record, cause, &full);
    roster_departed(index, record);
    v345_shrine_words(entry, full, NO_GRAVE_NEVER_BURIED, title, (int)sizeof title, epitaph, (int)sizeof epitaph);
    cod_log_death(record, cie_taken(record, cause), title, epitaph);
}

/* VV3 0x45F437 `div dword [ecx+0x12f20]`: edx:eax / the divisor >= 0xF0. */
static void vv3_decay(int site, const unsigned int *regs) {
    unsigned int divisor = *(const unsigned int *)(uintptr_t)(regs[R_ECX] + 0x12F20u);
    unsigned long long dividend = ((unsigned long long)regs[R_EDX] << 32) | regs[R_EAX];
    (void)site;
    if (divisor != 0 && dividend / divisor >= 0xF0u) {
        v345_decayed_record((unsigned char *)(uintptr_t)(regs[R_ESI] - 0xF10u));
    }
}

static void vv4_decay(int site, const unsigned int *regs) {
    (void)site;
    v345_decayed_record((unsigned char *)(uintptr_t)(regs[R_ESI] - 0x1CC7u));
}

static void vv5_decay(int site, const unsigned int *regs) {
    (void)site;
    v345_decayed_record((unsigned char *)(uintptr_t)regs[R_ESI]);
}

static void v345_sites(void) {
    switch (g_game) {
    case 3:
        cod_add(0x4551D7u, "5D5B5FB001", v345_written);
        cod_add(0x4622C8u, "5F5E5D" "C7432801000000", v345_buried);
        cod_add(0x45F437u, "F7B1202F0100", vv3_decay);
        break;
    case 4:
        cod_add(0x45D62Eu, "5EB0015D59", v345_written);
        cod_add(0x46A996u, "5E" "C7435401000000", v345_buried);
        cod_add(0x4664B4u, "8DBE39E3FFFF", vv4_decay);
        break;
    case 5:
        cod_add(0x464E51u, "5EB0015D59", v345_written);
        cod_add(0x473FAEu, "5E" "C7435401000000", v345_buried);
        cod_add(0x46FF12u, "889ED41C0000", vv5_decay);
        break;
    default:
        break;
    }
}
