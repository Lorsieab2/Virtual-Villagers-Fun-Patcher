/* VVFP VV1 Parentage -- true parentage for A New Home, kept in a sidecar,
   shown in the Details screen.

   The later games remember, in each villager's own record, the head and body
   values of both parents for life: The Secret City keeps the father's at
   +0xE2C/+0xE30 and the mother's at +0xE34/+0xE38 (read live from the
   owner's village: Morea, daughter of Parai and Poh, carries exactly those
   two pairs).  A New Home keeps nothing of the kind -- its records have no
   parent fields at all, and only +0x33C..+0x3D4 of a record survives a save.

   The owner asked for the same information in A New Home, and asked that it
   live in an external file rather than in spare-looking bytes of a record
   ("instead of corrupting the name buffer again").  So this companion keeps
   one entry per villager record index in

       <My Documents>\LDW\<exe basename>\vv1_parents_<slot>.dat

   bound to the village by its LIVING ROSTER, the way the later games'
   companions identify a village: the file carries, per record index, the
   name, gender and family scalar (+0x36C) of whoever held that slot when it
   was written, and it is the village's when at least one living villager is
   in that roster -- at any index, because the game compacts its villager
   array when it loads a save.  Births and deaths change a roster, so overlap
   is the test, never an exact match; head and body are left out of the
   fingerprint because the Origins upgrades change them for a whole village
   at once.  A file left by a previous village in a reused slot (Start Over
   keeps the slot) shares nobody with the new founders and is ignored rather
   than handing the new village someone else's parents.

   THE ENTRIES FOLLOW THE VILLAGERS, NOT THE INDEX.  The load packs the
   living villagers into records 0, 1, 2, ... so after a death everyone
   behind it comes back one record lower.  Whenever the villagers on screen
   are not the ones the roster names for their records, vv1_follow_roster
   moves every entry -- parents and pregnancy stash -- to the record its
   villager holds now, matched by the full identity (never the name alone);
   a villager whose identity is shared by another is left unknown rather
   than guessed, and a new occupant starts unknown.  An earlier build kept
   the entries at their indices: the owner's Lisha, daughter of Ghali and
   Onawa, showed Kito and Chika after their deaths, and Silko, a grown
   arrival, showed Ghali and Onawa.  A sidecar that earlier build wrote
   before such a load is re-keyed on its first load here.

   NOT the "village tag" at state+0x184 the doubler sidecar binds with: that
   dword is record 0's last-update clock (file +0x188, the first dword of
   the per-record block the save keeps), which moves every minute of play
   and by the whole jump on a Time Warp.  Bound to it, this table was thrown
   away and rewritten empty within a minute of every session -- which is why
   the owner never saw a father: the stash stored at conception was gone by
   the birth.

   WHAT IS RECORDED, AND WHEN.

     Conception.  The parentage companion's trampolines already hand its
     VV1 conception handler both the mother's record and the father's -- his
     is captured at the six call sites of sub_43BBC0 because the game itself
     discards it.  That handler calls Vv1ParentageConceived, which stores the
     father's name, head and body against the MOTHER's index as a pregnancy
     stash, the same idea as the later games' copy of the father onto the
     mother.  The stash is in the file too, so a save-and-reload mid-pregnancy
     does not lose him.

     Birth, exactly.  The executable is spliced in the pregnancy tick
     (sub_42E900) right after each of its four child-creation calls --
     sub_43C350 for the first child of every birth (and the extra child of a
     golden-child mother), sub_43C840 for a twin and a triplet -- once the
     child exists and is named: the Origins companion's Vv1Born receives the
     child's record and the mother's and forwards them to Vv1ParentageBorn.
     That tick is where live play, load-time catch-up and a bought Time Warp
     all deliver, so every birth reaches the hook.  (An earlier hook sat
     inside sub_43C840 itself, which only twins go through and where the
     record it took for the mother is the sibling's: a Time Warp birth showed
     no parents, which is how it was found.)

     Birth, inferred (the fallback when the executable is not patched with
     the hook).  The delivery clears the mother's due field (+0x358,
     non-zero throughout a pregnancy) and her litter counter (+0x35C, 2 or 3
     for twins and triplets only) once all her children exist.  The Origins
     companion calls Vv1ParentageTick every frame, and the tick sees the
     delivery in the records themselves -- a mother whose due field went to
     zero this frame (or whose litter counter dropped), and the records with
     a new occupant this frame (unoccupied before, or a different name or
     +0x36C: a slot can be freed and refilled between two frames).  A child
     is NOT a copy of its mother: the game gives a first child random head
     and body and a twin its sibling's, so looks can never pair them.  What
     a child does carry is +0x36C, which sub_43C350 copies from the mother's
     +0x390 (stored against her at conception) unless that is -1.  So a lone
     delivering mother is the mother of every newborn that frame; among
     several, a newborn is hers whose +0x390 equals its +0x36C if exactly one
     does; otherwise the birth is left unknown rather than guessed.  Each
     matched child gets its entry: father from her stash, mother from her own
     record.  A newly occupied record with no delivering mother (founders,
     immigrants, a reused slot), or one that is not a newborn (a child
     becomes its own record at 2 years old; older arrivals are grown), gets
     "unknown" and is not logged: villagers not spawned by a conception have
     no parents (the owner's rule).

     The birth is written to the parentage log THE MOMENT it is seen, before
     the stash is spent and before the sidecar is rewritten -- the owner's
     rule: "the dll must immediately record its data to the parentage log
     before flushing its data".  The line goes through the parentage
     companion's own WriteParentageBirth so it lands in the same numbered,
     village-headed file as the conception records.

   AN ENTRY OUTLIVES ITS VILLAGER'S YOUTH.  Villagers can be made younger
   (the Origins "Make Villagers Young Adults" and time-warp rows), and the
   owner asked that the parents come back when a villager drops under 18
   again, so growing up never touches an entry.  Death leaves it in place,
   under the villager's identity, while the record stays empty; a NEW
   occupant of that record starts it over -- that is a different villager,
   and giving them the previous tenant's parents would be a lie.

   THE DETAILS SCREEN.  sub_437340 draws the portrait as two cells of the
   game's own atlases -- body, then head -- through the engine's scaled draw
   (0x409410 -> 0x408AF0), and the Origins companion's mask hook runs once per
   frame right after the head.  It hands this companion the same gameobj,
   record and renderer, and for a villager under 18 with a known parent two
   small, half-faded, full-body figures are drawn in the portrait frame's
   upper corners: the father on the left facing right, the mother on the
   right facing left, each built from her or his own head and body rows the
   way the portrait is.  0x408AF0 always passes an alpha of 1.0 to the blit
   (0x403D70); this companion repeats its four steps with 0.5.  Hovering a
   figure prints "Son of <name>" / "Daughter of <name>" through the engine's
   centred text draw (0x4094C0) in the lower message bar -- where the game's
   tips appear (the owner's placement) -- and the mouse is read through the very
   SDL_GetMouseState the game feeds its own events from.

   ENCODING.  Each appearance value is stored plus one, so 0 means "unknown":
   head 0 and body 0 are real appearances in these games and can never be a
   sentinel.  Per record index: father head+1, father body+1, mother head+1,
   mother body+1, the pregnancy stash (father head+1, body+1), two spare
   bytes, then the father's, the mother's and the stashed father's names
   (28 bytes each, NUL-terminated).  A 12-byte header -- magic 'VP02', a
   reserved zero, and the slot the file was written for -- is followed by
   the roster (256 occupants of 36 bytes: gender, departed, head+1, body+1,
   family scalar, name) and then the 256 entries of 92 bytes; when anybody is
   on the departed list (see g_departed), 'VPD1', its count and its 128-byte
   entries follow.  'VP01' files, bound to the clock, are
   not read: nothing in them ever survived a session.

   Everything fails closed.  No village on screen, no slot captured, a file
   from another village: the table is cleared and nothing is written.  A file
   that is THERE but cannot be opened or read (a sharing violation, a denied
   read, a OneDrive or scanner lock) is neither read nor replaced: the
   companion answers "nothing known" and tries it again a strike window
   later.  A file that reads but is not a sidecar (short, foreign magic,
   another slot's) is first moved aside to an unused
   "<name>.unreadable-<ticks>-<n>" and only then treated as absent; if it
   cannot be moved, nothing is written.  The game cannot rebuild parents, so
   a sidecar that is overwritten is lost for good.  File I/O happens only
   inside the exports, never in DllMain. */
#include <windows.h>
#include "../shared/exe_stem.h"   /* the save folder's name, cut as the engine cuts it */
#include "../shared/vvfp_translate.h"   /* "Son of" / "Daughter of" in the player's language */
#include <shlobj.h>
#include <string.h>
#include "../shared/data_subfolder.h" /* each kind of data file in its own folder */
#include "../shared/patcher_files.h"  /* the patcher's folder; full-path, wide loads */
#include "../shared/save_layout.h"    /* the save folder's names, and the move from older ones */
#include "../shared/log_slot.h"       /* one folder of logs per save slot */
#include "../shared/birth_heading.h"  /* "Birth <n>", or an older log's "Birth" */
#include "../shared/game_save_slot.h" /* the slot the game itself saves to */
#include "../shared/vv1_grey_hair.h"  /* the sheet Grey Hair at 55 draws a head from */
#include "../shared/per_save.h"       /* the save's own folder (vv1_sex_log) */
#include "../shared/save_data_path.h" /* paths measured, never guessed (vv1_sex_log) */
#include "../shared/sex_change.h"     /* a sex change keeps a villager's parents (VvfpVillagerSexChanged) */
#include "../vvfp_skin_tones/skin_tone_rules.h"   /* VVFP_SKIN_TONES_DLL: the figures in each villager's tone */

#define VV1_VILLAGE_STATE_PTR  (*(unsigned char **)0x0048AEDCu)   /* what 0x41D500 returns */
#define VV1_VILLAGERS_PTR      (*(unsigned char **)0x0048B614u)   /* lazily built villager array */
#define VV1_RECORDS_OFFSET     0x0u         /* record 0 is the allocation itself: the population exporter measures record_base 0 for A New Home, and the Details hook indexes records from the same base */
#define VV1_RECORD_STRIDE      0x3D8u
#define VV1_RECORD_COUNT       256
#define VV1_SAVE_SLOT_PTR      (*(unsigned int *)0x004911F4u)     /* .vv1md MASK_SAVE_SLOT, 1..5 */
/* state+0x184 (file +0x188) is record 0's last-update clock, NOT a village identity: see the header. */

#define VV1_OCCUPIED_OFFSET    0x28u        /* u8 */
#define VV1_AGE_OFFSET         0x348u       /* i32, 20 units per villager year */
#define VV1_GENDER_OFFSET      0x350u       /* i32, 1 = male */
#define VV1_DUE_OFFSET         0x358u       /* i32: non-zero while pregnant (the Details screen's pregnancy test), cleared with +0x35C at delivery (0x42F0B2) */
#define VV1_LITTER_OFFSET      0x35Cu       /* i32: 2 or 3 for twins/triplets (0x43BC4E/0x43BC8C); a single baby leaves it 0 */
#define VV1_HEAD_OFFSET        0x360u
#define VV1_BODY_OFFSET        0x364u
#define VV1_VARIANT_OFFSET     0x36Cu       /* set at creation: a first child gets its mother's +0x390 (sub_43C350 argument 3; random when that is -1), a twin its sibling's */
#define VV1_LEGACY_OFFSET      0x390u       /* stored against the mother at conception (0x43BC10): what sub_43C350 copies into her child's +0x36C */
#define VV1_NAME_OFFSET        0x370u       /* sprintf destination at 0x43C696, bounded at 0x1C */
#define VV1_NAME_CAPACITY      0x1Cu

#define VV1_GENDER_MALE        1
#define VV1_UNITS_PER_YEAR     20
#define VV1_PARENTS_UNTIL_YEARS 18          /* shown while age < 18, again if de-aged */
#define VV1_NEWBORN_YEARS      3            /* a child becomes its own record at 2 (sub_43C350 is called with age 0x28 = 40 units); older than this when it appears, it was not just born */

/* The Details portrait, from sub_437340 and the atlas construction at
   0x43C08E..0x43C158: heads are "female_heads.png"/"male_heads.png", 7 columns
   (facing directions) x 20 rows of 40x65; bodies are "female_bodies%d%d.png"
   over a 2x2 sheet grid, 32 columns (4 directions x 8 frames) x 20 rows of the
   same cell.  The adult portrait draws body column 11 (direction 1, frame 3)
   and head column 2 (three-quarter view facing left) at scale 200. */
#define VV1_FEMALE_BODY_ATLAS  0x3DFE4u
#define VV1_MALE_BODY_ATLAS    0x3DFE8u
#define VV1_FEMALE_HEAD_ATLAS  0x3DFF4u
#define VV1_MALE_HEAD_ATLAS    0x3DFF8u
#define VV1_ATLAS_SHEET        0x4u         /* current sheet object; its first dword is the SDL_Surface */
#define VV1_ADDR_CELL_RECT     0x00409F90u  /* thiscall(atlas; col, row, rect*): selects the sheet, fills {x1,y1,x2,y2} */
#define VV1_ADDR_PLACE_SCALED  0x00407ED0u  /* thiscall(renderer; rect*, x*, y*, scale, flag*) -> al: clip, centre when scaled */
#define VV1_ADDR_BLIT          0x00403D70u  /* thiscall(renderer; surface, x, y, x1, y1, x2, y2, alpha, scale, flag) */
#define VV1_ADDR_TEXT_CENTRED  0x004094C0u  /* thiscall(wrapper; text, cx, y, colour, font) */
#define VV1_RESOURCES_PTR      (*(unsigned char **)0x0048B5F8u)   /* the game's resource singleton (0x433980): +0 the UI font the message bar uses, +4 the string table */
#define VV1_SCALE_TO_FLOAT_PTR ((const float *)0x00457454u)   /* 0.01f: scale 100 = 1.0 */
#define VV1_ADDR_SCALED_DRAW   0x00409410u  /* thiscall(wrapper; atlas, x, y, row, col, scale, flag): the portrait's own draw */
#define VV1_BLINK_OFFSET       0x3E030u     /* the portrait head's column (a random direction now and then) */
#define VV1_ANIM_OFFSET        0x20u        /* record: the child portrait's body frame is this + 11 */
#define VV1_ADULT_AGE          0x118        /* sub_437340: at 280 units (14 years) the portrait is adult-sized */

/* The picture, matched against The Secret City's Details screen (Salote,
   8, daughter of Machu): cell 40x65 figures at about 30% and 70% of the
   frame's width and a quarter of the way down, about 0.8 opaque, drawn BEHIND
   the child -- the child's body and head are drawn again over them -- and the
   hover text in the lower message bar. */
#define VV1_PARENT_SCALE       100
#define VV1_PARENT_ALPHA       0.8f         /* measured on The Secret City's parent figures (Salote, 8) */
#define VV1_CELL_W             40
#define VV1_CELL_H             65
#define VV1_FATHER_CX          102          /* both parents shifted +10 from The Secret City's 92/168 so the child sits centred between them (the owner's placement) */
#define VV1_MOTHER_CX          178          /* was 168; same +10 keeps their spacing, and the rollover uses these same centres so it moves with the figures */
#define VV1_PARENT_CY          208          /* ~a quarter down the frame's inner height (159..389) */
#define VV1_HEAD_LIFT          3            /* the adult portrait's 5px at scale 200, halved */
#define VV1_FATHER_BODY_COL    11           /* the same standing frame as the mother (owner: the frames must match) */
#define VV1_FATHER_HEAD_COL    1            /* three-quarter view facing right, toward the mother (owner) */
#define VV1_MOTHER_BODY_COL    11           /* direction 1, frame 3: facing left (the portrait's own) */
#define VV1_MOTHER_HEAD_COL    2            /* three-quarter view facing left (the portrait's own) */
#define VV1_TEXT_CX            590          /* under the middle of the skill bars (owner); the y is the message-bar label's own, built at (496, 575) in 0x423173..0x423191 */
#define VV1_TEXT_Y             575
#define VV1_TEXT_COLOUR        0xFFFFFFFFu

#define VV1_PARENTS_MAGIC      0x32305056u  /* 'V' 'P' '0' '2' */
/* The fallback father for a genuine but fatherless birth: a female villager
   an event forced to nurse, with no father at all.  VV2 and VV3 use exactly
   this placeholder -- the name "Unknown" and appearance value 0 (a real head
   and body value, stored +1 like every other).  Children SPAWNED by an
   island event or a Barrel of Babies are not delivered by a mother and get
   no parents at all, so this is only ever reached for a real delivery whose
   stash is empty.  (Corrected 2026-10-10: VV2 and VV3 never write "Unknown"
   -- VV2's own default is "?" 0/0 and VV4/VV5's is "Joey" 2/2, each written by
   the game itself; "Unknown" 0/0 is the patcher's placeholder for a birth
   whose game provides no father at all, which is A New Home's case.) */
#define VV1_FALLBACK_FATHER "Unknown"
#define VV1_NEW_VILLAGE_STRIKES 30          /* frames of a roster sharing nobody with the table before it is another village's */
#define VV1_APPEARANCE_MAX     253          /* fits in a byte once +1 is added */

typedef struct {
    unsigned char father_head, father_body;   /* +1; 0 = unknown */
    unsigned char mother_head, mother_body;   /* +1; 0 = unknown */
    unsigned char stash_head, stash_body;     /* father, +1, while pregnant */
    unsigned char spare[2];
    char father_name[VV1_NAME_CAPACITY];
    char mother_name[VV1_NAME_CAPACITY];
    char stash_name[VV1_NAME_CAPACITY];       /* father, while pregnant */
} vv1_parent_entry;                           /* 92 bytes */

typedef struct {
    unsigned char gender;                     /* 1 male, 2 female; 0 = the slot was empty */
    unsigned char departed;                   /* 1: the record was EMPTY then, and this is the
                                                 villager who had held it (vv1_follow_roster);
                                                 0 in every file an earlier build wrote */
    unsigned char head;                       /* head + 1, body + 1 (0: not recorded -- every */
    unsigned char body;                       /* file an earlier build wrote): the looks that tell
                                                 apart two villagers who share gender, family
                                                 scalar and name (vv1_follow_roster) */
    int scalar;                               /* +0x36C, set once at creation */
    char name[VV1_NAME_CAPACITY];
} vv1_occupant;                               /* 36 bytes */

typedef struct {
    int child;
    int mother;                               /* -1 when no mother could be told */
} vv1_birth;

static vv1_parent_entry g_entries[VV1_RECORD_COUNT];
static vv1_occupant g_roster[VV1_RECORD_COUNT];   /* who held each slot when the table was last written or loaded */

/* ROOM FOR EVERY VILLAGER WHO EVER LIVED (the owner, 2026-10-20: "make room
   for their parents").  A departed villager's entry waits in a record nobody
   holds (vv1_follow_roster), but a village at the 256 cap has no such record:
   every death there is followed by a birth into the freed record, and the
   entry had nowhere to go -- the owner's Kalahuna Tribe 1 lost the parents of
   45 villagers who passed away, Etini, Fatai and Ginger Awanata among them.
   Such an entry now goes to the DEPARTED LIST, which grows with the village
   and is kept after the 256 entries in the same file:

       'VPD1', a count, then that many 128-byte entries -- the departed
       villager as the roster named them (36 bytes, departed = 1) and their
       entry (92 bytes), exactly as they stood in the table.

   An entry is only ever added (once: an identical one is never added twice),
   never changed and never removed; a file with nobody on the list is written
   exactly as before, so every earlier build still reads it.  The list is for
   the records: the logs, the family tree and Restore A New Home Parents read
   it; no villager on screen ever takes an entry from it. */
