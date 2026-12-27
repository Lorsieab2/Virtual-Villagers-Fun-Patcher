# Heathen Tribe Expansion and Evolution -- the owner's decisions (2026-11-26)

These settle the 18 questions in `heathen-tribe-expansion-design.md` section 2. Where the owner changed a
recommendation, the owner's words are quoted. Everything not changed is the design's recommendation. Ships in
v1.35.101 ("everything waits in one release"). Default: OFF in Default Patches and Select All, **ON in Owner's
Defaults** (owner: "the heathen expansion = default on in owners defaults").

Owner's standing rules that apply: villagers are villagers regardless of gender (no sex gate on anything but
conception itself); the logs record Heathens too; Heathens never count in the Village Statistics; when Heathens
die with skeletons they go in the mud hut memorial, only if their faction is Heathen.

| # | Decision |
|---|---|
| 1 | Births and arrivals run at the slider rates before The Last Heathen; the row text says in bold that a growing camp makes The Last Heathen harder or impossible to reach. |
| 2 | Births continue after The Last Heathen while a Heathen woman and man are alive. |
| 3 | Births slider 0.1-10x, 1x everywhere. Arrivals slider 0-10x: 0 (off) in Default Patches, 1x in Owner's Defaults. |
| 4 | 1x arrivals = one arrival (a single Heathen or a group) about every 48 real hours on Normal (480 units). |
| 5 | Groups of 1 to 4, sometimes a couple with 0-2 children. |
| 6 | New Chief / Masters: the real role 13-16 while that puzzle is unsolved (today's rule) or after The Last Heathen; otherwise cosmetic (the role's skills, a custom title, its mask). |
| 7 | **Changed.** Owner: "preferably blue ones. red and orange ones should be much fewer." Arrivals and newborns are mostly blue: 85% blue, 10% orange, 5% red since the owner's "mmm change the odds: 10% yellow 5% red" (2026-12-04; yellow is the orange mask; it was 90% blue, 7% orange, 3% red) (a newborn too, not its parent's colour). The puzzle roles keep their own masks. |
| 8 | **Changed.** Owner: "i want doctor heathens to heal sick ones (besides the puzzle one)". Heathens fall sick; ordinary Heathens with healing skill act as the camp's doctors and heal sick Heathens (as the believers' healers do; the puzzle Heathen Doctor, role 12, is not one of them). A sick Heathen never dies of it and never looks near death (health floor 21). Heathen cures never count in People Cured. With no Heathen able to heal, they get well on their own. |
| 9 | **Changed.** Owner: "heathens can "harvest" fish crops or noni after their puzzles are solved. they never deplete their resources in reality and walk to the encampment instead of the granary." Each show-harvest is available to Heathens only once the puzzle that opens that source for the believers is solved; it never takes from any source (no counter, no food) and they carry it to the encampment, not the granary. The stock Heathens' noni eating (vanilla) is left alone. |
| 10 | **Changed.** Owner: "they can also use the science lab etc." Facilities, all for show and never changing the believers' state: the spa, the statue / Believer Idol, the nursery, the Love Shack door (no embrace), the farm plots, **the science lab**, and the game's other facilities where the same show-only use is safe (each listed in the row text). |
| 11 | **Changed.** Owner: "heathens should bury heathens (believers can be a fallback)". Heathens carry a Heathen body to the mud hut and bury it there; if no Heathen can, believers do it (after the Buried Mausoleum as today), still into the mud hut. |
| 12 | Heathen graves already in the believers' Roster of the Dead stay where they are (still never counted). |
| 13 | The Heathen Mausoleum Screen reuses the game's Mausoleum art unchanged. |
| 14 | With the row on, every Heathen leaves a skeleton, former villagers included. **Owner: "former villagers still in the heathens when they die can go in the mud hut. when converted they go in the normal mausoleum."** -- decided by the faction at death. The mud-hut memorial also works when only "Former Villagers Among the Heathens Leave Skeletons" is on. |
| 15 | Former villagers among the Heathens pair too; couples stay together until one dies or converts; half-siblings are never paired. |
| 16 | New log records "Couple formed" and "Took the role" (new exports WriteParentageHeathenCouple, VvfpCauseHeathenRole). |
| 17 | A Heathen keeps its grown skills when it converts. |
| 18 | **Changed again (2026-11-26).** Owner: "they should grow normally. (anyway we're gonna convert everyone so no point restricting)". Heathens grow normally in every population mode; the only limit is the technical one: 10 records are always kept free so the game never runs out. (The believers'-remaining-room reservation is dropped.) |

Also in scope: the Heathen tribe conception-log bug (forced conceptions skip the parentage hook) is fixed and
checked live.

## The owner's answers to W-A's questions (2026-11-26)

1. **A regrown camp after The Last Heathen** gets a new Chief and Masters once it has 6 adults: the eldest
   suitable ordinary Heathens, in the real roles (decision 6), one vacant role at a time.
2. **For-show roles.** Owner: "for show masters = purple masks (no puzzles)" and "for show chief can be at most an
   esteemed elder. he can still do chief exclusve actions like spreading the word etc". A show Master wears the
   purple mask and a show Chief the Chief's mask, through the Origins mask store that "Heathens Keep Their Masks
   When Converted" draws (without those two rows: orange / red). **Corrected:** while a Heathen, a show Chief's
   title is the original Chief's own ("Heathen Chief", or the Guardians of Isola Rewrite's), not "Esteemed Elder"
   (owner: "while still a Heathen, his title is the same as the original chief"). **Chosen: "Real role when he
   converts"**: a show Chief who joins the tribe gets role 13 and is a real (second) Retired Chief, with the game's
   "Retired Chief" title and Spreading the Word; any sex.
