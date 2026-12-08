/* VVFP Village Population Export -- a roster snapshot of the living village.

   WHAT THIS IS

   The owner asked for "a log of all the villagers in the village with their:
   Name / head and body value / Parents names, head and body value if present /
   Likes and Dislikes / Skill values and fields", titled "Village Population",
   with "text files hold 256 villagers each".

   WHY A SNAPSHOT RATHER THAN A TRACKED LOG

   The request began as "record the resulting children's names for each
   pregnancy", which needed a way to know which children had already been
   logged. No such key exists: scanning every four-byte field across all 91
   villagers in one of the owner's VV5 saves found ZERO offsets unique across
   all of them, 79 distinct names among 91 villagers, and only 5 distinct
   values in the id field. A once-only guard would therefore have required a
   new per-villager flag written into the save, in four games.

   A snapshot needs none of that, because it does not care what it wrote last
   time. It enumerates the array and writes every live slot. The owner's own
   framing is what makes this sufficient: "the logs don't need to be
   complicated. players can match all the parentage and village logs to see
   whos who." Correlation is the reader's job, not the exporter's.

   WHICH GAMES

   VV3, VV4 and VV5. Their villager arrays sit at fixed module RVAs that the
   statistics companion already uses for the Village Elders row, so the array
   is reachable from the save hook with no new plumbing.

   VV1 AND VV2 ARE ABSENT ON PURPOSE. Their arrays are not reachable from any
   existing hook. VV1's conception routine is __thiscall and its `this` IS the
   array -- `array + 0x3E010` reaches the manager, which does not invert -- and
   its statistics hook at 0x41BF63 holds the save-state blob, not the array.
   Neither game has an established array RVA. Guessing one would walk 256
   records of arbitrary memory, so they wait for that measurement rather than
   shipping a plausible wrong base.

   WHAT IS NOT LOGGED, AND WHY

   Likes and dislikes. The strings exist in all five games and are genuine UI
   -- in VV5 they are string-table entries eSayLikes (id 0x1AC) and
   eSayDislikes (0x1AD), both referenced from the Details-panel builder. But
   those references place the LABEL. Disassembling the whole panel builder
   (0x43DC00..0x43DF00) and looking for any memory read with a displacement in
   the villager-record range 0x1000..0x2000 returns zero; its 31 calls are all
   widget construction, string-manager access and allocation, and it stores its
   widgets into [esi+0x74] and [esi+0x78] where esi is the panel, not a
   villager.

   So it is NOT established that a villager record stores a likes or dislikes
   value. The labels are reachable and the panel builder reads nothing from a
   villager record; where the displayed value comes from is unresolved. Those
   two fields are omitted rather than guessed. */

#include <windows.h>
#include "save_folder.h"
#include "long_name.h"       /* a long name's whole name (v1.35.89) */
#include "log_slot.h"         /* one folder of logs per save slot */
#include "log_words.h"
#include "special_title.h"
#include "patcher_files.h"
#include "custom_titles.h"
#include "custom_title_shown.h"   /* which record a bound custom title is shown on */
#include "former_heathens_read.h"
#include "mask_line.h"
#include "heathen_word.h"   /* "Faction: Heathen", or "Isolan" with Guardians of Isola */
#include "villager_lookalike.h"  /* statues, ghosts and stand-ins are no villagers */
#include "vv3_villager_table.h"
#include "vv4_villager_table.h"
#include "vv5_villager_table.h"
#include <stdio.h>
#include <string.h>
#include <wchar.h>

enum {
    GAME_VV1 = 1,
    GAME_VV2 = 2,
    GAME_VV3 = 3,
    GAME_VV4 = 4,
    GAME_VV5 = 5,

    /* Every MAX_LONG_PATH buffer is STATIC, never a local: each is 64 KB, and the roster runs inside the
       game's save (The Lost Children's save routine alone holds a 193 KB frame), so thirteen of them on the
       stack (about 700 KB) could overflow the game's 1 MB stack.  The game calls this from one thread. */
    MAX_LONG_PATH = 32768,

    /* A fixed local bound for a name, checked against each game's own
       name_capacity before use, so a game with a longer field fails the guard
       rather than overrunning the buffer. */
    MAX_NAME_BYTES = 256,     /* a name read whole from the Long Names file (long_name.h) fits */

    /* The owner asked for "text files hold 256 villagers each". No game's
       array is larger (A New Home and The Lost Children 256, the later games
       150, or 256 with 256 Villagers), so one file holds a whole village --
       but the roll is implemented rather than assumed. */
    VILLAGERS_PER_FILE = 256,

    /* No game has more skills than this. Checked per game below. */
    MAX_SKILLS = 8
};

/* The preference list each game indexes for likes and dislikes.

   One comma-separated list per game, matching the string the executable keeps
   in its own table under eSayLikesList / eSayDislikesList. It grew across the
   series -- 47 entries in VV1, 62 in VV2, 79 in the three later games -- so a
   game must use its own rather than a shared one, and the list is ZERO-BASED:
   index 0 is "ants", with no adjustment.

   Held here rather than read out of the running executable because the address
   differs per game and this companion already receives the game id; reading it
   from the image would add a second thing to keep in step for no benefit. */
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

/* Copy the index-th comma-separated entry of `list` into `out`.

   Returns 0 when the index is outside the list, which is how an empty slot and
   a corrupt one both end up reported as absent rather than as a wrong name. */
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

/* Every filled entry of a preference array, in slot order, ", " between them
   -- the game's own Details panel lists them all ("green, crowds"), and so
   does the Island Events log (VillagePreferenceListText, the same words and
   the same separator).  0 when every slot is empty.

   Empty is -1 OR an index past the end of the list; both appear in real
   villages, and an empty slot between two filled ones is skipped, not
   printed.  A list that would not fit `out` stops at the last whole word. */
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

/* Per-game record geometry.

   Every offset here is already established and in use by a shipped companion,
   with the instruction that proves it recorded at its original site rather
   than restated here -- a second copy is exactly what went stale last time
   this file's sibling carried one.

   The villager array base, record base, stride, slots, active flag and skill
   table all come from the statistics companion's Village Elders row
   (native/statistics_export/statistics_export.c). Name, head and body come
   from the parentage companion's layout table
   (native/parentage_export/parentage_export.c). The father name offset is the
   copy each game makes onto the mother at conception. */