#define VV1_DEPARTED_MAGIC     0x31445056u  /* 'V' 'P' 'D' '1' */
#define VV1_DEPARTED_MAX       1000000      /* a bound for a sound file, far beyond any village */
typedef struct {
    vv1_occupant who;
    vv1_parent_entry entry;
} vv1_departed;                               /* 128 bytes */
static vv1_departed *g_departed;
static int g_departed_count;
static int g_departed_room;
static int g_loaded_slot;                     /* 0 = nothing loaded */
static int g_strikes;                         /* consecutive frames the live roster shared nobody with g_roster */
static unsigned char g_prev_occupied[VV1_RECORD_COUNT];
static int g_prev_litter[VV1_RECORD_COUNT];
static int g_prev_due[VV1_RECORD_COUNT];
static int g_prev_variant[VV1_RECORD_COUNT];
static char g_prev_name[VV1_RECORD_COUNT][VV1_NAME_CAPACITY];
static int g_prev_gender[VV1_RECORD_COUNT];
static int g_prev_age[VV1_RECORD_COUNT];
static unsigned char g_spend[VV1_RECORD_COUNT];   /* a delivery ended this frame: spend the stash after logging */
static unsigned char g_idle[VV1_RECORD_COUNT];    /* settled frames a stashed mother has been seen NOT pregnant */
static int g_save_owed;                       /* a spent stash is not on disk yet: the slot it is owed to, 0 = none */
static int g_save_wait;                       /* ticks before that save is tried again */
static int g_have_prev;
static vv1_birth g_births[VV1_RECORD_COUNT];  /* births seen by the last tick */
static int g_birth_count;
static int g_blocked_slot;                    /* the slot whose sidecar is there but could not be read */
static int g_blocked_wait;                    /* sync calls before that sidecar is tried again */
static int g_may_replace;                     /* the file at the path is one this table may replace */
static int g_other_aside;                     /* the file at the path is ANOTHER village's: kept aside, never
                                                 replaced, before this table's first write (vv1_parents_save) */
static int g_load_followed;                   /* the last load moved entries: the file is behind the table */
static int g_load_followed_sex;               /* ...or took a villager's new sex from the slot's log */
/* What happened to each record THIS SESSION, for the first-load cross-check
   (vv1_crosscheck.inc).  The parentage log holds a session's records in
   memory until the village is saved, so a villager born this session -- the
   load-time catch-up delivers most births -- has no Birth record in the log
   FILE yet, and a stash set by a conception this session has no Conception
   record there either: the check must leave both alone.  The flags follow
   their villagers exactly as the entries do. */
static unsigned char g_session_born[VV1_RECORD_COUNT];   /* arrived this session (born, or a new occupant) */
static unsigned char g_session_stash[VV1_RECORD_COUNT];  /* the stash was set by a conception this session */

/* What an attempt to load the sidecar found. */
#define VV1_LOAD_NONE      0      /* no file (or an invalid one, now set aside): nothing to lose */
#define VV1_LOAD_MATCHED   1      /* this village's file: loaded */
#define VV1_LOAD_OTHER     2      /* a sound file whose roster shares nobody with the village */
#define VV1_LOAD_BLOCKED (-1)     /* a file is there and could not be read or set aside: touch nothing */

/* ---- game state ------------------------------------------------------- */

static unsigned char *vv1_records(void) {
    unsigned char *base = VV1_VILLAGERS_PTR;
    return base ? base + VV1_RECORDS_OFFSET : NULL;
}

/* The game's own current slot (its save manager, 0x48AEDC + 0xABE4), else
   the slot the save-path stub last captured: a first village made in a fresh
   save folder leaves the stub at 5 (the game reads slots 1..5 to list them)
   until its first save, and this table was written as "Save 5"
   (native/shared/game_save_slot.h). */
static int vv1_slot(void) {
    unsigned int slot = VV1_SAVE_SLOT_PTR;
    return vv_current_save_slot(1, (slot >= 1u && slot <= 5u) ? (int)slot : 0);
}

static unsigned char vv1_plus_one(int value);
static int vv1_xc_confirmed_father(const unsigned char *mother, vv1_parent_entry *out);
static void vv1_xc_prepare_fathers(int slot, const unsigned char *records);

/* Fill child c's father from mother m's pregnancy stash, or -- when she has
   none, a fatherless delivery -- from the "Unknown" 0/0 fallback.  Never
   called for a spawn, which has no delivering mother. */
/* The father of the child mother m is carrying, into out's stash fields:
   1 when one is known, 0 when not.  The one rule both the birth
   (vv1_set_father) and the Village Population log's expected father
   (Vv1ParentageQueryExpectedFather) follow, so the log names exactly the man
   the child will be born to. */
static int vv1_expected_father(int m, const unsigned char *mother, vv1_parent_entry *out) {
    /* A stash that came from before the first-load cross-check ran may have
       drifted onto this mother from another villager.  While that check has
       not run, a pregnancy she brought into this session takes its father
       from her last conception in the Births log -- the record the stash was
       copied from -- whenever the log confirms one (vv1_crosscheck.inc); a
       birth is never logged with a drifted father.  A conception made THIS
       session set the stash itself, and is always right. */
    if (!g_session_stash[m] && mother != NULL && vv1_xc_confirmed_father(mother, out)) {
        return 1;
    }
    /* The father is the one stashed against the mother at conception.  When
       she has no stash (a delivery with no captured father) the father is
       simply left blank: only the mother is recorded, as the manifest
       promises when Write Parentage Log is off. */
    if (g_entries[m].stash_head || g_entries[m].stash_body || g_entries[m].stash_name[0]) {
        out->stash_head = g_entries[m].stash_head;
        out->stash_body = g_entries[m].stash_body;
        memcpy(out->stash_name, g_entries[m].stash_name, VV1_NAME_CAPACITY);
        return 1;
    }
    return 0;
}

static int vv1_father_capture_on(void);

static void vv1_set_father(int c, int m, const unsigned char *mother) {
    vv1_parent_entry father;
    if (vv1_expected_father(m, mother, &father)) {
        g_entries[c].father_head = father.stash_head;
        g_entries[c].father_body = father.stash_body;
        memcpy(g_entries[c].father_name, father.stash_name, VV1_NAME_CAPACITY);
    } else if (vv1_father_capture_on()) {
        /* A real delivery whose father nothing recorded: the owner's fallback
           father (2026-09-21), "Unknown" with head 0 and body 0, stored +1
           like every other value.  A New Home writes no father of its own
           anywhere (the later games' "?" and "Joey" are their own defaults),
           so this is the case the placeholder is for.  Never reached for a
           spawn: only a delivering mother calls this.  Only while the
           conception capture is installed (Write Births and Conceptions Log,
           whose companion supplies the father): with it off the manifest
           promises "only the mother is recorded", and a father that was
           never looked for is not an unknown one. */
        memset(g_entries[c].father_name, 0, VV1_NAME_CAPACITY);
        memcpy(g_entries[c].father_name, VV1_FALLBACK_FATHER, sizeof VV1_FALLBACK_FATHER);
        g_entries[c].father_head = vv1_plus_one(0);
        g_entries[c].father_body = vv1_plus_one(0);
    }
}

/* The expected father of the pregnancy in record `index` of `records`, for
   the Village Population log: out[0] head and out[1] body (each -1 when not
   known) and his name (empty when not known).  Nothing is known for a record
   that is empty or not carrying -- the pregnancy is the gate, as in the later
   games, where the copy on the mother outlives the birth. */
static void vv1_expected_out(const unsigned char *records, int index, int *out,
                             char *name, int capacity) {
    vv1_parent_entry father;
    const unsigned char *mother = records + (unsigned int)index * VV1_RECORD_STRIDE;
    out[0] = -1;
    out[1] = -1;
    name[0] = '\0';
    if (!mother[VV1_OCCUPIED_OFFSET] || *(const int *)(mother + VV1_DUE_OFFSET) == 0) {
        return;
    }
    memset(&father, 0, sizeof(father));
    if (!vv1_expected_father(index, mother, &father)) {
        return;
    }
    out[0] = father.stash_head ? (int)father.stash_head - 1 : -1;
    out[1] = father.stash_body ? (int)father.stash_body - 1 : -1;
    father.stash_name[VV1_NAME_CAPACITY - 1] = '\0';
    lstrcpynA(name, father.stash_name, capacity);
}

static unsigned char vv1_plus_one(int value) {
    if (value < 0 || value > VV1_APPEARANCE_MAX) {
        return 0;                 /* not an appearance we can encode: unknown */
    }
    return (unsigned char)(value + 1);
}

/* Copy a record's name: at most 27 characters, always NUL-terminated, and
   never past the 28-byte buffer whatever the record holds. */
static void vv1_copy_name(const unsigned char *record, char *out) {
    unsigned int i;
    for (i = 0; i + 1 < VV1_NAME_CAPACITY; ++i) {
        char c = (char)record[VV1_NAME_OFFSET + i];
        if (c == '\0') {
            break;
        }
        out[i] = c;
    }
    out[i] = '\0';
}

/* ---- the village's identity: its living roster ------------------------ */

/* Who occupies each record right now: name, gender and the family scalar,
   the three things a villager keeps for life. */
static void vv1_take_roster(const unsigned char *records, vv1_occupant *out) {
    int i;
    memset(out, 0, sizeof(vv1_occupant) * VV1_RECORD_COUNT);
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
        if (!rec[VV1_OCCUPIED_OFFSET]) {
            continue;
        }
        out[i].gender = (*(const int *)(rec + VV1_GENDER_OFFSET) == VV1_GENDER_MALE) ? 1 : 2;
        out[i].scalar = *(const int *)(rec + VV1_VARIANT_OFFSET);
        {
            int head = *(const int *)(rec + VV1_HEAD_OFFSET);
            int body = *(const int *)(rec + VV1_BODY_OFFSET);
            out[i].head = (unsigned char)(head >= 0 && head <= 253 ? head + 1 : 0);
            out[i].body = (unsigned char)(body >= 0 && body <= 253 ? body + 1 : 0);
        }
        vv1_copy_name(rec, out[i].name);
    }
}

/* The same villager: an occupied roster entry with the same gender, family
   scalar and name.  Never a name alone -- names come from a fixed pool. */
static int vv1_same_occupant(const vv1_occupant *a, const vv1_occupant *b) {
    return a->gender != 0 && a->gender == b->gender && a->scalar == b->scalar
        && strncmp(a->name, b->name, VV1_NAME_CAPACITY) == 0;
}

/* The same villager, and the same looks recorded on both sides. */
static int vv1_same_looks(const vv1_occupant *a, const vv1_occupant *b) {
    return vv1_same_occupant(a, b) && a->head != 0 && a->body != 0
        && a->head == b->head && a->body == b->body;
}

/* How many entries of `roster` are this villager with these looks; *where
   gets the last. */
static int vv1_count_looks(const vv1_occupant *roster, const vv1_occupant *who, int *where) {
    int i, n = 0;
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        if (vv1_same_looks(&roster[i], who)) {
            ++n;
            if (where != NULL) {
                *where = i;
            }
        }
    }
    return n;
}

/* How many entries of `roster` are this villager; *where gets the last. */
static int vv1_count_occupant(const vv1_occupant *roster, const vv1_occupant *who, int *where) {
    int i, n = 0;
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        if (vv1_same_occupant(&roster[i], who)) {
            ++n;
            if (where != NULL) {
                *where = i;
            }
        }
    }
    return n;
}

/* Does the village on screen share a villager with a recorded roster?
   1: at least one living villager is in the recorded roster, AT ANY INDEX --
      the village is the recorded one (births and deaths since are expected,
      and so is a repack: A New Home compacts its villager array when a save
      is loaded, so everyone after a dead villager comes back one record
      lower per death).
   0: villagers are on screen, the roster names some, and none is there -- a
      different village (Start Over, or another save copied into the slot).
  -1: nothing to compare: the roster is empty, or nobody is on screen (the
      array is being rebuilt; not a verdict either way).

   This used to demand the match at the SAME index.  After a load that
   compacted the array past a death at record 0, nobody was at their old
   index any more, the verdict was "another village", and after the strike
   window the village's whole table was replaced by an empty one. */
static int vv1_roster_overlap(const unsigned char *records, const vv1_occupant *roster) {
    static vv1_occupant now[VV1_RECORD_COUNT];
    int i, recorded = 0, living = 0;
    vv1_take_roster(records, now);
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        if (roster[i].gender) {
            recorded = 1;
        }
        if (now[i].gender) {
            living = 1;
        }
    }
    if (!recorded || !living) {
        return -1;
    }
    /* A villager at an exact position: the record the roster names for them,
       or their RANK among the roster's living villagers -- the record a
       packed load puts them in.  As positional as the old same-record test,
       so a Start Over's founders still need a coincidence on one of two exact
       records. */
    {
        int rank = 0;
        for (i = 0; i < VV1_RECORD_COUNT; ++i) {
            if (!roster[i].gender || roster[i].departed) {
                continue;
            }
            if (vv1_same_occupant(&roster[i], &now[i]) || vv1_same_occupant(&roster[i], &now[rank])) {
                return 1;
            }
            ++rank;
        }
    }
    /* Otherwise anywhere -- but one coincidence is not a village (Codex,
       #516: names come from a fixed pool and the family scalar repeats).  A
       strict majority of the smaller roster must be found, each identity
       unique on both sides. */
    {
        int recorded_living = 0, on_screen = 0, found = 0, need;
        for (i = 0; i < VV1_RECORD_COUNT; ++i) {
            recorded_living += roster[i].gender && !roster[i].departed;
            on_screen += now[i].gender != 0;
            if (now[i].gender && vv1_count_occupant(now, &now[i], NULL) == 1
                && vv1_count_occupant(roster, &now[i], NULL) == 1) {
                ++found;
            }
        }
        need = (recorded_living < on_screen ? recorded_living : on_screen) / 2 + 1;
        return found >= need;
    }
}

/* ---- the departed list ------------------------------------------------- */

/* Does an entry name anything at all: a parent, or a pregnancy's father? */
static int vv1_entry_known(const vv1_parent_entry *e) {
    return e->father_name[0] || e->mother_name[0] || e->stash_name[0]
        || e->father_head || e->father_body || e->mother_head || e->mother_body
        || e->stash_head || e->stash_body;
}

/* Put a departed villager's entry on the list, once.  1 when it is there
   (added now or already), 0 when it names nothing or no memory was left. */
static int vv1_departed_add(const vv1_occupant *who, const vv1_parent_entry *e) {
    vv1_departed item;
    int i;
    if (who == NULL || e == NULL || !who->gender || !vv1_entry_known(e)) {
        return 0;
    }
    memset(&item, 0, sizeof(item));
    item.who = *who;
    item.who.departed = 1;
    item.who.name[VV1_NAME_CAPACITY - 1] = '\0';
    item.entry = *e;
    for (i = 0; i < g_departed_count; ++i) {
        if (memcmp(&g_departed[i], &item, sizeof(item)) == 0) {
            return 1;             /* the same villager with the same entry: never twice */
        }
    }
    if (g_departed_count >= VV1_DEPARTED_MAX) {
        return 0;
    }
    if (g_departed_count == g_departed_room) {
        int room = g_departed_room ? g_departed_room * 2 : 64;
        void *grown = g_departed
            ? HeapReAlloc(GetProcessHeap(), 0, g_departed, (SIZE_T)room * sizeof(vv1_departed))
            : HeapAlloc(GetProcessHeap(), 0, (SIZE_T)room * sizeof(vv1_departed));
        if (grown == NULL) {
            return 0;
        }
        g_departed = (vv1_departed *)grown;
        g_departed_room = room;
    }
    g_departed[g_departed_count++] = item;
    return 1;
}

/* Another village's table, or none: the list goes with it. */
static void vv1_departed_clear(void) {
    g_departed_count = 0;
}

/* MAKE THE TABLE FOLLOW THE VILLAGERS.

   The table is kept per record index, and the roster beside it says who
   held each index when it was written.  An index is not a villager: A New
   Home compacts its villager array when a save is loaded -- the dead are
   dropped and everyone after them comes back lower -- so the parents
   written against record 13 belonged, after two deaths below it, to
   whoever now sits at record 11.  Copied index for index, the owner's
   Lisha (daughter of Ghali and Onawa) was shown as Kito and Chika's, and
   Silko, a grown arrival with no parents at all, as Ghali and Onawa's
   (read from the owner's own sidecar before and after such a load).

   So whenever the live roster differs from the one the table was written
   with, every entry is moved to wherever its villager is now:

     - a living villager whose identity (gender, family scalar and name: the
       roster's three fields, never the name alone) appears exactly once in
       the recorded roster and exactly once on screen takes that entry,
       wherever it was -- parents, and the pregnancy stash with her;
     - an identity that is NOT unique (two villagers who share all three) is
       ambiguous, and is never guessed at: such a villager keeps the entry
       at its own index only when nothing has moved at all and that index
       recorded the same identity, and is otherwise left unknown;
     - a villager the roster does not know is a new occupant: unknown, until
       a birth fills it in;
     - an entry whose villager is no longer on screen stays where it was,
       under that villager's identity in the roster, for as long as its
       record stays empty -- the old promise that death leaves an entry in
       place, which also lets a villager who was only away for a while be
       found again by identity -- and is dropped the moment anyone else
       holds that record: nobody may inherit it.

   An entry also outlives its villager's youth: a grown villager keeps it,
   so the parents return if Origins makes them young again.  Returns 1 when
   anyone moved to another index (the per-frame snapshot no longer describes
   the same villagers, and the caller drops it). */
/* Record j held a living villager and is empty now: did that villager move?  Yes when their
   identity is on screen in a record k whose roster entry is NOT that same living identity -- a
   villager who came into k.  The identity on screen only where the roster already had it (the
   other of two Sukis, in her own record) is no move: one of the two died, and only a load moves
   anybody (the identity audit, case 3). */
static int vv1_moved_away(const vv1_occupant *now, int j) {
    int k;
    for (k = 0; k < VV1_RECORD_COUNT; ++k) {
        if (k != j && now[k].gender && vv1_same_occupant(&g_roster[j], &now[k])
            && !(g_roster[k].gender && !g_roster[k].departed && vv1_same_occupant(&g_roster[k], &now[k]))) {
            return 1;
        }
    }
    return 0;
}

