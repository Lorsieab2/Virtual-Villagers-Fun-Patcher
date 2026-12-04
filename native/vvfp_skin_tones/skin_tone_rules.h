/* skin_tone_rules.h -- the numbers and the one rule of the skin tones, shared by "VVFP Skin Tones.dll"
   (native/vvfp_skin_tones/vvfp_skin_tones.c), its harness and whoever asks it.  src/vv_skin_tones.py holds the
   same numbers for the patcher's Python; tests/test_skin_tones.py holds the two together.

   A TONE.  0: none kept yet (drawn with the game's own art).  1..VVFP_SKIN_TONE_COUNT: light to dark, the
   owner's ten, Porcelain to Ebony (2026-11-26).  15: the game's own art ("Default/Base Game"), a tone like the
   others since 2026-12-04 (THE SCALE below).

   THE KEPT BYTES (two per villager, in the Head Looks' file shape with the magic 'VST2').  The second is
   the villager's BIRTH TONE: the tone they were born with or first given (0: none), which "Reset to birth
   tone" puts back.  Of the first, the low four bits
   are the villager's tone; the high four are, on a carrying mother, HER BABY'S tone, rolled once at the
   conception (0: none).  The held baby is drawn with it and the newborn is given it unchanged (the owner:
   "baby sprites need skin tones too", decided at the conception so it never changes).

   INHERITANCE.  The owner, 2026-11-26: "babies conceived from two parents inherit skin tones same as head
   rules."  The later games' creators roll a newborn's head as (The Lost Children 0x44CBAB, The Secret City
   0x4564A7, The Tree of Life 0x45F235, New Believers 0x46853A):
       rand(100) >= 5 and a parent's value not 0:  (father + mother) / 2 + rand(3) - 1, held to the range
       otherwise:                                  any value, each as likely
   vvfp_skin_tone_inherit is that rule on the tone's RANK (THE SCALE below), held to 1..SCALE.  A New Home's stock creator
   0x43C350 rolls a newborn's head at random and reads no parent; A New Home's own head rule is the
   patcher's Genetics (native/vv1_genetics/vv1_genetics.c), which is this same rule: 5 in 100 any head,
   otherwise (father + mother) / 2 rounded down + rand(3) - 1, held to the range, the mother's alone when
   the father is not known (tests/test_skin_tones.py compares the two).  So A New Home's tones use it too,
   with or without Genetics.  Its father is the one "VVFP VV1 Parentage.dll" captured at the conception,
   handed to VvfpSkinToneConceived by Parentage Export.  A parent whose tone is not known counts as the
   other parent's; with neither known the tone is random, as the head is. */
#ifndef VVFP_SKIN_TONE_RULES_H
#define VVFP_SKIN_TONE_RULES_H

#define VVFP_SKIN_TONES_DLL "VVFP Skin Tones.dll"
#define VVFP_SKIN_TONE_COUNT 10
#define VVFP_SKIN_TONE_NONE 0
#define VVFP_SKIN_TONE_GAMES_OWN 15
#define VVFP_SKIN_TONE_WORD "skin tone"         /* "Old skin tone" / "New skin tone" in "Appearance changed" */
#define VVFP_SKIN_TONE_GAMES_OWN_NAME "Default/Base Game"   /* the owner, 2026-12-04 */

/* THE SCALE (the owner, 2026-12-04: "Game default's skin tone is considered a tone ... it can be inherited by
   villagers too.", then "i think default should be skin tone 1, then porcelain etc.").  The game's own art (15,
   "Default/Base Game") is an eleventh tone and the FIRST on the scale in every game, then Porcelain, Fair and
   the rest light to dark.  A RANK is a place on that scale, 1..VVFP_SKIN_TONE_SCALE; inheritance and the
   random rolls work on ranks. */
#define VVFP_SKIN_TONE_SCALE (VVFP_SKIN_TONE_COUNT + 1)

/* 1 when `tone` is a tone a villager can have: 1..COUNT or 15. */
static __inline int vvfp_skin_tone_is(int tone) {
    return (tone >= 1 && tone <= VVFP_SKIN_TONE_COUNT) || tone == VVFP_SKIN_TONE_GAMES_OWN;
}

/* The game's own art's rank in `game`: first in every game (the owner, 2026-12-04). */
static __inline int vvfp_skin_tone_base_rank(int game) {
    (void)game;
    return 1;
}

/* `tone`'s rank in `game`, or 0 when it is not a tone. */
static __inline int vvfp_skin_tone_rank(int game, int tone) {
    int base = vvfp_skin_tone_base_rank(game);
    if (tone == VVFP_SKIN_TONE_GAMES_OWN) {
        return base;
    }
    if (tone < 1 || tone > VVFP_SKIN_TONE_COUNT) {
        return 0;
    }
    return tone < base ? tone : tone + 1;
}