struct game_layout {
    int supported;
    unsigned int villagers_rva;   /* from the module base */
    /* How villagers_rva reaches the array.
       0: the RVA IS the array (VV3, VV4, VV5).
       1: the RVA is a GLOBAL holding a pointer to it (VV1, VV2).

       Kept as its own field rather than folded into the RVA, because the two
       cases differ in a way that must not be lost: VV1's and VV2's arrays are
       allocated LAZILY, so the global reads null until the game first builds
       one. Treating such an RVA as the array walks the pointer variable
       itself and reads 256 records of neighbouring .data. */
    int villagers_rva_is_pointer;
    unsigned int record_base;     /* container header before slot 0 */
    unsigned int stride;
    unsigned int slots;
    unsigned int active;          /* u8, == 1 when the slot is live */
    unsigned int age;             /* i32 */
    unsigned int head;            /* i32 */
    unsigned int body;            /* i32 */
    unsigned int name;            /* char[name_capacity] */
    unsigned int name_capacity;
    /* The father's details, copied onto the MOTHER at conception. Present in
       VV3/VV4/VV5; this is the "if present" the owner's spec allows for.
       Zero means the game copies nothing. */
    unsigned int father_name;
    unsigned int father_name_capacity;
    unsigned int father_head;
    unsigned int father_body;
    /* THIS VILLAGER'S OWN PARENTS -- a different thing entirely from the
       father fields above, which describe the man who fathered the child a
       woman is currently carrying.

       VV2 through VV5 keep both parents' head and body on every villager's
       own record and keep them for life, adults included, so a villager's
       ancestry is readable at any moment rather than only at a birth. VV1
       stores nothing of the kind and reconstructs it in a sidecar instead,
       so its four values here are zero and write_vv1_own_parents supplies
       the block.

       Measured live in each game rather than taken from the one documented
       pair, by three independent tests: the pair matching some living
       villager's actual appearance far above chance (0% for a control
       field); grouping into sibling sets, where a wrong offset gives one
       constant shared by everyone or values shifted by a field; and, in VV2,
       the father pair matching 47 males and no females while the mother pair
       matched 79 females and no males. The owner's own facts corroborate it:
       one male fathers many children, so a single father pair recurs across
       several mothers, which is exactly the shape the data has.

       The NAMES are stored too, as plain strings on the child: the owner's
       own statement of how the series works, confirmed live in every game
       that has them. That is what makes this block readable on its own
       rather than a pair of numbers the reader has to match against the
       roster. A name field resolves only to villagers of the right sex --
       VV2's father field scored 74 male and 0 female, its mother field 85
       female and 0 male -- and the names agree with the appearance pairs
       beside them for 141 of 159 stored parents. The 18 that differ are
       villagers whose looks changed after the birth, which the Origins
       upgrades do to a whole village at once, so the pairs are a birth-time
       snapshot while the name still points at the living villager.

       Zero means the game does not store it. */
    unsigned int parent_father_name;
    unsigned int parent_mother_name;
    unsigned int parent_name_capacity;
    unsigned int parent_father_head;
    unsigned int parent_father_body;
    unsigned int parent_mother_head;
    unsigned int parent_mother_body;
    unsigned int skills;          /* i32[skill_count] or float[skill_count] */
    unsigned int skill_count;
    int skills_are_float;
    /* The villager's likes and dislikes.

       Each is an ARRAY of consecutive i32 indices into the game's own
       preference list, not a single field -- the owner's rule: "in general
       likes and dislikes are arrays for all 5 games". A slot is empty when it
       reads -1 or a value at or past the end of the list; both markers occur
       in real villages and mean the same thing.

       The game's Details panel lists EVERY filled entry of each array, in
       slot order, so that is what this reports (seen live on v1.35.68: The
       Tree of Life's Mahi Chuchip and New Believers' Dado, "herbs, crowds",
       which the old first-entry-only line printed as "herbs").  An empty slot
       is skipped wherever it sits: one villager's first dislike slot was
       empty and the panel showed the second's; one with all three empty had
       a blank panel line.

       Zero when the offsets are not established for a game. */
    /* Pregnancy, where the field is measured. Both are 0 for a game whose
       field has not been established, and nothing is printed for it --
       the same rule the skill table already follows.

       `age_at_conception` is what the owner named it, and the live values
       say the same: VV1's Akika was age 827 holding 787, Hawa 822 holding
       782, so the field is the age she WAS when she conceived, not a
       countdown, and the gap is how far the pregnancy has run.  It is zero
       when not carrying, which is what makes it the pregnancy test; only
       that zero/non-zero state is printed, because the raw age would change
       nothing about the fact and would differ in every snapshot.

       `litter` is the number of babies in this pregnancy. */
    unsigned int age_at_conception;
    unsigned int litter;
    unsigned int likes;
    unsigned int dislikes;
    unsigned int preference_slots;
    /* Which preference list this game's indices refer to. The list length
       differs per game, so indexing VV1's 47 entries with a VV5 index would
       silently produce the wrong word rather than fail. */
    const char *preference_list;
    const char *title;
    /* The villager's sex (the owner, 2026-10-06: "add the sex to all
       villagers in the logs"): its i32 field and the values the game stores
       for a male and a female -- 1 / 2 in A New Home and The Lost Children,
       0 / 1 in the later games, as the Cause of Death companion's table. */
    unsigned int sex;
    int sex_male;
    int sex_female;
    /* The villager's health, i32: an occupied record at 0 or below is a body
       awaiting burial, not a living villager (the owner, 2026-10-10: a
       starved tribe's seven skeletons were listed as living).  The Cause of
       Death companion's table (vvfp_cause_of_death.c) and its living test,
       rec_health(record) > 0. */
    unsigned int health;
};

static const struct game_layout GAME_LAYOUTS[6] = {
    /* index 0 unused so a game id indexes directly */
    { 0 },
    /* VV1 -- A New Home.
       The array is a lazily-allocated singleton behind the global at
       0x48B614 (RVA 0x8B614): the game loads it, and on the null path
       allocates 0x3E034 bytes, constructs, and stores the result back.
       Three checks agree that this allocation is the villager array --
       256 * 0x3D8 = 0x3D800 fits inside it with a 0x834 trailer, the
       manager field the conception routine reads with
       `mov edi,[edi+0x3E010]` falls inside that trailer rather than past
       the end, and the global is in .data with the WRITE bit, read once and
       written twice, which is the shape of a lazily-built singleton.

       VV1 copies nothing about the father onto the mother, so the father
       block is zero here; its Father: lines come from the parentage
       companion's record of the conception (write_vv1_expected_father).
       Its skill table comes from the shipped Origins Full Mastery
       walker, which sets every villager's every skill to mastered and so
       has to know exactly where they are: it compares [esi+0x3BC] through
       [esi+0x3CC] against 100 while striding esi by 0x3D8. That is the
       same stride this row already carries, and the five fields sit just
       above the likes and dislikes arrays at 0x398 and 0x3A8. */
    {
        1, 0x8B614u, 1,
        0u, 0x3D8u, 256u,
        0x28u, 0x348u, 0x360u, 0x364u,
        0x370u, 0x1Cu,
        0u, 0u, 0u, 0u,               /* no pregnancy-father copy in VV1:
                                         the sidecar supplies it */
        0u, 0u, 0u, 0u, 0u, 0u, 0u,   /* and no parents on the record at all:
                                         the sidecar supplies VV1's block */
        0x3BCu, 5u, 0,
        0x358u, 0x35Cu,
        0x398u, 0x3A8u, 4u,
        PREFERENCES_47,
        "Virtual Villagers 1",
        0x350u, 1, 2,
        0x344u
    },
    /* VV2 -- The Lost Children. The same singleton shape as VV1: the global
       at 0x499F24 (RVA 0x99F24), allocation 0xE57500, and the manager field
       the shipped statistics companion already reads at +0xE574D4 falls
       inside the 0xE900 trailer after 256 * 0xE48C = 0xE48C00.

       That manager offset is what located the allocation. Searching for
       0xE48C * slots found nothing at any slot count, because the object is
       larger than its slots; searching at or above the manager field's own
       offset returned exactly one candidate.

       VV2 copies the father's head and body onto the mother at conception
       (+0x5E0 and +0x5DC, body four bytes BEFORE head as in every game), and
       his name at +0x5C0. */
    {
        1, 0x99F24u, 1,
        0u, 0xE48Cu, 256u,
        0x30u, 0x530u, 0x548u, 0x54Cu,
        0x564u, 0x18u,
        0x5C0u, 0x18u, 0x5E0u, 0x5DCu,  /* capacity spelled out; parentage
           declares 0 for this, meaning "same as the villager's own name",
           which for VV2 is 0x18 -- the same number, stated rather than
           implied, because this exporter has no such defaulting rule */
        /* This villager's OWN parents. Measured live across 95 villagers,
           and VV2 settles it more sharply than any other game: the father
           pair matched 47 living MALES and not one female, the mother pair
           79 living FEMALES and not one male. Sibling grouping agrees --
           five villagers share father (11,16) with mother (19,9), and that
           same father recurs with several different mothers. */
        0x57Du, 0x596u, 0x18u, 0x5B0u, 0x5B4u, 0x5B8u, 0x5BCu,
        /* Five int32 skills, from the shipped Origins Full Mastery
           walker: it compares [esi+0x7E4] through [esi+0x7F4] against
           100 while striding esi by 0xE48C, the stride this row already
           carries. The standalone Full Mastery candidate agrees in both
           of its build modes and additionally compares against 0x58,
           the game's own mastery predicate. */
        0x7E4u, 5u, 0,
        /* Confirmed from two independent sources rather than the game's own
           Details panel: VV2's stock executable crashes on startup on the
           owner's machine (0xC0000005 at 0x44C823, an unbounded villager-array
           walk), so no screen was available to read. The offsets were derived
           from a save file and, separately, from live memory in the owner's
           fixed modded build, and the two agree villager by villager. */
        /* 62 slots, not 4: 0x6E8 - 0x5F0 is exactly 62 dwords, the VV2
           Origins companion declares likes[62]/dislikes[62] and walks all
           of them, and dislikes[62] ends at 0x7E0 where the skills begin
           at 0x7E4.  A count of 4 reported "(none)" for any villager
           whose first filled entry sat in slots 4..61. */
        /* Confirmed against the owner's Cheat Engine table, which resolves
           Villager 1's record to base 0x0D730020: Babyplets is listed at
           0x0D730564, i.e. base+0x544, and the pregnancy field one dword
           below it at +0x540.  Live, +0x540 is the only field in the whole
           0xE48C record that is non-zero for exactly the carrying women and
           zero for every other villager, and the game's own Villager Detail
           screen confirms one of them (Jade) is nursing.  The owner treats
           pregnant and nursing as one state, so that is the state logged. */
        0x540u, 0x544u,
        0x5F0u, 0x6E8u, 62u,
        PREFERENCES_62,
        "Virtual Villagers 2",
        0x538u, 1, 2,
        0x52Cu
    },
    /* VV3 -- The Secret City. Skills are INT32 here and the game's own
       predicate compares against 0x58, so the float path must not be used. */
    {
        1, 0x19E110u, 0,
        0x14u, 0x1F8Cu, 150u,
        0xF10u, 0xDC4u, 0xDF0u, 0xDF4u,
        0xDD4u, 0x19u,
        0xE48u, 0x18u, 0xE68u, 0xE64u,
        0xDF8u, 0xE11u, 0x19u, 0xE2Cu, 0xE30u, 0xE34u, 0xE38u,
        0xEACu, 5u, 0,
        0xE8Cu, 0xE90u,
        0xFB4u, 0xFC0u, 3u,
        PREFERENCES_79_VV3,
        "Virtual Villagers 3",
        0xDC8u, 0, 1,
        0xE78u
    },
    /* VV4 -- The Tree of Life. */
    {
        1, 0x10E568u, 0,
        0x44u, 0x2E3Cu, 150u,
        0x1CC4u, 0x1B8Cu, 0x1BB8u, 0x1BBCu,
        0x1B9Cu, 0x19u,
        0x1C10u, 0x18u, 0x1C30u, 0x1C2Cu,
        0x1BC0u, 0x1BD9u, 0x19u, 0x1BF4u, 0x1BF8u, 0x1BFCu, 0x1C00u,
        0x1C5Cu, 5u, 1,
        0x1C4Cu, 0x1C50u,
        0x1E60u, 0x1E6Cu, 3u,
        PREFERENCES_79,
        "Virtual Villagers 4",
        0x1B90u, 0, 1,
        0x1C40u
    },
    /* VV5 -- New Believers. Six skills, one more than VV3 and VV4. */
    {
        1, 0x154148u, 0,
        0x48u, 0x2F44u, 150u,
        0x1CD4u, 0x1B8Cu, 0x1BB8u, 0x1BBCu,
        0x1B9Cu, 0x19u,
        0x1C10u, 0x18u, 0x1C30u, 0x1C2Cu,
        0x1BC0u, 0x1BD9u, 0x19u, 0x1BF4u, 0x1BF8u, 0x1BFCu, 0x1C00u,
        0x1C5Cu, 6u, 1,
        0x1C4Cu, 0x1C50u,
        0x1F5Cu, 0x1F68u, 3u,
        PREFERENCES_79,
        "Virtual Villagers 5",
        0x1B90u, 0, 1,
        0x1C40u
    }
};