static int vv1_follow_roster(const vv1_occupant *now) {
    static vv1_parent_entry moved[VV1_RECORD_COUNT];
    static vv1_occupant kept[VV1_RECORD_COUNT];
    unsigned char born[VV1_RECORD_COUNT], stashed[VV1_RECORD_COUNT];
    unsigned char placed[VV1_RECORD_COUNT];   /* the entry recorded at this index went somewhere */
    int from[VV1_RECORD_COUNT];
    int j;
    /* Did anyone move?  Decided over the WHOLE roster (Codex, #516), not from
       the villagers that could be placed: a repack of nothing but duplicate
       identities is still a repack.  A record that held a living villager
       and holds someone else now, or a living villager of the roster found in
       another record while theirs is empty, is a move; a birth into an empty
       record, a death, or a newborn in a departed villager's record is not. */
    int repacked = 0;
    int back = 0;                 /* a departed villager is on screen again */
    unsigned char taken[VV1_RECORD_COUNT];
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (!g_roster[j].gender || g_roster[j].departed) {
            continue;
        }
        if (now[j].gender ? !vv1_same_occupant(&g_roster[j], &now[j]) : vv1_moved_away(now, j)) {
            repacked = 1;
        }
    }
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        int at = -1;
        from[j] = -1;
        if (!now[j].gender) {
            continue;
        }
        if (vv1_count_occupant(now, &now[j], NULL) == 1
            && vv1_count_occupant(g_roster, &now[j], &at) == 1) {
            from[j] = at;
            if (at != j) {
                repacked = 1;
            }
            back |= g_roster[at].departed;
        }
    }
    /* Two villagers who share gender, family scalar and name -- the owner's
       two Sukis, whose parents a repack dropped -- are told apart by their
       looks, when the roster recorded them: the one villager on screen with
       that identity and those looks takes the one entry recorded with them.
       A roster from an earlier build recorded no looks, and a villager whose
       looks match nobody (or more than one) stays unknown, as before. */
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        int at = -1;
        /* ...also when that identity is on screen once but recorded twice: one of the two died
           (the identity audit, case 3), and a load since packed the survivor elsewhere. */
        if (now[j].gender && from[j] < 0
            && (vv1_count_occupant(now, &now[j], NULL) > 1 || vv1_count_occupant(g_roster, &now[j], NULL) > 1)
            && vv1_count_looks(now, &now[j], NULL) == 1
            && vv1_count_looks(g_roster, &now[j], &at) == 1) {
            from[j] = at;
            if (at != j) {
                repacked = 1;
            }
        }
    }
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (now[j].gender && from[j] < 0 && !repacked && vv1_same_occupant(&g_roster[j], &now[j])) {
            from[j] = j;          /* an ambiguous identity, where nothing moved: its own index */
        }
    }
    memset(placed, 0, sizeof(placed));
    memset(taken, 0, sizeof(taken));
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (now[j].gender && from[j] >= 0) {
            taken[from[j]] = 1;
        }
    }
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (now[j].gender) {
            kept[j] = now[j];
            if (from[j] >= 0) {
                placed[from[j]] = 1;
                moved[j] = g_entries[from[j]];
                born[j] = g_session_born[from[j]];
                stashed[j] = g_session_stash[from[j]];
            } else {
                memset(&moved[j], 0, sizeof(moved[j]));
                born[j] = 1;                /* a new occupant: nothing of theirs is in the log file yet */
                stashed[j] = 0;
            }
        } else if (g_roster[j].gender && !taken[j]) {
            /* Away or dead, and nobody holds the record: kept -- also while a villager of the
               same identity is on screen elsewhere (the other of two Sukis, case 3), as long as
               the entry was not followed to anybody now. */
            kept[j] = g_roster[j];
            kept[j].departed = 1;
            placed[j] = 1;
            moved[j] = g_entries[j];
            born[j] = g_session_born[j];
            stashed[j] = g_session_stash[j];
        } else {
            memset(&kept[j], 0, sizeof(kept[j]));
            memset(&moved[j], 0, sizeof(moved[j]));
            born[j] = stashed[j] = 0;
        }
    }
    /* A DEPARTED VILLAGER'S ENTRY IS NEVER DROPPED (the owner, 2026-10-10:
       the parents file only ever gains or keeps entries unless the player
       removes one).  When someone else now holds the record a villager who is
       not on screen any more was kept under, that entry -- parents and
       pregnancy stash, under their identity -- moves to a record nobody holds
       or is kept under, where it waits for them (a villager only away comes
       back to it by identity) and keeps the dead villager's parents for the
       logs.  An array with no free record at all -- a village at the 256 cap
       -- puts it on the departed list instead (vv1_departed_add). */
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        const vv1_parent_entry *e = &g_entries[j];
        int k;
        if (!now[j].gender || !g_roster[j].gender || from[j] == j
            || vv1_count_occupant(now, &g_roster[j], NULL) != 0
            || !(e->father_name[0] || e->mother_name[0] || e->father_head || e->mother_head
                 || e->stash_name[0] || e->stash_head)) {
            continue;
        }
        for (k = 0; k < VV1_RECORD_COUNT; ++k) {
            if (!now[k].gender && !kept[k].gender) {
                kept[k] = g_roster[j];
                kept[k].departed = 1;
                moved[k] = *e;
                born[k] = 0;
                stashed[k] = g_session_stash[j];
                placed[j] = 1;
                break;
            }
        }
    }
    /* Whatever entry of a villager who is not on screen found no record --
       no free one, or a departed villager whose name, sex and family a
       villager on screen now shares, so the record was given up -- goes on
       the departed list: a departed villager's parents are never dropped.
       (A living villager left unknown because two share an identity is not
       departed: their entry is not guessed onto the list either.) */
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (!placed[j] && g_roster[j].gender && vv1_entry_known(&g_entries[j])
            && (g_roster[j].departed || vv1_count_occupant(now, &g_roster[j], NULL) == 0)) {
            (void)vv1_departed_add(&g_roster[j], &g_entries[j]);
        }
    }
    memcpy(g_session_born, born, sizeof(born));
    memcpy(g_session_stash, stashed, sizeof(stashed));
    memcpy(g_entries, moved, sizeof(g_entries));
    memcpy(g_roster, kept, sizeof(g_roster));
    /* A departed villager back in the very record they were kept under is no new occupant either: the
       caller drops the per-frame snapshot, whose empty record would read her as an arrival. */
    return repacked || back;
}

/* Is the table in step with the villagers on screen: every occupied record
   holds the villager the roster names for it?  (An empty record may still
   carry a departed villager's identity: see vv1_follow_roster.) */
static int vv1_roster_in_step(const vv1_occupant *now) {
    int j;
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (now[j].gender && (!vv1_same_occupant(&g_roster[j], &now[j]) || g_roster[j].departed)) {
            return 0;       /* somebody new, or a departed villager back in the record they were kept under */
        }
        if (!now[j].gender && g_roster[j].gender && !g_roster[j].departed) {
            return 0;           /* a death: the roster marks the record departed */
        }
    }
    return 1;
}

/* The looks the roster records follow the villagers on screen (Codex,
   #553): a change of head or body (the Custom Island Event's, say) while
   nothing else moved is written at once, so a later repack still tells two
   villagers of one identity apart.  1 when any changed. */
static int vv1_roster_take_looks(const vv1_occupant *now) {
    int j, changed = 0;
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (now[j].gender && vv1_same_occupant(&g_roster[j], &now[j])
            && (g_roster[j].head != now[j].head || g_roster[j].body != now[j].body)) {
            g_roster[j].head = now[j].head;
            g_roster[j].body = now[j].body;
            changed = 1;
        }
    }
    return changed;
}

/* A RENAME (Codex, #516): the one record whose occupant changed since the
   roster was bound, when nothing else did, and the villager there has the
   gender and family scalar of the one the roster names -- only the name
   differs.  Players rename villagers; read as a new occupant, the follow
   dropped their parents, and in a village of one or two the roster shared
   nobody with the table and the whole table was replaced.  A death, a birth
   or a repack changes a record to nobody, from nobody, or more than one
   record.  (native/shared/mask_follow.h's vv_roster_renamed, over occupants.)
   Returns the record, or -1. */
static int vv1_roster_renamed(const vv1_occupant *now) {
    int j, at = -1;
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        int was_living = g_roster[j].gender && !g_roster[j].departed;
        if (was_living ? !vv1_same_occupant(&g_roster[j], &now[j]) : now[j].gender != 0) {
            if (at >= 0) {
                return -1;            /* more than one record changed */
            }
            at = j;
        }
    }
    if (at < 0 || !g_roster[at].gender || g_roster[at].departed || !now[at].gender
        || g_roster[at].gender != now[at].gender || g_roster[at].scalar != now[at].scalar) {
        return -1;
    }
    return at;
}

/* Does a roster name anybody at all? */
static int vv1_roster_names_anyone(const vv1_occupant *roster) {
    int j;
    for (j = 0; j < VV1_RECORD_COUNT; ++j) {
        if (roster[j].gender) {
            return 1;
        }
    }
    return 0;
}

/* ---- the sidecar ------------------------------------------------------ */

/* MIGRATE A SIDECAR LEFT BY AN OLDER BUILD.

   The data files moved into "Virtual Villagers Fun Patcher Data" under
   names that say what they hold. A player who upgrades still has the old
   loose file beside their saves, and the new loader would not find it --
   so their masks, doublers and recorded parents would silently vanish on
   the first load even though valid state was sitting on disk.

   Called only when the NEW path is absent. Copies the legacy file into
   place and removes the original, so the migration happens once and the
   old name stops shadowing anything afterwards. A failed copy leaves both
   files untouched and the caller simply finds nothing, which is exactly
   what it would have found without this.

   MoveFileA rather than CopyFile + Delete: it is atomic within a volume,
   so an interrupted migration cannot leave a half-written new file that
   the loader would then read as corrupt state. */
/* 1 to proceed, 0 when a legacy sidecar exists and could NOT be moved.

   The result used to be discarded. A move can fail transiently -- the
   file open without delete sharing, a scanner, a lock -- and the caller
   then reported success pointing at a file that does not exist. The
   loader read nothing, an empty table was eventually committed, and the
   next write published it at the new path; from then on the destination
   existed, migration was skipped forever, and the real records were gone.
   Found in review.

   Refusing is safe: every caller treats a failed path build as "do not
   persist this time", so the state stays on disk under its old name and
   the next launch retries. Losing one save's worth of persistence is a
   far smaller harm than losing the records permanently. */
static int vv_migrate_legacy_sidecar(const char *new_path,
                                      const char *legacy_name,
                                      const char *docs,
                                      const char *base,
                                      int slot) {
    char legacy[MAX_PATH];
    if (new_path == NULL || legacy_name == NULL || docs == NULL
        || base == NULL) {
        return 1;
    }
    /* THE BOUND BELOW ASSUMES ONE DIGIT, so the slot has to be one.
       Every caller validates the slot before reaching here, but this
       function checks four pointers and a length and would be trusting
       exactly one argument it does not own -- and that argument is the one
       formatted with %d into a buffer sized for a single character. A
       negative or multi-digit slot is not a real save slot in any of the
       five games, so refusing is both safe and correct. */
    if (slot < 0 || slot > 9) {
        return 1;
    }
    if (GetFileAttributesA(new_path) != INVALID_FILE_ATTRIBUTES) {
        return 1;               /* already migrated, or never needed it */
    }
    if ((size_t)lstrlenA(docs) + (size_t)lstrlenA(base)
        + sizeof("\\LDW\\\\vv1_doublers_0.dat") > sizeof(legacy)) {
        return 1;
    }
    wsprintfA(legacy, "%s\\LDW\\%s\\%s%d.dat", docs, base, legacy_name, slot);
    if (GetFileAttributesA(legacy) == INVALID_FILE_ATTRIBUTES) {
        return 1;               /* nothing of that vintage to migrate */
    }
    if (!MoveFileA(legacy, new_path)) {
        /* The records are still there under the old name. Say so,
           so the caller does not publish over them. */
        return 0;
    }
    return 1;
}

/* The Documents folder (docs[MAX_PATH]) and the executable's name without its folder or extension
   (base[MAX_PATH]): the save folder is "<docs>\LDW\<base>".  0 when either cannot be told. */
static int vv1_save_folder(char *docs, char *base) {
    char exe[MAX_PATH];
    char *at;
    DWORD exelen;
    if (FAILED(SHGetFolderPathA(NULL, CSIDL_PERSONAL, NULL, 0, docs))) {
        return 0;
    }
    exelen = GetModuleFileNameA(NULL, exe, MAX_PATH);
    if (exelen == 0 || exelen >= MAX_PATH) {
        return 0;
    }
    at = vv_exe_stem_a(exe);   /* the engine's cut: the first dot (exe_stem.h) */
    lstrcpyA(base, at);
    return 1;
}

static int vv1_parents_path(char *out, size_t n, int slot) {
    char docs[MAX_PATH];
    char base[MAX_PATH];
    if (slot < 1 || slot > 5) {
        return 0;
    }
    if (!vv1_save_folder(docs, base)) {
        return 0;
    }
    if ((size_t)lstrlenA(docs) + (size_t)lstrlenA(base)
            + sizeof("\\LDW\\\\" VV_DATA_FOLDER
                     "\\Virtual Villagers 1 Parentage Records - Save 0.dat") > n) {
        return 0;
    }
    wsprintfA(out, "%s\\LDW", docs);
    CreateDirectoryA(out, NULL);
    wsprintfA(out, "%s\\LDW\\%s", docs, base);
    CreateDirectoryA(out, NULL);
    /* The data files live in their own clearly named folder now, so that
       component has to exist before the file is opened. */
    wsprintfA(out, "%s\\LDW\\%s\\" VV_DATA_FOLDER, docs, base);
    CreateDirectoryA(out, NULL);
    /* ...and the parent records have a folder of their own inside it,
       "Parentage Records". A file an older build left loose in the Data
       folder is moved in on the way (native/shared/data_subfolder.h); if it
       will not move, the loose file is the one read and written, so nothing
       is shadowed. */
    {
        char name[64], old_file[MAX_PATH], new_file[MAX_PATH];
        /* "Parents (A New Home)" -- "Parentage Records" in older builds.  The file is never moved
           (native/shared/save_layout.h; the owner, 2026-10-09: a v1.35.64 preview moved it while
           the game was still patched by v1.35.63, whose companion then found no parents at all).
           An older build's file is read and written where it is; under both names, the one
           written last.  So a villager is never taken for parentless because the file sits under
           the other name. */
        wsprintfA(name, "Virtual Villagers 1 Parentage Records - Save %u.dat", (unsigned int)slot);
        if ((size_t)lstrlenA(out) + sizeof("\\" VV_DATA_SUB_PARENTAGE_OLD "\\") + (size_t)lstrlenA(name)
                + VV_DATA_RESERVE > sizeof old_file
            || (size_t)lstrlenA(out) + sizeof("\\" VV_DATA_SUB_PARENTAGE "\\") + (size_t)lstrlenA(name)
                > sizeof new_file) {
            return 0;
        }
        wsprintfA(old_file, "%s\\" VV_DATA_SUB_PARENTAGE_OLD "\\%s", out, name);
        wsprintfA(new_file, "%s\\" VV_DATA_SUB_PARENTAGE "\\%s", out, name);
        /* "Parents (A New Home)" is in the save's own folder now, unless still in the older layout's
           (per_save.h): the one of the two to weigh against "Parentage Records". */
        (void)vv_ps_route_a(new_file, (int)sizeof new_file - VV_DATA_RESERVE + 1, 0);
        if (vv_layout_pick_file_a(old_file, new_file)) {
            if ((size_t)lstrlenA(old_file) + VV_DATA_RESERVE > n) {
                return 0;
            }
            lstrcpyA(out, old_file);
            return 1;
        }
        /* A file older still -- loose in the Data folder, or "vv1_parents_S.dat" beside the saves
           -- while the new name has none: it goes into "Parentage Records", the one folder both
           this build and a game still patched by v1.35.63 or older read (the owner, 2026-10-09:
           "the patcher should recognize old and new paths/folders/files alike").  Moved into
           "Parents (A New Home)", an older patch would find no parents at all. */
        {
            char loose[MAX_PATH], legacy[MAX_PATH];
            int older = 0;
            if ((size_t)lstrlenA(out) + 1 + (size_t)lstrlenA(name) < sizeof loose
                && (size_t)lstrlenA(docs) + (size_t)lstrlenA(base) + sizeof("\\LDW\\\\vv1_parents_0.dat")
                       <= sizeof legacy
                && GetFileAttributesA(new_file) == INVALID_FILE_ATTRIBUTES) {
                wsprintfA(loose, "%s\\%s", out, name);
                wsprintfA(legacy, "%s\\LDW\\%s\\vv1_parents_%d.dat", docs, base, slot);
                if (GetFileAttributesA(loose) != INVALID_FILE_ATTRIBUTES
                    || GetFileAttributesA(legacy) != INVALID_FILE_ATTRIBUTES) {
                    older = 1;
                }
            }
            if (older) {
                if (!vv_data_file_path(out, (int)n, VV_DATA_SUB_PARENTAGE_OLD, name, VV_DATA_RESERVE)) {
                    return 0;
                }
            } else if (!vv_data_file_path(out, (int)n, VV_DATA_SUB_PARENTAGE, name, VV_DATA_RESERVE)) {
                return 0;
            }
        }
    }
    /* A player upgrading from a build that wrote the loose name still
       has their state under it; move it into place so it is not lost. */
    /* A legacy file that exists and will not move means the parent records
       are still under the old name. Refuse rather than hand back a
       path to a file that does not exist: an empty table published
       there would overwrite them for good. Found in review. */
    /* REFUSING IS A PAUSE, NOT A LOSS.

       Both callers of this builder return 0 cleanly on refusal: the writer
       skips the write, the loader skips the load, and neither empties the
       table nor publishes anything. So while a legacy file is locked,
       persistence simply does not happen and the records stay intact under
       their old name; the first call after the lock clears migrates them and
       normal service resumes.

       The old behaviour -- discarding the move result -- published an empty
       table over those records instead, permanently. A pause is strictly
       better than that. */
    if (!vv_migrate_legacy_sidecar(out, "vv1_parents_", docs, base, slot)) {
        return 0;
    }
    return 1;
}

/* Write the table for the slot, with the roster as it stands.  Temporary-
   then-rename, so a crash mid-write can never leave a half-written file in
   place.

   The rename replaces an existing file only when this table was loaded
   from it, superseded it as another village's, or wrote it itself
   (g_may_replace).  A table started empty because there was NO file must
   not replace one that has appeared since (OneDrive restoring it, a lock
   that hid it clearing): that file is read first, on the next sync. */
static int vv1_set_aside_as(const char *path, const char *tag);

static int vv1_parents_save(int slot, const unsigned char *records) {
    char path[MAX_PATH];
    char tmp[MAX_PATH];
    HANDLE file;
    DWORD wrote;
    DWORD error;
    unsigned int header[3];
    BOOL ok = TRUE;
    if (records == NULL) {
        return 0;
    }
    /* The roster is bound before the path, so a save that cannot proceed
       (a legacy file that will not migrate) is not retried every frame by
       the roster comparison in vv1_parents_sync_core.  Every occupied record
       is named for whoever holds it -- by now the sync has moved each entry
       to its villager, so this only confirms it -- and an empty record keeps
       the departed villager the roster names for it (vv1_follow_roster). */
    {
        static vv1_occupant now[VV1_RECORD_COUNT];
        int j;
        vv1_take_roster(records, now);
        for (j = 0; j < VV1_RECORD_COUNT; ++j) {
            if (now[j].gender) {
                g_roster[j] = now[j];
            }
        }
    }
    if (!vv1_parents_path(path, sizeof(path), slot)) {
        return 0;
    }
    if (lstrlenA(path) + sizeof(".tmp") > sizeof(tmp)) {
        return 0;
    }
    /* ANOTHER VILLAGE'S FILE IS NEVER REPLACED.  A table committed because the
       villagers on screen shared nobody with the file's roster may be wrong
       about whose village is on screen -- the owner's v1.35.67 session: at the
       title screen the game's slot field already said 1 while the array still
       held the founders its startup slot list had seeded, and the empty table
       committed against them was written over all 124 villagers' parents the
       moment the real village loaded.  Start Over deletes the slot's file itself
       (native/shared/save_reset.c), so a sound file that is still there belongs
       to a village that may come back: before this table's first write it is
       moved aside to "<name>.another-village-<ticks>-<n>", never replacing
       anything; if it will not move, nothing is written. */
    if (!g_may_replace && g_other_aside) {
        int j, anything = g_departed_count > 0;
        for (j = 0; j < VV1_RECORD_COUNT && !anything; ++j) {
            const vv1_parent_entry *e = &g_entries[j];
            anything = e->father_name[0] || e->mother_name[0] || e->stash_name[0]
                || e->father_head || e->father_body || e->mother_head || e->mother_body
                || e->stash_head || e->stash_body;
        }
        if (!anything) {
            return 1;             /* an empty table has nothing to keep: the other village's file stays put */
        }
        if (GetFileAttributesA(path) != INVALID_FILE_ATTRIBUTES && !vv1_set_aside_as(path, "another-village")) {
            return 0;
        }
        g_other_aside = 0;
    }
    lstrcpyA(tmp, path);
    lstrcatA(tmp, ".tmp");
    file = CreateFileA(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return 0;
    }
    header[0] = VV1_PARENTS_MAGIC;
    header[1] = 0u;
    header[2] = (unsigned int)slot;
    if (!WriteFile(file, header, sizeof(header), &wrote, NULL) || wrote != sizeof(header)) {
        ok = FALSE;
    }
    if (ok && (!WriteFile(file, g_roster, sizeof(g_roster), &wrote, NULL) || wrote != sizeof(g_roster))) {
        ok = FALSE;
    }
    if (ok && (!WriteFile(file, g_entries, sizeof(g_entries), &wrote, NULL) || wrote != sizeof(g_entries))) {
        ok = FALSE;
    }
    /* The departed list, when anybody is on it (a file with nobody on it is
       the earlier builds' file, byte for byte). */
    if (ok && g_departed_count > 0) {
        unsigned int tail[2];
        DWORD bytes = (DWORD)g_departed_count * (DWORD)sizeof(vv1_departed);
        tail[0] = VV1_DEPARTED_MAGIC;
        tail[1] = (unsigned int)g_departed_count;
        if (!WriteFile(file, tail, sizeof(tail), &wrote, NULL) || wrote != sizeof(tail)
            || !WriteFile(file, g_departed, bytes, &wrote, NULL) || wrote != bytes) {
            ok = FALSE;
        }
    }
    if (ok && !FlushFileBuffers(file)) {
        ok = FALSE;
    }
    if (!CloseHandle(file)) {
        ok = FALSE;
    }
    if (!ok) {
        DeleteFileA(tmp);
        return 0;
    }
    if (!MoveFileExA(tmp, path, MOVEFILE_WRITE_THROUGH
                     | (g_may_replace ? MOVEFILE_REPLACE_EXISTING : 0u))) {
        error = GetLastError();
        DeleteFileA(tmp);
        if (!g_may_replace && (error == ERROR_ALREADY_EXISTS || error == ERROR_FILE_EXISTS)) {
            /* A file appeared where there was none.  Read it before anything
               else: the slot is loaded again from scratch. */
            g_loaded_slot = 0;
            g_strikes = 0;
            g_have_prev = 0;
        }
        return 0;
    }
    g_may_replace = 1;            /* the file there is now this table's own */
    return 1;
}