3. **Same-sex couples: yes.** Owner: "same sex yes, events may give them babies too". Any two adult Heathens may
   pair (kin rules still apply); a natural conception stays a woman's and a man's; island events may give any
   couple a baby.
4. Group sizes and ages as W-A chose; couples pair **gradually** (at most one new couple a look, as the village's
   clock moves), so the logs never flood.
5. See decision 18 above.
6. An unreadable couples file pauses that village's couples, births and arrivals. **No log note is written (W-D,
   v1.35.101):** VVFP Heathen Aging.dll leaves the file untouched and pauses that village's couples, Heathen births and
   arrivals until it can be read. The Repairs log records repairs made, each as a numbered "Repair <n>" with a backup,
   and nothing is repaired here; a note would also need the village's "Village: <name> (Save S)" header, which Heathen
   Aging does not know, and would add the save-folder and log-numbering code to a companion built from one source
   file. Nothing is lost: the file is never replaced while it cannot be read.
7. Owner: "chief = he or she after the first one" and "later heathens after the first one can be any sex.
   including the mommy". Every later holder of a puzzle or special role (12-17: replacements, successors, the
   regrown camp's, the show roles) is of either sex; the original holders stay as the game makes them.
8. **Neutral words** (owner's choice): the game's own text that fixes "she/her" for the Heathen Mommy, and the Chief
   line a later Chief says, read neutrally ("They're nursing a baby!", "Taking care of their baby", "Hiding their
   child from invaders", "A parent cares for their child until age two", "... about their daughter"), in the stock
   wording (Fix Vanilla Bugs' text fixes) and the Guardians of Isola wording (the rewrite's own sm.xml). The mid-game
   story page about the original Chief's own past ("Our chief... he had a daughter") stays as written.

## The owner's rules of 2026-12-05 (timers, toggles, puzzle Heathens)

Each rule is its own commit on `feat/heathen-tribe-timers`; the owner's words are quoted as given.

A. **Births on a timer.** Owner: "heathens should have 1-2 babies every 6-20 hours", then (2026-12-06) "make it like
   4-8 hours. something visibly obvious but not explosive". The births' timer waits 40 to 80 units of the village's clock (a unit is 6 real minutes on Normal: 10 units an hour, from the age credit
   0x46FE90, which divides the seconds by 60 and by the game speed, 6 on Normal), then 1 or 2 conceptions (50/50)
   are due, then it waits again. The births slider and "How often the tribe changes" scale the wait (2x half as
   long). Kept: the tribe size and the room kept for believers, the couple and kinship rules, the Heathen Mommy only
   after her puzzle, "heathen tribe growth off = no conceptions". A due conception with no eligible pair, no room or
   a full tribe waits until it can be made; a famine (food 0 or less) stops the timer. The waits left and the
   conceptions due are kept in the tribe file (version 2). The clock now also counts a Time Warp's units, and a
   long catch-up runs every due wait in turn, conceiving at once. Owner: "parent heathens can autonomously embrace
   ~20% of the time following the heathen conception rule": when the timer is due, a pair Heathen Life says is
   embracing now is chosen first (its optional VvfpHeathenLifeEmbracing export); an embrace never adds a
   conception, and an embrace that never meets leaves its conception due. The 2026-12-04 small-tribe multiplier
   ("if the heathen tribe is low, they should make more babies!") belonged to the old per-unit roll and is gone with
   it: the owner's new rate holds for every tribe size (for the owner to confirm).

G. **Arrivals on a timer, in groups of 3-5.** Owner: "new heathens can spawn in groups of 3-5, every 6-8 hours". With
   a tribe size set, the arrivals' timer waits 60 to 80 units (6-8 hours of village time) at 1x of the arrivals
   slider and "How often the tribe changes" (2x half as long), then a group of 3, 4 or 5 comes (group_max, now 5 by
   default, can cut it), then it waits again. About half the groups are a couple with 1-3 children aged 2-12 (every
   group while the camp is short of children); masks by the usual mix within the caps. A group is cut to the tribe
   size and the room kept for believers, and none comes when the camp is full. Before The Last Heathen a group comes
   only while a Heathen is alive; after it, to an empty camp too, and a regrown camp of six adults gets a real Chief
   and Masters (unchanged). The wait left is kept in the tribe file (word 9) and every catch-up runs it in turn. The
   old slowing over the last fifth of the size is gone with the old roll. With the tribe size off (no limit but the
   records) the old rare roll stays, about one group every 48 hours at 1x, so an unlimited camp never fills the
   villager table every 6-8 hours (for the owner to confirm).

M, N, O are on `feat/heathen-puzzle-guard` (stacked on this branch), in `native/vvfp_heathen_aging/puzzle_guard.inc`
and `src/vv5_heathen_puzzles.py`.

M. **Puzzle Heathens immune until solved.** Owner: "puzzle heathens are immune to everything and behave as vanilla
   until their puzzles have been solved. Then new replacements without the puzzles can take their place with the
   same rules as the normal heathens."; "The sick puzzle heathen should never be cured by heathens or anyone
   automatically"; "no puzzle heathens die unless of old age". A Heathen in role 12-17 whose puzzle (1, 16, 13, 9, 5,
   17) is unsolved is never aged (so no old age, no life tick unit, no Heathen Life sickness or cure, no retirement),
   never paired or made a parent, and never taken or made pregnant by an island event. The Sick Heathen's sickness is
   his role, answered only by the stock drop cure. Once the puzzle is solved the tribe's ordinary rules apply (the
   2026-12-05 Master Doctor / Master Parent and the Chief's and Masters' succession are unchanged).

