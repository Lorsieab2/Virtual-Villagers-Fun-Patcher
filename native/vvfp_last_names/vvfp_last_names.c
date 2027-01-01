/* VVFP Last Names -- babies born in the village and the village's founders
   get a last name (all five games).

   Every Virtual Villagers game, from A New Home on, carries a third list of
   50 names beside its male and female first names -- the list Virtual
   Villagers 6 and 7 later used for villagers' last names.  Each game's
   naming routine copies that list into a buffer and never reads it.  The
   owner: a villager's last name is their family's (the family number 1-50
   the game already keeps on every villager, which a child inherits from its
   mother), given to new villagers only -- and (2026-10-07) "All
   newly-spawned villagers from events will default to no last name
   (because otherwise everyone will have the wrong last name)".  So a baby
   born in the village (a child of one of its mothers' deliveries) and a new
   village's founders get one; every stand-in or ghost the game makes and
   takes away again gets none.  A villager an island event brings, a cheat's
   or the Origins page's villager -- every other arrival -- gets a random one
   of the list (the owner, 2026-11-19: see ARRIVALS below).  New Believers'
   Heathens (the owner, 2026-11-08) get a random last name of their own: see
   HEATHENS below.

   WHERE THE GAMES NAME A VILLAGER, read from the stock executables:

     VV1  0x43B950  thiscall (villager array, index, char *out), ret 8.  The
          record is array + index * 0x3D8, its family at +0x36C (set by both
          callers before the call).  Called by the creator (0x43C68D) and the
          twin path (0x43CA23), each of which then copies `out` (a 28-byte
          local) into the record's 28-byte name at +0x370.
     VV2  0x44B710  the same, stride 0xE48C, family at +0x554; the callers
          (0x44CD36, 0x44D0B5) copy their 28-byte local into the 24-byte
          name at +0x564.
     VV3  0x45C670  thiscall (villager, family or -1), ret 4: the routine
     VV4  0x465DA0  rolls the name (and the family when it is given -1),
     VV5  0x46F680  stores the family at +0xC and writes the name at +0x10:
                    a 25-byte field, of which at most 24 bytes are written
                    here (the count New Believers' own villager copy uses;
                    data/mask_identity_adapters.json).

   The unused list each of those routines copies -- the one read here, from
   the running executable itself -- is pushed by the routine at VV1 0x43B9B1
   (0x481BA0), VV2 0x44B771 (0x48FB98), VV3 0x45C6DA (0x49DFF8), VV4
   0x465E21 (0x4AA930) and VV5 0x46F701 (0x4B8450).

   WHICH NAMING GETS A LAST NAME: the return addresses on the stack, read at
   fixed places, never searched for (the creators' locals are partly
   uninitialised and can hold return addresses left by earlier calls).  Each
   naming routine is called only from the two creators below (every E8 call
   over the whole .text; none through a pointer), and each creator from many
   places -- deliveries, island events, the new-village seeding, cheats --
   classified call by call in
   native/vvfp_cause_of_death/cod_arrival_sites.inc.  A naming gets a last
   name when the routine's own return address `from` is the call in that
   creator AND each listed slot -- a caller's return address at a fixed
   offset from the routine's entry esp, nearest first, each read only once
   the one before it has placed that frame -- holds one of its values.  The
   offsets are each frame's pushes from its entry to the call, by
   control-flow propagation over the stock code; they agree with the
   cause-of-death companion's hook depths plus the pushes from those hooks
   to the naming call.

     VV1  fresh creator 0x43C350 (from 0x43C692; its return at +0x4C):
            births 0x42EF64 the golden-child mother's extra child, 0x42EFD5
            every delivery's first child, 0x4242FD the Golden Child (a
            birth: it spends the mother's pregnancy; family 199, so no last
            name anyway); founders: the seeding in the new-village
            initialiser 0x41C000 (0x41C50E 0x41C54E 0x41C576 0x41C5B6
            0x41C5EB 0x41C613 0x41C648), whose own return at +0x98 is a new
            tribe in an empty slot (0x414020), the first tribe's naming
            (0x415491) or Start Over (0x41C7E5).  None: Barrel of Babies
            (0x427CA0), the crate (0x42B740), the Mysterious Face
            (0x419380), and the seeding the startup scan (0x41D26D) and the
            no-save-yet default (0x41D23A) make for a load to overwrite.
          copy creator 0x43C840 (from 0x43CA28; +0x3C): 0x42F026 twin,
            0x42F072 triplet -- its only callers.
     VV2  fresh creator 0x44C600 (from 0x44CD3B; +0x188): births 0x44F602,
            the birth wrapper 0x44F5C0, whose one caller is the delivery
            (0x43BE8E); founders: the world reset 0x424C80's eight seeding
            calls (0x4252F7 ... 0x42545D), its own return at +0x1D8 a new
            tribe (0x4150B0), the first tribe's naming (0x41AC11) or Start
            Over (0x425605).  None: the event wrapper 0x44F580 (0x44F5B0:
            Barrel of Babies, Old Friends, the Savage Child, the Strange
            Request, the Story upgrades' villagers) and the startup scan's
            and no-save-yet seeding (0x42641D, 0x4263F0).
          copy creator 0x44CEC0 (from 0x44D0BA; +0x3C): 0x43BEE4 twin,
            0x43BF30 triplet.  None: the Silver Mirror (0x4217FE).
     VV3  fresh init 0x456120 (from 0x4565AD): +0x158 0x45F1C9 (0x45F0B0),
            then +0x198 0x45FFD2 (0x45FF90, the delivery's first child; its
            one caller 0x4603B6) -- or the reset 0x427F70's eight seeding
            calls (0x428134 ... 0x4282E6), then +0x1E0 a new tribe
            (0x41B7E4), the first tribe's naming (0x41BA0F) or Start Over
            (0x4283F2): founders.  None: 0x45FF50 (0x45FF80: the canoe, the
            barrels, the Story upgrades' villagers) and the reset's seeding
            before a load (0x428428, 0x4285EA, 0x4285BD).
          copy init 0x4566E0 (from 0x4567D9): +0x18 0x45F2AB (0x45F1D0, the
            delivery's twins and triplets).  None: 0x45F2D0 (0x45F3A8: the
            Crystal of Reflections, the amber vial).
     VV4  fresh init 0x45EF10 (from 0x45F338): +0x15C 0x466302 (0x466270),
            then +0x19C 0x467D92 (0x467D50, the delivery's first child), or
            the founders: 0x43B929 (the adoption scene's founder candidates)
            and 0x420268 (the start-game balancing of the founders).  None:
            0x467D10 (0x467D40: the canoe, Barrel of Babies, the adoption
            scene's stand-in father, the F7 command) and 0x466370 (0x4663E5,
            the ghosts).
          copy init 0x45D9B0 (from 0x45DAA6 or 0x45DAE4): +0x14 0x466361
            (0x466310), then +0x20 0x4688F3 twin or 0x468996 triplet.
     VV5  fresh init 0x4681F0 (from 0x46863D): +0x15C 0x46FB6F (0x46FAD0),
            then +0x1A4 0x471EA2 (0x471E60, the delivery's first child), or
            the founders: 0x43E317 (the choose-your-founders screen) and
            0x425D48 (the village seeding's balancing replacements).  None:
            0x471E20 (0x471E50: Barrel O' Babies, Chutes Without Ladders,
            News From Another Tribe, a founder candidate's stand-in father)
            and Reanimate's stand-in (0x46FDE0).  The Heathens (the allocator
            0x46FB80: +0x15C 0x46FC28) get a random last name of their own
            instead (HEATHENS below).
          copy init 0x4687F0 (from 0x4688F9 or 0x468937): +0x18 0x46FDCE
            (0x46FD70, the delivery's twins and triplets).
   The Abandoned Infants (VV4, VV5) makes women pregnant; its babies are
   deliveries, so births.  The 256-villager build's delivery guards keep
   every one of these return addresses (they call through to the creators,
   "the creator returning here").

   WHAT THIS COMPANION DOES.  It detours each routine's first instruction
   (`sub esp, imm32`, six bytes) to a wrapper that runs the routine
   unchanged and then, for a birth or a founder only, reads the villager's family and,
   for a family of 1 to 50, appends " " and that family's last name (the
   list's name number family - 1) to the name the routine just wrote --
   only if the whole name fits where it is kept; for an arrival (ARRIVALS),
   " " and a last name of the list drawn at random.  Every pairing of the
   games' own lists fits with room to spare (the longest is 17 characters of
   23-27); the bound is kept because the lists are read from the executable
   at run time.  A family outside 1-50 (A New Home's Golden Child is family
   199) gets no last name.  Villagers who already have names keep them;
   nothing in a save changes shape: the last name is part of the name the
   game itself stores.

   INSTALLED by VvfpStartup(game, shipped), which "VVFP Startup.dll" calls as
   the game opens.  The routine's first six bytes, the list push and every
   `from` call (E8 to the routine) are verified first and the list must hold
   exactly 50 names; otherwise nothing is installed and the game names
   villagers as it always has.  New Believers also detours the villager
   table's load 0x46FA20 (its first six bytes, push ebx / push esi / push edi
   / lea edi, [ecx+0x48]) and verifies the Heathen allocator's call
   (0x46FC23, E8 to the fresh init): both sites are written, or neither
   (HEATHENS).  Repeated calls do nothing more. */
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include "../shared/exe_stem.h"   /* the save folder's name, cut as the engine cuts it */
#include <shlobj.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "../shared/per_save.h"          /* one folder per save */
#include "../shared/cp1252_letter.h"
#include "../shared/install_sites.h"     /* every site written, or none */
#include "../shared/villager_lookalike.h"  /* statues, ghosts and stand-ins are no villagers */
#include "../shared/vv5_villager_table.h"  /* New Believers' table, stock or 256 */
#include "../shared/patcher_files.h"     /* the Parentage Export companion, by its full path */
#include "../shared/villager_rekey.h"    /* the owners' VvfpVillagersRenamed (HEATHENS) */
#include "../shared/sex_change.h"       /* a sex change keeps the villager's own rule (VvfpVillagerSexChanged) */

#define GAMES 5
#define FAMILIES 50
#define LONGEST_LAST 31

struct game_site {
    unsigned int routine;          /* the naming routine */
    unsigned char prologue[6];     /* its first instruction, sub esp, imm32 */
    unsigned int list_push;        /* the routine's push of the unused list */
    unsigned int list;             /* the list itself */
    unsigned int stride;           /* VV1/VV2: villager record size; else 0 */
    unsigned int family;           /* the family field (record / villager) */
    unsigned int name;             /* VV3-VV5: the name field; else 0 */
    unsigned int room;             /* bytes the finished name may take, with its NUL */
};

static const struct game_site SITES[GAMES + 1] = {
    { 0 },
    { 0x43B950u, { 0x81, 0xEC, 0xC4, 0x06, 0x00, 0x00 }, 0x43B9B1u, 0x481BA0u, 0x3D8u, 0x36Cu, 0, 0x1C },
    { 0x44B710u, { 0x81, 0xEC, 0x24, 0x08, 0x00, 0x00 }, 0x44B771u, 0x48FB98u, 0xE48Cu, 0x554u, 0, 0x18 },
    { 0x45C670u, { 0x81, 0xEC, 0x24, 0x07, 0x00, 0x00 }, 0x45C6DAu, 0x49DFF8u, 0, 0xCu, 0x10u, 0x18 },
    { 0x465DA0u, { 0x81, 0xEC, 0x9C, 0x09, 0x00, 0x00 }, 0x465E21u, 0x4AA930u, 0, 0xCu, 0x10u, 0x18 },
    { 0x46F680u, { 0x81, 0xEC, 0x9C, 0x09, 0x00, 0x00 }, 0x46F701u, 0x4B8450u, 0, 0xCu, 0x10u, 0x18 },
};

/* A naming that gets a last name (see WHICH NAMING GETS A LAST NAME above):
   `from`, then each slot, nearest first, holding one of its values. */
#define PATH_SLOTS 3
#define SLOT_VALUES 9
struct slot_test {
    unsigned int offset;                    /* from the routine's entry esp; 0 ends the path */
    unsigned int values[SLOT_VALUES];       /* a caller's return address; 0 ends the list */
};
struct named_path {
    unsigned int from;                      /* the routine's return address: the creator's call */
    struct slot_test slots[PATH_SLOTS];
};

#define VV1_SEEDING { 0x41C50Eu, 0x41C54Eu, 0x41C576u, 0x41C5B6u, 0x41C5EBu, 0x41C613u, 0x41C648u }
static const struct named_path NAMED_VV1[] = {
    { 0x43C692u, { { 0x4Cu, { 0x42EF64u, 0x42EFD5u, 0x4242FDu } } } },
    { 0x43C692u, { { 0x4Cu, VV1_SEEDING }, { 0x98u, { 0x414020u, 0x415491u, 0x41C7E5u } } } },
    { 0x43CA28u, { { 0x3Cu, { 0x42F026u, 0x42F072u } } } },
    { 0 },
};
#define VV2_SEEDING { 0x4252F7u, 0x42534Cu, 0x425380u, 0x4253B1u, 0x4253E2u, 0x425413u, 0x425439u, 0x42545Du }
static const struct named_path NAMED_VV2[] = {
    { 0x44CD3Bu, { { 0x188u, { 0x44F602u } } } },
    { 0x44CD3Bu, { { 0x188u, VV2_SEEDING }, { 0x1D8u, { 0x4150B0u, 0x41AC11u, 0x425605u } } } },
    { 0x44D0BAu, { { 0x3Cu, { 0x43BEE4u, 0x43BF30u } } } },
    { 0 },
};
#define VV3_SEEDING { 0x428134u, 0x428188u, 0x4281BCu, 0x4281E3u, 0x428215u, 0x428253u, 0x428296u, 0x4282E6u }
static const struct named_path NAMED_VV3[] = {
    { 0x4565ADu, { { 0x158u, { 0x45F1C9u } }, { 0x198u, { 0x45FFD2u } } } },
    { 0x4565ADu, { { 0x158u, { 0x45F1C9u } }, { 0x198u, VV3_SEEDING },
                   { 0x1E0u, { 0x41B7E4u, 0x41BA0Fu, 0x4283F2u } } } },
    { 0x4567D9u, { { 0x18u, { 0x45F2ABu } } } },
    { 0 },
};
static const struct named_path NAMED_VV4[] = {
    { 0x45F338u, { { 0x15Cu, { 0x466302u } }, { 0x19Cu, { 0x467D92u, 0x43B929u, 0x420268u } } } },
    { 0x45DAA6u, { { 0x14u, { 0x466361u } }, { 0x20u, { 0x4688F3u, 0x468996u } } } },
    { 0x45DAE4u, { { 0x14u, { 0x466361u } }, { 0x20u, { 0x4688F3u, 0x468996u } } } },
    { 0 },
};
static const struct named_path NAMED_VV5[] = {
    { 0x46863Du, { { 0x15Cu, { 0x46FB6Fu } }, { 0x1A4u, { 0x471EA2u, 0x43E317u, 0x425D48u } } } },
    { 0x4688F9u, { { 0x18u, { 0x46FDCEu } } } },
    { 0x468937u, { { 0x18u, { 0x46FDCEu } } } },
    { 0 },
};
static const struct named_path *const NAMED[GAMES + 1] = {
    NULL, NAMED_VV1, NAMED_VV2, NAMED_VV3, NAMED_VV4, NAMED_VV5,
};

/* ARRIVALS (the owner, 2026-11-19: "would be nice if strangers/villagers
   without a last name spawned in with a last name ... the last name for
   newcomers can be random. i don't care if they share last names with the
   village or not").  Every other naming -- not a birth or a founder (NAMED),
   not a Heathen (HEATHENS) and not one of the records below -- is a villager
   arriving: an island event's newcomer, a barrel's babies, a canoe, Old
   Friends, a copy (the Silver Mirror, the Crystal of Reflections, the amber
   vial), the Origins purchase, the F7 command, and every villager the Story /
   Cheat Upgrades and the Custom Island Events make (their calls come from
   their own code, on no path of the game's).  The routine has just written a
   one-word first name; the arrival gets " " and a last name drawn at random
   from the game's list, every name that fits equally likely (drawn_last_name,
   the draw "Random last name from the list" makes) -- shared with the village
   or not.  A name the routine left with more than one word is kept as it is.
   An event that writes a name of its own afterwards (a Custom Island Event's
   named villager, The Lost Children's "Biggles") replaces this one, as it
   replaced the game's first name.

   The records the game makes and takes away again get none (the same
   records as native/vvfp_cause_of_death/cod_arrival_sites.inc's
   MARK_TEMPORARY, at the naming routine's entry: each offset there is the
   creator hook's plus the pushes between that hook and the naming call): the
   seeding the startup scan and the no-save-yet default make for a load to
   overwrite (every game but The Tree of Life and New Believers), The Lost
   Children's Strange Request stranger, The Tree of Life's ghosts and adoption
   stand-in father, New Believers' founder candidate's stand-in father and
   Reanimate's stand-in. */