/* 1 when all n bytes were read, 0 when the file ended first (it is not a
   sidecar), -1 when the read itself failed (a lock: try again later). */
static int vv1_read_exact(HANDLE file, void *out, DWORD n) {
    DWORD got = 0;
    if (!ReadFile(file, out, n, &got, NULL)) {
        return -1;
    }
    return got == n ? 1 : 0;
}

/* Move a file that is not a sidecar out of the way, to
   "<path>.unreadable-<ticks>-<n>", never replacing anything already there.
   1 when it was moved, 0 when it is still in place. */
static int vv1_set_aside_as(const char *path, const char *tag) {
    char aside[MAX_PATH];
    DWORD ticks = GetTickCount();
    DWORD error;
    int n;
    if ((size_t)lstrlenA(path) + (size_t)lstrlenA(tag) + sizeof("..-4294967295-999") > sizeof(aside)) {
        return 0;
    }
    for (n = 0; n < 1000; ++n) {
        wsprintfA(aside, "%s.%s-%lu-%d", path, tag, (unsigned long)ticks, n);
        if (MoveFileExA(path, aside, MOVEFILE_WRITE_THROUGH)) {
            return 1;
        }
        error = GetLastError();
        if (error != ERROR_ALREADY_EXISTS && error != ERROR_FILE_EXISTS) {
            return 0;             /* could not move it at all */
        }
    }
    return 0;
}

static int vv1_set_aside(const char *path) {
    return vv1_set_aside_as(path, "unreadable");
}

/* Load the slot's table for the village on screen.  Returns what it found
   (VV1_LOAD_*).  Only a file that does not exist is "no history": one that
   exists and cannot be opened or read is VV1_LOAD_BLOCKED, and the caller
   must neither empty the table nor write.  One that reads but is not a
   sidecar -- short, wrong magic, another slot's -- is set aside first and
   then counts as absent; if it cannot be set aside it is BLOCKED too.  A
   file whose roster is empty has nothing to contradict and is taken. */
/* A SEX CHANGE (native/shared/sex_change.h).  The slot's "Sex Changes" log, NUL-terminated in log[cap], found
   beside this companion's own data ("<save folder>\Virtual Villagers Fun Patcher Data\Sex Changes\", routed to
   the save's own folder as the parents file is): each line "<old>\t<new>\t<name>", old and new M or F.  0 when
   there is none. */
static int vv1_save_folder(char *docs, char *base);

static int vv1_sex_log(int slot, char *log, DWORD cap) {
    char docs[MAX_PATH], exe[MAX_PATH], path[MAX_PATH * 2];
    HANDLE h;
    DWORD got = 0;
    log[0] = '\0';
    if (slot < 1 || slot > 5 || cap < 2 || !vv1_save_folder(docs, exe)) {
        return 0;
    }
    /* Measured (save_data_path.h), not guessed from the folder's length. */
    if (!vv_path_format_a(path, VV_DATA_RESERVE, "%s\\LDW\\%s\\" VV_DATA_FOLDER "\\Sex Changes\\Sex Changes - Save %d.txt",
                          docs, exe, slot)) {
        return 0;
    }
    (void)vv_ps_route_a(path, MAX_PATH - VV_DATA_RESERVE + 1, 0);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!ReadFile(h, log, cap - 1u, &got, NULL)) {
        got = 0;
    }
    CloseHandle(h);
    log[got] = '\0';
    return got > 0;
}

/* The file's roster against the village now, for the villagers the slot's log names: a living entry whose
   villager is in the village now with the other sex -- the only villager of that name and family scalar there,
   and the only entry of them -- takes the sex they have now, so their parents stay theirs (the file was written
   after the change, and the save before it; or the other way round).  Two of them, on either side, are never
   guessed.  Returns how many entries were taken. */
static int vv1_sex_follow_roster(int slot, vv1_occupant *roster, const unsigned char *records) {
    static char log[VV_SEX_LOG_MAX];
    static vv1_occupant now[VV1_RECORD_COUNT];
    int i, j, taken = 0;
    if (!vv1_sex_log(slot, log, sizeof log)) {
        return 0;
    }
    vv1_take_roster(records, now);
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        int same = 0, other = 0, kept = 0, at = -1;
        if (!roster[i].gender || roster[i].departed || !vv_sex_log_names(log, roster[i].name)) {
            continue;
        }
        for (j = 0; j < VV1_RECORD_COUNT; ++j) {
            if (now[j].gender && now[j].scalar == roster[i].scalar
                && strncmp(now[j].name, roster[i].name, VV1_NAME_CAPACITY) == 0) {
                if (now[j].gender == roster[i].gender) {
                    ++same;
                } else {
                    ++other;
                    at = j;
                }
            }
            if (roster[j].gender && !roster[j].departed && roster[j].scalar == roster[i].scalar
                && strncmp(roster[j].name, roster[i].name, VV1_NAME_CAPACITY) == 0) {
                ++kept;
            }
        }
        if (same == 0 && other == 1 && kept == 1) {
            roster[i].gender = now[at].gender;
            ++taken;
        }
    }
    return taken;
}

static int vv1_parents_load(int slot, const unsigned char *records) {
    char path[MAX_PATH];
    HANDLE file;
    DWORD error;
    unsigned int header[3];
    static vv1_occupant roster[VV1_RECORD_COUNT];
    static vv1_parent_entry buf[VV1_RECORD_COUNT];
    vv1_departed *departed;
    int departed_count;
    int i;
    int sound;
    /* Nothing is cleared here.  This function is an ATTEMPT: the slot-change
       path calls it every frame while it waits for the village to appear, and
       a failed attempt must leave the table it could not replace exactly as it
       was.  Emptying the table is vv1_parents_reset's job, and the caller does
       it only when it commits to a slot with no matching file. */
    if (!vv1_parents_path(path, sizeof(path), slot)) {
        /* No path (a legacy file that would not migrate, among others): its
           records may be on disk under the old name.  Not "no history". */
        return VV1_LOAD_BLOCKED;
    }
    file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        error = GetLastError();
        if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND) {
            /* No file for this slot.  Nothing matched, and the caller must
               still wait for the array to settle before binding a table to
               this slot: a village whose file has not been written yet looks
               exactly like one whose villagers have not loaded yet. */
            return VV1_LOAD_NONE;
        }
        /* The file is there and will not open: a sharing violation, a
           denied read, a OneDrive or scanner lock.  Its parents are still in
           it, and the game can never rebuild them. */
        return VV1_LOAD_BLOCKED;
    }
    sound = vv1_read_exact(file, header, sizeof(header));
    if (sound == 1 && (header[0] != VV1_PARENTS_MAGIC || header[2] != (unsigned int)slot)) {
        sound = 0;
    }
    if (sound == 1) {
        sound = vv1_read_exact(file, roster, sizeof(roster));
    }
    if (sound == 1) {
        sound = vv1_read_exact(file, buf, sizeof(buf));
    }
    /* The departed list after the 256 entries: none at all (every earlier
       build's file), or 'VPD1', its count and exactly that many entries to
       the end of the file.  Anything else there is not a file this build
       wrote: set aside like any other. */
    departed = NULL;
    departed_count = 0;
    if (sound == 1) {
        unsigned int tail[2];
        DWORD got = 0;
        if (!ReadFile(file, tail, sizeof(tail), &got, NULL)) {
            sound = -1;
        } else if (got != 0) {
            if (got != sizeof(tail) || tail[0] != VV1_DEPARTED_MAGIC || tail[1] == 0u
                || tail[1] > (unsigned int)VV1_DEPARTED_MAX) {
                sound = 0;
            } else {
                DWORD bytes = (DWORD)tail[1] * (DWORD)sizeof(vv1_departed);
                char extra;
                departed = (vv1_departed *)HeapAlloc(GetProcessHeap(), 0, bytes);
                if (departed == NULL) {
                    sound = -1;       /* no memory: not "not a sidecar" -- try again later */
                } else {
                    sound = vv1_read_exact(file, departed, bytes);
                    if (sound == 1 && (!ReadFile(file, &extra, 1, &got, NULL) || got != 0)) {
                        sound = 0;    /* more after the list */
                    }
                    departed_count = (int)tail[1];
                }
            }
        }
    }
    CloseHandle(file);
    if (sound != 1 && departed != NULL) {
        HeapFree(GetProcessHeap(), 0, departed);
        departed = NULL;
        departed_count = 0;
    }
    if (sound < 0) {
        return VV1_LOAD_BLOCKED;
    }
    if (sound == 0) {
        /* Not a sidecar this build can read.  Keep it, out of the way, before
           anything new is written at its name; if it will not move, write
           nothing. */
        return vv1_set_aside(path) ? VV1_LOAD_NONE : VV1_LOAD_BLOCKED;
    }
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        roster[i].name[VV1_NAME_CAPACITY - 1] = '\0';
    }
    /* Villagers whose sex changed (the slot's log): their entries are theirs, before anything is matched. */
    if (vv1_sex_follow_roster(slot, roster, records) > 0) {
        g_load_followed_sex = 1;
    }
    if (vv1_roster_overlap(records, roster) == 0) {
        if (departed != NULL) {
            HeapFree(GetProcessHeap(), 0, departed);
        }
        return VV1_LOAD_OTHER;
    }
    memset(g_entries, 0, sizeof(g_entries));
    memcpy(g_roster, roster, sizeof(g_roster));
    memcpy(g_entries, buf, sizeof(buf));
    /* The file's departed list replaces the one on hand (the same village's,
       as the file is). */
    if (g_departed != NULL) {
        HeapFree(GetProcessHeap(), 0, g_departed);
    }
    g_departed = departed;
    g_departed_count = g_departed_room = departed_count;
    for (i = 0; i < g_departed_count; ++i) {
        g_departed[i].who.name[VV1_NAME_CAPACITY - 1] = '\0';
        g_departed[i].entry.father_name[VV1_NAME_CAPACITY - 1] = '\0';
        g_departed[i].entry.mother_name[VV1_NAME_CAPACITY - 1] = '\0';
        g_departed[i].entry.stash_name[VV1_NAME_CAPACITY - 1] = '\0';
    }
    /* Names are printed and drawn: whatever the file holds, every
       name ends inside its own buffer. */
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        g_entries[i].father_name[VV1_NAME_CAPACITY - 1] = '\0';
        g_entries[i].mother_name[VV1_NAME_CAPACITY - 1] = '\0';
        g_entries[i].stash_name[VV1_NAME_CAPACITY - 1] = '\0';
    }
    /* The file was written against the array as it stood then; the game
       compacts that array when it loads a save, so every entry is moved to
       its villager before anyone reads it.  A file written by an earlier
       build is re-keyed the same way on its first load.  (A roster that
       names nobody has no identities to follow: its table is taken as it
       stands, as before.) */
    g_load_followed = 0;
    if (vv1_roster_names_anyone(g_roster)) {
        static vv1_occupant now[VV1_RECORD_COUNT];
        vv1_take_roster(records, now);
        if (vv1_follow_roster(now)) {
            g_have_prev = 0;
        }
        /* Anything that moved is written back at once (by the caller, which
           owns the replace permission): left in memory only, the file would
           keep the old layout until the next birth or death. */
        g_load_followed = memcmp(g_roster, roster, sizeof(g_roster)) != 0;
    }
    g_load_followed |= g_load_followed_sex;
    g_load_followed_sex = 0;
    /* The session starts here: a villager the file does not know is one born
       in a session since it was written (their Birth record IS in the log
       file), not one who arrived in this one. */
    memset(g_session_born, 0, sizeof(g_session_born));
    memset(g_session_stash, 0, sizeof(g_session_stash));
    return VV1_LOAD_MATCHED;
}

/* The slot's sidecar is there and could not be read: touch nothing, and try
   it again only after a strike window's worth of calls, not every frame. */
static void vv1_parents_blocked(int slot) {
    g_blocked_slot = slot;
    g_blocked_wait = VV1_NEW_VILLAGE_STRIKES;
    g_strikes = 0;
    g_have_prev = 0;
}

/* Empty the table: this slot holds a village we have no record of. */
static void vv1_parents_reset(void) {
    memset(g_entries, 0, sizeof(g_entries));
    memset(g_roster, 0, sizeof(g_roster));
    vv1_departed_clear();
    memset(g_session_born, 0, sizeof(g_session_born));
    memset(g_session_stash, 0, sizeof(g_session_stash));
}

/* Commit to the village on screen as one the file does not describe
   (`result`: VV1_LOAD_NONE, no file; VV1_LOAD_OTHER, another village's sound
   file).  The table starts empty, and three things keep that verdict from
   ever costing a real village its parents (the owner's v1.35.67 loss: the
   verdict was reached at the title screen, against the founders the startup
   slot list had seeded, while the game's own slot field already named the
   village about to be loaded):

     - the roster is bound to the villagers the verdict was reached against,
       NOW, not at the first save: when the real village replaces them, the
       roster shares nobody with it again, and the strike window reloads the
       file -- which matches.  Left empty, the roster had no verdict to give
       ("nothing recorded yet") and the real village was simply taken on;
     - the per-frame snapshot is dropped, so the next frame's inference never
       compares the village with the array the verdict was reached on (every
       villager of the real village read as a new arrival and was wiped);
     - another village's file is never replaced: it is moved aside before this
       table's first write (vv1_parents_save). */
static void vv1_parents_commit_new(int result, const unsigned char *records) {
    vv1_parents_reset();
    vv1_take_roster(records, g_roster);
    g_have_prev = 0;
    g_may_replace = 0;
    g_other_aside = (result == VV1_LOAD_OTHER);
}

/* Make sure the table on hand belongs to the village on screen.  Returns
   the slot (1..5) when a village is identified, 0 when nothing is known.
   The table follows the slot; within a slot it follows the roster: while a
   living villager still matches it, the village is the same one and the
   roster on hand is kept current (and written, so the file's own roster
   never falls behind the deaths).  A roster sharing nobody with the table
   for VV1_NEW_VILLAGE_STRIKES consecutive frames -- not one, because a load
   rebuilds the array over several -- is another village in the same slot
   (Start Over keeps the slot): the table is reloaded, which the old file
   fails for the same reason, leaving the new village's parents unknown.

   While that verdict is still pending -- strikes counting, or nobody on
   screen at all -- the answer is 0, "nothing known", NOT the slot: every
   caller then leaves the table alone.  Returning the slot here let the
   per-frame tick run the delivery inference against the previous village's
   baseline and save, and the save rebinds the roster to whoever is on
   screen -- so the very next frame overlapped, the strikes reset before the
   verdict was in, and the old table was silently mixed into the new
   village.  The inference baseline is dropped for the same reason: a
   snapshot taken before the array was rebuilt must not be compared with the
   array after it. */
/* Is anybody on screen?  An array with no live villager is one the game is
   still rebuilding, and nothing may be concluded from it -- neither that this
   is another village, nor that a sidecar does not match. */
static int vv1_anyone_living(const unsigned char *records) {
    int i;
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        if (records[i * VV1_RECORD_STRIDE + VV1_OCCUPIED_OFFSET] == 1) {
            return 1;
        }
    }
    return 0;
}

static int vv1_parents_sync_core(int slot, const unsigned char *records) {
    static vv1_occupant now[VV1_RECORD_COUNT];
    int result;
    if (!slot || records == NULL) {
        return 0;
    }
    if (slot != g_loaded_slot) {
        /* Wait for the TARGET village, not merely for somebody.  A slot
           changes at a load, and at that instant the array still holds the
           previous village's villagers or a half-rebuilt mixture of the two.
           Reading the sidecar against those finds no match and rejects it --
           and if the slot were marked loaded anyway it would never be retried
           once the real village appeared, so the next birth would save the
           empty table over a good file.

           So the slot is marked loaded only when the file actually matches
           the array in front of us (or there is no file, which has nothing to
           lose).  Until then this answers "nothing known" and tries again next
           frame.  The same strike window the same-slot path uses bounds that:
           a genuinely new village in this slot never matches the old file, and
           after VV1_NEW_VILLAGE_STRIKES frames it is accepted as new with an
           empty table -- which is the correct answer for it. */
        g_have_prev = 0;          /* a different village: no delivery can be inferred yet */
        /* A sidecar that is there but unreadable is not "no file": it is
           neither read nor replaced, and it is tried again a strike window
           later rather than every frame. */
        if (g_blocked_wait > 0 && g_blocked_slot == slot) {
            --g_blocked_wait;
            return 0;
        }
        g_blocked_wait = 0;
        /* NOBODY ON SCREEN IS NO VILLAGE (seen live, 2026-10-10, on a test copy
           of the owner's village: the owner's v1.35.67 loss).  Since v1.35.66
           the slot is the game's own field, which says 1 from the first instant
           of a launch, while the villager array exists EMPTY for seconds as the
           save is read.  The file was taken as matching that empty array (an
           empty array "shares" nothing to contradict), the frame snapshot was
           taken of it, and on the next frame every villager of the village --
           all 119 -- was a "new arrival": parents wiped, the file written so.
           The stub's slot, the old source, was still 0 at that moment.  Nothing
           is concluded until somebody is there. */
        if (!vv1_anyone_living(records)) {
            return 0;
        }
        result = vv1_parents_load(slot, records);
        if (result == VV1_LOAD_MATCHED) {
            g_loaded_slot = slot;   /* the file is this village's: it is loaded */
            g_strikes = 0;
            g_may_replace = 1;
            g_other_aside = 0;
            vv1_xc_prepare_fathers(slot, records);
            if (g_load_followed) {
                vv1_parents_save(slot, records);   /* the followed table, written back */
            }
            return slot;
        }
        if (result == VV1_LOAD_BLOCKED) {
            vv1_parents_blocked(slot);
            return 0;
        }
        if (++g_strikes >= VV1_NEW_VILLAGE_STRIKES) {
            /* Long enough: this slot really does hold a village the file does
               not describe.  Commit to it with an empty table.  Another
               village's sound file is superseded (Start Over keeps the slot);
               with no file, a file that appears later is read, not replaced. */
            vv1_parents_commit_new(result, records);
            g_loaded_slot = slot;
            g_strikes = 0;
            vv1_xc_prepare_fathers(slot, records);
            return slot;
        }
        return 0;                 /* still settling: the table is untouched */
    }
    /* A rename first: before the overlap is asked, which in a village of one
       or two would otherwise find nobody it knows. */
    vv1_take_roster(records, now);
    if (vv1_roster_renamed(now) >= 0) {
        g_strikes = 0;
        vv1_parents_save(slot, records);      /* binds the new name to the record */
        return slot;
    }
    switch (vv1_roster_overlap(records, g_roster)) {
    case 0:
        g_have_prev = 0;
        /* The file is asked at once, every frame of the window: when the
           villagers on screen are the FILE's (the village the title screen's
           seeded founders stood in for has loaded), it is taken now, before a
           birth of the load's catch-up can find the village unknown.  Loading
           is an attempt: anything but a match leaves the table as it is.  A
           file that is there and cannot be read is asked again only a strike
           window later, never every frame, and never committed over. */
        if (g_blocked_wait > 0 && g_blocked_slot == slot) {
            --g_blocked_wait;
            return 0;
        }
        g_blocked_wait = 0;
        result = vv1_parents_load(slot, records);
        if (result == VV1_LOAD_MATCHED) {
            g_strikes = 0;
            g_may_replace = 1;
            g_other_aside = 0;
            vv1_xc_prepare_fathers(slot, records);
            if (g_load_followed) {
                vv1_parents_save(slot, records);
            }
            break;
        }
        if (result == VV1_LOAD_BLOCKED) {
            /* The file cannot be read to tell whose it is: keep the table and
               the file as they are, and ask again a strike window later. */
            vv1_parents_blocked(slot);
            return 0;
        }
        if (++g_strikes < VV1_NEW_VILLAGE_STRIKES) {
            return 0;             /* unsettled: nobody touches the table */
        }
        g_strikes = 0;
        vv1_parents_commit_new(result, records);  /* another village in this slot: start empty */
        vv1_xc_prepare_fathers(slot, records);
        break;
    case 1:
        g_strikes = 0;
        vv1_take_roster(records, now);
        if (!vv1_roster_in_step(now)) {
            /* Somebody new, or somebody somewhere else (a repack): every
               entry goes to its villager first, then the file is rewritten.
               A move also retires the per-frame snapshot, which was taken of
               other villagers at those indices. */
            if (vv1_follow_roster(now)) {
                g_have_prev = 0;
            }
            vv1_parents_save(slot, records);
        } else if (vv1_roster_take_looks(now)) {
            vv1_parents_save(slot, records);
        }
        break;
    default:
        /* No verdict.  Either nothing is recorded yet (a village with no
           table: recording may begin, so the slot is known) or nobody is
           on screen (the array is being rebuilt: nothing is known, and
           the baseline is dropped with it). */
        g_strikes = 0;
        if (vv1_anyone_living(records)) {
            return slot;
        }
        g_have_prev = 0;
        return 0;
    }
    return slot;
}