/* The skill names, per game, in the order EACH GAME STORES THEM.

   A game's Details screen lists the skills in one order and the record
   stores them in another, and the orders differ BETWEEN games too, so one
   game's answer must never be assumed for another.  VV1 and VV2 hold
   Building at index 1; VV3, VV4 and VV5 hold it at index 4.

   Every order below is measured against the owner's running game, each
   slot named by a villager whose own Details screen showed that bar.  The
   table immediately below is the original, kept for any game not yet
   checked against its own screen. */
static const char *const SKILL_NAMES_UNVERIFIED[MAX_SKILLS] = {
    "Farming", "Building", "Research", "Healing", "Breeding", "Parenting",
    "(skill 7)", "(skill 8)"
};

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

static const char *const *skill_names_for(int game_id) {
    if (game_id == GAME_VV1) { return SKILL_NAMES_VV1; }
    if (game_id == GAME_VV2) { return SKILL_NAMES_VV2; }
    if (game_id == GAME_VV3) { return SKILL_NAMES_VV3; }
    if (game_id == GAME_VV4) { return SKILL_NAMES_VV4; }
    if (game_id == GAME_VV5) { return SKILL_NAMES_VV5; }
    return SKILL_NAMES_UNVERIFIED;
}

/* Reject a layout whose geometry is not self-consistent.

   A wrong offset does not crash, it silently logs the wrong number -- and a
   roster of 150 wrong numbers looks exactly like a roster of right ones. So
   every field must fit inside the record before anything is read. */
static int layout_is_sane(const struct game_layout *g) {
    const unsigned int WORD = 4u;
    if (!g->supported || g->stride == 0u || g->slots == 0u) {
        return 0;
    }
    if (g->name_capacity == 0u || g->name_capacity + 1u > MAX_NAME_BYTES) {
        return 0;
    }
    /* A zero skill count means "this game's skill table is not established",
       which VV1 and VV2 legitimately are. Their rosters omit the Skills block
       entirely rather than printing a guessed offset's contents. */
    if (g->skill_count > MAX_SKILLS) {
        return 0;
    }
    if (g->active + 1u > g->stride) return 0;
    /* Every game has a health field: without one, every body would read as
       living (living_villager). */
    if (g->health == 0u || g->health + WORD > g->stride) return 0;
    if (g->age + WORD > g->stride) return 0;
    if (g->head + WORD > g->stride) return 0;
    if (g->body + WORD > g->stride) return 0;
    if (g->name + g->name_capacity > g->stride) return 0;
    if (g->skill_count != 0u
            && g->skills + g->skill_count * WORD > g->stride) {
        return 0;
    }
    /* Declared pregnancy fields must fit whole, like every other field: a
       field reaching past the stride would read the NEXT villager's record
       and report one villager's pregnancy as another's. */
    if (g->age_at_conception != 0u && g->age_at_conception + WORD > g->stride) return 0;
    if (g->litter != 0u && g->litter + WORD > g->stride) return 0;
    /* Both preference arrays, when declared, must fit whole. A slot reaching
       past the stride would read the NEXT villager's record and report one
       villager's taste as another's. */
    if (g->likes != 0u || g->dislikes != 0u) {
        if (g->likes == 0u || g->dislikes == 0u || g->preference_slots == 0u) {
            return 0;
        }
        if (g->likes + g->preference_slots * WORD > g->stride) return 0;
        if (g->dislikes + g->preference_slots * WORD > g->stride) return 0;
    }
    /* The father block is optional, but if any part of it is declared the
       whole of it must be, and must fit. Half a block would print a name
       beside somebody else's appearance. */
    if (g->father_name != 0u || g->father_head != 0u || g->father_body != 0u) {
        if (g->father_name == 0u || g->father_head == 0u
                || g->father_body == 0u || g->father_name_capacity == 0u) {
            return 0;
        }
        if (g->father_name_capacity + 1u > MAX_NAME_BYTES) return 0;
        if (g->father_name + g->father_name_capacity > g->stride) return 0;
    }
    /* This villager's own parents: a game that names one of the four must
       name all four, and every read must fit inside the record. All zero
       means the game does not store them (VV1), and then nothing is printed
       from here -- VV1's sidecar supplies its block instead. */
    if (g->parent_father_name != 0u || g->parent_mother_name != 0u
            || g->parent_father_head != 0u || g->parent_father_body != 0u
            || g->parent_mother_head != 0u || g->parent_mother_body != 0u) {
        if (g->parent_father_name == 0u || g->parent_mother_name == 0u
                || g->parent_name_capacity == 0u
                || g->parent_father_head == 0u || g->parent_father_body == 0u
                || g->parent_mother_head == 0u || g->parent_mother_body == 0u) {
            return 0;
        }
        if (g->parent_name_capacity + 1u > MAX_NAME_BYTES) return 0;
        if (g->parent_father_name + g->parent_name_capacity > g->stride) return 0;
        if (g->parent_mother_name + g->parent_name_capacity > g->stride) return 0;
        if (g->parent_father_head + WORD > g->stride) return 0;
        if (g->parent_father_body + WORD > g->stride) return 0;
        if (g->parent_mother_head + WORD > g->stride) return 0;
        if (g->parent_mother_body + WORD > g->stride) return 0;
        if (g->father_head + WORD > g->stride) return 0;
        if (g->father_body + WORD > g->stride) return 0;
    }
    return 1;
}

/* Copy a fixed-width, possibly unterminated name field and force a
   terminator. The games do not guarantee one: VV1's copier is sprintf with
   count 0x7FFFFFFF, and the conception copy writes 0x18 bytes into a 0x19
   field, so byte 25 can be stale. */
static void copy_name_field(
    const unsigned char *source,
    unsigned int capacity,
    char *destination,
    size_t destination_size
) {
    size_t limit = capacity < destination_size - 1
        ? (size_t)capacity
        : destination_size - 1;
    memcpy(destination, source, limit);
    destination[limit] = '\0';
    vv_long_name_into(destination, destination_size);     /* whole, when it fits */
}

/* Build "<exe folder>\Village Population <n>.txt" and its .tmp sibling.

   Two paths, because the roster is published by writing the temporary and
   renaming over the destination. Truncating the destination up front would
   destroy the last good snapshot before a single villager had been written,
   so a full disk or a crash mid-write would leave the player with an empty
   roster where they previously had a complete one. The statistics companion
   already publishes this way; this follows it. */
static int build_log_paths(
    int slot,
    int index,
    wchar_t *temporary,
    wchar_t *destination
) {
    static wchar_t module_path[MAX_LONG_PATH];
    wchar_t sub[MAX_PATH];
    /* The export belongs with the SAVE, not with the executable.
       See native/shared/save_folder.h: this used to strip to the exe's own
       directory, which put exported logs in the install folder while the
       village they describe lives under Documents\LDW\<exe basename>\. */
    /* The owner's layout: every exported log lives under
       <save folder>\Virtual Villagers Fun Patcher Logs\, one subfolder per kind. The roster is
       "Tribe Population". */
    /* ...in the slot's own folder, "...Logs\Save <slot>\Tribe Population" (native/shared/log_slot.h:
       the slot the village header names; none named, the shared folder as before).  A shared
       roster an older build left is never touched again. */
    /* The reserve is the exact longest name put in the folder, measured (never a guessed slack):
       "\Village Population <n>.tmp" and its ".txt" twin.  A village holds at most 256 villagers, so
       <n> (the stale sweep's slots / 256 + 2 included) is one digit; a longer one is still
       length-checked below. */
    if (!vv_log_rel_w(sub, MAX_PATH, slot, L"Tribe Population")
        || !vv_save_subfolder_w(module_path, sub,
                                (int)(sizeof(L"\\Village Population 9.tmp") / sizeof(wchar_t)) - 1)) {
        return 0;
    }
    if (_snwprintf_s(
            temporary, MAX_LONG_PATH, _TRUNCATE,
            L"%ls\\Village Population %d.tmp", module_path, index) < 0) {
        return 0;
    }
    if (_snwprintf_s(
            destination, MAX_LONG_PATH, _TRUNCATE,
            L"%ls\\Village Population %d.txt", module_path, index) < 0) {
        return 0;
    }
    return 1;
}