static const struct named_path TEMPORARY_VV1[] = {
    { 0x43C692u, { { 0x4Cu, VV1_SEEDING }, { 0x98u, { 0x41D23Au, 0x41D26Du } } } },
    { 0 },
};
static const struct named_path TEMPORARY_VV2[] = {
    { 0x44CD3Bu, { { 0x188u, VV2_SEEDING }, { 0x1D8u, { 0x4263F0u, 0x42641Du } } } },
    { 0x44CD3Bu, { { 0x188u, { 0x44F5B0u } }, { 0x1C4u, { 0x41F963u } } } },
    { 0 },
};
static const struct named_path TEMPORARY_VV3[] = {
    { 0x4565ADu, { { 0x158u, { 0x45F1C9u } }, { 0x198u, VV3_SEEDING },
                   { 0x1E0u, { 0x428428u, 0x4285EAu, 0x4285BDu } } } },
    { 0 },
};
static const struct named_path TEMPORARY_VV4[] = {
    { 0x45F338u, { { 0x15Cu, { 0x4663E5u } } } },
    { 0x45F338u, { { 0x15Cu, { 0x466302u } }, { 0x19Cu, { 0x467D40u } }, { 0x1D8u, { 0x43B965u } } } },
    { 0 },
};
static const struct named_path TEMPORARY_VV5[] = {
    { 0x46863Du, { { 0x15Cu, { 0x46FE5Cu } } } },
    { 0x46863Du, { { 0x15Cu, { 0x46FB6Fu } }, { 0x1A4u, { 0x471E50u } }, { 0x1E0u, { 0x43E353u } } } },
    { 0 },
};
static const struct named_path *const TEMPORARY[GAMES + 1] = {
    NULL, TEMPORARY_VV1, TEMPORARY_VV2, TEMPORARY_VV3, TEMPORARY_VV4, TEMPORARY_VV5,
};

static int g_game;                                   /* the installed game */
static char g_last[FAMILIES][LONGEST_LAST + 1];      /* the list, by family - 1 */
static unsigned char *g_trampoline;                  /* the routine's own first instruction, then back */
static int install_state;                            /* 0 not tried, 1 installed, -1 refused */

/* Appends " " and family's last name to name (room bytes, NUL included). */
static void give_last_name(char *name, unsigned int room, int family) {
    size_t have, add;
    if (family < 1 || family > FAMILIES) {
        return;
    }
    have = strlen(name);
    add = strlen(g_last[family - 1]);
    if (have + 1 + add + 1 > room) {
        return;
    }
    name[have] = ' ';
    memcpy(name + have + 1, g_last[family - 1], add + 1);
}

/* A New Home's Golden Child is made by its puzzle with family 199, so the
   naming above gives it no last name -- but it is a birth: the owner,
   2026-10-08, "the Golden Child is an exception ... They should take the
   mother or father's last name".  The parentage companion, which knows the
   mother at that birth (the exe's Golden Child splice), asks here for the
   family her children take; nothing is given when the companion is not
   installed (the patch is off) or the family is outside 1-50. */
__declspec(dllexport) int __stdcall VvfpGiveLastName(char *name, unsigned int room, int family) {
    size_t before;
    if (install_state != 1 || name == NULL || family < 1 || family > FAMILIES) {
        return 0;
    }
    before = strlen(name);
    give_last_name(name, room, family);
    return strlen(name) != before;
}

/* THE PLAYER'S RULE AT A BIRTH (the owner, 2026-10-08: babies born after
   "From the father" was chosen were named Tamikai and Wikimak -- their
   mothers' family numbers' names -- not their fathers' last names: "fix
   it").  Repair Saves & Logs keeps the village's rule in
   <save folder>\Virtual Villagers Fun Patcher Data\Last Names\
   Virtual Villagers <game> Last Names - Save <slot>.dat (src/vv_last_names.py
   write_record): a "VVFP LAST NAMES v1 game=<game>" line, then "rule\t<rule>"
   and "whole\t<name>" lines among others.  With "father", "mother" or
   "random" the child takes that parent's last name as the name carries it --
   its last word after the first, a trailing Roman numeral passed over, none
   for a one-word name or one the player said is a single first name.  "father"
   and "mother" never give the other parent's (the owner, 2026-10-14): when the
   parent the rule names is known but has no last name, the child has none
   (the family's is the mother's).  "random" gives the other parent's when one
   has none.  Otherwise, with no name to give, the family's (above) stays;
   exactly as inherited() in src/vv_last_names.py gives it.
   With "list" or "each", nothing changes.  Without the file, or without a
   rule in it, the rule is "father" (DEFAULT_RULE), the one Repair Saves &
   Logs shows for such a village (src/vv_last_names.py DEFAULT_RULE): the
   owner, 2026-10-14, "vv3-5 and the other games still have the last-names bug
   when new children are born" -- their test villages had no file, so every
   baby kept its mother's family's name (Watu Wanjiko, son of Keiau Chinaka;
   Tufi Sirikit, whose parents are Chinaka and Awanata).  The same holds for a
   birth whose village cannot be told yet (the game's own simulation of a new
   village before its first save: slot_of_parents finds no save).

   EACH VILLAGER'S OWN RULE (the owner, 2026-10-09: "so certain villagers can
   pass their last name with different rules from the rest of the village").
   The same file may hold, for a living villager, a line
   "villager\t<name>\t<head>\t<body>\t<M|F>\t<rule>" (rule "father", "mother",
   "random" or "list"; the name in UTF-8): the rule for that villager's
   children.  "list" (the owner, v1.35.79: "Random last name from the list")
   gives the child a last name drawn at random from the game's own list of
   50 (g_last, the list the family names come from): every one of the 50
   equally likely, one fresh draw for each child -- a twin's and a triplet's
   too (random_below) -- among the names that fit the name field.  An
   earlier build's reader takes "list" for no rule of the parent's (its
   own_line_of wants six letters), so the village's rule applies there.
   The villager is the parent whose name, head, body and sex at the birth are
   all of those -- as the child's record (or A New Home's parentage entry)
   names the parent, so a father who died before the birth is still found.
   Repair Saves & Logs refuses a line for two living villagers who share all
   four.  At a birth (decide; the owner, 2026-10-31: "a villager's own rule
   ALWAYS overrides the village-wide rule"): one parent with a rule of their
   own -- theirs; both with the same -- that one; both, disagreeing -- a fair
   coin for each child (random_below(2)) picks the father's or the mother's
   own rule, never the village's; neither -- the village's.  A parent whose
   looks are not known has no rule of their own.  A reader that does not know
   these lines (an earlier build) skips them.  Through v1.35.85 disagreeing
   parents fell back to the village's rule.

   "Random from the existing Village Names" (the owner, 2026-10-31), the
   record keyword "village", both as the village's rule ("rule\tvillage") and
   as a villager's own: a last name drawn at random -- a fresh draw for each
   child, every eligible name equally likely -- among the last names the
   village has EVER used: the record's "used\t<last name>" lines (Repair Saves
   & Logs writes every last name the save and the logs know of any villager of
   this village, living or dead, and only ever adds to them), the last names
   of the villagers in the game's villager table at the birth (VvfpRuleLastName3
   is handed the table, so a name that appeared since the last Repair counts;
   never the newborn's own record, which still holds its mother's family name,
   nor a statue, ghost or stand-in, nor -- New Believers -- a Heathen: theirs
   is no village name until they convert), and the parents' own.  Only names whose
   "<first> <last>" fits the name field.  Each such birth adds to the record
   the names it saw that its "used" lines lack (persist_used), so a name stays
   ever used after its last bearer is gone, between Repairs too.  With none (a village whose record
   has no "used" lines and whose villagers have no last names yet), the draw is
   from the game's own list instead, as "list" does.  An earlier build's
   reader skips "used" lines; it takes "rule\tvillage" for no rule (it wants
   six letters: so "From the father", DEFAULT_RULE) and a villager's own
   "village" for no own rule. */
#define RULE_FILE_MAX 65536
#define DEFAULT_RULE 'f'
static char g_rule_file[RULE_FILE_MAX + 1];

static int is_numeral(const char *word, size_t n) {
    size_t i;
    if (n == 0) {
        return 0;
    }
    for (i = 0; i < n; ++i) {
        if (word[i] == '\0' || strchr("IVXLCDM", word[i]) == NULL) {
            return 0;
        }
    }
    return 1;
}

/* "<My Documents>\LDW\<exe name>": the game's save folder, as every companion
   finds it.  0 when it cannot be named. */
static int save_folder(char *out, size_t size) {
    char docs[MAX_PATH], exe[MAX_PATH];
    char *base;
    if (!SHGetSpecialFolderPathA(NULL, docs, CSIDL_PERSONAL, FALSE)
        || GetModuleFileNameA(NULL, exe, MAX_PATH) == 0) {
        return 0;
    }
    exe[MAX_PATH - 1] = '\0';
    base = vv_exe_stem_a(exe);   /* the engine's cut: the first dot (exe_stem.h) */
    if (_snprintf(out, size, "%s\\LDW\\%s", docs, base) <= 0) {
        return 0;
    }
    out[size - 1] = '\0';
    return 1;
}

/* The village's rule ("father", "mother", "random", "village"; "" for none or anything
   else) and the file, kept in g_rule_file for the "whole" and "villager"
   lines.  0 when there is no file of this game to use. */
static DWORD g_rule_size;                /* the bytes read; RULE_FILE_MAX: perhaps not all */

/* The slot's record: "<save folder>\Virtual Villagers Fun Patcher Data\Last
   Names\Virtual Villagers <game> Last Names - Save <slot>.dat". */
static int record_path(int slot, char *path, size_t size) {
    char folder[MAX_PATH];
    if (slot < 1 || slot > 9 || g_game < 1 || !save_folder(folder, sizeof folder)) {
        return 0;
    }
    if (_snprintf(path, size, "%s\\Virtual Villagers Fun Patcher Data\\Last Names\\"
                  "Virtual Villagers %d Last Names - Save %d.dat", folder, g_game, slot) <= 0) {
        return 0;
    }
    path[size - 1] = '\0';
    /* In the save's own "Virtual Villagers Fun Patcher\Save <slot>\Data\Last Names\" now, unless the
       record is still in the older layout's folder (native/shared/per_save.h). */
    (void)vv_ps_route_a(path, (size < MAX_PATH ? (int)size : MAX_PATH) - 16, 0);
    return 1;
}

static int read_record(int slot, char *rule, size_t rule_size) {
    char path[MAX_PATH * 2];
    char header[48];
    char *line;
    HANDLE h;
    DWORD got = 0;
    rule[0] = '\0';
    g_rule_size = 0;
    g_rule_file[0] = '\0';
    if (!record_path(slot, path, sizeof path)) {
        return 0;
    }
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!ReadFile(h, g_rule_file, RULE_FILE_MAX, &got, NULL)) {
        got = 0;
    }
    CloseHandle(h);
    g_rule_file[got] = '\0';
    g_rule_size = got;
    _snprintf(header, sizeof header, "VVFP LAST NAMES v1 game=%d", g_game);
    header[sizeof header - 1] = '\0';
    if (strncmp(g_rule_file, header, strlen(header)) != 0
        || (g_rule_file[strlen(header)] != '\n' && g_rule_file[strlen(header)] != '\r')) {
        return 0;
    }
    for (line = g_rule_file; line != NULL; line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        if (strncmp(line, "rule\t", 5) == 0) {
            const char *v = line + 5;
            size_t n = strcspn(v, "\r\n");
            if ((n == 6 && strncmp(v, "father", 6) == 0) || (n == 6 && strncmp(v, "mother", 6) == 0)
                || (n == 6 && strncmp(v, "random", 6) == 0) || (n == 7 && strncmp(v, "village", 7) == 0)) {
                if (n + 1 > rule_size) {
                    return 0;
                }
                memcpy(rule, v, n);
                rule[n] = '\0';
            }
        }
    }
    return 1;
}

/* Whether the record read last keeps "Random from list" or "Choose from list"
   ("rule\tlist", "rule\teach"): the rules where a baby's last name is not a
   parent's, so nothing changes.  Without those or a parent's rule, a birth
   uses DEFAULT_RULE. */
static int names_a_rule(void) {
    const char *line;
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        if (strncmp(line, "rule\t", 5) == 0 && strcspn(line + 5, "\r\n") == 4
            && (strncmp(line + 5, "list", 4) == 0 || strncmp(line + 5, "each", 4) == 0)) {
            return 1;
        }
    }
    return 0;
}

/* The village's rule, as above; 0 when there is none to use. */
static int read_rule(int slot, char *rule, size_t rule_size) {
    return read_record(slot, rule, rule_size) && rule[0] != '\0';
}

/* `n` bytes of UTF-8 (the file's) as the games' Windows-1252, into out[size];
   0 for a character it has not, or a name too long. */
static int latin1_of(const char *text, size_t n, char *out, size_t size) {
    size_t i, k = 0;
    for (i = 0; i < n; ++i) {
        unsigned char c = (unsigned char)text[i];
        if (k + 1 >= size) {
            return 0;
        }
        if (c < 0x80) {
            out[k++] = (char)c;
        } else if ((c == 0xC2 || c == 0xC3) && i + 1 < n && ((unsigned char)text[i + 1] & 0xC0) == 0x80) {
            out[k++] = (char)(((c & 0x03) << 6) | ((unsigned char)text[i + 1] & 0x3F));
            ++i;
        } else {                         /* S with caron, OE, a curly quote ...: bytes 0x80-0x9F */
            size_t more = (c & 0xE0) == 0xC0 ? 1 : (c & 0xF0) == 0xE0 ? 2 : 0;
            unsigned int cp = more == 1 ? c & 0x1Fu : c & 0x0Fu;
            if (more == 0 || i + more >= n) {
                return 0;
            }
            for (; more > 0; --more) {
                c = (unsigned char)text[++i];
                if ((c & 0xC0) != 0x80) {
                    return 0;
                }
                cp = (cp << 6) | (c & 0x3Fu);
            }
            c = cp > 0xFF ? vv_cp1252_letter(cp) : 0;
            if (c == 0) {
                return 0;
            }
            out[k++] = (char)c;
        }
    }
    out[k] = '\0';
    return 1;
}

/* A whole decimal number of `n` bytes (a leading '-' allowed) into *value. */
static int number_of(const char *text, size_t n, int *value) {
    size_t i = 0;
    long v = 0;
    int minus = 0;
    if (n > 0 && text[0] == '-') {
        minus = 1;
        i = 1;
    }
    if (i == n || n - i > 9) {
        return 0;
    }
    for (; i < n; ++i) {
        if (text[i] < '0' || text[i] > '9') {
            return 0;
        }
        v = v * 10 + (text[i] - '0');
    }
    *value = minus ? (int)-v : (int)v;
    return 1;
}

/* One "villager" line (from `line` to its end): its name, head, body, sex
   ('M' / 'F') and rule ('f', 'm', 'r', 'l', 'v'), and where the head and body are, for
   a re-key.  0 for any other line, or a malformed one. */
struct own_line {
    char name[LONGEST_LAST + 1];
    int head, body;
    char sex, rule;
    const char *looks;            /* the head field's first byte */
    const char *looks_end;        /* the tab after the body field */
};

static int own_line_of(const char *line, struct own_line *o) {
    const char *field[5];
    size_t len[5], end = strcspn(line, "\r\n");
    const char *p = line + 9, *stop = line + end;
    int k;
    if (strncmp(line, "villager\t", 9) != 0 || end < 9) {
        return 0;
    }
    for (k = 0; k < 5; ++k) {           /* name, head, body, sex, rule */
        const char *tab = (const char *)memchr(p, '\t', (size_t)(stop - p));
        field[k] = p;
        len[k] = (size_t)((k < 4 ? (tab ? tab : stop) : stop) - p);
        if (k < 4) {
            if (tab == NULL) {
                break;
            }
            p = tab + 1;
        }
    }
    if (k < 5 || memchr(field[4], '\t', len[4]) != NULL
        || !latin1_of(field[0], len[0], o->name, sizeof o->name)
        || !number_of(field[1], len[1], &o->head) || !number_of(field[2], len[2], &o->body)
        || len[3] != 1 || (field[3][0] != 'M' && field[3][0] != 'F')
        || (len[4] != 6 && len[4] != 4 && len[4] != 7)) {
        return 0;
    }
    if (len[4] == 7) {
        if (strncmp(field[4], "village", 7) != 0) {
            return 0;
        }
        o->rule = 'v';
    } else if (len[4] == 4) {
        if (strncmp(field[4], "list", 4) != 0) {
            return 0;
        }
        o->rule = 'l';
    } else if (strncmp(field[4], "father", 6) == 0) {
        o->rule = 'f';
    } else if (strncmp(field[4], "mother", 6) == 0) {
        o->rule = 'm';
    } else if (strncmp(field[4], "random", 6) == 0) {
        o->rule = 'r';
    } else {
        return 0;
    }
    o->sex = field[3][0];
    o->looks = field[1];
    o->looks_end = field[2] + len[2];
    return 1;
}