static int vv1_parents_sync(void) {
    return vv1_parents_sync_core(vv1_slot(), vv1_records());
}

/* ---- the parentage log ------------------------------------------------ */

/* WriteParentageBirthLitter lives in the parentage companion, which owns the
   log: its file numbering, village header and roll-over.  Resolved once,
   from the executable's own directory, outside DllMain.  The litter is the
   delivery's babies (1-3) for the Birth record's "Born as" line, or -1. */
typedef int (__stdcall *vv1_write_birth_t)(int game_id,
                                            const char *child_name, int child_head, int child_body,
                                            const char *mother_name, int mother_head, int mother_body,
                                            const char *father_name, int father_head, int father_body,
                                            const void *child_record, int litter);
static int g_log_state;           /* 0 = not tried, 1 = resolved, -1 = unavailable */
static vv1_write_birth_t g_write_birth;

static vv1_write_birth_t vv1_log_writer(void) {
    HMODULE companion;
    if (g_log_state == 1) {
        return g_write_birth;
    }
    if (g_log_state != 0) {
        return NULL;
    }
    g_log_state = -1;
    companion = vvfp_load_patcher_dll("VVFP Parentage Export.dll");
    if (companion == NULL) {
        return NULL;              /* the log row is off: births are kept, not logged */
    }
    g_write_birth = (vv1_write_birth_t)GetProcAddress(companion, "WriteParentageBirthLitter");
    if (g_write_birth == NULL) {
        return NULL;
    }
    g_log_state = 1;
    return g_write_birth;
}

/* "Name changed" records ("VVFP Parentage Export.dll" WriteVillageRecord,
   KIND_NAME_CHANGE): in the Births and Conceptions log, held until the next
   save, unnumbered --
       Name changed
         Name: <the name now>
         Old name: <the name before>
         Age: <game units>
         Head / Body / Likes / Dislikes
   Nothing is written when the log is not part of the game. */
#define VV1_KIND_NAME_CHANGE 10
typedef int (__stdcall *vv1_write_record_t)(int, int, const void *, int, const char *, const char *, int);
static int g_name_changes;        /* name changes seen this session (the harnesses count them) */

static void vv1_log_name_change(const unsigned char *rec, const char *old_name) {
    static vv1_write_record_t write_record;
    static int looked;
    char old[VV1_NAME_CAPACITY + 1];
    char before[VV1_NAME_CAPACITY + 64];
    ++g_name_changes;
    if (!looked) {
        HMODULE companion = vvfp_load_patcher_dll("VVFP Parentage Export.dll");
        looked = 1;
        if (companion != NULL) {
            write_record = (vv1_write_record_t)GetProcAddress(companion, "WriteVillageRecord");
        }
    }
    if (write_record == NULL) {
        return;
    }
    memcpy(old, old_name, VV1_NAME_CAPACITY);
    old[VV1_NAME_CAPACITY] = '\0';
    wsprintfA(before, "  Old name: %s\n  Age: %d\n", old, *(const int *)(rec + VV1_AGE_OFFSET));
    (void)write_record(1, VV1_KIND_NAME_CHANGE, rec, 1, before, NULL, 1);
}

#ifdef VVFP_TEST
static int g_test_capture = -1;   /* Vv1ParentageProbeCaptureOn: -1 = ask the companion */
#endif

/* Is the father captured at conception at all?  The parentage companion
   (Write Births and Conceptions Log) is what supplies him, so its presence
   is the answer. */
static int vv1_father_capture_on(void) {
#ifdef VVFP_TEST
    if (g_test_capture >= 0) {
        return g_test_capture;
    }
#endif
    return vv1_log_writer() != NULL;
}

static int vv1_decode(unsigned char encoded) {
    return encoded ? (int)encoded - 1 : -1;
}

/* One birth, straight to the log, from the live records and the entry just
   filled in, with the delivery's babies (1-3, or -1 when not known).
   Nothing here can fail the caller. */
/* "VVFP Parentage Export.dll" WriteParentageBirthCarried: WriteParentageBirthLitter with the man who carried (now
   the child's Father, vv1_follow_sex) named in the record; NULL with an earlier companion. */
typedef int (__stdcall *vv1_write_birth_carried_t)(int game_id,
                                                    const char *child_name, int child_head, int child_body,
                                                    const char *mother_name, int mother_head, int mother_body,
                                                    const char *father_name, int father_head, int father_body,
                                                    const void *child_record, int litter, const char *carried_by);

/* The children whose Father carried them (vv1_follow_sex), for their Birth record's note: born this session. */
static unsigned char g_father_carried[VV1_RECORD_COUNT];

static void vv1_log_birth(const unsigned char *records, const vv1_birth *birth, int litter) {
    vv1_write_birth_t write = vv1_log_writer();
    vv1_write_birth_carried_t carried = NULL;
    const unsigned char *child;
    const vv1_parent_entry *e;
    char child_name[VV1_NAME_CAPACITY];
    if (write == NULL || birth->child < 0 || birth->child >= VV1_RECORD_COUNT) {
        return;
    }
    child = records + (unsigned int)birth->child * VV1_RECORD_STRIDE;
    e = &g_entries[birth->child];
    vv1_copy_name(child, child_name);
    if (g_father_carried[birth->child]) {
        HMODULE companion = GetModuleHandleA("VVFP Parentage Export.dll");
        carried = companion != NULL
            ? (vv1_write_birth_carried_t)GetProcAddress(companion, "WriteParentageBirthCarried") : NULL;
    }
    /* `child` is the live record: the exporter reads the child's own likes,
       dislikes and skills from it, which the name and appearance values
       above cannot supply. */
    if (carried != NULL) {
        carried(1, child_name,
                *(const int *)(child + VV1_HEAD_OFFSET), *(const int *)(child + VV1_BODY_OFFSET),
                e->mother_name, vv1_decode(e->mother_head), vv1_decode(e->mother_body),
                e->father_name, vv1_decode(e->father_head), vv1_decode(e->father_body),
                child, litter, e->father_name);
        return;
    }
    write(1, child_name,
          *(const int *)(child + VV1_HEAD_OFFSET), *(const int *)(child + VV1_BODY_OFFSET),
          e->mother_name, vv1_decode(e->mother_head), vv1_decode(e->mother_body),
          e->father_name, vv1_decode(e->father_head), vv1_decode(e->father_body),
          child, litter);
}

/* PARENTS FOLLOW THEIR SEX (the owner, 2026-11-27: "make sure the parents appearances and names are fixed"):
   child c's entry was just filled -- the villager who carried (`carrier`) as the Mother, the father the stash
   kept as the Father.  When the carrier is a man and the other parent a woman, she is the Mother and he the
   Father, each with their own name, head and body (the Details screen draws the Father with the men's sheets and
   the Mother with the women's); two of one sex keep the carrier as the Mother.  The other parent is the one
   occupied record of the stashed name, head and body (never the carrier or the child); none or two, and the entry
   stays as the game's delivery made it.  1 when the two traded places. */
static int vv1_follow_sex(const unsigned char *records, int c, const unsigned char *carrier) {
    vv1_parent_entry *e = &g_entries[c];
    const unsigned char *other = NULL;
    unsigned char head, body;
    char name[VV1_NAME_CAPACITY];
    int i;
    g_father_carried[c] = 0;
    if (records == NULL || carrier == NULL || *(const int *)(carrier + VV1_GENDER_OFFSET) != VV1_GENDER_MALE
        || e->father_name[0] == '\0' || e->father_head == 0 || e->father_body == 0) {
        return 0;
    }
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *r = records + (unsigned int)i * VV1_RECORD_STRIDE;
        char now[VV1_NAME_CAPACITY];
        if (r == carrier || i == c || !r[VV1_OCCUPIED_OFFSET]
            || vv1_plus_one(*(const int *)(r + VV1_HEAD_OFFSET)) != e->father_head
            || vv1_plus_one(*(const int *)(r + VV1_BODY_OFFSET)) != e->father_body) {
            continue;
        }
        vv1_copy_name(r, now);
        if (strncmp(now, e->father_name, VV1_NAME_CAPACITY) != 0) {
            continue;
        }
        if (other != NULL) {
            return 0;                   /* two answer to it: not certain */
        }
        other = r;
    }
    if (other == NULL || *(const int *)(other + VV1_GENDER_OFFSET) != 2) {
        return 0;                       /* two men, or the other parent not certain */
    }
    memcpy(name, e->father_name, VV1_NAME_CAPACITY);
    memcpy(e->father_name, e->mother_name, VV1_NAME_CAPACITY);
    memcpy(e->mother_name, name, VV1_NAME_CAPACITY);
    head = e->father_head;
    body = e->father_body;
    e->father_head = e->mother_head;
    e->father_body = e->mother_body;
    e->mother_head = head;
    e->mother_body = body;
    g_father_carried[c] = 1;
    return 1;
}

/* ---- the logic, over any records array (no file I/O) ------------------ */

/* Stash the father's name, head and body against the mother's index.
   Returns the mother's index, or -1 when the pointers do not describe a
   record pair. */
static int vv1_stash(const unsigned char *records, const unsigned char *mother,
                     const unsigned char *father) {
    unsigned int index;
    if (records == NULL || mother == NULL || father == NULL || mother < records) {
        return -1;
    }
    index = (unsigned int)(mother - records) / VV1_RECORD_STRIDE;
    if (index >= VV1_RECORD_COUNT || records + index * VV1_RECORD_STRIDE != mother) {
        return -1;                /* not a record boundary: not a mother we can key */
    }
    g_entries[index].stash_head = vv1_plus_one(*(const int *)(father + VV1_HEAD_OFFSET));
    g_entries[index].stash_body = vv1_plus_one(*(const int *)(father + VV1_BODY_OFFSET));
    vv1_copy_name(father, g_entries[index].stash_name);
    g_session_stash[index] = 1;
    g_idle[index] = 0;            /* a captured conception: this stash is the current pregnancy's */
    return (int)index;
}

static void vv1_take_baseline(const unsigned char *records) {
    int i;
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
        g_prev_occupied[i] = rec[VV1_OCCUPIED_OFFSET];
        g_prev_litter[i] = *(const int *)(rec + VV1_LITTER_OFFSET);
        g_prev_due[i] = *(const int *)(rec + VV1_DUE_OFFSET);
        g_prev_variant[i] = *(const int *)(rec + VV1_VARIANT_OFFSET);
        memcpy(g_prev_name[i], rec + VV1_NAME_OFFSET, VV1_NAME_CAPACITY);
        g_prev_gender[i] = *(const int *)(rec + VV1_GENDER_OFFSET);
        g_prev_age[i] = *(const int *)(rec + VV1_AGE_OFFSET);
    }
    memset(g_spend, 0, sizeof(g_spend));
    g_have_prev = 1;
}

/* One frame of inference over `records`.  Fills g_births with the records
   that became occupied this frame (each with its mother, or -1) and returns 1
   when an entry changed.  Marks the mothers whose delivery is over in
   g_spend; spending their stashes is vv1_spend_stashes' job, once the
   caller has logged the births. */
static int vv1_tick_over(const unsigned char *records) {
    int i;
    int changed = 0;
    int delivered[VV1_RECORD_COUNT];
    int delivered_count = 0;
    g_birth_count = 0;
    if (!g_have_prev) {
        memset(g_idle, 0, sizeof(g_idle));   /* other villagers, or none settled yet: count afresh */
        vv1_take_baseline(records);   /* first sight: infer nothing */
        return 0;
    }
    /* A WHOLE OTHER ARRAY IS NOT A FRAME OF PLAY.  When not one villager of
       the snapshot is still in their record -- same family scalar and gender,
       and the same name or (a rename) an age that only moved on -- the game
       has put another village in the array (a load, the title screen's
       seeded founders replaced by the village chosen), and nothing can be
       inferred from comparing the two: read as a frame, every villager of the
       new array was a "new arrival" and had their parents wiped (the owner's
       124, v1.35.67).  The snapshot is retaken and nothing changes. */
    {
        int had = 0, stayed = 0;
        for (i = 0; i < VV1_RECORD_COUNT; ++i) {
            const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
            int age = *(const int *)(rec + VV1_AGE_OFFSET);
            if (!g_prev_occupied[i]) {
                continue;
            }
            ++had;
            if (rec[VV1_OCCUPIED_OFFSET]
                && g_prev_variant[i] == *(const int *)(rec + VV1_VARIANT_OFFSET)
                && g_prev_gender[i] == *(const int *)(rec + VV1_GENDER_OFFSET)
                && (memcmp(g_prev_name[i], rec + VV1_NAME_OFFSET, VV1_NAME_CAPACITY) == 0
                    || (age >= g_prev_age[i] && age - g_prev_age[i] <= VV1_UNITS_PER_YEAR))) {
                ++stayed;
            }
        }
        /* ...and a snapshot of NOBODY is no frame of play either: a village
           cannot be born into an empty array (every birth needs its mother
           there), so villagers appearing in one are a load. */
        if (stayed == 0) {
            memset(g_idle, 0, sizeof(g_idle));
            vv1_take_baseline(records);
            return 0;
        }
    }
    /* Mothers who delivered this frame.  The signal is the due field
       (+0x358): non-zero for the whole pregnancy -- it is what the Details
       screen tests to show the pregnancy status -- and cleared to zero by
       the delivery routine (0x42F0B2) along with the litter counter.  The
       litter counter alone would miss every single-baby pregnancy, because
       only the twins and triplets branches ever write it.  A drop of the
       litter counter counts too, so a litter that arrived over several
       frames would still give every child the same two parents: the stash
       is only spent once both fields are zero. */
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
        int litter = *(const int *)(rec + VV1_LITTER_OFFSET);
        int due = *(const int *)(rec + VV1_DUE_OFFSET);
        if (!rec[VV1_OCCUPIED_OFFSET]) {
            continue;
        }
        if ((g_prev_due[i] != 0 && due == 0)
            || (g_prev_litter[i] > 0 && litter >= 0 && litter < g_prev_litter[i])) {
            delivered[delivered_count++] = i;
        }
    }
    /* A NAME THAT CHANGED IN PLAY IS RECORDED, NEVER HIDDEN (the owner,
       2026-10-11: "Iruwa Okelani" became a second living "Tiki Alosaka", and
       she never renamed anyone; the stock Villager Details screen writes its
       name box into the villager it shows before the selection changes, so
       two arrow clicks in one frame copy one villager's name onto another --
       0x44A79B / 0x44A849 / 0x44A738, refilled only by 0x44A630).  The same
       villager -- the same record, look-alike variant and gender, an age that
       only moved on -- keeps their parents below (Codex, #516), and the change
       is written as a "Name changed" record (held until the save, like an
       "Appearance changed" one), so the patcher's reconciliation can ask the
       player whether it was theirs.  The patcher's own renames (a newborn's
       last name, vv1_give_last_name) update the snapshot first and are not
       recorded here. */
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
        if (rec[VV1_OCCUPIED_OFFSET] && g_prev_occupied[i]
            && g_prev_variant[i] == *(const int *)(rec + VV1_VARIANT_OFFSET)
            && g_prev_gender[i] == *(const int *)(rec + VV1_GENDER_OFFSET)
            && *(const int *)(rec + VV1_AGE_OFFSET) >= g_prev_age[i]
            && memcmp(g_prev_name[i], rec + VV1_NAME_OFFSET, VV1_NAME_CAPACITY) != 0) {
            vv1_log_name_change(rec, g_prev_name[i]);
        }
    }
    /* Records with a NEW occupant this frame.  "Became occupied" is not
       enough: a death and a new villager in the same slot can both happen
       between two frames, leaving the slot occupied in both snapshots.  So
       a record is new when it is occupied and either was not, or its
       look-alike variant changed, or its name did and the villager is not
       the same one renamed.  The player can rename a villager (Codex, #516):
       that keeps the variant, the gender and the age, while a new villager
       in a dead one's record arrives younger (a newborn) or of another
       variant -- read as new, a rename wiped the villager's parents. */
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
        if (rec[VV1_OCCUPIED_OFFSET]
            && (!g_prev_occupied[i]
                || g_prev_variant[i] != *(const int *)(rec + VV1_VARIANT_OFFSET)
                || (memcmp(g_prev_name[i], rec + VV1_NAME_OFFSET, VV1_NAME_CAPACITY) != 0
                    && (g_prev_gender[i] != *(const int *)(rec + VV1_GENDER_OFFSET)
                        || *(const int *)(rec + VV1_AGE_OFFSET) < g_prev_age[i])))) {
            int variant = *(const int *)(rec + VV1_VARIANT_OFFSET);
            int age = *(const int *)(rec + VV1_AGE_OFFSET);
            int mother = -1;
            int matches = 0;
            int k;
            /* Which delivering mother?  The child is NOT a copy of her: the
               game gives a first child random looks (sub_43C350) and a twin
               its sibling's (sub_43C840), so looks can never tell.  What the
               child does carry is its +0x36C, which sub_43C350 copies from
               the mother's +0x390 -- stored against her at conception --
               unless that is -1.  So a lone delivering mother is the mother;
               among several, the child is hers whose +0x390 equals its
               +0x36C if exactly one does; otherwise the birth is left
               unknown rather than guessed.  Only a NEWBORN can match at all:
               a child becomes its own record at 2 years old, so the owner's
               rule that villagers not spawned by a conception have no parents
               keeps a founder or immigrant who happens to appear during a
               delivery from being taken for her child -- they arrive grown,
               a baby does not. */
            if (age < VV1_NEWBORN_YEARS * VV1_UNITS_PER_YEAR) {
                if (delivered_count == 1) {
                    mother = delivered[0];
                    matches = 1;
                } else {
                    for (k = 0; k < delivered_count; ++k) {
                        const unsigned char *mrec = records + (unsigned int)delivered[k] * VV1_RECORD_STRIDE;
                        int legacy = *(const int *)(mrec + VV1_LEGACY_OFFSET);
                        if (legacy != -1 && legacy == variant) {
                            mother = delivered[k];
                            ++matches;
                        }
                    }
                }
            }
            /* A reused slot starts unknown: this is a different villager, and
               the previous tenant's parents are not theirs.  (The sync's
               vv1_follow_roster has normally done this already, before the
               frame; a villager who merely MOVED never gets here, because a
               move retires this snapshot.) */
            memset(&g_entries[i], 0, sizeof(g_entries[i]));
            g_session_born[i] = 1;
            g_session_stash[i] = 0;
            g_father_carried[i] = 0;
            if (matches == 1) {
                const unsigned char *mrec = records + (unsigned int)mother * VV1_RECORD_STRIDE;
                vv1_set_father(i, mother, mrec);
                g_entries[i].mother_head = vv1_plus_one(*(const int *)(mrec + VV1_HEAD_OFFSET));
                g_entries[i].mother_body = vv1_plus_one(*(const int *)(mrec + VV1_BODY_OFFSET));
                vv1_copy_name(mrec, g_entries[i].mother_name);
                (void)vv1_follow_sex(records, i, mrec);
            } else {
                mother = -1;
            }
            g_births[g_birth_count].child = i;
            g_births[g_birth_count].mother = mother;
            ++g_birth_count;
            changed = 1;
        }
    }
    for (i = 0; i < delivered_count; ++i) {
        const unsigned char *mrec = records + (unsigned int)delivered[i] * VV1_RECORD_STRIDE;
        if (*(const int *)(mrec + VV1_LITTER_OFFSET) == 0 && *(const int *)(mrec + VV1_DUE_OFFSET) == 0) {
            g_spend[delivered[i]] = 1;          /* the delivery is over, until the baseline is retaken */
        }
    }
    return changed;
}