/* Close the temporary and rename it over the destination.

   Returns 0 on any failure, having removed the temporary so a half-written
   roster is never left lying beside the executable. */
static int publish_file(FILE *file, const wchar_t *temporary,
                        const wchar_t *destination) {
    /* Flushed separately from the close so a write error is seen while it can
       still fail the call, rather than being swallowed by fclose and leaving
       a truncated file published as complete. */
    if (fflush(file) != 0) {
        fclose(file);
        DeleteFileW(temporary);
        return 0;
    }
    if (fclose(file) != 0) {
        DeleteFileW(temporary);
        return 0;
    }
    if (!MoveFileExW(temporary, destination,
                     MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileW(temporary);
        return 0;
    }
    return 1;
}

/* Write one villager's block. Returns 0 on any write failure. */
/* ---- A New Home: the villager's OWN parents -----------------------------

   Every other game records only the father of a pregnancy on the mother,
   which is what the "Father:" block below prints.  A New Home records
   nothing -- but "VVFP VV1 Parentage.dll" (Show Parents in Details Screen)
   keeps each villager's own mother and father in a sidecar, and hands them
   back by record index.  Resolved once, from the executable's own directory,
   never from DllMain; absent companion, absent block. */
typedef int (__stdcall *vv1_parents_query_t)(int index, int *out);
typedef int (__stdcall *vv1_parents_names_t)(int index, char *father, char *mother, int capacity);
static int vv1_parents_state;     /* 0 = not tried, 1 = resolved, -1 = unavailable */
static vv1_parents_query_t vv1_parents_query;
static vv1_parents_names_t vv1_parents_names;
typedef int (__stdcall *vv1_expected_father_t)(int index, int *looks, char *name, int capacity);
static vv1_expected_father_t vv1_expected_father;

static int vv1_parents_resolve(void) {
    HMODULE companion;
    if (vv1_parents_state != 0) {
        return vv1_parents_state == 1;
    }
    vv1_parents_state = -1;
    companion = vvfp_load_patcher_dll("VVFP VV1 Parentage.dll");
    if (companion == NULL) {
        return 0;
    }
    vv1_parents_query = (vv1_parents_query_t)GetProcAddress(companion, "Vv1ParentageQuery");
    vv1_parents_names = (vv1_parents_names_t)GetProcAddress(companion, "Vv1ParentageQueryNames");
    /* Optional: a companion that predates it still supplies the parents. */
    vv1_expected_father = (vv1_expected_father_t)GetProcAddress(companion, "Vv1ParentageQueryExpectedFather");
    if (vv1_parents_query == NULL || vv1_parents_names == NULL) {
        return 0;
    }
    vv1_parents_state = 1;
    return 1;
}

/* A New Home's "Father:" block -- the father of the child she is CARRYING,
   in exactly the shape the later games print from the copy on the mother.
   A New Home copies nothing onto her, but the parentage companion keeps the
   father it captured at conception in its pregnancy stash, and hands back
   the very father her child will be born to (the same rule its birth
   follows, the Births log's confirmation included).  Gated on the pregnancy
   by the caller and again by the companion; no companion, no export, or no
   recorded father: no block, as the later games print none for an empty
   name.  Returns 0 only on a write failure. */
static int write_vv1_expected_father(FILE *file, int index) {
    int looks[2];
    char father[MAX_NAME_BYTES];
    if (!vv1_parents_resolve() || vv1_expected_father == NULL
        || !vv1_expected_father(index, looks, father, (int)sizeof(father))) {
        return 1;
    }
    if (father[0] == '\0') {
        return 1;
    }
    /* A father whose name is known but a look not (a stash an earlier build
       wrote): the block is still written, the look "(unknown)" -- the name
       is never dropped for want of a look (0 is a real look, -1 is none). */
    if (fprintf(file, "  Father: %s\n", father) < 0) return 0;
    if ((looks[0] >= 0 ? fprintf(file, "    Head: %d\n", looks[0]) : fprintf(file, "    Head: (unknown)\n")) < 0) {
        return 0;
    }
    if ((looks[1] >= 0 ? fprintf(file, "    Body: %d\n", looks[1]) : fprintf(file, "    Body: (unknown)\n")) < 0) {
        return 0;
    }
    return 1;
}

/* Ask the parentage companion to create this village's log if it has none.

   The owner asked for the logs to exist as soon as a village does, rather
   than appearing only once something happens in it. This runs on every save,
   which covers both cases they named: a brand-new village in a slot, and a
   village restarted with Start Over, since a reset deletes the old files and
   the next save then finds none.

   The call goes DLL to DLL. Both companions ship together, so the dependency
   is safe, and it costs the executable no new bytes.

   Every failure is silent and harmless. A missing companion, a missing
   export or a refused write all leave the log to be created by the first
   real record exactly as before; none of them may disturb the roster, which
   is the file the player actually relies on. */
typedef int (__stdcall *ensure_parentage_log_t)(int, const char *);
/* The form that also takes the villager table, so the parentage companion can
   tell whether a later record still belongs to the tribe just saved (#449
   review). Preferred when present; the two-argument form is the fallback for
   a companion that predates it. */
typedef int (__stdcall *ensure_parentage_log_for_village_t)(int, const char *, const void *);
static int parentage_log_state;      /* 0 unknown, 1 resolved, -1 failed */
static ensure_parentage_log_t ensure_parentage_log;
static ensure_parentage_log_for_village_t ensure_parentage_log_with_tribe;

static void ensure_parentage_log_for_village(int game_id, const char *village,
                                             const unsigned char *villagers) {
    HMODULE companion;

    if (village == NULL || village[0] == '\0') {
        /* Without a header the file could not be attributed to a village,
           and Start Over matches files to villages by that first line. */
        return;
    }
    if (parentage_log_state == 0) {
        parentage_log_state = -1;
        companion = vvfp_load_patcher_dll("VVFP Parentage Export.dll");
        if (companion == NULL) {
            return;
        }
        ensure_parentage_log_with_tribe = (ensure_parentage_log_for_village_t)
            GetProcAddress(companion, "EnsureParentageLogForVillage");
        ensure_parentage_log = (ensure_parentage_log_t)GetProcAddress(
            companion, "EnsureParentageLog");
        if (ensure_parentage_log_with_tribe == NULL && ensure_parentage_log == NULL) {
            return;
        }
        parentage_log_state = 1;
    }
    if (parentage_log_state == 1) {
        if (ensure_parentage_log_with_tribe != NULL) {
            (void)ensure_parentage_log_with_tribe(game_id, village, villagers);
        } else {
            (void)ensure_parentage_log(game_id, village);
        }
    }
}

/* The block, when at least one parent is known.  Returns 0 only on a write
   failure. */
static int write_vv1_own_parents(FILE *file, int index) {
    int parents[4];
    char father[MAX_NAME_BYTES];
    char mother[MAX_NAME_BYTES];
    int father_known, mother_known;
    if (!vv1_parents_resolve()
        || !vv1_parents_query(index, parents)
        || !vv1_parents_names(index, father, mother, (int)sizeof(father))) {
        return 1;
    }
    father_known = parents[0] >= 0 && parents[1] >= 0;
    mother_known = parents[2] >= 0 && parents[3] >= 0;
    if (!father_known && !mother_known) {
        return 1;
    }
    if (fprintf(file, "  Parents:\n") < 0) return 0;
    if (father_known) {
        if (fprintf(file, "    Father: %s\n      Head: %d\n      Body: %d\n",
                    father[0] ? father : "(unnamed)", parents[0], parents[1]) < 0) return 0;
    }
    if (mother_known) {
        if (fprintf(file, "    Mother: %s\n      Head: %d\n      Body: %d\n",
                    mother[0] ? mother : "(unnamed)", parents[2], parents[3]) < 0) return 0;
    }
    return 1;
}

/* Custom titles (Story / Cheat Upgrades, Custom Island Event).

   The owner: a custom title is shown everywhere the title shows -- "the
   villager panel, Details, and the patcher logs".  The titles are kept per
   save slot in native/shared/custom_titles.h's .dat file; this roster and
   the history print a villager's custom title under its name.  The slot is
   the one the village header names ("Village: <name> (Save <n>)"); a title
   is printed only for the record it was set for AND only while that record
   holds the villager whose name it was set for, exactly as the villager
   panel shows it.  No file, an unreadable file or a header without a slot:
   no titles, and nothing else changes. */
static vv_custom_title g_custom_titles[VV_TITLES_MAX];
static int g_custom_title_count;

/* The LAST " (Save " marker, as the reset reads it (save_reset_export.c's
   header_is_for_slot): the exporters append the slot after the name, so a
   village whose own name contains "(Save 2)" cannot shadow the real one. */
static int village_save_slot(const char *village) {
    const char *at = NULL;
    const char *scan = village;
    for (;;) {
        const char *hit = strstr(scan, " (Save ");
        if (hit == NULL) {
            break;
        }
        at = hit;
        scan = hit + 1;
    }
    if (at == NULL || at[7] < '1' || at[7] > '5' || at[8] != ')') {
        return 0;
    }
    return at[7] - '0';
}

/* New Believers' Former Heathens file for the village's slot
   (native/shared/former_heathens.h), read with the titles: who was converted
   from the Heathens and which mask they wore, for the Special villager line. */
static unsigned char g_former[VV_FORMER_FILE_MAX];
static int g_former_loaded;

/* A living villager of the tribe: the slot is live, the record is not a
   look-alike (villager_lookalike.h) and its health is above 0.  A live
   record at health 0 or below is a body awaiting burial -- the game keeps it
   in the table until it is buried -- and is neither listed in the Population
   nor in the History; its Death record comes from the burial (Cause of
   Death).  The test is the Cause of Death companion's own: rec_present,
   !rec_lookalike, rec_health > 0 (cod_lost.inc, cod_gone.inc).  New
   Believers' villager being reanimated (+0x1CE1) stays a look-alike here,
   as in the game's own list and the Statistics roster. */
static int living_villager(const struct game_layout *g, const unsigned char *record) {
    if (*(const unsigned char *)(record + g->active) != 1) {
        return 0;
    }
    return !vv_lookalike(g->stride, record) && *(const int *)(record + g->health) > 0;
}

static const char *special_title_of(int game_id, const struct game_layout *g, const unsigned char *record) {
    int kind = -1;
    if (g_former_loaded && g->likes != 0u) {
        kind = vv_former_lookup(g_former, vv_title_identity(record, g->name, g->name_capacity, g->likes,
                                                            g->dislikes, g->preference_slots));
    }
    return vv_special_title_former(game_id, record, kind);
}

static void load_custom_titles(int game_id, const struct game_layout *g, const char *village) {
    static unsigned char data[VV_TITLES_FILE_MAX];
    char folder[MAX_PATH];
    char path[MAX_PATH];
    vv_titles_check check;
    HANDLE h;
    DWORD got = 0;
    int slot = village_save_slot(village);
    g_custom_title_count = 0;
    g_former_loaded = game_id == GAME_VV5 && vv_former_load(slot, g_former);
    if (slot == 0 || !vv_save_folder(folder, (int)sizeof("\\" VV_TITLES_SUBFOLDER "\\Custom Titles - Save 0.dat"))) {
        return;
    }
    lstrcatA(folder, "\\" VV_TITLES_SUBFOLDER);
    if (!vv_titles_file_name(path, MAX_PATH, folder, slot)) {
        return;
    }
    (void)vv_ps_route_a(path, MAX_PATH, 0);     /* the save's own folder, or the older layout's (per_save.h) */
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return;
    }
    if (!ReadFile(h, data, sizeof data, &got, NULL)) {
        got = 0;
    }
    CloseHandle(h);
    check.game = game_id;
    check.slots = g->slots;
    if (got > 0 && vv_titles_validate(data, got, &check)) {
        g_custom_title_count = vv_titles_parse(data, g_custom_titles);
    }
}