/* The rule of the parent `name` with these looks and sex ('M' / 'F') from
   the record's "villager" lines: 'f', 'm', 'r', 'l' or 'v'; 0 for none -- no line, the
   looks unknown (negative; a head or body 0 is a real look), or two lines for
   the same villager that disagree. */
static char own_rule_lines(const char *name, int head, int body, char sex, int *lines) {
    const char *line;
    char found = 0;
    *lines = 0;
    if (name == NULL || name[0] == '\0' || head < 0 || body < 0) {
        return 0;
    }
    for (line = g_rule_file; line != NULL; line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        struct own_line o;
        if (!own_line_of(line, &o) || strcmp(o.name, name) != 0 || o.head != head || o.body != body
            || o.sex != sex) {
            continue;
        }
        ++*lines;
        if (found != 0 && found != o.rule) {
            found = -1;
        } else if (found != -1) {
            found = o.rule;
        }
    }
    return found == -1 ? 0 : found;
}

static char own_rule(const char *name, int head, int body, char sex) {
    int lines;
    return own_rule_lines(name, head, body, sex, &lines);
}

/* The slot's "Sex Changes" log (native/shared/sex_change.h), NUL-terminated in log[cap]: found as this
   companion finds its own record (record_path: the save's own folder, or the older layout's), so a harness's
   folder is the log's too.  0 when there is none. */
static int read_sex_log(int slot, char *log, DWORD cap) {
    char folder[MAX_PATH], path[MAX_PATH * 2];
    HANDLE h;
    DWORD got = 0;
    log[0] = '\0';
    if (slot < 1 || slot > 9 || cap < 2 || !save_folder(folder, sizeof folder)
        || _snprintf(path, sizeof path, "%s\\Virtual Villagers Fun Patcher Data\\Sex Changes\\"
                     "Sex Changes - Save %d.txt", folder, slot) <= 0) {
        return 0;
    }
    path[sizeof path - 1] = '\0';
    (void)vv_ps_route_a(path, MAX_PATH - 16, 0);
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

/* A PARENT's own rule (the father's or the mother's slot, recorded at conception): the line of the slot's sex
   -- or, when there is none and the slot's "Sex Changes" log (native/shared/sex_change.h) names the parent,
   their line of the other sex: a father whose sex changed since is still the father, and his own rule still
   applies.  A parent the log does not name is never taken for a villager of the other sex. */
static char parent_rule(const char *name, int head, int body, char sex, int slot) {
    static char log[VV_SEX_LOG_MAX];
    int lines, others;
    char found = own_rule_lines(name, head, body, sex, &lines);
    char other = lines == 0 ? own_rule_lines(name, head, body, sex == 'M' ? 'F' : 'M', &others) : 0;
    /* The log is read only when there is a line of the other sex to take. */
    if (other != 0 && slot > 0 && read_sex_log(slot, log, sizeof log) && vv_sex_log_names(log, name)) {
        found = other;
    }
    return found;
}
/* RANDOM DRAWS (the owner, v1.35.79: "make sure random last names are truly
   random").  One generator for the whole game session: SplitMix64, seeded
   once from the performance counter, the tick count, the process and thread
   ids and a stack address, then stepped on every draw -- never re-seeded, so
   two children born in the same tick (twins, triplets) each get a draw of
   their own.  random_below(n) is uniform over 0 .. n-1 with no modulo bias
   (draws in the uneven top of the 32-bit range are thrown back).  Before
   v1.35.79 the 50:50 rule took (GetTickCount() ^ the name's address) & 1:
   the name's address is always even in every game (the records are aligned
   and the name's offset in them is even), so it was the tick count's parity
   alone, the same for every child of one delivery. */
static uint64_t g_random;
static int g_random_seeded;

static uint32_t next_random(void) {
    uint64_t z;
    if (!g_random_seeded) {
        LARGE_INTEGER counter;
        counter.QuadPart = 0;
        (void)QueryPerformanceCounter(&counter);
        g_random = (uint64_t)counter.QuadPart ^ ((uint64_t)GetTickCount() << 32)
                   ^ ((uint64_t)GetCurrentProcessId() << 16) ^ ((uint64_t)GetCurrentThreadId() << 40)
                   ^ (uint64_t)(uintptr_t)&counter;
        g_random_seeded = 1;
    }
    g_random += 0x9E3779B97F4A7C15ull;
    z = g_random;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return (uint32_t)((z ^ (z >> 31)) >> 32);
}

static unsigned int random_below(unsigned int n) {
    uint32_t limit, r;
    if (n <= 1) {
        return 0;
    }
    limit = 0xFFFFFFFFu - (0xFFFFFFFFu % n);     /* a whole number of n's below it */
    do {
        r = next_random();
    } while (r >= limit);
    return r % n;
}

/* CUSTOM STUFF (the owner, 2026-11-19: "custom stuff = additions that should
   be treated like normal game additions, no special treatment").  When
   "VVFP Custom Names.dll" is in the game (the loader starts it after this
   companion), the player's own names join the game's:
     * FIRST NAMES: right after the naming routine, before any last name is
       added, VvfpCustomFirstName may give one of the player's first names for
       the villager's sex instead of the game's pick -- every name, the game's
       and the player's, equally likely (vvfp_custom_names.c);
     * LAST NAMES: the player's last names are added to the game's list of 50
       wherever this companion DRAWS a last name -- "Random last name from the
       list" (drawn_last_name, and "village" with no names yet), New Believers'
       four Heathen family names (heathen_families), and a new village's
       founders (founder_last_name): every name of the list and the player's
       equally likely.  A birth's last name comes from its parents by the rule,
       as before; the family number's name stays the fallback.
   Without the companion (or with empty lists) nothing here changes.  The
   companion is found by its module name only (a file left in the folder that
   this build does not ship is never loaded by the loader, so never found). */
typedef int (__stdcall *custom_first_fn)(char *name, unsigned int room, int female);
typedef int (__stdcall *custom_count_fn)(void);
typedef const char *(__stdcall *custom_last_fn)(int index);
#define CUSTOM_LAST_MAX 1000
#define POOL_MAX (FAMILIES + CUSTOM_LAST_MAX)

static custom_first_fn g_custom_first;
static custom_count_fn g_custom_count;
static custom_last_fn g_custom_last;
static int g_custom_found;

static void find_custom_names(void) {
    HMODULE module;
    if (g_custom_found) {
        return;
    }
    module = GetModuleHandleA("VVFP Custom Names.dll");
    if (module == NULL) {
        return;                                     /* looked for again next time: it may start later */
    }
    g_custom_first = (custom_first_fn)(void *)GetProcAddress(module, "VvfpCustomFirstName");
    g_custom_count = (custom_count_fn)(void *)GetProcAddress(module, "VvfpCustomLastNameCount");
    g_custom_last = (custom_last_fn)(void *)GetProcAddress(module, "VvfpCustomLastName");
    if (g_custom_count == NULL || g_custom_last == NULL) {
        g_custom_count = NULL;
        g_custom_last = NULL;
    }
    g_custom_found = 1;
}

/* The draw pool: the game's 50 (by family - 1), then the player's last names. */
static int pool_size(void) {
    int extra;
    find_custom_names();
    extra = g_custom_count != NULL ? g_custom_count() : 0;
    if (extra < 0) {
        extra = 0;
    }
    return FAMILIES + (extra < CUSTOM_LAST_MAX ? extra : CUSTOM_LAST_MAX);
}

static const char *pool_name(int i) {
    const char *name;
    if (i < FAMILIES) {
        return g_last[i];
    }
    name = g_custom_last != NULL ? g_custom_last(i - FAMILIES) : NULL;
    return name != NULL && strlen(name) <= LONGEST_LAST && strchr(name, ' ') == NULL ? name : "";
}

/* The villager's first name, drawn by the player's list too (see CUSTOM STUFF). */
static void custom_first_name(char *name, unsigned int room, int female) {
    find_custom_names();
    if (g_custom_first != NULL) {
        (void)g_custom_first(name, room, female);
    }
}

/* "list": a last name of the game's own list (and the player's), drawn at
   random among the ones whose "<first> <last>" fits `room` (every one does in
   the stock games); "" when none does. */
static const char *drawn_last_name(size_t first_len, unsigned int room) {
    static int fits[POOL_MAX];
    int count = 0, i, size = pool_size();
    for (i = 0; i < size; ++i) {
        const char *name = pool_name(i);
        if (name[0] != '\0' && first_len + 1 + strlen(name) + 1 <= room) {
            fits[count++] = i;
        }
    }
    return count == 0 ? "" : pool_name(fits[random_below((unsigned int)count)]);
}

/* A new village's founder: the family's own name, or -- with the player's C
   last names -- one of those with chance C / (50 + C), each equally likely,
   so every name is 1 in (50 + C) as the family number is 1 in 50.  One that
   would not fit leaves the family's. */
static void founder_last_name(char *name, unsigned int room, int family) {
    int size = pool_size();
    unsigned int pick;
    if (size > FAMILIES) {
        pick = random_below((unsigned int)size);
        if (pick >= FAMILIES) {
            const char *last = pool_name((int)pick);
            size_t have = strlen(name), add = strlen(last);
            if (add > 0 && have + 1 + add + 1 <= room) {
                name[have] = ' ';
                memcpy(name + have + 1, last, add + 1);
                return;
            }
        }
    }
    give_last_name(name, room, family);
}

/* The rule a birth uses (the owner, 2026-10-09 and 2026-10-31): one parent's
   own; both parents' when they agree; when they disagree, a fair coin for
   this child picks the father's or the mother's own -- an own rule always
   beats the village's; the village's only when neither parent has one (0:
   none). */
static char decide(char father_rule, char mother_rule, char village) {
    if (father_rule != 0 && mother_rule != 0) {
        return father_rule == mother_rule ? father_rule : random_below(2) ? father_rule : mother_rule;
    }
    return father_rule != 0 ? father_rule : mother_rule != 0 ? mother_rule : village;
}

/* "village" (Random from the existing Village Names): the last names the
   village has ever used, gathered at each birth that needs them (see EACH
   VILLAGER'S OWN RULE above). */
#define USED_MAX 1024
#define TABLE_NAME_MAX 64
static char g_used[USED_MAX][LONGEST_LAST + 1];
static int g_used_count;

static void add_used(const char *last) {
    int i;
    if (last == NULL || last[0] == '\0' || strlen(last) > LONGEST_LAST || strchr(last, ' ') != NULL
        || g_used_count >= USED_MAX) {
        return;
    }
    for (i = 0; i < g_used_count; ++i) {
        if (strcmp(g_used[i], last) == 0) {
            return;
        }
    }
    memcpy(g_used[g_used_count], last, strlen(last) + 1);
    ++g_used_count;
}

static int readable(const void *at, size_t size);
static void carried_last(const char *name, char *out);

/* The record's "used\t<last name>" lines (UTF-8, the game's Latin-1 here). */
static void used_of_record(void) {
    const char *line;
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        char last[LONGEST_LAST + 1];
        size_t n;
        if (strncmp(line, "used\t", 5) != 0) {
            continue;
        }
        n = strcspn(line + 5, "\r\n");
        if (n > 0 && memchr(line + 5, '\t', n) == NULL && latin1_of(line + 5, n, last, sizeof last)) {
            add_used(last);
        }
    }
}

/* The last names of the villagers in the game's table (`first`: `slots`
   records of `stride` bytes, each with its active byte at `active` and its
   name of `capacity` bytes at `name_at`), never the newborn's (`child_name`)
   nor a statue, ghost or stand-in.  A table that does not read whole is
   passed over.  New Believers' Heathens only with `heathens` (the owner,
   2026-11-08: a Heathen's last name is no village name while they are a
   Heathen; once converted it is one like any other). */
#define NB_STRIDE 0x2F44u               /* New Believers' villager record */
#define NB_FACTION 0x1CECu              /* u8, non-zero: a Heathen */
static void table_lasts(const unsigned char *first, unsigned int stride, int slots, unsigned int active,
                        unsigned int name_at, unsigned int capacity, const char *child_name, int heathens) {
    int i;
    if (first == NULL || stride == 0 || slots <= 0 || slots > 4096 || capacity == 0 || capacity >= TABLE_NAME_MAX
        || name_at + capacity > stride || active >= stride || !readable(first, (size_t)slots * stride)) {
        return;
    }
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = first + (size_t)i * stride;
        char whole[TABLE_NAME_MAX], last[LONGEST_LAST + 1];
        if (r[active] != 1 || vv_lookalike(stride, r) || (const char *)(r + name_at) == child_name
            || (!heathens && g_game == 5 && stride == NB_STRIDE && r[NB_FACTION] != 0)) {
            continue;
        }
        memcpy(whole, r + name_at, capacity);
        whole[capacity] = '\0';
        carried_last(whole, last);
        add_used(last);
    }
}

static void used_of_table(const unsigned char *first, unsigned int stride, int slots, unsigned int active,
                          unsigned int name_at, unsigned int capacity, const char *child_name) {
    table_lasts(first, stride, slots, active, name_at, capacity, child_name, 0);
}

/* New Believers: whether a living Heathen in the table is called `who` (a
   parent's name at a birth -- the Heathen Mommy's: hers is no village name). */
static int heathen_in_table(const unsigned char *first, unsigned int stride, int slots, unsigned int active,
                            unsigned int name_at, unsigned int capacity, const char *who) {
    size_t n;
    int i;
    if (g_game != 5 || stride != NB_STRIDE || who == NULL || first == NULL || slots <= 0 || slots > 4096
        || capacity >= TABLE_NAME_MAX || name_at + capacity > stride || active >= stride
        || (n = strlen(who)) == 0 || n + 1 > capacity || !readable(first, (size_t)slots * stride)) {
        return 0;
    }
    for (i = 0; i < slots; ++i) {
        const unsigned char *r = first + (size_t)i * stride;
        if (r[active] == 1 && r[NB_FACTION] != 0 && !vv_lookalike(stride, r) && memcmp(r + name_at, who, n + 1) == 0) {
            return 1;
        }
    }
    return 0;
}

/* The last names this birth saw that the record's "used" lines do not hold
   yet (g_used[from ...]) added to the slot's record as "used\t<last name>"
   lines (UTF-8, as Repair writes them), so a surname that first appeared after
   the last Repair -- an arrival's, say -- stays "ever used" once its last
   bearer is gone (Codex, PR #661).  Only lines are added: the record read at
   this birth (g_rule_file, read_record) is written back byte for byte with
   the new lines after it, through a temporary file swapped in whole, as
   VvfpRelookLastName writes.  Never for a slot that cannot be told (`slot`
   0), a record not read whole, or a record that would pass RULE_FILE_MAX; a
   name with a byte Repair would not keep (a control byte, '%') is not
   written.  Returns the lines added. */