/* A delivery is over (due and litter both zero again): the stash has been
   handed to the children.  Returns 1 when a stash was spent.  Runs after the
   births are logged, and retakes the baseline for the next frame. */
static int vv1_spend_stashes(const unsigned char *records) {
    int i;
    int changed = 0;
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        if (g_spend[i]) {
            if (g_entries[i].stash_head || g_entries[i].stash_body || g_entries[i].stash_name[0]) {
                g_entries[i].stash_head = 0;
                g_entries[i].stash_body = 0;
                memset(g_entries[i].stash_name, 0, VV1_NAME_CAPACITY);
                g_session_stash[i] = 0;
                changed = 1;
            }
        }
    }
    vv1_take_baseline(records);
    return changed;
}

/* A STASH IS ONLY EVER A PREGNANT MOTHER'S.  The conception routine
   sub_43BBC0 sets her due field (+0x358, from +0x34C at 0x43BBFA) before
   the success exits the conception hook sits on, and only a delivery
   (0x42F0B2/0x42F0C7) or a reset of the record clears it again -- so a
   stash whose mother is in her record with due and litter both zero is a
   pregnancy that has ended.  vv1_spend_stashes only ever sees the END of a
   delivery as a change between two frames of one baseline, and the
   baseline is dropped at every load, slot change and repack: a delivery
   during the load-time catch-up (where most births happen) or in the frame
   a repack retired the baseline was never seen, and the father stayed
   stashed against a mother who had already delivered.  The owner's own
   save held seven such stashes (Huata, Penyo, Chapa, Pupa, Yepa, Iruwa,
   Hawa), every one with the birth logged, the right father on the children
   and nobody pregnant -- and a stale stash hands the OLD father to her next
   birth whose conception was not seen.

   So, every settled frame, a stash whose mother has been seen not pregnant
   for VV1_NEW_VILLAGE_STRIKES consecutive frames is spent: every birth of
   that pregnancy came before the due field was cleared, so it has already
   been given its father, and a whole strike window keeps a record the game
   is still rebuilding from being read as "not pregnant".  "Pregnant" is the
   due field alone: the stock Mysterious Vial's toddler result (0x419CC1,
   without Fix Vanilla Bugs) clears it and leaves a twin or triplet litter
   counter at 2 or 3, so a non-zero counter with due zero is a pregnancy
   that is over.  A mother seen NOT pregnant who is pregnant again without
   a captured conception (vv1_stash restarts the count) started a pregnancy
   the stash does not describe: it is spent at once, never handed to that
   child.  An empty record (she died, or is away) is left alone: her stash
   follows her identity like the rest of her entry, and nobody can be born
   from it meanwhile.  This also spends the stale stashes an earlier build
   left in its file.  Returns 1 when a stash was spent. */
static int vv1_spend_ended_pregnancies(const unsigned char *records) {
    int i;
    int changed = 0;
    for (i = 0; i < VV1_RECORD_COUNT; ++i) {
        const unsigned char *rec = records + (unsigned int)i * VV1_RECORD_STRIDE;
        if (!(g_entries[i].stash_head || g_entries[i].stash_body || g_entries[i].stash_name[0])
            || !rec[VV1_OCCUPIED_OFFSET]) {
            g_idle[i] = 0;
            continue;
        }
        if (*(const int *)(rec + VV1_DUE_OFFSET) != 0 ? g_idle[i] > 0
                                                       : ++g_idle[i] >= VV1_NEW_VILLAGE_STRIKES) {
            g_entries[i].stash_head = 0;
            g_entries[i].stash_body = 0;
            memset(g_entries[i].stash_name, 0, VV1_NAME_CAPACITY);
            g_idle[i] = 0;
            changed = 1;
        }
    }
    return changed;
}

/* One whole frame: infer, log, spend, in that order.  Returns 1 when the
   table changed and the sidecar should be rewritten. */
static int vv1_frame(const unsigned char *records, int log) {
    int had_prev = g_have_prev;
    int changed = vv1_tick_over(records);
    int b;
    if (!had_prev) {
        return 0;                 /* the baseline was just taken; nothing to spend */
    }
    if (log) {
        for (b = 0; b < g_birth_count; ++b) {
            if (g_births[b].mother >= 0) {   /* an arrival is not a birth: nothing to log */
                /* The delivery routine (0x42EF5F..0x42F06D) creates all of a
                   mother's babies in one call, so they are this frame's
                   births of the same mother. */
                int k, litter = 0;
                for (k = 0; k < g_birth_count; ++k) {
                    litter += g_births[k].mother == g_births[b].mother;
                }
                vv1_log_birth(records, &g_births[b], litter >= 1 && litter <= 3 ? litter : -1);
            }
        }
    }
    if (vv1_spend_stashes(records)) {
        changed = 1;
    }
    if (vv1_spend_ended_pregnancies(records)) {
        changed = 1;
    }
    return changed;
}

/* The exact birth, from the executable's hook in the pregnancy tick
   sub_42E900, right after the child-creation call (through the Origins
   companion's Vv1Born): the newborn's record, already named, and its
   mother's.  Fills the child's entry -- father from her stash,
   mother from her record -- and updates the frame snapshot for that slot
   so the per-frame inference does not treat the child as an unknown new
   occupant afterwards.  The stash stays until the delivery ends (the tick
   spends it when her due and litter fields are zero again), so twins and
   triplets, born one call each, all get the same father.  Returns the
   child's index, or -1 when the pointers are not two distinct records of
   the array. */
static int vv1_born(const unsigned char *records, const unsigned char *child,
                    const unsigned char *mother) {
    unsigned int c, m;
    if (records == NULL || child == NULL || mother == NULL || child < records || mother < records) {
        return -1;
    }
    c = (unsigned int)(child - records) / VV1_RECORD_STRIDE;
    m = (unsigned int)(mother - records) / VV1_RECORD_STRIDE;
    if (c >= VV1_RECORD_COUNT || m >= VV1_RECORD_COUNT || c == m
        || records + c * VV1_RECORD_STRIDE != child || records + m * VV1_RECORD_STRIDE != mother) {
        return -1;
    }
    memset(&g_entries[c], 0, sizeof(g_entries[c]));
    g_session_born[c] = 1;
    g_session_stash[c] = 0;
    vv1_set_father((int)c, (int)m, mother);
    g_entries[c].mother_head = vv1_plus_one(*(const int *)(mother + VV1_HEAD_OFFSET));
    g_entries[c].mother_body = vv1_plus_one(*(const int *)(mother + VV1_BODY_OFFSET));
    vv1_copy_name(mother, g_entries[c].mother_name);
    (void)vv1_follow_sex(records, (int)c, mother);
    if (g_have_prev) {
        g_prev_occupied[c] = child[VV1_OCCUPIED_OFFSET];
        g_prev_variant[c] = *(const int *)(child + VV1_VARIANT_OFFSET);
        memcpy(g_prev_name[c], child + VV1_NAME_OFFSET, VV1_NAME_CAPACITY);
        g_prev_gender[c] = *(const int *)(child + VV1_GENDER_OFFSET);
        g_prev_age[c] = *(const int *)(child + VV1_AGE_OFFSET);
    }
    return (int)c;
}

static void vv1_entry_out(int index, int *out) {
    out[0] = vv1_decode(g_entries[index].father_head);
    out[1] = vv1_decode(g_entries[index].father_body);
    out[2] = vv1_decode(g_entries[index].mother_head);
    out[3] = vv1_decode(g_entries[index].mother_body);
}

/* The first-load cross-check against the Births and Conceptions log. */
#include "vv1_crosscheck.inc"

/* ---- the Details screen ----------------------------------------------- */

typedef unsigned int (__cdecl *sdl_get_mouse_state_t)(int *x, int *y);
static sdl_get_mouse_state_t g_mouse;
static int g_mouse_state;         /* 0 = not tried, 1 = resolved, -1 = unavailable */

/* The game's own import of SDL_GetMouseState (its import table entry, which its event pump calls through).  Asked
   through there, the mouse is in the same pixels as the game's own clicks: "VVFP Fullscreen Mouse.dll" (Fix Vanilla
   Bugs) replaces that entry so that full screen and a bigger window give the game's pixels instead of the window's,
   and this hover test then agrees with the game -- never converted twice. */
static sdl_get_mouse_state_t volatile *g_mouse_import;

static sdl_get_mouse_state_t volatile *vv1_game_import(const char *name) {
    const unsigned char *base = (const unsigned char *)GetModuleHandleW(NULL);
    const IMAGE_NT_HEADERS *nt = (const IMAGE_NT_HEADERS *)(base + ((const IMAGE_DOS_HEADER *)base)->e_lfanew);
    const IMAGE_DATA_DIRECTORY *dir = &nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    const IMAGE_IMPORT_DESCRIPTOR *d;
    if (dir->VirtualAddress == 0) {
        return NULL;
    }
    for (d = (const IMAGE_IMPORT_DESCRIPTOR *)(base + dir->VirtualAddress); d->Name != 0; ++d) {
        const IMAGE_THUNK_DATA *names;
        const IMAGE_THUNK_DATA *slots;
        if (lstrcmpiA((const char *)(base + d->Name), "SDL2.dll") != 0 || d->OriginalFirstThunk == 0) {
            continue;
        }
        names = (const IMAGE_THUNK_DATA *)(base + d->OriginalFirstThunk);
        slots = (const IMAGE_THUNK_DATA *)(base + d->FirstThunk);
        for (; names->u1.AddressOfData != 0; ++names, ++slots) {
            if (!IMAGE_SNAP_BY_ORDINAL(names->u1.Ordinal) &&
                lstrcmpA((const char *)((const IMAGE_IMPORT_BY_NAME *)(base + names->u1.AddressOfData))->Name,
                         name) == 0) {
                return (sdl_get_mouse_state_t volatile *)&slots->u1.Function;
            }
        }
    }
    return NULL;
}

static int vv1_mouse(int *x, int *y) {
    sdl_get_mouse_state_t through_game;
    if (g_mouse_state == 0) {
        HMODULE sdl = GetModuleHandleA("SDL2.dll");   /* the game's own, already loaded */
        g_mouse = sdl ? (sdl_get_mouse_state_t)GetProcAddress(sdl, "SDL_GetMouseState") : NULL;
        g_mouse_import = vv1_game_import("SDL_GetMouseState");
        g_mouse_state = g_mouse ? 1 : -1;
    }
    if (g_mouse_state != 1) {
        return 0;
    }
    through_game = g_mouse_import != NULL ? *g_mouse_import : NULL;
    (through_game != NULL ? through_game : g_mouse)(x, y);
    return 1;
}

/* The engine's scaled cell draw (0x408AF0) step by step, with our own alpha.
   `renderer` is what the draw wrapper's first dword points at -- the ECX the
   inner routines receive.  (x, y) is the top-left of the UNSCALED cell; with
   the flag set, a scaled image is centred on that cell's centre, exactly as
   the portrait is placed. */
static void vv1_draw_cell(void *renderer, unsigned char *atlas, int x, int y,
                          int row, int col, int scale, float alpha) {
    int rect[4] = { 0, 0, 0, 0 };
    int flag = 1;
    int px = x, py = y;
    int visible = 0;
    int x1, y1, x2, y2;
    unsigned int alpha_bits, scale_bits;
    float scale_f;
    void *surface;
    void *sheet;
    int *prect = rect, *ppx = &px, *ppy = &py, *pflag = &flag;
    unsigned int f_cell = VV1_ADDR_CELL_RECT;
    unsigned int f_place = VV1_ADDR_PLACE_SCALED;
    unsigned int f_blit = VV1_ADDR_BLIT;
    if (renderer == NULL || atlas == NULL) {
        return;
    }
    scale_f = (float)scale * *VV1_SCALE_TO_FLOAT_PTR;
    memcpy(&alpha_bits, &alpha, 4);
    memcpy(&scale_bits, &scale_f, 4);
    __asm {
        mov  ecx, atlas
        push prect
        push row
        push col
        call f_cell            /* thiscall; ret 0xC */
        mov  ecx, renderer
        push pflag
        push scale
        push ppy
        push ppx
        push prect
        call f_place           /* thiscall; ret 0x14 */
        movzx eax, al
        mov  visible, eax
    }
    if (!visible) {
        return;
    }
    sheet = *(void **)(atlas + VV1_ATLAS_SHEET);
    if (sheet == NULL) {
        return;
    }
    surface = *(void **)sheet;
    if (surface == NULL) {
        return;
    }
    x1 = rect[0]; y1 = rect[1]; x2 = rect[2]; y2 = rect[3];
    __asm {
        mov  ecx, renderer
        push flag
        push scale_bits
        push alpha_bits
        push y2
        push x2
        push y1
        push x1
        push py
        push px
        push surface
        call f_blit            /* thiscall; ret 0x28 */
    }
}

/* The font the lower message bar's own label was built with (0x423173: the
   first dword of the resource singleton), so the text looks like the tips
   that appear there.  NULL falls back to the renderer's default. */
static void *vv1_message_bar_font(void) {
    unsigned char *resources = VV1_RESOURCES_PTR;
    return resources ? *(void **)resources : NULL;
}

static void vv1_draw_text_centred(void *wrapper, const char *text, int centre_x, int y) {
    void *font = vv1_message_bar_font();
    /* No local here may be named like a register: in inline asm "push cx" pushes
       the 16-bit CX register, misaligning the stack -- that was a crash. */
    unsigned int f_text = VV1_ADDR_TEXT_CENTRED;
    unsigned int colour = VV1_TEXT_COLOUR;
    if (wrapper == NULL || text == NULL) {
        return;
    }
    __asm {
        mov  ecx, wrapper
        push font              /* the message bar's font, or 0 for the default */
        push colour
        push y
        push centre_x
        push text
        call f_text            /* thiscall; ret 0x14 */
    }
}

/* The stock portrait draw (0x409410) with the stock seven arguments, so the
   child can be drawn again over the parents exactly as sub_437340 drew them. */
static void vv1_replay_draw(void *wrapper, void *atlas, int x, int y, int row, int col, int scale, int flag) {
    unsigned int f_draw = VV1_ADDR_SCALED_DRAW;
    if (wrapper == NULL || atlas == NULL) {
        return;
    }
    __asm {
        mov  ecx, wrapper
        push flag
        push scale
        push col
        push row
        push y
        push x
        push atlas
        call f_draw            /* thiscall; ret 0x1C */
    }
}

/* The sheet the child's head is drawn from again: the portrait's own sprite
   argument is the young sheet (Grey Hair at 55 swaps the sheet only for the
   draw that follows its read, which has already happened), so Grey Hair is
   asked which sheet that villager's head is drawn from -- the grey one under
   the Old look, or Auto from 55.  Without Grey Hair in the game the sprite is
   the one given.  Found once, at the first portrait drawn (VVFP Startup.dll
   loads every companion before the title screen). */
static void *vv1_head_sheet(void *gameobj, const void *rec, void *sprite) {
    static int state;             /* 0 = not tried, 1 = resolved, -1 = not in the game */
    static vv1_grey_hair_sheet_for_fn sheet_for;
    if (state == 0) {
        HMODULE dll = GetModuleHandleA(VV1_GREY_HAIR_DLL);
        sheet_for = dll ? (vv1_grey_hair_sheet_for_fn)GetProcAddress(dll, VV1_GREY_HAIR_SHEET_FOR) : NULL;
        state = sheet_for != NULL ? 1 : -1;
    }
    return state == 1 ? sheet_for(gameobj, rec, sprite) : sprite;
}

/* Skin Tones ("VVFP Skin Tones.dll", when its row is on): what is drawn here is not seen by its own draws, so
   it is asked for each sheet -- the child's own (VvfpSkinToneSheetFor: the tone's copy of the young or grey
   sheet), and each parent's (VvfpSkinToneParentSheet: the living parent of that name, or the departed one of
   that name and looks).  Without it, or for the game's own tone, the sheet given. */
typedef void *(__stdcall *vv1_skin_sheet_for_t)(int game, const void *record, void *sheet);
typedef void *(__stdcall *vv1_skin_parent_sheet_t)(int game, const char *name, int head, int body, void *sheet);

static void *vv1_skin_sheet(const void *rec, void *sheet) {
    HMODULE dll = GetModuleHandleA(VVFP_SKIN_TONES_DLL);
    vv1_skin_sheet_for_t f = dll ? (vv1_skin_sheet_for_t)(void *)GetProcAddress(dll, "VvfpSkinToneSheetFor") : NULL;
    return f != NULL && sheet != NULL ? f(1, rec, sheet) : sheet;
}

static void *vv1_skin_parent(const char *name, int head, int body, void *sheet) {
    HMODULE dll = GetModuleHandleA(VVFP_SKIN_TONES_DLL);
    vv1_skin_parent_sheet_t f = dll ? (vv1_skin_parent_sheet_t)(void *)GetProcAddress(dll, "VvfpSkinToneParentSheet")
                                    : NULL;
    return f != NULL && sheet != NULL && name != NULL && name[0] != '\0' ? f(1, name, head, body, sheet) : sheet;
}

/* sub_437340's body draw, recomputed from the record: children grow with
   age (scale 100 + 2*(age/7), frame +0x20 + 11, y 253), adults are fixed
   (scale 200, frame 11, y 233); x 120, flag 1; the atlas by gender. */
static void vv1_replay_body(void *wrapper, unsigned char *gameobj, const unsigned char *rec) {
    int age = *(const int *)(rec + VV1_AGE_OFFSET);
    int male = *(const int *)(rec + VV1_GENDER_OFFSET) == VV1_GENDER_MALE;
    void *atlas = vv1_skin_sheet(rec, *(void **)(gameobj + (male ? VV1_MALE_BODY_ATLAS : VV1_FEMALE_BODY_ATLAS)));
    int row = *(const int *)(rec + VV1_BODY_OFFSET);
    if (age < VV1_ADULT_AGE) {
        vv1_replay_draw(wrapper, atlas, 0x78, 0xFD, row, *(const int *)(rec + VV1_ANIM_OFFSET) + 0xB, 2 * (age / 7) + 100, 1);
    } else {
        vv1_replay_draw(wrapper, atlas, 0x78, 0xE9, row, 0xB, 0xC8, 1);
    }
}