/* New Believers' Former Heathens (Codex, #553): an identity two present villagers carry is
   nobody's, so neither is given the title.  Its entry's identity is cleared (an identity is
   never 0), so the lookup finds nothing.  (The file keeps no record index, so nothing else
   can tell the two apart.)  Carriers are counted over every occupied record that is no
   look-alike, a body awaiting burial included, NOT living_villager -- the parentage
   exporter's record_special_title counts them the same way. */
static void drop_ambiguous_former(const struct game_layout *g, const unsigned char *villagers) {
    unsigned int count, i, index;
    if (!g_former_loaded) {
        return;
    }
    count = vv_former_u32(g_former + 12);
    for (i = 0; i < count; ++i) {
        unsigned char *e = g_former + VV_FORMER_HEADER + i * VV_FORMER_ENTRY;
        unsigned int identity = vv_former_u32(e);
        int carriers = 0;
        for (index = 0; index < g->slots; ++index) {
            const unsigned char *record = villagers + g->record_base + index * g->stride;
            if (*(const unsigned char *)(record + g->active) == 1 && !vv_lookalike(g->stride, record)
                && vv_title_identity(record, g->name, g->name_capacity, g->likes,
                                     g->dislikes, g->preference_slots) == identity) {
                ++carriers;
            }
        }
        if (carriers > 1) {
            memset(e, 0, 4);
        }
    }
}

/* The live table the custom titles are judged against (custom_title_shown.h),
   at this game's own offsets -- the same fields the Story companion keeps a
   title's looks by (story_title_looks at its adapters' off_age, off_head,
   off_body, off_sex and off_skills, story_c1.inc .. story_c5.inc; every one
   equal to this layout's). */
static vv_title_table g_title_table;

static void bind_title_table(const struct game_layout *g, const unsigned char *villagers) {
    g_title_table.first = villagers + g->record_base;
    g_title_table.stride = g->stride;
    g_title_table.slots = g->slots;
    g_title_table.active = g->active;
    g_title_table.name = g->name;
    g_title_table.name_capacity = g->name_capacity;
    g_title_table.likes = g->likes;
    g_title_table.dislikes = g->dislikes;
    g_title_table.preference_slots = g->preference_slots;
    g_title_table.age = g->age;
    g_title_table.head = g->head;
    g_title_table.body = g->body;
    g_title_table.sex = g->sex;
    g_title_table.skills = g->skills;
    g_title_table.skill_count = g->skill_count;
    g_title_table.skills_float = g->skills_are_float;
}

/* The custom title of the villager in record `index`, or NULL: the one entry
   bound to that record, when custom_title_shown.h's rule shows it there -- its
   fingerprint is the record's, and either its looks are not known yet and no
   other present villager carries the fingerprint, or its looks are known and
   this villager is the only present one who could be it (twins with one name,
   likes and dislikes each keep their own title; identical twins neither).  A
   pending title (index VV_TITLE_PENDING) matches no record: shown on nobody,
   as the villager panel shows it. */
static const char *custom_title_of(int index) {
    int i;
    for (i = 0; i < g_custom_title_count; ++i) {
        if (g_custom_titles[i].index == (unsigned int)index) {
            return vv_title_shown_on(&g_custom_titles[i], &g_title_table, (unsigned int)index)
                ? g_custom_titles[i].title : NULL;
        }
    }
    return NULL;
}

/* What the patcher keeps for a villager OUTSIDE the save, in both rosters (the owner, 2026-11-17: "the logs need
   to keep track of sex and gender presentation changes, males carrying babies, and everything"), each line only
   when it says something -- as the Mask and Custom title lines are:

     "  Sex at birth: Female"                 a villager whose sex was changed ("VVFP Gender Presentation.dll"
                                              VvfpBornFemale: the birth sex it keeps, else the Sex Changes log's)
     "  Gender presentation: Other sex's look" drawn with the other sex's look (VvfpGenderPresentationGet)
     "  Head look: Young" / "Old"             the head look Change Appearance or an event chose ("VVFP Head
                                              Look.dll" VvfpHeadLookGet; Auto prints nothing)
     "  Story traits: mute"                   an island event's story trait ("VVFP Story Upgrades.dll"
                                              VvfpStoryTraitsOf, bit 0 mute)
     "  Skin tone: Copper"                    the villager's skin tone, "Default/Base Game" included ("VVFP Skin
                                              Tones.dll" VvfpSkinToneLogged / VvfpSkinToneName; nothing with the
                                              row off -- the owner, 2026-12-03: "record skin tone in all logs")

   Each companion is asked only when it is already in the game (GetModuleHandleA never loads one).  0 when a line
   could not be written. */
typedef int (__stdcall *kept_value_fn)(int game, const void *record);
typedef void (__stdcall *kept_name_fn)(int value, char *out);

static kept_value_fn kept_value_export(const char *dll, const char *name) {
    HMODULE module = GetModuleHandleA(dll);
    return module != NULL ? (kept_value_fn)(void *)GetProcAddress(module, name) : NULL;
}

