/* VVFP Parentage Export -- Virtual Villagers 1 (A New Home).

   Appends one plain-text record per conception to a log beside the game
   executable, capturing both parents while they are still identifiable.

   WHY CAPTURE AT CONCEPTION RATHER THAN AT BIRTH

   Parentage is not stored anywhere in a villager record. An independent RE
   audit of all four exact builds (data/mask_identity_adapters.json) found the
   inheritance path that writes a child's OWN head and body in each game, but
   no instruction that stores a mother_name, father_name, mother_head,
   father_head, mother_body or father_body into the child. Inheritance computes
   the child's own appearance and discards the parents' values.

   So the parents cannot be recovered from the child afterwards, at any later
   moment, by any amount of reading. They must be recorded at the instant the
   pregnancy begins, which is exactly what the owner's specification asks for
   and the only design that can work.

   WHERE THE DATA COMES FROM

   The hooks sit in VV1's conception routine, sub_43BBC0
   (0x00043BBC0 -> VA 0x0043BBC0), which is the only function in the image that
   increments all three birth counters. Those counter offsets are not guesses:
   they are the ones the shipping statistics companion already reads --

       manager + 0x9E24  Babies Made       inc at 0x43BC1C / 0x43BC5E / 0x43BC9C
       manager + 0x9E44  Twins Birthed     inc at 0x43BCC0
       manager + 0x9E48  Triplets Birthed     at 0x43BCA8 / 0x43BCB0

   Its decompiled form is:

       int __thiscall sub_43BBC0(int *this, int a2, int a3, int a4, int a5)
           v9 = this + 246 * a2;   // 246 * 4 == 0x3D8 == the record stride
           v9[215] = 2 or 3;       // record + 0x35C = litter size

   `246 * 4` reproducing the proven stride exactly is what establishes that
   `this` is the record array and `a2` is the MOTHER's record index.

   The litter size is written LATE, on the twins and triplets branches, which
   is why the hooks sit at the routine's success exits rather than its head --
   see the VV1 row in GAME_LAYOUTS for the full reasoning.

   FIELD OFFSETS

   Per-game offsets live in GAME_LAYOUTS below, each with the instruction that
   proves it. They are deliberately NOT duplicated here: an earlier version of
   this file carried a second copy under the heading "every offset here is
   proven", and when +0x394 was disproven the copy kept asserting it. A reader
   consulting the reference block got the wrong value, and the word "proven"
   made it look checked. One table, or the stale one wins.

   The name buffer start could not be found by the field-displacement audit
   because names are written by bulk string copies (sprintf), which take the
   buffer's ADDRESS and so leave no [reg+disp] access for a scan to see. It is
   0x1C bytes long: nothing at all is referenced between +0x370 and +0x38C, and
   +0x38C is the next field the conception routine itself writes. That also
   explains the warning in vv1_origins_icons.c that +0x374 "was inside the
   villager NAME buffer" -- it is four bytes into this one. */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

/* Internal by default; external under VV_PARENTAGE_TESTABLE so the
   harness can call select_log_file against real files on disk. The
   shipped DLL is built without the macro and keeps static linkage. */
#ifdef VV_PARENTAGE_TESTABLE
#define VV_PARENTAGE_STATIC
#else
#define VV_PARENTAGE_STATIC static
#endif

#include "village_identity.h"
#include "long_name.h"       /* a long name's whole name (v1.35.89) */
#include "village_rename.h"
#include "villager_lookalike.h"  /* statues, ghosts and stand-ins are no villagers */
#include "save_folder.h"
#include "save_layout.h"
#include "log_slot.h"             /* one folder of logs per save slot */
#include "log_words.h"
#include "birth_heading.h"        /* "Birth <n>", or an older log's "Birth" */
#include "special_title.h"
#include "custom_titles.h"
#include "custom_title_shown.h"   /* which record a bound custom title is shown on */
#include "former_heathens_read.h"
#include "mask_line.h"
#include "heathen_word.h"         /* New Believers' "Faction: Heathen" / "Isolan" line */
#include "patcher_files.h"
#include "village_changes_logged.h"  /* what Skills/Health changed told, for the Daily changes */
#include "vv3_villager_table.h"
#include "vv4_villager_table.h"
#include "vv5_villager_table.h"
#include "game_save_slot.h"       /* the slot the game itself saves to */
#define VVFP_SKIN_TONE_LOGS        /* the records' "Skin tone:" lines (vvfp_skin_log_line) */
#include "skin_tone.h"            /* a conception's and a birth's skin tone ("VVFP Skin Tones.dll") */

enum {
    /* The log sits beside the executable, so the path is bounded by the
       executable's own path plus a fixed filename.

       This is deliberately NOT the 32768-wchar_t long-path maximum the
       statistics companion uses. Two such buffers -- one here and one in
       build_log_path -- are live at the same time in this call chain, which
       would put 128 KB on the stack. That companion is called from the save
       handler; this one is called from the conception routine during ordinary
       gameplay, and a frame that large risks STATUS_STACK_OVERFLOW on any
       thread whose stack is smaller than the main one. MAX_PATH plus room for
       the filename costs 1 KB per buffer instead.

       GetModuleFileNameW is checked for truncation against this bound, so an
       executable installed under a genuinely longer path disables the log
       rather than writing to a truncated one. */
    MAX_LOG_PATH = 512,

    /* A fixed local bound for a name, checked against each game's own
       name_capacity before use, so adding a game with a longer name field
       fails the guard rather than overrunning these buffers. */
    MAX_NAME_BYTES = 256,     /* a name read whole from the Long Names file (long_name.h) fits */

    /* How a game records the other parent.

       This is not a detail: a game that stores a father ID finds his record
       by scanning the array for it, while VV4 and VV5 store the father's NAME
       directly in the mother's record and keep no id anywhere. Reading one as
       the other interprets a name buffer as an integer, resolves nothing, and
       logs "(unknown)" for every single birth -- a feature that appears to work
       and records nothing useful. */
    FATHER_BY_ID = 0,
    FATHER_BY_NAME = 1,
    /* The game records nothing about the other parent that can be read back
       from the mother. No shipped row uses this any more; VV1, the case it was
       written for, now captures him instead (FATHER_BY_CAPTURE). */
    FATHER_NOT_RECORDED = 2,
    /* The game records nothing that identifies the father in the mother's
       record, but the CALLER hands us his record. VV1 only.

       This is a different situation from FATHER_NOT_RECORDED and collapsing
       the two would be wrong in both directions. There is no father field in
       the mother's record to copy a name from or resolve an id through (+0x394
       holds a copy of his +0x36C, which is not unique -- see the VV1 row). But
       each of the six callers of VV1's conception routine holds his record
       while it conceives, so the success-tail trampolines find him in the
       caller's frame -- by the return address into that caller -- and every
       father field comes from his own record, his name included.

       Nothing is passed through the routine's own arguments: all four are
       read, and the second is the value stored into the mother's +0x394,
       which the game acts on at delivery. An earlier design overwrote that
       argument with his pointer and so changed the game.

       A record is not guaranteed. A caller the trampolines do not recognise
       passes NULL, and the log says the father is unavailable for that birth
       rather than inventing him. */
    FATHER_BY_CAPTURE = 3,

    GAME_VV1 = 1,
    GAME_VV2 = 2,
    GAME_VV3 = 3,
    GAME_VV4 = 4,
    GAME_VV5 = 5,

    /* The owner asked for a roll "past ~256 villagers". One record per
       conception, and VV1's record array itself holds 256 slots, so 256
       records per file keeps a log to roughly one village's worth of births. */
    RECORDS_PER_FILE = 256

};

/* Per-game record geometry.

   Every field is an offset into a villager record, and every one has to be
   established by instruction-level evidence in that game's own executable
   before it is filled in here. A wrong offset does not crash -- it silently
   logs the wrong number, and because parentage cannot be recovered from the
   child afterwards, a wrong record is permanent.

   So the four games whose evidence is not yet in are declared with `supported`
   zero and left at zero. WriteParentageRecord refuses them outright rather
   than reading a plausible-looking guess. */
/* The preference list each game indexes for likes and dislikes.

   The same three lists the population exporter prints from, matching the
   string each executable keeps under eSayLikesList / eSayDislikesList: 47
   entries in VV1, 62 in VV2, 79 in the three later games.  ZERO-BASED: index 0
   is "ants", with no adjustment.  A game must use its own list -- a VV5 index
   read through VV1's 47 entries would silently print the wrong word. */
static const char PREFERENCES_47[] =
    "ants,crowds,resting,laundry,medicine,turnips,butterflies,flowers,bees,"
    "the dark,caves,herbs,berries,snakes,wind,rocks,rough wood,the ocean,"
    "playing,exploring,blue,green,red,yellow,drums,bushes,bananas,coconuts,"
    "sand,sunlight,drift wood,crab meat,whale meat,fish,fruit,papaya,flies,"
    "swimming,running,dancing,monkeys,birds,work,lifting,surprises,jokes,"
    "sleeping";

static const char PREFERENCES_62[] =
    "ants,crowds,resting,laundry,medicine,turnips,butterflies,"
    "flowers,bees,the dark,caves,herbs,berries,snakes,wind,rocks,"
    "heights,the ocean,playing,exploring,blue,green,red,yellow,drums,"
    "bushes,bananas,coconuts,sand,sunlight,wood,crab meat,whale meat,"
    "fish,fruit,papaya,flies,swimming,running,learning,dancing,"
    "monkeys,parrots,work,lifting,surprises,jokes,sleeping,jumping,"
    "cooking,fire,eating,dragonflies,owls,dreaming,children,talking,"
    "holidays,vegetables,quiet,clouds,dirt";

/* The Secret City's own: The Tree of Life's and New Believers' list but
   "alchemy" and "potions" at 62 and 63 (its exe's list). */
static const char PREFERENCES_79_VV3[] =
    "ants,crowds,resting,laundry,medicine,turnips,butterflies,flowers,bees,"
    "the dark,caves,herbs,berries,snakes,wind,rocks,heights,the ocean,"
    "playing,exploring,blue,green,red,yellow,drums,bushes,bananas,coconuts,"
    "sand,sunlight,wood,crab meat,whale meat,fish,fruit,papaya,flies,"
    "swimming,running,learning,dancing,monkeys,parrots,work,lifting,"
    "surprises,jokes,sleeping,jumping,cooking,fire,eating,dragonflies,owls,"
    "dreaming,children,talking,holidays,vegetables,quiet,clouds,dirt,"
    "alchemy,potions,magic,plants,rain,fog,sitting,sharks,honey,stories,"
    "coral,thunder,lightning,pearls,stars,mango,nature";

static const char PREFERENCES_79[] =
    "ants,crowds,resting,laundry,medicine,turnips,butterflies,flowers,bees,"
    "the dark,caves,herbs,berries,snakes,wind,rocks,heights,the ocean,playing,"
    "exploring,blue,green,red,yellow,drums,bushes,bananas,coconuts,sand,"
    "sunlight,wood,crab meat,whale meat,fish,fruit,papaya,flies,swimming,"
    "running,learning,dancing,monkeys,parrots,work,lifting,surprises,jokes,"
    "sleeping,jumping,cooking,fire,eating,dragonflies,owls,dreaming,children,"
    "talking,holidays,vegetables,quiet,clouds,dirt,frogs,soap,magic,plants,"
    "rain,fog,sitting,sharks,honey,stories,coral,thunder,lightning,pearls,"
    "stars,mango,nature";

/* Copy the index-th comma-separated entry of `list` into `out`.  Returns 0
   when the index is outside the list, so an empty slot and a corrupt one are
   both reported as absent rather than as a wrong word. */
static int preference_name(
    const char *list,
    int index,
    char *out,
    size_t out_size
) {
    const char *start = list;
    int current = 0;
    size_t length;
    if (list == NULL || index < 0) {
        return 0;
    }
    while (current < index) {
        const char *comma = strchr(start, ',');
        if (comma == NULL) {
            return 0;   /* index past the end of the list */
        }
        start = comma + 1;
        ++current;
    }
    {
        const char *comma = strchr(start, ',');
        length = comma == NULL ? strlen(start) : (size_t)(comma - start);
    }
    if (length == 0 || length + 1 > out_size) {
        return 0;
    }
    memcpy(out, start, length);
    out[length] = '\0';
    return 1;
}

/* Room for one villager's likes (or dislikes) as the logs print them: every
   filled slot, ", " between -- up to The Lost Children's 62 words. */
#define PREFERENCE_TEXT_MAX 1024

/* Every filled entry of a preference array, in slot order, ", " between
   them, or 0 when every slot is empty.  Empty is -1 OR an index past the end
   of the list; both appear in real villages, and an empty slot is skipped
   wherever it sits.  The game's own Details panel lists every filled slot
   (all five exes: VV1 0x43BA20, VV2 0x44B7E0, VV3 0x455350, VV4 0x45D770,
   VV5 0x464FB0 build the line, skipping -1, a "," after each word), so the
   logs print the same list (v1.35.68; older builds printed only the first,
   and every reader takes both).  A list that would not fit `out` stops at
   the last whole word. */
static int preference_list_text(
    const unsigned char *record,
    unsigned int base,
    unsigned int slots,
    const char *list,
    char *out,
    size_t out_size
) {
    unsigned int slot;
    size_t used = 0;
    if (out_size == 0) {
        return 0;
    }
    out[0] = '\0';
    if (base == 0u || list == NULL) {
        return 0;
    }
    for (slot = 0; slot < slots; ++slot) {
        char word[64];
        size_t length;
        int value = *(const int *)(record + base + slot * 4u);
        if (value < 0 || !preference_name(list, value, word, sizeof word)) {
            continue;
        }
        length = strlen(word);
        if (used + (used ? 2u : 0u) + length + 1u > out_size) {
            break;
        }
        if (used) {
            out[used++] = ',';
            out[used++] = ' ';
        }
        memcpy(out + used, word, length + 1u);
        used += length;
    }
    return used != 0;
}

struct game_layout {
    int supported;
    unsigned int stride;
    int slots;
    /* Where the first record sits relative to the pointer the caller passes.

       This is a CONTAINER HEADER, not a per-record bias: VV4 and VV5 keep the
       villager array inside an object whose first 0x44 bytes are something
       else, so records do NOT carry a 0x44-byte prefix each. Naming it
       record_base rather than record_prefix is deliberate for that reason.

       The caller passes the unbiased container and this subtracts the header,
       rather than the caller passing `container + 0x44` and this being zero.
       Both work, but only one fails safely: with the header recorded here, a
       caller that mistakenly pre-applies it is rejected at slot 0 -- loudly, on
       the very first birth -- while a caller that forgets to pre-apply it in
       the other design is accepted at every slot and silently misindexed. */
    unsigned int record_base;
    unsigned int active;      /* u8, == 1 when the slot is a live villager */
    unsigned int age;         /* i32 */
    unsigned int head;        /* i32 */
    unsigned int body;        /* i32 */
    /* The field a game uses to find one villager from another, when it has
       one at all. Only read when father_kind is FATHER_BY_ID.

       Deliberately not called an "identity": VV1's nearest candidate, +0x36C,
       is NOT unique. It is rand()%50+1 at 0x43C669 with a second writer using
       %99, and it is COPIED from parent to child at 0x43C9E5 alongside gender,
       head and body -- a field that is inherited cannot identify anyone, and
       with around ninety villagers and fifty values, living villagers share it
       routinely. Every reader compares it paired with +0x368, which is
       look-alike avoidance rather than lookup. No game currently sets
       FATHER_BY_ID, so this field is unused; it exists for a game that turns
       out to keep a real one. */
    unsigned int id;
    unsigned int name;        /* char[name_capacity] */
    unsigned int name_capacity;
    int father_kind;          /* FATHER_BY_ID or FATHER_BY_NAME */
    unsigned int father;      /* an i32 id, or a char[father_key_capacity] */
    /* How many bytes of the father's stored NAME the game actually writes.
       Zero means "same as name_capacity".

       This is NOT the same number as name_capacity, and conflating them breaks
       the by-name scan on exactly the villagers it is hardest to notice. A
       villager's own name field is 25 bytes in VV3/VV4/VV5, proven by the
       burial writers' `push 0x19`. But conception copies the father's name
       onto the mother with `push 0x18` -- 24 bytes:

           VV3  0x455B4D  push 0x18 ; ... lea eax,[esi+0xE48]  ; call 0x46F780
           VV5  0x465E9E  push 0x18 ; ... lea eax,[esi+0x1C10] ; call 0x47D7C0

       So byte 25 of the stored key is never supplied by that write. Comparing
       a 25-byte read of a candidate's own name against it would mismatch for
       any father whose name is 24 characters long -- rejecting the correct
       father, or matching stale bytes.

       Reading the key at its own width is also exactly right rather than a
       compromise: the stored key is a prefix of the real name, so comparing
       that many bytes is the strongest test the data supports. It does mean
       two villagers differing only in byte 25 cannot be told apart from the
       key alone -- which the ambiguity guard already handles by resolving to
       NULL rather than guessing. */
    unsigned int father_key_capacity;
    unsigned int litter;      /* i32, babies in this pregnancy */
    /* Some games copy the father's own traits INTO the mother's record at
       conception, by value. Where they do, those copies are the better source:
       they are taken from the father himself at the moment of conception and
       survive his death, while a name scan can fail afterwards and can be
       defeated by two living villagers sharing a name.

       VV2 does this. Its conception routine sub_44B980 takes the father's
       fields as stack arguments and stores them on the mother: the caller at
       0x421FE7 pushes [father+0x54C] then [father+0x548] then a pointer to
       [father+0x564], and the callee writes [esp+0x24] to mother+0x5DC at
       0x44BA24 and [esp+0x20] to mother+0x5E0 at 0x44BA43 while sprintf'ing
       the name into mother+0x5C0. Since +0x548 is head and +0x54C is body on
       a VV2 villager, mother+0x5E0 is the father's head and mother+0x5DC is
       his body. The two other real-conception callers, at 0x464A38 and
       0x464C4D, push the same three fields in the same order; their internal
       branches select a later argument, not these.

       Zero means "this game copies nothing". That was once recorded as every
       game but VV2, and it was wrong: VV3, VV4 and VV5 copy both values too,
       in the same instruction pattern VV2 uses.

           VV3  caller 0x458319 [esi+0DF4h] BODY / 0x458320 [esi+0DF0h] HEAD
                store  0x455B4F -> +0xE64 BODY, 0x455B67 -> +0xE68 HEAD
           VV4  caller 0x460A09 / 0x460A10
                store  0x45E850 -> +0x1C2C BODY, 0x45E868 -> +0x1C30 HEAD
           VV5  caller 0x467D99 / 0x467DA0
                store  0x465EA0 -> +0x1C2C BODY, 0x465EB8 -> +0x1C30 HEAD

       The stored pair is INVERTED relative to address order in all four games
       -- body sits four bytes BEFORE head, exactly as VV2's +0x5DC/+0x5E0 do.
       The order is established from the push sequence rather than from the
       addresses: each caller pushes body then head, and x86 pushes descend, so
       head is the lower argument slot. Pairing these offsets by eye would swap
       every father's appearance in the log.

       Leaving them zero was not a harmless omission. It forced every one of
       those three games down the name-scan path, which resolves a name against
       LIVING villagers only. Measured across 52 of the owner's VV5 saves: of
       394 father-name groups, 362 carry exactly one stored head/body pair, and
       in 8 a living villager sharing a dead father's name has different values
       -- so the scan printed another villager's appearance under the father's
       name, silently. The scan's own ambiguity guard cannot see that case,
       because only one live match exists to find.

       These are write-only fields: +0x1C2C and +0x1C30 have no reader anywhere
       in VV5's image, which is what a value kept solely to be serialised looks
       like.

       His AGE is not among the copied fields in any game -- VV2's neighbouring
       mother+0x5E4 is a hardcoded 1 written at 0x44BA10, a pregnancy flag
       rather than a trait, and reading it as an age would print 1 for every
       father who ever lived. VV3/VV4/VV5 have no age copy either, so "Age at
       conception" still depends on finding his record and can still be
       unavailable when head and body are not. */
    unsigned int father_head_copy;  /* i32 on the MOTHER, 0 when absent */
    unsigned int father_body_copy;  /* i32 on the MOTHER, 0 when absent */
    /* The "no such villager" id sentinel.
       VV1 uses 0xC7: it is written to the father field at 0x42427B and tested
       there at 0x42EF39. An unset father therefore resolves to no record and
       the log says so, rather than printing 199 as if it were a real id. The
       raw id is never written to the log at all -- it exists only to find the
       father's record -- so this guards a lookup, not a printed value. */
    int no_villager;
    /* Both parents' likes and dislikes, printed on the conception record so
       two parents who share a name can be told apart -- the owner's identity
       fields.  Each is an ARRAY of i32 indices into the game's preference
       list ("in general likes and dislikes are arrays for all 5 games"); the
       game's Details panel lists every filled entry, and so does the log.

       These are the population exporter's measured offsets and lists
       (native/population_export/population_export.c), restated here because
       this companion prints the same word for the same villager; a test reads
       both tables and fails if they ever disagree.  Zero means not established
       for a game, and then no line is printed. */
    unsigned int likes;
    unsigned int dislikes;
    unsigned int preference_slots;
    const char *preference_list;
    /* The child's skills on a birth record.  Restated from the population
       exporter for the same reason the preference offsets above are, and
       covered by the same cross-table test: the two companions must print the
       same numbers for the same villager or the logs contradict each other.

       `skills_are_float` is not decoration -- VV4 and VV5 store these as
       floats where VV1 to VV3 store i32, and reading one as the other yields
       a plausible-looking number rather than an obvious failure. */
    unsigned int skills;
    unsigned int skill_count;
    int skills_are_float;
    const char *const *skill_names;
    const wchar_t *log_name;  /* "<name> <n>.txt" beside the executable */
    /* THE CHILD'S OWN PARENTS, on the child's own record.

       APPENDED HERE ON PURPOSE. The rows below use positional
       initializers, so a member inserted higher up would shift every
       value in all five rows and each game would silently read its
       neighbour's offsets.

       VV1 stores none of this -- it passes its parents in as
       arguments -- so its seven values are 0. VV2-VV5 keep both
       parents' name, head and body on every villager for life, which
       is what lets their Birth records carry the same fields VV1's do
       without any extra mechanism.

       Verified against the running games, not taken on trust from the
       population exporter: 370 living villagers read live, no
       malformed name in any game, and no name resolving as both a
       father and a mother across 96 distinct parents. The nine
       parents with two recorded appearances each have one matching
       that villager's current live looks, which is a birth-time
       snapshot from before an Origins upgrade rather than a bad
       offset. */
    unsigned int parent_father_name;
    unsigned int parent_mother_name;
    unsigned int parent_name_capacity;
    unsigned int parent_father_head;
    unsigned int parent_father_body;
    unsigned int parent_mother_head;
    unsigned int parent_mother_body;
    /* A villager's sex, for the logs' "Sex:" lines (the owner, 2026-10-06:
       "add the sex to all villagers in the logs").  Appended for the same
       reason as the parents above.  The value the game stores for a male and
       for a female: A New Home and The Lost Children 1 / 2, the later games
       0 / 1 -- the population exporter's and the Custom Island Event's
       measured tables. */
    unsigned int sex;
    int sex_male;
    int sex_female;
};

/* MAX_SKILLS and the five skill tables, restated from the population
   exporter.  The comments are its measurements, kept verbatim: they are
   the owner's own evidence for each game's storage order, and a table
   copied without them invites a future reader to "correct" an order that
   was established the hard way.  A cross-table test fails if these ever
   disagree with the population exporter's. */
enum { MAX_SKILLS = 8 };

/* "Male", "Female", or "(unknown)" for a value the game never stores. */
static const char *sex_text(const struct game_layout *g, const unsigned char *record) {
    int value;
    if (record == NULL || g == NULL) {
        return "(unknown)";
    }
    value = *(const int *)(record + g->sex);
    return value == g->sex_male ? "Male" : value == g->sex_female ? "Female" : "(unknown)";
}

/* VV1 -- A New Home.  Storage order, measured:
     Yepa, a child with one non-zero skill, holds it at index 4 and her
     screen shows Research; Rongo's five distinct values (29, 39, 50, 59,
     78) rank shortest to longest Breeding, Building, Farming, Healing,
     Research. */
static const char *const SKILL_NAMES_VV1[MAX_SKILLS] = {
    "Breeding", "Building", "Farming", "Healing", "Research", "(skill 6)",
    "(skill 7)", "(skill 8)"
};

/* VV2 -- The Lost Children.  Storage order, measured:
     Jade [61, 0, 0, 100, 0] names Parenting and Healing; Buru
     [0, 91, 0, 0, 0] names Building; Dodo [0, 0, 93, 0, 100] names Farming
     and Research; Tatau [0, 0, 0, 46, 0] names Healing. */
static const char *const SKILL_NAMES_VV2[MAX_SKILLS] = {
    "Parenting", "Building", "Farming", "Healing", "Research", "(skill 6)",
    "(skill 7)", "(skill 8)"
};

/* VV3 -- The Secret City.  Storage order, measured:
     Vinapu names Farming, Yasawa names Building and Parenting, Dino
     names Healing, Totolo names Research. */
static const char *const SKILL_NAMES_VV3[MAX_SKILLS] = {
    "Farming", "Parenting", "Healing", "Research", "Building", "(skill 6)",
    "(skill 7)", "(skill 8)"
};

/* VV4 -- The Tree of Life.  Storage order, measured:
     Tapa names Farming, Pai names Healing and Parenting, Dodi names
     Research, Piko names Building.  Stored as floats. */
static const char *const SKILL_NAMES_VV4[MAX_SKILLS] = {
    "Farming", "Parenting", "Healing", "Research", "Building", "(skill 6)",
    "(skill 7)", "(skill 8)"
};

/* VV5 -- New Believers.  Storage order, measured:
     Six skills, Devotion last.  Pari names Farming, Apatoa names
     Healing, Turuki names Research, Moti names Devotion; all four
     corroborate Parenting at index 1 and Building at index 4. */
static const char *const SKILL_NAMES_VV5[MAX_SKILLS] = {
    "Farming", "Parenting", "Healing", "Research", "Building", "Devotion",
    "(skill 7)", "(skill 8)"
};

static const struct game_layout GAME_LAYOUTS[6] = {
    /* index 0 is unused so a game id indexes directly. */
    { 0 },

    /* VV1 -- A New Home. Every offset below is proven:
         +0x28   active      vv1_origins_icons.c VV_OCCUPIED_OFFSET
         +0x348  age         vv1_origins_icons.c VV_AGE_OFFSET
         +0x360  head        vv1_origins_icons.c VV_HEAD_OFFSET
         +0x364  body        vv1_origins_icons.c VV_CLOTHING_OFFSET
         +0x36C  appearance variant -- NOT an id, and not read by this file.
                 rand()%50+1 at 0x43C669, a second writer using %99, and
                 copied parent->child at 0x43C9E5 beside gender, head and
                 body. Every reader compares it paired with +0x368, which is
                 look-alike avoidance rather than lookup. The conception
                 routine copies the father's value into the mother's +0x394,
                 and 0xC7 is a sentinel written there at 0x42427B and tested
                 at delivery (0x42EF39) -- none of which makes it an id.
         +0x370  name        sprintf destination at 0x43C696..0x43C6A1, read
                             back as a string at 0x418753..0x418760; bounded at
                             0x1C because nothing is referenced between +0x370
                             and +0x38C, and +0x38C is the next field the
                             conception routine itself writes
         +0x394  a COPY of the father's +0x36C -- not an identity, see below

       VV1 RECORDS NOTHING THAT IDENTIFIES THE FATHER IN THE MOTHER'S RECORD,
       which is why father_kind is FATHER_BY_CAPTURE here and only here: his
       fields come from a record pointer the trampolines find in the frame of
       the routine's CALLER, not from any field of hers.

       An earlier version of this file read +0x394 as a father id, on the
       strength of `mov [esi+0x394], edx` at 0x43BC04. A later one called it a
       skill value. Both were wrong. The routine is __thiscall, ends in
       `ret 0x10`, and with E its entry esp its four arguments are at
       E+0x04..E+0x10. Tracking its own pushes (push edi at 0x43BBC0, push esi
       at 0x43BBF0):

           0x43BBD0  mov eax,[esp+0x10]   esp=E-4 -> E+0x0C  arg3, a skill selector
           0x43BBE2  mov ecx,[esp+0x14]   esp=E-4 -> E+0x10  arg4
           0x43BBE6  mov edx,[esp+0x08]   esp=E-4 -> E+0x04  arg1, the mother's index
           0x43BC00  mov edx,[esp+0x10]   esp=E-8 -> E+0x08  arg2
           0x43BC04  mov [esi+0x394],edx

       0x43BBD0 and 0x43BC00 share a displacement but not an argument. arg2 is
       what every caller loads off the father's record, +0x36C, so +0x394 is a
       copy of that value -- and +0x36C does not identify him: it is
       rand()%50+1 at 0x43C669 (and rand()%99+1 at 0x41C247), it is COPIED from
       parent to child at 0x43C9E5 alongside gender, head and body, and every
       reader compares it paired with +0x368. That is look-alike avoidance --
       with ~90 villagers and 50 possible values, living villagers share it
       routinely.

       The game DOES act on +0x394: delivery compares it with 0xC7 at 0x42EF39.
       So the patcher must never change it, and it does not: all four
       arguments reach the routine exactly as the caller pushed them. (An
       earlier design overwrote arg2 with his record pointer, believing it
       unread, and so wrote a pointer into this field.)

       His record IS in the caller's frame at every one of the six call sites,
       and that is where he now comes from. sub_43BBC0 is called from exactly
       six places and referenced indirectly from none:

           0x43DD33  0x43DD54  0x43DD7B  0x43DD94  0x447031  0x447238

       Each loads one field off his record and passes only that on, e.g.

           0x43DD20  mov edx,[esp+0x1C]      ; his record
           0x43DD24  mov eax,[edx+0x36C]     ; the only field the game wants
           0x43DD2F  push eax                ; arg2

       The trampolines identify the caller by the return address at E and read
       him from that caller's frame: [E+0x2C] for 0x43DD33/0x43DD54, EBP for
       0x43DD7B/0x43DD94, and for the two pairing scans 0x447031/0x447238
       whichever of the scan's two villagers its own `cmp [A+0x350],2` branch
       did not make the mother (A at [E+0x24], or the scan cursor at [E+0x2C]
       less 0x348). scripts/build_vv1_parentage_feature.py has the derivation.
         +0x35C  litter      2 at 0x43BC4E, 3 at 0x43BC8C; cleared per
                             pregnancy by 0x42F0C7, 0x43C722 and 0x43CABE

       Read the name as 28 bytes and force a terminator; the copier at
       0x44B23D is MSVC sprintf with count 0x7FFFFFFF, so it is unbounded and
       guarantees nothing. Anything that WRITES a VV1 name must use 0x18, the
       bound the game's own villager-to-villager copy uses. */
    {
        1, 0x3D8, 256, 0,
        0x28, 0x348, 0x360, 0x364, 0x36C,
        0x370, 0x1C,
        FATHER_BY_CAPTURE, 0, 0, 0x35C,
        0, 0,
        0xC7,
        0x398, 0x3A8, 4, PREFERENCES_47,
        0x3BC, 5, 0, SKILL_NAMES_VV1,
        L"Virtual Villagers 1 Births and Conceptions Log",
        /* the child's own parents -- VV1 stores no parents on the record; the caller supplies them */
        0, 0, 0, 0, 0, 0, 0,
        /* sex: its field, the male and female values */
        0x350, 1, 2,
    },

    /* VV2 -- The Lost Children. Conception is sub_44B980; the mother arrives as
       an INDEX in the first stack argument and is reached by
       `imul eax, 0E48Ch` at 0x44B994 feeding `lea esi,[eax+edi]` at 0x44B99B,
       which is what proves the stride and that ecx holds the array rather than
       a villager.

         +0x30    active
         +0x530   age     gates in sub_44F610 (>= 0x168, < 0x3E8)
         +0x548   head    lower of the appearance pair
         +0x54C   body    higher of the pair
         +0x564   name    sprintf destination in sub_44C600 and its siblings
         +0x5C0   father  sprintf'd from the partner's own +0x564 at 0x44BA49
         +0x544   litter  2 at 0x44BA82, 3 at 0x44BAB6

       VV2 keeps NO father id -- the father's NAME is copied into the mother's
       record, so he is found by name like VV3, VV4 and VV5.

       But the name is NOT the only trace of him. Conception also copies his
       head and body onto the mother by value: sub_44B980 takes them as stack
       arguments and stores them at mother+0x5E0 and mother+0x5DC, which is why
       father_head_copy and father_body_copy are set here and nowhere else.
       Those copies outlive him, so VV2 reports his head and body even when the
       name scan cannot find a record. His AGE is not copied and is not
       recoverable from the mother, so it alone can still read "record not
       found".

       Note the litter field is never written for a single birth: 0 means one
       baby, and the delivery routine clears it at 0x43BF85, so a singleton
       after twins correctly reads 0 rather than a stale 2. That is what makes
       the `< 1 -> 1` fallback safe rather than a guess.

       father_key_capacity is 0 -- "same as the villager's own name" -- and
       that is a checked answer rather than an omission. VV3/VV4/VV5 write the
       key with an explicit `push 0x18` into a 0x19 field, so their key is
       narrower than a name. VV2 has no such count to differ from: the copy at
       0x44BA49 passes only a destination and a source, and its callee
       0x4682BD is a vsprintf-family formatter that sets its own limit to
       0x7FFFFFFF -- unbounded. So VV2's key is bounded by the field, not by a
       count, and reading it at the same 0x18 the name uses is right. */
    {
        1, 0xE48C, 256, 0,
        0x30, 0x530, 0x548, 0x54C, 0,
        0x564, 0x18,
        FATHER_BY_NAME, 0x5C0, 0, 0x544,
        0x5E0, 0x5DC,
        0,
        0x5F0, 0x6E8, 62, PREFERENCES_62,
        0x7E4, 5, 0, SKILL_NAMES_VV2,
        L"Virtual Villagers 2 Births and Conceptions Log",
        /* the child's own parents, live-verified */
        0x57D, 0x596, 0x18, 0x5B0, 0x5B4, 0x5B8, 0x5BC,
        /* sex: its field, the male and female values */
        0x538, 1, 2,
    },

    /* VV3 -- The Secret City. Conception is sub_455AB0, and unlike VV1 and VV2
       the mother arrives as a RECORD POINTER directly in ecx -- `mov esi, ecx`
       at 0x455AB1, with no stride multiply anywhere in the routine. That is why
       a stride scan finds nothing in VV3 and why a hook ported from VV1 or VV2
       would read the wrong object.

         +0xF10   active
         +0xDC4   age     cmp [esi+0DC4h], 118h at nine sites
         +0xDF0   head    lower of the appearance pair
         +0xDF4   body    higher of the pair
         +0xDD4   name    strncpy bound 0x18 at 0x455B6D
         +0xE48   father  strncpy destination at 0x455B6D
         +0xE90   litter  1 at 0x455B7C, 3 at 0x455BBF, 2 at 0x455BDD

       VV3 WRITES the singleton default of 1 at 0x455B7C, where VV1 and VV2
       write nothing for a single birth. The `< 1 -> 1` fallback is therefore
       redundant here rather than load-bearing -- harmless, but the difference
       is why "which exit does a single birth take" has to be asked per game
       instead of assumed from one.

       record_base is 0x14 because the accessor sub_45C840 computes

           imul eax, [esp+4], 0x1F8C     the slot index times the stride
           lea  eax, [eax + ecx + 0x14]  plus the container header

       so record zero sits 0x14 bytes into the container the trampoline passes.
       Declaring it 0 while passing the unbiased container makes the span from
       that pointer to the mother 0x14 larger than a multiple of the stride, and
       the divisibility guard rejects EVERY conception -- a feature that loads,
       hooks, runs, and logs nothing. This was 0 for exactly that reason until
       an automated review caught it.

       The slot count is 150, not 256. data/builds.json declares VV3 with
       villager_slots 150 and absolute_maximum 150, and VV3 is the only game
       where the two disagreed with this table -- VV1 and VV2 really are
       256-slot games, VV4 and VV5 already said 150.

       That mattered because find_record_by_name cannot stop early: it has to
       walk the whole range to detect two active villagers sharing a name,
       which is the ambiguity guard that keeps it from attributing the wrong
       father. So the `active` byte was dereferenced for all 256 slots on every
       conception, and slots 150..255 are past the pool -- 106 slots, 856,056
       bytes at this stride. Whether that faults depends on what happens to sit
       after the pool at runtime, which is the shape of defect that survives
       every test here and crashes on a player's machine.

       The name field is 25 bytes (0x19), not 0x18. The burial writer at
       0x455032 does `push 0x19` before copying it, and
       data/mask_identity_adapters.json records length 25 for +0xDD4; main
       already ships VV3_NAME_LEN 0x19 for the same field. At 0x18 the scan
       compares truncated names, so two villagers differing only in the 25th
       character compare equal -- which does not merely truncate the log, it
       makes the ambiguity guard refuse a father who was actually
       distinguishable. Note this is the READ bound only: the adapter warns
       never to WRITE more than 0x18, and nothing here writes a name. */
    {
        1, 0x1F8C, 150, 0x14,
        0xF10, 0xDC4, 0xDF0, 0xDF4, 0,
        0xDD4, 0x19,
        FATHER_BY_NAME, 0xE48, 0x18, 0xE90,
        0xE68, 0xE64,
        0,
        0xFB4, 0xFC0, 3, PREFERENCES_79_VV3,
        0xEAC, 5, 0, SKILL_NAMES_VV3,
        L"Virtual Villagers 3 Births and Conceptions Log",
        /* the child's own parents, live-verified */
        0xDF8, 0xE11, 0x19, 0xE2C, 0xE30, 0xE34, 0xE38,
        /* sex: its field, the male and female values */
        0xDC8, 0, 1,
    },

    /* VV4 -- The Tree of Life. Verified against the stock binary:
         +0x1B8C  age     cmp ecx, 118h at 0x45EC31 and 0x45EC37
         +0x1B90  sex     cmp [ecx+1B90h], 1 at 0x460990
         +0x1B9C  name    lea edx,[esi+1B9Ch] at 0x460A1E; 14 lea sites and no
                          scalar load, which is what a buffer looks like
         +0x1BB8  head    mov ecx,[esi+1BB8h] at 0x460A10
         +0x1BBC  body    mov edx,[esi+1BBCh] at 0x460A09
         +0x1C50  litter  1 at 0x45E87D, 3 at 0x45E8C0, 2 at 0x45E8D3
         +0x1C10  father  strncpy(esi+1C10h, Source, 0x18) at 0x45E86E

       On head vs body: both offsets have load instructions behind them, and the
       assignment is not inferred -- the owner states head comes first and body
       second in all five games, so the lower offset of the appearance pair is
       head. Static analysis could only ever have narrowed this to "the pair is
       {head, body}", since +0x1BB8 is inherited as (a10+a12)/2 and +0x1BBC is
       rand(29), both clamped 0..29, and neither carries a label. Which is worth
       remembering: when a question is about how the game BEHAVES rather than
       how it is encoded, asking is cheaper and more reliable than deriving.

       There is NO father id field, only the father's name, which is why the
       hook belongs at the role-resolver call site 0x460A2E where both parents
       are live record pointers (ecx/ebp the mother, esi the father) rather than
       at the routine head where the father is only decomposed scalars.

       The `no_villager` sentinel is 0: VV4 stores no father id at all, so the
       id-resolution path is unused here and the field is inert.

       record_base is 0x44 because the accessor sub_466040 computes
       `lea eax, [eax + ecx + 0x44]` after multiplying the index by the stride
       -- the villager array lives inside a container whose first 0x44 bytes are
       something else. The caller passes that container unbiased; the container
       itself is the global 0x50E568, loaded as an immediate by all 55 callers
       of the accessor.

       The name field is 25 bytes (0x19), the same as VV3's. Its burial writer
       proves it with a count operand:

           0x45D4B2  push 0x19
           0x45D4B4  lea  eax, [edi+0x1B9C]
           0x45D4BC  call 0x4724E0            (strncpy)
           0x45D4C1  mov  byte [esi+0x19], 0  (the terminator, at index 25)

       This read 0x18 until it was noticed that safe_write_limit 24 in the
       adapter record is the WRITE bound and says nothing about the read
       length -- the two are orthogonal, and reading 24 truncates the
       comparison find_record_by_name depends on. Two villagers differing only
       in the 25th character then compare equal, so the ambiguity guard refuses
       a father who was actually distinguishable. Nothing here writes a name,
       so the 24-byte write limit is not in play. */
    {
        1, 0x2E3C, 150, 0x44,
        0x1CC4, 0x1B8C, 0x1BB8, 0x1BBC, 0x1B98,
        0x1B9C, 0x19,
        FATHER_BY_NAME, 0x1C10, 0x18, 0x1C50,
        0x1C30, 0x1C2C,
        0,
        0x1E60, 0x1E6C, 3, PREFERENCES_79,
        0x1C5C, 5, 1, SKILL_NAMES_VV4,
        L"Virtual Villagers 4 Births and Conceptions Log",
        /* the child's own parents, live-verified */
        0x1BC0, 0x1BD9, 0x19, 0x1BF4, 0x1BF8, 0x1BFC, 0x1C00,
        /* sex: its field, the male and female values */
        0x1B90, 0, 1,
    },

    /* VV5 -- New Believers. Structurally identical to VV4 at every offset used
       here; the resolver headers are byte-identical. Verified separately:
         +0x1C50  litter  1 at 0x465ECD, 3 at 0x465F10, 2 at 0x465F23
         +0x1C10  father  strncpy at 0x465EBE
       Its resolver call site is 0x467DBE. Same head/body caveat as VV4.

       The container header is 0x48, NOT VV4's 0x44 -- accessor sub_46F950 does
       `lea eax, [eax + ecx + 0x48]`. The two games are structurally identical
       at every record offset and differ here, which is why this was verified
       rather than inherited: carrying VV4's 0x44 across would have put every
       VV5 mother pointer four bytes off a record boundary, the guard would have
       rejected every call, and VV5 would have logged nothing at all without
       any error. The container is the global 0x554148, loaded as an immediate
       at all 445 of its occurrences.

       The name field is 25 bytes, from VV5's own burial writer:

           0x464CB2  push 0x19
           0x464CB4  lea  eax, [edi+0x1B9C]
           0x464CBC  call 0x47D7C0            (strncpy)
           0x464CC1  mov  byte [esi+0x19], 0  (the terminator, at index 25)

       VV5 has a second, independent witness that is worth knowing because it
       looks like a contradiction and is not: 0x420005 copies one villager's
       name to another with `push 0x18`, from +0x1B9C to +0x1B9C. That is the
       WRITE bound, which is why the adapter records safe_write_limit 24
       alongside length 25. Reading 25 and writing at most 24 are both correct,
       and nothing here writes a name. */
    {
        1, 0x2F44, 150, 0x48,
        0x1CD4, 0x1B8C, 0x1BB8, 0x1BBC, 0x1B98,
        0x1B9C, 0x19,
        FATHER_BY_NAME, 0x1C10, 0x18, 0x1C50,
        0x1C30, 0x1C2C,
        0,
        0x1F5C, 0x1F68, 3, PREFERENCES_79,
        0x1C5C, 6, 1, SKILL_NAMES_VV5,
        L"Virtual Villagers 5 Births and Conceptions Log",
        /* the child's own parents, live-verified */
        0x1BC0, 0x1BD9, 0x19, 0x1BF4, 0x1BF8, 0x1BFC, 0x1C00,
        /* sex: its field, the male and female values */
        0x1B90, 0, 1,
    }
};