/* One parent figure: body cell then head cell, faded, at its spot, in that parent's skin tone. */
static void vv1_draw_parent(void *renderer, unsigned char *gameobj, int male, const char *name,
                            int head_row, int body_row, int cx) {
    unsigned char *body_atlas = (unsigned char *)vv1_skin_parent(name, head_row, body_row,
        *(void **)(gameobj + (male ? VV1_MALE_BODY_ATLAS : VV1_FEMALE_BODY_ATLAS)));
    unsigned char *head_atlas = (unsigned char *)vv1_skin_parent(name, head_row, body_row,
        *(void **)(gameobj + (male ? VV1_MALE_HEAD_ATLAS : VV1_FEMALE_HEAD_ATLAS)));
    int x = cx - VV1_CELL_W / 2;
    int y = VV1_PARENT_CY - VV1_CELL_H / 2;
    vv1_draw_cell(renderer, body_atlas, x, y, body_row,
                  male ? VV1_FATHER_BODY_COL : VV1_MOTHER_BODY_COL, VV1_PARENT_SCALE, VV1_PARENT_ALPHA);
    vv1_draw_cell(renderer, head_atlas, x, y - VV1_HEAD_LIFT, head_row,
                  male ? VV1_FATHER_HEAD_COL : VV1_MOTHER_HEAD_COL, VV1_PARENT_SCALE, VV1_PARENT_ALPHA);
}

static int vv1_over(int mx, int my, int cx) {
    return mx >= cx - VV1_CELL_W / 2 && mx < cx + VV1_CELL_W / 2
        && my >= VV1_PARENT_CY - VV1_CELL_H / 2 && my < VV1_PARENT_CY + VV1_CELL_H / 2;
}

/* ---- exports (the game) ----------------------------------------------- */

/* From the parentage companion's VV1 conception handler: the live records
   array, the mother's record and the father's record the trampolines
   captured.  Returns 1 when stored and persisted. */
__declspec(dllexport) int __stdcall Vv1ParentageConceived(const void *records_pointer,
                                                          const void *mother_pointer,
                                                          const void *father_pointer) {
    const unsigned char *records = (const unsigned char *)records_pointer;
    int slot;
    if (records == NULL || records != vv1_records()) {
        return 0;                 /* a records array that is not the live one */
    }
    slot = vv1_parents_sync();
    if (!slot) {
        return 0;
    }
    if (vv1_stash(records, (const unsigned char *)mother_pointer,
                  (const unsigned char *)father_pointer) < 0) {
        return 0;
    }
    return vv1_parents_save(slot, records);
}

#define VV1_GOLDEN_FAMILY 0xC7    /* +0x36C of the Golden Child (the puzzle's 0x4242F3 push) */
#define VV1_BORN_GOLDEN   4       /* WriteParentageBirthLitter: "Born as: Golden Child" */
#define VV1_GOLDEN_AGE    100     /* the Golden Child is 5 years old (100 units) from birth, for life */
#define VV1_GOLDEN_WAIT_FRAMES 600   /* at most this many frames for the game to finish making it */
static int g_golden_child = -1;  /* the Golden Child whose Birth record is still to be written, -1 none */
static int g_golden_frames;

typedef int (__stdcall *vv1_give_last_name_t)(char *name, unsigned int room, int family);

/* The Golden Child is named with family 199, which has no last name; it
   takes the one its mother's children take: her +0x390 (what sub_43C350
   gives a first child), else her own family.  Only when Villagers Have Last
   Names is installed (its DLL answers), and only a one-word name. */
static void vv1_golden_last_name(unsigned char *child, const unsigned char *mother) {
    static int state;             /* 0 not tried, 1 resolved, -1 unavailable */
    static vv1_give_last_name_t give;
    char *name = (char *)(child + VV1_NAME_OFFSET);
    int family;
    if (state == 0) {
        HMODULE dll = GetModuleHandleA("VVFP Last Names.dll");
        give = dll ? (vv1_give_last_name_t)GetProcAddress(dll, "VvfpGiveLastName") : NULL;
        state = give ? 1 : -1;
    }
    if (state != 1 || memchr(name, '\0', VV1_NAME_CAPACITY) == NULL || strchr(name, ' ') != NULL) {
        return;
    }
    family = *(const int *)(mother + VV1_LEGACY_OFFSET);
    if (family < 1 || family > 50) {
        family = *(const int *)(mother + VV1_VARIANT_OFFSET);
    }
    give(name, VV1_NAME_CAPACITY, family);
}

typedef int (__stdcall *vv1_rule_last_name_t)(char *name, unsigned int room, const char *father,
                                               int father_head, int father_body, const char *mother,
                                               int mother_head, int mother_body, int slot);
typedef int (__stdcall *vv1_rule_last_name3_t)(char *name, unsigned int room, const char *father,
                                                int father_head, int father_body, const char *mother,
                                                int mother_head, int mother_body, int slot,
                                                const unsigned char *table, unsigned int stride, int slots,
                                                unsigned int active, unsigned int name_at, unsigned int capacity);

/* The last name the player's rule gives (Repair Saves & Logs' "Last names
   come from", and a parent's own rule; VVFP Last Names' VvfpRuleLastName3 --
   with the villager table, for "Random from the existing Village Names" --
   or, from a Last Names DLL of an earlier build, VvfpRuleLastName2),
   from the parents this birth recorded -- names and looks, as the Birth
   record shows them; a look not recorded (0) is unknown (-1) -- before
   anything is logged or kept under the child's name
   (the owner, 2026-10-08: babies named for their mother's family number,
   not by the rule -- "fix it").  The name the frame watch compares against
   follows it, so the change is no rename. */
/* A parent whose looks the entry did not record: the looks of the one living
   villager of that name and sex, when there is exactly one (else they stay
   unknown, -1, and the parent has no rule of their own). */
/* ...a parent whose sex changed since (native/shared/sex_change.h) is still that parent: with nobody of that name
   and the parent's place's sex living, the one living villager of that name and the other sex -- only when the
   slot's "Sex Changes" log names them. */
static void vv1_only_looks_in(const unsigned char *records, int slot, const char *parent, int male, int *head,
                              int *body) {
    static char log[VV_SEX_LOG_MAX];
    int i, pass, found = 0, h = -1, b = -1;
    if (records == NULL || parent[0] == '\0') {
        return;
    }
    for (pass = 0; pass < 2 && found == 0; ++pass) {
        if (pass == 1 && !(vv1_sex_log(slot, log, sizeof log) && vv_sex_log_names(log, parent))) {
            break;
        }
        for (i = 0; i < VV1_RECORD_COUNT; ++i) {
            const unsigned char *r = records + (size_t)i * VV1_RECORD_STRIDE;
            if (!r[VV1_OCCUPIED_OFFSET]
                || ((*(const int *)(r + VV1_GENDER_OFFSET) == VV1_GENDER_MALE) != male) != (pass == 1)
                || strncmp((const char *)(r + VV1_NAME_OFFSET), parent, VV1_NAME_CAPACITY) != 0) {
                continue;
            }
            ++found;
            h = *(const int *)(r + VV1_HEAD_OFFSET);
            b = *(const int *)(r + VV1_BODY_OFFSET);
        }
    }
    if (found == 1 && h >= 0 && b >= 0) {
        *head = h;
        *body = b;
    }
}

static void vv1_only_looks(const char *parent, int male, int *head, int *body) {
    vv1_only_looks_in(vv1_records(), vv1_slot(), parent, male, head, body);
}

static void vv1_rule_last_name(unsigned char *child, int c, int slot) {
    static int state;             /* 0 not tried, 1 resolved, -1 unavailable */
    static vv1_rule_last_name_t rule;
    static vv1_rule_last_name3_t rule3;
    char *name = (char *)(child + VV1_NAME_OFFSET);
    vv1_parent_entry *e;
    const unsigned char *records;
    int fh, fb, mh, mb;
    if (state == 0) {
        HMODULE dll = GetModuleHandleA("VVFP Last Names.dll");
        rule3 = dll ? (vv1_rule_last_name3_t)GetProcAddress(dll, "VvfpRuleLastName3") : NULL;
        rule = dll && rule3 == NULL ? (vv1_rule_last_name_t)GetProcAddress(dll, "VvfpRuleLastName2") : NULL;
        state = rule3 != NULL || rule != NULL ? 1 : -1;
    }
    if (state != 1 || memchr(name, '\0', VV1_NAME_CAPACITY) == NULL) {
        return;
    }
    e = &g_entries[c];
    e->father_name[VV1_NAME_CAPACITY - 1] = '\0';
    e->mother_name[VV1_NAME_CAPACITY - 1] = '\0';
    /* The entry keeps each look + 1, so a real head or body 0 is 1 there and
       0 means "not recorded" (an entry an earlier build wrote). */
    fh = e->father_head && e->father_body ? e->father_head - 1 : -1;
    fb = e->father_head && e->father_body ? e->father_body - 1 : -1;
    mh = e->mother_head && e->mother_body ? e->mother_head - 1 : -1;
    mb = e->mother_head && e->mother_body ? e->mother_body - 1 : -1;
    if (fh < 0) {
        vv1_only_looks(e->father_name, 1, &fh, &fb);
    }
    if (mh < 0) {
        vv1_only_looks(e->mother_name, 0, &mh, &mb);
    }
    records = vv1_records();
    if ((rule3 != NULL
         ? rule3(name, VV1_NAME_CAPACITY, e->father_name, fh, fb, e->mother_name, mh, mb, slot,
                 records, VV1_RECORD_STRIDE, VV1_RECORD_COUNT,
                 VV1_OCCUPIED_OFFSET, VV1_NAME_OFFSET, VV1_NAME_CAPACITY)
         : rule(name, VV1_NAME_CAPACITY, e->father_name, fh, fb, e->mother_name, mh, mb, slot))
        && g_have_prev) {
        memcpy(g_prev_name[c], name, VV1_NAME_CAPACITY);
    }
}

typedef int (__stdcall *vv1_number_new_name_t)(int game, unsigned char *child, const unsigned char *first,
                                               unsigned int stride, int slots, unsigned int active,
                                               unsigned int name, unsigned int capacity, int slot);

/* After the last name: a child whose full name a living villager already has
   is numbered at once ("VVFP Number Names.dll" VvfpNumberNewName, the
   village's "Number villagers who share a name automatically", on by default;
   the owner, 2026-10-20), before anything is logged or kept under its name.
   Loaded by its full path from the patcher's folder; without it nothing
   changes.  The name the frame watch compares against follows it, so the
   change is no rename. */
static void vv1_number_name(unsigned char *child, int c, int slot) {
    static int state;             /* 0 not tried, 1 resolved, -1 unavailable */
    static vv1_number_new_name_t number;
    unsigned char *records = vv1_records();
    if (state == 0) {
        HMODULE dll = vvfp_load_patcher_dll("VVFP Number Names.dll");
        number = dll ? (vv1_number_new_name_t)GetProcAddress(dll, "VvfpNumberNewName") : NULL;
        state = number ? 1 : -1;
    }
    if (state != 1 || records == NULL) {
        return;
    }
    if (number(1, child, records + VV1_RECORDS_OFFSET, VV1_RECORD_STRIDE, VV1_RECORD_COUNT, VV1_OCCUPIED_OFFSET,
               VV1_NAME_OFFSET, VV1_NAME_CAPACITY, slot)
        && g_have_prev) {
        memcpy(g_prev_name[c], child + VV1_NAME_OFFSET, VV1_NAME_CAPACITY);
    }
}

/* From the executable's birth hook, through the Origins companion's Vv1Born:
   the child (named) and the mother.  Records the parents, writes the birth
   to the parentage log at once, then persists.  Returns 1 when recorded. */
__declspec(dllexport) int __stdcall Vv1ParentageBorn(void *child_pointer, void *mother_pointer) {
    const unsigned char *records = vv1_records();
    int slot;
    int c;
    vv1_birth birth;
    if (records == NULL) {
        return 0;
    }
    slot = vv1_parents_sync();
    if (!slot) {
        return 0;
    }
    c = vv1_born(records, (const unsigned char *)child_pointer, (const unsigned char *)mother_pointer);
    if (c < 0) {
        return 0;
    }
    birth.child = c;
    birth.mother = (int)(((const unsigned char *)mother_pointer - records) / VV1_RECORD_STRIDE);
    if (*(const int *)((const unsigned char *)child_pointer + VV1_VARIANT_OFFSET) == VV1_GOLDEN_FAMILY) {
        /* The Golden Child (the puzzle's, 0x4242F8, or a golden-child
           mother's extra child): a birth, logged as one (the owner,
           2026-10-08: "THE GOLDEN CHILD SHOULD BE LISTED AS A BIRTH WITH
           THEIR PARENTS"), with the last name the mother's children take. */
        vv1_golden_last_name((unsigned char *)child_pointer, (const unsigned char *)mother_pointer);
        vv1_rule_last_name((unsigned char *)child_pointer, c, slot);
        vv1_number_name((unsigned char *)child_pointer, c, slot);
        /* Its Birth record is written from the tick once the game has made
           it the Golden Child -- 5 years old (100 units) for life, its skills
           and likes set -- not from the bare record the puzzle just created
           (the owner: parents, age, skills, likes and dislikes). */
        g_golden_child = c;
        g_golden_frames = 0;
        vv1_parents_save(slot, records);
        return 1;
    }
    {
        /* At the creation the mother's litter field is this delivery's: 2 or
           3 (0x43BC4E / 0x43BC8C), 0 for a single baby; the delivery clears
           it only after its last child (0x42F0C7). */
        int litter = *(const int *)((const unsigned char *)mother_pointer + VV1_LITTER_OFFSET);
        vv1_rule_last_name((unsigned char *)child_pointer, c, slot);
        vv1_number_name((unsigned char *)child_pointer, c, slot);
        vv1_log_birth(records, &birth, litter == 0 ? 1 : litter == 2 || litter == 3 ? litter : -1);
    }   /* the log first, before anything is flushed */
    vv1_parents_save(slot, records);
    return 1;
}

/* Per frame, from the Origins companion.  Returns 1 when a village is on
   screen and the table corresponds to it, 0 when nothing is known. */
/* A VILLAGER'S SEX CHANGED (native/shared/sex_change.h): `record` live (the new sex), `before` as it was.  They
   are the same villager: the roster's entry for their record takes the new sex (so the next look neither takes
   them for a departure and a newcomer nor drops their parents), the frame watch's snapshot too (a rename in the
   same frame is still a rename), and the file is written now.  1 when carried. */
static int vv1_sex_changed(int slot, const unsigned char *records, const unsigned char *r,
                           const unsigned char *before) {
    vv1_occupant was;
    static vv1_occupant now[VV1_RECORD_COUNT];
    size_t offset;
    int index;
    if (records == NULL || r == NULL || before == NULL || r < records) {
        return 0;
    }
    offset = (size_t)(r - records);
    if (offset % VV1_RECORD_STRIDE != 0 || offset / VV1_RECORD_STRIDE >= VV1_RECORD_COUNT) {
        return 0;
    }
    index = (int)(offset / VV1_RECORD_STRIDE);
    vv1_take_roster(records, now);
    was = now[index];
    was.gender = (*(const int *)(before + VV1_GENDER_OFFSET) == VV1_GENDER_MALE) ? 1 : 2;
    if (g_have_prev && g_prev_occupied[index]) {
        g_prev_gender[index] = *(const int *)(r + VV1_GENDER_OFFSET);
    }
    if (slot <= 0 || slot != g_loaded_slot || !vv1_same_occupant(&g_roster[index], &was)) {
        return 0;
    }
    g_roster[index].gender = now[index].gender;
    (void)vv1_parents_save(slot, records);
    return 1;
}

__declspec(dllexport) int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    return game == 1 ? vv1_sex_changed(slot, vv1_records(), (const unsigned char *)record,
                                       (const unsigned char *)before) : 0;
}

__declspec(dllexport) int __stdcall Vv1ParentageTick(void) {
    int slot = vv1_parents_sync();
    if (!slot) {
        return 0;
    }
    if (g_save_owed != slot) {
        g_save_owed = 0;          /* another village's table: nothing of this one is owed */
    }
    if (g_golden_child >= 0) {
        const unsigned char *gc = vv1_records() + (unsigned int)g_golden_child * VV1_RECORD_STRIDE;
        if (!gc[VV1_OCCUPIED_OFFSET] || *(const int *)(gc + VV1_VARIANT_OFFSET) != VV1_GOLDEN_FAMILY) {
            g_golden_child = -1;  /* no longer the Golden Child's record: nothing true to write */
        } else if (*(const int *)(gc + VV1_AGE_OFFSET) == VV1_GOLDEN_AGE
                   || ++g_golden_frames >= VV1_GOLDEN_WAIT_FRAMES) {
            vv1_birth birth;
            birth.child = g_golden_child;
            birth.mother = -1;
            vv1_log_birth(vv1_records(), &birth, VV1_BORN_GOLDEN);
            g_golden_child = -1;
        }
    }
    if (vv1_frame(vv1_records(), 1)) {
        /* A change made here -- a stash spent by the sweep above all -- is
           made once: if the file is locked at that moment, the old stash
           would come back on the next load.  So it stays owed, and the save
           is tried again a strike window later until it lands. */
        g_save_owed = vv1_parents_save(slot, vv1_records()) ? 0 : slot;
        g_save_wait = VV1_NEW_VILLAGE_STRIKES;
    } else if (g_save_owed && --g_save_wait <= 0) {
        g_save_owed = vv1_parents_save(slot, vv1_records()) ? 0 : slot;
        g_save_wait = VV1_NEW_VILLAGE_STRIKES;
    }
    return 1;
}

/* THE CROSS-CHECK (vv1_crosscheck.inc), for the Origins companion's check
   (native/shared/crosscheck_bridge.h): never asked during play -- applied on
   Repair Saves & Logs' go-ahead, or on Repair at the quit.

   Scan: -1 cannot tell yet (ask again later); 0 nothing to repair; 1 found
   something, with counts[0..5] = corrected, set to unknown (no Birth record),
   set to unknown (ambiguous), filled in, expecting mothers corrected, stale
   expected fathers cleared (villagers not expecting).  It only
   reads, except that a check that found nothing records that it ran.

   Apply: the player chose Repair.  1 done, 0 nothing could be changed (the
   next load asks again). */
static int g_xc_recorded;

__declspec(dllexport) int __stdcall Vv1ParentageCrossCheckScan(int *counts) {
    static vv1_xc_plan plan;
    int slot = vv1_parents_sync();
    int found;
    if (!slot) {
        return -1;
    }
#ifndef VVFP_TEST
    /* Not before the village has started (live, v1.35.66: the first village
       of a fresh save folder got a "Cross-Check - Save 5.dat" during its
       intro).  Until the Start / "?" scene sets the village's start time
       ([manager+0x9E1C], 0x41EC40) the game itself does not save the slot
       (0x41BF7D), its own slot field may still be unset and the stub's slot
       is the 5 its slot list read last; the founders are only the seeding's.
       Nothing can be told about this village yet: ask again later. */
    {
        const unsigned char *manager = VV1_VILLAGE_STATE_PTR;
        if (vv_game_save_slot(1) != slot || manager == NULL
            || *(const volatile unsigned int *)(manager + 0x9E1Cu) == 0u) {
            return -1;
        }
    }
#endif
    found = vv1_xc_scan(slot, vv1_records(), &plan);
    if (counts != NULL) {
        counts[0] = plan.corrected;
        counts[1] = plan.cleared;
        counts[2] = plan.ambiguous;
        counts[3] = plan.filled;
        counts[4] = plan.stashes;
        counts[5] = plan.stale;
    }
    g_xc_recorded = found == 1 ? plan.recorded : 0;
    return found;
}

/* How many Birth records the last scan found to write afterwards from the
   table (villagers with parents and no record at all in the log): apart from
   the six counts above, so a bridge that reads only those six is never
   handed a seventh. */