/* The tone at `rank` (held to 1..SCALE) in `game`. */
static __inline int vvfp_skin_tone_at(int game, int rank) {
    int base = vvfp_skin_tone_base_rank(game);
    rank = rank < 1 ? 1 : rank > VVFP_SKIN_TONE_SCALE ? VVFP_SKIN_TONE_SCALE : rank;
    return rank == base ? VVFP_SKIN_TONE_GAMES_OWN : rank < base ? rank : rank - 1;
}

/* THE PREFERRED SKIN TONE (the owner, 2026-11-28: "Preferred skin tone" in the row's Settings window).  The
   patcher writes it beside the companions as VVFP_SKIN_TONE_CHOICE_FILE: "0" for no preference, else the tone
   1..COUNT or 15 (Default/Base Game).  With a tone chosen, VVFP_SKIN_TONE_PREFERRED_PERCENT of the villagers
   given a RANDOM tone (founders, arrivals, event and cheat villagers, villagers already there with no tone and
   no known parents) get it, and the rest one of the other ten, each as likely.  With none, each of the eleven
   is as likely.  Babies never: they inherit by the head rule below. */
#define VVFP_SKIN_TONE_CHOICE_FILE "VVFP Skin Tones.txt"
#define VVFP_SKIN_TONE_PREFERRED_PERCENT 80u    /* 4 in 5 */

/* RANDOM INHERITANCE (the owner, 2026-12-04: "random inheritance = instead of following the head rules
   inheritance, villagers get randomly assigned a random skin tone when born, including games own" with "a
   slider attached to it: chance of random skin tone").  VVFP_SKIN_TONE_RANDOM_FILE holds the chance, "0".."100"
   percent; missing, unreadable or 0: off (every baby by the head rule).  A baby is rolled once, at the
   conception: that share get any of the eleven, each as likely; the rest the head rule.  Twins and triplets
   still copy the first. */
#define VVFP_SKIN_TONE_RANDOM_FILE "VVFP Skin Tones Random Inheritance.txt"

/* A randomly made villager's tone in `game`.  `preferred`: 0 none, else a tone (1..COUNT or 15).  r100 and
   rn: the rolls rand(100) and rand(SCALE), any unsigned numbers.  Always a tone. */
static __inline int vvfp_skin_tone_random(int game, int preferred, unsigned int r100, unsigned int rn) {
    int want = vvfp_skin_tone_rank(game, preferred), other;
    if (want == 0) {
        return vvfp_skin_tone_at(game, (int)(rn % (unsigned int)VVFP_SKIN_TONE_SCALE) + 1);
    }
    if (r100 % 100u < VVFP_SKIN_TONE_PREFERRED_PERCENT) {
        return preferred;
    }
    other = (int)(rn % (unsigned int)(VVFP_SKIN_TONE_SCALE - 1)) + 1;     /* one of the other ten */
    return vvfp_skin_tone_at(game, other >= want ? other + 1 : other);
}

/* Each tone's own name, light to dark (src/vv_skin_tones.py TONE_TABLE). */
#define VVFP_SKIN_TONE_NAMES { \
    "Porcelain", "Fair", "Light golden", "Light olive", "Copper", "Warm brown", "Medium brown", "Deep brown", \
    "Dark", "Ebony" }

/* A newborn's tone in `game` by the head rule on ranks.  `father`, `mother`: tones (1..COUNT or 15), anything
   else for not known.  r100, r3 and rn are the rolls rand(100), rand(3) and rand(SCALE), any unsigned numbers.
   Always a tone. */
static __inline int vvfp_skin_tone_inherit(int game, int father, int mother, unsigned int r100, unsigned int r3,
                                           unsigned int rn) {
    int rank;
    father = vvfp_skin_tone_rank(game, father);
    mother = vvfp_skin_tone_rank(game, mother);
    if (r100 % 100u < 5u || (father == 0 && mother == 0)) {
        return vvfp_skin_tone_at(game, (int)(rn % (unsigned int)VVFP_SKIN_TONE_SCALE) + 1);
    }
    if (father == 0) {
        father = mother;
    }
    if (mother == 0) {
        mother = father;
    }
    rank = (father + mother) / 2 + (int)(r3 % 3u) - 1;
    return vvfp_skin_tone_at(game, rank);
}

/* A newborn's tone with Random Inheritance's chance `random_percent` (0..100; 0 off): rr is one more roll,
   rand(100).  Always a tone. */
static __inline int vvfp_skin_tone_newborn(int game, int father, int mother, unsigned int random_percent,
                                           unsigned int rr, unsigned int r100, unsigned int r3, unsigned int rn) {
    if (rr % 100u < random_percent) {
        return vvfp_skin_tone_at(game, (int)(rn % (unsigned int)VVFP_SKIN_TONE_SCALE) + 1);
    }
    return vvfp_skin_tone_inherit(game, father, mother, r100, r3, rn);
}

#endif /* VVFP_SKIN_TONE_RULES_H */