/* A game's layout, with The Secret City's slot count as the executable states
   it: 150, or 256 with 256 Villagers (Experimental), whose villager table the
   conception and birth trampolines pass in its new place. */
static const struct game_layout *layout_of(int game_id) {
    static struct game_layout vv3;
    static int vv3_ready;
    static struct game_layout vv4;
    static int vv4_ready;
    static struct game_layout vv5;
    static int vv5_ready;
    if (game_id == GAME_VV3) {
        if (!vv3_ready) {
            unsigned int table, slots;
            vv3_villager_table((const unsigned char *)GetModuleHandleW(NULL), &table, &slots);
            vv3 = GAME_LAYOUTS[GAME_VV3];
            vv3.slots = (int)slots;
            vv3_ready = 1;
        }
        return &vv3;
    }
    if (game_id == GAME_VV4) {
        if (!vv4_ready) {
            unsigned int table, slots;
            vv4_villager_table((const unsigned char *)GetModuleHandleW(NULL), &table, &slots);
            vv4 = GAME_LAYOUTS[GAME_VV4];
            vv4.slots = (int)slots;
            vv4_ready = 1;
        }
        return &vv4;
    }
    if (game_id == GAME_VV5) {
        if (!vv5_ready) {
            unsigned int table, slots;
            vv5_villager_table((const unsigned char *)GetModuleHandleW(NULL), &table, &slots);
            vv5 = GAME_LAYOUTS[GAME_VV5];
            vv5.slots = (int)slots;
            vv5_ready = 1;
        }
        return &vv5;
    }
    return &GAME_LAYOUTS[game_id];
}

/* One villager's name as a log holds it and as the save holds it.  Up to v1.35.88 this exporter wrote
   every byte 0x80-0xFF of a name as '?' (so "Zo\xEB" became "Zo?"); a log written then must still
   match the villager, or a backfill would add a second record of them.  Equal when the two are the same
   bytes, or when one has a '?' and is the other with each byte 0x80-0xFF turned into '?'.  Used only
   where the rest of the identity (head, body, age, parents...) is compared too, so two villagers are
   never merged; never between two names that both come from the save. */
/* The save's own names of the village being matched (vv_note_save_names): a log name that IS one of
   them is that villager's name, never an older exporter's mask of another's. */
#define VV_SAVE_NAMES_MAX 512
static char vv_save_names[VV_SAVE_NAMES_MAX][MAX_NAME_BYTES];
static int vv_save_name_count;

static int vv_is_save_name(const char *name) {
    int i;
    for (i = 0; i < vv_save_name_count; ++i) {
        if (strcmp(vv_save_names[i], name) == 0) {
            return 1;
        }
    }
    return 0;
}

/* A name made only of '?' (with any trailing spaces) is a real, deliberate name: the island events
   that make a villager forget their name write exactly "?" (The Lost Children 0x41FD61 / 0x4211EE,
   The Secret City 0x418433, The Tree of Life 0x4156D9, New Believers 0x415BDA; the string is "?" and
   a NUL in every game, no space).  It is never read as an older exporter's mask. */
static int vv_only_question_marks(const char *name) {
    const unsigned char *p = (const unsigned char *)name;
    int marks = 0;
    for (; *p == '?'; ++p) {
        ++marks;
    }
    while (*p == ' ' || *p == '\t') {
        ++p;
    }
    return marks > 0 && *p == 0;
}

static int vv_name_same(const char *a, const char *b) {
    const unsigned char *x = (const unsigned char *)a, *y = (const unsigned char *)b;
    int legacy_ab = 1, legacy_ba = 1, marked = 0;
    if (strcmp(a, b) == 0) {
        return 1;
    }
    /* Never the bump-on-the-head "?" (or "??", "? "), never a name a save villager really has. */
    if (vv_only_question_marks(a) || vv_only_question_marks(b) || vv_is_save_name(a) && strchr(a, '?') != NULL
        || vv_is_save_name(b) && strchr(b, '?') != NULL) {
        return 0;
    }
    for (; *x && *y; ++x, ++y) {
        if (*x == '?' || *y == '?') {
            marked = 1;
        }
        if (!(*x == *y || (*x == '?' && *y >= 0x80))) {
            legacy_ab = 0;
        }
        if (!(*x == *y || (*y == '?' && *x >= 0x80))) {
            legacy_ba = 0;
        }
    }
    return marked && *x == 0 && *y == 0 && (legacy_ab || legacy_ba);
}

/* Names are engine-written with sprintf into a fixed 0x1C-byte field, so a
   name that exactly fills the buffer leaves no terminator. Copy into a local
   that is one byte longer and terminate it ourselves rather than trusting the
   buffer, and replace control bytes so one corrupt record cannot make the
   whole log unreadable.  Bytes 0x80-0xFF are the name's own letters (Windows-
   1252, or UTF-8 with Render Unicode with In-Game Fonts) and are kept: before
   v1.35.89 they were written as '?', so "Zoe" with its accent, an emoji or a
   cuneiform name reached the logs as question marks.  A long name's short
   form (ending in an ellipsis) is written whole when it fits (long_name.h). */
static void copy_name_field(
    const unsigned char *source,
    char *out,
    size_t out_size,
    unsigned int capacity
) {
    size_t index;

    if (out_size == 0) {
        return;
    }
    for (index = 0; index + 1 < out_size && index < capacity; ++index) {
        unsigned char value = source[index];
        if (value == 0) {
            break;
        }
        out[index] = (value >= 0x20 && value != 0x7F) ? (char)value : '?';
    }
    out[index] = '\0';
    if (index > 0) {
        vv_long_name_into(out, out_size);
    }
    if (index == 0) {
        /* An empty name is not an error worth dropping the record over: the
           rest of the row still identifies the villager by id, head and body. */
        if (out_size >= 8) {
            memcpy(out, "(unnamed)", 9 < out_size ? 9 : out_size - 1);
            out[out_size - 1 < 9 ? out_size - 1 : 9] = '\0';
        }
    }
}

static void copy_villager_name(
    const struct game_layout *g,
    const unsigned char *record,
    char *out,
    size_t out_size
) {
    copy_name_field(record + g->name, out, out_size, g->name_capacity);
}

/* How many bytes of the father's stored name a game actually writes.

   Zero in the table means "the same as the villager's own name", which is the
   right default for a game whose conception copy and burial copy use the same
   count. Where they differ -- VV3, VV4 and VV5 write the key with `push 0x18`
   while a villager's own field is 0x19 -- the key's own width is what must be
   read, or byte 25 of the comparison comes from whatever the write never
   supplied. */
static unsigned int father_key_width(const struct game_layout *g) {
    return g->father_key_capacity != 0
        ? g->father_key_capacity
        : g->name_capacity;
}

/* Resolve a villager id to its record by scanning the array.

   The id at +0x36C is not the record index -- the conception routine stores
   the FATHER by id, not by slot, so the father must be looked up. Returns NULL
   when no active record carries the id, which happens legitimately if the
   father died between conception and this call. */
static const unsigned char *find_record_by_id(
    const struct game_layout *g,
    const unsigned char *records,
    int id
) {
    int slot;

    if (records == NULL || id == g->no_villager) {
        return NULL;
    }
    for (slot = 0; slot < g->slots; ++slot) {
        const unsigned char *record =
            records + g->record_base + (size_t)slot * g->stride;
        if (*(const unsigned char *)(record + g->active) != 1 || vv_lookalike(g->stride, record)) {
            continue;
        }
        if (*(const int *)(record + g->id) == id) {
            return record;
        }
    }
    return NULL;
}

/* Build "<exe folder>\Virtual Villagers 1 Births and Conceptions Log <n>.txt".

   Beside the executable, matching where the statistics companion writes, so a
   player finds both logs in the same place. */
/* Set the first time the retired-folder migration runs in this process.
   The table it would otherwise have lived on is const and shared across
   games, and this is a per-launch concern rather than a per-game one. */
static int legacy_logs_migrated;

#define BIRTHS_SUB L"Births and Conceptions"

/* THE ROOM A NUMBERED LOG NEEDS AFTER ITS FOLDER, MEASURED -- never a guessed slack.  A fixed
   reserve refused a legal path under a long OneDrive Documents folder and a long exe name, and the
   logs were lost.  The longest name a log of `stem` ever gets is "\<stem> 4096.txt": no walk numbers
   a log past 4096 (select_family_log_file, the migration in build_log_path, highest_log_number).
   Logs are appended in place, so there is no ".tmp" or set-aside name.  No NUL: vv_save_folder_w's
   own test leaves room for it. */
#define LOG_NUMBER_TAIL ((int)(sizeof(L" 4096.txt") / sizeof(wchar_t)) - 1)
static int log_file_tail(const wchar_t *stem) {
    return 1 + lstrlenW(stem) + LOG_NUMBER_TAIL;
}

/* `slot` (1..5) is the save slot of the village the record belongs to: the log is
   "...Logs\Save <slot>\Births and Conceptions\" (native/shared/log_slot.h).  0 (no village
   named) writes the shared folder older builds wrote. */
static int build_log_path(
    const struct game_layout *g,
    int slot,
    int file_number,
    wchar_t *destination
) {
    wchar_t folder[MAX_PATH];
    wchar_t sub[MAX_PATH];

    /* THE LOG BELONGS WITH THE SAVE, NOT WITH THE EXECUTABLE.

       This used to strip GetModuleFileNameW to the exe's own directory, so a
       village's parentage log was written beside the .exe while the village it
       describes lives in Documents\LDW\<exe basename>\.  The owner found
       exported logs sitting in install folders.

       vv_save_folder_w resolves the folder the game itself saves into, derived
       from the exe basename so a renamed install follows its own save, and it
       fails rather than falling back to a directory that is not the save.  The
       reserve is the exact longest tail appended below (log_file_tail): a
       backslash, the log name, a space, the number and ".txt". */
    /* The owner's layout: <save folder>\Virtual Villagers Fun Patcher Logs\Births and Conceptions\. */
    if (!vv_log_rel_w(sub, MAX_PATH, slot, BIRTHS_SUB)
        || !vv_save_subfolder_w(folder, sub, log_file_tail(g->log_name))) {
        return 0;
    }
    /* MOVE ANY LOGS AN OLDER BUILD LEFT IN THE RETIRED FOLDER.

       Into the SHARED folder, where those builds' logs belong (the slot folders hold only what this
       build writes); `shared` below.

       The folder was renamed from "VVFP Logs" when the owner asked for the
       name to be spelled out. Without this, a village with existing logs
       would have its next conception start a fresh "Log 1.txt" in the new
       folder: the printed numbering would restart at 1 and one village's
       history would be split across two directories.

       Every numbered file is moved, not just the newest, so the run stays
       unbroken -- select_log_file stops walking at the first gap, and a
       hole would make it renumber over records it could no longer see.

       MoveFileW, so nothing is duplicated and an interrupted migration
       cannot leave two copies of one file. A move that fails leaves that
       file where it is and the walk simply stops there. The retired folder
       is never created: GetFileAttributesW says whether it exists, and for
       a player who never had one there is nothing to do. */
    /* ONCE PER PROCESS, not once per record. build_log_path runs for every
       conception and every birth, and the walk no longer terminates early,
       so without this a village that still has a retired folder would pay
       4096 GetFileAttributesW calls on every single record written -- and
       the folder is never removed, so it would pay them forever. One pass
       per launch is enough: nothing creates legacy files while the game is
       running, and a file left behind by a failed move is retried on the
       next launch, which is exactly the resumability this needs. */
    if (!legacy_logs_migrated) {
        wchar_t root[MAX_LOG_PATH];
        wchar_t legacy_dir[MAX_LOG_PATH];
        wchar_t legacy_stem[64];
        /* EVERY LAYOUT THIS PATCHER HAS EVER WRITTEN.

           The folder was renamed twice -- "Tribe Parental Records" to
           "Births and Conceptions", and "VVFP Logs" spelled out at the
           owner's request -- and the file stem travelled with the folder.
           save_reset.c sweeps all four combinations for exactly this
           reason; the migration handled only the newest retired pair, so
           a player upgrading from either older layout kept their records
           in a folder nothing reads while selection started a fresh Log 1
           in the new one. Found in review.

           Index 0 is where the exporter writes now and is not a source.
           No build wrote more than one of these, so the passes never
           contend for the same file. */
        static const wchar_t *const RETIRED[3] = {
            L"VVFP Logs\\Births and Conceptions",
            L"Virtual Villagers Fun Patcher Logs\\Tribe Parental Records",
            L"VVFP Logs\\Tribe Parental Records"
        };
        /* The old stem went with the old folder name. It differs from
           log_name only in the words after the game number, so it is
           derived from that number rather than carried in a second
           per-game table that could drift out of step with the first. */
        static const int OLD_STEM[3] = { 0, 1, 1 };
        int pass;
        wchar_t shared[MAX_PATH];
        shared[0] = L'\0';
        legacy_logs_migrated = 1;
        /* No reserve: every path built from `root` below is length-checked, and a log too long
           to name is one no build could have written. */
        if (vv_save_folder_w(root, 0)) {
            for (pass = 0; pass < 3; ++pass) {
                int moved;
                const wchar_t *stem = g->log_name;
                if (OLD_STEM[pass]) {
                    /* "Virtual Villagers N Births and Conceptions Log"
                       -> "Virtual Villagers N Parentage Log".

                       FIND the digit rather than indexing a fixed offset
                       into the name. [18] is correct for every current
                       name, but it is an index into a string: rename the
                       log and it silently addresses a letter, and this
                       feature would go on quietly migrating nothing while
                       every test that reads the source still passed.

                       If there is no single digit to find, migrate
                       nothing for this pass rather than guessing at a
                       stem -- a wrong stem cannot match anything anyway,
                       and refusing keeps the failure legible. */
                    const wchar_t *scan;
                    wchar_t digit = 0;
                    for (scan = g->log_name; *scan; ++scan) {
                        if (*scan >= L'0' && *scan <= L'9') {
                            if (digit != 0) {
                                digit = 0;      /* more than one: ambiguous */
                                break;
                            }
                            digit = *scan;
                        }
                    }
                    if (digit == 0) {
                        continue;
                    }
                    _snwprintf_s(legacy_stem, 64, _TRUNCATE,
                                 L"Virtual Villagers %c Parentage Log", digit);
                    stem = legacy_stem;
                }
                _snwprintf_s(legacy_dir, MAX_LOG_PATH, _TRUNCATE,
                             L"%ls\\%ls", root, RETIRED[pass]);
                if (GetFileAttributesW(legacy_dir) == INVALID_FILE_ATTRIBUTES) {
                    continue;   /* nothing of that vintage to migrate */
                }
                if (shared[0] == L'\0'
                    && !vv_save_subfolder_w(shared, VV_LOGS_DIR L"\\" BIRTHS_SUB, log_file_tail(g->log_name))) {
                    legacy_logs_migrated = 0;   /* retry next time */
                    return 0;
                }
                /* THE WALK MUST BE RESUMABLE, so neither an absent source
                   nor a failed move ends it.

                   A move can fail transiently -- a lock, an antivirus
                   scanner, a sharing violation. Stopping there left the
                   later files behind, and because the earlier ones had
                   already moved, the NEXT attempt found file 1 absent and
                   stopped immediately, treating "already migrated" as
                   "end of run". Those files were then stranded for good,
                   and select_log_file, stopping at the gap they left in
                   the new folder, handed out a number an unmigrated file
                   was still using: one village's history split across two
                   folders with the same conception numbers in both.

                   So an absent source is skipped rather than terminal, and
                   a failed move is simply left for the next launch to
                   retry. Found in review. */
                for (moved = 1; moved <= 4096; ++moved) {   /* select_log_file's own ceiling */
                    wchar_t from[MAX_LOG_PATH];
                    wchar_t to[MAX_LOG_PATH];
                    _snwprintf_s(from, MAX_LOG_PATH, _TRUNCATE,
                                 L"%ls\\%ls %d.txt", legacy_dir, stem, moved);
                    if (GetFileAttributesW(from) == INVALID_FILE_ATTRIBUTES) {
                        continue;   /* already migrated, or never existed */
                    }
                    _snwprintf_s(to, MAX_LOG_PATH, _TRUNCATE,
                                 L"%ls\\%ls %d.txt", shared, g->log_name, moved);
                    if (GetFileAttributesW(to) != INVALID_FILE_ATTRIBUTES) {
                        continue;   /* already migrated: never overwrite */
                    }
                    if (!MoveFileW(from, to)) {
                        /* A FAILED MOVE MUST NOT BE CONSUMED AS A COMPLETE
                           MIGRATION.

                           Migration and selection happen in the same call,
                           so leaving a hole here lets select_log_file hand
                           out the missing number immediately: a brand-new
                           log is created at that number, and on the next
                           launch the destination-exists branch skips the
                           locked legacy file forever. Two files numbered
                           the same in two folders -- exactly the split this
                           migration exists to prevent.

                           Refusing the path build is safe: every caller
                           already treats it as non-fatal and simply does
                           not write this record, and the move is retried on
                           the next launch. Losing one record's log line is
                           a far smaller harm than permanently splitting the
                           village's history. Found in review. */
                        legacy_logs_migrated = 0;   /* retry next time */
                        return 0;
                    }
                }
            }
        }
    }
    return _snwprintf_s(
        destination,
        MAX_LOG_PATH,
        _TRUNCATE,
        L"%ls\\%ls %d.txt",
        folder,
        g->log_name,
        file_number
    ) >= 0;
}

/* ---- The log families -----------------------------------------------------

   This exporter keeps three append-only logs per village, in three folders:

     Births and Conceptions  "Virtual Villagers N Births and Conceptions Log <n>.txt"
     Deaths                  "Virtual Villagers N Deaths Log <n>.txt"
     Unaccounted Villagers   "Virtual Villagers N Unaccounted Villagers Log <n>.txt"

   The owner: "VV1-VV5 should keep track of all deaths (that leave a
   skeleton) along with the age, cause, epitaph and skill ... in a log, like
   how Births are logged!", disappearances in their own records beside them,
   and "for villagers who somehow can't be reconciled by the logs or
   loggers, please put their data and details in a separate log. No villager
   gets unaccounted for!". Each is an event in the village's life, like a
   conception, so each gets the same machinery -- the village header, the
   held records and the tribe check, the numbered roll every
   RECORDS_PER_FILE records, Start Over. Each family has its own numbered
   marker, which is what its files are counted by; the unnumbered records
   ride along like a Birth does (the newest file, never rolling). Neither new
   log ever had a retired folder, so neither has a migration.

   The records' text is rendered by "VVFP Cause of Death.dll", which sees
   the deaths, burials and departures; this exporter files them. */
enum { LOG_BIRTHS = 0, LOG_DEATHS = 1, LOG_UNACCOUNTED = 2, LOG_EVENTS = 3 };

/* What a held or written record is.

     CONCEPTION   births family, numbered "Conception <n>"
     BIRTH        births family, "Birth <n>" (its own running count, like
                  ARRIVED; older logs say just "Birth"), never rolls
     DEATH        deaths family, numbered "Death <n>"
     DISAPPEARED  deaths family, "Disappeared", never rolls
     EPITAPH      deaths family, "Epitaph changed", never rolls
     UNACCOUNTED  unaccounted family, numbered "Unaccounted <n>"
     ARRIVED      births family, "Arrived <n>" (its own running count), never
                  rolls -- a villager who joined without being born here
                  (native/shared/arrival_backfill.h)
     APPEARANCE   births family, "Appearance changed", never rolls -- a
                  villager's head and body changed through Origins' Change
                  Appearance (native/shared/appearance_log.h), so the Family
                  Tree Maker knows the old and the new look are one villager
     ISLAND_EVENT island events family, numbered "Island event <n>" -- what
                  an island event changed in one villager, each change "old
                  -> new", under the event's title ("VVFP Island Events.dll";
                  the owner, 2026-10-08: "all island event changes should be
                  logged"); held until the next save like APPEARANCE
     LOST_BIRTH   births family, "Lost before birth", never rolls -- the
                  babies a pregnant (nursing) mother carried when she died or
                  disappeared: they are never born and get no record of their
                  own, so this closes her open Conception (the owner,
                  2026-10-09: "Nursing mothers who die will only produce a
                  grave for the mother (nursing child just disappears)").
                  "VVFP Cause of Death.dll" renders every line after the
                  heading.
     NAME_CHANGE  births family, "Name changed", never rolls -- a villager's
                  name changed in play (A New Home's parentage companion sees
                  it: the same record, variant, gender and an age that only
                  moved on), recorded so it is never hidden (the owner,
                  2026-10-11: "Iruwa Okelani" became a second "Tiki
                  Alosaka" and nobody renamed anyone); held until the next
                  save like APPEARANCE, since the game keeps the new name only
                  then.  The patcher's reconciliation asks the player about
                  every one (src/vv_reconcile.py).
     COUPLE       births family, "Couple formed", never rolls -- New
                  Believers' Heathen Tribe Expansion and Evolution: two
                  Heathens paired for life ("VVFP Heathen Aging.dll",
                  WriteParentageHeathenCouple; decision 16)
     ROLE         births family, "Took the role", never rolls -- a Heathen
                  who became the camp's Chief or a Master ("VVFP Cause of
                  Death.dll" VvfpCauseHeathenRole through WriteVillageRecord;
                  decision 16).  Both are a Heathen's only: never counted in
                  the village.
     MASK         births family, "Mask changed", never rolls -- a Heathen
                  who took or gave up the purple mask of the camp's master of
                  a skill ("VVFP Cause of Death.dll" VvfpCauseHeathenMask; the
                  owner, 2026-11-28).  A Heathen's only, as ROLE.

   EVERYTHING IS LOGGED (the owner, 2026-12-06: "everything is important and
   must be logged for everything in all vv and vf games").  The kinds below
   are one format in all five games -- no game gets less than another -- and
   each is held until the next save like APPEARANCE (kind_waits_for_save), so
   the log never runs ahead of the save.  Each names the villager by the usual
   identity lines (Name, the title, Mask and Faction lines, then Age and Sex,
   then the caller's lines, then Head, Body, skin tone, Likes and Dislikes:
   WriteVillageRecord with `detail` 1), and the caller's lines say what changed,
   "  <What>: <old> -> <new>" where the old value is known, and end with
   "  Changed by: <the feature, as the player sees it>".

     COUPLE_ENDED births family, "Couple ended" -- a couple parted (a death,
                  a departure, a feature that ends it); the partner by name
                  in the caller's lines
     TITLE        births family, "Title earned" -- a title the villager earned
                  (Esteemed Elder)
     GRAVE_REMOVED deaths family, "Grave removed" -- a grave taken away (Revive
                  from Graves); the villager's record may be a rebuilt copy
     FAITH        births family, "Faith changed" -- New Believers' faith (the
                  Devotion Faith); any game may file one, none other has faith
     AGE          births family, "Age changed" -- Origins' Grant Youth, Set Age
                  to 18, All Villagers are Exactly 18 (the age in game units)
     SKILLS       births family, "Skills changed" -- Grant Full Mastery, and
                  the corrupted-skill repair it makes; one line per skill
     PREFERENCES  births family, "Likes and dislikes changed" -- Grant Running
     HEALTH       births family, "Health changed" -- Full Heal / Cure All
     JOB          births family, "Job changed" -- Equal Division of Labor (the
                  job the villager prefers, by the skill's name)
     VILLAGE      births family, "Village changed" -- a change to the whole
                  village, no villager (WriteVillageWideRecord): food, tech,
                  collections, technologies
     GATHERING    births family, "Tribe gathering" -- New Believers' Heathen
                  Chief gathered the tribe ("VVFP Heathen Life.dll"): who led,
                  the kind, who joined (WriteVillageWideRecord)
     STORY        births family, "Story told" -- a retired Heathen elder
                  told a story at the camp: the teller, the listeners
     FAMILY       births family, "Family time" -- a Heathen called their partner
                  and children together at the camp: who, who came
     LEARNED      births family, "Learned from a parent" -- a Heathen child went
                  along to a parent's job: the child, the parent, the skill
     MOURNED      births family, "Mourned" -- a Heathen mourned a dead partner,
                  child or parent at the Shrine: the mourner, for whom
     TIME_WARP    births family, "Time warp" -- Time Warp (and Story Upgrades'
                  Time Skip, which runs it): how much time, the world clock
                  before -> after (WriteVillageWideRecord)

   AGE to JOB are written by VillagerChangesEnd from what VillagerChangesBegin
   kept, so their lines are the exporter's own and identical in every game. */
enum {
    KIND_CONCEPTION = 0, KIND_BIRTH = 1, KIND_DEATH = 2, KIND_DISAPPEARED = 3,
    KIND_EPITAPH = 4, KIND_UNACCOUNTED = 5, KIND_ARRIVED = 6, KIND_APPEARANCE = 7,
    KIND_ISLAND_EVENT = 8, KIND_LOST_BIRTH = 9, KIND_NAME_CHANGE = 10,
    KIND_COUPLE = 11, KIND_ROLE = 12, KIND_RETIRED = 13, KIND_MASK = 14,
    KIND_COUPLE_ENDED = 15, KIND_TITLE = 16, KIND_GRAVE_REMOVED = 17, KIND_FAITH = 18,
    KIND_AGE = 19, KIND_SKILLS = 20, KIND_PREFERENCES = 21, KIND_HEALTH = 22, KIND_JOB = 23,
    KIND_VILLAGE = 24, KIND_TIME_WARP = 25,
    KIND_GATHERING = 27, KIND_STORY = 28,                 /* 26 is KIND_DAILY, below */
    KIND_FAMILY = 29, KIND_LEARNED = 30, KIND_MOURNED = 31
};

/* DAILY CHANGES, kept apart from the kinds above (the owner, 2026-12-06: "everything is important and must be
   logged for everything in all vv and vf games"; asked whether everyday skill and health changes should be logged
   too: "yes").  births family, "Daily changes", never rolls -- one record per villager per game day whose skills,
   health or sickness changed that day, from "VVFP Cause of Death.dll" (cod_daily.inc).  The same in all five games:
   the name and identity lines as an Appearance changed record has them (detail 1), the caller's period lines
   (`before`: "  From:", "  To:") above the looks and its changes (`after`) below, each "  <What>: <old> -> <new>" as
   VillagerChangesEnd writes them and "  Changed by: Everyday life".  A change line "  Skill <n>: <old> -> <new>" is
   given the game's own word for skill <n> here (daily_skill_words), so the companion never holds another game's
   words.  Its own kind, not SKILLS or HEALTH: it rolls up the day's drift, while those are one change a feature
   made -- and a change one of those records already tells is left out of the day (VillagerChangesLogged). */
#define KIND_DAILY VV_KIND_DAILY

/* The "everything is logged" kinds a villager's record carries (WriteVillageRecord). */
static int kind_is_change(int kind) {
    return kind >= KIND_COUPLE_ENDED && kind <= KIND_JOB;
}

/* A record the game keeps only at its next save: held until then (emit_record, flush_pending). */
static int kind_waits_for_save(int kind) {
    return kind == KIND_APPEARANCE || kind == KIND_ISLAND_EVENT || kind == KIND_NAME_CHANGE
        || (kind >= KIND_COUPLE_ENDED && kind <= KIND_TIME_WARP) || (kind >= KIND_GATHERING && kind <= KIND_MOURNED);
}

/* Each kind's heading, "" for the kinds WriteVillageRecord does not head itself. */
static const char *change_heading(int kind) {
    switch (kind) {
    case KIND_COUPLE_ENDED: return "Couple ended\n";
    case KIND_TITLE: return "Title earned\n";
    case KIND_GRAVE_REMOVED: return "Grave removed\n";
    case KIND_FAITH: return "Faith changed\n";
    case KIND_AGE: return "Age changed\n";
    case KIND_SKILLS: return "Skills changed\n";
    case KIND_PREFERENCES: return "Likes and dislikes changed\n";
    case KIND_HEALTH: return "Health changed\n";
    case KIND_JOB: return "Job changed\n";
    case KIND_VILLAGE: return "Village changed\n";
    case KIND_TIME_WARP: return "Time warp\n";
    case KIND_GATHERING: return "Tribe gathering\n";
    case KIND_STORY: return "Story told\n";
    case KIND_FAMILY: return "Family time\n";
    case KIND_LEARNED: return "Learned from a parent\n";
    case KIND_MOURNED: return "Mourned\n";
    default: return "";
    }
}

/* NEW BELIEVERS' HEATHENS (the owner, 2026-11-22: "do the logs log heathens
   too? they should"): every record of a Heathen -- a Death, a Disappeared,
   an Arrived, an Appearance or Name changed record -- says so in its own
   line, "  Faction: Heathen" ("  Faction: Isolan" with Guardians of Isola,
   native/shared/heathen_word.h), under the name and the Mask line, so a
   reader that counts the village's villagers (Village Statistics' reconcile,
   the Family Tree, Repair Saves & Logs) leaves them out: Heathens never
   count.  Read from the record's faction byte (+0x1CEC), live or kept.  Not
   for a record whose caller says the faction itself (the Unaccounted
   record's own "Faction:" line) nor for "Left the tribe: became a Heathen",
   the record of a VILLAGER leaving the tribe, which the reconciliation
   counts as their departure.  An Epitaph changed record names no villager
   record.  NULL: no line. */
static const char *record_faction_line(int game_id, int kind, const unsigned char *record, const char *before) {
    static char line[32];
    if (game_id != GAME_VV5 || record == NULL || record[VV5_FACTION] == 0 || kind == KIND_EPITAPH
        || kind == KIND_LOST_BIRTH) {
        return NULL;
    }
    if (before != NULL && (strstr(before, "  Faction: ") != NULL
                           || strstr(before, "  What happened: Left the tribe") != NULL)) {
        return NULL;
    }
    _snprintf_s(line, sizeof line, _TRUNCATE, "  Faction: %s\n", vv5_heathen_word());
    return line;
}

/* The same line for a Birth (the child) or a Conception (the carrier) record: "" for a believer. */
static const char *faction_line_of(int game_id, const unsigned char *record) {
    const char *line = record_faction_line(game_id, KIND_BIRTH, record, NULL);
    return line != NULL ? line : "";
}

#define UNACCOUNTED_FOLDER L"Virtual Villagers Fun Patcher Logs\\Unaccounted Villagers"
#define BIRTHS_FOLDER L"Virtual Villagers Fun Patcher Logs\\Births and Conceptions"
#define EVENTS_FOLDER L"Virtual Villagers Fun Patcher Logs\\Island Events"

static const wchar_t *const EVENT_LOG_NAME[6] = {
    NULL,
    L"Virtual Villagers 1 Island Events Log",
    L"Virtual Villagers 2 Island Events Log",
    L"Virtual Villagers 3 Island Events Log",
    L"Virtual Villagers 4 Island Events Log",
    L"Virtual Villagers 5 Island Events Log",
};

static const wchar_t *const DEATH_LOG_NAME[6] = {
    NULL,
    L"Virtual Villagers 1 Deaths Log",
    L"Virtual Villagers 2 Deaths Log",
    L"Virtual Villagers 3 Deaths Log",
    L"Virtual Villagers 4 Deaths Log",
    L"Virtual Villagers 5 Deaths Log",
};

static const wchar_t *const UNACCOUNTED_LOG_NAME[6] = {
    NULL,
    L"Virtual Villagers 1 Unaccounted Villagers Log",
    L"Virtual Villagers 2 Unaccounted Villagers Log",
    L"Virtual Villagers 3 Unaccounted Villagers Log",
    L"Virtual Villagers 4 Unaccounted Villagers Log",
    L"Virtual Villagers 5 Unaccounted Villagers Log",
};

static int log_family_of(int kind) {
    if (kind == KIND_DEATH || kind == KIND_DISAPPEARED || kind == KIND_EPITAPH || kind == KIND_GRAVE_REMOVED) {
        return LOG_DEATHS;
    }
    if (kind == KIND_ISLAND_EVENT) {
        return LOG_EVENTS;
    }
    return kind == KIND_UNACCOUNTED ? LOG_UNACCOUNTED : LOG_BIRTHS;
}

/* A record that is numbered and counted toward its file's roll. */
static int kind_is_numbered(int kind) {
    return kind == KIND_CONCEPTION || kind == KIND_DEATH || kind == KIND_UNACCOUNTED
        || kind == KIND_ISLAND_EVENT;
}

/* The marker each family's numbered records begin with, which is what its
   files are counted by. */
static const char *family_marker(int family) {
    return family == LOG_DEATHS ? "Death "
        : family == LOG_UNACCOUNTED ? "Unaccounted "
        : family == LOG_EVENTS ? "Island event " : "Conception ";
}

/* The Deaths logs' folder: "Deaths and Disappearances", or an older build's "Deaths" while only it
   exists -- its logs are written where they are, never moved (native/shared/save_layout.h).  When
   both exist, new records go to the new one, and the readers read both. */
static const wchar_t *deaths_folder(void) {
    wchar_t root[MAX_PATH];
    /* No reserve: vv_layout_dir_rel_w measures both names itself and the writer's own folder check
       (build_family_log_path) measures the log's real tail. */
    return vv_save_folder_w(root, 0) ? vv_layout_dir_rel_w(root, VV_DEATHS_LOGS_OLD, VV_DEATHS_LOGS_DIR)
                                      : VV_DEATHS_LOGS_DIR;
}

/* The SHARED folder older builds wrote each family's logs in (relative to the save folder). */
static const wchar_t *family_folder(int family) {
    return family == LOG_DEATHS ? deaths_folder()
        : family == LOG_UNACCOUNTED ? UNACCOUNTED_FOLDER
        : family == LOG_EVENTS ? EVENTS_FOLDER : BIRTHS_FOLDER;
}

/* The family's own folder name inside "...Logs\" or "...Logs\Save <S>\". */
static const wchar_t *family_sub(int family) {
    return family == LOG_DEATHS ? L"Deaths and Disappearances"
        : family == LOG_UNACCOUNTED ? L"Unaccounted Villagers"
        : family == LOG_EVENTS ? L"Island Events" : BIRTHS_SUB;
}

/* The folder (relative) the family's records are WRITTEN in for `slot`: the slot's own
   "...Logs\Save <slot>\<family's folder>" (native/shared/log_slot.h), or, slot 0 (no village
   named), the shared folder as before.  `buffer` holds MAX_PATH. */