static int persist_used(int slot, int from) {
    static char out[RULE_FILE_MAX + 1];
    char path[MAX_PATH * 2], temporary[MAX_PATH * 2 + 16];
    size_t used;
    int i, added = 0;
    HANDLE h;
    DWORD wrote = 0;
    if (slot < 1 || from >= g_used_count || g_rule_size == 0 || g_rule_size >= RULE_FILE_MAX
        || !record_path(slot, path, sizeof path)) {
        return 0;
    }
    memcpy(out, g_rule_file, g_rule_size);
    used = g_rule_size;
    if (out[used - 1] != '\n') {
        out[used++] = '\n';
    }
    for (i = from; i < g_used_count; ++i) {
        const unsigned char *p = (const unsigned char *)g_used[i];
        char line[5 + 2 * LONGEST_LAST + 2];
        size_t k = 0;
        int ok = strlen(g_used[i]) <= 25;      /* Repair keeps names of at most 25 characters */
        memcpy(line, "used\t", 5);
        k = 5;
        for (; *p != '\0' && ok; ++p) {
            if (*p < 0x20 || *p == 0x7F || *p == '%' || (*p >= 0x80 && *p < 0xA0)) {
                ok = 0;
            } else if (*p < 0x80) {
                line[k++] = (char)*p;
            } else {
                line[k++] = (char)(0xC0 | (*p >> 6));
                line[k++] = (char)(0x80 | (*p & 0x3F));
            }
        }
        if (!ok) {
            continue;
        }
        line[k++] = '\n';
        if (used + k >= RULE_FILE_MAX) {
            break;                              /* the size cap: what does not fit waits for Repair */
        }
        memcpy(out + used, line, k);
        used += k;
        ++added;
    }
    if (added == 0 || _snprintf(temporary, sizeof temporary, "%s.used-tmp", path) <= 0) {
        return 0;
    }
    temporary[sizeof temporary - 1] = '\0';
    h = CreateFileA(temporary, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!WriteFile(h, out, (DWORD)used, &wrote, NULL) || wrote != used || !FlushFileBuffers(h)) {
        CloseHandle(h);
        DeleteFileA(temporary);
        return 0;
    }
    CloseHandle(h);
    if (!MoveFileExA(temporary, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileA(temporary);
        return 0;
    }
    return added;
}

/* One of the ever-used last names that fits after a first name of
   `first_len` bytes in `room`, every one equally likely; the game's list's
   draw (drawn_last_name) when none does. */
static const char *drawn_village_name(size_t first_len, unsigned int room) {
    int fits[USED_MAX], count = 0, i;
    for (i = 0; i < g_used_count; ++i) {
        if (first_len + 1 + strlen(g_used[i]) + 1 <= room) {
            fits[count++] = i;
        }
    }
    return count == 0 ? drawn_last_name(first_len, room) : g_used[fits[random_below((unsigned int)count)]];
}

/* Each game's slot saves: "<stem><slot>.ldw" in the save folder (the checker's
   SAVE_STEMS). */
static const char *const SAVE_STEMS[GAMES + 1] = {
    NULL, "Virtual Villagers", "Virtual Villagers - The Lost Children",
    "Virtual Villagers - The Secret City", "Virtual Villagers - The Tree of Life",
    "Virtual Villagers - New Believers",
};
#define SAVE_MAX (16u * 1024u * 1024u)

/* Whether `data` holds `name` as a whole name field: the bytes, then a NUL,
   after a NUL or at the start. */
static int holds_name(const unsigned char *data, DWORD size, const char *name) {
    size_t n = strlen(name);
    DWORD i;
    if (n == 0 || n + 1 > size) {
        return 0;
    }
    for (i = 0; i + n < size; ++i) {
        if (data[i + n] == 0 && memcmp(data + i, name, n) == 0 && (i == 0 || data[i - 1] == 0)) {
            return 1;
        }
    }
    return 0;
}

/* The village's slot when the caller cannot know it -- a birth in the catch-up
   as a village loads, before its first save names it (the live test,
   2026-10-08): the one slot save holding both parents' names, else, when
   several do, the first of them when they all keep the same rule.  0 when no
   slot can be told.  `only` (may be NULL): 1 when exactly one slot matched.
   With copies of one village in several slots the rule can still be read, but
   nothing may be written: the record could be another village's. */
static int slot_of_parents(const char *father, const char *mother, int *only) {
    char folder[MAX_PATH], path[MAX_PATH * 2], rule[8], first_rule[8];
    unsigned char *data;
    int slot, found = 0, matched = 0;
    if (only != NULL) {
        *only = 0;
    }
    if (g_game < 1 || g_game > GAMES || !save_folder(folder, sizeof folder)
        || ((father == NULL || father[0] == '\0') && (mother == NULL || mother[0] == '\0'))) {
        return 0;
    }
    data = (unsigned char *)VirtualAlloc(NULL, SAVE_MAX, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (data == NULL) {
        return 0;
    }
    first_rule[0] = '\0';
    for (slot = 1; slot <= 5; ++slot) {
        HANDLE h;
        DWORD got = 0;
        if (_snprintf(path, sizeof path, "%s\\%s%d.ldw", folder, SAVE_STEMS[g_game], slot) <= 0) {
            continue;
        }
        path[sizeof path - 1] = '\0';
        h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                        FILE_ATTRIBUTE_NORMAL, NULL);
        if (h == INVALID_HANDLE_VALUE) {
            continue;
        }
        if (!ReadFile(h, data, SAVE_MAX, &got, NULL)) {
            got = 0;
        }
        CloseHandle(h);
        if ((father != NULL && father[0] != '\0' && !holds_name(data, got, father))
            || (mother != NULL && mother[0] != '\0' && !holds_name(data, got, mother))) {
            continue;
        }
        ++matched;
        if (!read_rule(slot, rule, sizeof rule)) {
            rule[0] = '\0';
        }
        if (found == 0) {
            found = slot;
            memcpy(first_rule, rule, sizeof rule);
        } else if (strcmp(rule, first_rule) != 0) {
            found = -1;                     /* two villages, two rules: no telling */
        }
    }
    VirtualFree(data, 0, MEM_RELEASE);
    if (only != NULL) {
        *only = matched == 1;
    }
    return found > 0 ? found : 0;
}

/* Whether the record file says `base` (n bytes) is one first name. */
static int is_whole(const char *base, size_t n) {
    const char *line;
    for (line = g_rule_file; line != NULL; line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        char whole[64];                     /* the file is UTF-8, the name the game's Windows-1252 */
        if (strncmp(line, "whole\t", 6) == 0
            && latin1_of(line + 6, strcspn(line + 6, "\r\n"), whole, sizeof whole)
            && strlen(whole) == n && memcmp(whole, base, n) == 0) {
            return 1;
        }
    }
    return 0;
}

/* The last name `name` carries (split_name's own fallback): its last word that
   is not a numeral, never its first; "" for none.  `out` holds LONGEST_LAST. */
static void carried_last(const char *name, char *out) {
    char words[8][LONGEST_LAST + 1];
    int count = 0, k;
    const char *p = name;
    size_t base_len;
    out[0] = '\0';
    if (name == NULL) {
        return;
    }
    while (*p != '\0' && count < 8) {
        size_t n = strcspn(p, " ");
        if (n == 0 || n > LONGEST_LAST) {
            return;                         /* two spaces, or a word no name has */
        }
        memcpy(words[count], p, n);
        words[count][n] = '\0';
        ++count;
        p += n;
        if (*p == ' ') {
            ++p;
        }
    }
    if (*p != '\0') {
        return;
    }
    k = count - 1;
    while (k > 0 && is_numeral(words[k], strlen(words[k]))) {
        --k;
    }
    if (k < 1) {
        return;
    }
    base_len = 0;
    {
        int i;
        for (i = 0; i <= k; ++i) {
            base_len += strlen(words[i]) + (i ? 1 : 0);
        }
    }
    if (is_whole(name, base_len)) {
        return;
    }
    memcpy(out, words[k], strlen(words[k]) + 1);
}

/* From the parentage companions at a birth, before its Birth record is
   written: the child's name (its first name, and the family's last name this
   DLL gave it) made its first name and the last name the player's rule gives
   (above).  `father` / `mother`: the parents' names as the game holds them
   (NULL or "" unknown), with each one's head and body as the child's record
   (A New Home: the parentage entry) keeps them (negative: unknown) -- what
   tells which villager's own rule is theirs.  `slot`: the village's save
   slot, or 0 when the caller cannot know it yet (slot_of_parents).  `table`
   etc.: the game's villager table at the birth, for "village" (used_of_table;
   NULL: the record's names and the parents' only).  Returns 1 when the name
   changed. */
static void families_flush_pending(void);

static int rule_last_name(char *name, unsigned int room,
                          const char *father, int father_head, int father_body,
                          const char *mother, int mother_head, int mother_body, int slot,
                          const unsigned char *table, unsigned int stride, int slots, unsigned int active,
                          unsigned int name_at, unsigned int capacity) {
    char rule[8], dad[LONGEST_LAST + 1], mum[LONGEST_LAST + 1], first[LONGEST_LAST + 1];
    const char *last;
    char use;
    int own_record = 1;                     /* whether `slot`'s record is surely this village's */
    size_t n;
    if (install_state == 1 && room > SITES[g_game].room) {
        room = SITES[g_game].room;          /* the caller's field may be a byte longer than a name can safely be */
    }
    if (install_state != 1 || name == NULL || room < 2 || memchr(name, '\0', room) == NULL) {
        return 0;
    }
    families_flush_pending();               /* New Believers' Heathen families, once the slot is known */
    if (slot <= 0) {
        slot = slot_of_parents(father, mother, &own_record);
    }
    if (!read_record(slot, rule, sizeof rule)) {
        rule[0] = '\0';                     /* no record of this village (yet): no lines of it either */
        g_rule_file[0] = '\0';
        g_rule_size = 0;                    /* nothing of it to add to (persist_used) */
    }
    if (rule[0] == '\0' && !names_a_rule()) {
        rule[0] = DEFAULT_RULE;             /* no rule chosen: the one Repair shows (the owner, 2026-10-14) */
    }
    use = decide(parent_rule(father, father_head, father_body, 'M', slot),
                 parent_rule(mother, mother_head, mother_body, 'F', slot), rule[0]);
    if (use == 0) {
        return 0;                           /* no rule decides: the family's stays */
    }
    n = strcspn(name, " ");
    if (n == 0 || n > LONGEST_LAST) {
        return 0;
    }
    memcpy(first, name, n);
    first[n] = '\0';
    carried_last(father, dad);
    carried_last(mother, mum);
    if (use == 'f') {                       /* the father's only, never the mother's (the owner, 2026-10-14) */
        last = dad;
    } else if (use == 'm') {                /* the mother's only, never the father's */
        last = mum;
    } else if (use == 'l') {                /* "Random last name from the list": a fresh draw */
        last = drawn_last_name(n, room);
    } else if (use == 'v') {                /* "Random from the existing Village Names": a fresh draw */
        int recorded;
        g_used_count = 0;
        used_of_record();
        recorded = g_used_count;
        used_of_table(table, stride, slots, active, name_at, capacity, name);
        if (!heathen_in_table(table, stride, slots, active, name_at, capacity, father)) {
            add_used(dad);
        }
        if (!heathen_in_table(table, stride, slots, active, name_at, capacity, mother)) {
            add_used(mum);                  /* (the Heathen Mommy's: no village name) */
        }
        last = drawn_village_name(n, room);
        if (last[0] != '\0' && n + 1 + strlen(last) + 1 <= room) {
            add_used(last);                 /* a draw from the game's list (none used fits) is used now too */
        }
        if (own_record) {
            (void)persist_used(slot, recorded);  /* ever used: the names seen here stay in the record */
        }
    } else {                                /* "random": 50:50 for each child (the owner) */
        last = dad[0] && mum[0] ? (random_below(2) ? dad : mum) : (dad[0] ? dad : mum);
    }
    if (last[0] == '\0' && ((use == 'f' && father != NULL && father[0] != '\0')
                            || (use == 'm' && mother != NULL && mother[0] != '\0'))) {
        if (name[n] == '\0') {
            return 0;                       /* already none */
        }
        name[n] = '\0';                     /* the rule's parent has none: none, not the family's
                                               (a child's family is the mother's) */
        return 1;
    }
    if (last[0] == '\0' || n + 1 + strlen(last) + 1 > room) {
        return 0;                           /* none to give, or too long: the family's stays */
    }
    if (strncmp(name + n, " ", 1) == 0 && strcmp(name + n + 1, last) == 0) {
        return 0;                           /* already so */
    }
    name[n] = ' ';
    memcpy(name + n + 1, last, strlen(last) + 1);
    return 1;
}

/* The parentage companions of an earlier build: no villager table, so
   "village" draws from the record's names and the parents' only. */
__declspec(dllexport) int __stdcall VvfpRuleLastName2(char *name, unsigned int room,
                                                      const char *father, int father_head, int father_body,
                                                      const char *mother, int mother_head, int mother_body,
                                                      int slot) {
    return rule_last_name(name, room, father, father_head, father_body, mother, mother_head, mother_body, slot,
                          NULL, 0, 0, 0, 0, 0);
}

/* VvfpRuleLastName2 with the game's villager table at the birth (the parentage
   companions pass what they pass VVFP Number Names' VvfpNumberNewName): the
   table's last names count for "Random from the existing Village Names". */
__declspec(dllexport) int __stdcall VvfpRuleLastName3(char *name, unsigned int room,
                                                      const char *father, int father_head, int father_body,
                                                      const char *mother, int mother_head, int mother_body,
                                                      int slot, const unsigned char *table, unsigned int stride,
                                                      int slots, unsigned int active, unsigned int name_at,
                                                      unsigned int capacity) {
    return rule_last_name(name, room, father, father_head, father_body, mother, mother_head, mother_body, slot,
                          table, stride, slots, active, name_at, capacity);
}

/* The slot's record at `path` replaced by out[used], through a temporary file swapped in whole.  1 when it was. */
static int swap_in_record(const char *path, const char *out, size_t used) {
    char temporary[MAX_PATH * 2 + 16];
    HANDLE h;
    DWORD wrote = 0;
    if (_snprintf(temporary, sizeof temporary, "%s.relook-tmp", path) <= 0) {
        return 0;
    }
    temporary[sizeof temporary - 1] = '\0';
    h = CreateFileA(temporary, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!WriteFile(h, out, (DWORD)used, &wrote, NULL) || wrote != used || !FlushFileBuffers(h)) {
        CloseHandle(h);
        DeleteFileA(temporary);
        return 0;
    }
    CloseHandle(h);
    if (!MoveFileExA(temporary, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileA(temporary);
        return 0;
    }
    return 1;
}

/* A villager's looks changed (the coordinator, 2026-10-09: the rule must
   follow the villager at the moment the look changes -- an island event
   changed Papu's head in the owner's A New Home).  From the Parentage Export
   DLL, as it is handed each "Appearance changed" record (Change Appearance,
   the Island Events log, a Custom Island Event the Island Events log sees):
   each "villager" line for `name` and this sex with the old looks gets a
   copy with the new looks right after it.  The old line stays: a child
   already conceived keeps the father's looks of its conception on its record
   (Repair drops it once no pregnancy names him).  Nothing else in the record
   changes; a line the new looks already have is not doubled.  `slot` 0: the slot save
   holding the name (slot_of_parents).  Written through a temporary file
   swapped in whole.  Returns the lines re-keyed. */
__declspec(dllexport) int __stdcall VvfpRelookLastName(const char *name, int male, int old_head, int old_body,
                                                       int new_head, int new_body, int slot) {
    static char out[RULE_FILE_MAX + 64 * 64];
    char rule[8], path[MAX_PATH * 2];
    const char *line;
    size_t used = 0;
    int moved = 0, has_new;
    if (install_state != 1 || name == NULL || name[0] == '\0' || old_head < 0 || old_body < 0 || new_head < 0
        || new_body < 0 || (old_head == new_head && old_body == new_body)) {
        return 0;
    }
    if (slot <= 0) {
        int only;
        slot = male ? slot_of_parents(name, NULL, &only) : slot_of_parents(NULL, name, &only);
        if (!only) {
            return 0;                       /* copies of the village: no telling whose record */
        }
    }
    if (!read_record(slot, rule, sizeof rule) || g_rule_size >= RULE_FILE_MAX || !record_path(slot, path, sizeof path)) {
        return 0;
    }
    has_new = own_rule(name, new_head, new_body, male ? 'M' : 'F') != 0;
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        size_t n = strchr(line, '\n') ? (size_t)(strchr(line, '\n') + 1 - line) : strlen(line);
        struct own_line o;
        if (n >= sizeof out - used) {
            return 0;
        }
        memcpy(out + used, line, n);
        used += n;
        if (own_line_of(line, &o) && strcmp(o.name, name) == 0 && o.sex == (male ? 'M' : 'F')
            && o.head == old_head && o.body == old_body && !has_new) {
            int k;
            if (line[n - 1] != '\n') {          /* a last line without its newline */
                if (used + 1 >= sizeof out) {
                    return 0;
                }
                out[used++] = '\n';
            }
            k = _snprintf(out + used, sizeof out - used, "%.*s%d\t%d%.*s", (int)(o.looks - line), line,
                          new_head, new_body, (int)(line + strcspn(line, "\r\n") - o.looks_end), o.looks_end);
            if (k <= 0 || (size_t)k + 1 >= sizeof out - used) {
                return 0;
            }
            used += (size_t)k;
            out[used++] = '\n';
            ++moved;
        }
    }
    return moved > 0 && swap_in_record(path, out, used) ? moved : 0;
}

/* A VILLAGER'S SEX CHANGED (native/shared/sex_change.h): `record` live (the new sex), `before` as it was.  Their
   own rule stays theirs: each "villager" line of their name and looks with the old sex is rewritten with the new
   one, right away (swap_in_record), every other byte of the record kept.  `slot` 0: the slot whose save holds the
   name (slot_of_parents).  Returns 1 when a line was rewritten. */
int __stdcall VvfpVillagerSexChanged(int game, int slot, const void *record, const void *before) {
    static char out[RULE_FILE_MAX + 64];
    char rule[8], path[MAX_PATH * 2], name[64];
    const unsigned char *r = (const unsigned char *)record;
    const char *line;
    size_t used = 0;
    int head, body, moved = 0;
    char was, now;
    if (install_state != 1 || game != g_game || !vv_sex_game_ok(game) || record == NULL || before == NULL) {
        return 0;
    }
    vv_sex_name(game, r, name);
    head = *(const int *)(r + VV_SEX_LAYOUT[game].head);
    body = *(const int *)(r + VV_SEX_LAYOUT[game].body);
    was = vv_sex_female(game, (const unsigned char *)before) ? 'F' : 'M';
    now = vv_sex_female(game, r) ? 'F' : 'M';
    if (name[0] == '\0' || was == now) {
        return 0;
    }
    if (slot <= 0) {
        int only;
        slot = was == 'M' ? slot_of_parents(name, NULL, &only) : slot_of_parents(NULL, name, &only);
        if (!only) {
            return 0;                       /* copies of the village: no telling whose record */
        }
    }
    if (!read_record(slot, rule, sizeof rule) || g_rule_size >= RULE_FILE_MAX || !record_path(slot, path, sizeof path)) {
        return 0;
    }
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        size_t n = strchr(line, '\n') ? (size_t)(strchr(line, '\n') + 1 - line) : strlen(line);
        struct own_line o;
        if (n >= sizeof out - used) {
            return 0;
        }
        memcpy(out + used, line, n);
        if (own_line_of(line, &o) && strcmp(o.name, name) == 0 && o.sex == was && o.head == head
            && o.body == body) {
            out[used + (size_t)(o.looks_end + 1 - line)] = now;   /* the sex field, after the body's tab */
            ++moved;
        }
        used += n;
    }
    return moved > 0 && swap_in_record(path, out, used);
}