N. **Kept in the stock state; same-sex respawn before the solve.** Owner: "the game should keep all puzzle heathens
   in their normal conditions if they detect any changes from normal spawning conditions (age change etc - only
   applies before the puzzle is complete)"; "Before heathen puzzles are complete, if something happens to the puzzle
   heathens anyway a new replacement of the same gender immediately spawns"; "Mommy can spawn as either gender". Each
   throttled look puts back the stock camp set-up's values (0x424AC0 calling 0x46FD20; the restored Mommy's): age and
   processed age (400 / 1,000 / 540 / 540 / 540 / 400 units for roles 12-17), health 90 (0x475860), the sick byte,
   the mask bytes, the role's skill (the Chief all six at 100), no pregnancy but the Mommy's one infant. Never the sex
   or the Faith: every solve converts through the Faith. A holder seen alive and then lost is made again at once with
   the stock set-up and the lost one's sex (the Mommy with her infant); its body loses the role; a conversion waits a
   few seconds of real time for its solve to be written. Arrived record: "Replaced a puzzle Heathen before the puzzle
   was solved" ("... a puzzle Isolan ..." with the Guardians of Isola Rewrite).

O. **Repair Logs: "Fix the Heathen puzzles" (New Believers).** Owner: "a repair logs toggle fixes the heathen
   puzzles" -- ON in Owner's Defaults, OFF elsewhere, backing up first. The Repair Saves & Logs row lists each unsolved
   puzzle's Heathen the save lacks or holds changed; ticked, it backs up the save folder and writes the request file
   `...\Data\Heathen Tribe\Heathen Puzzles - Save <S>.dat` ('VHP1'), which the companion reads once and deletes,
   making each missing role by the stock set-up (the Mommy only with the restored Mommy puzzle). The save itself is
   never written. The row comes ticked while the Settings toggle "Repair Saves & Logs fixes the Heathen puzzles" is
   on (Owner's Defaults ticks it; Default Patches and a fresh install leave it off).

## The believers' own labels (2026-12-04)

Owner: "heathens doig jobs should preferably have the same labels as villagers doing the jobs." A Heathen's Details
text is the believers' own stock text for the same action, by its id in the game's text table, so the game shows it
in the player's language: "Harvesting noni", "Harvesting crops", "Retrieving a fish", "Researching", "Honoring",
"Studying medicine", "Doing exercise", "Not feeling well", "Recovering at the hospital", "Healing someone", "Waiting
for someone", one of the talk's seven texts ("Chatting", "Telling a joke", "Arguing", "Complaining", "Praising",
"Teaching", "Telling a story"), and the leisure texts. The patcher's own words are kept only where the believers have
none: "Going back to the camp", "Looking at the love shack" and "Looking at the unfinished statue" (owner,
2026-12-05: "Instead of heathens being confused at the unfinished statue they should just look at it": no Confused
head shakes). The list with every id and the exe address where the believers' script writes it is in
native/vvfp_heathen_life/vvfp_heathen_life.c (THE LABELS).

