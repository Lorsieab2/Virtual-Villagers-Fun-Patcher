/* The fourth word of companions: started by "VVFP More Companions.dll" after the third (startup_companions_3.h),
   whose 32 bits are all in use.  Entry i is bit i; the patcher (src/vv_fun_patcher.py STARTUP_LOADER_COMPANIONS_4,
   the same names in the same order) writes the bits of the ones a build ships as the second line of
   "VVFP More Companions.txt".  APPEND ONLY: an entry's place is its bit. */
#ifndef VVFP_STARTUP_COMPANIONS_4_H
#define VVFP_STARTUP_COMPANIONS_4_H

static const char *const VVFP_STARTUP_COMPANIONS_4[] = {
    /* Custom Stuff (all five games; the owner, 2026-11-19 and 2026-12-27): the player's own names, added to the
       game's.  Bit 0; after Last Names (the first word) and Unicode Text (the second), whose routines it uses. */
    "VVFP Custom Names.dll",
    /* Custom Stuff: the player's own likes and dislikes, each with one of the game's effects or none.  Bit 1. */
    "VVFP Custom Likes.dll",
    /* Time Controls (all five games; the owner, 2026-12-30): the Options screen's button and the 5x and 10x clock.
       Bit 2. */
    "VVFP Time Controls.dll",
    /* Fraternal Twins and Triplets (all five games; the owner, 2026-12-30): half the multiple births are fraternal.
       Bit 3. */
    "VVFP Fraternal Twins.dll",
    /* APPEND ONLY (see above). */
};
#define VVFP_STARTUP_COMPANION_COUNT_4 \
    (sizeof VVFP_STARTUP_COMPANIONS_4 / sizeof VVFP_STARTUP_COMPANIONS_4[0])

#endif /* VVFP_STARTUP_COMPANIONS_4_H */