__declspec(dllexport) int __stdcall Vv1ParentageCrossCheckRecorded(void) {
    return g_xc_recorded;
}

__declspec(dllexport) int __stdcall Vv1ParentageCrossCheckApply(void) {
    int slot = vv1_parents_sync();
    if (!slot) {
        return 0;
    }
    return vv1_xc_apply(slot, vv1_records());
}

/* From the Origins companion's Details portrait hook, once per frame after
   the head is drawn: gameobj is the villager manager, record the villager on
   screen, draw_wrapper the ECX 0x409410 received, args its seven untouched
   arguments (replayed over the parents).  Returns 1 when a figure was drawn. */
__declspec(dllexport) int __stdcall Vv1ParentageDrawPortrait(void *gameobj, void *record,
                                                             void *draw_wrapper, const int *args) {
    unsigned char *g = (unsigned char *)gameobj;
    unsigned char *rec = (unsigned char *)record;
    size_t delta;
    int index;
    const vv1_parent_entry *e;
    void *renderer;
    int father_known, mother_known;
    int male_child;
    int mx = -1, my = -1;
    char text[16 + VV1_NAME_CAPACITY];
    if (g == NULL || rec == NULL || rec < g || draw_wrapper == NULL) {
        return 0;
    }
    delta = (size_t)(rec - g);
    if (delta % VV1_RECORD_STRIDE != 0) {
        return 0;
    }
    index = (int)(delta / VV1_RECORD_STRIDE);
    if (index < 0 || index >= VV1_RECORD_COUNT) {
        return 0;
    }
    if (!vv1_parents_sync()) {
        return 0;
    }
    if (*(const int *)(rec + VV1_AGE_OFFSET) >= VV1_PARENTS_UNTIL_YEARS * VV1_UNITS_PER_YEAR) {
        return 0;                 /* grown up: the parents step out of the frame */
    }
    e = &g_entries[index];
    father_known = e->father_head != 0 && e->father_body != 0;
    mother_known = e->mother_head != 0 && e->mother_body != 0;
    if (!father_known && !mother_known) {
        return 0;
    }
    renderer = *(void **)draw_wrapper;
    if (renderer == NULL) {
        return 0;
    }
    if (father_known) {
        vv1_draw_parent(renderer, g, 1, e->father_name, (int)e->father_head - 1, (int)e->father_body - 1,
                        VV1_FATHER_CX);
    }
    if (mother_known) {
        vv1_draw_parent(renderer, g, 0, e->mother_name, (int)e->mother_head - 1, (int)e->mother_body - 1,
                        VV1_MOTHER_CX);
    }
    /* The parents stand behind the child, as in the later games: the stock
       body and head are drawn again over them with the stock arguments (the
       head's are the seven the hook handed over untouched, from the sheet
       Grey Hair at 55 draws this child's head from; the parents' own small
       pictures stay young). */
    vv1_replay_body(draw_wrapper, g, rec);
    if (args != NULL) {
        vv1_replay_draw(draw_wrapper, vv1_skin_sheet(rec, vv1_head_sheet(g, rec, (void *)args[0])),
                        args[1], args[2], args[3], args[4], args[5], args[6]);
    }
    male_child = *(const int *)(rec + VV1_GENDER_OFFSET) == VV1_GENDER_MALE;
    if (vv1_mouse(&mx, &my)) {
#ifdef VV1_PROBE
        wsprintfA(text, "mouse %d,%d", mx, my);
        vv1_draw_text_centred(draw_wrapper, text, VV1_TEXT_CX, VV1_TEXT_Y - 22);
#endif
        const char *parent = NULL;
        if (father_known && vv1_over(mx, my, VV1_FATHER_CX) && e->father_name[0] != '\0') {
            parent = e->father_name;
        } else if (mother_known && vv1_over(mx, my, VV1_MOTHER_CX) && e->mother_name[0] != '\0') {
            parent = e->mother_name;
        }
        if (parent != NULL) {
            char filled[16 + VV1_NAME_CAPACITY + 64];
            const char *shown;
            const char *relation = male_child
                ? vvfp_tr("vvfp.parentage/vv1_parentage.Vv1ParentageDrawPortrait.s1", "Son", 32)
                : vvfp_tr("vvfp.parentage/vv1_parentage.Vv1ParentageDrawPortrait.s2", "Daughter", 32);
            wsprintfA(filled, "%s of %s", relation, parent);
            shown = vvfp_trf("vvfp.parentage/vv1_parentage.Vv1ParentageDrawPortrait.s0", "%s of %s", filled, text,
                             sizeof text);
            if (shown != text) {
                lstrcpynA(text, filled, sizeof text);
            }
            vv1_draw_text_centred(draw_wrapper, text, VV1_TEXT_CX, VV1_TEXT_Y);
        }
    }
    return 1;
}

/* Read access for the exporters: out[4] = father head, father body, mother
   head, mother body, each -1 when unknown.  Returns 1 when a village is
   identified and index is in range. */
__declspec(dllexport) int __stdcall Vv1ParentageQuery(int index, int *out) {
    if (out == NULL || index < 0 || index >= VV1_RECORD_COUNT || !vv1_parents_sync()) {
        return 0;
    }
    vv1_entry_out(index, out);
    return 1;
}

/* The parents' names, each into a caller buffer of `capacity` bytes (empty
   when unknown).  Returns 1 when a village is identified and index is in
   range. */
__declspec(dllexport) int __stdcall Vv1ParentageQueryNames(int index, char *father, char *mother,
                                                           int capacity) {
    if (father == NULL || mother == NULL || capacity < 1
        || index < 0 || index >= VV1_RECORD_COUNT || !vv1_parents_sync()) {
        return 0;
    }
    lstrcpynA(father, g_entries[index].father_name, capacity);
    lstrcpynA(mother, g_entries[index].mother_name, capacity);
    return 1;
}

/* The expected father of the child the villager in record `index` is
   carrying -- what VV2 to VV5 copy onto the mother at conception and A New
   Home keeps only in this sidecar's pregnancy stash -- for the Village
   Population log: out[0] head, out[1] body (-1 when unknown), and his name
   into a caller buffer of `capacity` bytes (empty when unknown, and for a
   villager who is not carrying).  The same father the birth will record
   (vv1_expected_father).  Returns 1 when a village is identified and index
   is in range. */
__declspec(dllexport) int __stdcall Vv1ParentageQueryExpectedFather(int index, int *out, char *name,
                                                                    int capacity) {
    const unsigned char *records = vv1_records();
    if (out == NULL || name == NULL || capacity < 1 || records == NULL
        || index < 0 || index >= VV1_RECORD_COUNT || !vv1_parents_sync()) {
        return 0;
    }
    vv1_expected_out(records, index, out, name, capacity);
    return 1;
}

/* The unborn baby's father, for the Story / Cheat Upgrades Custom Island
   Event -- what The Lost Children to New Believers do by rewriting the copy
   of the father on the mother.  A New Home keeps him only in this pregnancy
   stash, so the stash of the carrying villager in record `index` is
   rewritten: a NULL or empty name, or a look below 0, keeps that value.  The
   stash then counts as this session's conception (g_session_stash), so the
   birth takes him and not the Births log's earlier record; the caller writes
   the Conception record that names him.  Returns 1 when stored and
   persisted, 0 for a record that is empty or not carrying. */
static int vv1_set_stash(int index, const char *name, int head, int body) {
    vv1_parent_entry *e = &g_entries[index];
    if (head > VV1_APPEARANCE_MAX || body > VV1_APPEARANCE_MAX) {
        return 0;
    }
    if (name != NULL && name[0] != '\0') {
        lstrcpynA(e->stash_name, name, VV1_NAME_CAPACITY);
    }
    if (head >= 0) e->stash_head = vv1_plus_one(head);
    if (body >= 0) e->stash_body = vv1_plus_one(body);
    g_session_stash[index] = 1;
    g_idle[index] = 0;
    return 1;
}

__declspec(dllexport) int __stdcall Vv1ParentageSetExpectedFather(int index, const char *name,
                                                                  int head, int body) {
    const unsigned char *records = vv1_records();
    const unsigned char *mother;
    int slot;
    vv1_parent_entry before;
    unsigned char session_before, idle_before;
    if (records == NULL || index < 0 || index >= VV1_RECORD_COUNT) {
        return 0;
    }
    mother = records + (unsigned int)index * VV1_RECORD_STRIDE;
    if (!mother[VV1_OCCUPIED_OFFSET] || *(const int *)(mother + VV1_DUE_OFFSET) == 0) {
        return 0;
    }
    slot = vv1_parents_sync();
    if (!slot) {
        return 0;
    }
    before = g_entries[index];
    session_before = g_session_stash[index];
    idle_before = g_idle[index];
    if (!vv1_set_stash(index, name, head, body) || !vv1_parents_save(slot, records)) {
        /* Refused: the change must not show, nor reach a later save. */
        g_entries[index] = before;
        g_session_stash[index] = session_before;
        g_idle[index] = idle_before;
        return 0;
    }
    return 1;
}

/* The father stashed for the pregnancy of the mother in record `index`
   (A New Home keeps no father on the mother): his name into `father`
   (`capacity` bytes), his head and body (-1 each when unknown; 0 is a real
   value).  For "VVFP Cause of Death.dll"'s "Lost before birth" record, when
   a pregnant mother dies or disappears.  The same father the Birth would
   record and Vv1ParentageQueryExpectedFather reports (vv1_expected_father,
   which prefers the Births log's confirmed father to a stash that may have
   drifted), but without that query's "still carrying" gate: a mother being
   removed may no longer read as carrying.  Returns 1 when a father is held. */
__declspec(dllexport) int __stdcall Vv1ParentageQueryStash(int index, char *father, int capacity,
                                                           int *head, int *body) {
    const unsigned char *records = vv1_records();
    vv1_parent_entry found;
    if (father == NULL || capacity < 1 || head == NULL || body == NULL
        || index < 0 || index >= VV1_RECORD_COUNT || !vv1_parents_sync()) {
        return 0;
    }
    memset(&found, 0, sizeof(found));
    if (!vv1_expected_father(index, records != NULL ? records + (unsigned int)index * VV1_RECORD_STRIDE : NULL,
                             &found)) {
        return 0;
    }
    found.stash_name[VV1_NAME_CAPACITY - 1] = '\0';
    lstrcpynA(father, found.stash_name, capacity);
    *head = (int)found.stash_head - 1;
    *body = (int)found.stash_body - 1;
    return 1;
}

/* Write access for the Story / Cheat Upgrades Custom Island Event, the
   owner's "alter the parents' attributes" (A New Home keeps them only in
   this sidecar): the parents recorded for the villager in record `index`.
   An empty or NULL name, or an appearance below 0, leaves that value as it
   is; an appearance is 0..VV1_APPEARANCE_MAX; a head of -2 makes that
   parent unknown (the Custom Island Event's "Unknown").  The entry is the record's
   current occupant's (the roster is written with it), and the table is
   persisted like every other change.  Returns 1 when stored and persisted. */
__declspec(dllexport) int __stdcall Vv1ParentageSetParents(int index, const char *father,
                                                           int father_head, int father_body,
                                                           const char *mother,
                                                           int mother_head, int mother_body) {
    const unsigned char *records = vv1_records();
    int slot;
    vv1_parent_entry *e;
    vv1_parent_entry before;
    if (records == NULL || index < 0 || index >= VV1_RECORD_COUNT
        || !records[(unsigned int)index * VV1_RECORD_STRIDE + VV1_OCCUPIED_OFFSET]
        || father_head > VV1_APPEARANCE_MAX || father_body > VV1_APPEARANCE_MAX
        || mother_head > VV1_APPEARANCE_MAX || mother_body > VV1_APPEARANCE_MAX) {
        return 0;
    }
    slot = vv1_parents_sync();
    if (!slot) {
        return 0;
    }
    e = &g_entries[index];
    before = *e;
    /* A head of -2: that parent is "Unknown" -- name and looks cleared (a
       looks byte of 0 is unknown in this table's +1 encoding). */
    if (father_head == -2) {
        memset(e->father_name, 0, sizeof e->father_name);
        e->father_head = 0;
        e->father_body = 0;
        father = NULL;
        father_head = father_body = -1;
    }
    if (mother_head == -2) {
        memset(e->mother_name, 0, sizeof e->mother_name);
        e->mother_head = 0;
        e->mother_body = 0;
        mother = NULL;
        mother_head = mother_body = -1;
    }
    if (father != NULL && father[0] != '\0') {
        lstrcpynA(e->father_name, father, VV1_NAME_CAPACITY);
    }
    if (mother != NULL && mother[0] != '\0') {
        lstrcpynA(e->mother_name, mother, VV1_NAME_CAPACITY);
    }
    if (father_head >= 0) e->father_head = vv1_plus_one(father_head);
    if (father_body >= 0) e->father_body = vv1_plus_one(father_body);
    if (mother_head >= 0) e->mother_head = vv1_plus_one(mother_head);
    if (mother_body >= 0) e->mother_body = vv1_plus_one(mother_body);
    if (!vv1_parents_save(slot, records)) {
        /* Refused: the change must not show, nor reach a later save. */
        *e = before;
        return 0;
    }
    /* A villager the Custom Island Event has just made: the frame snapshot
       takes this slot's occupant now, as vv1_born does for a birth, so the
       per-frame inference does not see an unknown new occupant on the next
       frame and clear the parents just given (seen live, 2026-10-10: the
       entry was empty in the saved sidecar). */
    if (g_have_prev) {
        const unsigned char *child = records + (unsigned int)index * VV1_RECORD_STRIDE;
        g_prev_occupied[index] = child[VV1_OCCUPIED_OFFSET];
        g_prev_variant[index] = *(const int *)(child + VV1_VARIANT_OFFSET);
        memcpy(g_prev_name[index], child + VV1_NAME_OFFSET, VV1_NAME_CAPACITY);
        g_prev_gender[index] = *(const int *)(child + VV1_GENDER_OFFSET);
        g_prev_age[index] = *(const int *)(child + VV1_AGE_OFFSET);
    }
    return 1;
}

/* ---- exports (test seams: same logic, caller-supplied records, no files)
   TEST build only (VVFP_TEST, tests/test_dlls/): the shipped DLL exports
   none of the Vv1ParentageProbe* seams. */
#ifdef VVFP_TEST

__declspec(dllexport) int __stdcall Vv1ParentageProbeReset(void) {
    memset(g_entries, 0, sizeof(g_entries));
    vv1_departed_clear();
    g_have_prev = 0;
    g_birth_count = 0;
    return 1;
}

__declspec(dllexport) int __stdcall Vv1ParentageProbeConceive(const void *records,
                                                              const void *mother,
                                                              const void *father) {
    return vv1_stash((const unsigned char *)records, (const unsigned char *)mother,
                     (const unsigned char *)father);
}

/* Whether the conception capture counts as installed (1/0), or -1 to ask
   the parentage companion as the game does: the "Unknown" 0/0 fallback
   father applies only while it is. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeCaptureOn(int on) {
    g_test_capture = on;
    return 1;
}

/* How many name changes the per-frame inference has seen (and recorded as
   "Name changed") since the last call; the count is cleared. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeNameChanges(void) {
    int seen = g_name_changes;
    g_name_changes = 0;
    return seen;
}

/* What a load, a slot change or a repack does to the per-frame inference:
   the baseline is dropped (the table is kept), so the next frame only
   retakes it -- a delivery between the two is never seen as a change. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeDropBaseline(void) {
    g_have_prev = 0;
    return 1;
}

/* The load's compaction, without the file: every entry follows its villager
   to the record it holds now in `records` (vv1_follow_roster against the
   roster last bound), and a move drops the baseline as the sync does.
   Returns 1 when anyone moved. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeFollow(const void *records) {
    static vv1_occupant now[VV1_RECORD_COUNT];
    int moved;
    if (records == NULL) {
        return -1;
    }
    vv1_take_roster((const unsigned char *)records, now);
    moved = vv1_follow_roster(now);
    if (moved) {
        g_have_prev = 0;
    }
    return moved;
}

/* The exact birth without the log or the file. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeBorn(const void *records, const void *child,
                                                          const void *mother) {
    return vv1_born((const unsigned char *)records, (const unsigned char *)child,
                    (const unsigned char *)mother);
}

/* A whole frame without the log: infer, spend the stashes. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeTick(const void *records) {
    if (records == NULL) {
        return -1;
    }
    return vv1_frame((const unsigned char *)records, 0);
}

__declspec(dllexport) int __stdcall Vv1ParentageProbeEntry(int index, int *out) {
    if (out == NULL || index < 0 || index >= VV1_RECORD_COUNT) {
        return 0;
    }
    vv1_entry_out(index, out);
    return 1;
}

__declspec(dllexport) int __stdcall Vv1ParentageProbeNames(int index, char *father, char *mother,
                                                           int capacity) {
    if (father == NULL || mother == NULL || capacity < 1 || index < 0 || index >= VV1_RECORD_COUNT) {
        return 0;
    }
    lstrcpynA(father, g_entries[index].father_name, capacity);
    lstrcpynA(mother, g_entries[index].mother_name, capacity);
    return 1;
}

/* The expected father over a caller-supplied records array, without the
   game's globals or the file. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeExpected(const void *records, int index, int *out,
                                                              char *name, int capacity) {
    if (records == NULL || out == NULL || name == NULL || capacity < 1
        || index < 0 || index >= VV1_RECORD_COUNT) {
        return 0;
    }
    vv1_expected_out((const unsigned char *)records, index, out, name, capacity);
    return 1;
}

/* The Custom Island Event's unborn-father change, without the file. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeSetExpected(int index, const char *name, int head,
                                                                 int body) {
    if (index < 0 || index >= VV1_RECORD_COUNT) {
        return 0;
    }
    return vv1_set_stash(index, name, head, body);
}

/* The births the last probe tick saw: out[2*i] = child index, out[2*i+1] =
   mother index or -1.  Returns the count. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeBirths(int *out, int capacity) {
    int i;
    if (out == NULL) {
        return g_birth_count;
    }
    for (i = 0; i < g_birth_count && 2 * i + 1 < capacity; ++i) {
        out[2 * i] = g_births[i].child;
        out[2 * i + 1] = g_births[i].mother;
    }
    return g_birth_count;
}

/* The village identity, for the harness: the roster fingerprint of a records
   array (256 occupants into `out`), and the overlap verdict between a records
   array and a roster (1 same village, 0 another, -1 nothing to compare). */
__declspec(dllexport) int __stdcall Vv1ParentageProbeRoster(const void *records, void *out) {
    if (records == NULL || out == NULL) {
        return 0;
    }
    vv1_take_roster((const unsigned char *)records, (vv1_occupant *)out);
    return (int)sizeof(vv1_occupant);
}

/* The sync over a caller-supplied slot and array, so the harness can drive
   the strike window without the game's globals. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeSync(int slot, const void *records) {
    return vv1_parents_sync_core(slot, (const unsigned char *)records);
}

/* Bind the table to the array's occupants in memory -- what a save does
   minus the file -- so the harness can set up "the village this table
   belongs to" without touching disk. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeBind(const void *records) {
    vv1_take_roster((const unsigned char *)records, g_roster);
    return 1;
}

__declspec(dllexport) int __stdcall Vv1ParentageProbeOverlap(const void *records, const void *roster) {
    if (records == NULL || roster == NULL) {
        return -2;
    }
    return vv1_roster_overlap((const unsigned char *)records, (const vv1_occupant *)roster);
}

/* The sidecar entry size and header, so a test can check the file format
   without reading the source. */
__declspec(dllexport) int __stdcall Vv1ParentageProbeLayout(int *entry_bytes, int *entries,
                                                            unsigned int *magic) {
    if (entry_bytes) *entry_bytes = (int)sizeof(vv1_parent_entry);
    if (entries) *entries = VV1_RECORD_COUNT;
    if (magic) *magic = VV1_PARENTS_MAGIC;
    return 1;
}
#endif /* VVFP_TEST */

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