static const wchar_t *family_folder_in(int family, int slot, wchar_t *buffer) {
    if (slot >= 1 && slot <= VV_LOG_SLOTS && vv_log_rel_w(buffer, MAX_PATH, slot, family_sub(family))) {
        return buffer;
    }
    return family_folder(family);
}

#define READ_FOLDERS VV_LOG_READ_MAX

/* Every folder a village's logs of `sub` are READ from, oldest first, as one history: the shared
   folder older builds wrote (and `old_sub`, an older build's name for it), then the slot folder of
   the village `village` names -- every slot's when it names none.  Each file is still matched to the
   village by its own header.  Nothing is created.  The count written to `out`. */
static int log_read_folders(const wchar_t *sub, const wchar_t *old_sub, const char *village,
                            wchar_t (*out)[MAX_PATH]) {
    wchar_t root[MAX_PATH];
    /* No reserve: vv_log_read_folders_w and every reader's file name are length-checked, and a
       folder too long to name holds no log any build wrote. */
    if (!vv_save_folder_w(root, 0)) {
        return 0;
    }
    return vv_log_read_folders_w(root, sub, old_sub, vv_log_header_slot(village), out, READ_FOLDERS);
}

static int family_read_folders(int family, const char *village, wchar_t (*out)[MAX_PATH]) {
    return log_read_folders(family_sub(family), family == LOG_DEATHS ? L"Deaths" : NULL, village, out);
}

static int highest_log_number(const wchar_t *stem, const wchar_t *folder);

/* Every existing "<folder>\<stem> <n>.txt" of a village's `sub` logs, in reading order (folder by
   folder as log_read_folders gives them, then by number), into a list the caller frees with free().
   The count, or -1 when the list cannot be made. */
static int village_log_files(const wchar_t *sub, const char *village, const wchar_t *stem,
                             wchar_t (**out)[MAX_LOG_PATH]) {
    wchar_t folders[READ_FOLDERS][MAX_PATH];
    wchar_t (*list)[MAX_LOG_PATH] = NULL;
    int capacity = 0, count = 0;
    int f, n = log_read_folders(sub, NULL, village, folders);
    *out = NULL;
    for (f = 0; f < n; ++f) {
        int ceiling = highest_log_number(stem, folders[f]);
        int number;
        for (number = 1; number <= ceiling && number <= 100000; ++number) {
            wchar_t path[MAX_LOG_PATH];
            if (_snwprintf_s(path, MAX_LOG_PATH, _TRUNCATE, L"%ls\\%ls %d.txt", folders[f], stem, number) < 0
                || GetFileAttributesW(path) == INVALID_FILE_ATTRIBUTES) {
                continue;
            }
            if (count == capacity) {
                int grown = capacity == 0 ? 16 : capacity * 2;
                wchar_t (*bigger)[MAX_LOG_PATH] = (wchar_t (*)[MAX_LOG_PATH])realloc(list, (size_t)grown * sizeof *list);
                if (bigger == NULL) {
                    free(list);
                    return -1;
                }
                list = bigger;
                capacity = grown;
            }
            lstrcpynW(list[count++], path, MAX_LOG_PATH);
        }
    }
    *out = list;
    return count;
}

/* The game a layout row belongs to.  layout_of hands out a copy of The
   Secret City's, The Tree of Life's and New Believers' rows (with the slot
   count the executable states: 150, or 256 with 256 Villagers
   (Experimental)), so a row is told by its log name, which the copy shares,
   never by its address in GAME_LAYOUTS. */
static int layout_game(const struct game_layout *g) {
    int game;
    for (game = GAME_VV1; game <= GAME_VV5; ++game) {
        if (g->log_name == GAME_LAYOUTS[game].log_name) {
            return game;
        }
    }
    return 0;
}

static const wchar_t *family_stem(const struct game_layout *g, int family) {
    int game;
    if (family == LOG_BIRTHS) {
        return g->log_name;
    }
    game = layout_game(g);
    if (game < GAME_VV1 || game > GAME_VV5) {
        return NULL;
    }
    return family == LOG_DEATHS ? DEATH_LOG_NAME[game]
        : family == LOG_EVENTS ? EVENT_LOG_NAME[game] : UNACCOUNTED_LOG_NAME[game];
}

/* "<save folder>\Virtual Villagers Fun Patcher Logs\Deaths and Disappearances\Virtual Villagers N Deaths Log <n>.txt"
   (and the Unaccounted Villagers twin), and for the births family exactly
   what build_log_path builds (its retired-folder migration included). */
static int build_family_log_path(
    const struct game_layout *g,
    int family,
    int slot,
    int file_number,
    wchar_t *destination
) {
    wchar_t folder[MAX_PATH];
    wchar_t sub[MAX_PATH];
    const wchar_t *stem;
    if (family == LOG_BIRTHS) {
        return build_log_path(g, slot, file_number, destination);
    }
    stem = family_stem(g, family);
    if (stem == NULL || !vv_save_subfolder_w(folder, family_folder_in(family, slot, sub), log_file_tail(stem))) {
        return 0;
    }
    return _snwprintf_s(destination, MAX_LOG_PATH, _TRUNCATE,
                        L"%ls\\%ls %d.txt", folder, stem, file_number) >= 0;
}

/* Does this log already have something in it?

   NOT ftell. A stream freshly opened with "a" reports position 0 however
   long the file is: the position is not resolved to the end until the
   first write. Measured with this project's own toolchain and the /MT
   runtime the shipped DLL is built with -- ftell said 0 on an 18-byte
   file, and 20 only after one write.

   Each header guard used `ftell(file) == 0` to mean "this file is new",
   so it held for EVERY record and stamped the village header through the
   middle of the log: 10 times in the owner's VV3 file, 10 in VV5, 2 in
   VV2, once before each record written after the village became known.

   CALL THIS BEFORE OPENING THE FILE. Opening with "a" creates it, so a
   measurement taken afterwards always says empty and brings the same bug
   back under a new name.

   A file that cannot be measured counts as empty, which is the same
   answer as "does not exist yet" and is the case that needs a header. */
static int log_file_has_content(const wchar_t *path) {
    WIN32_FILE_ATTRIBUTE_DATA info;
    if (!GetFileAttributesExW(path, GetFileExInfoStandard, &info)) {
        return 0;
    }
    return info.nFileSizeHigh != 0 || info.nFileSizeLow != 0;
}

/* The file's length on disk, 0 when it does not exist. Taken before an append
   so a failed append can be cut back to exactly this. */
static LONGLONG log_file_size(const wchar_t *path) {
    WIN32_FILE_ATTRIBUTE_DATA info;
    if (!GetFileAttributesExW(path, GetFileExInfoStandard, &info)) {
        return 0;
    }
    return ((LONGLONG)info.nFileSizeHigh << 32) | info.nFileSizeLow;
}

/* Undo a failed append: cut the file back to the length it had before.

   Codex (#449 review): a record that fails part-way -- the write, fflush or
   fclose failing on a nearly full disk -- may already have put bytes on disk,
   including its "Conception " marker, which select_log_file counts. The
   record is kept and retried, so without this the retry would add a second,
   misnumbered copy. A file the failed append created is cut to nothing and
   removed, so the retry writes its header again. Returns 0 if the file could
   not be restored. */
static int roll_back_append(const wchar_t *path, LONGLONG size) {
    HANDLE handle;
    LARGE_INTEGER at;
    int restored;

    if (size == 0) {
        return DeleteFileW(path) || GetLastError() == ERROR_FILE_NOT_FOUND;
    }
    handle = CreateFileW(path, GENERIC_WRITE, 0, NULL, OPEN_EXISTING,
                         FILE_ATTRIBUTE_NORMAL, NULL);
    if (handle == INVALID_HANDLE_VALUE) {
        return 0;
    }
    at.QuadPart = size;
    restored = SetFilePointerEx(handle, at, NULL, FILE_BEGIN)
        && SetEndOfFile(handle);
    CloseHandle(handle);
    return restored;
}
/* WHAT A LOG FILE SAID, KEPT UNTIL THE FILE CHANGES (v1.35.70, the owner's
   lag at 256 villagers).  Every record -- a Conception, a Birth, a Death --
   used to read every file of its log, in every folder of the game, three
   times over: to count the records of the file it goes into, to read each
   file's village header, and to find the highest number printed anywhere.
   A village with a long history paid that on every record, on the game's
   own thread: measured, about 1 ms more per 256 records already logged, so
   some 12 ms a record by 2,500 with a warm disk cache, and 2.3 MB read for a
   record of the sixth 256-record file (log_scan_cost_harness.c).

   Each scan below is the same code it always was; only its RESULT is kept,
   per file, with the file's size, last write and creation times, and is
   used again only while all three are still what they were.  A record
   appended, a rename note, a repair, a roll-back, a reset deleting the file
   -- every change to a log moves its size or its write time, so the file is
   read again.  A file that could not be read is never remembered. */
#define SCAN_MEMO_SLOTS 256
#define SCAN_COUNT_FAMILY 1       /* count_family_records: arg = family */
#define SCAN_HEADER 2             /* read_log_header: arg = the caller's buffer size */
#define SCAN_FOLDER_NUMBERS 3     /* one file of folder_numbers: arg = family */
#define SCAN_RUNNING 4            /* one file of count_running_records: arg = births */
#define SCAN_HEADER_MAX 256

struct scan_memo {
    int kind;                     /* 0 = free */
    int arg;
    unsigned int used;            /* the last lookup that found it, for replacement */
    wchar_t path[MAX_LOG_PATH];
    WIN32_FILE_ATTRIBUTE_DATA stat;
    int first;
    int second;
    char text[SCAN_HEADER_MAX];
};
static struct scan_memo scan_memos[SCAN_MEMO_SLOTS];
static unsigned int scan_memo_clock;

static int scan_stat(const wchar_t *path, WIN32_FILE_ATTRIBUTE_DATA *stat) {
    return GetFileAttributesExW(path, GetFileExInfoStandard, stat) != 0;
}

static int scan_same_stat(const WIN32_FILE_ATTRIBUTE_DATA *a, const WIN32_FILE_ATTRIBUTE_DATA *b) {
    return a->nFileSizeHigh == b->nFileSizeHigh && a->nFileSizeLow == b->nFileSizeLow
        && CompareFileTime(&a->ftLastWriteTime, &b->ftLastWriteTime) == 0
        && CompareFileTime(&a->ftCreationTime, &b->ftCreationTime) == 0
        && a->dwFileAttributes == b->dwFileAttributes;
}

/* The kept result for `path`, when the file is still the one it was taken
   from.  `stat` gets the file's attributes now (taken BEFORE any read, so a
   result is never kept under attributes newer than what was read). */
static struct scan_memo *scan_memo_find(int kind, int arg, const wchar_t *path,
                                        WIN32_FILE_ATTRIBUTE_DATA *stat, int *have_stat) {
    int i;
    *have_stat = scan_stat(path, stat);
    if (!*have_stat) {
        return NULL;
    }
    for (i = 0; i < SCAN_MEMO_SLOTS; ++i) {
        struct scan_memo *m = &scan_memos[i];
        if (m->kind == kind && m->arg == arg && lstrcmpiW(m->path, path) == 0) {
            if (scan_same_stat(&m->stat, stat)) {
                m->used = ++scan_memo_clock;
                return m;
            }
            m->kind = 0;          /* the file has changed since: forgotten */
            return NULL;
        }
    }
    return NULL;
}

static void scan_memo_keep(int kind, int arg, const wchar_t *path, const WIN32_FILE_ATTRIBUTE_DATA *stat,
                           int first, int second, const char *text) {
    struct scan_memo *slot = &scan_memos[0];
    int i;
    if (lstrlenW(path) >= MAX_LOG_PATH) {
        return;
    }
    for (i = 0; i < SCAN_MEMO_SLOTS; ++i) {
        if (scan_memos[i].kind == 0) {
            slot = &scan_memos[i];
            break;
        }
        if (scan_memos[i].used < slot->used) {
            slot = &scan_memos[i];
        }
    }
    slot->kind = kind;
    slot->arg = arg;
    slot->used = ++scan_memo_clock;
    lstrcpyW(slot->path, path);
    slot->stat = *stat;
    slot->first = first;
    slot->second = second;
    if (text != NULL) {
        lstrcpynA(slot->text, text, SCAN_HEADER_MAX);
    } else {
        slot->text[0] = '\0';
    }
}

/* Count the records already in a file, so a roll happens at the right point
   and a restarted game continues the current file rather than overwriting it.

   Counts the row marker rather than newlines, because a record spans several
   lines and a partially written trailing row must not inflate the count. */
static int count_family_records_read(const wchar_t *path, int family, int *read) {
    FILE *file = _wfopen(path, L"rb");
    int count = 0;
    char line[8192];   /* a log line: a Likes list can run to hundreds of characters, a Custom Island Event's own cause words to 4,095 */
    const char *marker = family_marker(family);
    size_t marker_length = strlen(marker);

    *read = 0;
    if (file == NULL) {
        return 0;
    }
    while (fgets(line, (int)sizeof(line), file) != NULL) {
        if (strncmp(line, marker, marker_length) == 0) {
            ++count;
        }
    }
    *read = !ferror(file);
    fclose(file);
    return count;
}

static int count_family_records(const wchar_t *path, int family) {
    WIN32_FILE_ATTRIBUTE_DATA stat;
    int have_stat, read;
    int count;
    struct scan_memo *kept = scan_memo_find(SCAN_COUNT_FAMILY, family, path, &stat, &have_stat);
    if (kept != NULL) {
        return kept->first;
    }
    count = count_family_records_read(path, family, &read);
    if (have_stat && read) {
        scan_memo_keep(SCAN_COUNT_FAMILY, family, path, &stat, count, 0, NULL);
    }
    return count;
}

/* Read the village header a log file was opened with, if it has one.

   The header is the first line, written when the file was new, and it names
   the village those records belong to. Recovering it is what lets a log be
   compared against the village currently being played, so records are never
   appended under another village's name.

   Returns 1 and fills `out` when the file starts with a header; returns 0 for
   a file with no header at all, which is a log written before this existed or
   one whose village could not be identified. */
static int read_log_header_read(const wchar_t *path, char *out, size_t size, int *read);

static int read_log_header(const wchar_t *path, char *out, size_t size) {
    WIN32_FILE_ATTRIBUTE_DATA stat;
    int have_stat, read, found;
    struct scan_memo *kept;
    if (out == NULL || size == 0) {
        return 0;
    }
    if (size > SCAN_HEADER_MAX) {
        return read_log_header_read(path, out, size, &read);
    }
    kept = scan_memo_find(SCAN_HEADER, (int)size, path, &stat, &have_stat);
    if (kept != NULL) {
        lstrcpynA(out, kept->text, (int)size);
        return kept->first;
    }
    found = read_log_header_read(path, out, size, &read);
    if (have_stat && read) {
        scan_memo_keep(SCAN_HEADER, (int)size, path, &stat, found, 0, out);
    }
    return found;
}

/* `*read` is 1 when the file was opened and read without an error: only
   then is the answer the file's own, to be kept. */
static int read_log_header_read(const wchar_t *path, char *out, size_t size, int *read) {
    FILE *file;
    char line[256];
    size_t length;

    *read = 0;
    if (out == NULL || size == 0) {
        return 0;
    }
    out[0] = '\0';
    file = _wfopen(path, L"rb");
    if (file == NULL) {
        return 0;
    }
    if (fgets(line, (int)sizeof(line), file) == NULL) {
        *read = !ferror(file);
        fclose(file);
        return 0;
    }

    /* A record marker as the first line means the file has no header. */
    if (strncmp(line, "Conception ", 11) == 0 || strncmp(line, "Death ", 6) == 0
        || strncmp(line, "Unaccounted ", 12) == 0 || strncmp(line, "Disappeared", 11) == 0
        || strncmp(line, "Epitaph changed", 15) == 0 || strncmp(line, "Arrived ", 8) == 0
        || strncmp(line, "Appearance changed", 18) == 0 || strncmp(line, "Name changed", 12) == 0
        || strncmp(line, "Couple formed", 13) == 0 || strncmp(line, "Took the role", 13) == 0
        || strncmp(line, "Retired to the encampment", 25) == 0 || strncmp(line, "Mask changed", 12) == 0
        || strncmp(line, "Couple ended", 12) == 0 || strncmp(line, "Title earned", 12) == 0
        || strncmp(line, "Grave removed", 13) == 0 || strncmp(line, "Faith changed", 13) == 0
        || strncmp(line, "Age changed", 11) == 0 || strncmp(line, "Skills changed", 14) == 0
        || strncmp(line, "Likes and dislikes changed", 26) == 0 || strncmp(line, "Health changed", 14) == 0
        || strncmp(line, "Job changed", 11) == 0 || strncmp(line, "Village changed", 15) == 0
        || strncmp(line, "Time warp", 9) == 0 || strncmp(line, "Daily changes", 13) == 0
        || strncmp(line, "Changes between saves", 21) == 0
        || strncmp(line, "Tribe gathering", 15) == 0 || strncmp(line, "Story told", 10) == 0
        || strncmp(line, "Family time", 11) == 0 || strncmp(line, "Learned from a parent", 21) == 0
        || strncmp(line, "Mourned", 7) == 0
        || vv_is_birth_heading(line)) {
        *read = 1;
        fclose(file);
        return 0;
    }
    /* Trim the line ending, which is CRLF on disk because the log is written
       in text mode. */
    length = strlen(line);
    while (length > 0 && (line[length - 1] == '\n' || line[length - 1] == '\r')) {
        line[--length] = '\0';
    }
    if (length == 0) {
        *read = 1;
        fclose(file);
        return 0;
    }
    _snprintf_s(out, size, _TRUNCATE, "%s", line);
    /* A RENAMED TRIBE KEEPS ITS LOG. The patcher's Rename Tribe tool never
       rewrites the header; it appends "Tribe renamed from <old> to <new> on
       <date>", and the header this file stands for follows every such line
       in order (see village_rename.h). Without this the first record after a
       rename would start a new file under the new name.

       Only lines that START at a line start are considered: a line longer
       than the buffer arrives in pieces, and a piece is never a note. */
    {
        int at_line_start = 1;
        while (fgets(line, (int)sizeof(line), file) != NULL) {
            int starts = at_line_start;
            length = strlen(line);
            at_line_start = length > 0 && line[length - 1] == '\n';
            if (!starts || !vv_rename_is_note(line)) {
                continue;
            }
            while (length > 0 && (line[length - 1] == '\n' || line[length - 1] == '\r')) {
                line[--length] = '\0';
            }
            (void)vv_rename_apply(out, size, line);
        }
    }
    *read = !ferror(file);
    fclose(file);
    return 1;
}

/* Whether a log file belongs to the village currently being played.

   `village` is the header for the current village, as published at the last
   save, and carries its own trailing newline. A file matches when its own
   recovered header is the same text.

   A file with NO header always matches. Those are logs written before the
   header existed, and rotating away from one would strand a player's history
   in an old file and restart their numbering for no reason -- the log is
   still theirs, it simply predates the village being recorded.

   Likewise, when the current village is unknown -- nothing has been saved yet
   in this session -- every file matches. Rotating on "I do not know" would
   start a fresh log on every launch. */
static int log_belongs_to_village(const wchar_t *path, const char *village) {
    char existing[256];
    char current[256];
    size_t length;

    if (village == NULL || village[0] == '\0') {
        return 1;
    }
    if (!read_log_header(path, existing, sizeof existing)) {
        return 1;
    }
    _snprintf_s(current, sizeof current, _TRUNCATE, "%s", village);
    length = strlen(current);
    while (length > 0
           && (current[length - 1] == '\n' || current[length - 1] == '\r')) {
        current[--length] = '\0';
    }
    return strcmp(existing, current) == 0;
}

/* The highest numbered log present, or 0 when the folder holds none.

   ASK THE DIRECTORY, DO NOT PREDICT IT. An earlier version walked until
   it had seen a fixed run of missing numbers, on the reasoning that the
   widest run of holes a reset can leave is bounded by what one village
   owned. That was wrong: a reset deletes one village's files, but gaps
   from SEVERAL reset villages coalesce, so no per-village figure bounds
   them. With a leading gap wider than the bound the selector returned no
   path at all and logging stopped; with an earlier survivor it could
   place a new file inside the gap and split numbering from history it had
   never seen. Found in review.

   One enumeration answers it exactly, which is the same fix the reset
   sweep already uses, and costs a single directory scan rather than
   thousands of probes.

   The name filter is the shape this exporter writes -- the stem, a space,
   a number, ".txt" -- so a hand-made or corrupt name cannot raise the
   ceiling and strand real logs above it. */
static int highest_log_number(const wchar_t *stem,
                              const wchar_t *folder) {
    WIN32_FIND_DATAW found;
    HANDLE search;
    wchar_t filter[MAX_LOG_PATH];
    int stem_len;
    int best = 0;
    if (stem == NULL || folder == NULL) {
        return 0;
    }
    stem_len = lstrlenW(stem);
    if (_snwprintf_s(filter, MAX_LOG_PATH, _TRUNCATE,
                     L"%ls\\%ls *.txt", folder, stem) < 0) {
        return 0;
    }
    search = FindFirstFileW(filter, &found);
    if (search == INVALID_HANDLE_VALUE) {
        return 0;
    }
    do {
        const wchar_t *tail;
        int number = 0;
        int digits = 0;
        if (found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
            continue;
        }
        if (lstrlenW(found.cFileName) <= stem_len + 1) {
            continue;
        }
        tail = found.cFileName + stem_len + 1;
        /* CANONICAL DECIMAL ONLY. The exporter formats the number with
           %d, which never emits a leading zero, so "... Log 04096.txt" is
           not a file this code wrote. Accepting it let one hand-made name
           raise the ceiling to 4096 and reintroduce the per-call probe
           cost this enumeration exists to remove. Found in review. */
        if (*tail == L'0') {
            continue;
        }
        while (*tail >= L'0' && *tail <= L'9') {
            if (digits > 5) {
                break;          /* absurd; not one of ours */
            }
            number = number * 10 + (int)(*tail - L'0');
            ++digits;
            ++tail;
        }
        if (digits == 0 || number < 1 || number > 4096) {
            continue;
        }
        if (lstrcmpiW(tail, L".txt") != 0) {
            continue;
        }
        if (number > best) {
            best = number;
        }
    } while (FindNextFileW(search, &found));
    FindClose(search);
    return best;
}

/* How many of a family's numbered records one folder's logs hold, and the highest number printed
   after the family's marker ("Death 7", "Conception 12"): 0 and 0 for an absent folder. */
static void folder_numbers(const wchar_t *folder, const wchar_t *stem, int family, int *count, int *highest) {
    wchar_t path[MAX_LOG_PATH];
    char line[8192];   /* a log line: a Likes list can run to hundreds of characters, a Custom Island Event's own cause words to 4,095 */
    const char *marker = family_marker(family);
    size_t marker_length = strlen(marker);
    int ceiling, number;
    *count = 0;
    *highest = 0;
    ceiling = highest_log_number(stem, folder);
    for (number = 1; number <= ceiling && number <= 4096; ++number) {
        FILE *file;
        WIN32_FILE_ATTRIBUTE_DATA stat;
        int have_stat;
        int file_count = 0, file_highest = 0;
        struct scan_memo *kept;
        if (_snwprintf_s(path, MAX_LOG_PATH, _TRUNCATE, L"%ls\\%ls %d.txt", folder, stem, number) < 0) {
            continue;
        }
        kept = scan_memo_find(SCAN_FOLDER_NUMBERS, family, path, &stat, &have_stat);
        if (kept != NULL) {
            file_count = kept->first;
            file_highest = kept->second;
        } else {
            file = _wfopen(path, L"rb");
            if (file == NULL) {
                continue;
            }
            while (fgets(line, (int)sizeof(line), file) != NULL) {
                if (strncmp(line, marker, marker_length) == 0) {
                    ++file_count;
                    if (line[marker_length] >= '0' && line[marker_length] <= '9') {
                        long n = strtol(line + marker_length, NULL, 10);
                        if (n > file_highest && n < 0x7FFFFFFEL) {
                            file_highest = (int)n;
                        }
                    }
                }
            }
            if (have_stat && !ferror(file)) {
                scan_memo_keep(SCAN_FOLDER_NUMBERS, family, path, &stat, file_count, file_highest, NULL);
            }
            fclose(file);
        }
        *count += file_count;
        if (file_highest > *highest) {
            *highest = file_highest;
        }
    }
}

/* What the next numbered record of `family` must follow -- "Conception <n>", "Death <n>",
   "Unaccounted <n>", "Island event <n>" are numbered per GAME, a running count across every
   village's files (native/shared/log_slot.h), so with one folder per save slot the number continues
   after every folder of the game: the shared folder older builds wrote (and an older build's
   "Deaths" beside "Deaths and Disappearances"), and every slot's folder.

   `walked` is the count select_family_log_file walked in the folder written into.  Each OTHER
   folder counts with the larger of its record count and the highest number printed in it -- never
   summed across folders: an older and a newer build both kept the same deaths in "Deaths" and
   "Deaths and Disappearances" (Death 1-5 in the old and 1-3 in the new still gives Death 6; old
   1-14 with new 15 gives Death 16; the owner's A New Home, v1.35.66: four records all "Death 15").
   The folder written into adds its own highest number whenever another folder holds records, or it
   is a slot folder (whose every number this build printed); a lone shared folder is numbered by its
   count alone, as it always was. */
static int family_number_floor(const struct game_layout *g, int family, int slot, int walked) {
    wchar_t root[MAX_PATH];
    wchar_t folders[VV_LOG_READ_MAX][MAX_PATH];
    wchar_t written[MAX_PATH];
    wchar_t sub[MAX_PATH];
    const wchar_t *stem = family_stem(g, family);
    int n, i, floor = walked, others = 0, written_highest = 0;
    /* No reserve on `root`: everything built from it below is length-checked. */
    if (stem == NULL || !vv_save_folder_w(root, 0)
        || _snwprintf_s(written, MAX_PATH, _TRUNCATE, L"%ls\\%ls", root, family_folder_in(family, slot, sub)) < 0) {
        return walked;
    }
    /* The folder vv_save_subfolder_w writes (per_save.h): routed with the same room the writer
       keeps (build_family_log_path, select_family_log_file), so both pick the same folder. */
    (void)vv_ps_route_w(written, MAX_PATH - log_file_tail(stem), 0);
    n = vv_log_read_folders_w(root, family_sub(family), family == LOG_DEATHS ? L"Deaths" : NULL, 0,
                              folders, VV_LOG_READ_MAX);
    for (i = 0; i < n; ++i) {
        int count, highest;
        folder_numbers(folders[i], stem, family, &count, &highest);
        if (lstrcmpiW(folders[i], written) == 0) {
            written_highest = highest;
            continue;
        }
        if (count > 0) {
            others = 1;
        }
        if (count > floor) {
            floor = count;
        }
        if (highest > floor) {
            floor = highest;
        }
    }
    if ((others || (slot >= 1 && slot <= VV_LOG_SLOTS)) && written_highest > floor) {
        floor = written_highest;
    }
    return floor;
}

/* Choose the file to append to: the highest-numbered existing file that is not
   yet full, else the next one. Starts at 1 so the first log reads "... 1.txt".

   A file belonging to a DIFFERENT village is treated as full, so the log rolls
   to a new file rather than appending under the previous village's header.
   Codex caught this: the owner keeps several villages per game and switches
   between them, and without the check a conception in the new village would be
   filed under the old village's name and save number. A missing header is a
   cosmetic problem; a record attributed to the wrong village is a wrong record,
   and parentage cannot be recovered afterwards to correct it.

   `existing_records` is the count across EVERY log file, not just the one
   chosen, because it becomes the record's printed number. Counting only the
   chosen file restarted numbering at 1 in each new file, so a village past 256
   births had two records called "Conception 1", two called "Conception 2", and
   nothing to order them by -- which is the one thing a numbered record exists
   to provide. The earlier files are already visited by this loop to find the
   first one that is not full, so accumulating the total costs no extra work.

   Bounded so a corrupt or unwritable directory cannot spin forever; 4096 files
   is far beyond any real playthrough.

   The same selection serves both families (Births and Conceptions, and
   Deaths): `family` picks the folder, the file stem and the record marker the
   files are counted by.  `for_birth` asks for the village's NEWEST existing
   file rather than the next one with room; ensure_parentage_log uses it in
   both families to create a log only when the village has none.
   select_log_file below is the births family's form. */
static int select_family_log_file(
    const struct game_layout *g,
    int family,
    const char *village,
    wchar_t *destination,
    int *existing_records,
    /* A BIRTH DOES NOT ROLL OVER. Births are not counted toward the roll --
       count_records matches only "Conception " -- so a file is full, by that
       count, the instant its 256th conception is written. A birth asking for
       a file at that moment would be handed the NEXT one, landing apart from
       its own conception and ahead of that file's first record. Set for a
       birth, it appends to the file already holding records, which is the one
       its conception went to. Found in review. */
    int for_birth
) {
    int number;
    int total = 0;
    /* For a birth: the newest of this village's files seen so far, and the
       running total at that point. Zero until one is found. */
    int last_match = 0;
    int last_total = 0;
    /* The highest number that exists. A new file goes after it, so the
       printed running total stays monotonic across the whole sequence. */
    int highest = 0;
    /* The highest number the folder actually holds, measured once. The
       walk runs to exactly this, so every hole is crossed and nothing
       above one is missed. */
    int ceiling;
    /* The lowest number with no file. Only used when the folder holds
       NOTHING at all, so a fresh installation still gets file 1. */
    int first_free = 0;
    wchar_t folder[MAX_PATH];
    wchar_t sub[MAX_PATH];
    wchar_t walk_prefix[MAX_LOG_PATH];
    /* ONE FOLDER PER SAVE SLOT (native/shared/log_slot.h): the record goes into the folder of the
       slot its village header names, never a slot read at another moment.  No village named (no
       publisher installed): the shared folder, as before. */
    int slot = vv_log_header_slot(village);

    *existing_records = 0;
    /* MIGRATE BEFORE MEASURING.

       build_log_path performs the retired-folder migration on its first
       call. Measuring the ceiling before that ran meant an upgrading
       player -- new folder empty, legacy folder full of logs -- recorded
       ceiling 0, and the walk then examined only the single file the
       migration had just moved into place. A birth went there even when
       its conception was in a later file, and a conception after a full
       or foreign file 1 took file 2 without checking its header or
       fullness. Found in review.

       One throwaway call does the migration, so the enumeration below
       sees the folder as it will actually be. */
    if (!build_family_log_path(g, family, slot, 1, destination)) {
        return 0;
    }
    /* The same exact room build_family_log_path keeps, so the folder is the one it just made. */
    if (!vv_save_subfolder_w(folder, family_folder_in(family, slot, sub), log_file_tail(family_stem(g, family)))) {
        return 0;
    }
    ceiling = highest_log_number(family_stem(g, family), folder);
    /* Every file of the walk is "<folder>\<stem> <n>.txt" in the folder the
       call above has just made sure of (build_family_log_path's own form), so
       the walk only changes the number: the folder is not looked up, and its
       components created again, once per file (v1.35.70: that alone cost
       more per record with every file the log had rolled into).  The path is
       refused at the same length build_family_log_path refuses it. */
    {
        size_t length = wcslen(destination);
        if (length < 6 || wcscmp(destination + length - 6, L" 1.txt") != 0) {
            return 0;               /* not the form this walk can renumber */
        }
        destination[length - 6] = L'\0';
        wcsncpy_s(walk_prefix, MAX_LOG_PATH, destination, _TRUNCATE);
    }
    for (number = 1; number <= ceiling + 1 && number <= 4096; ++number) {
        int records;
        if (_snwprintf_s(destination, MAX_LOG_PATH, _TRUNCATE, L"%ls %d.txt", walk_prefix, number) < 0) {
            return 0;
        }
        if (GetFileAttributesW(destination) == INVALID_FILE_ATTRIBUTES) {
            /* A HOLE IS NOT THE END OF THE WALK.

               The reset deletes only the erased village's numbered logs, so
               it leaves gaps between files other villages still own: delete
               A's 1 and 3 while B keeps 2 and 4. Since the reset started
               enumerating the folder rather than stopping at the first
               absence, it makes those holes reliably.

               Ending the walk here meant village B never saw file 4: its
               cumulative conception count restarted, and a birth took file 2
               as the newest and landed apart from its own conception. Found
               in review, as a consequence of the enumeration fix.

               So skip the hole and keep walking, as far as the ceiling
               highest_log_number measured. An earlier version instead
               stopped after a fixed run of misses, assuming the widest gap
               a reset leaves is bounded by what one village owned; gaps
               from SEVERAL reset villages coalesce, so no per-village
               figure bounds them, and a leading gap wider than the bound
               made this return no path and stop logging. Found in review.
               Enumerating once removes the guess entirely.

               A NEW file still goes after the highest that exists, never
               into a hole: see the tail of this function. */
            if (first_free == 0) {
                first_free = number;
            }
            continue;
        }
        highest = number;       /* the newest file that exists, for the tail */
        records = count_family_records(destination, family);
        total += records;
        if (!log_belongs_to_village(destination, village)) {
            /* Another village's log. Keep walking so this one is never
               appended to, and so `total` still counts it -- the record
               number is a running total across the whole game's logs, and
               skipping these would restart numbering partway through. */
            continue;
        }
        if (for_birth) {
            /* A birth NEVER rolls over and never stops early. It belongs in
               the file its own conception went to, which is this village's
               NEWEST file -- so keep walking and remember the latest match
               rather than taking the first one that has records.

               Stopping at the first non-empty file put every birth after the
               first rollover back into file 1, apart from its conception and
               growing that file without bound. Found in review, after an
               earlier attempt at this very fix introduced it. */
            last_match = number;
            last_total = total;
            continue;
        }
        if (records < RECORDS_PER_FILE) {
            /* Hand the count back rather than making the caller re-derive it.
               Counting again after opening the file for append would rescan
               the whole log on every single birth, and would do it through a
               second handle on a file this call already holds open.

               `total` already includes this file's own records, so it is the
               number of conceptions logged so far and the next one is
               total + 1. */
            *existing_records = family_number_floor(g, family, slot, total);
            return 1;
        }
    }

    /* The whole range was walked without finding room.

       A birth belongs in this village's newest file wherever that is, even
       when later numbers belong to other villages. */
    if (for_birth && last_match != 0) {
        if (!build_family_log_path(g, family, slot, last_match, destination)) {
            return 0;
        }
        *existing_records = last_total;
        return 1;
    }
    /* Otherwise a new file goes AFTER everything that exists, never into a
       hole an earlier reset left.

       The printed conception number is `existing_records + 1`, a running
       total across every file in order, so dropping a new file into a hole
       below a file that already holds later records would number records out
       of order. Numbering past the highest existing file keeps the sequence
       monotonic; the cost is that a reset's holes are not reused, which is
       only a gap in file NAMES and costs nothing. */
    if (highest != 0 && highest < 4096) {
        if (!build_family_log_path(g, family, slot, highest + 1, destination)) {
            return 0;
        }
        *existing_records = family_number_floor(g, family, slot, total);
        return 1;
    }
    /* NOTHING EXISTS AT ALL: a fresh installation, or the folder after
       resetting the only village. The first log is file 1, and returning
       failure here meant it could never be created -- the feature simply
       did not work for a new player. Found in review. */
    if (first_free != 0) {
        if (!build_family_log_path(g, family, slot, first_free, destination)) {
            return 0;
        }
        *existing_records = family_number_floor(g, family, slot, 0);
        return 1;
    }
    return 0;
}

/* The Births and Conceptions log's file: the form every births-family caller
   and the on-disk harnesses use. */
VV_PARENTAGE_STATIC int select_log_file(
    const struct game_layout *g,
    const char *village,
    wchar_t *destination,
    int *existing_records,
    int for_birth
) {
    return select_family_log_file(g, LOG_BIRTHS, village, destination,
                                  existing_records, for_birth);
}

/* Append one conception record.

   `records`  the villager record array base (edi at the hook site).
   `mother`   the mother's record (esi at the hook site).

   The father's id and the litter size are read from the mother's own record
   rather than passed in, because the hook sits at the routine's two SUCCESS
   TAILS -- after the engine has written record+0x35C -- rather than at its
   head. At the head neither is knowable: the litter size has not been chosen,
   and the conception may still be rejected by the capacity predicate.

   Returns 1 when a record was written, 0 otherwise. The caller ignores the
   result -- a failed log must never disturb the game. */
/* Is this layout row self-consistent enough to read a record with?

   The `supported` flag alone is not enough. While every later game is left at
   { 0 } the flag is the only thing that matters, but the moment a row is filled
   in, a single mistyped constant is all that stands between a typo and a
   permanently wrong parentage record -- and a wrong record cannot be corrected
   later, because parentage is not recoverable from the child.

   The specific hazards, each checked below:

     * a zero stride reaches `span % g->stride` and divides by zero;
     * a nonpositive slot count makes the array bound meaningless, so any
       pointer at or above `records` passes the boundary test;
     * a null log_name is passed straight to _snwprintf_s;
     * a field offset at or beyond the stride reads the NEXT villager's record,
       which produces plausible, wrong, and completely undetectable output.

   Every field is checked against the stride with its own width, so a four-byte
   read at stride-2 is rejected rather than straddling the record boundary. */
/* What a record prints for one preference array: every filled entry, ", "
   between them (preference_list_text), or "(none)" when every slot is empty.
   Printed rather than omitted so every record has the same shape.
   `out_size` is at least 7. */
static void preference_text(
    const struct game_layout *g,
    const unsigned char *record,
    unsigned int base,
    char *out,
    size_t out_size
) {
    if (record == NULL || g->likes == 0u
        || !preference_list_text(record, base, g->preference_slots,
                                 g->preference_list, out, out_size)) {
        memcpy(out, "(none)", 7);
    }
}

/* The child's Skills block for a birth record, as a single ready-to-print
   string, or empty when there is nothing to print.

   Rendered exactly as the population exporter renders it -- same "  Skills:"
   header, same "    %-10s %d" row -- because the two companions describe the
   same villager and a reader comparing a birth against the roster should not
   have to notice that one of them formats differently.

   The value is truncated to an integer in both, including for the float
   games: VV4 and VV5 store the same 0..100 scale as the rest, so printing
   88.000000 in two games and 88 in three would be a difference in the log
   that is not a difference in the village.

   Empty on a NULL record or an unestablished table, rather than a header with
   nothing under it. */
