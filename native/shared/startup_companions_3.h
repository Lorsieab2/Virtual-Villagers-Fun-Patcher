/* The third word of companions: started by "VVFP More Companions.dll" (native/vvfp_more_companions), itself a
   second-word companion (native/shared/startup_companions_2.h), because the second word is nearly full (the owner,
   2026-11-17: the new multiplier sliders each need a companion of their own).

   The patcher writes the bits of the third-word companions a build ships, as one decimal number, into "VVFP More
   Companions.txt" beside them, and ships "VVFP More Companions.dll" with the build whenever that number is not 0
   (src/vv_fun_patcher.py, STARTUP_LOADER_COMPANIONS_3).  Bit i is VVFP_STARTUP_COMPANIONS_3[i].  The order is a
   contract with the patcher (pinned by tests/test_more_companions.py): APPEND ONLY -- never reorder, rename or remove
   an entry.

   Each is started as the other words' companions are: loaded by its full path from the patcher's folder, then its
   VvfpStartup(game, shipped) called with the FIRST word, a fault in it abandoned. */
#ifndef VVFP_STARTUP_COMPANIONS_3_H
#define VVFP_STARTUP_COMPANIONS_3_H

static const char *const VVFP_STARTUP_COMPANIONS_3[] = {
    /* Hungrier Villagers (all five games): a meal multiplier whose 2 x N is not whole food (0.1x, 0.3x, 1.7x ...)
       takes 2 x N food on average (the patcher window's slider, read from VVFP Meal Scale.txt beside it). */
    "VVFP Meal Scale.dll",
    /* The 0.1x-10x sliders (all five games; the owner, 2026-11-17), each reading its number from the .txt of
       its own name beside it (native/shared/slider_scale.h): Collectible and Mushroom Frequency, Food Gained per
       Food Source, Tech Point Gain Rate, Skill Practice Success Chance, Age and Nursing Timer Speed. */
    "VVFP Collectible Frequency.dll",
    "VVFP Food Gain.dll",
    "VVFP Tech Gain.dll",
    "VVFP Skill Success.dll",
    "VVFP Age Speed.dll",
    /* Fix Vanilla Bugs (A New Home, The Lost Children): herb study Healing practice (second word full: moved here at the v1.35.97 merge) */
    "VVFP Herb Study.dll",
    /* Village Solidarity (all five games): the village's 0-100 score (second word full: moved here at the v1.35.97 merge) */
    "VVFP Village Solidarity.dll",
    /* Cloth Sacks for Yellow Fruit (The Tree of Life) (second word full: moved here at the v1.35.97 merge) */
    "VVFP VV4 Cloth Sacks.dll",
    /* Up to 99 Cutting Tools/Soap/Cloth (The Tree of Life) (second word full: moved here at the v1.35.97 merge) */
    "VVFP VV4 Supply Cap.dll",
    /* Fix Vanilla Bugs (The Tree of Life): no tool used on an empty source (second word full: moved here at the v1.35.97 merge) */
    "VVFP VV4 Empty Sources.dll",
    /* Fog of Doom Lets Red and Orange Heathens Listen (New Believers): in the Fog of Doom, a believer dropped on a Heathen in
       the orange or red mask with Faith below -10 starts the stock listening. */
    "VVFP Fog Listening.dll",
    /* Fix Vanilla Bugs (The Tree of Life): the broken piers' ten hole sprites drawn from the owner's redrawn pictures
       (separate files in Images) instead of the stock ones (second word full: placed here at the v1.35.97 merge). */
    "VVFP VV4 Pier Holes.dll",
    /* Practicing Devotion Builds Faith and Divine Energy (New Believers): each Devotion skill check of a believer gives
       a 1 in 10 chance of Faith +1 and a separate 1 in 10 chance of Divine Energy +1 (the owner, 2026-11-21). */
    "VVFP Devotion Faith.dll",
    /* Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life): three or more mastered skills
       give the Esteemed Elder title on the villager panel and the grave, as The Secret City and New Believers do
       (the owner, 2026-11-22). */
    "VVFP Esteemed Elders.dll",
    /* The four Heathen aging rows (New Believers): Heathens who age and die of old age, are replaced at once, and
       (the tribe row) have children; each row's flag file says which (the owner, 2026-11-22). */
    "VVFP Heathen Aging.dll",
    /* X Buttons to Remove Chosen Founders (The Tree of Life, New Believers): an X beside each chosen villager on the
       Select 5 villagers screen sends them away so another can be picked (the owner, 2026-11-24). */
    "VVFP Founder X Buttons.dll",
    /* Max Divine Energy Continues to Increase (New Believers): the Divine Energy cap is no longer held at 1,000, and
       the HUD's bar shows a cap above 1,000 in proportion (the owner, 2026-11-25). */
    "VVFP Divine Energy Cap.dll",
    /* 0.1-10x Weather Changes (The Secret City, The Tree of Life, New Believers): each spell of weather lasts its
       normal length divided by the slider's number (VVFP Weather Frequency.txt beside it; the owner, 2026-11-25). */
    "VVFP Weather Frequency.dll",
    /* 0.1-10x Divine Energy Gain (New Believers): the believers' Divine Energy earnings times the slider's number (VVFP
       Divine Energy Gain.txt beside it; the owner, 2026-11-25). */
    "VVFP Divine Energy Gain.dll",
    /* Fix Vanilla Bugs (all five games): the picture no longer freezes when a maximized or full screen game window
       comes back from being minimized (SDL 2.0.3 never told its renderer the window was back; the owner, 2026-11-26). */
    "VVFP Window Restore.dll",
    /* Heathen Tribe Expansion and Evolution (New Believers, v1.35.101): the Heathens' sickness, Heathen doctors, show
       actions and skill practice (VVFP Heathen Tribe Evolution.txt beside it; the owner, 2026-11-26).  Bit 21. */
    "VVFP Heathen Life.dll",
    /* Heathen Tribe Expansion and Evolution, and Former Villagers Among the Heathens Leave Skeletons (New Believers,
       v1.35.101): the Shrine to the Ancestors, the Heathens' own graves at the mud hut (the owner, 2026-11-26).
       Bit 22. */
    "VVFP Heathen Mausoleum.dll",
    /* Villagers Dropped on an Unfinished Statue May Honor (New Believers): a believer dropped on the statue while its
       next stage waits for technology Honors or is Confused, 1 in 2 each (the owner, 2026-11-27).  Bit 23. */
    "VVFP Statue Honoring.dll",
    /* Sharp Full Screen Picture (4K Filter) (all five games): the game's picture drawn sharp at the screen's
       own size by a Direct3D 9Ex device of its own (the owner, 2026-11-26/27).  Bit 24. */
    "VVFP Sharp Picture.dll",
    /* Skin Tones (The Secret City, The Tree of Life, New Believers so far): each villager's skin tone, kept, handed
       down by the head rule and drawn from that tone's copy of the head and body sheets (the owner, 2026-11-26).
       Bit 25 (23 is Statue Honoring, PR #898; 24 the 4K filter's Sharp Picture). */
    "VVFP Skin Tones.dll",
    /* Big Game Window (A New Home, The Lost Children, The Secret City, The Tree of Life): the game's window opens at
       New Believers' size, 1024x768 (the owner, 2026-12-05: always big).  Bit 26: after Window Restore (bit 20),
       which starts the full screen mouse fix it needs, and after the 4K filter (bit 24), which sizes the window
       itself when installed. */
    "VVFP Big Window.dll",
    /* No Racing or Jumping Contest (The Tree of Life, New Believers): a child dropped on a child no longer starts
       Racing! or Jumping contest (the owner, 2026-12-07).  Bit 27. */
    "VVFP No Racing.dll",
    /* Heathen Masks on the Shrine to the Ancestors, and Masks on the Mausoleum's Graves (New Believers): a grave's
       portrait wears the mask its villager wore in life, the game's own mask art (the owner, 2026-12-07).  Bit 28. */
    "VVFP Grave Masks.dll",
    /* All Children Collect a Dropped-On Item (all five games): dropping one child on a mushroom or collectible
       credits every child once and sends the others to run over for show (the owner, 2026-12-07).  Bit 29. */
    "VVFP All Children Collect.dll",
    /* Recharge God Powers (New Believers): a Recharge button on the Tech screen fills Divine Energy to its cap for
       2,000 tech points (the owner, 2026-12-07).  Bit 30. */
    "VVFP Recharge God Powers.dll",
    /* Polish the Tribute Statue (New Believers): once the statue is finished, believers who practice Building may
       polish it for practice (the owner, 2026-12-07).  Bit 31. */
    "VVFP Statue Polishing.dll",
    /* APPEND ONLY (see above). */
};
#define VVFP_STARTUP_COMPANION_COUNT_3 \
    (sizeof VVFP_STARTUP_COMPANIONS_3 / sizeof VVFP_STARTUP_COMPANIONS_3[0])

#endif /* VVFP_STARTUP_COMPANIONS_3_H */