/* HEATHENS (New Believers; the owner, 2026-11-08: "in vv5, please give
   heathens random last names thanks!!!! (they can share last names but be
   unrelated if there's not enough default ones in the list, but try to make
   them all unique)"), changed 2026-11-09: "among the entire heathen tribe
   they should have like... maybe 4-5 unique last names from the defaults list
   that don't overlap with the villagers' last names" -- always FOUR family
   names per village, each Heathen one of the four at random, roughly even.
   Every Heathen gets one of the village's Heathen family names:

     * a NEW Heathen as the game names it -- the Heathen allocator 0x46FB80
       calls the fresh init 0x4681F0 at 0x46FC23 (return 0x46FC28, at +0x15C
       from the naming routine's entry esp), for every Heathen the game makes:
       the 28 of a new village (0x424AC0, from the start-game step 0x4259D0),
       Barrel O' Babies' Heathen babies (0x4152E8 ...), the Story / Cheat
       Upgrades' and the Custom Island Event's Heathens (0x46FD20), the Heathen
       Mommy Puzzle Restoration's mother;
     * an EXISTING Heathen with no last name the first time the patched game
       loads the village: right after the villager table's load 0x46FA20
       (thiscall manager, the saved table; ret 4; al 1 when it read) -- before
       the load-time catch-up and before any companion's first look -- each
       living Heathen whose name carries no last name (carried_last; a
       trailing numeral is kept after it: "Tama Akikai II") is given one, and
       a "Name changed" record (Parentage Export's WriteVillageRecord, held
       until the next save) ties the old name to the new one, so the logs, the
       Family Tree and Check Saves & Logs follow them as one villager.

   FOUR FAMILY NAMES PER VILLAGE (heathen_families).  Chosen once, the first
   time a Heathen of the village is named, at random from the game's list of
   50 among the names no villager has used: no believer in the game now (a
   convert is a believer), no "used" line (every last name the tribe has ever
   had, living or dead, Repair's and the births').  With fewer than four such
   names the rest are any others of the list, at random.  Kept in the
   village's record as four "family" lines, so a reload gives the same four;
   Start Over deletes the record with the rest of the village
   (native/shared/save_reset.c), so a new village chooses its own.
   ROUGHLY EVEN (family_draw): each Heathen one of the four that fits after
   their first name, at random, each weighted by how far it is behind the
   most-carried one among the living Heathens (the most-carried weighs 1, one
   behind by k weighs 4k + 1), so no family stays empty and none grows huge.
   Heathens sharing a family name are not related: the name is drawn, never
   inherited, and no parent is recorded for it.

   KEPT IN THE VILLAGE'S RECORD (Last Names - Save <slot>.dat) as lines
       family<TAB><last name>                               (four, once)
       heathen<TAB><last name><TAB><name><TAB><head><TAB><body>  (named at a load)
   (UTF-8), only ever added to; the record is made with its header when the
   village has none.  A Heathen named at a load whose session ended without a
   save is nameless again at the next load: the keyed line gives them the same
   last name again, and no new line.  Never for a slot that cannot be told (a
   village whose slot is not known yet keeps its four in memory for the
   session).  An earlier build's reader skips these lines; a "heathen" line
   without the name, head and body (an earlier build's, a new Heathen's) is
   read and kept, and no longer written.

   NOT A VILLAGE NAME WHILE A HEATHEN (the owner): "Random from the existing
   Village Names" never counts a Heathen's last name (table_lasts) nor a
   "heathen" line; once converted (the faction byte cleared in place, the name
   kept) it is a villager's name like any other.  Heathens still never count
   in the statistics. */
#define NB_RECORDS 0x48u                /* the first record in the manager */
#define NB_ACTIVE 0x1CD4u               /* u8 */
#define NB_HEALTH 0x1C40u               /* i32 */
#define NB_AGE 0x1B8Cu                  /* i32, age units */
#define NB_VILLAGER 0x1B8Cu             /* the naming routine's `this` */
#define NB_NAME 0x1B9Cu
#define NB_NAME_CAP 0x19u
#define NB_ROOM 0x18u                   /* the most the name may take, its NUL included */
#define NB_HEAD 0x1BB8u
#define NB_BODY 0x1BBCu
#define NB_NAMING_FROM 0x46863Du        /* the fresh init's call to the naming routine */
#define NB_FRESH_INIT 0x4681F0u
#define NB_HEATHEN_FROM 0x46FC28u       /* the Heathen allocator's call to the fresh init */
#define NB_LOAD 0x46FA20u               /* the villager table's load */
#define NB_SAVE_MANAGER 0x4DACE0u       /* native/shared/game_save_slot.h */
#define NB_SAVE_SLOT 0x17D80u
#define KIND_NAME_CHANGE 10             /* Parentage Export's "Name changed" */
#define HEATHEN_LINES_MAX 256

static const unsigned char NB_LOAD_PROLOGUE[6] = { 0x53, 0x56, 0x57, 0x8D, 0x79, 0x48 };
static unsigned char *g_load_trampoline;    /* 0x46FA20's own first six bytes, then back */

static int is_heathen_naming(const unsigned int *entry) {
    return g_game == 5 && entry[0] == NB_NAMING_FROM && entry[0x15C / 4] == NB_HEATHEN_FROM;
}

/* The slot the game has loaded or is making a village in (the save manager's
   own field, native/shared/game_save_slot.h); 0 when it cannot be told. */
static int nb_current_slot(void) {
    const unsigned char *const *at = (const unsigned char *const *)(uintptr_t)NB_SAVE_MANAGER;
    const unsigned char *manager;
    int slot;
    if (!readable(at, 4)) {
        return 0;
    }
    manager = *at;
    if (manager == NULL || !readable(manager + NB_SAVE_SLOT, 4)) {
        return 0;
    }
    slot = *(const int *)(manager + NB_SAVE_SLOT);
    return slot >= 1 && slot <= 5 ? slot : 0;
}

/* The game's villager records and their count (150, or 256 with 256 Villagers). */
static unsigned char *nb_records(int *slots) {
    unsigned int rva = 0, count = 0;
    unsigned char *module = (unsigned char *)GetModuleHandleA(NULL);
    *slots = 0;
    if (module == NULL) {
        return NULL;
    }
    vv5_villager_table(module, &rva, &count);
    *slots = (int)count;
    return module + rva + NB_RECORDS;
}

/* One "heathen" line: its last name and, for one named at a load, the name,
   head and body they had (`keyed`).  0 for any other line, or a malformed one. */
struct heathen_line {
    char last[LONGEST_LAST + 1];
    char name[TABLE_NAME_MAX];
    int head, body, keyed;
};

static int heathen_line_of(const char *line, struct heathen_line *h) {
    const char *field[4];
    size_t len[4], end = strcspn(line, "\r\n");
    const char *p = line + 8, *stop = line + end;
    int count = 0;
    if (strncmp(line, "heathen\t", 8) != 0 || end <= 8) {
        return 0;
    }
    while (count < 4) {
        const char *tab = (const char *)memchr(p, '\t', (size_t)(stop - p));
        field[count] = p;
        len[count] = (size_t)((tab ? tab : stop) - p);
        ++count;
        if (tab == NULL) {
            break;
        }
        p = tab + 1;
        if (count == 4) {
            return 0;                       /* a fifth field: not a line of this build */
        }
    }
    if ((count != 1 && count != 4) || len[0] == 0 || memchr(field[0], ' ', len[0]) != NULL
        || !latin1_of(field[0], len[0], h->last, sizeof h->last)) {
        return 0;
    }
    h->keyed = count == 4;
    h->name[0] = '\0';
    h->head = h->body = -1;
    if (h->keyed && (len[1] == 0 || !latin1_of(field[1], len[1], h->name, sizeof h->name)
                     || !number_of(field[2], len[2], &h->head) || !number_of(field[3], len[3], &h->body))) {
        return 0;
    }
    return 1;
}

/* The keyed line a load wrote for this Heathen (the name, head and body they
   have now), not one already given this load (`given`); NULL for none. */
static const char *kept_heathen_line(const char *name, int head, int body, const char *const *given, int given_count,
                                     char *last) {
    const char *line;
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        struct heathen_line h;
        int k;
        if (!heathen_line_of(line, &h) || !h.keyed || strcmp(h.name, name) != 0 || h.head != head || h.body != body) {
            continue;
        }
        for (k = 0; k < given_count && given[k] != line; ++k) {
        }
        if (k < given_count) {
            continue;
        }
        memcpy(last, h.last, strlen(h.last) + 1);
        return line;
    }
    return NULL;
}

/* The length of `name` without its trailing numerals (Number Duplicate
   Names': "Tama II"), never its first word. */
static size_t base_length(const char *name) {
    size_t n = strlen(name);
    for (;;) {
        size_t i = n;
        while (i > 0 && name[i - 1] != ' ') {
            --i;
        }
        if (i == 0 || !is_numeral(name + i, n - i)) {
            return n;
        }
        n = i - 1;
    }
}

/* `name` with " <last>" after its own part (any numeral kept after it) into
   `out` (TABLE_NAME_MAX); 0 when the whole would not fit `room` (NUL included). */
static int with_heathen_last(const char *name, unsigned int room, const char *last, char *out) {
    size_t have = strlen(name), add = strlen(last), base = base_length(name);
    if (add == 0 || have == 0 || have + 1 + add + 1 > room || room > TABLE_NAME_MAX) {
        return 0;
    }
    memcpy(out, name, base);
    out[base] = ' ';
    memcpy(out + base + 1, last, add);
    memcpy(out + base + 1 + add, name + base, have - base + 1);
    return 1;
}

/* The village's four Heathen family names (heathen_families). */
#define HEATHEN_FAMILY_COUNT 4
static char g_family[HEATHEN_FAMILY_COUNT][LONGEST_LAST + 1];
static int g_family_count;
static int g_family_session_slot = -1;       /* the slot the four in memory were chosen for (0: not known) */

/* A Heathen's last name: one of the family names that fits after `name`, at
   random, each weighted by how far it is behind the most-carried one among
   the living Heathens in the table (`self`, the one being named, not
   counted): the most-carried weighs 1, one behind by k weighs 4k + 1.  ""
   when none fits. */
static const char *family_draw(const char *name, unsigned int room, const unsigned char *records, int slots,
                               const char *self) {
    int carried_by[HEATHEN_FAMILY_COUNT] = { 0 }, fits[HEATHEN_FAMILY_COUNT], weight[HEATHEN_FAMILY_COUNT];
    int i, k, count = 0, most = 0, total = 0;
    unsigned int pick;
    char full[TABLE_NAME_MAX];
    for (i = 0; records != NULL && i < slots; ++i) {
        const unsigned char *r = records + (size_t)i * NB_STRIDE;
        char whole[TABLE_NAME_MAX], last[LONGEST_LAST + 1];
        if (r[NB_ACTIVE] != 1 || vv_lookalike(NB_STRIDE, r) || r[NB_FACTION] == 0 || *(const int *)(r + NB_HEALTH) <= 0
            || (const char *)(r + NB_NAME) == self) {
            continue;
        }
        memcpy(whole, r + NB_NAME, NB_NAME_CAP);
        whole[NB_NAME_CAP] = '\0';
        carried_last(whole, last);
        for (k = 0; k < g_family_count; ++k) {
            carried_by[k] += strcmp(last, g_family[k]) == 0;
        }
    }
    for (k = 0; k < g_family_count; ++k) {
        if (with_heathen_last(name, room, g_family[k], full)) {
            fits[count++] = k;
            if (carried_by[k] > most) {
                most = carried_by[k];
            }
        }
    }
    if (count == 0) {
        return "";
    }
    for (i = 0; i < count; ++i) {
        weight[i] = 1 + 4 * (most - carried_by[fits[i]]);
        total += weight[i];
    }
    pick = random_below((unsigned int)total);
    for (i = 0; i < count - 1 && pick >= (unsigned int)weight[i]; ++i) {
        pick -= (unsigned int)weight[i];
    }
    return g_family[fits[i]];
}

/* `text` (the game's Windows-1252) as UTF-8 into out[size]: its length, or 0 for a
   byte the record does not keep (a control byte, a tab, '%', one Windows-1252 leaves undefined). */
static size_t utf8_of(const char *text, char *out, size_t size) {
    const unsigned char *p = (const unsigned char *)text;
    size_t k = 0;
    for (; *p != '\0'; ++p) {
        unsigned int cp = vv_cp1252_code(*p);
        if (cp < 0x20 || cp == 0x7F || cp == '%' || k + 4 > size) {
            return 0;
        }
        if (cp < 0x80) {
            out[k++] = (char)cp;
        } else if (cp < 0x800) {
            out[k++] = (char)(0xC0 | (cp >> 6));
            out[k++] = (char)(0x80 | (cp & 0x3F));
        } else {
            out[k++] = (char)(0xE0 | (cp >> 12));
            out[k++] = (char)(0x80 | ((cp >> 6) & 0x3F));
            out[k++] = (char)(0x80 | (cp & 0x3F));
        }
    }
    out[k] = '\0';
    return k;
}

/* `add` (whole lines) after the slot's record, through a temporary file
   swapped in whole; the record is made, with its header, when there is none.
   Never a file that is not this game's record, nor past RULE_FILE_MAX.  1
   when written. */
static int append_record_lines(int slot, const char *add, size_t add_len) {
    static char out[RULE_FILE_MAX + 1];
    char path[MAX_PATH * 2], temporary[MAX_PATH * 2 + 16], header[48];
    size_t used = 0, header_len;
    HANDLE h;
    DWORD got = 0, wrote = 0;
    if (slot < 1 || add_len == 0 || !record_path(slot, path, sizeof path)) {
        return 0;
    }
    _snprintf(header, sizeof header, "VVFP LAST NAMES v1 game=%d", g_game);
    header[sizeof header - 1] = '\0';
    header_len = strlen(header);
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING,
                    FILE_ATTRIBUTE_NORMAL, NULL);
    if (h != INVALID_HANDLE_VALUE) {
        if (!ReadFile(h, out, RULE_FILE_MAX, &got, NULL)) {
            got = RULE_FILE_MAX;            /* unread: never written over */
        }
        CloseHandle(h);
        if (got >= RULE_FILE_MAX) {
            return 0;
        }
        out[got] = '\0';
        if (strncmp(out, header, header_len) != 0 || (out[header_len] != '\n' && out[header_len] != '\r')) {
            return 0;                       /* not this game's record: never replaced */
        }
        used = got;
        if (out[used - 1] != '\n') {
            out[used++] = '\n';
        }
    } else {
        DWORD error = GetLastError();
        if (error != ERROR_FILE_NOT_FOUND && error != ERROR_PATH_NOT_FOUND) {
            return 0;
        }
        vv_ps_make_parents_a(path);
        memcpy(out, header, header_len);
        out[header_len] = '\n';
        used = header_len + 1;
    }
    if (used + add_len >= RULE_FILE_MAX || _snprintf(temporary, sizeof temporary, "%s.heathen-tmp", path) <= 0) {
        return 0;
    }
    temporary[sizeof temporary - 1] = '\0';
    memcpy(out + used, add, add_len);
    used += add_len;
    h = CreateFileA(temporary, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!WriteFile(h, out, (DWORD)used, &wrote, NULL) || wrote != used || !FlushFileBuffers(h)) {
        CloseHandle(h);
        DeleteFileA(temporary);
        return 0;
    }
    CloseHandle(h);
    if (!MoveFileExA(temporary, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileA(temporary);
        return 0;
    }
    return 1;
}

/* The "Name changed" record of a Heathen named at a load: "VVFP Parentage
   Export.dll"'s WriteVillageRecord (kind 10, held until the next save, as A
   New Home's parentage companion writes it).  Nothing when the logs are not
   part of the game. */
typedef int (__stdcall *write_village_record_fn)(int, int, const void *, int, const char *, const char *, int);
static write_village_record_fn g_write_village_record;
static int g_write_village_record_looked;