static void skill_text(
    const struct game_layout *g,
    const unsigned char *record,
    char *out,
    size_t out_size
) {
    unsigned int skill;
    size_t used;
    out[0] = '\0';
    if (record == NULL || g->skill_count == 0u || g->skill_names == NULL) {
        return;
    }
    if (_snprintf(out, out_size, "  Skills:\n") < 0) {
        out[0] = '\0';
        return;
    }
    out[out_size - 1] = '\0';
    used = strlen(out);
    for (skill = 0; skill < g->skill_count; ++skill) {
        const unsigned char *field = record + g->skills + skill * 4u;
        int value = g->skills_are_float
            ? (int)*(const float *)field
            : *(const int *)field;
        int n = _snprintf(out + used, out_size - used, "    %-10s %d\n",
                          g->skill_names[skill], value);
        if (n < 0) {
            /* Out of room: drop the whole block rather than emit a truncated
               row that would read as a real skill value. */
            out[0] = '\0';
            return;
        }
        used += (size_t)n;
        out[out_size - 1] = '\0';
    }
}

static int layout_is_usable(const struct game_layout *g) {
    static const unsigned int WORD = 4;
    unsigned int stride;

    if (g == NULL || !g->supported) {
        return 0;
    }
    if (g->stride == 0 || g->slots <= 0 || g->log_name == NULL) {
        return 0;
    }
    /* The first record does not always sit at the array base. VV4's accessor
       sub_466040 computes `lea eax, [eax + ecx + 0x44]` after multiplying the
       index by the stride, so record zero is 0x44 bytes in. Without that bias
       the boundary check below would reject every VV4 and VV5 pointer -- the
       span would never be an exact multiple of the stride -- and the feature
       would silently log nothing at all. */
    if (g->record_base >= g->stride) {
        return 0;
    }
    if (g->name_capacity == 0 || g->name_capacity + 1 > MAX_NAME_BYTES) {
        return 0;
    }
    stride = g->stride;

    /* One-byte field. */
    if (g->active >= stride) {
        return 0;
    }
    /* Four-byte fields: the LAST byte read must still be inside the record. */
    if (g->age + WORD > stride) return 0;
    if (g->head + WORD > stride) return 0;
    if (g->body + WORD > stride) return 0;
    /* The preference arrays: every slot read must sit inside the record, and
       a row that names one of the pair must name all of it. */
    if (g->likes != 0u || g->dislikes != 0u) {
        if (g->likes == 0u || g->dislikes == 0u || g->preference_slots == 0u
            || g->preference_list == NULL) {
            return 0;
        }
        if (g->likes + g->preference_slots * WORD > stride) return 0;
        if (g->dislikes + g->preference_slots * WORD > stride) return 0;
    }
    /* The child's skills on a birth record. A row that names the array must
       name all of it, and every element read must sit inside the record --
       both i32 and float are four bytes wide, so one bound covers each. A
       zero offset means the game's table is not established, and then no
       Skills block is printed rather than a guessed offset's contents. */
    if (g->skills != 0u || g->skill_count != 0u) {
        if (g->skills == 0u || g->skill_count == 0u
            || g->skill_names == NULL) {
            return 0;
        }
        if (g->skill_count > MAX_SKILLS) return 0;
        if (g->skills + g->skill_count * WORD > stride) return 0;
    }
    /* The villager-id field is only read when a game records the father BY ID
       and his record has to be found by scanning for it. VV2, VV3, VV4 and VV5
       record the father's name instead and have no proven id field at all, so
       requiring one there would mean inventing an offset -- exactly what the
       unsupported-by-default design exists to prevent. */
    if (g->father_kind == FATHER_BY_ID && g->id + WORD > stride) {
        return 0;
    }
    /* The father's copied traits are read from the MOTHER's record, so they are
       bounded by the same stride as every other field here. Zero means the game
       copies nothing and nothing is read, which is why the guard is conditional
       rather than unconditional -- an unconditional `0 + WORD > stride` would
       pass anyway, but stating the condition keeps the "0 means absent" rule in
       one shape everywhere it appears. */
    if (g->father_head_copy != 0 && g->father_head_copy + WORD > stride) {
        return 0;
    }
    if (g->father_body_copy != 0 && g->father_body_copy + WORD > stride) {
        return 0;
    }
    if (g->father_kind == FATHER_NOT_RECORDED
            || g->father_kind == FATHER_BY_CAPTURE) {
        /* Nothing to validate: neither kind reads a father field out of the
           mother's record, so `father` is unused and its offset means nothing.
           FATHER_BY_CAPTURE reads his own record instead, and that pointer is
           validated at use against the record array -- stride alignment, slot
           range, active flag, and not-the-mother -- which is a stronger check
           than any offset arithmetic here could be. */
        (void)0;
    } else if (g->father_kind == FATHER_BY_ID) {
        if (g->father + WORD > stride) return 0;
    } else if (g->father_kind == FATHER_BY_NAME) {
        /* The stored key is read at its OWN width, which is not always the
           villager's own name width -- see father_key_capacity. It must fit
           whole either way. */
        if (g->father + father_key_width(g) > stride) return 0;
    } else {
        return 0;
    }
    if (g->litter + WORD > stride) return 0;
    /* The whole name buffer must fit. */
    if (g->name + g->name_capacity > stride) {
        return 0;
    }
    return 1;
}

/* Resolve a villager to his record by NAME, for the games that store a father's
   name rather than an id.

   VV2 through VV5 copy the father's name into the mother's record and keep no
   id at all -- in VV2 it arrives at the conception site as a formatted string
   argument, not a record pointer, so there is nothing to capture at the hook.
   Without a lookup his age, head and body would be printed as zeros while the
   feature advertises them, which is worse than useless: a reader cannot tell a
   genuine zero from a missing one.

   The name is not guaranteed unique -- two living villagers may share one --
   so an ambiguous match resolves to NULL rather than to a guess. Reporting no
   values is honest; reporting the wrong father's values is not, and a
   parentage record is permanent with no second source to correct it from.

   Returns NULL when the name matches no active record, which happens
   legitimately if the father died between conception and this call. */
static const unsigned char *find_record_by_name(
    const struct game_layout *g,
    const unsigned char *records,
    const char *name
) {
    const unsigned char *found = NULL;
    int slot;

    if (records == NULL || name == NULL || name[0] == '\0') {
        return NULL;
    }
    for (slot = 0; slot < g->slots; ++slot) {
        const unsigned char *record =
            records + g->record_base + (size_t)slot * g->stride;
        char candidate[MAX_NAME_BYTES];

        if (*(const unsigned char *)(record + g->active) != 1 || vv_lookalike(g->stride, record)) {
            continue;
        }
        /* The candidate is read at the KEY's width, not its own, because that
           is what the stored key can possibly contain. Where a game writes the
           key with fewer bytes than a villager's name field holds -- VV3, VV4
           and VV5 write 0x18 into a 0x19 field -- reading the candidate at
           0x19 and the key at 0x18 makes every 24-character name mismatch.

           Comparing at the key's width is the strongest test the data
           supports rather than a concession: the key IS a prefix of the real
           name. Two villagers differing only past that width are then
           indistinguishable from the key alone, which is precisely the case
           the ambiguity guard below resolves to NULL instead of guessing. */
        copy_name_field(record + g->name, candidate, sizeof(candidate),
                        father_key_width(g));
        if (strcmp(candidate, name) != 0) {
            continue;
        }
        if (found != NULL) {
            /* Two active villagers share this name; neither can be shown to be
               the father, so record none of his values rather than one of
               theirs. */
            return NULL;
        }
        found = record;
    }
    return found;
}

/* Is this pointer one of the array's own record slots?

   The caller hands a record pointer straight from a register, so it is checked
   rather than trusted: it must sit inside the array, land exactly on a record
   boundary once the base bias is removed, and be within the slot count. The
   same test serves the mother and the father, which is the point of factoring
   it out -- a second copy that drifted would be a silent wrong-record read,
   and parentage cannot be recovered from the child afterwards. */
static int is_record_slot(
    const struct game_layout *g,
    const unsigned char *records,
    const unsigned char *record
) {
    size_t span;

    if (records == NULL || record == NULL || record < records) {
        return 0;
    }
    span = (size_t)(record - records);
    if (span < g->record_base) {
        return 0;
    }
    span -= g->record_base;
    if (span % g->stride != 0) {
        return 0;
    }
    if (span / g->stride >= (size_t)g->slots) {
        return 0;
    }
    return 1;
}

/* ---- Records written before the village's first save ---------------------

   The village header is published by the statistics companion, which sits on
   the game's save call -- the only place the village name and slot both exist.
   Until a village has been saved once in this process, nothing is published.

   Two defects came out of writing records in that window, both seen in the
   owner's first v1.35.27 tribes:

   1. A record written then created the log WITHOUT a header, and the header is
      only ever written into an empty file, so that log never got one. VV1's
      and VV3's logs both opened on "Conception 1". A headerless log is also
      attributed to every village by log_belongs_to_village, so a later village
      or Start Over could append to it or sweep it.

   2. VV3 logged seven conceptions between fourteen villagers who are in
      neither of that tribe's saves. Only the two hooked callers reach VV3's
      conception routine, so those villagers were real records in the game's
      table when it ran, and gone by the first save. The game simulates
      villagers before the player's tribe exists (VV5's own ldwLog names two
      who never joined the tribe), and those are what was logged.

   Both are the same window, so one mechanism closes both. While no village is
   known, a finished record is HELD here instead of being written. At the next
   point the village is known -- the first save (EnsureParentageLog, called by
   the population exporter after every save) or the next record written after
   it -- the held records are written in order, under the header, numbered as
   if they had been written live.

   EVERY HELD RECORD IS KEPT. The owner: "no one should be dropped. nothing
   should be dropped." Held records are written, in order, at the next save,
   under that save's village -- including a record written while the game's
   pre-tribe simulation was loaded, or from a tribe that was never saved
   before Start Over; those land in the next saved village's log.

   Earlier versions dropped a held record whose villager or tribe no longer
   matched at the save. Every such test proved wrong in play, because no
   villager field is fixed for life:

     names            the player can rename a villager
     age              goes DOWN through island events, the Gong of Wonder and
                      Origins upgrades
     head, body       change through Origins' Change Appearance
     likes, dislikes  change as a villager grows
     skills           grow; and villagers die, freeing their slots

   (All of that is ordinary game behaviour, per the owner, and one villager
   can have their name, head and body all changed.) v1.35.28 compared one
   villager's fields and so DROPPED A REAL BIRTH: in the owner's VV3 tribe a
   Time Warp with no save delivered Epeli, who took up a like before the save.

   The records are held only while no save can vouch for the loaded tribe, and
   the queue grows as needed rather than refusing a record past a limit.

   A HELD RECORD FROM OTHER VILLAGERS IS LABELLED, NOT DROPPED. The owner asked
   for records the tribe cannot vouch for to be told apart. When a record is
   held, the villager table is snapshotted; at the save, if hardly anyone in
   that snapshot is still in their slot (the loose rule below: not even a
   quarter keep any one of name, looks or parents), the record is written with
   a closing "Note:" line. That is the game's pre-tribe simulation, or a tribe
   left unsaved by Start Over. The loose rule is deliberate: renaming and
   restyling every founder must not label the tribe's own records, and the
   price -- a rare simulated record matching by chance and going unlabelled --
   costs nothing but the label.
   A record still held when the process exits was never followed by a save;
   writing it from DllMain at exit could hang the game's shutdown, so it is
   not attempted.

   WITHOUT A PUBLISHER, NOTHING IS HELD. A player who unticks Village
   Statistics has no publisher at all, and holding would lose every record.
   The patcher deletes a feature's companion DLLs when the feature is removed,
   so the statistics DLL's presence next to the executable is the test. With
   it absent, records are written immediately and unlabelled, as before.

   CAUSE OF DEATH NAMES THE VILLAGE TOO. Codex (#504 review): with Cause of
   Death and this log ticked but Village Statistics not, nothing published
   the village, so the Deaths and Unaccounted Villagers records -- which
   that patch promises are headed with the village and created at its first
   save -- were written unlabelled into files every village then shared, and
   Start Over could not tell which to delete. "VVFP Cause of Death.dll"
   already sits on the game's save call (it reconciles the roster there), so
   at every save it hands this DLL the save buffer and slot
   (PublishVillageAtSave below), which publishes the same header the
   statistics companion would and creates the logs. Its presence beside the
   executable therefore counts as a publisher as well -- unless it is loaded
   and reports that its hooks were refused, in which case it will never name
   a village and records are written at once, as with no publisher. */

/* One rendered record: 13 short lines, a skills block of at most 512, and up to four
   likes / dislikes lists of PREFERENCE_TEXT_MAX each (a Conception names both parents'). */
/* (+ 4096: a Death record's "Cause of death:" may be a Custom Island Event's own words, up to 4,095 characters with
   Scrolling Popups -- the owner, 2026-11-17; "VVFP Cause of Death.dll" cod_cie_words.inc CW_WORDS.) */
#define RECORD_TEXT_MAX (2048 + 4 * PREFERENCE_TEXT_MAX + 4096)

/* The game's own current save slot (its save manager's field; see game_slot_now below), and
   whether that save manager can be read at all. */
static int game_slot_now(int game_id);
static int game_has_save_manager(int game_id);

struct pending_record {
    int game_id;
    int kind;
    int tribe;          /* index into held_tribes; -1 = not snapshotted */
    /* The slot the game had loaded when the record was made (game_slot_now), 0 when it had none
       (the pre-tribe simulation, before the save manager exists).  A held record is written to
       ITS OWN save's log: at a save of another slot it stays held (the owner, 2026-10-31). */
    int slot;
    char *text;
    int open_entry;     /* a branching Custom Island Event's one entry: its index in event_entries + 1, else 0 */
    /* A Conception made by the game's conception routine: the carrier's record, as the routine handed it over
       (NULL for every other record), for conception_not_kept. */
    const unsigned char *mother;
    /* A Birth written at the delivery: the child's record, as the birth splice handed it over (NULL for
       every other record), for birth_not_kept. */
    const unsigned char *child;
};

/* The carrier's record of the Conception being emitted right now (WriteParentageRecordWithFather sets it around
   its emit_record), so hold_record can keep it with the held record. */
static const unsigned char *g_conception_mother;
/* ...and the child's record of the Birth being emitted right now (WriteParentageBirthLitter). */
static const unsigned char *g_birth_child;

static struct pending_record *pending;
static int pending_count;
static int pending_capacity;
static int publisher_state;         /* 0 unknown, 1 present, -1 absent */

static int deaths_recorder_present(void);

static int statistics_publisher_present(void) {
    if (publisher_state != 0) {
        return publisher_state == 1;
    }
    publisher_state = vvfp_patcher_file_exists("VVFP Statistics Export.dll") ? 1 : -1;
    return publisher_state == 1;
}

/* Whether "VVFP Cause of Death.dll" will name the village at each save (see
   above). It says itself: 1 installed, 0 not installed yet, -1 refused. A
   refusal is final. "VVFP Startup.dll" installs it at game start, before
   any village loads; 0 is seen only when that did not happen (the startup
   loader's file is missing), and the Origins companion then installs it
   once a village is shown, after the load-time catch-up, so records wait
   for it.

   Asked before the companion has loaded it, this DLL loads it -- by full
   path from the executable's folder, as the companion does, never from
   DllMain -- rather than assume it will load. Codex (#512 review): a
   shipped file that cannot load, or that lacks the exports, will never name
   a village, and treating it as a publisher held every record until exit,
   where it was lost. Either is final, like a refusal. Loading it early runs
   nothing but its DllMain; the companion's own load later shares the
   module. */
typedef int (__stdcall *cause_names_village_t)(void);
typedef int (__stdcall *cause_arm_save_t)(int game);

static int cause_state;               /* 0 undecided, -1 never */

static int cause_of_death_publishes(int game_id) {
    static cause_names_village_t names;
    static cause_arm_save_t arm_save;
    int state;
    HMODULE module;

    if (cause_state != 0) {
        return 0;
    }
    if (!deaths_recorder_present()) {
        cause_state = -1;
        return 0;
    }
    if (names == NULL) {
        module = vvfp_patcher_dll("VVFP Cause of Death.dll");
        if (module == NULL
            || GetProcAddress(module, "VvfpCauseInstall") == NULL) {
            cause_state = -1;
            return 0;
        }
        names = (cause_names_village_t)GetProcAddress(module, "VvfpCauseNamesVillage");
        arm_save = (cause_arm_save_t)GetProcAddress(module, "VvfpCauseArmSave");
        if (names == NULL || arm_save == NULL) {
            cause_state = -1;
            return 0;
        }
    }
    state = names();
    if (state == -1) {
        cause_state = -1;
        return 0;
    }
    /* Not installed yet (no install at game start): a save may come before
       the install (The Secret City's Origins companion installs it only
       when a villager is first drawn), so its save
       hook is armed now, to name the village at that save (#512 review).
       A hook that cannot be armed can never name it: records go out now. */
    if (state == 0 && game_id >= GAME_VV1 && game_id <= GAME_VV5 && !arm_save(game_id)) {
        cause_state = -1;
        return 0;
    }
    return 1;
}

/* Whether anything will publish the village: the statistics companion, or
   Cause of Death's own save hook. */
static int village_publisher_present(int game_id) {
    return statistics_publisher_present() || cause_of_death_publishes(game_id);
}

/* Whether `size` bytes at `p` can be read without faulting. A held record's
   villager may belong to a table the game has since freed, so it is checked
   before it is re-read rather than trusted. */
static int memory_is_readable(const void *p, size_t size) {
    MEMORY_BASIC_INFORMATION info;
    const unsigned char *at = (const unsigned char *)p;
    const unsigned char *end = at + size;
    const DWORD readable = PAGE_READONLY | PAGE_READWRITE | PAGE_WRITECOPY
        | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;

    if (p == NULL || end < at) {
        return 0;
    }
    while (at < end) {
        if (VirtualQuery(at, &info, sizeof info) == 0
            || info.State != MEM_COMMIT
            || (info.Protect & (PAGE_GUARD | PAGE_NOACCESS)) != 0
            || (info.Protect & readable) == 0) {
            return 0;
        }
        at = (const unsigned char *)info.BaseAddress + info.RegionSize;
    }
    return 1;
}

/* ---- The tribe as a whole -------------------------------------------------- */

/* Where each game keeps its villager table, from the executable's base: the
   same addresses the population exporter reads (VV1 and VV2 hold a pointer to
   a lazily built table, VV3-VV5 the table itself). */
static const struct { unsigned int rva; int is_pointer; } VILLAGER_TABLE[6] = {
    { 0, 0 }, { 0x8B614u, 1 }, { 0x99F24u, 1 }, { 0x19E110u, 0 },
    { 0x10E568u, 0 }, { 0x154148u, 0 },
};

/* VV3's, VV4's and VV5's table RVA as the executable names it (see
   vv3_villager_table.h, vv4_villager_table.h and vv5_villager_table.h). */
static unsigned int villager_table_rva(int game_id) {
    unsigned int table = VILLAGER_TABLE[game_id].rva, slots;
    if (game_id == GAME_VV3) {
        vv3_villager_table((const unsigned char *)GetModuleHandleW(NULL), &table, &slots);
    } else if (game_id == GAME_VV4) {
        vv4_villager_table((const unsigned char *)GetModuleHandleW(NULL), &table, &slots);
    } else if (game_id == GAME_VV5) {
        vv5_villager_table((const unsigned char *)GetModuleHandleW(NULL), &table, &slots);
    }
    return table;
}

#define TRIBE_SLOTS 256
#define TRIBES_HELD 8

struct tribe_member {
    int slot;
    char name[MAX_NAME_BYTES];
    int head;
    int body;
    char father_of[MAX_NAME_BYTES];   /* the villager's own parents; empty in VV1 */
    char mother_of[MAX_NAME_BYTES];
    /* A fingerprint of the likes and dislikes arrays, and whether there is
       anything in them. The player cannot edit preferences, so for a founder
       -- no parents on record -- renamed AND restyled before the first save,
       they are what is left to recognise. They do change as villagers grow,
       so they count only toward the label (TRIBE_LOOSE). Codex, #452. */
    unsigned int preferences;
    int has_preferences;
};

struct tribe {
    int game;
    int count;
    struct tribe_member member[TRIBE_SLOTS];
};

static struct tribe *held_tribes;       /* the tables held records were written from */
static int held_tribe_count;
static struct tribe *saved_tribe;       /* the tribe at the last save */
static int saved_valid;
static struct tribe *scratch_tribe;
static const unsigned char *last_table[6];

static const unsigned char *villager_table(int game_id);

/* Every name the save's villager table holds now, for vv_name_same (rule: a log name a villager really
   has is never another's mask). */
static void vv_note_save_names(int game_id);

static const unsigned char *villager_table(int game_id) {
    const unsigned char *module;
    const unsigned char *table;

    if (last_table[game_id] != NULL) {
        return last_table[game_id];
    }
    module = (const unsigned char *)GetModuleHandleW(NULL);
    if (module == NULL || VILLAGER_TABLE[game_id].rva == 0u) {
        return NULL;
    }
    table = module + villager_table_rva(game_id);
    if (VILLAGER_TABLE[game_id].is_pointer) {
        if (!memory_is_readable(table, sizeof(void *))) {
            return NULL;
        }
        table = *(const unsigned char *const *)table;
    }
    return table;
}

/* Snapshot the tribe in `records` (or where the game keeps it). */
static int take_tribe(int game_id, const unsigned char *records, struct tribe *out) {
    const struct game_layout *g = layout_of(game_id);
    unsigned int slot;

    out->game = game_id;
    out->count = 0;
    if (records == NULL) {
        records = villager_table(game_id);
    }
    if (records == NULL
        || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
        return 0;
    }
    last_table[game_id] = records;
    for (slot = 0; slot < g->slots && slot < TRIBE_SLOTS; ++slot) {
        const unsigned char *record = records + g->record_base + slot * g->stride;
        struct tribe_member *m;
        if (*(const unsigned char *)(record + g->active) != 1 || vv_lookalike(g->stride, record)) {
            continue;
        }
        m = &out->member[out->count++];
        m->slot = (int)slot;
        copy_villager_name(g, record, m->name, sizeof(m->name));
        m->head = *(const int *)(record + g->head);
        m->body = *(const int *)(record + g->body);
        m->father_of[0] = '\0';
        m->mother_of[0] = '\0';
        m->preferences = 2166136261u;
        m->has_preferences = 0;
        if (g->likes != 0u && g->dislikes != 0u && g->preference_slots != 0u) {
            unsigned int k;
            for (k = 0; k < 2u * g->preference_slots; ++k) {
                unsigned int base = k < g->preference_slots ? g->likes : g->dislikes;
                int value = *(const int *)(record + base
                                           + (k % g->preference_slots) * 4u);
                if (value < 0) {
                    value = -1;           /* every empty slot alike */
                } else {
                    m->has_preferences = 1;
                }
                m->preferences = (m->preferences ^ (unsigned int)value) * 16777619u;
            }
        }
        /* An empty parent field stays EMPTY here. copy_name_field renders
           it as its "(unnamed)" placeholder, which made every founder "share
           parents" with every other founder and with the pre-tribe
           simulation's villagers. */
        if (g->parent_father_name != 0u && record[g->parent_father_name] != 0) {
            copy_name_field(record + g->parent_father_name, m->father_of,
                            sizeof(m->father_of), g->parent_name_capacity);
        }
        if (g->parent_mother_name != 0u && record[g->parent_mother_name] != 0) {
            copy_name_field(record + g->parent_mother_name, m->mother_of,
                            sizeof(m->mother_of), g->parent_name_capacity);
        }
    }
    return 1;
}

/* How many of name, looks and own parents -- and, for LOOSE only, likes and
   dislikes -- must still match for a villager to count. STRICT decides whether a record may go straight under the last
   saved header (a wrong yes would misfile it). LOOSE decides only the label
   (a wrong no would label the tribe's own record). */
#define TRIBE_STRICT 2
#define TRIBE_LOOSE  1

/* A villager still counts when at least `needed` of name, looks and own
   parents are unchanged (TRIBE_STRICT or TRIBE_LOOSE, below). Parents count
   only for a villager who has them on record: founders, and everyone in VV1,
   have none. */
static int still_counts(const struct tribe_member *then, const struct tribe_member *now,
                        int needed) {
    int same = 0;
    if (strcmp(then->name, now->name) == 0) {
        ++same;
    }
    if (then->head == now->head && then->body == now->body) {
        ++same;
    }
    if ((then->father_of[0] != '\0' || then->mother_of[0] != '\0')
        && strcmp(then->father_of, now->father_of) == 0
        && strcmp(then->mother_of, now->mother_of) == 0) {
        ++same;
    }
    if (needed <= TRIBE_LOOSE && then->has_preferences && now->has_preferences
        && then->preferences == now->preferences) {
        ++same;
    }
    return same >= needed;
}

/* Whether `now` is still the tribe `then` was: at least a quarter of then's
   villagers, and at least one, still count in the same slots -- or in the
   slot a reload puts them in.  Every game saves its occupied records packed
   and loads them into records 0, 1, 2, ..., so after a death and a reload
   within the session each villager behind it is at its RANK among then's
   members (they are taken in record order), not its old record; compared by
   record alone the tribe looked replaced, and its records were held to the
   next save.

   Each villager on screen counts for ONE recorded member at most (Codex,
   #516): a record can be one member's old slot and another member's rank,
   and two lookalikes recorded at both would let one villager count twice --
   enough, in a tribe of eight, for a replaced tribe to pass as the saved
   one and have its records filed under the old village's header. */
static int same_tribe(const struct tribe *then, const struct tribe *now, int needed) {
    static int at[TRIBE_SLOTS];
    static unsigned char used[TRIBE_SLOTS];
    int i;
    int counted = 0;

    if (then->game != now->game || then->count == 0) {
        return 0;
    }
    for (i = 0; i < TRIBE_SLOTS; ++i) {
        at[i] = -1;
        used[i] = 0;
    }
    for (i = 0; i < now->count; ++i) {
        at[now->member[i].slot] = i;
    }
    for (i = 0; i < then->count; ++i) {
        int here = at[then->member[i].slot];
        int reloaded = at[i];
        /* A record taken at its slot cannot have been taken before: only a
           member of lower rank could have, and its rank is its index -- so
           only the rank match needs the check. */
        if (here >= 0 && still_counts(&then->member[i], &now->member[here], needed)) {
            used[here] = 1;
            ++counted;
        } else if (reloaded >= 0 && !used[reloaded]
                   && still_counts(&then->member[i], &now->member[reloaded], needed)) {
            used[reloaded] = 1;
            ++counted;
        }
    }
    return counted >= 1 && counted * 4 >= then->count;
}

static int tribes_ready(void) {
    if (saved_tribe == NULL) {
        held_tribes = (struct tribe *)calloc(TRIBES_HELD, sizeof(*held_tribes));
        saved_tribe = (struct tribe *)calloc(1, sizeof(*saved_tribe));
        scratch_tribe = (struct tribe *)calloc(1, sizeof(*scratch_tribe));
    }
    return held_tribes != NULL && saved_tribe != NULL && scratch_tribe != NULL;
}

/* The table a record held now was written from: the last snapshot if the
   table still holds it, else a new one. -1 when it cannot be read or eight
   tables are already held; such a record is simply written unlabelled. */
static int current_tribe_index(int game_id, const unsigned char *records) {
    if (!tribes_ready() || !take_tribe(game_id, records, scratch_tribe)) {
        return -1;
    }
    if (held_tribe_count > 0
        && same_tribe(&held_tribes[held_tribe_count - 1], scratch_tribe, TRIBE_STRICT)) {
        return held_tribe_count - 1;
    }
    if (held_tribe_count >= TRIBES_HELD) {
        return -1;
    }
    memcpy(&held_tribes[held_tribe_count], scratch_tribe, sizeof(*scratch_tribe));
    return held_tribe_count++;
}

/* ---- Which tribe is loaded ------------------------------------------------

   Codex (#449 review, P1): the published village header outlives the tribe it
   names. After Start Over, or after leaving a tribe for the menu and starting
   or loading another, vv_village_recall still returns the LAST SAVED tribe's
   header until the new one is saved. So a record is written straight under the
   recalled header only while the table is still the tribe of the last save --
   same_tribe above, against a snapshot taken at every save from the table the
   population exporter hands over (EnsureParentageLogForVillage). Otherwise it
   is held, and written at the next save.

   This decides only WHEN and WHERE a record is written, never WHETHER. A
   wrong "not the same tribe" -- say every founder renamed and restyled --
   only holds the record until the next save, which files it under the right
   village. A wrong "the same" would file it in the old tribe's log, so the
   stricter two-of-three rule is the safe direction here. */

static void remember_saved_tribe(int game_id, const unsigned char *records) {
    saved_valid = tribes_ready() && take_tribe(game_id, records, saved_tribe)
        && saved_tribe->count > 0;
}

static int saved_tribe_still_loaded(int game_id) {
    if (!saved_valid || saved_tribe->game != game_id) {
        return 0;
    }
    if (!take_tribe(game_id, NULL, scratch_tribe)) {
        return 0;
    }
    return same_tribe(saved_tribe, scratch_tribe, TRIBE_STRICT);
}

/* The Arrived records (`births` 0) or Birth records (`births` 1) already in
   the game's Births and Conceptions files -- every file, every village, as a
   Conception's number counts them -- so the next one's "Arrived <n>" or
   "Birth <n>" continues the running count.  A Birth is counted whether an
   older build wrote it as plain "Birth" or this one numbered it
   (birth_heading.h), so the first numbered Birth after an older log's 79
   follows them as "Birth 80".

   A BIRTH NUMBER IS NEVER REPEATED (the owner, 2026-10-09).  For Births the
   result is the larger of the count and the HIGHEST number already written:
   a log with gaps, numbers out of order (a record Repair inserted earlier in
   the file with the next unused number), or a hand-edited number goes on
   above every number in it, so the next is always unused.  -1 when a file
   cannot be read. */
/* ONE FOLDER PER SAVE SLOT (native/shared/log_slot.h): the count is still the GAME's, so every
   folder is read -- the shared one older builds wrote and every slot's -- and each counts with the
   larger of its records and its highest number (folders are never summed: their numbers continue
   one another, so the highest is what the next follows).  Arrived records are counted as before:
   their count in each folder, and the highest "Arrived <n>" printed. */
static int count_running_records(const struct game_layout *g, int births) {
    wchar_t root[MAX_PATH];
    wchar_t folders[VV_LOG_READ_MAX][MAX_PATH];
    wchar_t path[MAX_LOG_PATH];
    const wchar_t *stem = family_stem(g, LOG_BIRTHS);
    char line[8192];   /* a log line: a Likes list can run to hundreds of characters, a Custom Island Event's own cause words to 4,095 */
    int ceiling;
    int number;
    int best = 0;
    int f, n;
    /* No reserve: every path built from `root` below is length-checked. */
    if (stem == NULL || !vv_save_folder_w(root, 0)) {
        return -1;
    }
    n = vv_log_read_folders_w(root, BIRTHS_SUB, NULL, 0, folders, VV_LOG_READ_MAX);
    for (f = 0; f < n; ++f) {
        int total = 0;
        long highest = 0;
        ceiling = highest_log_number(stem, folders[f]);
        for (number = 1; number <= ceiling; ++number) {
            FILE *file;
            WIN32_FILE_ATTRIBUTE_DATA stat;
            int have_stat;
            int file_total = 0;
            long file_highest = 0;
            struct scan_memo *kept;
            if (_snwprintf_s(path, MAX_LOG_PATH, _TRUNCATE, L"%ls\\%ls %d.txt", folders[f], stem, number) < 0) {
                return -1;
            }
            kept = scan_memo_find(SCAN_RUNNING, births, path, &stat, &have_stat);
            if (kept != NULL) {
                total += kept->first;
                if (kept->second > highest) {
                    highest = kept->second;
                }
                continue;
            }
            if (!have_stat) {
                continue;               /* no such file (was: GetFileAttributesW) */
            }
            file = _wfopen(path, L"rb");
            if (file == NULL) {
                return -1;
            }
            while (fgets(line, (int)sizeof line, file) != NULL) {
                if (births ? vv_is_birth_heading(line)
                           : strncmp(line, "Arrived ", 8) == 0 && line[8] >= '0' && line[8] <= '9') {
                    ++file_total;
                    if (births ? line[5] == ' ' : 1) {
                        long value = strtol(line + (births ? 6 : 8), NULL, 10);
                        if (value > file_highest) {
                            file_highest = value < 0x7FFFFFFEL ? value : 0x7FFFFFFEL;
                        }
                    }
                }
            }
            if (ferror(file)) {
                fclose(file);
                return -1;
            }
            fclose(file);
            scan_memo_keep(SCAN_RUNNING, births, path, &stat, file_total, (int)file_highest, NULL);
            total += file_total;
            if (file_highest > highest) {
                highest = file_highest;
            }
        }
        if (total > best) {
            best = total;
        }
        if (highest > best) {
            best = (int)highest;
        }
    }
    return best;
}

/* What append_record reports. A record that fails with its file restored is
   safe to retry; one whose file could not be restored is not. */
#define APPEND_WRITTEN        1
#define APPEND_RETRY          0
#define APPEND_UNRECOVERABLE (-1)

static int events_tail_open(const wchar_t *path);
static int append_event_entry(const struct game_layout *g, const char *village, int k, const char *text);

/* Append one rendered record to this village's log, heading a new file.
   `text` is everything after the "Conception <n>" line for a conception, and
   the whole block for a birth. `village` may be empty only when there is no
   publisher, in which case the log is unlabelled, as it always was then. */
static int append_record(
    const struct game_layout *g,
    const char *village,
    int kind,
    const char *text
) {
    wchar_t path[MAX_LOG_PATH];
    int existing_records;
    int arrived_before = 0;
    int had_content;
    int written;
    LONGLONG original_size;
    FILE *file;

    if (!select_family_log_file(g, log_family_of(kind), village, path,
                                &existing_records, !kind_is_numbered(kind))) {
        return 0;
    }
    /* A numbered record's number already follows every folder of the game -- an older build's
       "Deaths" beside "Deaths and Disappearances", the shared folders and every slot's
       (family_number_floor) -- and the record is written where select_family_log_file chose. */
    if (kind == KIND_ARRIVED || (kind == KIND_BIRTH && strncmp(text, "Birth\n", 6) == 0)) {
        /* Its number: the Arrived (or Birth) records already written, in
           every file. A file that cannot be read leaves the record held for
           a retry -- numbered wrong would be worse than numbered later. */
        arrived_before = count_running_records(g, kind == KIND_BIRTH);
        if (arrived_before < 0) {
            return APPEND_RETRY;
        }
    }
    /* Text mode, so each \n becomes the CRLF Notepad needs; see the note in
       WriteParentageRecordWithFather. Content measured BEFORE the open, which
       would create the file -- see log_file_has_content. */
    had_content = log_file_has_content(path);
    original_size = log_file_size(path);
    vv_log_words_appending((int)(g - GAME_LAYOUTS), path);
    file = _wfopen(path, L"a");
    if (file == NULL) {
        return 0;
    }
    written = 1;
    if (!had_content && village[0] != '\0') {
        if (fprintf(file, "%s", village) < 0) {
            written = 0;
        }
    }
    if (written && had_content && log_family_of(kind) == LOG_EVENTS && events_tail_open(path)) {
        /* A branching event's entry is still open there (append_event_entry): closed first, so the two
           records never run together.  Every other record ends with its blank line: never so. */
        written = fputs("\n", file) >= 0;
    }
    if (written) {
        if (kind == KIND_ARRIVED) {
            written = fprintf(file, "Arrived %d\n%s", arrived_before + 1, text) >= 0;
        } else if (kind == KIND_BIRTH && strncmp(text, "Birth\n", 6) == 0) {
            /* "Birth <n>", numbered like a Conception when it is written (the
               owner, 2026-10-09): compose_birth's text opens with "Birth". */
            written = fprintf(file, "Birth %d\n%s", arrived_before + 1, text + 6) >= 0;
        } else if (!kind_is_numbered(kind)) {
            written = fprintf(file, "%s", text) >= 0;
        } else {
            /* "Conception <n>", "Death <n>" or "Unaccounted <n>": the running total across the
               family's files, so numbering never restarts in a new file. */
            written = fprintf(file, "%s%d\n%s", family_marker(log_family_of(kind)),
                              existing_records + 1, text) >= 0;
        }
    }
    /* Flushed separately so a failed write is reported rather than hidden in
       fclose; a half-flushed "Conception " marker would be counted. */
    if (fflush(file) != 0) {
        written = 0;
    }
    if (fclose(file) != 0) {
        written = 0;
    }
    if (!written) {
        /* The caller keeps the record and retries it, so whatever part of it
           reached the disk must go, or the retry duplicates it.

           If the file cannot be put back, its state is unknown -- part of
           this record may be on disk -- and a retry could only add a second
           copy. Codex (#449 review) found that failure was being ignored. So
           that case is reported separately, and the caller does NOT retry. */
        if (!roll_back_append(path, original_size)) {
            return APPEND_UNRECOVERABLE;
        }
        return APPEND_RETRY;
    }
    return APPEND_WRITTEN;
}

/* ---- A branching Custom Island Event's ONE entry ----------------------------------------------------------

   The owner (2026-11-12): the Island Events log keeps ONE entry per branching event ("VVFP Story Upgrades.dll"
   story_graph.inc, through "VVFP Island Events.dll"): its title, its "Choice:" line, then every page's changes in
   page order as they happen -- and, as every log, it matches the save.  So the entry is a held record that is
   REPLACED as the event goes on (WriteVillageEventEntry: the whole entry so far each time), and each save writes
   what the entry has gained since the last one, onto the same entry, append-only:

     * its first part is an ordinary numbered record, "Island event <n>" and the lines so far, left OPEN (no closing
       blank line) while the event goes on;
     * a later part is only its new lines, appended right after the open entry when the file still ends with it
       (the usual case: the next save of this event, in this session or after a quit and a reload); were anything
       else to have been written after it, the part says "(continued) Island event <n>" (or, with the number not
       known in a new session, "(continued)" and the entry's first line), and is never numbered or counted;
     * the event's end closes it with its blank line.
   Any other record written into an Island Events log whose last record is open closes it first (append_record),
   so no two records ever run together.  The session keeps, per entry, what is on disk; a new session is told it by
   the Story companion (`disk`: the entry's length the last save wrote, from the run's own file). */
#define EVENT_ENTRIES 4

static struct {
    int used;
    int game_id;
    int key;
    size_t disk;                      /* bytes of the entry already in the log */
    int number;                       /* its "Island event <n>" (0: not known in this session) */
    int final;                        /* the event is over: closed by its next write */
} event_entries[EVENT_ENTRIES];

/* The last up-to-`cap` - 1 bytes of `path` without its carriage returns, into `out`; their length (-1 unreadable,
   0 empty). */
