/* skin_tone_twins.h -- the Twins and triplets rule of the skin tones, shared by "VVFP Skin Tones.dll"
   (native/vvfp_skin_tones/vvfp_skin_tones.c), its harness and Parentage Export's Birth record line
   (native/shared/skin_tone.h, VVFP_SKIN_TONE_LOGS).  src/vv_skin_tones.py holds the same rule for the patcher's
   Python; tests/test_skin_tones.py holds the two together.  Kept apart from skin_tone_rules.h so the companions that
   only draw or choose a tone are built exactly as before.

   TWINS AND TRIPLETS (the owner, 2026-12-08: "twins and triplets can get either the same skin tone, inherit from
   parents or random skin tone!!! (PUT A SETTING IN SKIN TONE SETTINGS!!!!!!!!) FOR OWNERS DEFAULTS  EQUAL CHANCE OF
   ALL 3 OUTCOMES", then "OH AND PUT A SLIDER SO WE CAN ADJUST THE CHANCE OF EACH OUTCOME!!!!! 0-100").  Three
   sliders in the row's Settings window, 0..100 each; VVFP_SKIN_TONE_TWINS_FILE holds them as "<same> <inherit>
   <random>" (missing or unreadable: 100 0 0, the rule before).  Each multiple birth rolls ONE outcome for all its
   extra babies, each outcome's chance its slider over the sum of the three; all three 0: Same tone.
     SAME     every extra baby copies the first baby's tone
     INHERIT  each extra baby rolls on its own by the newborn rule (the head rule, Random inheritance included)
     RANDOM   each extra baby gets any of the eleven, each as likely
   The first baby is never changed by it. */
#ifndef VVFP_SKIN_TONE_TWINS_H
#define VVFP_SKIN_TONE_TWINS_H

#include "skin_tone_rules.h"

#define VVFP_SKIN_TONE_TWINS_FILE "VVFP Skin Tones Twins.txt"
#define VVFP_SKIN_TONE_TWINS_SAME 1
#define VVFP_SKIN_TONE_TWINS_INHERIT 2
#define VVFP_SKIN_TONE_TWINS_RANDOM 3
#define VVFP_SKIN_TONE_TWINS_MAX 100u
/* Each outcome as the Settings window and the logs name it (src/vv_skin_tones.py TWINS_NAMES). */
#define VVFP_SKIN_TONE_TWINS_NAMES { "Same tone", "Each inherits from the parents", "Each random" }

/* The birth's one outcome: the weights `same`, `inherit`, `random` (each held to 0..100) and the roll `roll`, any
   unsigned number.  VVFP_SKIN_TONE_TWINS_SAME, _INHERIT or _RANDOM. */
static __inline int vvfp_skin_tone_twins_outcome(unsigned int same, unsigned int inherit, unsigned int random,
                                                 unsigned int roll) {
    unsigned int sum;
    same = same > VVFP_SKIN_TONE_TWINS_MAX ? VVFP_SKIN_TONE_TWINS_MAX : same;
    inherit = inherit > VVFP_SKIN_TONE_TWINS_MAX ? VVFP_SKIN_TONE_TWINS_MAX : inherit;
    random = random > VVFP_SKIN_TONE_TWINS_MAX ? VVFP_SKIN_TONE_TWINS_MAX : random;
    sum = same + inherit + random;
    if (sum == 0u) {
        return VVFP_SKIN_TONE_TWINS_SAME;
    }
    roll %= sum;
    if (roll < same) {
        return VVFP_SKIN_TONE_TWINS_SAME;
    }
    return roll < same + inherit ? VVFP_SKIN_TONE_TWINS_INHERIT : VVFP_SKIN_TONE_TWINS_RANDOM;
}

/* The three weights in the first `length` bytes of `text`: whole numbers 0..100 apart by spaces, tabs or commas.
   1 when all three were read (each held to 0..100); otherwise 0 and `out` is 100 0 0. */
static __inline int vvfp_skin_tone_twins_parse(const char *text, unsigned int length, unsigned int out[3]) {
    unsigned int i = 0, k;
    for (k = 0; k < 3; ++k) {
        unsigned int value = 0, digits = 0;
        while (i < length && (text[i] == ' ' || text[i] == '\t' || text[i] == ',')) {
            ++i;
        }
        for (; i < length && text[i] >= '0' && text[i] <= '9'; ++i) {
            if (value <= VVFP_SKIN_TONE_TWINS_MAX) {
                value = value * 10u + (unsigned int)(text[i] - '0');
            }
            ++digits;
        }
        if (digits == 0u) {
            out[0] = VVFP_SKIN_TONE_TWINS_MAX;
            out[1] = out[2] = 0u;
            return 0;
        }
        out[k] = value > VVFP_SKIN_TONE_TWINS_MAX ? VVFP_SKIN_TONE_TWINS_MAX : value;
    }
    return 1;
}

/* A second or third baby's tone by the birth's twins outcome: `first` the first baby's tone; `father`, `mother`,
   `random_percent` and the rolls as vvfp_skin_tone_newborn's (skin_tone_rules.h).  Always a tone when `first` is
   one. */
static __inline int vvfp_skin_tone_extra_baby(int game, int outcome, int first, int father, int mother,
                                              unsigned int random_percent, unsigned int rr, unsigned int r100,
                                              unsigned int r3, unsigned int rn) {
    if (outcome == VVFP_SKIN_TONE_TWINS_INHERIT) {
        return vvfp_skin_tone_newborn(game, father, mother, random_percent, rr, r100, r3, rn);
    }
    if (outcome == VVFP_SKIN_TONE_TWINS_RANDOM) {
        return vvfp_skin_tone_at(game, (int)(rn % (unsigned int)VVFP_SKIN_TONE_SCALE) + 1);
    }
    return first;
}

#endif /* VVFP_SKIN_TONE_TWINS_H */