## Shared spots and retired Heathens (2026-12-05)

Owner: Heathens use spots even when believers are there ("same for jobs and any other action"). A place is closed
to a Heathen only while its ground is not drawn on the map; a Heathen's look is only walks, poses and texts, so it
never takes or blocks a game reservation, and the stock red and yellow masks still disrupt believers nearby.

Owner: retired Heathens do leisure like retired believers, but no jobs. A Heathen at the game's elder age (0x46F790)
goes out for leisure, chats, meals and the Clothing Hut door, never to a job's place (the harvests, the statue, the
lab, medicine, exercise, the mud hut's Devotion) and never trains. The Chief never retires (Heathen Aging).

## Heathen Life follow-up (2026-12-05)

The owner's rules of 2026-12-05, as Heathen Life (native/vvfp_heathen_life/vvfp_heathen_life.c) does them:

- Builders practice at the built huts ("Examining the hut", 0x463E80), the mud hut ("Fixing up the mud hut",
  0x459ED0 without its payoff 0x50) and any totem still standing ("Repairing a totem", 0x433020 without its lumber
  and payoff 0x24). Never building huts or projects, never tearing a totem down.
- Researchers practice at the research table (area 0x0D) and the lab (0x0E), the Heathens' own lab script 0x45A890
  without its payoff, and at the lab chalkboard (0x437F00, "Researching", without its proof steps), all once the
  Knowing Totem is solved.
- Parenting is practiced at the Love Shack, by a story to a Heathen child (the teller 0x457190, the child 0x4572E0
  "Listening to a story"), and, on 20% of Parenting picks, by a look-only embrace with a Heathen of the other sex aged
  18 to 49. Who may embrace whom is Heathen Aging's own conception rule (VvfpHeathenAgingMayEmbrace: both free, a
  woman who could conceive and a man, not kin). An embrace never conceives: the births' timer alone does, and while
  an embrace lasts (VvfpHeathenLifeEmbracing) it prefers that pair when a conception is due.