static int log_tail(const wchar_t *path, char *out, int cap) {
    /* The size on disk (log_file_size), as every log here is measured: never the stream's position. */
    LONGLONG size = log_file_size(path);
    long from = size > (LONGLONG)(cap - 1) ? (long)(size - (LONGLONG)(cap - 1)) : 0;
    int n = 0, c;
    FILE *file = _wfopen(path, L"rb");
    if (file == NULL) {
        return 0;
    }
    if (fseek(file, from, SEEK_SET) != 0) {
        fclose(file);
        return -1;
    }
    while ((c = fgetc(file)) != EOF && n < cap - 1) {
        if (c != '\r') {
            out[n++] = (char)c;
        }
    }
    out[n] = '\0';
    fclose(file);
    return n;
}

/* The log's last record is an entry left open: it ends with a record's line ("  ..."), not a blank line. */
static int events_tail_open(const wchar_t *path) {
    char tail[512];
    int n = log_tail(path, tail, (int)sizeof tail);
    const char *line;
    if (n < 2 || tail[n - 1] != '\n' || tail[n - 2] == '\n') {
        return 0;
    }
    tail[n - 1] = '\0';
    line = strrchr(tail, '\n');
    line = line != NULL ? line + 1 : tail;
    return line[0] == ' ' && line[1] == ' ';
}

/* The log still ends with the entry's part already written (`text`, its first `disk` bytes), open. */
static int events_tail_is(const wchar_t *path, const char *text, size_t disk) {
    char tail[2048];
    int n = log_tail(path, tail, (int)sizeof tail);
    size_t want = disk < sizeof tail - 1 ? disk : sizeof tail - 1;
    if (n < (int)want || want == 0) {
        return 0;
    }
    return memcmp(tail + n - want, text + disk - want, want) == 0;
}

/* Write what entry `k` (`text`, the whole entry so far) has gained since the last write.  APPEND_* as
   append_record. */
static int append_event_entry(const struct game_layout *g, const char *village, int k, const char *text) {
    wchar_t path[MAX_LOG_PATH];
    int existing_records;
    int had_content, written, continued;
    size_t length = strlen(text);
    LONGLONG original_size;
    FILE *file;
    if (k < 0 || k >= EVENT_ENTRIES || !event_entries[k].used) {
        return APPEND_WRITTEN;            /* nothing known of it: dropped, never written twice */
    }
    if (event_entries[k].disk >= length && !event_entries[k].final) {
        return APPEND_WRITTEN;            /* nothing new */
    }
    continued = event_entries[k].disk > 0;
    /* A continuation goes into the file the entry is in (no roll); a first part where a record would. */
    if (!select_family_log_file(g, LOG_EVENTS, village, path, &existing_records, continued)) {
        return 0;
    }
    had_content = log_file_has_content(path);
    original_size = log_file_size(path);
    vv_log_words_appending((int)(g - GAME_LAYOUTS), path);
    if (continued && had_content && events_tail_is(path, text, event_entries[k].disk)) {
        continued = 1;                    /* right after the open entry: its lines, as one entry */
    } else if (continued) {
        continued = 2;                    /* something came between: a marked continuation */
    }
    file = _wfopen(path, L"a");
    if (file == NULL) {
        return 0;
    }
    written = 1;
    if (!had_content && village[0] != '\0') {
        written = fprintf(file, "%s", village) >= 0;
    }
    if (written && continued != 1 && had_content && events_tail_open(path)) {
        written = fputs("\n", file) >= 0; /* another open entry: closed first */
    }
    if (written && continued == 0) {
        event_entries[k].number = existing_records + 1;
        written = fprintf(file, "%s%d\n%s", family_marker(LOG_EVENTS), event_entries[k].number, text) >= 0;
    } else if (written && continued == 2) {
        if (event_entries[k].number > 0) {
            written = fprintf(file, "(continued) %s%d\n", family_marker(LOG_EVENTS), event_entries[k].number) >= 0;
        } else {
            const char *first = strchr(text, '\n');
            written = fprintf(file, "(continued)\n%.*s", first != NULL ? (int)(first - text) + 1 : 0, text) >= 0;
        }
        written = written && fputs(text + event_entries[k].disk, file) >= 0;
    } else if (written) {
        written = fputs(text + event_entries[k].disk, file) >= 0;
    }
    if (written && event_entries[k].final) {
        written = fputs("\n", file) >= 0; /* the event is over: the entry's closing blank line */
    }
    if (fflush(file) != 0) {
        written = 0;
    }
    if (fclose(file) != 0) {
        written = 0;
    }
    if (!written) {
        return roll_back_append(path, original_size) ? APPEND_RETRY : APPEND_UNRECOVERABLE;
    }
    event_entries[k].disk = length;
    if (event_entries[k].final) {
        event_entries[k].used = 0;
    }
    return APPEND_WRITTEN;
}

/* The closing line of a record whose villagers were not in the village when
   it was saved. */
static const char UNVOUCHED_NOTE[] =
    "  Note: Recorded before this village was saved, among villagers who were\n"
    "    not in it when it was -- likely the game's pre-tribe simulation, or a\n"
    "    tribe left unsaved by Start Over.\n";

/* The closing line of a Conception the village, as it was saved, does not
   hold (conception_not_kept). */
static const char NOT_KEPT_NOTE[] =
    "  Note: Not in the village as it was saved: the game played this time, then\n"
    "    loaded the village again from its save and played the same time over, so\n"
    "    this pregnancy was not kept.\n";

/* ...and of a Birth the village, as it was saved, does not hold
   (birth_not_kept). */
static const char BIRTH_NOT_KEPT_NOTE[] =
    "  Note: Not in the village as it was saved: the game played this time, then\n"
    "    loaded the village again from its save and played the same time over, so\n"
    "    this birth was not kept.\n";

/* `text` with `note` before its closing blank line; NULL if out of memory, in
   which case the record is written unlabelled. */
static char *label_record_with(const char *text, const char *note) {
    size_t length = strlen(text);
    size_t note_length = strlen(note);
    size_t body = length;
    char *out;

    if (body > 0 && text[body - 1] == '\n') {
        --body;                           /* keep the closing blank line last */
    }
    out = (char *)malloc(length + note_length + 1);
    if (out == NULL) {
        return NULL;
    }
    memcpy(out, text, body);
    memcpy(out + body, note, note_length);
    memcpy(out + body + note_length, text + body, length - body + 1);
    return out;
}

/* `text` with UNVOUCHED_NOTE before its closing blank line; NULL if out of
   memory, in which case the record is written unlabelled. */
static char *label_record(const char *text) {
    return label_record_with(text, UNVOUCHED_NOTE);
}

/* The name on a record's first "  <field>: " line (a Conception's or a Birth's
   "  Mother: "), into `out`; 0 when the record has none. */
static int record_field(const char *text, const char *field, char *out, size_t out_size) {
    const char *at = strstr(text, field);
    size_t n = 0;
    if (at == NULL || out_size == 0) {
        return 0;
    }
    at += strlen(field);
    while (at[n] != '\0' && at[n] != '\n' && n + 1 < out_size) {
        out[n] = at[n];
        ++n;
    }
    out[n] = '\0';
    return n > 0;
}

/* Whether `text` has the line "<field><name>". */
static int record_names(const char *text, const char *field, const char *name) {
    char line[MAX_NAME_BYTES + 32];
    _snprintf(line, sizeof line, "%s%s\n", field, name);
    line[sizeof line - 1] = '\0';
    return strstr(text, line) != NULL;
}

/* A HELD CONCEPTION THE SAVED VILLAGE DOES NOT HOLD (the v1.35.97 live tests:
   New Believers' Manaka five Conception records at age 549, Sanda three at
   957; A New Home and The Lost Children the same).

   A record made before the village's first save is held and written at that
   save (emit_record) -- every one of them.  But before that save the game
   can play the same stretch of time twice from the same save: it plays the
   village once (the start-up run: the game's own log shows its catch-up twice
   at every start, a few seconds apart), loads the village again from its
   save and plays the same time over.  Everything the first run did is gone
   from the village; its Conception records were held all the same, so the
   log got a second, third... Conception of the same woman at the same age,
   each with another father, none followed by a birth, and the saved village
   carries only the last.

   In one village, played on without a load, that cannot happen: the game
   makes no carrier pregnant again while she carries (New Believers' partner
   search 0x470AC2 / 0x470ACB, catch-up 0x46E918, the embrace step 0x468A59 /
   0x468A61), and a pregnancy ends only in a birth (the life tick, 0x4732D6)
   or with the carrier's death.  So, for a held Conception C made by the
   conception routine (its carrier's record known):

     1. a later held Conception of the same carrier -- the same record, the
        same name -- with no Birth, "Lost before birth", Death or Disappeared
        of hers between them: C is not in the saved village;
     2. C is her last held Conception, this is the save, and her record still
        holds her (present, the same name) but she carries nothing, with no
        Birth or the rest of hers after C: C is not in the saved village.

   Anything else keeps C as it is -- her record holding somebody else now,
   a Birth of somebody with her name, an island event after C (an event can
   change a pregnancy), a Custom Island Event's note on the later record:
   unsure is never labelled.  A New Home logs its births only through Show
   Parents' companion, so there, without it, nothing is judged.  Such a record
   is still written, numbered as ever, with NOT_KEPT_NOTE -- the owner:
   "nothing should be dropped". */
static int birth_carried_by(const char *text, const char *name);

static int conception_not_kept(int game_id, int index, int at_save) {
    const struct pending_record *entry = &pending[index];
    const struct game_layout *g = layout_of(game_id);
    char name[MAX_NAME_BYTES];
    char other[MAX_NAME_BYTES];
    int j;

    if (entry->kind != KIND_CONCEPTION || entry->mother == NULL || entry->open_entry != 0
        || !record_field(entry->text, "  Mother: ", name, sizeof name)) {
        return 0;
    }
    if (game_id == GAME_VV1 && !vvfp_patcher_file_exists("VVFP VV1 Parentage.dll")) {
        return 0;                       /* its births are not logged: nothing to judge by */
    }
    for (j = index + 1; j < pending_count; ++j) {
        const struct pending_record *later = &pending[j];
        if (later->game_id != game_id || later->text == NULL) {
            continue;
        }
        if (later->kind == KIND_ISLAND_EVENT) {
            return 0;                   /* an event may have changed her pregnancy */
        }
        if ((later->kind == KIND_BIRTH || later->kind == KIND_LOST_BIRTH)
            && (record_names(later->text, "  Mother: ", name)
                || (later->kind == KIND_BIRTH && birth_carried_by(later->text, name)))) {
            return 0;                   /* her pregnancy ended in a birth (or with her): a man who carried is
                                           that Birth's Father (parents_follow_sex) */
        }
        if ((later->kind == KIND_DEATH || later->kind == KIND_DISAPPEARED)
            && record_names(later->text, "  Name: ", name)) {
            return 0;
        }
        if (later->kind == KIND_CONCEPTION && later->mother == entry->mother && later->slot == entry->slot
            && record_field(later->text, "  Mother: ", other, sizeof other)
            && strcmp(other, name) == 0) {
            /* A Custom Island Event's own note (a father it set, a partner who
               carries) or any other note: not judged. */
            return strstr(later->text, "  Note: ") == NULL;
        }
    }
    if (!at_save || g == NULL || g->litter < 4u
        || !memory_is_readable(entry->mother, g->litter + sizeof(int))) {
        return 0;
    }
    if (*(const unsigned char *)(entry->mother + g->active) != 1) {
        return 0;                       /* gone: died, left, or her record moved */
    }
    copy_villager_name(g, entry->mother, other, sizeof other);
    if (strcmp(other, name) != 0) {
        return 0;                       /* her record holds somebody else now */
    }
    /* The pregnancy field, the dword before the litter (delivery_litter). */
    return *(const int *)(entry->mother + g->litter - 4u) == 0;
}

/* A Birth record's parents -- from its "  Mother: " line to the end of the
   father's "    Body: " line -- and its "  Born as: " word: `*parents` /
   `*parents_length` and `born` (empty when the record has none).  0 when the
   record has no such lines. */
static int birth_identity(const char *text, const char **parents, size_t *parents_length,
                          char *born, size_t born_size) {
    const char *mother = strstr(text, "\n  Mother: ");
    const char *father;
    const char *end;
    const char *at;
    size_t n = 0;
    int lines;

    born[0] = '\0';
    if (mother == NULL || born_size == 0) {
        return 0;
    }
    ++mother;
    father = strstr(mother, "\n  Father: ");
    if (father == NULL) {
        return 0;
    }
    end = father + 1;
    for (lines = 0; lines < 3; ++lines) {           /* "  Father:", "    Head:", "    Body:" */
        end = strchr(end, '\n');
        if (end == NULL) {
            return 0;
        }
        ++end;
    }
    *parents = mother;
    *parents_length = (size_t)(end - mother);
    at = strstr(end, "  Born as: ");
    if (at != NULL) {
        at += strlen("  Born as: ");
        while (at[n] != '\0' && at[n] != '\n' && n + 1 < born_size) {
            born[n] = at[n];
            ++n;
        }
        born[n] = '\0';
    }
    return 1;
}

/* A HELD BIRTH THE SAVED VILLAGE DOES NOT HOLD -- conception_not_kept's
   other half.  The time the game plays twice before the first save is the
   load's catch-up, "where most births happen" (village_files_slot below):
   a pregnancy the save holds is delivered in the first run AND again in the
   second, and both deliveries were written as real births -- the second
   run's child (the one the save keeps) and the first run's, who never lived
   in the saved village.

   In one village played on without a load a woman gives birth again only
   after a new pregnancy, and every pregnancy is logged as a Conception.  So,
   for a held Birth B of The Lost Children to New Believers (born at the
   delivery, its "Born as" known):

     a later held Birth of ANOTHER delivery with the very same parents --
     mother and father, names and looks -- and the same "Born as", in the
     same slot, with no Conception, "Lost before birth", Death or Disappeared
     of the mother between them: B is not in the saved village.

   The babies of one delivery are written one after the other, so the up to
   two (twins) or three (triplets) records right after B with its parents and
   "Born as" are B's own delivery and are passed over.  Anything else keeps B
   as it is: an island event after it, another Birth of the mother with other
   parents or another "Born as", any Note (a backfilled birth, a Custom Island
   Event's).  A New Home is never judged: its births come a frame later from
   Show Parents' companion and name no father.  Such a record is still
   written, numbered as ever, with BIRTH_NOT_KEPT_NOTE.

   And it is judged only at the save, against the child's own record (the one
   the birth splice handed over): only when that record no longer holds B's
   child -- empty, or somebody of another name -- is B marked.  The run the
   game kept put its own child there, or nobody; a real child who is still in
   the village is never marked, whatever the log around it says (a second
   delivery with no Conception between proves the replay only together with
   this). */
static int child_not_kept(int game_id, const struct pending_record *entry, int at_save) {
    const struct game_layout *g = layout_of(game_id);
    char child[MAX_NAME_BYTES];
    char now[MAX_NAME_BYTES];
    if (!at_save || g == NULL || entry->child == NULL
        || !memory_is_readable(entry->child, g->stride)
        || !record_field(entry->text, "  Child: ", child, sizeof child)) {
        return 0;
    }
    if (*(const unsigned char *)(entry->child + g->active) != 1) {
        return 1;                       /* nobody in the child's record */
    }
    copy_villager_name(g, entry->child, now, sizeof now);
    return strcmp(now, child) != 0;
}

static int birth_not_kept(int game_id, int index, int at_save) {
    const struct pending_record *entry = &pending[index];
    const char *parents;
    size_t parents_length;
    char born[32];
    char name[MAX_NAME_BYTES];
    int siblings;
    int j;

    if (entry->kind != KIND_BIRTH || game_id == GAME_VV1 || entry->open_entry != 0
        || entry->text == NULL || strstr(entry->text, "  Note: ") != NULL
        || !record_field(entry->text, "  Mother: ", name, sizeof name)
        || strcmp(name, "(unknown)") == 0
        || !birth_identity(entry->text, &parents, &parents_length, born, sizeof born)) {
        return 0;
    }
    if (strcmp(born, "Single birth") == 0) {
        siblings = 0;
    } else if (strcmp(born, "Twin") == 0) {
        siblings = 1;
    } else if (strcmp(born, "Triplet") == 0) {
        siblings = 2;
    } else {
        return 0;                       /* how many came together is not known */
    }
    for (j = index + 1; j < pending_count; ++j) {
        const struct pending_record *later = &pending[j];
        const char *other;
        size_t other_length;
        char other_born[32];
        int same;
        if (later->game_id != game_id || later->text == NULL) {
            continue;
        }
        if (later->kind == KIND_ISLAND_EVENT) {
            return 0;                   /* an event may have changed her pregnancy */
        }
        if ((later->kind == KIND_CONCEPTION || later->kind == KIND_LOST_BIRTH)
            && record_names(later->text, "  Mother: ", name)) {
            return 0;                   /* a new pregnancy of hers, or its end */
        }
        if ((later->kind == KIND_DEATH || later->kind == KIND_DISAPPEARED)
            && record_names(later->text, "  Name: ", name)) {
            return 0;
        }
        if (later->kind != KIND_BIRTH || !record_names(later->text, "  Mother: ", name)) {
            if (siblings > 0) {
                siblings = -1;          /* B's delivery is over: its babies come one after the other */
            }
            continue;
        }
        same = later->slot == entry->slot
            && strstr(later->text, "  Note: ") == NULL
            && birth_identity(later->text, &other, &other_length, other_born, sizeof other_born)
            && other_length == parents_length && memcmp(other, parents, parents_length) == 0
            && strcmp(other_born, born) == 0;
        if (!same) {
            return 0;                   /* another Birth of hers: unsure */
        }
        if (siblings > 0) {
            --siblings;                 /* a brother or sister of B's own delivery */
            continue;
        }
        return child_not_kept(game_id, entry, at_save);
    }
    return 0;
}

/* Write every held record for this game under `village`, in order. Called once
   the village is known.

   A held record is released only once it is on disk. A write that fails -- a
   locked log, a full disk, a failed flush -- stops the pass and keeps that
   record and every one after it, in order, for the next save to retry. Codex
   (#449 review) found an earlier version freed every entry whether or not it
   had been written, so a transient failure at the first save lost the records
   for good. The one exception is a write whose partial output could not be
   rolled back: retrying it could only duplicate what may already be on disk. */
/* `at_save`: the village has just been saved (or nothing will ever name it). Before that, an
   "Appearance changed" record stays held, and everything behind it with it, in order: the game
   writes the new look into the save only at the save, so a crash before it must not leave the log
   saying the villager changed (Codex, #558). */
/* Whether a held record goes into the log of the village `header_slot` names: a record made while
   the game had ANOTHER slot loaded belongs to that slot's log and waits for that slot's own save
   (the owner, 2026-10-31: "Recorded before this village was saved" records go to their own save's
   log).  A record made with no slot loaded (0: the pre-tribe simulation, or no save manager), or a
   flush that names no slot (no publisher), keeps the old rule: the village named now. */
static int pending_goes_to(const struct pending_record *entry, int game_id, int header_slot) {
    return entry->game_id == game_id
        && (entry->slot == 0 || header_slot == 0 || entry->slot == header_slot);
}

/* Held records of this game still waiting for the log of the village `header_slot` names. */
static int pending_for(int game_id, int header_slot) {
    int i, count = 0;
    for (i = 0; i < pending_count; ++i) {
        if (pending_goes_to(&pending[i], game_id, header_slot)) {
            ++count;
        }
    }
    return count;
}

static void flush_pending(int game_id, const char *village, int at_save) {
    const struct game_layout *g = layout_of(game_id);
    int i;
    int kept = 0;
    int stopped = 0;
    int header_slot = vv_log_header_slot(village);
    int now_known = tribes_ready() && take_tribe(game_id, NULL, scratch_tribe);

    for (i = 0; i < pending_count; ++i) {
        struct pending_record *entry = &pending[i];
        int release = 0;
        /* Another game's, or a record made while another slot was loaded: kept, in order, for its
           own village's save -- never written here, never dropped. */
        int ours = pending_goes_to(entry, game_id, header_slot);
        if (ours && !at_save && kind_waits_for_save(entry->kind)) {
            stopped = 1;
        }
        if (ours && !stopped) {
            const char *text = entry->text;
            char *labelled = NULL;
            int outcome;
            if (now_known && entry->tribe >= 0 && entry->open_entry == 0
                && !same_tribe(&held_tribes[entry->tribe], scratch_tribe, TRIBE_LOOSE)) {
                labelled = label_record(entry->text);
            } else if (conception_not_kept(game_id, i, at_save)) {
                labelled = label_record_with(entry->text, NOT_KEPT_NOTE);
            } else if (birth_not_kept(game_id, i, at_save)) {
                labelled = label_record_with(entry->text, BIRTH_NOT_KEPT_NOTE);
            }
            if (labelled != NULL) {
                text = labelled;
            }
            if (entry->open_entry > 0) {
                outcome = append_event_entry(g, village, entry->open_entry - 1, text);   /* its next part */
            } else {
                outcome = append_record(g, village, entry->kind, text);
            }
            free(labelled);
            if (outcome == APPEND_RETRY) {
                stopped = 1;                  /* keep it and all after it */
            } else {
                release = 1;
            }
        }
        if (release) {
            free(entry->text);
            entry->text = NULL;
        } else {
            pending[kept++] = *entry;
        }
    }
    pending_count = kept;
    if (pending_count == 0) {
        held_tribe_count = 0;             /* no held record refers to them now */
    }
}

/* Queue a finished record behind any already held. */
static int hold_record(int game_id, int kind, const unsigned char *records,
                       const char *text) {
    struct pending_record *entry;
    size_t length;

    if (pending_count >= pending_capacity) {
        int capacity = pending_capacity == 0 ? 64 : pending_capacity * 2;
        struct pending_record *grown = (struct pending_record *)realloc(
            pending, (size_t)capacity * sizeof(*pending));
        if (grown == NULL) {
            return 0;
        }
        pending = grown;
        pending_capacity = capacity;
    }
    length = strlen(text) + 1;
    entry = &pending[pending_count];
    entry->text = (char *)malloc(length);
    if (entry->text == NULL) {
        return 0;
    }
    memcpy(entry->text, text, length);
    entry->game_id = game_id;
    entry->kind = kind;
    entry->slot = game_slot_now(game_id);
    entry->tribe = current_tribe_index(game_id, records);
    entry->open_entry = 0;
    entry->mother = kind == KIND_CONCEPTION ? g_conception_mother : NULL;
    entry->child = kind == KIND_BIRTH ? g_birth_child : NULL;
    ++pending_count;
    return 1;
}

/* Write a finished record now, or hold it until the village is known. */
/* Set only while AppearanceChangedAtSave writes: the save has just caught up with the look, so the
   record is written now instead of held for the next save (emit_record). */
static int look_at_save;

static int emit_record(
    int game_id,
    int kind,
    const unsigned char *records,
    const char *text
) {
    const struct game_layout *g = layout_of(game_id);
    char village[VV_VILLAGE_NAME_MAX + 32];

    if (records != NULL
        && memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
        last_table[game_id] = records;    /* where the game keeps the tribe */
    }
    if (!vv_village_recall(village, sizeof village)) {
        village[0] = '\0';
    }
    if (!look_at_save && kind_waits_for_save(kind) && village_publisher_present(game_id)) {
        return hold_record(game_id, kind, records, text);   /* written at the next save */
    }
    /* THE RECALLED HEADER MUST NAME THE SLOT THE GAME HAS LOADED.  The header is published only at
       a save, and the table check alone is not enough: a copy of the village in another slot (a
       copied save, a fork) passes the strict rule, and its records went into the saved village's
       log.  So with the game's own slot known (game_slot_now), a record is written now only when
       the header names that slot; otherwise it is held for its own slot's save.  An unknown slot
       (0) keeps the table check alone, as before. */
    if (village[0] != '\0' && saved_tribe_still_loaded(game_id)
        && (game_slot_now(game_id) == 0 || game_slot_now(game_id) == vv_log_header_slot(village))) {
        flush_pending(game_id, village, 0);
        /* Written now only when nothing is still waiting for this village's
           log and the write works.  Otherwise it queues BEHIND what is
           waiting, so a failed write can neither lose it nor let it overtake
           an earlier record. */
        if (pending_for(game_id, vv_log_header_slot(village)) == 0) {
            int outcome = append_record(g, village, kind, text);
            if (outcome == APPEND_WRITTEN) {
                return 1;
            }
            if (outcome == APPEND_UNRECOVERABLE) {
                return 0;             /* never queued: a retry could duplicate */
            }
        }
        return hold_record(game_id, kind, records, text);
    }
    if (village[0] == '\0' && !village_publisher_present(game_id)) {
        /* Records held while a publisher was still expected -- Cause of
           Death shipped, then found unable to hook the save -- go first,
           in order, unlabelled like this one: nothing will name them now. */
        if (pending_count > 0) {
            flush_pending(game_id, village, 1);
            if (pending_count > 0) {
                return hold_record(game_id, kind, records, text);
            }
        }
        return append_record(g, village, kind, text) == APPEND_WRITTEN;
    }
    /* No village yet, or a recalled one the loaded tribe cannot vouch for. */
    return hold_record(game_id, kind, records, text);
}

/* The full entry point. WriteParentageRecord below is the original three
   argument form and forwards here with no father record, so a trampoline that
   has not been rebuilt keeps working exactly as it did. */
/* ---- A New Home: the true-parentage companion ------------------------------

   "VVFP VV1 Parentage.dll" keeps each VV1 villager's parents in a sidecar and
   shows them in the Details screen.  Its conception stash needs exactly what
   this file's VV1 trampolines already capture -- the mother's record and the
   father's -- so the VV1 path hands both on.  Resolved once, from the
   executable's own directory, never from DllMain; when the companion is not
   shipped (its row is off) the call is skipped and this log is unaffected. */
typedef int (__stdcall *vv1_parentage_conceived_t)(const void *records,
                                                    const void *mother,
                                                    const void *father);
static int vv1_parentage_state;   /* 0 = not tried, 1 = resolved, -1 = unavailable */
static vv1_parentage_conceived_t vv1_parentage_conceived;

static void vv1_parentage_bridge(const void *records, const void *mother, const void *father) {
    HMODULE companion;
    if (vv1_parentage_state == 1) {
        vv1_parentage_conceived(records, mother, father);
        return;
    }
    if (vv1_parentage_state != 0) {
        return;
    }
    vv1_parentage_state = -1;
    companion = vvfp_load_patcher_dll("VVFP VV1 Parentage.dll");
    if (companion == NULL) {
        return;
    }
    vv1_parentage_conceived =
        (vv1_parentage_conceived_t)GetProcAddress(companion, "Vv1ParentageConceived");
    if (vv1_parentage_conceived == NULL) {
        return;
    }
    vv1_parentage_state = 1;
    vv1_parentage_conceived(records, mother, father);
}

/* Set only for the length of one WriteParentageConceptionFatherSet call (A
   New Home: a father the Custom Island Event set, with no record of his to
   capture); NULL otherwise. */
static struct {
    const char *name;
    int head, body;
} g_father_set;

/* A branching Custom Island Event's couple pregnancy in which the PARTNER carries (WriteParentageRecordCarried):
   set around that one record, so it says so. */
static int g_partner_carries;

/* The father's age, sex, likes and dislikes when the game's own default
   father stands in for one (is_game_default_father): there is no villager to
   read them from. */
#define DEFAULT_FATHER_NONE "(none: game's default father)"

/* 1 when `name`, the father name the game wrote onto the mother at
   conception, is the game's OWN default father rather than a villager's:
   the literal the conception caller passes from the executable's .rdata,
   never a pointer into a record (verified in the stock executables):
     The Lost Children  "?"     0x476290, the Gong of Wonder (caller 0x44EB3E,
                                head 0 and body 0 pushed beside it);
     The Tree of Life   "Joey"  0x4AB360, sub_467B00's island-event babies
                                (0x467C04, head 2 and body 2);
     New Believers      "Joey"  0x4B8E1C, the same event (0x471B5C, 2 and 2).
   A New Home writes no father at all and The Secret City's two conception
   callers always pass a villager.  "Joey Joerson" is how Joey reads once
   Villagers Have Last Names has given him one (the owner, 2026-10-10). */
static int is_game_default_father(int game_id, const char *name) {
    if (name == NULL) {
        return 0;
    }
    if (game_id == GAME_VV2) {
        return strcmp(name, "?") == 0;
    }
    if (game_id == GAME_VV4 || game_id == GAME_VV5) {
        return strcmp(name, "Joey") == 0 || strcmp(name, "Joey Joerson") == 0;
    }
    return 0;
}

__declspec(dllexport) int __stdcall WriteParentageRecordWithFather(
    int game_id,
    const void *records_pointer,
    const void *mother_pointer,
    const void *father_pointer
) {
    const struct game_layout *g;
    const unsigned char *records = (const unsigned char *)records_pointer;
    const unsigned char *mother = (const unsigned char *)mother_pointer;
    const unsigned char *father_supplied =
        (const unsigned char *)father_pointer;
    const unsigned char *father_from_caller = NULL;
    int babies;
    int default_father = 0;           /* the game's own "?" / "Joey" (is_game_default_father) */
    const unsigned char *father;
    /* The rendered record, written now or held until the village is known. */
    char text[RECORD_TEXT_MAX];
    char mother_name[MAX_NAME_BYTES];
    char father_name[MAX_NAME_BYTES];
    /* Rendered rather than printed as %d, so an unavailable field can say so
       instead of printing a 0 that a real villager could also hold. Sized for
       "not recorded by this game" plus its terminator. */
    char father_head[32];
    char father_body[32];
    char father_age[32];
    /* Sized for the longest preference word plus the unavailable wording. */
    char mother_likes[PREFERENCE_TEXT_MAX];
    char mother_dislikes[PREFERENCE_TEXT_MAX];
    char father_likes[PREFERENCE_TEXT_MAX];
    char father_dislikes[PREFERENCE_TEXT_MAX];
    char carried_note[3 * MAX_NAME_BYTES + 160];
    char mother_skin[64], father_skin[64];
    int written;

    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    g = layout_of(game_id);
    /* A game whose record geometry has not been established refuses outright,
       and so does one whose row is filled in but not self-consistent. Logging a
       plausible-looking wrong number would be worse than logging nothing,
       because parentage cannot be recovered from the child later and there is
       no second source to correct the record from. */
    if (!layout_is_usable(g)) {
        return 0;
    }
    if (records == NULL || mother == NULL) {
        return 0;
    }
    if (!is_record_slot(g, records, mother)) {
        return 0;
    }
    if (*(const unsigned char *)(mother + g->active) != 1) {
        return 0;
    }

    /* The father's record, when the caller could supply one.

       Games that record the father BY NAME keep no pointer to his record in
       the mother's, so his age, head and body used to be unavailable on every
       birth -- the whole column read as "not recorded by this game". They are
       not unavailable at the hook site, though: the conception routine holds
       both parent records in registers, so the trampoline can pass the second
       one and these games gain three real fields.

       It is validated exactly like the mother, and additionally rejected if it
       IS the mother: a caller that passed the same record twice would print
       her numbers under his name, which is worse than saying nothing. An
       unusable pointer falls back to the name-only path rather than failing the
       record, so a trampoline that passes rubbish loses three fields instead of
       the whole log. */
    if (father_supplied != NULL
        && father_supplied != mother
        && is_record_slot(g, records, father_supplied)
        && *(const unsigned char *)(father_supplied + g->active) == 1) {
        father_from_caller = father_supplied;
    }

    /* Both are read from the mother's own record, which is why the hook sits at
       the routine's success tails rather than its head: at the head the engine
       has not yet chosen the litter size, so every twin and triplet birth would
       be recorded as a singleton, and a rejected conception would be logged as
       though it happened. */

    babies = *(const int *)(mother + g->litter);
    if (babies < 1) {
        /* A single birth never writes the field -- only the twins branch
           (0x43BC4E) and the triplets branch (0x43BC8C) do -- so it reads zero
           and one is the correct answer.

           Zero, not a stale 2 or 3 from the previous pregnancy: every writer of
           +0x35C in the image was enumerated, and the delivery routine
           sub_42E900 clears it at 0x42F0C7 (xor eax,eax; then 0 into both
           +0x358 and +0x35C), while the two villager-creation routines
           sub_43C350 and sub_43C840 clear it at 0x43C722 and 0x43CABE. So the
           field is reliably zero going into each pregnancy.

           That mattered enough to check: if it had retained the previous
           litter, a single birth following a twin birth would have been logged
           as twins, and there is no second source to correct such a record
           from. */
        babies = 1;
    }

    copy_villager_name(g, mother, mother_name, sizeof(mother_name));
    if (g->father_kind == FATHER_NOT_RECORDED) {
        memcpy(father_name, "(not recorded by this game)", 28);
        father = NULL;
    } else if (g->father_kind == FATHER_BY_CAPTURE) {
        /* Nothing to read from the mother -- the capture is the only source.

           When it is absent the fields are unavailable for THIS birth, which
           is not the same claim as "this game does not record it", so the
           wording deliberately differs from the branch above. A reader who
           sees it on some births and not others learns something true: the
           call site that produced this one did not carry a father. */
        father = father_from_caller;
        if (father == NULL) {
            memcpy(father_name, "(not captured for this birth)", 30);
        } else {
            /* The true-parentage companion stashes him against the mother
               for the birth to come.  Both pointers were validated above
               against the live array; a missing companion is a no-op. */
            vv1_parentage_bridge(records, mother, father);
        }
    } else if (g->father_kind == FATHER_BY_NAME) {
        /* The name is in the mother's record, so it is read from there either
           way -- it is the name the game itself recorded for this conception,
           and it stays authoritative even when a record is also supplied.

           His three numbers come from his record, found in one of two ways,
           and the order matters:

           1. The record the trampoline captured, when it passed one. VV4 and
              VV5 hold both parent records in registers at the conception site,
              so the pointer is the father the engine itself was working with.
           2. Otherwise, a scan for his name. VV1's, VV2's and VV3's hook sites
              have no father record to capture -- in VV2 the name arrives as a
              formatted string argument -- so the scan is the only route there.

           The captured pointer is preferred because the scan cannot resolve a
           name shared by two living villagers, and returns NULL rather than
           guessing. A pointer the engine handed us has no such ambiguity. When
           neither route finds him the log says so rather than printing a 0
           that a real villager could hold. */
        copy_name_field(mother + g->father, father_name, sizeof(father_name),
                        father_key_width(g));
        father = father_from_caller;
        /* The game's OWN default father -- The Lost Children's Gong of Wonder
           "?" 0/0, The Tree of Life's and New Believers' "Joey" 2/2 -- is a
           string in the executable, not a villager, so no record is captured
           and none may be looked for: a living villager who happens to be
           called Joey is not the father of an event's babies. */
        default_father = father == NULL && is_game_default_father(game_id, father_name);
        if (father == NULL && !default_father) {
            father = find_record_by_name(g, records, father_name);
        }
    } else {
        father = find_record_by_id(
            g, records, *(const int *)(mother + g->father));
    }
    if (father != NULL && g->father_kind != FATHER_BY_NAME) {
        /* Not for FATHER_BY_NAME: there the name already came from the
           mother's record, which is what the game recorded for THIS
           conception. The supplied record contributes the numbers only, so a
           father who is later renamed still logs the name he had.

           FATHER_BY_CAPTURE does reach here, and must: VV1 keeps no name for
           him anywhere, so his own record is the only place one exists. */
        copy_villager_name(g, father, father_name, sizeof(father_name));
    } else if (father == NULL && g->father_kind == FATHER_BY_ID) {
        /* The father is recorded by id, and that id may no longer resolve --
           he can die between conception and delivery. Say so plainly rather
           than dropping the record or inventing a name. */
        memcpy(father_name, "(unknown)", 10);
    }

    /* Skin Tones (when its row is on): the baby's tone is rolled now from both parents' tones and kept on the
       villager who carries (`mother` here: with the partner carrying, the partner), replacing anything kept
       on them before.  The game's own default father is nobody: the carrier's tone alone. */
    (void)vvfp_skin_conceived(game_id, mother, default_father ? NULL : father);

    /* The father's two numbers are rendered as text so an unavailable field
       can say so. They used to print 0 whenever no father record was found,
       and 0 is a value a real villager can hold -- so a reader could not tell
       an unavailable field from a measured one, and the whole column read as a
       village of newborn fathers.

       Two different unavailable cases, kept distinct because they mean
       different things to a reader:

         "not recorded by this game" -- the game keeps no father for this birth
         at all, so nothing was ever looked for. Only VV1 reaches this.

         "(record not found)" -- a father WAS recorded and we went looking for
         his record, and it is not there. He may have died between conception
         and this call, or two living villagers may share his name, in which
         case the scan refuses to guess. Saying "not recorded by this game"
         here would be a false statement about the game rather than about this
         particular birth.

       His AGE prints too, at the owner's later request ("capture the father's
       ages too upon conception").  It is the one field with no copy on the
       mother, so it comes only from the captured record -- read at the
       conception hook, the moment it is reliably his, before he can die or be
       renamed.  When no record was captured it says so rather than falling
       back to a by-name scan (the fragile lookup the owner had this field
       removed over the first time).  Head and body still come from the
       mother's copies below. */
    if (father != NULL) {
        _snprintf(father_head, sizeof(father_head), "%d",
                  *(const int *)(father + g->head));
        _snprintf(father_body, sizeof(father_body), "%d",
                  *(const int *)(father + g->body));
        father_head[sizeof(father_head) - 1] = '\0';
        father_body[sizeof(father_body) - 1] = '\0';
    } else if (g->father_kind == FATHER_NOT_RECORDED) {
        memcpy(father_head, "not recorded by this game", 26);
        memcpy(father_body, "not recorded by this game", 26);
    } else if (g->father_kind == FATHER_BY_CAPTURE) {
        /* No lookup happens for this kind, so "(record not found)" would name
           a search that was never run. The capture simply did not arrive. */
        memcpy(father_head, "(not captured for this birth)", 30);
        memcpy(father_body, "(not captured for this birth)", 30);
    } else {
        memcpy(father_head, "(record not found)", 19);
        memcpy(father_body, "(record not found)", 19);
    }

    /* His age comes from the CAPTURED record only -- the pointer the
       conception hook handed over, read at the one moment it is reliably his:
       he cannot yet have died or been renamed.  No game copies it onto the
       mother, so there is no second source, and the by-name scan above is
       deliberately not one: a hook that supplies no pointer (VV2's batch and
       event callers) would otherwise log whichever living villager happens to
       answer to the stored name -- the "somebody who merely has the same
       name" the owner ruled out.  So the age is either his or honestly
       absent, never a scanned villager's. */
    if (father_from_caller != NULL) {
        _snprintf(father_age, sizeof(father_age), "%d",
                  *(const int *)(father_from_caller + g->age));
        father_age[sizeof(father_age) - 1] = '\0';
    } else if (g->father_kind == FATHER_NOT_RECORDED) {
        memcpy(father_age, "not recorded by this game", 26);
    } else if (default_father) {
        /* No villager stands behind the game's default father, so he has no
           age, sex, likes or dislikes -- and nothing failed to capture them. */
        memcpy(father_age, DEFAULT_FATHER_NONE, sizeof DEFAULT_FATHER_NONE);
    } else {
        memcpy(father_age, "(not captured for this birth)", 30);
    }

    /* Both parents' likes and dislikes -- the owner's identity fields, so
       two villagers who share a name can be told apart in the log.  Each is
       what the Details panel shows: every filled entry of the array, named
       from this game's own list.  The mother's come from her record, live at
       the hook.  The father's come from the CAPTURED record only, exactly as
       his age does: no game copies them onto the mother, and a by-name scan
       could hand back whichever living villager answers to the stored name.
       With no captured record they say what his age says -- honestly absent,
       never guessed. */
    preference_text(g, mother, g->likes, mother_likes, sizeof mother_likes);
    preference_text(g, mother, g->dislikes, mother_dislikes, sizeof mother_dislikes);
    if (father_from_caller != NULL) {
        preference_text(g, father_from_caller, g->likes, father_likes, sizeof father_likes);
        preference_text(g, father_from_caller, g->dislikes, father_dislikes, sizeof father_dislikes);
    } else {
        memcpy(father_likes, father_age, sizeof father_age);
        memcpy(father_dislikes, father_age, sizeof father_age);
    }

    /* Where the game copied the father's traits onto the mother at conception,
       prefer those copies over anything the name scan produced -- and use them
       even when it produced nothing. They are the same numbers, read from the
       father himself at conception rather than from whoever still answers to
       his name at delivery, so they are correct in the two cases the scan is
       not: he has died in the interval, or a second living villager shares his
       name and the scan rightly refuses to guess.

       Head and body are the only father fields the log prints, and these
       copies are where both now come from whenever the game provides them. */
    if (g->father_head_copy != 0) {
        _snprintf(father_head, sizeof(father_head), "%d",
                  *(const int *)(mother + g->father_head_copy));
        father_head[sizeof(father_head) - 1] = '\0';
    }
    if (g->father_body_copy != 0) {
        _snprintf(father_body, sizeof(father_body), "%d",
                  *(const int *)(mother + g->father_body_copy));
        father_body[sizeof(father_body) - 1] = '\0';
    }
    /* A father the Custom Island Event set (WriteParentageConceptionFatherSet):
       his name, head and body as the player gave them; his age, sex, likes
       and dislikes stay "not captured", as for any father with no record. */
    if (g_father_set.name != NULL && father_from_caller == NULL) {
        lstrcpynA(father_name, g_father_set.name, (int)sizeof(father_name));
        _snprintf(father_head, sizeof(father_head), "%d", g_father_set.head);
        _snprintf(father_body, sizeof(father_body), "%d", g_father_set.body);
        father_head[sizeof(father_head) - 1] = '\0';
        father_body[sizeof(father_body) - 1] = '\0';
    }
    /* WHO CARRIES (the owner, 2026-11-17: the logs keep track of males
       carrying babies).  The carrier is always the "Mother" of the record --
       the villager the game made pregnant, whatever their sex (the owner,
       2026-11-16) -- and the partner the "Father".  A carrier who is not a
       woman now, and a couple's pregnancy in which the partner carries
       (WriteParentageRecordCarried), each get a note naming both, so the
       record reads plainly whoever carries. */
    {
        int carrier_male = strcmp(sex_text(g, mother), "Male") == 0;
        carried_note[0] = '\0';
        if (g_partner_carries) {
            _snprintf(carried_note, sizeof carried_note,
                      "  Note: The partner carries (%s carries the babies instead of %s; %s is named as the "
                      "Mother)\n", mother_name, father_name, mother_name);
        } else if (carrier_male) {
            _snprintf(carried_note, sizeof carried_note,
                      "  Note: Carried by %s, who is male (named as the Mother; %s is named as the Father)\n",
                      mother_name, father_name);
        }
        if (g_partner_carries && carrier_male) {
            size_t used = strlen(carried_note);
            _snprintf(carried_note + used, sizeof carried_note - used, "  Note: %s, who carries, is male\n",
                      mother_name);
        }
        carried_note[sizeof carried_note - 1] = '\0';
    }
    /* Skin Tones (the owner, 2026-12-03: "record skin tone in all logs"): each parent's tone at the conception,
       under their Head and Body -- the father's only from a live record of his (never the game's own default
       father, never a name alone). */
    (void)vvfp_skin_log_line(game_id, mother, "    ", mother_skin, (int)sizeof mother_skin);
    father_skin[0] = '\0';
    if (father != NULL && !default_father && is_record_slot(g, records, father)) {
        (void)vvfp_skin_log_line(game_id, father, "    ", father_skin, (int)sizeof father_skin);
    }
    /* Everything after the "Conception <n>" line. The number is assigned when
       the record is actually written, which for a record held until the
       village's first save is later than now -- see emit_record. */
    written = _snprintf(
        text, sizeof(text),
        "  Mother: %s\n"
        "    Age at conception: %d\n"
        "    Sex: %s\n"
        "    Head: %d\n"
        "    Body: %d\n"
        "%s"
        "    Likes: %s\n"
        "    Dislikes: %s\n"
        "  Father: %s\n"
        "    Age at conception: %s\n"
        "    Sex: %s\n"
        "    Head: %s\n"
        "    Body: %s\n"
        "%s"
        "    Likes: %s\n"
        "    Dislikes: %s\n"
        "  Babies nursing: %d\n"
        "%s"
        "%s"
        "%s"
        "\n",
        mother_name,
        *(const int *)(mother + g->age),
        sex_text(g, mother),
        *(const int *)(mother + g->head),
        *(const int *)(mother + g->body),
        mother_skin,
        mother_likes,
        mother_dislikes,
        father_name,
        father_age,
        /* His sex, like his age, from the captured record only. */
        father_from_caller != NULL ? sex_text(g, father_from_caller) : father_age,
        father_head,
        father_body,
        father_skin,
        father_likes,
        father_dislikes,
        babies,
        g_father_set.name != NULL && father_from_caller == NULL
            ? "  Note: Father set by a Custom Island Event\n" : "",
        carried_note,
        /* New Believers: a Heathen carrier (Abandoned Infants takes every woman; "VVFP Heathen Aging.dll"'s
           Heathen babies) -- marked, so no reader takes it for the village's own. */
        faction_line_of(game_id, mother)
    );
    if (written < 0 || (size_t)written >= sizeof(text)) {
        return 0;
    }
    {
        int result;
        g_conception_mother = mother;
        result = emit_record(game_id, 0, records, text);
        g_conception_mother = NULL;
        return result;
    }
}