static int write_kept_values(FILE *file, const struct game_layout *g, const unsigned char *record, int game_id) {
    kept_value_fn born = kept_value_export("VVFP Gender Presentation.dll", "VvfpBornFemale");
    kept_value_fn presentation = kept_value_export("VVFP Gender Presentation.dll", "VvfpGenderPresentationGet");
    kept_value_fn head_look = kept_value_export("VVFP Head Look.dll", "VvfpHeadLookGet");
    kept_value_fn traits = kept_value_export("VVFP Story Upgrades.dll", "VvfpStoryTraitsOf");
    kept_value_fn skin = kept_value_export("VVFP Skin Tones.dll", "VvfpSkinToneLogged");
    HMODULE skin_dll = GetModuleHandleA("VVFP Skin Tones.dll");
    kept_name_fn name_of = skin_dll != NULL ? (kept_name_fn)(void *)GetProcAddress(skin_dll, "VvfpSkinToneName") : NULL;
    int sex = *(const int *)(record + g->sex);
    if (born != NULL && (sex == g->sex_male || sex == g->sex_female)) {
        int female = born(game_id, record) == 1;
        if (female != (sex == g->sex_female)
            && fprintf(file, "  Sex at birth: %s\n", female ? "Female" : "Male") < 0) {
            return 0;
        }
    }
    if (presentation != NULL && presentation(game_id, record) == 1
        && fprintf(file, "  Gender presentation: Other sex's look\n") < 0) {
        return 0;
    }
    if (head_look != NULL) {
        int look = head_look(game_id, record);
        if ((look == 1 || look == 2) && fprintf(file, "  Head look: %s\n", look == 1 ? "Young" : "Old") < 0) {
            return 0;
        }
    }
    if (traits != NULL && (traits(game_id, record) & 1) != 0
        && fprintf(file, "  Story traits: mute\n") < 0) {
        return 0;
    }
    if (skin != NULL && name_of != NULL) {
        int tone = skin(game_id, record);
        char words[48];
        words[0] = '\0';
        if (tone >= 1 && tone <= 15) {
            name_of(tone, words);
            words[sizeof words - 1] = '\0';
        }
        if (words[0] != '\0' && fprintf(file, "  Skin tone: %s\n", words) < 0) {
            return 0;
        }
    }
    return 1;
}

/* `with_pregnancy` is 0 for the Village History log and 1 for the
   Village Population roster.

   The owner's rule: the history lists the parents of children and
   nothing to do with pregnancies. History is descent -- settled at the
   birth and never changing afterwards -- while a pregnancy is a fact
   about the moment the log happened to be written, which is what the
   population snapshot is for. Printing it in both made the two files
   near-duplicates and collided two different men under the word
   "Father": the one fathering the child she carries, and her own.

   One writer with a flag rather than two functions, so the rosters
   cannot drift apart in any OTHER respect. */
static int write_villager(
    FILE *file,
    const struct game_layout *g,
    const unsigned char *record,
    int number,
    int game_id,
    int index,
    int with_pregnancy
) {
    char name[MAX_NAME_BYTES];
    unsigned int skill;

    copy_name_field(record + g->name, g->name_capacity, name, sizeof(name));

    if (fprintf(file, "Villager %d\n", number) < 0) return 0;
    if (fprintf(file, "  Name: %s\n", name) < 0) return 0;
    {
        const char *custom = custom_title_of(index);
        if (custom != NULL && fprintf(file, "  Custom title: %s\n", custom) < 0) return 0;
    }
    {
        const char *special = special_title_of(game_id, g, record);
        if (special != NULL && fprintf(file, "  Special villager: %s\n", special) < 0) return 0;
    }
    {
        const char *mask = vv_mask_name(game_id, record);
        if (mask != NULL && fprintf(file, "  Mask: %s\n", mask) < 0) return 0;
    }
    if (fprintf(file, "  Age: %d\n", *(const int *)(record + g->age)) < 0) {
        return 0;
    }
    {
        int sex = *(const int *)(record + g->sex);
        if (fprintf(file, "  Sex: %s\n", sex == g->sex_male ? "Male"
                                         : sex == g->sex_female ? "Female" : "(unknown)") < 0) {
            return 0;
        }
    }
    /* New Believers' Heathens are in the same records as the believers: the
       faction byte +0x1CEC, worded as the Unaccounted record words it
       (cod_roster.inc), so a blue, red or orange Heathen never reads as a
       believer (and Repair's Village Elders backfill can leave them out).
       "Isolan" for "Heathen" with Guardians of Isola (native/shared/heathen_word.h). */
    if (game_id == GAME_VV5
        && fprintf(file, "  Faction: %s\n", record[VV5_FACTION] != 0 ? vv5_heathen_word() : "Believer") < 0) {
        return 0;
    }
    if (!write_kept_values(file, g, record, game_id)) {
        return 0;
    }
    if (fprintf(file, "  Head: %d\n", *(const int *)(record + g->head)) < 0) {
        return 0;
    }
    if (fprintf(file, "  Body: %d\n", *(const int *)(record + g->body)) < 0) {
        return 0;
    }

    /* Pregnancy, where the field is established for this game.

       Printed only while she is carrying: an absent line means not pregnant,
       which is what the Details screen shows too.  The age at conception is
       the pregnancy test rather than a value worth printing -- it is her own
       age at the moment she conceived, so it says nothing the reader cannot
       already see and would differ in every snapshot.  The litter follows
       only when the game set it, because 0 means a single baby and would
       read as "none". */
    if (with_pregnancy
            && g->age_at_conception != 0u
            && *(const int *)(record + g->age_at_conception) != 0) {
        if (fprintf(file, "  Nursing: yes\n") < 0) return 0;
    }
    if (with_pregnancy && g->litter != 0u) {
        int litter = *(const int *)(record + g->litter);
        if (litter > 1 && fprintf(file, "  Babies nursing: %d\n", litter) < 0) {
            return 0;
        }
    }

    /* Likes and dislikes, where the offsets are established.

       Printed only when a preference is actually present. A villager with no
       like recorded gets no Likes line at all, rather than a line saying
       "none" -- the game's own panel leaves it blank, and an empty line in a
       roster reads as a value rather than an absence.  Every filled slot is
       listed, as the panel lists them (logs older than v1.35.68 printed only
       the first; every reader takes both). */
    if (g->likes != 0u) {
        const char *list = g->preference_list;
        char preference[1024];
        if (preference_list_text(record, g->likes, g->preference_slots, list,
                                 preference, sizeof(preference))) {
            if (fprintf(file, "  Likes: %s\n", preference) < 0) return 0;
        }
        if (preference_list_text(record, g->dislikes, g->preference_slots, list,
                                 preference, sizeof(preference))) {
            if (fprintf(file, "  Dislikes: %s\n", preference) < 0) return 0;
        }
    }

    /* The father of the child this villager is CARRYING -- the owner's own
       definition of this line, and not her own father.

       The games copy his name, head and body onto her at conception, but
       they never clear them at the birth, so the name alone cannot say
       whether she is carrying NOW. Testing it alone printed this block for
       every woman who had ever been pregnant, for the rest of her life.

       Measured in the owner's own logs, where the number of father blocks
       should equal the number of pregnancies: VV2 1 pregnant / 2 blocks,
       VV3 16 / 38, VV4 9 / 31, VV5 5 / 18.  Live in VV2, Nina is carrying
       and Zea is not, yet both records hold 'Papago' in this field.

       It read as a contradiction rather than as noise: VV3's Waikiki
       printed "Father: Rano" from a finished pregnancy immediately above
       "Parents: Father: Poro", her actual father -- two different men
       under the same word.

       So the PREGNANCY is the gate, the same test the Nursing line above
       uses and the one the field's own comment describes: it is zero when
       she is not carrying. Every game with father fields (VV2-VV5) has it;
       VV1 has no copy on the mother; its block follows below, from the
       parentage companion.

       An all-zero name means nothing was ever copied: a real name always has
       a first byte, and zero there cannot be a name. Head and body are NOT
       used for that test -- 0 is a valid head and a valid body, so a father
       genuinely at row 0 would be discarded by a zero check on them. */
    if (with_pregnancy
            && g->father_name != 0u && record[g->father_name] != '\0'
            && g->age_at_conception != 0u
            && *(const int *)(record + g->age_at_conception) != 0) {
        char father[MAX_NAME_BYTES];
        copy_name_field(record + g->father_name, g->father_name_capacity,
                        father, sizeof(father));
        if (fprintf(file, "  Father: %s\n", father) < 0) return 0;
        if (fprintf(file, "    Head: %d\n",
                    *(const int *)(record + g->father_head)) < 0) {
            return 0;
        }
        if (fprintf(file, "    Body: %d\n",
                    *(const int *)(record + g->father_body)) < 0) {
            return 0;
        }
    }
    /* A New Home: the same block, from the parentage companion's record of
       the conception (write_vv1_expected_father), under the same gate. */
    if (with_pregnancy && game_id == GAME_VV1
            && g->age_at_conception != 0u
            && *(const int *)(record + g->age_at_conception) != 0
            && !write_vv1_expected_father(file, index)) {
        return 0;
    }

    /* This villager's OWN parents, which VV2 to VV5 keep on the record for
       life -- adults included, not only children. Printed in the same shape
       as VV1's sidecar block below, so a reader cannot tell which mechanism
       supplied it.

       Only the appearance values are stored; the games keep no parent NAMES,
       so the names are what the reader matches against the rest of the
       roster. That is the owner's own framing of how these logs are used.

       Nothing is printed when all four are zero: a founder or an immigrant
       has no recorded parents, and a block of zeroes would read as a real
       villager whose head and body are both 0. */
    if (g->parent_father_name != 0u) {
        char pf[MAX_NAME_BYTES];
        char pm[MAX_NAME_BYTES];
        copy_name_field(record + g->parent_father_name, g->parent_name_capacity,
                        pf, sizeof(pf));
        copy_name_field(record + g->parent_mother_name, g->parent_name_capacity,
                        pm, sizeof(pm));
        /* A founder or an immigrant has no recorded parents, and its fields
           are empty rather than absent. Testing the NAMES is what decides
           it: 0 is a valid head and a valid body, so a parent genuinely at
           row 0 would be discarded by a zero check on the appearance. */
        if (pf[0] != '\0' || pm[0] != '\0') {
            if (fprintf(file, "  Parents:\n") < 0) return 0;
            if (pf[0] != '\0') {
                if (fprintf(file, "    Father: %s\n      Head: %d\n      Body: %d\n",
                            pf,
                            *(const int *)(record + g->parent_father_head),
                            *(const int *)(record + g->parent_father_body)) < 0) {
                    return 0;
                }
            }
            if (pm[0] != '\0') {
                if (fprintf(file, "    Mother: %s\n      Head: %d\n      Body: %d\n",
                            pm,
                            *(const int *)(record + g->parent_mother_head),
                            *(const int *)(record + g->parent_mother_body)) < 0) {
                    return 0;
                }
            }
        }
    }
    if (game_id == GAME_VV1 && !write_vv1_own_parents(file, index)) {
        return 0;
    }

    /* Omitted entirely when the game's skill table is not established,
       rather than printing an empty heading that reads as "this villager
       has no skills" -- a different and false claim. VV1 and VV2 are in
       that position: their arrays are now reachable but their skill
       offsets are not measured. */
    if (g->skill_count == 0u) {
        return fprintf(file, "\n") >= 0;
    }
    if (fprintf(file, "  Skills:\n") < 0) return 0;
    for (skill = 0; skill < g->skill_count; ++skill) {
        const unsigned char *field = record + g->skills + skill * 4u;
        /* Rendered as an integer either way. The float games store a 0..100
           scale and the int game stores the same range, so truncating keeps
           one column shape across all three rather than printing 88 in one
           game and 88.000000 in another. */
        int value = g->skills_are_float
            ? (int)*(const float *)field
            : *(const int *)field;
        if (fprintf(file, "    %-10s %d\n",
                    skill_names_for(game_id)[skill], value) < 0) {
            return 0;
        }
    }

    return fprintf(file, "\n") >= 0;
}