static void log_name_change(const unsigned char *record, const char *old_name) {
    char before[TABLE_NAME_MAX + 48];
    if (!g_write_village_record_looked) {
        HMODULE companion = vvfp_patcher_dll("VVFP Parentage Export.dll");
        g_write_village_record_looked = 1;
        if (companion != NULL) {
            g_write_village_record = (write_village_record_fn)GetProcAddress(companion, "WriteVillageRecord");
        }
    }
    if (g_write_village_record == NULL) {
        return;
    }
    _snprintf(before, sizeof before, "  Old name: %s\n  Age: %d\n", old_name, *(const int *)(record + NB_AGE));
    before[sizeof before - 1] = '\0';
    (void)g_write_village_record(5, KIND_NAME_CHANGE, record, 1, before, NULL, 1);
}

/* The village's four Heathen family names in g_family (see HEATHENS above):
   the record's "family" lines, else -- the first Heathen named in a village
   that has none -- four chosen now at random among the game's list's names
   no believer in the table and no "used" line has (any others of the list
   when fewer than four are free), kept as "family" lines; for a slot that
   cannot be told, kept in memory for the session.  The record (g_rule_file)
   is read here.  Returns how many there are (4 but for a list of fewer). */
static int heathen_families(int slot, const unsigned char *records, int slots) {
    char rule[8], add[HEATHEN_FAMILY_COUNT * (16 + 3 * LONGEST_LAST)], text[3 * LONGEST_LAST + 2];
    const char *line;
    static int free_names[POOL_MAX];
    int free_count = 0, i, k, chosen, pool;
    size_t used = 0;
    if (!read_record(slot, rule, sizeof rule)) {
        g_rule_file[0] = '\0';              /* no record of this village (yet): no lines of it */
        g_rule_size = 0;
    }
    if (slot >= 1 && g_family_session_slot == 0 && g_family_count == HEATHEN_FAMILY_COUNT
        && strstr(g_rule_file, "\nfamily\t") == NULL) {
        g_family_session_slot = -2;         /* a new village's four, chosen before its slot was known: kept now */
        for (k = 0; k < g_family_count; ++k) {
            size_t n = utf8_of(g_family[k], text, sizeof text);
            if (n > 0 && used + 7 + n + 1 < sizeof add) {
                memcpy(add + used, "family\t", 7);
                memcpy(add + used + 7, text, n);
                used += 7 + n;
                add[used++] = '\n';
            }
        }
        if (used > 0 && append_record_lines(slot, add, used)) {
            (void)read_record(slot, rule, sizeof rule);
        }
        used = 0;
    }
    if (slot >= 1 || g_family_session_slot != slot) {
        g_family_count = 0;
    }
    for (line = g_rule_file; line != NULL && *line != '\0' && g_family_count < HEATHEN_FAMILY_COUNT;
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        size_t n;
        char last[LONGEST_LAST + 1];
        if (strncmp(line, "family\t", 7) != 0) {
            continue;
        }
        n = strcspn(line + 7, "\r\n");
        if (n > 0 && memchr(line + 7, '\t', n) == NULL && memchr(line + 7, ' ', n) == NULL
            && latin1_of(line + 7, n, last, sizeof last)) {
            for (k = 0; k < g_family_count && strcmp(g_family[k], last) != 0; ++k) {
            }
            if (k == g_family_count) {
                memcpy(g_family[g_family_count++], last, strlen(last) + 1);
            }
        }
    }
    if (g_family_count >= HEATHEN_FAMILY_COUNT || (slot < 1 && g_family_session_slot == slot && g_family_count > 0)) {
        return g_family_count;
    }
    /* A LOST RECORD NEVER SPLITS THE TRIBE (Codex, #743): with no "family" lines but living Heathens who
       carry last names already -- a session that ended before its four were written, a record deleted or
       never made -- their names are the village's families, the most carried first (ties: in record
       order), before any is chosen anew. */
    {
        static char carried_names[HEATHEN_LINES_MAX][LONGEST_LAST + 1];
        static int carried_count[HEATHEN_LINES_MAX];
        int distinct = 0;
        for (i = 0; records != NULL && i < slots && i < HEATHEN_LINES_MAX; ++i) {
            const unsigned char *r = records + (size_t)i * NB_STRIDE;
            char whole[TABLE_NAME_MAX], last[LONGEST_LAST + 1];
            if (r[NB_ACTIVE] != 1 || vv_lookalike(NB_STRIDE, r) || r[NB_FACTION] == 0
                || *(const int *)(r + NB_HEALTH) <= 0) {
                continue;
            }
            memcpy(whole, r + NB_NAME, NB_NAME_CAP);
            whole[NB_NAME_CAP] = '\0';
            carried_last(whole, last);
            if (last[0] == '\0') {
                continue;
            }
            for (k = 0; k < distinct && strcmp(carried_names[k], last) != 0; ++k) {
            }
            if (k == distinct) {
                memcpy(carried_names[distinct], last, strlen(last) + 1);
                carried_count[distinct++] = 0;
            }
            ++carried_count[k];
        }
        while (g_family_count < HEATHEN_FAMILY_COUNT) {
            int best = -1;
            for (k = 0; k < distinct; ++k) {
                int have = 0, f;
                for (f = 0; f < g_family_count && !have; ++f) {
                    have = strcmp(g_family[f], carried_names[k]) == 0;
                }
                if (!have && carried_count[k] > 0 && (best < 0 || carried_count[k] > carried_count[best])) {
                    best = k;
                }
            }
            if (best < 0) {
                break;
            }
            {
                size_t n = utf8_of(carried_names[best], text, sizeof text);
                memcpy(g_family[g_family_count++], carried_names[best], strlen(carried_names[best]) + 1);
                carried_count[best] = 0;
                if (n > 0 && used + 7 + n + 1 < sizeof add) {
                    memcpy(add + used, "family\t", 7);
                    memcpy(add + used + 7, text, n);
                    used += 7 + n;
                    add[used++] = '\n';
                }
            }
        }
    }
    /* Choose the rest: first among the names no villager has, then among any others of the list. */
    g_used_count = 0;
    used_of_record();
    table_lasts(records, NB_STRIDE, slots, NB_ACTIVE, NB_NAME, NB_NAME_CAP, NULL, 0);   /* believers only */
    pool = pool_size();                     /* the game's 50 and the player's (CUSTOM STUFF) */
    for (chosen = 0; chosen < 2 && g_family_count < HEATHEN_FAMILY_COUNT; ++chosen) {
        free_count = 0;
        for (i = 0; i < pool; ++i) {
            const char *name = pool_name(i);
            int taken = name[0] == '\0';
            for (k = 0; k < g_family_count && !taken; ++k) {
                taken = strcmp(g_family[k], name) == 0;
            }
            for (k = 0; chosen == 0 && k < g_used_count && !taken; ++k) {
                taken = strcmp(g_used[k], name) == 0;
            }
            if (!taken) {
                free_names[free_count++] = i;
            }
        }
        while (free_count > 0 && g_family_count < HEATHEN_FAMILY_COUNT) {
            int at = (int)random_below((unsigned int)free_count);
            const char *last = pool_name(free_names[at]);
            size_t n = utf8_of(last, text, sizeof text);
            memcpy(g_family[g_family_count++], last, strlen(last) + 1);
            free_names[at] = free_names[--free_count];
            if (n > 0 && used + 7 + n + 1 < sizeof add) {
                memcpy(add + used, "family\t", 7);
                memcpy(add + used + 7, text, n);
                used += 7 + n;
                add[used++] = '\n';
            }
        }
    }
    if (slot >= 1 && used > 0) {
        (void)append_record_lines(slot, add, used);
        (void)read_record(slot, rule, sizeof rule);    /* the record as it is now */
    }
    g_family_session_slot = slot;
    return g_family_count;
}

/* THE FOUR ARE WRITTEN AS SOON AS THE SLOT IS KNOWN (Codex, #743).  A new
   village's Heathens named before the game named its slot keep their four in
   memory only; the first call into this companion after the slot is known --
   any villager's naming, a birth's rule (VvfpRuleLastName2 / 3), the load --
   writes them, so a save and quit right after keeps them.  (This companion
   has no frame of its own to look from; a session that ends before any such
   call is recovered at the next load from the Heathens' own names:
   heathen_families.) */
#ifndef LN_CURRENT_SLOT
#define LN_CURRENT_SLOT nb_current_slot
#endif
static void families_flush_pending(void) {
    int slot, slots;
    const unsigned char *records;
    if (g_game != 5 || g_family_session_slot != 0 || g_family_count != HEATHEN_FAMILY_COUNT
        || (slot = LN_CURRENT_SLOT()) < 1) {
        return;
    }
    records = nb_records(&slots);
    (void)heathen_families(slot, records, slots);
}

/* A new Heathen, as the naming routine has just named them (`villager`: the
   routine's `this`, the record + NB_VILLAGER): one of the village's family
   names.  Returns 1 when the name changed. */
static int heathen_created(unsigned char *villager, const unsigned char *records, int slots, int slot) {
    char *name = (char *)(villager + 0x10);
    char full[TABLE_NAME_MAX], last[LONGEST_LAST + 1];
    const char *pick;
    if (memchr(name, '\0', NB_ROOM) == NULL || name[0] == '\0') {
        return 0;
    }
    (void)heathen_families(slot, records, slots);
    carried_last(name, last);
    if (last[0] != '\0') {
        return 0;                           /* already one: kept */
    }
    pick = family_draw(name, NB_ROOM, records, slots, name);
    if (pick[0] == '\0' || !with_heathen_last(name, NB_ROOM, pick, full)) {
        return 0;
    }
    memcpy(name, full, strlen(full) + 1);
    return 1;
}

/* WHAT IS KEPT FOR THEM FOLLOWS THEM (Codex, #733).  Every per-save file that
   follows a villager keys them by an identity that hashes the name -- the
   custom titles, the Origins masks, the Head Looks, the Original Looks, the
   Former Heathens -- and a load-time rename comes before any of their owners
   has looked, so a Heathen's custom title or mask would be lost, and with
   enough of them renamed a file would no longer share a majority with the
   village.  So the renamed are handed, as one batch (records with their new
   names, and the names they had), to each owner that is LOADED, through its
   own export VvfpVillagersRenamed (native/shared/villager_rekey.h): it carries
   its own bindings to the new identities and writes its own file, never the
   save.  An owner not loaded is not asked.  At every later load the renames
   the record's keyed lines name are handed over again (earlier_renames), for
   an owner whose file the session of the rename never rewrote; an owner that
   already carried them changes nothing. */
static const char *const RENAME_OWNERS[] = {
    "VVFP Story Upgrades.dll",          /* custom titles */
    "VVFP Origins Icons.dll",           /* New Believers' masks */
    "VVFP Head Look.dll",
    "VVFP Original Look.dll",
    "VVFP Gender Presentation.dll",
    "VVFP Cause of Death.dll",          /* Former Heathens */
    "VVFP Heathens Keep Masks.dll",     /* New Believers' masks worn as Heathens */
    "VVFP Skin Tones.dll",              /* each villager's tone and birth tone (Codex, PR #900) */
};

static void tell_owners(int slot, int count, const void *const *records, const char *const *old_names) {
    size_t k;
    for (k = 0; k < sizeof RENAME_OWNERS / sizeof RENAME_OWNERS[0]; ++k) {
        HMODULE owner = GetModuleHandleA(RENAME_OWNERS[k]);
        vv_rekey_export_fn renamed = owner != NULL
            ? (vv_rekey_export_fn)GetProcAddress(owner, "VvfpVillagersRenamed") : NULL;
        if (renamed != NULL) {
            (void)renamed(5, slot, count, records, old_names);
        }
    }
}
#ifndef LN_TELL_OWNERS
#define LN_TELL_OWNERS tell_owners
#endif

/* The renames of earlier loads the record's keyed lines name: a living record
   (either faction) not in the list, with the line's head and body, called the
   line's name with its last name.  Added to the list; returns its count. */
static int earlier_renames(unsigned char *records, int slots, unsigned char **list,
                           char (*old_names)[TABLE_NAME_MAX], int count) {
    const char *line;
    for (line = g_rule_file; line != NULL && *line != '\0' && count < HEATHEN_LINES_MAX;
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        struct heathen_line h;
        char full[TABLE_NAME_MAX];
        int i, k;
        if (!heathen_line_of(line, &h) || !h.keyed || !with_heathen_last(h.name, NB_ROOM, h.last, full)) {
            continue;
        }
        for (i = 0; i < slots; ++i) {
            unsigned char *r = records + (size_t)i * NB_STRIDE;
            if (r[NB_ACTIVE] != 1 || vv_lookalike(NB_STRIDE, r) || *(const int *)(r + NB_HEAD) != h.head
                || *(const int *)(r + NB_BODY) != h.body || memcmp(r + NB_NAME, full, strlen(full) + 1) != 0) {
                continue;
            }
            for (k = 0; k < count && list[k] != r; ++k) {
            }
            if (k == count) {
                list[count] = r;
                memcpy(old_names[count], h.name, strlen(h.name) + 1);
                ++count;
            }
            break;
        }
    }
    return count;
}

/* THEIR OWN RULE FOLLOWS THEM (Codex, #733).  A Heathen with no last name may
   have a rule of their own for their children's last names -- a "villager"
   line of this companion's record, keyed by the whole name, head, body and
   sex (own_rule) -- and a load-time rename would leave it under the old name:
   after their conversion their children would take the village's rule, and
   Repair's editor would show none.  So each such line of a renamed villager
   (`list`, `old_names`: the renamed and the names they had) takes the new
   name, the rest of the line as it is, through a temporary file swapped in
   whole.  Only for that villager, never a guess: a line whose name, head,
   body and sex two villagers of the batch had, or a living villager outside
   it still has, or one the new name already has a line for, is left as it
   is.  A line already carried (an earlier load's) is not there to carry
   again.  Returns the lines carried. */
#define NB_SEX 0x1B90u                  /* i32, 0 male, 1 female */

static char sex_of(const unsigned char *record) {
    return *(const int *)(record + NB_SEX) == 1 ? 'F' : 'M';
}

static int own_line_for(const char *name, int head, int body, char sex) {
    const char *line;
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        struct own_line o;
        if (own_line_of(line, &o) && strcmp(o.name, name) == 0 && o.head == head && o.body == body && o.sex == sex) {
            return 1;
        }
    }
    return 0;
}