/* New Believers' Heathen Tribe Expansion and Evolution (decision 16; native/shared/heathen_evo.h section 4):
   "VVFP Heathen Aging.dll" has just paired two Heathens for life.  A "Couple formed" record in the Births and
   Conceptions log, unnumbered (it never rolls a file):

       Couple formed
         First: <name>
           Age: <age units>
           Sex: Female | Male
           Head / Body / Likes / Dislikes
         Second: <name>
           (the same)
         Faction: Heathen            ("Isolan" with the Guardians of Isola Rewrite)

   A couple is two adults of either sex (the owner, 2026-11-26), so the record names "First" and "Second", never a
   wife and a husband, and writes no sentence that needs he, she or they.  Both must be live Heathen records of the
   table; 1 when written or held for the village's first save, else 0. */
__declspec(dllexport) int __stdcall WriteParentageHeathenCouple(
    int game_id,
    const void *records_pointer,
    const void *first_pointer,
    const void *second_pointer
) {
    const struct game_layout *g;
    const unsigned char *records = (const unsigned char *)records_pointer;
    const unsigned char *who[2];
    char names[2][MAX_NAME_BYTES];
    char likes[2][PREFERENCE_TEXT_MAX];
    char dislikes[2][PREFERENCE_TEXT_MAX];
    char skin[2][64];
    char text[RECORD_TEXT_MAX];
    int k, written;

    who[0] = (const unsigned char *)first_pointer;
    who[1] = (const unsigned char *)second_pointer;
    if (game_id != GAME_VV5 || records == NULL || who[0] == NULL || who[1] == NULL || who[0] == who[1]) {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)
        || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
        return 0;
    }
    for (k = 0; k < 2; ++k) {
        if (!is_record_slot(g, records, who[k]) || who[k][VV5_FACTION] == 0
            || *(const unsigned char *)(who[k] + g->active) != 1) {
            return 0;
        }
        copy_villager_name(g, who[k], names[k], sizeof names[k]);
        preference_text(g, who[k], g->likes, likes[k], sizeof likes[k]);
        preference_text(g, who[k], g->dislikes, dislikes[k], sizeof dislikes[k]);
        /* Skin Tones (the owner, 2026-12-03: "record skin tone in all logs"; self-review of #916): each live
           Heathen's tone under their Head and Body, as every other record of a villager's looks names it. */
        (void)vvfp_skin_log_line(game_id, who[k], "    ", skin[k], (int)sizeof skin[k]);
    }
    written = _snprintf(
        text, sizeof(text),
        "Couple formed\n"
        "  First: %s\n"
        "    Age: %d\n"
        "    Sex: %s\n"
        "    Head: %d\n"
        "    Body: %d\n"
        "%s"
        "    Likes: %s\n"
        "    Dislikes: %s\n"
        "  Second: %s\n"
        "    Age: %d\n"
        "    Sex: %s\n"
        "    Head: %d\n"
        "    Body: %d\n"
        "%s"
        "    Likes: %s\n"
        "    Dislikes: %s\n"
        "%s"
        "\n",
        names[0], *(const int *)(who[0] + g->age), sex_text(g, who[0]),
        *(const int *)(who[0] + g->head), *(const int *)(who[0] + g->body), skin[0], likes[0], dislikes[0],
        names[1], *(const int *)(who[1] + g->age), sex_text(g, who[1]),
        *(const int *)(who[1] + g->head), *(const int *)(who[1] + g->body), skin[1], likes[1], dislikes[1],
        faction_line_of(game_id, who[0]));
    if (written < 0 || (size_t)written >= sizeof(text)) {
        return 0;
    }
    return emit_record(game_id, KIND_COUPLE, records, text);
}

/* A New Home: the Conception record of a pregnancy whose father the Custom
   Island Event's "unborn baby's father" just changed.

   The Lost Children to New Believers keep the father on the mother, and the
   birth takes him from there.  A New Home keeps him only in the VV1
   Parentage companion's pregnancy stash, and every reader of this log -- the
   companion's first-load check, the Family Tree Maker, Repair Saves & Logs --
   takes a pregnancy's father from her LAST Conception record.  So the change
   is recorded as one, by the one function that renders a conception
   (WriteParentageRecordWithFather, through g_father_set): the mother as she
   is now, the father as the player set him -- his name, head and body;
   nothing else of his was captured -- the babies she carries, and a note
   saying how it came about.  VV1 only; 1 when written or held for the next
   save. */
__declspec(dllexport) int __stdcall WriteParentageConceptionFatherSet(
    int game_id,
    const void *records_pointer,
    const void *mother_pointer,
    const char *father_name,
    int father_head,
    int father_body
) {
    int result;
    if (game_id != GAME_VV1 || father_name == NULL || father_name[0] == '\0'
        || father_head < 0 || father_body < 0) {
        return 0;
    }
    g_father_set.name = father_name;
    g_father_set.head = father_head;
    g_father_set.body = father_body;
    result = WriteParentageRecordWithFather(game_id, records_pointer, mother_pointer, NULL);
    g_father_set.name = NULL;
    return result;
}

/* A branching Custom Island Event's Conception (VVFP Story Upgrades' story_log_conception), `partner_carries` 1
   when the couple's PARTNER carries (the effect allows it and the player's setting drew it: the two changed
   places, so `mother_pointer` is the partner who carries and `father_pointer` the villager the event named).
   Exactly WriteParentageRecordWithFather's record, with the note "  Note: The partner carries (...)".  All five
   games; 1 when written or held for the next save. */
__declspec(dllexport) int __stdcall WriteParentageRecordCarried(
    int game_id,
    const void *records_pointer,
    const void *mother_pointer,
    const void *father_pointer,
    int partner_carries
) {
    int result;
    g_partner_carries = partner_carries != 0;
    result = WriteParentageRecordWithFather(game_id, records_pointer, mother_pointer, father_pointer);
    g_partner_carries = 0;
    return result;
}

/* One birth record, written by the VV1 parentage companion the moment it sees
   a child appear -- before it spends its pregnancy stash or rewrites its
   sidecar.  Same file, same village header and roll-over as the conception
   records above; "Birth" rows are not counted toward the roll (count_records
   counts "Conception " markers), so a file still holds RECORDS_PER_FILE
   conceptions plus their births.

   Appearance values arrive as -1 when the companion does not know them (an
   immigrant, a founder, a birth whose father was never captured), and are
   printed as "(unknown)" rather than as a number a real villager could hold. */
/* `child_record` is the child's live villager record, or NULL when the caller
   has none to give. It is what the child's own likes, dislikes and skills are
   read from -- they are not derivable from the name and appearance values the
   other arguments carry. A NULL record simply omits those lines, so a caller
   that cannot supply one still logs a complete birth. */
static void tell_cause_of_death_birth(int game_id, const void *child_record);

/* How many babies the delivery that is creating this child holds, read from
   the mother's own litter field (VV2-VV5: the exe's birth splice calls
   WriteParentageBirth at the creation, between the litter compares that
   guard the twin and triplet creations, so the field is this delivery's).
   The mother is the one living villager carrying (the pregnancy field, the
   dword before the litter, still set: it is cleared after the last creation)
   with this name, head and body -- whatever their sex now, as a carrier's sex
   may be changed mid-pregnancy and an island event can make a man carry; none,
   or two, and the count is not known (-1).  The games write
   nothing for a single birth in VV1/VV2 (0 = one baby). */
static int delivery_litter(int game_id, const struct game_layout *g, const char *mother_name,
                           int mother_head, int mother_body) {
    const unsigned char *records = villager_table(game_id);
    int index, found = -1;
    char name[MAX_NAME_BYTES], want[MAX_NAME_BYTES];
    if (records == NULL || g->litter == 0u || mother_name == NULL || mother_name[0] == '\0'
        || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
        return -1;
    }
    copy_name_field((const unsigned char *)mother_name, want, sizeof want, g->name_capacity);
    for (index = 0; index < g->slots; ++index) {
        const unsigned char *r = records + g->record_base + (size_t)index * g->stride;
        if (*(const unsigned char *)(r + g->active) != 1 || vv_lookalike(g->stride, r)
            || *(const int *)(r + g->litter - 4u) == 0
            || (mother_head >= 0 && *(const int *)(r + g->head) != mother_head)
            || (mother_body >= 0 && *(const int *)(r + g->body) != mother_body)) {
            continue;
        }
        copy_name_field(r + g->name, name, sizeof name, g->name_capacity);
        if (strcmp(name, want) != 0) {
            continue;
        }
        if (found >= 0) {
            return -1;
        }
        found = index;
    }
    if (found < 0) {
        return -1;
    }
    index = *(const int *)(records + g->record_base + (size_t)found * g->stride + g->litter);
    return index < 1 ? 1 : index > 3 ? -1 : index;
}

/* PARENTS FOLLOW THEIR SEX (the owner, 2026-11-27: "make sure the parents appearances and names are fixed").
   The Lost Children to New Believers copy the villager who CARRIED into the newborn's Mother fields and the
   carrier's expected other parent into its Father fields, whatever their sex.  Villagers of any sex may carry (the
   owner, 2026-11-25), so a man who carried a woman's baby was recorded as the child's Mother and the woman as its
   Father -- and the Details screen drew each with the other sex's head and body sheets.  The rule:

     the two parents' sexes differ  -> the woman is the Mother and the man the Father, whoever carried; each
                                       keeps their own name, head and body (the two field groups trade places);
     the same sex                   -> the carrier stays the Mother, as the game recorded it.

   Decided at the birth splice, before anything names the child (its last name, its number, its Birth record): the
   carrier is the one living villager still carrying (the pregnancy field, as delivery_litter) whose name, head and
   body are the child's Mother fields; the other parent the one living villager whose name, head and body are its
   Father fields.  Only a male carrier and a female other parent, each found exactly once, swap; anything not
   certain (the other parent dead or gone, two villagers who answer to the fields) keeps the game's record. */
#define FOLLOW_NAME_BYTES 0x18u   /* the games' own parent-name copies are bounded at 0x18 */

static int follow_name_is(const unsigned char *field, const unsigned char *name) {
    return field[0] != 0 && strncmp((const char *)field, (const char *)name, FOLLOW_NAME_BYTES) == 0;
}

/* The one live record of `records` (not `not_this`) with this name, head and body, carrying when `carrying`; NULL
   when none, or two. */
static const unsigned char *follow_one(const struct game_layout *g, const unsigned char *records,
                                       const unsigned char *name, int head, int body, int carrying,
                                       const unsigned char *not_this) {
    const unsigned char *found = NULL;
    int index;
    for (index = 0; index < g->slots; ++index) {
        const unsigned char *r = records + g->record_base + (size_t)index * g->stride;
        if (r == not_this || *(const unsigned char *)(r + g->active) != 1 || vv_lookalike(g->stride, r)
            || (carrying && *(const int *)(r + g->litter - 4u) == 0)
            || *(const int *)(r + g->head) != head || *(const int *)(r + g->body) != body
            || !follow_name_is(name, r + g->name)) {
            continue;
        }
        if (found != NULL) {
            return NULL;
        }
        found = r;
    }
    return found;
}

/* The newborn `child` of `records` (game layout `g`) given the parents by sex; 1 when the two traded places, the
   carrier's name (now the Father) into `carrier` (`size` bytes). */
static int parents_follow_sex(const struct game_layout *g, const unsigned char *records, unsigned char *child,
                              char *carrier, size_t size) {
    const unsigned char *bearer, *other;
    unsigned char name[0x40];
    unsigned int span;
    int head, body;
    if (g == NULL || records == NULL || child == NULL || g->parent_father_name == 0u || g->litter < 4u
        || g->parent_mother_name <= g->parent_father_name) {
        return 0;
    }
    span = g->parent_mother_name - g->parent_father_name;   /* the two name fields, side by side */
    if (span > sizeof name) {
        return 0;
    }
    bearer = follow_one(g, records, child + g->parent_mother_name, *(const int *)(child + g->parent_mother_head),
                        *(const int *)(child + g->parent_mother_body), 1, child);
    if (bearer == NULL || *(const int *)(bearer + g->sex) != g->sex_male) {
        return 0;                       /* a woman carried, or the carrier is not certain: as the game wrote it */
    }
    other = follow_one(g, records, child + g->parent_father_name, *(const int *)(child + g->parent_father_head),
                       *(const int *)(child + g->parent_father_body), 0, child);
    if (other == NULL || other == bearer || *(const int *)(other + g->sex) != g->sex_female) {
        return 0;                       /* two men (the carrier stays the Mother), or the other is not certain */
    }
    memcpy(name, child + g->parent_father_name, span);
    memcpy(child + g->parent_father_name, child + g->parent_mother_name, span);
    memcpy(child + g->parent_mother_name, name, span);
    head = *(const int *)(child + g->parent_father_head);
    body = *(const int *)(child + g->parent_father_body);
    *(int *)(child + g->parent_father_head) = *(const int *)(child + g->parent_mother_head);
    *(int *)(child + g->parent_father_body) = *(const int *)(child + g->parent_mother_body);
    *(int *)(child + g->parent_mother_head) = head;
    *(int *)(child + g->parent_mother_body) = body;
    if (carrier != NULL && size > 0) {
        copy_name_field(child + g->parent_father_name, carrier, size, g->parent_name_capacity);
    }
    return 1;
}

/* The Birth record's note when the Father carried (parents_follow_sex, or a companion that gave the parents by sex
   itself: WriteParentageBirthCarried): the carrier and the Mother named, so a reader that pairs a pregnancy with its
   Birth -- the carrier's Conception names the carrier as its Mother -- still finds it.  Every reader matches the
   words up to "(named as the Father;" (CARRIED_BY_FATHER). */
#define CARRIED_BY_FATHER_FORMAT "  Note: Carried by %s, who is male (named as the Father; %s is named as the Mother)\n"

static void carried_by_father_note(const char *carrier, const char *mother, char *out, size_t size) {
    _snprintf(out, size, CARRIED_BY_FATHER_FORMAT, carrier, mother != NULL && mother[0] != '\0' ? mother : "(unknown)");
    out[size - 1] = '\0';
}

/* Whether the Birth record `text` says `name` carried it as its Father. */
static int birth_carried_by(const char *text, const char *name) {
    char line[MAX_NAME_BYTES + 64];
    _snprintf(line, sizeof line, "  Note: Carried by %s, who is male (named as the Father;", name);
    line[sizeof line - 1] = '\0';
    return strstr(text, line) != NULL;
}

/* The Birth record's "  Born as:" line for a delivery of `litter` babies
   (the owner, 2026-10-06: twins and triplets in the logs); empty when not
   known. */
static const char *born_as_line(int litter) {
    return litter == 1 ? "  Born as: Single birth\n"
         : litter == 2 ? "  Born as: Twin\n"
         : litter == 3 ? "  Born as: Triplet\n"
         : litter == 4 ? "  Born as: Golden Child\n  Age at birth: 100 (5 years old)\n"
         : "";     /* 4: A New Home's Golden Child (vv1_parentage), born at and kept at exactly 5 years (the owner, 2026-10-08; the owner's log: Lulu, 100) */
}

/* Skin Tones (when its row is on): the newborn in `child` gets the tone kept on the villager who carried it
   (`carrier_name`, found by name among the living: never a guess between two of one name) at the conception;
   a second or third baby of the same delivery copies the first (`first_of`, kept here for a few seconds).
   A carrier with no tone kept for the baby (a pregnancy from before the patch) is left to the DLL's own
   pass, which reads both parents' names -- except in A New Home, whose records name no parents: there the
   DLL's rule on the carrier's tone is the only inheritance there is. */
static void skin_tone_birth(int game_id, const char *carrier_name, const void *child) {
    static const void *last_carrier, *last_child;
    static DWORD last_tick;
    const struct game_layout *g = game_id >= GAME_VV1 && game_id <= GAME_VV5 ? layout_of(game_id) : NULL;
    const unsigned char *records = g != NULL ? villager_table(game_id) : NULL;
    const unsigned char *carrier = NULL;
    const void *first = NULL;
    DWORD now = GetTickCount();
    if (child == NULL || vvfp_skin_dll() == NULL || g == NULL || !layout_is_usable(g) || records == NULL
        || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
        return;
    }
    if (carrier_name != NULL && carrier_name[0] != '\0') {
        char key[MAX_NAME_BYTES];
        copy_name_field((const unsigned char *)carrier_name, key, sizeof key, father_key_width(g));
        carrier = find_record_by_name(g, records, key);
    }
    if (carrier != NULL && carrier == last_carrier && last_child != NULL && last_child != child
        && (DWORD)(now - last_tick) < 5000u) {
        first = last_child;                     /* a twin or triplet: the same delivery */
    }
    if (first == NULL && game_id != GAME_VV1 && (carrier == NULL || vvfp_skin_pending(game_id, carrier) == 0)) {
        return;
    }
    if (vvfp_skin_born(game_id, child, carrier, first, 1) != 0 && first == NULL) {
        last_carrier = carrier;
        last_child = child;
        last_tick = now;
    }
}

/* The Birth record's text (WriteParentageBirth's arguments), with `note`
   -- a whole "  Note: ...\n" line, or NULL -- after the parents: the
   backfill's "Recorded afterwards" (arrival_backfill.inc).  `litter` is the
   delivery's babies (1-3), 0 to read them from the mother now (a birth
   written at its creation), or -1 when not known (a backfilled birth).
   1 when composed. */
static int compose_birth(
    int game_id,
    const char *child_name, int child_head, int child_body,
    const char *mother_name, int mother_head, int mother_body,
    const char *father_name, int father_head, int father_body,
    const void *child_record,
    const char *note,
    int litter,
    char *text,
    size_t text_size
) {
    const struct game_layout *g;
    char child[MAX_NAME_BYTES];
    char mother[MAX_NAME_BYTES];
    char father[MAX_NAME_BYTES];
    char mh[32], mb[32], fh[32], fb[32];
    char child_likes[PREFERENCE_TEXT_MAX], child_dislikes[PREFERENCE_TEXT_MAX];
    char skills[512];
    char child_skin[64 + 96];          /* the "Skin tone:" line, then any twins line */
    char child_twins[96];
    const unsigned char *rec = (const unsigned char *)child_record;
    /* A birth recorded afterwards: the backfills' note (arrival_backfill.inc BIRTH_BACKFILL_NOTE and
       WriteParentageBirthAfterwards).  Not `litter < 0`: a birth written as it happens may not know its count
       of babies either (A New Home's companion passes -1 for a delivery it can not count), and it still names
       the tone (self-review of #916). */
    const int afterwards = note != NULL && strstr(note, "Recorded afterwards") != NULL;
    int written;

    /* EVERY GAME, not just VV1.

       This used to refuse anything but A New Home, on the reasoning
       that only VV1 needs a companion to recover parentage: VV2-VV5
       store both parents on the child's own record, and their
       Population log already prints them.

       That is true and beside the point. The owner's requirement is
       that all five games ship the same log format, so a Birth record
       VV1 writes has to be written by the other four as well. The
       facts being recoverable from another log is not a reason for
       this one to differ between games.

       The difference in where the parents come from is absorbed
       below: VV1 takes them from its arguments, VV2-VV5 read them
       from the child record the caller already supplies. */
    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)) {
        return 0;
    }

    /* THE CHILD'S OWN FIELDS, from its record when the caller has none.

       VV1 passes a real name and real values and is unchanged: an
       explicit argument always wins, and the record path engages only
       when the caller supplies nothing.

       It exists so a birth hook can pass just the game id and the
       child's record. Extracting the name and two integers in the
       hook instead would mean hand-written assembly inside a cave's
       byte budget, in four games, to produce facts this function is
       already holding a pointer to. */
    if (rec != NULL && (child_name == NULL || child_name[0] == '\0')) {
        child_name = (const char *)(rec + g->name);
        if (child_head < 0) {
            child_head = *(const int *)(rec + g->head);
        }
        if (child_body < 0) {
            child_body = *(const int *)(rec + g->body);
        }
    }
    if (child_name == NULL || child_name[0] == '\0') {
        return 0;         /* no name from either source: not a villager */
    }
    copy_name_field((const unsigned char *)child_name, child, sizeof(child), g->name_capacity);

    /* WHERE THE PARENTS COME FROM, per game.

       VV1 stores none on the record, so parent_father_name is 0 there
       and its caller's arguments are the only source -- unchanged.

       VV2-VV5 keep both parents on the CHILD's own record for life.
       When the caller names no parent, they are read from `rec`,
       which is the child record the caller already passes for the
       likes, dislikes and skills below. An explicit argument still
       wins, so a future caller that knows better is not overridden.

       The offsets were verified against all four running games over
       370 living villagers: no malformed name, and no name resolving
       as both a father and a mother across 96 distinct parents. */
    if (rec != NULL && g->parent_father_name != 0u) {
        if (mother_name == NULL || mother_name[0] == '\0') {
            mother_name = (const char *)(rec + g->parent_mother_name);
            if (mother_head < 0) {
                mother_head = *(const int *)(rec + g->parent_mother_head);
            }
            if (mother_body < 0) {
                mother_body = *(const int *)(rec + g->parent_mother_body);
            }
        }
        if (father_name == NULL || father_name[0] == '\0') {
            father_name = (const char *)(rec + g->parent_father_name);
            if (father_head < 0) {
                father_head = *(const int *)(rec + g->parent_father_head);
            }
            if (father_body < 0) {
                father_body = *(const int *)(rec + g->parent_father_body);
            }
        }
    }

    if (mother_name != NULL && mother_name[0] != '\0') {
        copy_name_field((const unsigned char *)mother_name, mother, sizeof(mother), g->name_capacity);
    } else {
        memcpy(mother, "(unknown)", 10);
    }
    if (father_name != NULL && father_name[0] != '\0') {
        copy_name_field((const unsigned char *)father_name, father, sizeof(father), g->name_capacity);
    } else {
        memcpy(father, "(unknown)", 10);
    }
#define VV1_BIRTH_FIELD(out, value) do { \
        if ((value) < 0) { memcpy((out), "(unknown)", 10); } \
        else { _snprintf((out), sizeof(out), "%d", (value)); (out)[sizeof(out) - 1] = '\0'; } \
    } while (0)
    VV1_BIRTH_FIELD(mh, mother_head);
    VV1_BIRTH_FIELD(mb, mother_body);
    VV1_BIRTH_FIELD(fh, father_head);
    VV1_BIRTH_FIELD(fb, father_body);
#undef VV1_BIRTH_FIELD

    /* The child's own preferences and skills, read from its live record. A
       caller with no record to give passes NULL, and then these read as
       "(none)" and the Skills block is empty rather than the birth being
       dropped. */
    preference_text(g, rec, g->likes, child_likes, sizeof child_likes);
    preference_text(g, rec, g->dislikes, child_dislikes, sizeof child_dislikes);
    skill_text(g, rec, skills, sizeof skills);
    if (litter == 0) {
        litter = delivery_litter(game_id, g, mother_name, mother_head, mother_body);
    }
    /* Skin Tones (the owner, 2026-12-03: "record skin tone in all logs"): the newborn's tone (BIRTH_LINE in
       src/vv_skin_tones.py), as given at the birth -- the tone rolled at the conception.  Only for a birth
       written as it happens: a birth recorded afterwards (the backfills' "Recorded afterwards") names no tone, whatever the villager's is
       now (a tone may have been changed since). */
    child_skin[0] = '\0';
    if (rec != NULL && !afterwards) {
        (void)vvfp_skin_log_line(game_id, rec, "    ", child_skin, 64);
        /* ...and, for a baby of twins or triplets, the one Twins and triplets outcome its delivery rolled (the
           owner's rule that everything is logged; native/shared/skin_tone.h vvfp_skin_twins_line). */
        if (child_skin[0] != '\0'
            && vvfp_skin_twins_line(game_id, rec, litter, "    ", child_twins, (int)sizeof child_twins)[0] != '\0') {
            lstrcatA(child_skin, child_twins);
        }
    }

    written = _snprintf(
        text, text_size,
        "Birth\n"
        "  Child: %s\n"
        "    Sex: %s\n"
        "    Head: %d\n"
        "    Body: %d\n"
        "%s"
        "    Likes: %s\n"
        "    Dislikes: %s\n"
        "%s"
        "  Mother: %s\n"
        "    Head: %s\n"
        "    Body: %s\n"
        "  Father: %s\n"
        "    Head: %s\n"
        "    Body: %s\n"
        "%s"
        "%s"
        "%s"
        "\n",
        child, sex_text(g, rec), child_head, child_body, child_skin, child_likes, child_dislikes, skills,
        mother, mh, mb,
        father, fh, fb,
        born_as_line(litter),
        /* New Believers: a baby born among the Heathens ("VVFP Heathen Aging.dll") is a Heathen. */
        faction_line_of(game_id, rec),
        note != NULL ? note : ""
    );
    if (written < 0 || (size_t)written >= text_size) {
        return 0;
    }
    return 1;
}

/* The village's save slot for VVFP Last Names (and Number Names): the slot the
   game itself saves the village on screen to -- its save manager's own field,
   which the slot menu sets before it loads or creates a village there
   (native/shared/game_save_slot.h) -- or 0 when the game has no save manager
   yet; the DLL then finds the slot from the parents' names.

   NEVER the " (Save N)" of the village header last published
   (vv_village_recall), as this did before: that header is published only when
   a village is SAVED, so after the player saves one village and loads another
   in the same session it still names the first one until the second is saved
   -- and the load's catch-up, where most births happen, comes before that
   save.  Those births read the other slot's Last Names record: its village
   rule and none of this village's own rules.  The owner's Secret City,
   2026-10-30/31: three times Save 2 was saved and Save 1 loaded in the same
   session (Village History: Save 2 at 22:07:21, Save 1 at 22:11:45; 23:46:36,
   23:46:47; 15:10:35, 15:12:05), and each time the catch-up's babies read
   Save 2's record ("From the father", no villager lines) instead of Save 1's,
   where Pio Bandele's own rule was 50:50 -- all 37 of his children were born
   Bandele. */
static int game_slot_now(int game_id) {
    const unsigned char *const volatile *at;
    const unsigned char *manager;
    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    at = VV_GAME_SAVE_MANAGER_AT(game_id);
    if (!memory_is_readable((const void *)at, sizeof *at)) {
        return 0;
    }
    manager = *at;
    if (manager == NULL || !memory_is_readable(manager + VV_GAME_SAVE_SLOT_FIELD[game_id], sizeof(int))) {
        return 0;
    }
    return vv_game_save_slot(game_id);
}

static int game_has_save_manager(int game_id) {
    const unsigned char *const volatile *at;
    const unsigned char *manager;
    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    at = VV_GAME_SAVE_MANAGER_AT(game_id);
    if (!memory_is_readable((const void *)at, sizeof *at)) {
        return 0;
    }
    manager = *at;
    return manager != NULL && memory_is_readable(manager + VV_GAME_SAVE_SLOT_FIELD[game_id], sizeof(int));
}

/* The slot whose per-save files (Custom Titles, Former Heathens) are the village on screen's: the
   game's own slot (game_slot_now), 0 -- no file, no title -- while it has none.  Never the
   " (Save N)" of the header last published, which still names the village saved last after the
   player loads another (see game_slot_now): that read the other village's Custom Titles during
   this one's catch-up.  Only with no save manager to read at all (before the game builds it, and
   in the native harnesses that load this DLL into a process of their own) is the published header
   used, as it was before. */
static int village_files_slot(int game_id) {
    char village[VV_VILLAGE_NAME_MAX + 32];
    if (game_has_save_manager(game_id)) {
        return game_slot_now(game_id);
    }
    return vv_village_recall(village, sizeof village) ? vv_log_header_slot(village) : 0;
}

static int last_names_slot(int game_id) {
    return game_slot_now(game_id);
}

/* The game whose layout `g` is (relook_last_name is handed the layout). */
static int game_of_layout(const struct game_layout *g) {
    int game_id;
    for (game_id = GAME_VV1; game_id <= GAME_VV5; ++game_id) {
        if (layout_of(game_id) == g) {
            return game_id;
        }
    }
    return 0;
}

typedef int (__stdcall *rule_last_name_t)(char *name, unsigned int room, const char *father, int father_head,
                                           int father_body, const char *mother, int mother_head,
                                           int mother_body, int slot);
typedef int (__stdcall *rule_last_name3_t)(char *name, unsigned int room, const char *father, int father_head,
                                            int father_body, const char *mother, int mother_head,
                                            int mother_body, int slot, const unsigned char *table,
                                            unsigned int stride, int slots, unsigned int active,
                                            unsigned int name_at, unsigned int capacity);

/* The Lost Children to New Believers, at the child's creation: its name made
   its first name and the last name the player's rule gives (Repair Saves &
   Logs' "Last names come from", and a parent's own rule; VVFP Last Names'
   VvfpRuleLastName2), from the parents the game keeps on its record -- their
   names, heads and bodies, as the Birth record shows them -- before the Birth
   record or anything else names it (the owner, 2026-10-08: babies named for
   their mother's family number, not by the rule -- "fix it").  A New Home's
   companion does the same at its own birth hook, with the parents it
   recorded.  The villager table goes along (VvfpRuleLastName3), so "Random
   from the existing Village Names" counts the last names of the villagers in
   the game at the birth; a Last Names DLL of an earlier build, without it, is
   asked by VvfpRuleLastName2 as before. */
static void rule_last_name(int game_id, unsigned char *rec) {
    static int state;             /* 0 not tried, 1 resolved, -1 unavailable */
    static rule_last_name_t rule;
    static rule_last_name3_t rule3;
    const struct game_layout *g;
    const unsigned char *records;
    char father[MAX_NAME_BYTES], mother[MAX_NAME_BYTES];
    if (game_id < GAME_VV2 || game_id > GAME_VV5 || rec == NULL) {
        return;
    }
    if (state == 0) {
        HMODULE dll = GetModuleHandleA("VVFP Last Names.dll");
        rule3 = dll ? (rule_last_name3_t)GetProcAddress(dll, "VvfpRuleLastName3") : NULL;
        rule = dll && rule3 == NULL ? (rule_last_name_t)GetProcAddress(dll, "VvfpRuleLastName2") : NULL;
        state = rule3 != NULL || rule != NULL ? 1 : -1;
    }
    g = layout_of(game_id);
    if (state != 1 || !layout_is_usable(g) || g->parent_father_name == 0u) {
        return;
    }
    copy_name_field(rec + g->parent_father_name, father, sizeof father, g->name_capacity);
    copy_name_field(rec + g->parent_mother_name, mother, sizeof mother, g->name_capacity);
    if (rule3 != NULL) {
        records = villager_table(game_id);
        rule3((char *)(rec + g->name), g->name_capacity,
              father, *(const int *)(rec + g->parent_father_head), *(const int *)(rec + g->parent_father_body),
              mother, *(const int *)(rec + g->parent_mother_head), *(const int *)(rec + g->parent_mother_body),
              last_names_slot(game_id), records != NULL ? records + g->record_base : NULL, g->stride, g->slots,
              g->active, g->name, g->name_capacity);
        return;
    }
    rule((char *)(rec + g->name), g->name_capacity,
         father, *(const int *)(rec + g->parent_father_head), *(const int *)(rec + g->parent_father_body),
         mother, *(const int *)(rec + g->parent_mother_head), *(const int *)(rec + g->parent_mother_body),
         last_names_slot(game_id));
}

typedef int (__stdcall *number_new_name_t)(int game, unsigned char *child, const unsigned char *first,
                                           unsigned int stride, int slots, unsigned int active,
                                           unsigned int name, unsigned int capacity, int slot);

/* The Lost Children to New Believers, at the child's creation, after its last
   name: a child whose full name a living villager already has is numbered at
   once ("VVFP Number Names.dll" VvfpNumberNewName, the village's "Number
   villagers who share a name automatically", on by default; the owner,
   2026-10-20), before the Birth record or anything else names it.  The
   companion is loaded by its full path from the patcher's folder (shipped with
   this log); without it nothing changes. */
static void number_new_name(int game_id, unsigned char *rec) {
    static int state;             /* 0 not tried, 1 resolved, -1 unavailable */
    static number_new_name_t number;
    const struct game_layout *g;
    const unsigned char *records;
    if (game_id < GAME_VV2 || game_id > GAME_VV5 || rec == NULL) {
        return;
    }
    if (state == 0) {
        HMODULE dll = vvfp_load_patcher_dll("VVFP Number Names.dll");
        number = dll ? (number_new_name_t)GetProcAddress(dll, "VvfpNumberNewName") : NULL;
        state = number ? 1 : -1;
    }
    g = layout_of(game_id);
    records = villager_table(game_id);
    if (state != 1 || !layout_is_usable(g) || records == NULL || !is_record_slot(g, records, rec)) {
        return;
    }
    (void)number(game_id, rec, records + g->record_base, g->stride, g->slots, g->active, g->name,
                 g->name_capacity, last_names_slot(game_id));
}