/* "<save folder>\Village History.txt" -- the permanent log.

   One path, not two: the history is APPENDED, so there is no temporary to
   publish and nothing to rename over. A partial append at the end of the file
   is visibly partial, where a truncated roster would look complete. */
enum { HISTORY_BYTES_PER_FILE = 4 * 1024 * 1024 };

/* The size of a file, or 0 when it does not exist or cannot be measured.

   A file that cannot be measured reads as 0, which keeps the CURRENT file in
   use rather than rolling to a new one. That is the safe direction: a failed
   measurement must not scatter one village's history across a new file on
   every save. */
static long long history_file_size(const wchar_t *path) {
    WIN32_FILE_ATTRIBUTE_DATA info;
    if (!GetFileAttributesExW(path, GetFileExInfoStandard, &info)) {
        return 0;
    }
    return ((long long)info.nFileSizeHigh << 32) | info.nFileSizeLow;
}

/* "<save folder>\Virtual Villagers Fun Patcher Logs\Tribe History\Village History <n>.txt".

   One path, not two: the history is APPENDED, so there is no temporary to
   publish and nothing to rename over. A partial append at the end of the file
   is visibly partial, where a truncated roster would look complete.

   IT ROLLS. The history appends a full roster on EVERY save, so it grows
   without bound: measured on a real 85-villager village, one snapshot is about
   27 KB, which reaches a gigabyte in a few tens of thousands of saves. The
   parentage log and the roster already roll by record count; a snapshot is
   many lines rather than one record, so this rolls on SIZE instead.

   The roll is checked before each append and never rewrites an existing file:
   a file at or over the threshold is left closed and the next number is used.
   Numbering starts at 1 and walks upward, so a player reads them in order and
   older files stay exactly as they were written. */
static int build_history_path(int slot, wchar_t *destination) {
    static wchar_t module_path[MAX_LONG_PATH];
    static wchar_t folder[MAX_LONG_PATH];
    wchar_t sub[MAX_PATH];
    int number;
    /* ONE FOLDER PER SAVE SLOT (native/shared/log_slot.h): this save's snapshot goes into
       "...Logs\Save <slot>\Tribe History" (the slot the village header names; none named, the
       shared folder as before).  The shared Tribe History older builds wrote stays as it is. */
    /* The reserve is the exact longest name put in the folder, measured (never a guessed slack):
       the walk below stops before 100000.  The history is appended in place: no ".tmp". */
    if (!vv_log_rel_w(sub, MAX_PATH, slot, L"Tribe History")
        || !vv_save_subfolder_w(folder, sub, (int)(sizeof(L"\\Village History 99999.txt") / sizeof(wchar_t)) - 1)) {
        return 0;
    }
    /* `module_path` is the shared folder, for the migration below only -- made only when an older
       build's file is there to move into it. */
    {
        static wchar_t root[MAX_LONG_PATH];
        /* No reserve: every path built from `root` is length-checked, and the shared folder is never
           longer than `folder`, which already left room for the longest name. */
        if (!vv_save_folder_w(root, 0)
            || _snwprintf_s(module_path, MAX_LONG_PATH, _TRUNCATE,
                            L"%ls\\" VV_LOGS_DIR L"\\Tribe History", root) < 0) {
            return 0;
        }
    }
    /* MIGRATE THE UNNUMBERED HISTORY AND THE RETIRED FOLDER.

       Two renames happened here: the folder was spelled out, and the file
       gained a number when it started rolling. A player upgrading has
       "VVFP Logs\Tribe History\Village History.txt" -- an append-only
       timeline with their whole village in it. Starting a fresh
       "Village History 1.txt" beside it would silently split that timeline,
       and every later save would ignore the earlier part.

       It becomes file 1 of the numbered sequence, which is what it is: the
       oldest snapshots. Only when no file 1 exists, so a village that has
       already rolled is never overwritten. Both the current folder and the
       retired one are tried, because the file could be in either depending
       on which build the player came from.

       A failed move leaves both files alone and is retried next launch. */
    {
        static int history_migrated;
        if (!history_migrated) {
            static wchar_t root[MAX_LONG_PATH];
            static wchar_t legacy[MAX_LONG_PATH];
            static wchar_t first[MAX_LONG_PATH];
            int stranded = 0;       /* a legacy file exists and would not move */
            history_migrated = 1;
            if (_snwprintf_s(first, MAX_LONG_PATH, _TRUNCATE,
                             L"%ls\\Village History 1.txt", module_path) >= 0
                && GetFileAttributesW(first) == INVALID_FILE_ATTRIBUTES) {
                /* AN ABSENT SOURCE AND A FAILED MOVE ARE NOT THE SAME THING.

                   This used to discard the MoveFileW result. A transient
                   failure -- the file open without delete sharing, a
                   scanner, a lock -- then fell through to the walk below,
                   which handed back "Village History 1.txt" as vacant. The
                   current save created it, and on the NEXT launch the
                   `first`-exists guard skipped migration entirely: the
                   player's whole append-only timeline was stranded for good,
                   while the comment above promised a retry that could never
                   happen. Found in review.

                   So when a legacy file is really there and will not move,
                   refuse to build a path at all and clear the latch so the
                   next launch tries again. The caller already treats a failed
                   path build as non-fatal and simply does not append this
                   save's snapshot; losing one snapshot is a far smaller harm
                   than splitting a timeline that cannot be rebuilt. */
                int have_legacy = 0;
                if (_snwprintf_s(legacy, MAX_LONG_PATH, _TRUNCATE,
                                 L"%ls\\Village History.txt", module_path) >= 0
                    && GetFileAttributesW(legacy) != INVALID_FILE_ATTRIBUTES) {
                    have_legacy = 1;
                    if (!MoveFileW(legacy, first)) {
                        stranded = 1;
                    }
                }
                if (!have_legacy
                    && vv_save_folder_w(root, 0)       /* the name below is length-checked */
                    && _snwprintf_s(legacy, MAX_LONG_PATH, _TRUNCATE,
                                    L"%ls\\VVFP Logs\\Tribe History\\Village History.txt",
                                    root) >= 0
                    && GetFileAttributesW(legacy) != INVALID_FILE_ATTRIBUTES) {
                    static wchar_t made[MAX_LONG_PATH];
                    /* Exactly the room `first` needs in it, measured. */
                    if (!vv_save_subfolder_w(made, VV_LOGS_DIR L"\\Tribe History",
                                             (int)(sizeof(L"\\Village History 1.txt") / sizeof(wchar_t)) - 1)
                        || !MoveFileW(legacy, first)) {
                        stranded = 1;
                    }
                }
            }
            if (stranded) {
                history_migrated = 0;   /* retry on the next launch */
                return 0;
            }
        }
    }
    for (number = 1; number < 100000; ++number) {
        if (_snwprintf_s(
                destination, MAX_LONG_PATH, _TRUNCATE,
                L"%ls\\Village History %d.txt", folder, number) < 0) {
            return 0;
        }
        if (history_file_size(destination) < HISTORY_BYTES_PER_FILE) {
            return 1;
        }
    }
    return 0;
}