static int rekey_own_rules(int slot, unsigned char *records, int slots, unsigned char *const *list,
                           char (*old_names)[TABLE_NAME_MAX], int count) {
    static char out[RULE_FILE_MAX + 1];
    char rule[8], path[MAX_PATH * 2], temporary[MAX_PATH * 2 + 16], text[3 * TABLE_NAME_MAX];
    const char *line;
    size_t used = 0;
    int moved = 0, i;
    HANDLE h;
    DWORD wrote = 0;
    if (slot < 1 || count <= 0 || !read_record(slot, rule, sizeof rule) || g_rule_size >= RULE_FILE_MAX
        || !record_path(slot, path, sizeof path)) {
        return 0;
    }
    for (line = g_rule_file; line != NULL && *line != '\0';
         line = strchr(line, '\n') ? strchr(line, '\n') + 1 : NULL) {
        size_t n = strchr(line, '\n') ? (size_t)(strchr(line, '\n') + 1 - line) : strlen(line);
        struct own_line o;
        int who = -1, k;
        if (own_line_of(line, &o)) {
            for (k = 0; k < count; ++k) {
                const unsigned char *r = list[k];
                if (strcmp(old_names[k], o.name) == 0 && *(const int *)(r + NB_HEAD) == o.head
                    && *(const int *)(r + NB_BODY) == o.body && sex_of(r) == o.sex) {
                    who = who == -1 ? k : -2;      /* two of the batch were this villager: nobody */
                }
            }
            for (i = 0; who >= 0 && i < slots; ++i) {
                const unsigned char *r = records + (size_t)i * NB_STRIDE;
                int in_batch = 0;
                for (k = 0; k < count; ++k) {
                    in_batch |= list[k] == r;
                }
                if (!in_batch && r[NB_ACTIVE] == 1 && !vv_lookalike(NB_STRIDE, r)
                    && memcmp(r + NB_NAME, o.name, strlen(o.name) + 1) == 0 && *(const int *)(r + NB_HEAD) == o.head
                    && *(const int *)(r + NB_BODY) == o.body && sex_of(r) == o.sex) {
                    who = -2;                      /* somebody else is still this villager */
                }
            }
            if (who >= 0 && own_line_for((const char *)(list[who] + NB_NAME), o.head, o.body, o.sex)) {
                who = -2;                          /* the new name has a line of its own already */
            }
        }
        if (who >= 0 && utf8_of((const char *)(list[who] + NB_NAME), text, sizeof text) > 0) {
            size_t rest = (size_t)(line + n - o.looks);
            size_t a = strlen(text);
            if (used + 9 + a + 1 + rest + 1 >= sizeof out) {
                return 0;
            }
            memcpy(out + used, "villager\t", 9);
            memcpy(out + used + 9, text, a);
            out[used + 9 + a] = '\t';
            memcpy(out + used + 10 + a, o.looks, rest);
            used += 10 + a + rest;
            ++moved;
        } else {
            if (used + n >= sizeof out) {
                return 0;
            }
            memcpy(out + used, line, n);
            used += n;
        }
    }
    if (moved == 0 || _snprintf(temporary, sizeof temporary, "%s.own-tmp", path) <= 0) {
        return 0;
    }
    temporary[sizeof temporary - 1] = '\0';
    h = CreateFileA(temporary, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h == INVALID_HANDLE_VALUE) {
        return 0;
    }
    if (!WriteFile(h, out, (DWORD)used, &wrote, NULL) || wrote != used || !FlushFileBuffers(h)) {
        CloseHandle(h);
        DeleteFileA(temporary);
        return 0;
    }
    CloseHandle(h);
    if (!MoveFileExA(temporary, path, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        DeleteFileA(temporary);
        return 0;
    }
    return moved;
}

/* Right after a load: every living Heathen whose name carries no last name
   gets one (a keyed line's, when this load's name, head and body have one).
   Returns how many were named. */
static int heathens_at_load(unsigned char *records, int slots, int slot) {
    static char add[RULE_FILE_MAX];
    static unsigned char *renamed[HEATHEN_LINES_MAX];
    static char renamed_old[HEATHEN_LINES_MAX][TABLE_NAME_MAX];
    const char *given[HEATHEN_LINES_MAX];
    size_t used = 0;
    int i, named = 0, given_count = 0, renamed_count = 0, families = 0;
    if (records == NULL || slots <= 0 || slots > HEATHEN_LINES_MAX || !readable(records, (size_t)slots * NB_STRIDE)) {
        return 0;
    }
    {
        char rule[8];
        if (!read_record(slot, rule, sizeof rule)) {
            g_rule_file[0] = '\0';          /* no record of this village (yet): no lines of it */
            g_rule_size = 0;
        }
    }
    for (i = 0; i < slots; ++i) {
        unsigned char *r = records + (size_t)i * NB_STRIDE;
        char *name = (char *)(r + NB_NAME);
        char old[TABLE_NAME_MAX], last[LONGEST_LAST + 1], full[TABLE_NAME_MAX], text[3 * TABLE_NAME_MAX];
        const char *line;
        int head, body;
        if (r[NB_ACTIVE] != 1 || vv_lookalike(NB_STRIDE, r) || r[NB_FACTION] == 0 || *(const int *)(r + NB_HEALTH) <= 0
            || memchr(name, '\0', NB_ROOM) == NULL || name[0] == '\0') {
            continue;
        }
        memcpy(old, name, strlen(name) + 1);
        carried_last(old, last);
        if (last[0] != '\0') {
            continue;
        }
        head = *(const int *)(r + NB_HEAD);
        body = *(const int *)(r + NB_BODY);
        line = kept_heathen_line(old, head, body, given, given_count, last);
        if (line != NULL && with_heathen_last(old, NB_ROOM, last, full)) {
            given[given_count++] = line;    /* the same name again: no new line */
        } else {
            const char *pick;
            size_t a, b;
            int k;
            if (!families && heathen_families(slot, records, slots) > 0) {
                families = 1;               /* (the record is read again: the keyed lines are as they were) */
            }
            pick = family_draw(old, NB_ROOM, records, slots, name);
            if (pick[0] == '\0' || !with_heathen_last(old, NB_ROOM, pick, full)) {
                continue;
            }
            memcpy(last, pick, strlen(pick) + 1);
            a = slot >= 1 ? utf8_of(last, text, sizeof text) : 0;     /* no slot: nothing is kept */
            if (a > 0 && used + 8 + a + 1 < sizeof add) {
                memcpy(add + used, "heathen\t", 8);
                memcpy(add + used + 8, text, a);
                used += 8 + a;
                b = utf8_of(old, text, sizeof text);
                k = b > 0 ? _snprintf(add + used, sizeof add - used, "\t%s\t%d\t%d", text, head, body) : 0;
                if (k > 0 && (size_t)k < sizeof add - used - 1) {
                    used += (size_t)k;
                }
                add[used++] = '\n';
            }
        }
        memset(name, 0, NB_NAME_CAP);
        memcpy(name, full, strlen(full) + 1);
        log_name_change(r, old);
        if (renamed_count < HEATHEN_LINES_MAX) {
            renamed[renamed_count] = r;
            memcpy(renamed_old[renamed_count], old, strlen(old) + 1);
            ++renamed_count;
        }
        ++named;
    }
    if (used > 0) {
        (void)append_record_lines(slot, add, used);
    }
    renamed_count = earlier_renames(records, slots, renamed, renamed_old, renamed_count);
    (void)rekey_own_rules(slot, records, slots, renamed, renamed_old, renamed_count);
    if (slot >= 1 && renamed_count > 0) {
        const char *olds[HEATHEN_LINES_MAX];
        for (i = 0; i < renamed_count; ++i) {
            olds[i] = renamed_old[i];
        }
        LN_TELL_OWNERS(slot, renamed_count, (const void *const *)renamed, olds);
    }
    /* A village of Heathens whose record has no "family" lines (Codex, #743: a session that ended before its
       four were written, a record lost): the four are kept now, from the Heathens' own names. */
    if (!families && slot >= 1) {
        char rule[8];
        int heathens = 0;
        for (i = 0; i < slots; ++i) {
            const unsigned char *r = records + (size_t)i * NB_STRIDE;
            heathens += r[NB_ACTIVE] == 1 && !vv_lookalike(NB_STRIDE, r) && r[NB_FACTION] != 0
                && *(const int *)(r + NB_HEALTH) > 0;
        }
        if (heathens > 0 && (!read_record(slot, rule, sizeof rule) || strstr(g_rule_file, "\nfamily\t") == NULL)) {
            (void)heathen_families(slot, records, slots);
        }
    }
    return named;
}

/* From the naming wrapper: a new Heathen of the game's own table. */
static void heathen_named(unsigned char *villager) {
    int slots;
    const unsigned char *records = nb_records(&slots);
    (void)heathen_created(villager, records, slots, nb_current_slot());
}

/* From the load wrapper: the table 0x46FA20 just filled (`manager`: its
   `this`), when it read (al 1).  `loading` is the slot its only caller,
   0x425640, was asked to load (1..5; else the game's current slot): when the
   tribe in play is deleted, 0x4251D0 loads the next one before it writes the
   save manager's slot field, which still names the deleted tribe. */
static void __cdecl after_load(unsigned char *manager, unsigned int loaded, int loading) {
    int slots;
    unsigned char *records = nb_records(&slots);
    if ((loaded & 0xFFu) == 0 || manager == NULL) {
        return;
    }
    if (records != manager + NB_RECORDS) {
        records = manager + NB_RECORDS;     /* not the table the executable names: the stock count */
        slots = 150;
    }
    /* A load puts another village (or this one as saved) in the table: four kept in memory for a village whose
       slot was never known are not this one's -- its own come from its record, or from its Heathens' names. */
    g_family_count = 0;
    g_family_session_slot = -1;
    (void)heathens_at_load(records, slots, loading >= 1 && loading <= 5 ? loading : nb_current_slot());
}

/* thiscall (manager, table), ret 4: the load, then the Heathens.  esi is the
   caller's: the slot 0x425640 loads (kept across the trampoline). */
static __declspec(naked) void wrap_load(void) {
    __asm {
        push ebp
        mov ebp, esp
        push ecx
        push dword ptr [ebp + 8]
        call dword ptr [g_load_trampoline]  /* ecx is still the manager */
        pop ecx
        pushad
        push esi
        push eax
        push ecx
        call after_load
        add esp, 12
        popad
        pop ebp
        ret 4
    }
}

static int one_of(unsigned int value, const unsigned int *values) {
    int i;
    for (i = 0; i < SLOT_VALUES && values[i] != 0; ++i) {
        if (values[i] == value) {
            return 1;
        }
    }
    return 0;
}

/* entry: the stack as the routine was entered, entry[0] its return
   address.  A slot is read only once the nearer ones have placed its frame. */
static int on_a_path(const struct named_path *p, const unsigned int *entry) {
    int k;
    for (; p->from != 0; ++p) {
        if (entry[0] != p->from) {
            continue;
        }
        for (k = 0; k < PATH_SLOTS && p->slots[k].offset != 0; ++k) {
            if (!one_of(entry[p->slots[k].offset / 4], p->slots[k].values)) {
                break;
            }
        }
        if (k == PATH_SLOTS || p->slots[k].offset == 0) {
            return 1;
        }
    }
    return 0;
}

static int gets_a_last_name(const unsigned int *entry) {
    return on_a_path(NAMED[g_game], entry);
}

/* ARRIVALS: " " and a random last name of the game's list, for a one-word
   name that has room for it. */
static void give_arrival_last_name(char *name, unsigned int room) {
    size_t have = strlen(name);
    const char *last;
    if (have == 0 || strchr(name, ' ') != NULL) {
        return;
    }
    last = drawn_last_name(have, room);
    if (last[0] == '\0') {
        return;
    }
    name[have] = ' ';
    memcpy(name + have + 1, last, strlen(last) + 1);
}

/* A naming that gets a last name (gets_a_last_name) is a new village's
   founder when its caller's slot -- one gets_a_last_name has already read --
   is one of the seeding's or the founders' calls (WHICH NAMING GETS A LAST
   NAME above); otherwise it is a birth. */
static const unsigned int FOUNDERS_VV1[] = VV1_SEEDING;
static const unsigned int FOUNDERS_VV2[] = VV2_SEEDING;
static const unsigned int FOUNDERS_VV3[] = VV3_SEEDING;
static const unsigned int FOUNDERS_VV4[] = { 0x43B929u, 0x420268u };
static const unsigned int FOUNDERS_VV5[] = { 0x43E317u, 0x425D48u };
static const struct {
    unsigned int offset;
    const unsigned int *values;
    int count;
} FOUNDER_SLOT[GAMES + 1] = {
    { 0, NULL, 0 },
    { 0x4Cu, FOUNDERS_VV1, sizeof FOUNDERS_VV1 / sizeof FOUNDERS_VV1[0] },
    { 0x188u, FOUNDERS_VV2, sizeof FOUNDERS_VV2 / sizeof FOUNDERS_VV2[0] },
    { 0x198u, FOUNDERS_VV3, sizeof FOUNDERS_VV3 / sizeof FOUNDERS_VV3[0] },
    { 0x19Cu, FOUNDERS_VV4, sizeof FOUNDERS_VV4 / sizeof FOUNDERS_VV4[0] },
    { 0x1A4u, FOUNDERS_VV5, sizeof FOUNDERS_VV5 / sizeof FOUNDERS_VV5[0] },
};

static int is_founder(const unsigned int *entry) {
    int k;
    if (entry[0] != NAMED[g_game][0].from) {
        return 0;                                   /* a copy (twin, triplet): a birth */
    }
    for (k = 0; k < FOUNDER_SLOT[g_game].count; ++k) {
        if (entry[FOUNDER_SLOT[g_game].offset / 4] == FOUNDER_SLOT[g_game].values[k]) {
            return 1;
        }
    }
    return 0;
}

/* VV1/VV2: after the routine, `out` holds the first name; the record is
   array + index * stride.  The sex: +0x350 (A New Home) / +0x538 (The Lost
   Children), 2 for a woman -- the field the routine itself read. */
static void __cdecl after_out(const unsigned int *entry, unsigned char *array, unsigned int index, char *out) {
    const struct game_site *s = &SITES[g_game];
    unsigned char *record = array + index * s->stride;
    custom_first_name(out, s->room, *(int *)(record + (g_game == 1 ? 0x350u : 0x538u)) == 2);
    if (gets_a_last_name(entry)) {
        if (is_founder(entry)) {
            founder_last_name(out, s->room, *(int *)(record + s->family));
        } else {
            give_last_name(out, s->room, *(int *)(record + s->family));
        }
    } else if (!on_a_path(TEMPORARY[g_game], entry)) {
        give_arrival_last_name(out, s->room);   /* ARRIVALS */
    }
}

/* VV3-VV5: the routine wrote the name and the family into the villager; its
   sex is at +4, 1 for a woman (the field the routine itself read). */
static void __cdecl after_villager(const unsigned int *entry, unsigned char *villager) {
    const struct game_site *s = &SITES[g_game];
    custom_first_name((char *)(villager + s->name), s->room, *(int *)(villager + 4) == 1);
    if (gets_a_last_name(entry)) {
        if (is_founder(entry)) {
            founder_last_name((char *)(villager + s->name), s->room, *(int *)(villager + s->family));
        } else {
            give_last_name((char *)(villager + s->name), s->room, *(int *)(villager + s->family));
        }
    } else if (is_heathen_naming(entry)) {
        heathen_named(villager);            /* New Believers: one of the village's four (HEATHENS) */
    } else if (!on_a_path(TEMPORARY[g_game], entry)) {
        give_arrival_last_name((char *)(villager + s->name), s->room);   /* ARRIVALS */
    }
    families_flush_pending();               /* the four of a village whose slot is known now */
}

/* thiscall (array, index, out), ret 8: the routine, then the last name.
   Every register but eax is the routine's own on return; eax is too. */
static __declspec(naked) void wrap_out(void) {
    __asm {
        push ebp
        mov ebp, esp
        push ecx
        push dword ptr [ebp + 12]
        push dword ptr [ebp + 8]
        call dword ptr [g_trampoline]       /* ecx is still the array */
        pop ecx
        pushad
        push dword ptr [ebp + 12]
        push dword ptr [ebp + 8]
        push ecx
        lea eax, [ebp + 4]                  /* the routine's entry esp */
        push eax
        call after_out
        add esp, 16
        popad
        pop ebp
        ret 8
    }
}

/* thiscall (villager, family), ret 4. */
static __declspec(naked) void wrap_villager(void) {
    __asm {
        push ebp
        mov ebp, esp
        push ecx
        push dword ptr [ebp + 8]
        call dword ptr [g_trampoline]
        pop ecx
        pushad
        push ecx
        lea eax, [ebp + 4]                  /* the routine's entry esp */
        push eax
        call after_villager
        add esp, 8
        popad
        pop ebp
        ret 4
    }
}

static int readable(const void *at, size_t size) {
    MEMORY_BASIC_INFORMATION info;
    if (VirtualQuery(at, &info, sizeof(info)) != sizeof(info) || info.State != MEM_COMMIT
        || (info.Protect & (PAGE_NOACCESS | PAGE_GUARD))) {
        return 0;
    }
    return (const unsigned char *)at + size <= (const unsigned char *)info.BaseAddress + info.RegionSize;
}

/* The list as the game writes it: names separated (and ended) by commas.
   Exactly 50 names, none empty or longer than LONGEST_LAST. */
static int read_list(const char *list) {
    int count = 0;
    size_t length = 0;
    const char *p;
    if (!readable(list, 1)) {
        return 0;
    }
    for (p = list; ; ++p) {
        if (!readable(p, 1)) {
            return 0;
        }
        if (*p == ',' || *p == '\0') {
            if (length == 0) {
                if (*p == '\0') {
                    break;
                }
                return 0;
            }
            if (count == FAMILIES) {
                return 0;
            }
            memcpy(g_last[count], p - length, length);
            g_last[count][length] = '\0';
            ++count;
            length = 0;
            if (*p == '\0') {
                break;
            }
        } else if (++length > LONGEST_LAST) {
            return 0;
        }
    }
    return count == FAMILIES;
}

static int site_is_the_routine(const struct game_site *s) {
    const unsigned char *at = (const unsigned char *)(uintptr_t)s->routine;
    const unsigned char *push = (const unsigned char *)(uintptr_t)s->list_push;
    unsigned int pushed;
    if (!readable(at, sizeof s->prologue) || !readable(push, 5)) {
        return 0;
    }
    if (memcmp(at, s->prologue, sizeof s->prologue) != 0 || push[0] != 0x68) {
        return 0;
    }
    memcpy(&pushed, push + 1, 4);
    return pushed == s->list;
}

/* Every path's `from` follows an E8 call to the routine: the frames the
   offsets were worked out on. */
static int calls_are_the_creators(int game) {
    const struct named_path *p;
    for (p = NAMED[game]; p->from != 0; ++p) {
        const unsigned char *call = (const unsigned char *)(uintptr_t)(p->from - 5);
        unsigned int rel;
        if (!readable(call, 5) || call[0] != 0xE8) {
            return 0;
        }
        memcpy(&rel, call + 1, 4);
        if (p->from + rel != SITES[game].routine) {
            return 0;
        }
    }
    return 1;
}

static void site_bytes(const struct game_site *s, void (*wrapper)(void), unsigned char *out) {
    unsigned int rel = (unsigned int)((const unsigned char *)wrapper
                                      - ((const unsigned char *)(uintptr_t)s->routine + 5));
    out[0] = 0xE9;
    memcpy(out + 1, &rel, 4);
    out[5] = 0x90;
}

/* New Believers: the Heathen allocator's call to the fresh init (the frame
   HEATHENS reads), and the table load's first instruction. */
static int heathen_sites_are_the_games(void) {
    const unsigned char *call = (const unsigned char *)(uintptr_t)(NB_HEATHEN_FROM - 5);
    unsigned int rel;
    if (!readable(call, 5) || call[0] != 0xE8) {
        return 0;
    }
    memcpy(&rel, call + 1, 4);
    return NB_HEATHEN_FROM + rel == NB_FRESH_INIT;
}

/* THE CHOOSE-YOUR-FOUNDERS SCREEN ("Select 5 villagers": The Tree of Life and
   New Believers; the other three games seed their founders with no such
   screen).  Its draw writes each candidate's name on one line, centred under
   them, with the game's centred draw -- The Tree of Life 0x43B80A `call
   0x409BE0` (centres 97, 245, 398, 546, 698; y 0x91), New Believers 0x43E1EE
   `call 0x409EB0` (centres 202, 350, 503, 651, 803; y 0xDD), thiscall(holder;
   text, centre x, y, colour, font) ret 0x14.  The centres are at least 148
   pixels apart, so a "<first> <last>" name wider than that ran into its
   neighbour (live, 2026-11-20: "Pangai Temitope" / "Makawa Runako").  That one
   call comes here instead: a name the game's own width (font; text, 1.0)
   puts within FOUNDER_NAME_ROOM is drawn exactly as before; a wider one is
   broken at its spaces into lines that fit, each drawn with the same centred
   draw, centre, colour and font, one line height (font; 0) apart and centred
   on the stock line -- the whole name, never cut.  A single word wider than
   the room stays whole on its own line.  Written on its own after the naming
   detour (a site that is not stock leaves the screen as it was). */
struct founders_site {
    unsigned int call, centred, width, line_height;
};
static const struct founders_site FOUNDERS[GAMES + 1] = {
    { 0 }, { 0 }, { 0 }, { 0 },
    { 0x43B80Au, 0x409BE0u, 0x402430u, 0x402500u },                      /* The Tree of Life */
    { 0x43E1EEu, 0x409EB0u, 0x4023E0u, 0x4024B0u },                      /* New Believers */
};
#define FOUNDER_NAME_ROOM 140      /* the closest centres are 148 apart: a few pixels between neighbours */
#define FOUNDER_LINES 4
#define FOUNDER_LINE_MAX 96

typedef void (__fastcall *founder_centred_fn)(void *holder, void *edx, const char *text, int x, int y,
                                              unsigned int colour, void *font);
typedef int (__fastcall *founder_width_fn)(void *font, void *edx, const char *text, float scale);
typedef int (__fastcall *founder_line_height_fn)(void *font, void *edx, int unused);
static const struct founders_site *g_founders;

static void __fastcall founder_name(void *holder, void *edx, const char *text, int x, int y, unsigned int colour,
                                    void *font) {
    const struct founders_site *f = g_founders;
    founder_centred_fn centred = (founder_centred_fn)(uintptr_t)f->centred;
    founder_width_fn width = (founder_width_fn)(uintptr_t)f->width;
    char lines[FOUNDER_LINES][FOUNDER_LINE_MAX];
    char trial[FOUNDER_LINE_MAX];
    int count = 0, i, height, top;
    const char *p;
    (void)edx;
    /* No font of its own (the draw would use the holder's), no text, or a name that fits: the stock line. */
    if (font == NULL || text == NULL || strlen(text) >= FOUNDER_LINE_MAX
        || width(font, NULL, text, 1.0f) <= FOUNDER_NAME_ROOM) {
        centred(holder, NULL, text, x, y, colour, font);
        return;
    }
    lines[0][0] = '\0';
    for (p = text; *p != '\0';) {
        size_t n = 0;
        while (*p == ' ') {
            ++p;
        }
        while (p[n] != '\0' && p[n] != ' ') {
            ++n;
        }
        if (n == 0) {
            break;
        }
        if (count == 0) {
            count = 1;
        }
        if (lines[count - 1][0] == '\0') {
            memcpy(lines[count - 1], p, n);
            lines[count - 1][n] = '\0';
        } else {
            _snprintf(trial, sizeof trial, "%s %.*s", lines[count - 1], (int)n, p);
            trial[sizeof trial - 1] = '\0';
            if (width(font, NULL, trial, 1.0f) <= FOUNDER_NAME_ROOM || count == FOUNDER_LINES) {
                memcpy(lines[count - 1], trial, sizeof trial);
            } else {
                memcpy(lines[count], p, n);
                lines[count][n] = '\0';
                ++count;
            }
        }
        p += n;
    }
    if (count < 2) {
        centred(holder, NULL, text, x, y, colour, font);
        return;
    }
    height = ((founder_line_height_fn)(uintptr_t)f->line_height)(font, NULL, 0);
    if (height <= 0 || height > 64) {
        centred(holder, NULL, text, x, y, colour, font);
        return;
    }
    top = y - (count - 1) * height / 2;
    for (i = 0; i < count; ++i) {
        centred(holder, NULL, lines[i], x, top + i * height, colour, font);
    }
}

/* The founders screen's one call, written on its own: the call to the centred draw, or nothing. */
static void install_founders(int game) {
    const struct founders_site *f;
    unsigned char stock[5];
    unsigned int rel;
    vvfp_site_write w;
    if (game < 1 || game > GAMES || FOUNDERS[game].call == 0) {
        return;
    }
    f = &FOUNDERS[game];
    rel = f->centred - (f->call + 5u);
    stock[0] = 0xE8;
    memcpy(stock + 1, &rel, 4);
    if (!vvfp_site_holds(f->call, stock, sizeof stock)) {
        return;
    }
    g_founders = f;
    vvfp_site_branch(&w, f->call, sizeof stock, stock, 0xE8, (const void *)founder_name);
    if (!vvfp_install_sites(&w, 1)) {
        g_founders = NULL;
    }
}

/* THE MAUSOLEUM (The Tree of Life and New Believers; the owner, 2026-12-08: "put the last names on a new
   line ... in the mausoleum!!! (Not graves popup)", "And vv4 t[oo]").  The Mausoleum screen's grave draw --
   The Tree of Life 0x43CDF0, New Believers 0x43F6C0 (thiscall(list; index, centre x, y) ret 0xC, one grave
   of five to a row, the columns 144 apart, the rows 157) -- writes the dead one's name under the stone with
   the game's centred draw three times: two dark teal copies at (x - 1, y + 9) and (x + 2, y + 12), then the
   light one at (x, y + 10), each `push 0` for the font (the renderer's own, [[holder] + 0x5C]: Burweed, 27
   pixels a line) -- The Tree of Life 0x43CE9F 0x43CECA 0x43CEF2 `call 0x409BE0`, New Believers 0x43F76F
   0x43F79A 0x43F7C2 `call 0x409EB0`.  New Believers' Shrine to the Ancestors (VVFP Heathen Mausoleum.dll)
   is the same screen and draw.  The graves popup (a click on a grave) is another screen, left as it is.

   Those three calls come here instead.  A name with a last name -- a first word, then at least one more
   word that is not only a Roman numeral (Number Duplicate Names' "II") -- is drawn as two lines: the first
   name, and under it everything after it (the last name, a hyphenated or many-word one whole, and its
   numeral).  A name with no last name ("Kalani", "Kalani II") is the stock line.  The lines are centred
   on the stock x and, as a block, on the stock line, one line height less the font's three empty top rows
   apart (24 for Burweed: one line's lowest ink never meets the next's highest), so both stay on the
   grave's plinth and under it, above the next row's stone, and the last row still fits the list when it
   is scrolled to its end.  A line wider than the grave (MEMORIAL_ROOM) that has spaces -- only a typed
   name can be -- is broken again at its spaces, so it does not run into the next grave; a single word
   stays whole.  The whole name is always drawn, never cut.  Written on its own after the naming detour,
   all three sites or none (a site that is not stock leaves the screen as it was). */
struct memorial_site {
    unsigned int calls[3], centred, width, line_height;
};
static const struct memorial_site MEMORIAL[GAMES + 1] = {
    { { 0 } }, { { 0 } }, { { 0 } }, { { 0 } },
    { { 0x43CE9Fu, 0x43CECAu, 0x43CEF2u }, 0x409BE0u, 0x402430u, 0x402500u },  /* The Tree of Life */
    { { 0x43F76Fu, 0x43F79Au, 0x43F7C2u }, 0x409EB0u, 0x4023E0u, 0x4024B0u },  /* New Believers */
};
#define MEMORIAL_ROOM 140          /* the graves are 144 pixels wide and side by side: a few pixels between */
#define MEMORIAL_LINES 3
#define MEMORIAL_LINE_MAX 64
#define MEMORIAL_TOP_ROWS 3        /* the empty rows above every glyph of the games' two fonts */
static const struct memorial_site *g_memorial;

/* A word of Roman numeral letters only (I V X L C D M): Number Duplicate Names' numeral. */
static int memorial_numeral(const char *p, size_t n) {
    size_t i;
    if (n == 0) {
        return 0;
    }
    for (i = 0; i < n; ++i) {
        if (strchr("IVXLCDM", p[i]) == NULL) {
            return 0;
        }
    }
    return 1;
}

/* The two lines of a grave's name: 1 with `first` (the first word) and `rest` (everything after it, its
   spaces between words kept), or 0 -- no last name, or no name to split -- for the stock line. */
static int memorial_split(const char *name, char *first, char *rest, size_t cap) {
    const char *p, *end, *w;
    size_t n, len;
    int has_last = 0;
    if (name == NULL || cap == 0) {
        return 0;
    }
    len = strlen(name);
    if (len >= cap) {
        return 0;
    }
    while (len > 0 && name[len - 1] == ' ') {
        --len;
    }
    for (n = 0; n < len && name[n] != ' '; ++n) {
    }
    if (n == 0 || n >= len) {
        return 0;
    }
    p = name + n;
    while (*p == ' ') {
        ++p;
    }
    end = name + len;
    for (w = p; w < end;) {
        size_t k = 0;
        while (w + k < end && w[k] != ' ') {
            ++k;
        }
        if (k > 0 && !memorial_numeral(w, k)) {
            has_last = 1;
        }
        w += k;
        while (w < end && *w == ' ') {
            ++w;
        }
    }
    if (!has_last) {
        return 0;
    }
    memcpy(first, name, n);
    first[n] = '\0';
    memcpy(rest, p, (size_t)(end - p));
    rest[end - p] = '\0';
    return 1;
}

/* The lines a grave's name is drawn in (1 = the stock line): the first name, then the rest -- broken
   again at its spaces only where it is wider than the room, words never cut. */
static int memorial_lines(const char *name, void *font, founder_width_fn width,
                          char lines[MEMORIAL_LINES][MEMORIAL_LINE_MAX]) {
    char rest[MEMORIAL_LINE_MAX], trial[MEMORIAL_LINE_MAX];
    const char *p;
    int count;
    if (!memorial_split(name, lines[0], rest, MEMORIAL_LINE_MAX)) {
        return 1;
    }
    count = 2;
    if (width(font, NULL, rest, 1.0f) <= MEMORIAL_ROOM) {
        memcpy(lines[1], rest, sizeof rest);
        return count;
    }
    lines[1][0] = '\0';
    for (p = rest; *p != '\0';) {
        size_t n = 0;
        while (*p == ' ') {
            ++p;
        }
        while (p[n] != '\0' && p[n] != ' ') {
            ++n;
        }
        if (n == 0) {
            break;
        }
        if (lines[count - 1][0] == '\0') {
            memcpy(lines[count - 1], p, n);
            lines[count - 1][n] = '\0';
        } else {
            _snprintf(trial, sizeof trial, "%s %.*s", lines[count - 1], (int)n, p);
            trial[sizeof trial - 1] = '\0';
            if (width(font, NULL, trial, 1.0f) <= MEMORIAL_ROOM || count == MEMORIAL_LINES) {
                memcpy(lines[count - 1], trial, sizeof trial);
            } else {
                memcpy(lines[count], p, n);
                lines[count][n] = '\0';
                ++count;
            }
        }
        p += n;
    }
    return count;
}

static void __fastcall memorial_name(void *holder, void *edx, const char *text, int x, int y, unsigned int colour,
                                     void *font) {
    const struct memorial_site *m = g_memorial;
    founder_centred_fn centred = (founder_centred_fn)(uintptr_t)m->centred;
    char lines[MEMORIAL_LINES][MEMORIAL_LINE_MAX];
    void *f = font;
    int count, i, height, top;
    (void)edx;
    /* The font the centred draw itself would use: its own, else the renderer's ([[holder] + 0x5C]). */
    if (f == NULL && holder != NULL && *(void **)holder != NULL) {
        f = *(void **)((unsigned char *)*(void **)holder + 0x5C);
    }
    if (f == NULL || text == NULL) {
        centred(holder, NULL, text, x, y, colour, font);
        return;
    }
    count = memorial_lines(text, f, (founder_width_fn)(uintptr_t)m->width, lines);
    height = count > 1 ? ((founder_line_height_fn)(uintptr_t)m->line_height)(f, NULL, 0) - MEMORIAL_TOP_ROWS : 0;
    if (count < 2 || height <= 0 || height > 64) {
        centred(holder, NULL, text, x, y, colour, font);
        return;
    }
    top = y - (count - 1) * height / 2;
    for (i = 0; i < count; ++i) {
        centred(holder, NULL, lines[i], x, top + i * height, colour, font);
    }
}

/* The Mausoleum's three name calls, written on their own: all three, or none. */
static void install_memorial(int game) {
    const struct memorial_site *m;
    unsigned char stock[3][5];
    vvfp_site_write w[3];
    int i;
    if (game < 1 || game > GAMES || MEMORIAL[game].centred == 0) {
        return;
    }
    m = &MEMORIAL[game];
    for (i = 0; i < 3; ++i) {
        unsigned int rel = m->centred - (m->calls[i] + 5u);
        stock[i][0] = 0xE8;
        memcpy(stock[i] + 1, &rel, 4);
        if (!vvfp_site_holds(m->calls[i], stock[i], sizeof stock[i])) {
            return;
        }
    }
    g_memorial = m;
    for (i = 0; i < 3; ++i) {
        vvfp_site_branch(&w[i], m->calls[i], sizeof stock[i], stock[i], 0xE8, (const void *)memorial_name);
    }
    if (!vvfp_install_sites(w, 3)) {
        g_memorial = NULL;
    }
}

static int install(int game) {
    const struct game_site *s;
    unsigned char bytes[6], load_bytes[6];
    unsigned char *page;
    unsigned int back;
    vvfp_site_write w[2];
    int sites = 1;
    if (game < 1 || game > GAMES) {
        return 0;
    }
    if (install_state != 0) {
        return install_state == 1;
    }
    install_state = -1;
    s = &SITES[game];
    if (!site_is_the_routine(s) || !calls_are_the_creators(game)
        || !read_list((const char *)(uintptr_t)s->list) || (game == 5 && !heathen_sites_are_the_games())) {
        return 0;
    }
    /* The trampolines: the routine's own `sub esp, imm32`, then jmp back
       (and, New Believers, 0x46FA20's first six bytes, then jmp back) --
       built read/write, sealed read/execute (never both at once). */
    page = vvfp_code_page_alloc(32);
    if (page == NULL) {
        return 0;
    }
    memcpy(page, s->prologue, sizeof s->prologue);
    page[6] = 0xE9;
    back = (unsigned int)((s->routine + 6) - ((unsigned int)(uintptr_t)page + 11));
    memcpy(page + 7, &back, 4);
    memcpy(page + 16, NB_LOAD_PROLOGUE, sizeof NB_LOAD_PROLOGUE);
    page[22] = 0xE9;
    back = (unsigned int)((NB_LOAD + 6) - ((unsigned int)(uintptr_t)page + 27));
    memcpy(page + 23, &back, 4);
    if (!vvfp_code_page_seal(page, 32)) {
        return 0;                          /* (the page is freed) */
    }
    g_trampoline = page;
    g_game = game;
    site_bytes(s, s->stride != 0 ? wrap_out : wrap_villager, bytes);
    vvfp_site_bytes(&w[0], s->routine, sizeof bytes, s->prologue, bytes);
    if (game == 5) {
        unsigned int rel = (unsigned int)((const unsigned char *)wrap_load - ((const unsigned char *)(uintptr_t)NB_LOAD + 5));
        g_load_trampoline = page + 16;
        load_bytes[0] = 0xE9;
        memcpy(load_bytes + 1, &rel, 4);
        load_bytes[5] = 0x90;
        vvfp_site_bytes(&w[1], NB_LOAD, sizeof load_bytes, NB_LOAD_PROLOGUE, load_bytes);
        sites = 2;
    }
    if (!vvfp_install_sites(w, sites)) {   /* native/shared/install_sites.h: both, or none */
        g_trampoline = NULL;
        g_load_trampoline = NULL;
        g_game = 0;
        VirtualFree(page, 0, MEM_RELEASE);
        return 0;
    }
    install_state = 1;
    install_founders(game);
    install_memorial(game);
    return 1;
}

/* Called once by "VVFP Startup.dll" as the game opens. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    (void)shipped;
    (void)install(game);
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