typedef int (__stdcall *relook_last_name_t)(const char *name, int male, int old_head, int old_body, int new_head,
                                             int new_body, int slot);

/* An "Appearance changed" record (Change Appearance, the Island Events log --
   a Custom Island Event's change too): the villager's own last-name rule,
   kept by name, head, body and sex, follows them to the new looks at once
   (VVFP Last Names' VvfpRelookLastName), so the births before the next
   Repair still find it.  `before` is the record's own "  Old head: ..\n  Old
   body: ..\n  New head: ..\n  New body: ..\n" lines.  Nothing happens without
   the Last Names DLL. */
static void relook_last_name(const struct game_layout *g, const unsigned char *record, const char *before) {
    static int state;             /* 0 not tried, 1 resolved, -1 unavailable */
    static relook_last_name_t relook;
    char name[MAX_NAME_BYTES];
    int oh, ob, nh, nb, male;
    if (state == 0) {
        HMODULE dll = GetModuleHandleA("VVFP Last Names.dll");
        relook = dll ? (relook_last_name_t)GetProcAddress(dll, "VvfpRelookLastName") : NULL;
        state = relook ? 1 : -1;
    }
    if (state != 1 || before == NULL
        || sscanf_s(before, "  Old head: %d\n  Old body: %d\n  New head: %d\n  New body: %d", &oh, &ob, &nh, &nb) != 4) {
        return;
    }
    male = strcmp(sex_text(g, record), "Male") == 0;
    if (!male && strcmp(sex_text(g, record), "Female") != 0) {
        return;
    }
    copy_villager_name(g, record, name, sizeof name);
    (void)relook(name, male, oh, ob, nh, nb, last_names_slot(game_of_layout(g)));
}

/* The "Appearance changed" records written since the process began, by villager name and the looks
   they changed to: VVFP Cause of Death's save-time roster asks (AppearanceAlreadyLogged) before it
   logs a look change the game made on its own, so Change Appearance's and the Island Events log's
   own records are never written twice. */
#define LOOK_NOTES 1024    /* 256 villagers, each changed a few times between two saves */
static struct { int game; char name[MAX_NAME_BYTES]; int sex, oh, ob, nh, nb; } look_notes[LOOK_NOTES];
static int look_note_next;

/* The "Name changed" records written since the process began, by the old name and the new one (the
   record's own villager): VVFP Cause of Death's save-time roster asks (NameChangeAlreadyLogged) before
   it logs a rename it found between two saves in The Lost Children to New Believers, so the records A
   New Home's parentage companion, Last Names and the Custom Island Event write themselves are never
   written twice.  Spent with the look notes (AppearanceNotesSpent). */
#define NAME_NOTES 512
static struct { int game; char was[MAX_NAME_BYTES]; char now[MAX_NAME_BYTES]; } name_notes[NAME_NOTES];
static int name_note_next;

/* The save has caught up with every look and name noted for this game: start the next save's notes empty,
   so a look changed back and forth is seen again (VVFP Cause of Death, once its roster is written). */
__declspec(dllexport) int __stdcall AppearanceNotesSpent(int game_id) {
    int i;
    for (i = 0; i < LOOK_NOTES; ++i) {
        if (look_notes[i].game == game_id) {
            look_notes[i].game = 0;
        }
    }
    for (i = 0; i < NAME_NOTES; ++i) {
        if (name_notes[i].game == game_id) {
            name_notes[i].game = 0;
        }
    }
    return 1;
}

/* A "Name changed" record being written: its "  Old name: ..." line (`before`) and the villager's name
   now, noted for NameChangeAlreadyLogged. */
static void note_name_logged(const struct game_layout *g, const unsigned char *record, const char *before) {
    const char *old = before != NULL ? strstr(before, "  Old name: ") : NULL;
    size_t n = 0;
    if (old == NULL) {
        return;
    }
    old += 12;
    while (old[n] != '\0' && old[n] != '\n' && n + 1 < MAX_NAME_BYTES) {
        ++n;
    }
    name_notes[name_note_next].game = game_of_layout(g);
    memcpy(name_notes[name_note_next].was, old, n);
    name_notes[name_note_next].was[n] = '\0';
    copy_villager_name(g, record, name_notes[name_note_next].now, sizeof name_notes[0].now);
    name_note_next = (name_note_next + 1) % NAME_NOTES;
}

/* Follow the "Name changed" notes of `game_id` from `old_name` towards `name` (A -> B, B -> C): 1 when
   they reach it.  `*at` ends at the last name the notes lead to (`old_name` with none). */
static int name_chain(int game_id, const char *old_name, const char *name, char *at, size_t at_size) {
    int i, step;
    strncpy_s(at, at_size, old_name, _TRUNCATE);
    for (step = 0; step < NAME_NOTES && strcmp(at, name) != 0; ++step) {
        int next = -1;
        for (i = 0; i < NAME_NOTES; ++i) {
            if (name_notes[i].game == game_id && strcmp(name_notes[i].was, at) == 0
                && strcmp(name_notes[i].now, at) != 0) {
                if (strcmp(name_notes[i].now, name) == 0) {
                    next = i;             /* a note straight to the name now */
                    break;
                }
                if (next < 0) {
                    next = i;
                }
            }
        }
        if (next < 0) {
            return 0;
        }
        strncpy_s(at, at_size, name_notes[next].now, _TRUNCATE);
    }
    return strcmp(at, name) == 0 && step > 0;
}

/* 1 when "Name changed" records written since the last save lead from `old_name` to the villager's name
   now, a rename or a chain of them (A -> B, B -> C). */
__declspec(dllexport) int __stdcall NameChangeAlreadyLogged(int game_id, const void *record, const char *old_name) {
    char name[MAX_NAME_BYTES], at[MAX_NAME_BYTES];
    const struct game_layout *g = game_id >= GAME_VV1 && game_id <= GAME_VV5 ? layout_of(game_id) : NULL;
    if (g == NULL || record == NULL || old_name == NULL || !layout_is_usable(g)) {
        return 0;
    }
    copy_villager_name(g, (const unsigned char *)record, name, sizeof name);
    return name_chain(game_id, old_name, name, at, sizeof at);
}

__declspec(dllexport) int __stdcall WriteVillageRecord(int, int, const void *, int, const char *, const char *, int);

/* VVFP Cause of Death, right after a save: a villager's change record (the kinds after MASK: "Title earned"...)
   for what the save-time roster found changed since the last save.  The save holds it already, so it is written
   now (never held for the next save: a game closed before that save would lose it while the save keeps the
   change). */
__declspec(dllexport) int __stdcall VillageRecordAtSave(int game_id, int kind, const void *record, const char *before) {
    int written;
    if (!kind_is_change(kind)) {
        return 0;
    }
    look_at_save = 1;
    written = WriteVillageRecord(game_id, kind, record, 1, before, NULL, 1);
    look_at_save = 0;
    return written;
}

/* VVFP Cause of Death, right after a save: a "Name changed" record for a villager the save-time roster
   found under a new name (`before`: "  Old name: ..\n  Age: ..\n", as A New Home's parentage companion
   writes it).  The save holds the new name already, so it is written now.  When records written since
   the last save lead part of the way (A -> B logged, B -> C not), the record starts where they end
   (Old name: B), so a chain of records always leads to the name now. */
__declspec(dllexport) int __stdcall NameChangedAtSave(int game_id, const void *record, const char *before) {
    char old[MAX_NAME_BYTES], name[MAX_NAME_BYTES], at[MAX_NAME_BYTES], line[2 * MAX_NAME_BYTES + 64];
    const struct game_layout *g = game_id >= GAME_VV1 && game_id <= GAME_VV5 ? layout_of(game_id) : NULL;
    const char *p = before != NULL ? strstr(before, "  Old name: ") : NULL;
    const char *rest;
    size_t n = 0;
    int written;
    if (g == NULL || record == NULL || p == NULL || !layout_is_usable(g)) {
        return 0;
    }
    p += 12;
    while (p[n] != '\0' && p[n] != '\n' && n + 1 < sizeof old) {
        ++n;
    }
    memcpy(old, p, n);
    old[n] = '\0';
    rest = p + n;
    copy_villager_name(g, (const unsigned char *)record, name, sizeof name);
    if (name_chain(game_id, old, name, at, sizeof at)) {
        return 0;                         /* logged already */
    }
    if (strcmp(at, old) != 0) {
        _snprintf_s(line, sizeof line, _TRUNCATE, "  Old name: %s%s", at, rest);
        before = line;
    }
    look_at_save = 1;
    written = WriteVillageRecord(game_id, KIND_NAME_CHANGE, record, 1, before, NULL, 1);
    look_at_save = 0;
    return written;
}

static void note_appearance_logged(const struct game_layout *g, const unsigned char *record, const char *before) {
    int oh, ob, nh, nb;
    if (before == NULL
        || sscanf_s(before, "  Old head: %d\n  Old body: %d\n  New head: %d\n  New body: %d", &oh, &ob, &nh, &nb) != 4) {
        return;
    }
    if (oh == nh && ob == nb) {
        /* A record that changes no look (a sex change, a gender presentation, a head look: native/shared/
           look_change_log.h) is no transition: noted, it would be a self-loop AppearanceAlreadyLogged could
           follow instead of the real A -> C (Codex, #784). */
        return;
    }
    look_notes[look_note_next].game = game_of_layout(g);
    copy_villager_name(g, record, look_notes[look_note_next].name, sizeof look_notes[0].name);
    look_notes[look_note_next].sex = *(const int *)(record + g->sex);
    look_notes[look_note_next].oh = oh;
    look_notes[look_note_next].ob = ob;
    look_notes[look_note_next].nh = nh;
    look_notes[look_note_next].nb = nb;
    look_note_next = (look_note_next + 1) % LOOK_NOTES;
}

/* 1 when "Appearance changed" records written for this villager (name and sex) lead from the old
   looks to the new ones, a change or a chain of them (A -> B, B -> C). */
__declspec(dllexport) int __stdcall AppearanceAlreadyLogged(int game_id, const void *record, int old_head,
                                                            int old_body, int new_head, int new_body) {
    char name[MAX_NAME_BYTES];
    const struct game_layout *g = game_id >= GAME_VV1 && game_id <= GAME_VV5 ? layout_of(game_id) : NULL;
    int i, step, sex, head = old_head, body = old_body;
    if (g == NULL || record == NULL || !layout_is_usable(g)) {
        return 0;
    }
    copy_villager_name(g, (const unsigned char *)record, name, sizeof name);
    sex = *(const int *)((const unsigned char *)record + g->sex);
    for (step = 0; step < LOOK_NOTES && (head != new_head || body != new_body); ++step) {
        int next = -1;
        for (i = 0; i < LOOK_NOTES; ++i) {
            if (look_notes[i].game == game_id && look_notes[i].sex == sex && look_notes[i].oh == head
                && look_notes[i].ob == body && strcmp(look_notes[i].name, name) == 0) {
                if (look_notes[i].nh == new_head && look_notes[i].nb == new_body) {
                    return 1;             /* a note straight to the look wanted */
                }
                if (look_notes[i].nh == head && look_notes[i].nb == body) {
                    continue;             /* a self-loop leads nowhere (Codex, #784) */
                }
                if (next < 0) {
                    next = i;
                }
            }
        }
        if (next < 0) {
            return 0;
        }
        head = look_notes[next].nh;
        body = look_notes[next].nb;
    }
    return head == new_head && body == new_body && step > 0;   /* a cycle or a dead end is a miss */
}

/* A VILLAGER'S SEX CHANGED (native/shared/sex_change.h): `record` live (the new sex), `before` as it was.  The
   "Appearance changed" records noted for them (name and sex) stay theirs, so VVFP Cause of Death's save-time
   roster does not log a look change already in the log a second time.  (The change's own "Appearance changed"
   record, with its "Old sex" / "New sex" lines, comes through WriteVillageRecord after this.)  1 when a note
   was carried. */
__declspec(dllexport) int __stdcall VvfpVillagerSexChanged(int game_id, int slot, const void *record,
                                                           const void *before) {
    char name[MAX_NAME_BYTES];
    const struct game_layout *g = game_id >= GAME_VV1 && game_id <= GAME_VV5 ? layout_of(game_id) : NULL;
    int i, was, now, carried = 0;
    (void)slot;
    if (g == NULL || record == NULL || before == NULL || !layout_is_usable(g)
        || !memory_is_readable(record, g->stride) || !memory_is_readable(before, g->stride)) {
        return 0;
    }
    copy_villager_name(g, (const unsigned char *)record, name, sizeof name);
    was = *(const int *)((const unsigned char *)before + g->sex);
    now = *(const int *)((const unsigned char *)record + g->sex);
    if (was == now) {
        return 0;
    }
    for (i = 0; i < LOOK_NOTES; ++i) {
        if (look_notes[i].game == game_id && look_notes[i].sex == was && strcmp(look_notes[i].name, name) == 0) {
            look_notes[i].sex = now;
            carried = 1;
        }
    }
    return carried;
}

/* VVFP Cause of Death, right after a save: an "Appearance changed" record for a look the game itself
   changed since the last save (`before` as WriteVillageRecord's kind 7).  The save holds the new look
   already, so it is written now; the log never runs ahead of the save. */
__declspec(dllexport) int __stdcall WriteVillageRecord(int, int, const void *, int, const char *, const char *, int);

__declspec(dllexport) int __stdcall AppearanceChangedAtSave(int game_id, const void *record, const char *before) {
    int written;
    look_at_save = 1;
    written = WriteVillageRecord(game_id, KIND_APPEARANCE, record, 1, before, NULL, 0);
    look_at_save = 0;
    return written;
}

/* The note WriteParentageBirthCarried gives the Birth record being written (a whole "  Note: ...\n" line), or
   NULL. */
static const char *g_birth_note;
/* WriteParentageBirthCarried's carrier (a man), or NULL. */
static const char *g_birth_carrier;

/* WriteParentageBirth with the delivery's babies given: 1-3, or -1 when not
   known (no "Born as" line). */
__declspec(dllexport) int __stdcall WriteParentageBirthLitter(
    int game_id,
    const char *child_name, int child_head, int child_body,
    const char *mother_name, int mother_head, int mother_body,
    const char *father_name, int father_head, int father_body,
    const void *child_record,
    int litter
) {
    const char *note = g_birth_note;
    char text[RECORD_TEXT_MAX];
    char carried[MAX_NAME_BYTES * 2 + 96];
    char tone_carrier[MAX_NAME_BYTES];     /* who carried, for the skin tone (skin_tone_birth) */
    tone_carrier[0] = '\0';
    if (g_birth_carrier != NULL) {
        lstrcpynA(tone_carrier, g_birth_carrier, sizeof tone_carrier);
    } else if (mother_name != NULL) {
        lstrcpynA(tone_carrier, mother_name, sizeof tone_carrier);
    }
    if (child_name == NULL || child_name[0] == '\0') {   /* the record is the name: the exe's splices */
        const struct game_layout *g = layout_of(game_id);
        const unsigned char *records = villager_table(game_id);
        char carrier[MAX_NAME_BYTES];
        unsigned char *rec = (unsigned char *)child_record;
        if (rec != NULL && game_id >= GAME_VV2 && game_id <= GAME_VV5 && layout_is_usable(g)
            && records != NULL && memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)
            && is_record_slot(g, records, rec)) {
            /* The game recorded the carrier as the Mother, before the parents follow their sexes. */
            copy_name_field(rec + g->parent_mother_name, tone_carrier, sizeof tone_carrier,
                            g->parent_name_capacity);
            /* The delivery's babies first, from the carrier the game recorded as the Mother (delivery_litter),
               then the parents by sex (parents_follow_sex) -- before the last name and the number, which read
               the parents. */
            if (litter == 0) {
                litter = delivery_litter(game_id, g, (const char *)(rec + g->parent_mother_name),
                                         *(const int *)(rec + g->parent_mother_head),
                                         *(const int *)(rec + g->parent_mother_body));
            }
            if (note == NULL && parents_follow_sex(g, records, rec, carrier, sizeof carrier)) {
                char mother[MAX_NAME_BYTES];
                copy_name_field(rec + g->parent_mother_name, mother, sizeof mother, g->parent_name_capacity);
                carried_by_father_note(carrier, mother, carried, sizeof carried);
                note = carried;
            }
        }
        rule_last_name(game_id, (unsigned char *)child_record);
        number_new_name(game_id, (unsigned char *)child_record);
    }
    skin_tone_birth(game_id, tone_carrier, child_record);    /* after any new name: the tone follows it */
    if (!compose_birth(game_id, child_name, child_head, child_body, mother_name, mother_head,
                       mother_body, father_name, father_head, father_body, child_record, note,
                       litter, text, sizeof text)) {
        return 0;
    }
    /* The Unaccounted Villagers reconciliation counts this child as a known
       arrival, whether or not the record could be filed now. */
    tell_cause_of_death_birth(game_id, child_record);
    /* The child is the villager a held birth is re-checked against. */
    {
        int result;
        g_birth_child = (const unsigned char *)child_record;
        result = emit_record(game_id, KIND_BIRTH, NULL, text);
        g_birth_child = NULL;
        return result;
    }
}

/* WriteParentageBirthLitter for a companion that gave the newborn's parents by sex itself (the owner,
   2026-11-27; parents_follow_sex): `carried_by`, when not empty, is the carrier -- a man, now the child's Father --
   and the record says so (CARRIED_BY_FATHER_FORMAT).  A New Home's Show Parents companion and New Believers'
   Heathen births ("VVFP Heathen Aging.dll") call it; NULL or "" is WriteParentageBirthLitter exactly. */
__declspec(dllexport) int __stdcall WriteParentageBirthCarried(
    int game_id,
    const char *child_name, int child_head, int child_body,
    const char *mother_name, int mother_head, int mother_body,
    const char *father_name, int father_head, int father_body,
    const void *child_record,
    int litter,
    const char *carried_by
) {
    char carried[MAX_NAME_BYTES * 2 + 96];
    char carrier[MAX_NAME_BYTES];
    char mother[MAX_NAME_BYTES];
    const struct game_layout *g = game_id >= GAME_VV1 && game_id <= GAME_VV5 ? layout_of(game_id) : NULL;
    const char *note = NULL;
    int result;
    if (carried_by != NULL && carried_by[0] != '\0' && g != NULL && layout_is_usable(g)) {
        copy_name_field((const unsigned char *)carried_by, carrier, sizeof carrier, g->name_capacity);
        mother[0] = '\0';
        if (mother_name != NULL && mother_name[0] != '\0') {
            copy_name_field((const unsigned char *)mother_name, mother, sizeof mother, g->name_capacity);
        } else if (child_record != NULL && g->parent_mother_name != 0u) {
            copy_name_field((const unsigned char *)child_record + g->parent_mother_name, mother, sizeof mother,
                            g->parent_name_capacity);
        }
        carried_by_father_note(carrier, mother, carried, sizeof carried);
        note = carried;
    }
    g_birth_note = note;
    g_birth_carrier = note != NULL ? carrier : NULL;
    result = WriteParentageBirthLitter(game_id, child_name, child_head, child_body, mother_name, mother_head,
                                       mother_body, father_name, father_head, father_body, child_record, litter);
    g_birth_note = NULL;
    g_birth_carrier = NULL;
    return result;
}

/* A New Home: the Birth record of a villager the Births log has none for,
   written afterwards by the VV1 Parentage companion's cross-check from its
   parentage file (vv1_crosscheck.inc) -- the record The Lost Children to New
   Believers write from the save (arrival_backfill.inc), with the same
   "Note: Recorded afterwards (born before this log existed)" and no
   "Born as" line (how many came together is not known).  1 when written or
   held for the next save. */
__declspec(dllexport) int __stdcall WriteParentageBirthAfterwards(
    int game_id,
    const char *child_name, int child_head, int child_body,
    const char *mother_name, int mother_head, int mother_body,
    const char *father_name, int father_head, int father_body,
    const void *child_record
) {
    char text[RECORD_TEXT_MAX];
    /* Every game compose_birth accepts: only A New Home's companion calls it,
       but the record is the one all five write. */
    if (!compose_birth(game_id, child_name, child_head, child_body, mother_name, mother_head,
                          mother_body, father_name, father_head, father_body, child_record,
                          /* arrival_backfill.inc's BIRTH_BACKFILL_NOTE, word for word */
                          "  Note: Recorded afterwards (born before this log existed)\n",
                          -1, text, sizeof text)) {
        return 0;
    }
    return emit_record(game_id, KIND_BIRTH, NULL, text);
}

__declspec(dllexport) int __stdcall WriteParentageBirth(
    int game_id,
    const char *child_name, int child_head, int child_body,
    const char *mother_name, int mother_head, int mother_body,
    const char *father_name, int father_head, int father_body,
    const void *child_record
) {
    /* The Lost Children to New Believers call this from the executable's
       birth splice, at the child's creation: the mother's litter field is
       this delivery's (0 = read it).  A New Home's companion writes a frame
       later, after the delivery cleared it (0x42F0C7), and passes the count
       it saw through WriteParentageBirthLitter instead. */
    return WriteParentageBirthLitter(game_id, child_name, child_head, child_body, mother_name,
                                     mother_head, mother_body, father_name, father_head,
                                     father_body, child_record, game_id == 1 ? -1 : 0);
}

/* The villager's custom title (Story / Cheat Upgrades' Custom Island Event),
   for the "  Custom title:" line the Village Population and History pages
   print under the name.  The owner (2026-10-06): custom titles belong in the
   villager logs too.

   The titles are kept per save slot (native/shared/custom_titles.h); the
   slot is the game's own, the village on screen's (village_files_slot) --
   no longer the " (Save <n>)" of the header last published, which after
   saving one village and loading another named the first one, so the
   second's catch-up read the first's titles.

   A LIVE RECORD (one of the game's villager records, `departed` 0) is given
   the entry bound to its own record index, by native/shared/
   custom_title_shown.h's rule, the Story companion's own (story_titles.inc
   titles_could_be): its fingerprint (name, likes, dislikes) is the record's,
   and -- the entry's looks known -- this villager is the only one present
   whose head, body and sex are the entry's and whose age and skills are no
   lower, so twins with one name, likes and dislikes each keep their own
   title, as the villager panel shows them; identical twins neither (never a
   guess).  An entry whose looks are not known yet (a version 2 file) is
   shown only while no other present villager carries its fingerprint.

   A DEPARTED villager's record is a rebuilt copy with no index: the one
   entry with its identity is used -- by identity alone -- and none when two
   entries, or a present villager too, carry that identity.  No file, an
   unreadable file, no header or no match: no line. */
static int record_custom_title(int game_id, const struct game_layout *g,
                               const unsigned char *record, const unsigned char *records,
                               int departed, char *out, size_t out_size) {
    static unsigned char data[VV_TITLES_FILE_MAX];
    static vv_custom_title titles[VV_TITLES_MAX];
    char folder[MAX_PATH];
    char path[MAX_PATH];
    vv_titles_check check;
    unsigned int identity;
    HANDLE h;
    DWORD got = 0;
    int count, i, found = -1, slot;
    out[0] = '\0';
    if (g->likes == 0u || g->dislikes == 0u || g->preference_slots == 0u) {
        return 0;
    }
    slot = village_files_slot(game_id);       /* the village on screen's, never the one saved last */
    if (slot < 1 || slot > 5) {
        return 0;
    }
    if (!vv_save_folder(folder, (int)sizeof("\\" VV_TITLES_SUBFOLDER "\\Custom Titles - Save 0.dat"))) {
        return 0;
    }
    lstrcatA(folder, "\\" VV_TITLES_SUBFOLDER);
    if (!vv_titles_file_name(path, MAX_PATH, folder, slot)) {
        return 0;
    }
    (void)vv_ps_route_a(path, MAX_PATH, 0);     /* the save's own folder, or the older layout's (per_save.h) */
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!ReadFile(h, data, sizeof data, &got, NULL)) {
        got = 0;
    }
    CloseHandle(h);
    check.game = game_id;
    check.slots = (unsigned int)g->slots;
    if (got == 0 || !vv_titles_validate(data, got, &check)) {
        return 0;
    }
    count = vv_titles_parse(data, titles);
    if (!departed) {
        /* A live record: by its own index (custom_title_shown.h), at this
           game's offsets -- the same fields the Story companion keeps a
           title's looks by (story_title_looks at its adapters' off_age,
           off_head, off_body, off_sex and off_skills, story_c1.inc ..
           story_c5.inc; every one equal to this layout's). */
        vv_title_table table;
        unsigned int r;
        if (records == NULL || !is_record_slot(g, records, record)) {
            return 0;
        }
        table.first = records + g->record_base;
        table.stride = g->stride;
        table.slots = (unsigned int)g->slots;
        table.active = g->active;
        table.name = g->name;
        table.name_capacity = g->name_capacity;
        table.likes = g->likes;
        table.dislikes = g->dislikes;
        table.preference_slots = g->preference_slots;
        table.age = g->age;
        table.head = g->head;
        table.body = g->body;
        table.sex = g->sex;
        table.skills = g->skills;
        table.skill_count = g->skill_count;
        table.skills_float = g->skills_are_float;
        r = (unsigned int)((size_t)(record - table.first) / g->stride);
        for (i = 0; i < count; ++i) {
            if (titles[i].index == r) {
                if (!vv_title_shown_on(&titles[i], &table, r)) {
                    return 0;
                }
                _snprintf_s(out, out_size, _TRUNCATE, "  Custom title: %s\n", titles[i].title);
                return 1;
            }
        }
        return 0;
    }
    identity = vv_title_identity(record, g->name, g->name_capacity, g->likes, g->dislikes,
                                 g->preference_slots);
    for (i = 0; i < count; ++i) {
        /* A pending title (custom_titles.h) is shown on nobody until the
           Story companion binds it to one villager again. */
        if (titles[i].index != VV_TITLE_PENDING && titles[i].fingerprint == identity) {
            if (found >= 0) {
                return 0;
            }
            found = i;
        }
    }
    if (found < 0) {
        return 0;
    }
    /* A rebuilt copy of a departed villager is in no live record, so ANY
       present carrier of its identity may be the title's owner (Codex,
       #553): then no title.  With no readable live table it cannot be
       checked: no title. */
    if (records == NULL) {
        return 0;
    }
    {
        int index;
        for (index = 0; index < g->slots; ++index) {
            const unsigned char *other = records + g->record_base + (size_t)index * g->stride;
            if (*(const unsigned char *)(other + g->active) == 1 && !vv_lookalike(g->stride, other)
                && vv_title_identity(other, g->name, g->name_capacity, g->likes, g->dislikes,
                                     g->preference_slots) == identity) {
                return 0;
            }
        }
    }
    _snprintf_s(out, out_size, _TRUNCATE, "  Custom title: %s\n", titles[found].title);
    return 1;
}

/* The villager's Special villager title (native/shared/special_title.h),
   with New Believers' Former Heathens file for the village's slot: who was
   converted from the Heathens and which mask they wore. */
static const char *record_special_title(int game_id, const struct game_layout *g,
                                        const unsigned char *record) {
    static unsigned char former[VV_FORMER_FILE_MAX];
    int kind = -1;
    /* The Former Heathens file of the village on screen's slot (village_files_slot), never the
       slot of the header last published; no slot, no file, no title. */
    if (game_id == GAME_VV5 && g->likes != 0u && vv_former_load(village_files_slot(game_id), former)) {
        unsigned int identity = vv_title_identity(record, g->name, g->name_capacity, g->likes,
                                                  g->dislikes, g->preference_slots);
        const unsigned char *records = villager_table(game_id);
        kind = vv_former_lookup(former, identity);
        /* An identity another present villager carries too is nobody's (Codex, #553): the
           title is shown on neither -- the Former Heathens file keeps no record index or
           looks to tell them apart (a custom title does: custom_title_shown.h). */
        if (kind >= 0 && records != NULL
            && memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
            int index, carriers = 0;
            for (index = 0; index < g->slots; ++index) {
                const unsigned char *other = records + g->record_base + (size_t)index * g->stride;
                if (other != record && *(const unsigned char *)(other + g->active) == 1
                    && !vv_lookalike(g->stride, other)
                    && vv_title_identity(other, g->name, g->name_capacity, g->likes, g->dislikes,
                                         g->preference_slots) == identity) {
                    ++carriers;
                }
            }
            if (carriers > 0) {
                kind = -1;
            }
        }
    }
    return vv_special_title_former(game_id, record, kind);
}

/* Every like (`dislikes` 0) or dislike (1) a villager has, as the logs print
   them: each filled slot in order, ", " between them, or "(none)" -- from a
   record or a copy of one at the record's own offsets, for "VVFP Island
   Events.dll", whose "Likes: old -> new" line must show a change in any
   slot.  0 when the game or the record cannot be read. */
__declspec(dllexport) int __stdcall VillagePreferenceListText(int game_id, const void *record_pointer, int dislikes,
                                                              char *out, int out_size) {
    const struct game_layout *g;
    const unsigned char *record = (const unsigned char *)record_pointer;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || record == NULL || out == NULL || out_size <= 0) {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g) || !memory_is_readable(record, g->stride)) {
        return 0;
    }
    if (!preference_list_text(record, dislikes ? g->dislikes : g->likes, g->preference_slots,
                              g->preference_list, out, (size_t)out_size)) {
        _snprintf(out, (size_t)out_size, "(none)");
        out[out_size - 1] = '\0';
    }
    return 1;
}

/* A living villager's custom title as the villager logs print it (the
   "  Custom title:" line's value), for "VVFP Island Events.dll", which shows
   a Custom Island Event's title change as "old -> new".  `out` gets the
   title, or "" when the villager has none.  0 when the game, the record or
   the titles cannot be read (then nothing is compared). */
__declspec(dllexport) int __stdcall VillageCustomTitle(int game_id, const void *record_pointer, char *out,
                                                        int out_size) {
    const struct game_layout *g;
    const unsigned char *records;
    char line[96];
    const char *start;
    size_t n;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || record_pointer == NULL || out == NULL || out_size <= 0) {
        return 0;
    }
    out[0] = '\0';
    g = layout_of(game_id);
    records = villager_table(game_id);
    if (!layout_is_usable(g) || records == NULL
        || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)
        || !is_record_slot(g, records, (const unsigned char *)record_pointer)) {
        return 0;
    }
    if (!record_custom_title(game_id, g, (const unsigned char *)record_pointer, records, 0, line, sizeof line)) {
        return 1;                         /* no title */
    }
    start = strstr(line, ": ");
    start = start != NULL ? start + 2 : line;
    n = strcspn(start, "\n");              /* the title ends at its line's end; a CR before it is not part of it */
    if (n > 0 && start[n - 1] == '\r') {
        --n;
    }
    if (n >= (size_t)out_size) {
        n = (size_t)out_size - 1;
    }
    memcpy(out, start, n);
    out[n] = '\0';
    return 1;
}

/* A village-wide island event record ("VVFP Island Events.dll": the food,
   tech points, food stores, puzzles and weather an event changed), filed in
   the Island Events log as every "Island event <n>" record is -- held until
   the next save like the villagers' -- with no villager of its own.  `text`
   is the record's lines after its heading, each "  Label: value\n". */
__declspec(dllexport) int __stdcall WriteVillageEventRecord(int game_id, const char *text) {
    const struct game_layout *g;
    char record[RECORD_TEXT_MAX];
    int written;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || text == NULL || text[0] == '\0') {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)) {
        return 0;
    }
    written = _snprintf(record, sizeof record, "%s\n", text);
    if (written < 0 || (size_t)written >= sizeof record) {
        return 0;
    }
    return emit_record(game_id, KIND_ISLAND_EVENT, villager_table(game_id), record);
}

/* A branching Custom Island Event's ONE entry, as it is now (see append_event_entry): `key` names the event (the
   Story companion's run), `text` is the whole entry so far ("  Event: ...\n  Choice: ...\n" and every change, each
   line ending "\n", no closing blank line), `disk` -- only for an entry this session does not know yet, a run put
   back after a reload -- how much of it the last save's log already holds, and `final` 1 when the event is over.
   The entry's held record is replaced, so the next save writes what it has gained, onto the same entry.  1 when
   kept (or, with no publisher, written). */
__declspec(dllexport) int __stdcall WriteVillageEventEntry(int game_id, int key, const char *text, int disk,
                                                           int final) {
    const struct game_layout *g;
    size_t length;
    int k, free_k = -1, i;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || text == NULL || text[0] == '\0') {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)) {
        return 0;
    }
    length = strlen(text);
    for (k = 0; k < EVENT_ENTRIES; ++k) {
        if (event_entries[k].used && event_entries[k].game_id == game_id && event_entries[k].key == key) {
            break;
        }
        if (!event_entries[k].used && free_k < 0) {
            free_k = k;
        }
    }
    if (k == EVENT_ENTRIES) {
        k = free_k >= 0 ? free_k : 0;
        memset(&event_entries[k], 0, sizeof event_entries[k]);
        event_entries[k].used = 1;
        event_entries[k].game_id = game_id;
        event_entries[k].key = key;
        event_entries[k].disk = disk > 0 ? ((size_t)disk < length ? (size_t)disk : length) : 0;
    }
    if (final) {
        event_entries[k].final = 1;
    }
    for (i = 0; i < pending_count; ++i) {
        if (pending[i].open_entry == k + 1) {
            char *copy = (char *)malloc(length + 1);
            if (copy == NULL) {
                return 0;
            }
            memcpy(copy, text, length + 1);
            free(pending[i].text);
            pending[i].text = copy;        /* replaced: the next save writes the whole of what it gained */
            return 1;
        }
    }
    if (!village_publisher_present(game_id)) {
        /* Nothing names the village and nothing is held (emit_record): written now, unlabelled. */
        return append_event_entry(g, "", k, text) == APPEND_WRITTEN;
    }
    if (!hold_record(game_id, KIND_ISLAND_EVENT, villager_table(game_id), text)) {
        return 0;
    }
    pending[pending_count - 1].open_entry = k + 1;
    return 1;
}

/* A VILLAGER WHO PASSES AWAY OR DISAPPEARS KEEPS THEIR PARENTS IN THE LOGS
   (the owner, 2026-10-20: "make room for their parents in all 5 games").
   The Lost Children to New Believers keep a villager's parents on their own
   record, and the game frees that record at the death and gives it to the
   next villager; A New Home keeps them only in the Show Parents companion's
   file.  So the Death and Disappeared records carry the villager's own
   parents, read once, from the record the game still holds at that moment,
   in exactly the block the Village Population and Village History logs print
   for the living (native/population_export: write_vv1_own_parents and the
   VV2-VV5 block) -- each parent's name, head and body, a parent the game
   never recorded left out, and nothing at all for a villager with none (a
   founder, an arrival).  The family tree and Villager Info read it as they
   read those logs (src/vv_genealogy.py _snapshot_parents). */
typedef int (__stdcall *vv1_parents_query_t)(int index, int *out);
typedef int (__stdcall *vv1_parents_names_t)(int index, char *father, char *mother, int capacity);

static void gone_parents_block(int game_id, const struct game_layout *g, const unsigned char *records,
                               const unsigned char *record, char *out, size_t size) {
    size_t used = 0;
    out[0] = '\0';
    if (g == NULL || record == NULL) {
        return;
    }
    if (g->parent_father_name != 0u) {
        char pf[MAX_NAME_BYTES], pm[MAX_NAME_BYTES];
        pf[0] = pm[0] = '\0';
        if (record[g->parent_father_name] != 0) {
            copy_name_field(record + g->parent_father_name, pf, sizeof pf, g->parent_name_capacity);
        }
        if (record[g->parent_mother_name] != 0) {
            copy_name_field(record + g->parent_mother_name, pm, sizeof pm, g->parent_name_capacity);
        }
        if (pf[0] == '\0' && pm[0] == '\0') {
            return;
        }
        _snprintf_s(out, size, _TRUNCATE, "  Parents:\n");
        used = strlen(out);
        if (pf[0] != '\0') {
            _snprintf_s(out + used, size - used, _TRUNCATE, "    Father: %s\n      Head: %d\n      Body: %d\n",
                        pf, *(const int *)(record + g->parent_father_head),
                        *(const int *)(record + g->parent_father_body));
            used = strlen(out);
        }
        if (pm[0] != '\0') {
            _snprintf_s(out + used, size - used, _TRUNCATE, "    Mother: %s\n      Head: %d\n      Body: %d\n",
                        pm, *(const int *)(record + g->parent_mother_head),
                        *(const int *)(record + g->parent_mother_body));
        }
        return;
    }
    if (game_id == GAME_VV1 && records != NULL && is_record_slot(g, records, record)) {
        static int state;                 /* 0 not tried, 1 resolved, -1 unavailable */
        static vv1_parents_query_t query;
        static vv1_parents_names_t names;
        int index = (int)((size_t)(record - records - g->record_base) / g->stride);
        int looks[4];
        char father[MAX_NAME_BYTES], mother[MAX_NAME_BYTES];
        int father_known, mother_known;
        if (state == 0) {
            HMODULE companion = GetModuleHandleA("VVFP VV1 Parentage.dll");
            if (companion == NULL) {
                companion = vvfp_load_patcher_dll("VVFP VV1 Parentage.dll");
            }
            query = companion ? (vv1_parents_query_t)GetProcAddress(companion, "Vv1ParentageQuery") : NULL;
            names = companion ? (vv1_parents_names_t)GetProcAddress(companion, "Vv1ParentageQueryNames") : NULL;
            state = query != NULL && names != NULL ? 1 : -1;
        }
        father[0] = mother[0] = '\0';
        if (state != 1 || !query(index, looks) || !names(index, father, mother, (int)sizeof father)) {
            return;
        }
        father[sizeof father - 1] = mother[sizeof mother - 1] = '\0';
        father_known = looks[0] >= 0 && looks[1] >= 0;
        mother_known = looks[2] >= 0 && looks[3] >= 0;
        if (!father_known && !mother_known) {
            return;
        }
        _snprintf_s(out, size, _TRUNCATE, "  Parents:\n");
        used = strlen(out);
        if (father_known) {
            _snprintf_s(out + used, size - used, _TRUNCATE, "    Father: %s\n      Head: %d\n      Body: %d\n",
                        father[0] ? father : "(unnamed)", looks[0], looks[1]);
            used = strlen(out);
        }
        if (mother_known) {
            _snprintf_s(out + used, size - used, _TRUNCATE, "    Mother: %s\n      Head: %d\n      Body: %d\n",
                        mother[0] ? mother : "(unnamed)", looks[2], looks[3]);
        }
    }
}

/* A Daily changes record's change lines (KIND_DAILY) with each "  Skill <n>: " line given the game's own word for
   skill <n>, the same table the Birth and Unaccounted records' Skills block prints (skill_text) and a Skills changed
   record names them by, so the line reads as VillagerChangesEnd's "  <skill>: <old> -> <new>"; every other line,
   and a skill number the game does not have, as it came.  0 when it does not fit. */