- Heathens interact only with Heathens (owner: "unconverted heathens should only interact with other heathens, like
  chatting telling jokes or stories. (just those types of actions)"): the talk, a story and an embrace take only a
  Heathen partner, and a believer is never stopped or posed by one. Jobs, places and the masks' chases are as before.
- A two-person action names the partner (owner: "for heathens I like the labels "chatting with name" etc"): the
  believers' text, "with" or "to", and the name ("Chatting with Kalani", "Telling a joke to Mele", "Praising
  Kalani"), at most 37 bytes; only the name is ever cut. The partner keeps their own text (0x4598A0 leaves it); an
  embrace's partner shows the believers' "Waiting for someone".
- Practice at the camp says "Practicing Farming", "Practicing Parenting", "Practicing Healing" or "Practicing
  Building" (owner: "meh. they can say Practicing X instead of X (heathens)"); a real action keeps the believers'
  label.
- Every look lasts as long as the believers' script: one swim in the lake, four soaks in the pools, the lab's and
  the medicine spot's own waits, and so on (no more 1 to 3 rounds).
- The hot springs (owner: "i want heathens to do soaking in the pools too! and other hot spring related actions"):
  soaking (0x45C000) for adults and elders alike once the Rainbow Totem is solved (the believers' leisure picks it on
  about 1.5-2% of adult decisions; children never soak or bathe on their own); bathing in the pools' bathing cells
  (0x455CA0, about three times as often in the believers' chooser); and a pool party (0x45C070) when a Heathen goes
  to soak while four other Heathens are in the pools. The soak's payoff 0x474EF0(0x16) is left out: it only counts
  villagers in behaviours 2 and 3 for the global "Pool Party" achievement (0x46D80A, 25 or more) and gives the
  soaker nothing. The dye drops, "Curious about the pools" and "Hiding in the water" are not offered.
- Once a totem is down its Heathens' own actions go on, believers there or not, at 27% of their stock share of the
  tribe (the new game's 28 camp Heathens): health chanting by the hospital (Pain Totem), bathing (Rainbow Totem),
  devouring noni without taking any, guarding the totem and the noni (Hungry Totem), guarding the totem and the lab
  (Knowing Totem). Never a retired elder. Never the repair or burying payoffs that would undo a puzzle.
- After a puzzle is solved, a Heathen left in its role (a replacement, or the Farmer) lives the ordinary Heathen
  Life, as do role-18 Heathens (the stock reassign 0x469F20 gives that role while the Children's Totem stands).
- Excluded throughout: puzzle actions, tearing totems down, building huts and building projects.
- Who is a Heathen (owner, 2026-12-06: "'heathens' means people in the heathen tribe and NOT converted ones"): every
  rule above applies only to current members of the Heathen tribe, by the record's faction byte now (+0x1CEC, the
  game's own picker test), never by a role, mask or name kept from before. A converted villager lives 100% as a
  believer and is never a Heathen's partner.

## The Devotee titles (2026-12-05)

Owner: the purple Devotion master (the one purple master of Devotion) is titled "Esteemed Isolan Devotee" if they
are the first one ever, and "Isolan Master Devotee" if they later take over that place; those are the Guardians of
Isola names. Without Guardians of Isola the later ones are "Heathen Master Devotee", and the first one ever is
"Esteemed Heathen Devotee" (owner, 2026-12-05: "yes use Esteemed Heathen Devotee for the first one"). The titles go through Story / Cheat Upgrades'
Custom Titles, as the later puzzle holders' titles do. The first one's identity is kept in the tribe file (version 3,
word 11); an older file's Devotion master is that first one. The title is taken off when the Devotee converts or, as
an ordinary Heathen, loses the mastery; a Devotee made the Chief or a Master has that role's title instead.

## Heathen babies without a tribe size (2026-12-11)

Owner: "oh. i would like to see actual babies and conceptions made by heathens!!!!! please!!!!! it's independent of
the population growth rules". In place of 2026-11-28's "heathen tribe growth off = no conceptions", the births'
timer now runs whether or not "Heathen tribe size" is on. With it off there is no size limit: the only bound is
"Room kept for believers" (20 unless moved, at least 10), so the believers' own records are never blocked and the
game never runs out of records. Everything else about the babies is unchanged: the 4-8 hour timer and the births
slider, the couple and kinship rules, the visible embrace and nursing, the believers' litter and Medicine rule, the
famine pause, the Conception and Birth records as believers get them, puzzle Heathens only after their puzzle is
solved. The Settings tick is now "Limit the Heathen tribe's size (births and arrivals stop at it)".