/* The Tree of Life and New Believers: whether their "Select 5 villagers" screen is still open --
   the save manager's scene ([0x4CB51C]+0x171A8 / [0x4DACE0]+0x17E1C) is 3 from the new village's
   founder screen until the fifth Select starts the game (VV4 0x43BD2F / VV5 0x43E72F set 0).  The
   game's 600 s autosave runs on every screen, and the records then hold the founders chosen so far
   AND the candidate on show, whom a Reject replaces (vvfp_cause_of_death cod_creation_save.inc;
   the live round 7, 2026-11-21: a History snapshot listing a rejected candidate as a villager).
   Such a save is not the village yet, so it adds no History snapshot (append-only: it could never
   be taken back); the Population, rewritten at every save, is written as always.  Read from the
   module the export walks (`module`: the game's own image live, a harness's stand-in image). */
static int founder_screen_open(int game_id, const unsigned char *module) {
    static const unsigned int MANAGER_RVA[6] = { 0, 0, 0, 0, 0xCB51Cu, 0xDACE0u };
    static const unsigned int SCENE[6] = { 0, 0, 0, 0, 0x171A8u, 0x17E1Cu };
    const unsigned char *manager;
    if (game_id != GAME_VV4 && game_id != GAME_VV5) {
        return 0;
    }
    manager = *(const unsigned char *const volatile *)(module + MANAGER_RVA[game_id]);
    return manager != NULL && *(const volatile unsigned int *)(manager + SCENE[game_id]) == 3u;
}

/* Append this save's roster to the history.

   Failure is deliberately not fatal to the export: the roster is the feature
   the player relies on, and a history that could not be written must not stop
   it being published. Returns 1 on success, 0 on any write failure, and the
   caller ignores it for that reason. */
static int append_history(
    const struct game_layout *g,
    const unsigned char *villagers,
    int game_id,
    const char *village
) {
    static wchar_t path[MAX_LONG_PATH];
    FILE *file;
    unsigned int index;
    int written = 0;
    SYSTEMTIME now;
    if (!build_history_path(vv_log_header_slot(village), path)) {
        return 0;
    }
    vv_log_words_appending(game_id, path);
    file = _wfopen(path, L"a");
    if (file == NULL) {
        return 0;
    }
    GetLocalTime(&now);
    if (fprintf(file,
                "=== %s -- %04d-%02d-%02d %02d:%02d:%02d ===\n%s\n",
                g->title,
                now.wYear, now.wMonth, now.wDay,
                now.wHour, now.wMinute, now.wSecond,
                village) < 0) {
        fclose(file);
        return 0;
    }
    for (index = 0; index < g->slots; ++index) {
        const unsigned char *record =
            villagers + g->record_base + index * g->stride;
        if (!living_villager(g, record)) {
            continue;
        }
        /* 0: no pregnancy lines in the history -- parents only. */
        if (!write_villager(file, g, record, written + 1, game_id, (int)index, 0)) {
            fclose(file);
            return 0;
        }
        ++written;
    }
    if (fprintf(file, "\n") < 0) {
        fclose(file);
        return 0;
    }
    return fclose(file) == 0;
}

/* Write every living villager, rolling to a new file every 256.

   Returns the number of villagers written, or 0 on failure. Zero is also the
   honest answer for an empty village, which cannot be distinguished from a
   failure by the return value alone -- the caller treats both the same way,
   because neither is actionable from inside the game. */
__declspec(dllexport) int __stdcall WriteVillagePopulation(
    int game_id,
    const void *module_pointer,
    /* "Village: <name> (Save <n>)\n", already assembled by the caller, or
       an empty string when the village could not be identified. The
       statistics companion builds it because it is the one hooked onto the
       save call, where the name and the slot are both in registers. */
    const char *village
) {
    const struct game_layout *g;
    struct game_layout located;
    const unsigned char *module = (const unsigned char *)module_pointer;
    const unsigned char *villagers;
    unsigned int index;
    int written = 0;
    int file_index = 1;
    int in_file = 0;
    FILE *file = NULL;
    static wchar_t temporary[MAX_LONG_PATH];
    static wchar_t destination[MAX_LONG_PATH];

    if (game_id < GAME_VV1 || game_id > GAME_VV5) {
        return 0;
    }
    if (village == NULL) {
        village = "";
    }
    if (module == NULL) {
        module = (const unsigned char *)GetModuleHandleW(NULL);
    }
    if (module == NULL) {
        return 0;
    }
    located = GAME_LAYOUTS[game_id];
    if (game_id == GAME_VV3) {
        vv3_villager_table(module, &located.villagers_rva, &located.slots);
    } else if (game_id == GAME_VV4) {
        vv4_villager_table(module, &located.villagers_rva, &located.slots);
    } else if (game_id == GAME_VV5) {
        vv5_villager_table(module, &located.villagers_rva, &located.slots);
    }
    g = &located;
    if (!layout_is_sane(g)) {
        return 0;
    }
    load_custom_titles(game_id, g, village);
    villagers = module + g->villagers_rva;
    if (g->villagers_rva_is_pointer) {
        /* Lazily allocated: null until the game first builds the village, so
           an export before that point must decline rather than walk zero. */
        villagers = *(const unsigned char *const *)villagers;
        if (villagers == NULL) {
            return 0;
        }
    }
    bind_title_table(g, villagers);
    drop_ambiguous_former(g, villagers);

    /* The first file is opened unconditionally, not lazily on the first live
       villager.

       An empty village is a real state -- every villager can die -- and it
       must produce an empty roster rather than leaving the previous one in
       place. Opening lazily meant a village that had just gone extinct kept
       displaying the villagers it had before, which is worse than saying
       nothing: the file looks current and is not. */
    if (!build_log_paths(vv_log_header_slot(village), file_index, temporary, destination)) {
        return 0;
    }
    file = _wfopen(temporary, L"w");
    if (file == NULL) {
        return 0;
    }
    if (fprintf(file, "%s Village Population\n%s\n", g->title, village) < 0) {
        fclose(file);
        DeleteFileW(temporary);
        return 0;
    }

    for (index = 0; index < g->slots; ++index) {
        const unsigned char *record =
            villagers + g->record_base + index * g->stride;
        if (!living_villager(g, record)) {
            continue;
        }
        if (file == NULL) {
            if (!build_log_paths(vv_log_header_slot(village), file_index, temporary, destination)) {
                return 0;
            }
            file = _wfopen(temporary, L"w");
            if (file == NULL) {
                return 0;
            }
            if (fprintf(file, "%s Village Population\n%s\n", g->title, village) < 0) {
                fclose(file);
                DeleteFileW(temporary);
                return 0;
            }
        }
        if (!write_villager(file, g, record, written + 1, game_id, (int)index, 1)) {
            fclose(file);
            DeleteFileW(temporary);
            return 0;
        }
        ++written;
        ++in_file;
        if (in_file >= VILLAGERS_PER_FILE) {
            if (!publish_file(file, temporary, destination)) {
                return 0;
            }
            vv_log_words_rewritten(game_id, destination);
            file = NULL;
            in_file = 0;
            ++file_index;
        }
    }

    if (file != NULL) {
        if (!publish_file(file, temporary, destination)) {
            return 0;
        }
        vv_log_words_rewritten(game_id, destination);
    }

    /* The permanent history, appended AFTER the roster is safely
       published so a history failure can never cost the player their
       roster. Its return is ignored for the same reason. */
    if (!founder_screen_open(game_id, module)) {
        (void)append_history(g, villagers, game_id, village);
    }

    /* And the parentage log, created empty-but-headed if this village has
       none yet. Also after the roster, and also ignoring its result: the
       owner wants the logs to exist as soon as a village does, but not at
       the cost of the file they actually rely on. */
    ensure_parentage_log_for_village(game_id, village, villagers);

    /* Remove any roster files a LARGER village left behind.

       A village that shrinks below a file boundary would otherwise keep the
       old higher-numbered files, and those describe villagers who are no
       longer there. Deleting them is the same reasoning as truncating the
       first file for an empty village: a stale roster that looks current is
       worse than an absent one.

       Bounded by the slot count rather than looping until a delete fails, so
       a permission error on one file cannot spin forever. */
    {
        int stale = file_index + 1;
        int limit = (int)(g->slots / VILLAGERS_PER_FILE) + 2;
        while (stale <= limit) {
            static wchar_t old_temporary[MAX_LONG_PATH];
            static wchar_t old_destination[MAX_LONG_PATH];
            if (!build_log_paths(vv_log_header_slot(village), stale, old_temporary, old_destination)) {
                break;
            }
            DeleteFileW(old_destination);
            ++stale;
        }
    }
    return written;
}