static int daily_skill_words(const struct game_layout *g, const char *in, char *out, size_t size) {
    size_t used = 0;
    while (*in != '\0') {
        const char *end = strchr(in, '\n');
        size_t length = end != NULL ? (size_t)(end - in) + 1 : strlen(in);
        const char *word = NULL;
        const char *rest = NULL;
        if (strncmp(in, "  Skill ", 8) == 0 && in[8] >= '0' && in[8] <= '9' && in[9] == ':'
            && g->skill_names != NULL && (unsigned int)(in[8] - '0') < g->skill_count) {
            word = g->skill_names[in[8] - '0'];
            rest = in + 9;
        }
        if (word != NULL) {
            int n = _snprintf(out + used, size - used, "  %s%.*s", word, (int)(length - 9), rest);
            if (n < 0 || (size_t)n >= size - used) {
                return 0;
            }
            used += (size_t)n;
        } else {
            if (length >= size - used) {
                return 0;
            }
            memcpy(out + used, in, length);
            used += length;
            out[used] = '\0';
        }
        in += length;
    }
    out[used] = '\0';
    return 1;
}

/* The Deaths and Unaccounted Villagers records, filed for "VVFP Cause of
   Death.dll", which sees the deaths, burials, removals and arrivals and
   decides what each record says.  One format in all five games:

       Death <n>                       (numbered; the Deaths log)
         Name: <name>
         <before: Age at death, Cause of death, Grave, Epitaph>
         Head / Body / Likes / Dislikes
         <after>

       Disappeared                     (the Deaths log; never rolls)
       Epitaph changed                 (the Deaths log; never rolls)
       Unaccounted <n>                 (numbered; the Unaccounted Villagers log)
       Lost before birth               (the Births and Conceptions log; never
                                        rolls; every line is `before`)

   The caller renders the lines that are its own (`before`, `after`; each
   line "  Label: value\n"); this exporter prints the heading, the name and
   with `detail` 1 the identity fields a Birth record prints (head, body,
   likes, dislikes), and with 2 also the skills block and the villager's own
   parents, from `record`.  `detail` 0 prints the name alone (an epitaph
   change, whose villager has no record any more).

   `record` is the villager's own record, checked to be one of the game's
   villager records when `check` is set -- so a wrong pointer can never
   print a plausible stranger.  A departed villager no longer has one: the
   caller then passes `check` 0 and a copy rebuilt at the record's own
   offsets from what it kept.  New Believers' Heathens are marked
   (record_faction_line). */
__declspec(dllexport) int __stdcall WriteVillageRecord(
    int game_id,
    int kind,
    const void *record_pointer,
    int check,
    const char *before,
    const char *after,
    int detail
) {
    const struct game_layout *g;
    const unsigned char *record = (const unsigned char *)record_pointer;
    const unsigned char *records;
    const char *heading = "";
    char name[MAX_NAME_BYTES];
    char likes[PREFERENCE_TEXT_MAX], dislikes[PREFERENCE_TEXT_MAX];
    char skills[512];
    char parents[256];
    char special[256];
    char custom[64];
    char skin[64];
    char text[RECORD_TEXT_MAX];
    const char *faction;
    int written;

    if (game_id < GAME_VV1 || game_id > GAME_VV5 || record == NULL
        || kind < KIND_DEATH
        || (kind > KIND_NAME_CHANGE && kind != KIND_ROLE && kind != KIND_RETIRED && kind != KIND_MASK
            && !kind_is_change(kind) && kind != KIND_DAILY)
        || ((kind == KIND_ROLE || kind == KIND_RETIRED || kind == KIND_MASK) && game_id != GAME_VV5)) {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)) {
        return 0;
    }
    records = villager_table(game_id);
    if (check
        && (records == NULL
            || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)
            || !is_record_slot(g, records, record))) {
        return 0;
    }
    if (!check && !memory_is_readable(record, g->stride)) {
        return 0;
    }
    if ((kind == KIND_ROLE || kind == KIND_RETIRED || kind == KIND_MASK) && record[VV5_FACTION] == 0) {
        return 0;                       /* a Took the role record is a Heathen's only */
    }
    if (kind == KIND_LOST_BIRTH) {
        /* Every line is the caller's (`before`): the mother, the father and
           the babies, as a Conception names them.  `record` is the mother's,
           only checked and used to file the record under her tribe. */
        if (before == NULL || before[0] == '\0') {
            return 0;
        }
        written = _snprintf(text, sizeof(text), "Lost before birth\n%s\n", before);
        if (written < 0 || (size_t)written >= sizeof(text)) {
            return 0;
        }
        return emit_record(game_id, kind, check ? records : NULL, text);
    }
    if (kind == KIND_DISAPPEARED) {
        heading = "Disappeared\n";
    } else if (kind == KIND_EPITAPH) {
        heading = "Epitaph changed\n";
    } else if (kind == KIND_APPEARANCE) {
        heading = "Appearance changed\n";
        relook_last_name(g, record, before);
        note_appearance_logged(g, record, before);
    } else if (kind == KIND_NAME_CHANGE) {
        heading = "Name changed\n";
        note_name_logged(g, record, before);
    } else if (kind == KIND_ROLE) {
        heading = "Took the role\n";
    } else if (kind == KIND_RETIRED) {
        heading = "Retired to the encampment\n";
    } else if (kind == KIND_MASK) {
        heading = "Mask changed\n";
    } else if (kind_is_change(kind)) {
        heading = change_heading(kind);
    }
    if (kind == KIND_DAILY) {
        /* Daily changes: the companion's skill lines in this game's own words (daily_skill_words). */
        static char worded[1024];
        heading = "Daily changes\n";
        if (after == NULL || after[0] == '\0' || !daily_skill_words(g, after, worded, sizeof worded)) {
            return 0;
        }
        after = worded;
    }
    copy_villager_name(g, record, name, sizeof name);
    preference_text(g, record, g->likes, likes, sizeof likes);
    preference_text(g, record, g->dislikes, dislikes, sizeof dislikes);
    skills[0] = '\0';
    parents[0] = '\0';
    special[0] = '\0';
    custom[0] = '\0';
    skin[0] = '\0';
    if (detail >= 1 && check) {
        /* Skin Tones (the owner, 2026-12-03: "record skin tone in all logs"): the villager's tone, under the
           Head and Body lines, only for a live villager the row keeps a tone for (never for a rebuilt copy:
           a tone is never guessed). */
        (void)vvfp_skin_log_line(game_id, record, "  ", skin, (int)sizeof skin);
    }
    if (detail >= 1) {
        const unsigned char *live = records != NULL
                                        && (check || memory_is_readable(records, g->record_base
                                                                        + (size_t)g->slots * g->stride))
                                        ? records : NULL;
        (void)record_custom_title(game_id, g, record, live, !check, custom, sizeof custom);
    }
    if (detail >= 1 && record_special_title(game_id, g, record) != NULL) {
        /* The villager's title (native/shared/special_title.h). */
        _snprintf_s(special, sizeof special, _TRUNCATE, "  Special villager: %s\n",
                    record_special_title(game_id, g, record));
    }
    if (detail >= 1) {
        /* The mask (native/shared/mask_line.h): a cosmetic one is known only
           for a live record (the Origins companion keys it by the record's
           place); a rebuilt copy keeps New Believers' own Heathen mask. */
        const char *mask = check || (game_id == GAME_VV5 && record[VV5_FACTION] != 0)
                               ? vv_mask_name(game_id, record) : NULL;
        if (mask != NULL) {
            size_t used = strlen(special);
            _snprintf_s(special + used, sizeof special - used, _TRUNCATE, "  Mask: %s\n", mask);
        }
    }
    faction = record_faction_line(game_id, kind, record, before);
    if (detail >= 1 && faction != NULL) {
        size_t used = strlen(special);
        _snprintf_s(special + used, sizeof special - used, _TRUNCATE, "%s", faction);
    }
    if (detail >= 1 && kind_is_change(kind)) {
        /* The identity's age (game units, as the rosters print it) and sex, the same in all five games.  An
           Age changed record says its age in its own "Age: old -> new" line. */
        size_t used = strlen(special);
        if (kind != KIND_AGE) {
            _snprintf_s(special + used, sizeof special - used, _TRUNCATE, "  Age: %d\n",
                        *(const int *)(record + g->age));
            used = strlen(special);
        }
        _snprintf_s(special + used, sizeof special - used, _TRUNCATE, "  Sex: %s\n", sex_text(g, record));
    }
    if (detail >= 2) {
        skill_text(g, record, skills, sizeof skills);
        /* A caller that hands its own "Parents:" block (the Custom Island
           Event's Arrived record: the chosen parents with their looks) has
           the only one: never a second, names-only block above it. */
        if (g->parent_father_name != 0u
            && (after == NULL || strstr(after, "  Parents:\n") == NULL)
            && (record[g->parent_father_name] != 0 || record[g->parent_mother_name] != 0)) {
            char pf[MAX_NAME_BYTES], pm[MAX_NAME_BYTES];
            pf[0] = pm[0] = '\0';
            if (record[g->parent_father_name] != 0) {
                copy_name_field(record + g->parent_father_name, pf, sizeof pf,
                                g->parent_name_capacity);
            }
            if (record[g->parent_mother_name] != 0) {
                copy_name_field(record + g->parent_mother_name, pm, sizeof pm,
                                g->parent_name_capacity);
            }
            _snprintf_s(parents, sizeof parents, _TRUNCATE,
                        "  Parents:\n    Father: %s\n    Mother: %s\n",
                        pf[0] ? pf : "(none)", pm[0] ? pm : "(none)");
        }
    } else if (detail >= 1 && (kind == KIND_DEATH || kind == KIND_DISAPPEARED)
               && (after == NULL || strstr(after, "  Parents:\n") == NULL)) {
        gone_parents_block(game_id, g, check ? records : NULL, record, parents, sizeof parents);
    }
    if (detail <= 0) {
        written = _snprintf(text, sizeof(text), "%s  Name: %s\n%s%s%s\n",
                            heading, name, faction != NULL ? faction : "", before != NULL ? before : "",
                            after != NULL ? after : "");
    } else {
        written = _snprintf(
            text, sizeof(text),
            "%s"
            "  Name: %s\n"
            "%s"
            "%s"
            "%s"
            "  Head: %d\n"
            "  Body: %d\n"
            "%s"
            "  Likes: %s\n"
            "  Dislikes: %s\n"
            "%s%s%s"
            "\n",
            heading, name, custom, special, before != NULL ? before : "",
            *(const int *)(record + g->head),
            *(const int *)(record + g->body),
            skin, likes, dislikes, skills, parents, after != NULL ? after : "");
    }
    if (written < 0 || (size_t)written >= sizeof(text)) {
        return 0;
    }
    return emit_record(game_id, kind, check ? records : NULL, text);
}

/* A record of the whole village, with no villager of its own: a "Village changed" record (food, tech,
   collections, technologies an Origins purchase changed) or a "Time warp" record (how much time, the world
   clock before -> after), in the Births and Conceptions log, held until the next save like the villagers'
   change records.  `text` is the record's lines after its heading, each "  Label: value\n", the last of them
   "  Changed by: <feature>\n".  1 when written or held. */
__declspec(dllexport) int __stdcall WriteVillageWideRecord(int game_id, int kind, const char *text) {
    const struct game_layout *g;
    char record[RECORD_TEXT_MAX];
    int written;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || (kind != KIND_VILLAGE && kind != KIND_TIME_WARP
                                                           && (kind < KIND_GATHERING || kind > KIND_MOURNED))
        || text == NULL || text[0] == '\0') {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)) {
        return 0;
    }
    written = _snprintf(record, sizeof record, "%s%s\n", change_heading(kind), text);
    if (written < 0 || (size_t)written >= sizeof record) {
        return 0;
    }
    return emit_record(game_id, kind, villager_table(game_id), record);
}

/* ---- What an Origins purchase changed in each villager (the owner, 2026-12-06) -------------------------

   VillagerChangesBegin keeps a copy of the game's villager table just before a change (the player has
   confirmed the purchase); VillagerChangesEnd, just after, compares every villager still in the same slot
   under the same name and writes one record per kind of change:

       Age changed                 "  Age: <old> -> <new>"            (game units)
       Skills changed              "  <skill>: <old> -> <new>"        (each skill that changed, by the game's
                                                                       own names; a value no number can be read
                                                                       from -- a corrupted skill -- "corrupted")
       Likes and dislikes changed  "  Likes: <old> -> <new>", "  Dislikes: <old> -> <new>"
       Health changed              "  Health: <old> -> <new>", "  Sick: Yes -> No"
       Job changed                 "  Job: <old> -> <new>"            (the preferred job, by the skill's name;
                                                                       "(none)" for no preference)

   each followed by "  Changed by: <changed_by>".  The game does the change (the executable's own Origins
   routines, or the companion's); this only reads.  The fields: the record layouts above (age, skills,
   likes, dislikes) and, for health, sickness and the job, the ones every Origins companion and "VVFP
   Island Events.dll" use (native/vvfp_island_events/island_event_games.inc; the job codes: A New Home's
   and The Lost Children's choosers 0x439C53 / 0x449DD2, 0 for none; The Secret City to New Believers an
   index into the skills, -1 for none). */
struct change_fields {
    unsigned int health;     /* i32 */
    unsigned int sick;       /* the sick flag */
    int sick_is_byte;        /* 1: a byte, 0: an i32 */
    unsigned int job;        /* i32, the preferred job */
    const int *job_skill;    /* code -> skill index (NULL: the code IS the skill index, -1 none) */
    int job_codes;           /* how many codes job_skill maps, from 0 */
};

/* A New Home: 1 Farming, 2 Breeding, 3 Research, 4 Building, 5 Healing (0 none), as SKILL_NAMES_VV1. */
static const int JOB_SKILL_VV1[6] = { -1, 2, 0, 4, 1, 3 };
/* The Lost Children: 1 Farming, 2 Parenting, 3 Healing, 4 Research, 5 Building (0 none), as SKILL_NAMES_VV2. */
static const int JOB_SKILL_VV2[6] = { -1, 2, 0, 3, 4, 1 };

static const struct change_fields CHANGE_FIELDS[6] = {
    { 0 },
    { 0x344, 0x354, 0, 0x3D0, JOB_SKILL_VV1, 6 },
    { 0x52C, 0x53C, 0, 0x7F8, JOB_SKILL_VV2, 6 },
    { 0xE78, 0xE89, 1, 0xEC0, NULL, 0 },
    { 0x1C40, 0x1C48, 1, 0x1C70, NULL, 0 },
    { 0x1C40, 0x1C48, 1, 0x1C74, NULL, 0 },
};

static unsigned char *changes_before[6];   /* the villager table as VillagerChangesBegin found it */
static size_t changes_span[6];
static const unsigned char *changes_table[6];

static void job_text(int game_id, const struct game_layout *g, int code, char *out, size_t size) {
    const struct change_fields *c = &CHANGE_FIELDS[game_id];
    int skill = c->job_skill != NULL ? (code >= 0 && code < c->job_codes ? c->job_skill[code] : -2) : code;
    if (skill == -1 || (c->job_skill == NULL && code < 0)) {
        _snprintf_s(out, size, _TRUNCATE, "(none)");
    } else if (skill >= 0 && (unsigned int)skill < g->skill_count && g->skill_names != NULL) {
        _snprintf_s(out, size, _TRUNCATE, "%s", g->skill_names[skill]);
    } else {
        _snprintf_s(out, size, _TRUNCATE, "(job %d)", code);
    }
}

static void skill_value_text(const struct game_layout *g, const unsigned char *field, char *out, size_t size) {
    if (g->skills_are_float) {
        unsigned int bits = *(const unsigned int *)field;
        if ((bits & 0x7FFFFFFFu) >= 0x7F800000u) {
            _snprintf_s(out, size, _TRUNCATE, "corrupted");     /* NaN or an infinity: no number */
            return;
        }
        _snprintf_s(out, size, _TRUNCATE, "%d", (int)*(const float *)field);
        return;
    }
    _snprintf_s(out, size, _TRUNCATE, "%d", *(const int *)field);
}

static void add_line(char *out, size_t size, const char *label, const char *was, const char *now) {
    size_t used = strlen(out);
    if (used < size) {
        _snprintf_s(out + used, size - used, _TRUNCATE, "  %s: %s -> %s\n", label, was, now);
    }
}

static int write_change(int game_id, int kind, const unsigned char *record, char *lines, size_t size,
                        const char *changed_by) {
    size_t used = strlen(lines);
    if (lines[0] == '\0') {
        return 0;
    }
    if (used < size) {
        _snprintf_s(lines + used, size - used, _TRUNCATE, "  Changed by: %s\n", changed_by);
    }
    return WriteVillageRecord(game_id, kind, record, 1, lines, NULL, 1) == 1;
}

/* What each Skills changed and Health changed record told, for "VVFP Cause of Death.dll"'s Daily changes
   (native/shared/village_changes_logged.h): a ring it reads every frame, so it is never behind by more than one
   purchase -- a whole village of the largest population twice over fits. */
#define CHANGES_LOGGED_MAX 1024
static struct vv_logged_change changes_logged[6][CHANGES_LOGGED_MAX];
static unsigned int changes_logged_serial[6];

static void note_change_logged(int game_id, const struct game_layout *g, const struct change_fields *c,
                               unsigned int slot, const unsigned char *was, const unsigned char *now,
                               unsigned int what) {
    struct vv_logged_change *e;
    unsigned int skill;
    if (what == 0u) {
        return;
    }
    ++changes_logged_serial[game_id];
    e = &changes_logged[game_id][changes_logged_serial[game_id] % CHANGES_LOGGED_MAX];
    memset(e, 0, sizeof *e);
    e->serial = changes_logged_serial[game_id];
    e->what = what;
    e->slot = slot;
    for (skill = 0; skill < g->skill_count && skill < VV_LOGGED_SKILL_FIELDS; ++skill) {
        e->skills_was[skill] = *(const unsigned int *)(was + g->skills + skill * 4u);
        e->skills_now[skill] = *(const unsigned int *)(now + g->skills + skill * 4u);
    }
    if (c->health != 0u) {
        e->health_was = *(const int *)(was + c->health);
        e->health_now = *(const int *)(now + c->health);
        e->sick_was = c->sick_is_byte ? was[c->sick] != 0 : *(const int *)(was + c->sick) != 0;
        e->sick_now = c->sick_is_byte ? now[c->sick] != 0 : *(const int *)(now + c->sick) != 0;
    }
}

/* The changes written after serial `after`, oldest first, at most `max`.  How many were copied. */
__declspec(dllexport) int __stdcall VillagerChangesLogged(int game_id, unsigned int after, struct vv_logged_change *out,
                                                          int max) {
    unsigned int serial, newest;
    int copied = 0;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || out == NULL || max <= 0) {
        return 0;
    }
    newest = changes_logged_serial[game_id];
    serial = after + 1u;
    if (newest >= CHANGES_LOGGED_MAX && serial <= newest - CHANGES_LOGGED_MAX) {
        serial = newest - CHANGES_LOGGED_MAX + 1u;          /* the oldest the ring still holds */
    }
    for (; serial <= newest && copied < max && serial != 0u; ++serial) {
        out[copied++] = changes_logged[game_id][serial % CHANGES_LOGGED_MAX];
    }
    return copied;
}

/* Keep the villager table as it is now, for VillagerChangesEnd.  1 when kept. */__declspec(dllexport) int __stdcall VillagerChangesBegin(int game_id) {
    const struct game_layout *g;
    const unsigned char *records;
    size_t span;
    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    g = layout_of(game_id);
    records = villager_table(game_id);
    if (!layout_is_usable(g) || records == NULL) {
        return 0;
    }
    span = g->record_base + (size_t)g->slots * g->stride;
    if (!memory_is_readable(records, span)) {
        return 0;
    }
    if (changes_before[game_id] == NULL || changes_span[game_id] != span) {
        free(changes_before[game_id]);
        changes_before[game_id] = (unsigned char *)malloc(span);
        if (changes_before[game_id] == NULL) {
            changes_span[game_id] = 0;
            return 0;
        }
        changes_span[game_id] = span;
    }
    memcpy(changes_before[game_id], records, span);
    changes_table[game_id] = records;
    return 1;
}

/* Whether table slot `slot` is one of the `count` slots in `slots` (every slot when `count` is negative). */
static int change_slot_named(unsigned int slot, const int *slots, int count) {
    int k;
    if (count < 0) {
        return 1;
    }
    for (k = 0; k < count; ++k) {
        if (slots[k] >= 0 && (unsigned int)slots[k] == slot) {
            return 1;
        }
    }
    return 0;
}

/* Write what changed in the villagers of the `count` table slots in `slots` (every villager: `count` -1)
   since VillagerChangesBegin, "Changed by: `changed_by`", and forget the copy.  The number of records
   written (0: nothing changed, or no copy was kept).  A feature that knows whom it changed names them --
   each of them, when it changed several -- so another villager's everyday change in between is never
   written as the feature's. */
__declspec(dllexport) int __stdcall VillagerChangesEndSlots(int game_id, const char *changed_by, const int *slots,
                                                            int count) {
    const struct game_layout *g;
    const struct change_fields *c;
    const unsigned char *records;
    const unsigned char *copy;
    unsigned int slot, skill;
    int written = 0;
    if (game_id < GAME_VV1 || game_id > GAME_VV5 || changes_before[game_id] == NULL) {
        return 0;
    }
    copy = changes_before[game_id];
    g = layout_of(game_id);
    c = &CHANGE_FIELDS[game_id];
    records = villager_table(game_id);
    if (changed_by == NULL || changed_by[0] == '\0' || records == NULL || records != changes_table[game_id]
        || !layout_is_usable(g) || !memory_is_readable(records, changes_span[game_id])
        || (count > 0 && (slots == NULL || !memory_is_readable(slots, (size_t)count * sizeof *slots)))) {
        changes_table[game_id] = NULL;
        return 0;
    }
    for (slot = 0; slot < (unsigned int)g->slots; ++slot) {
        size_t at = g->record_base + (size_t)slot * g->stride;
        const unsigned char *was = copy + at;
        const unsigned char *now = records + at;
        char name_was[MAX_NAME_BYTES], name_now[MAX_NAME_BYTES];
        char lines[1024], a[PREFERENCE_TEXT_MAX], b[PREFERENCE_TEXT_MAX];
        unsigned int told;
        if (!change_slot_named(slot, slots, count)
            || *(const unsigned char *)(was + g->active) != 1 || *(const unsigned char *)(now + g->active) != 1
            || vv_lookalike(g->stride, now)) {
            continue;
        }
        copy_villager_name(g, was, name_was, sizeof name_was);
        copy_villager_name(g, now, name_now, sizeof name_now);
        if (strcmp(name_was, name_now) != 0) {
            continue;                       /* another villager in the slot now: never one record of two */
        }
        /* Age */
        lines[0] = '\0';
        if (*(const int *)(was + g->age) != *(const int *)(now + g->age)) {
            _snprintf_s(a, sizeof a, _TRUNCATE, "%d", *(const int *)(was + g->age));
            _snprintf_s(b, sizeof b, _TRUNCATE, "%d", *(const int *)(now + g->age));
            add_line(lines, sizeof lines, "Age", a, b);
        }
        written += write_change(game_id, KIND_AGE, now, lines, sizeof lines, changed_by);
        /* Skills */
        lines[0] = '\0';
        for (skill = 0; skill < g->skill_count && g->skill_names != NULL; ++skill) {
            const unsigned char *fa = was + g->skills + skill * 4u, *fb = now + g->skills + skill * 4u;
            if (*(const unsigned int *)fa == *(const unsigned int *)fb) {
                continue;
            }
            skill_value_text(g, fa, a, sizeof a);
            skill_value_text(g, fb, b, sizeof b);
            if (strcmp(a, b) != 0) {
                add_line(lines, sizeof lines, g->skill_names[skill], a, b);
            }
        }
        told = write_change(game_id, KIND_SKILLS, now, lines, sizeof lines, changed_by) ? VV_LOGGED_SKILLS : 0u;
        written += told != 0u;
        /* Likes and dislikes */
        lines[0] = '\0';
        if (g->likes != 0u) {
            preference_text(g, was, g->likes, a, sizeof a);
            preference_text(g, now, g->likes, b, sizeof b);
            if (strcmp(a, b) != 0) {
                add_line(lines, sizeof lines, "Likes", a, b);
            }
            preference_text(g, was, g->dislikes, a, sizeof a);
            preference_text(g, now, g->dislikes, b, sizeof b);
            if (strcmp(a, b) != 0) {
                add_line(lines, sizeof lines, "Dislikes", a, b);
            }
        }
        written += write_change(game_id, KIND_PREFERENCES, now, lines, sizeof lines, changed_by);
        /* Health and sickness */
        lines[0] = '\0';
        if (c->health != 0u) {
            int sick_was = c->sick_is_byte ? was[c->sick] != 0 : *(const int *)(was + c->sick) != 0;
            int sick_now = c->sick_is_byte ? now[c->sick] != 0 : *(const int *)(now + c->sick) != 0;
            if (*(const int *)(was + c->health) != *(const int *)(now + c->health)) {
                _snprintf_s(a, sizeof a, _TRUNCATE, "%d", *(const int *)(was + c->health));
                _snprintf_s(b, sizeof b, _TRUNCATE, "%d", *(const int *)(now + c->health));
                add_line(lines, sizeof lines, "Health", a, b);
            }
            if (sick_was != sick_now) {
                add_line(lines, sizeof lines, "Sick", sick_was ? "Yes" : "No", sick_now ? "Yes" : "No");
            }
        }
        if (write_change(game_id, KIND_HEALTH, now, lines, sizeof lines, changed_by)) {
            told |= VV_LOGGED_HEALTH;
            ++written;
        }
        /* ...and what they told, so the Daily changes leave it out */
        note_change_logged(game_id, g, c, slot, was, now, told);
        /* The preferred job */
        lines[0] = '\0';
        if (c->job != 0u && *(const int *)(was + c->job) != *(const int *)(now + c->job)) {
            job_text(game_id, g, *(const int *)(was + c->job), a, sizeof a);
            job_text(game_id, g, *(const int *)(now + c->job), b, sizeof b);
            add_line(lines, sizeof lines, "Job", a, b);
        }
        written += write_change(game_id, KIND_JOB, now, lines, sizeof lines, changed_by);
    }
    changes_table[game_id] = NULL;
    return written;
}

/* VillagerChangesEndSlots for the one villager of table slot `only` (every villager: -1). */
__declspec(dllexport) int __stdcall VillagerChangesEndSlot(int game_id, const char *changed_by, int only) {
    return VillagerChangesEndSlots(game_id, changed_by, &only, only >= 0 ? 1 : -1);
}

/* Write what changed in every villager since VillagerChangesBegin (VillagerChangesEndSlots, every slot). */
__declspec(dllexport) int __stdcall VillagerChangesEnd(int game_id, const char *changed_by) {
    return VillagerChangesEndSlots(game_id, changed_by, NULL, -1);
}

static void vv_note_save_names(int game_id) {
    const struct game_layout *g = layout_of(game_id);
    const unsigned char *records = villager_table(game_id);
    int slot;
    vv_save_name_count = 0;
    if (g == NULL || records == NULL
        || !memory_is_readable(records, g->record_base + (size_t)g->slots * g->stride)) {
        return;
    }
    for (slot = 0; slot < g->slots && vv_save_name_count < VV_SAVE_NAMES_MAX; ++slot) {
        const unsigned char *record = records + g->record_base + (size_t)slot * g->stride;
        if (*(const unsigned char *)(record + g->active) != 1) {
            continue;
        }
        copy_villager_name(g, record, vv_save_names[vv_save_name_count], MAX_NAME_BYTES);
        ++vv_save_name_count;
    }
}

#include "grave_backfill.inc"
#include "arrival_backfill.inc"

/* Whether this install records deaths: "VVFP Cause of Death.dll" ships only
   with its row, so its presence beside the executable is the test, exactly as
   the statistics publisher's is. Without it no Deaths log is created empty. */
static int deaths_recorder_present(void) {
    static int state;                 /* 0 unknown, 1 present, -1 absent */

    if (state != 0) {
        return state == 1;
    }
    state = vvfp_patcher_file_exists("VVFP Cause of Death.dll") ? 1 : -1;
    return state == 1;
}

/* Whether this install logs island events ("VVFP Island Events.dll" ships),
   so a new village gets its Island Events log at creation like the others
   (the owner: every log is made with the village). */
static int events_recorder_present(void) {
    static int state;                 /* 0 unknown, 1 present, -1 absent */

    if (state != 0) {
        return state == 1;
    }
    state = vvfp_patcher_file_exists("VVFP Island Events.dll") ? 1 : -1;
    return state == 1;
}

/* Tell "VVFP Cause of Death.dll" a child this log has recorded arrived, so
   its save-time reconciliation never reports the child as an unaccounted
   arrival.  That companion is installed from the first village frame, after
   the first village's load-time catch-up has already run its births, so it
   is loaded here, by full path beside the executable, when it is not yet:
   its export only notes the child's record.  Absent (its row off): nothing. */
static void tell_cause_of_death_birth(int game_id, const void *child_record) {
    typedef void (__stdcall *note_fn)(int, const void *);
    HMODULE module;
    note_fn note;

    if (child_record == NULL || !deaths_recorder_present()) {
        return;
    }
    module = vvfp_patcher_dll("VVFP Cause of Death.dll");
    if (module == NULL) {
        return;
    }
    note = (note_fn)GetProcAddress(module, "VvfpCauseNoteArrival");
    if (note != NULL) {
        note(game_id, child_record);
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)instance;
    (void)reason;
    (void)reserved;
    return TRUE;
}


/* The original three argument entry point, kept so that a trampoline built
   before the father record was carried keeps working unchanged. It forwards
   with no father, which is exactly the behaviour it had. */
/* Create this village's log now, empty but headed, if it does not exist.

   The owner asked for the logs to appear as soon as a village exists rather
   than only when something happens in it. A brand-new village has had no
   conception yet, so without this its Births and Conceptions folder sits
   empty and a player cannot tell whether the feature is working or simply
   has nothing to say. The same applies after Start Over, which deliberately
   deletes the previous village's files.

   CREATE-IF-ABSENT, never a write. The logs are append-only and a record,
   once written, is never modified -- so this opens the selected file in
   append mode and writes only the header, and only when the file is empty.
   An existing log for an existing village is left exactly as it was.

   The header matters beyond presentation: Start Over identifies which files
   belong to the village being erased by that first line, so a headerless
   file could never be attributed to any village and would survive a reset
   that was meant to clear it.

   Returns 1 when the log exists afterwards, 0 if it could not be created.
   Failure is not fatal to anything: the next real record creates the file
   the same way it always did. */
static int ensure_parentage_log(int game_id, const char *village,
                                const void *records);

/* The form the population exporter calls after every save: the village just
   saved, and the villager table the roster was written from, which becomes
   the tribe records are checked against until the next save. */
__declspec(dllexport) int __stdcall EnsureParentageLogForVillage(
    int game_id,
    const char *village,
    const void *records
) {
    return ensure_parentage_log(game_id, village, records);
}

/* The village identity at a save, from Cause of Death's own hook on the save
   call, for an install without Village Statistics (see "CAUSE OF DEATH NAMES
   THE VILLAGE TOO" above).

   `save_buffer` is the block the game is saving -- the statistics hook's
   manager + 8 -- and `slot` the save slot, so the header is the one the
   statistics companion would have published, byte for byte: the same
   vv_village_name read, the same vv_village_header format. It is published
   for the records written later, and the logs are created exactly as the
   population exporter's call after a save creates them, with the villager
   table this DLL finds itself.

   With the statistics companion present this does nothing: it has already
   published this save's village and created the logs, from the same call. */
__declspec(dllexport) int __stdcall PublishVillageAtSave(
    int game_id,
    const void *save_buffer,
    int slot
) {
    char name[VV_VILLAGE_NAME_MAX];
    char header[VV_VILLAGE_NAME_MAX + 32];

    if (game_id < GAME_VV1 || game_id > GAME_VV5 || save_buffer == NULL
        || slot < 1 || slot > 5) {
        return 0;
    }
    if (statistics_publisher_present()) {
        return 0;
    }
    if (!vv_village_name(game_id, (const unsigned char *)save_buffer - 8, name)) {
        name[0] = '\0';
    }
    if (!vv_village_header(header, sizeof header, name, slot)) {
        return 0;
    }
    vv_village_publish(header);
    return ensure_parentage_log(game_id, header, villager_table(game_id));
}

/* Cause of Death's install was refused (Codex, #512 review): its save hook
   will never name a village, so records held for it would otherwise wait for
   a later record to notice -- and with none, be lost at exit. It calls this at
   the moment of refusal: with no publisher left, every held record of this
   game is written now, unlabelled and in order, exactly as a record with no
   publisher is. With the statistics companion present they keep waiting for
   its save. Returns 1 when nothing of this game is still held. */
__declspec(dllexport) int __stdcall ReleaseHeldRecords(int game_id) {
    int i;
    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    if (village_publisher_present(game_id)) {
        return 0;
    }
    flush_pending(game_id, "", 1);
    for (i = 0; i < pending_count; ++i) {
        if (pending[i].game_id == game_id) {
            return 0;
        }
    }
    return 1;
}

/* The original two-argument form, kept for a population exporter that has not
   been rebuilt. With no table it cannot vouch for the tribe, so records keep
   being held and are written here at each save instead of at once. */
__declspec(dllexport) int __stdcall EnsureParentageLog(
    int game_id,
    const char *village
) {
    return ensure_parentage_log(game_id, village, NULL);
}

static int create_extra_log(const struct game_layout *g, int family, const char *village);

static int ensure_parentage_log(
    int game_id,
    const char *village,
    const void *records
) {
    const struct game_layout *g;
    wchar_t path[MAX_LOG_PATH];
    int existing = 0;
    FILE *file;
    int had_content;

    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    g = layout_of(game_id);
    if (!layout_is_usable(g)) {
        return 0;
    }
    if (village == NULL || village[0] == '\0') {
        /* Without the header the file could not be attributed to a village,
           and an unattributable log is worse than an absent one. */
        return 0;
    }
    /* The village has just been saved, so it is known: remember the tribe it
       holds, then write any records held since before this save under its
       header. See emit_record. */
    if (records != NULL) {
        remember_saved_tribe(game_id, (const unsigned char *)records);
    }
    flush_pending(game_id, village, 1);
    /* ASK FOR THE FILE A BIRTH WOULD USE, NOT THE ONE A CONCEPTION WOULD.

       for_birth = 1 returns the village's NEWEST EXISTING file; for_birth = 0
       returns the next one to write into, which after the 256th conception is
       a file that does not exist yet. Creating that one here would leave a
       header-only rollover sitting ahead of any conception -- and
       WriteParentageBirth picks the newest matching file, so a birth from the
       pregnancy still in flight would be written into it, apart from its own
       conception. That is the defect this feature exists alongside, not one
       to reintroduce. Found in review.

       With for_birth = 1 this creates a file only when the village has no
       matching log at all, which is exactly the case the owner asked for: a
       brand-new village, or one restarted after Start Over.

       The Deaths log is created the same way, when this install records
       deaths. Its result does not decide this function's: the births log is
       the one the callers have always asked about. */
    if (deaths_recorder_present()) {
        (void)create_extra_log(g, LOG_DEATHS, village);
        (void)create_extra_log(g, LOG_UNACCOUNTED, village);
    }
    if (events_recorder_present()) {
        (void)create_extra_log(g, LOG_EVENTS, village);
    }
    if (!select_log_file(g, village, path, &existing, 1)) {
        return 0;
    }
    if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) {
        return 1;               /* this village already has a log */
    }
    /* Measured BEFORE the open, which would create the file. */
    had_content = log_file_has_content(path);
    vv_log_words_appending((int)(g - GAME_LAYOUTS), path);
    file = _wfopen(path, L"a");
    if (file == NULL) {
        return 0;
    }
    /* Brand new means nothing on disk -- measured before the open, since
       opening creates the file. See log_file_has_content. */
    if (!had_content) {
        if (fprintf(file, "%s", village) < 0) {
            fclose(file);
            return 0;
        }
    }
    return fclose(file) == 0;
}

/* The Deaths log's counterpart of the above: created empty but headed, and
   only when the village has none. 1 when it exists afterwards. */
static int create_extra_log(const struct game_layout *g, int family, const char *village) {
    wchar_t path[MAX_LOG_PATH];
    int existing = 0;
    FILE *file;
    int had_content;

    if (!select_family_log_file(g, family, village, path, &existing, 1)) {
        return 0;
    }
    if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) {
        return 1;               /* this village already has a log */
    }
    /* Measured BEFORE the open, which would create the file. */
    had_content = log_file_has_content(path);
    vv_log_words_appending((int)(g - GAME_LAYOUTS), path);
    file = _wfopen(path, L"a");
    if (file == NULL) {
        return 0;
    }
    /* Brand new means nothing on disk -- measured before the open, since
       opening creates the file. See log_file_has_content. */
    if (!had_content) {
        if (fprintf(file, "%s", village) < 0) {
            fclose(file);
            return 0;
        }
    }
    return fclose(file) == 0;
}

__declspec(dllexport) int __stdcall WriteParentageRecord(
    int game_id,
    const void *records_pointer,
    const void *mother_pointer
) {
    return WriteParentageRecordWithFather(
        game_id, records_pointer, mother_pointer, NULL);
}

#ifdef VV_PARENTAGE_TESTABLE
/* Accessors for native/parentage_export/select_holes_harness.c.

   select_log_file's behaviour around the holes a reset leaves cannot be
   established by reading the source: the question is what it RETURNS when
   village A's files 1 and 3 are gone and village B still owns 2 and 4. The
   harness builds that layout on disk and asks. These exist only under this
   macro, so the shipped DLL is unchanged. */
const struct game_layout *vv_parentage_layout(int game) {
    if (game < 1 || game > 5) {
        return NULL;
    }
    return layout_of(game);
}

/* The room build_log_path keeps: every game's births log name is the same length.  (Split in two so the one
   literal of each name stays in its game's descriptor above.) */
#define BIRTHS_LOG_TAIL log_file_tail(L"Virtual Villagers 5 " L"Births and Conceptions Log")

int vv_parentage_log_folder(wchar_t *out) {
    return vv_save_subfolder_w(
        out, L"Virtual Villagers Fun Patcher Logs\\Births and Conceptions", BIRTHS_LOG_TAIL);
}

/* "...Logs\Save <slot>\Births and Conceptions" (native/shared/log_slot.h), made. */
int vv_parentage_slot_log_folder(int slot, wchar_t *out) {
    wchar_t sub[MAX_PATH];
    return vv_log_rel_w(sub, MAX_PATH, slot, BIRTHS_SUB) && vv_save_subfolder_w(out, sub, BIRTHS_LOG_TAIL);
}
#endif
