# Heathen tribe as a real tribe: the plan and what was built (New Believers)

Status: eight of the nine gaps are built. Seven are part of "Heathen Tribe Expansion and Evolution"
(`vv5_heathen_tribe_evolution`), in the releases from v1.35.104 on; the Heathen tribe page is a tool of the patcher,
from v1.35.107 on. The seven are checked by emulation only,
not yet seen in a running game. The page keeps the original proposal text; each gap's **Status** line says what
became of it.

| Gap | Status |
| --- | --- |
| 1. Family time | Built (#1011) |
| 2. Children learning from adults | Built (#1011) |
| 3A. Shared meals | Built (#1010, #1011) |
| 3B. Camp food store | Not built: the owner chose shared meals without a separate store (2026-12-12) |
| 4A. Family resting places | Built (#1014) |
| 4B. Heathen huts | Not built: resting places were made with no new art |
| 5. Storytelling elders | Built (#1005) |
| 6. Mourning at the Shrine | Built (#1014) |
| 7. Tribe knowledge | Not built: the owner declined it (2026-12-27) |
| 8. Heathen tribe page | Built (#1066) |
| 9. Gatherings led by the Chief | Built (#1005) |

The owner (2026-12-11): "yeah! i'd love for the heathen tribe to function like an actual tribe <3"

This page has two parts. The first lists what the Heathen specs already give the camp. The second lists what
still separates Heathen life from your villagers' life. For each gap it says what the game makes possible, how big
the job is, and which safety limits apply. The owner picked gaps 1, 2, 3A, 4A, 5, 6 and 9 on 2026-12-12.

## Limits every option keeps

- **Record slots.** Heathens share the game's villager table: 150 records, or 256 in the 256 Villagers build.
  "Room kept for believers" (20 unless moved, never under 10) always stays free. With no free slot there is no
  conception and no arrival, and nobody is ever removed to make room.
- **Saves.** New data goes in the patcher's own per-save .dat files, never into new fields in the game's save.
  A save played without the patch must still load in the stock game.
- **Puzzle Heathens stay vanilla.** Until their puzzle is solved, the Doctor, Chief, the three Masters and the
  Mommy keep stock behavior, and they die only of old age.
- **Look-only (owner, 2026-11-27).** Heathens never use the believers' food store, tech points, buildings under
  construction, projects or puzzles. Every option below keeps this unless the owner says otherwise.
- **Statistics.** Heathens never count in Village Statistics.
- **Age rules.** Nobody does what their age doesn't normally allow.
- **Logs.** Anything new is logged as a Heathen record.

## What the existing specs already cover

| Area | Already in the game with the patcher |
| --- | --- |
| Aging and old age | All Heathens age at the believers' rate and die of old age by the believers' rule (Tribe Expansion and Evolution). Former villagers keep aging among the Heathens (its own row). |
| Couples | Two adult Heathens who are not kin pair for life. A couple can be of either sex. The couples file is kept with the save, and couples formed and ended are logged. |
| Babies | Visible embrace (in the Love Shack once it is built), conception, the believers' twins and triplets rule, then visible nursing until age 2. The baby's record grows up as a Heathen with parentage and a Heathen last name. Conception and Birth records are written. From the babies PR, this happens whether or not the tribe size is limited. |
| Arrivals | Groups of 3 to 5 arrive, about half of them families with children. A slider controls it, and arrivals can stop after The Last Heathen. |
| Roles | New Chief, Masters, Doctor and Mommy take over when one is gone. Elders retire to the encampment, except the Chief. A Heathen who masters a skill wears the purple mask. |
| Daily life | Show actions cover nearly every believer action: jobs at the right places, practice, chats with other Heathens, bathing, soaking, dancing and the hot spring actions. All of it follows likes and dislikes and is look-only. Show harvests never deplete a source. |
| Skills | Practice during show actions, role practice, training of untrained Heathens, and catch-up job turns (from the catch-up PR). Skill changes go in the "Daily changes" record. |
| Health | Sickness and recovery. Heathen doctors heal sick Heathens. Mortal Heathens can starve while the village starves. |
| Deaths and memorials | Heathens' own graves at the Shrine to the Ancestors, with epitaphs, details, memorial actions and Revive. Heathens bury Heathens. Hovel memorial actions have their own row. |
| Events | Heathen-only island events, and Heathens can be picked in island events. |
| Faith | Conversions and the conversion notice; reverted Heathens keep their old mask look. |
| Names | Heathen last names, with numbered names kept. |

## Gaps, with options

Each gap lists: what it is now, the option, what the game makes possible, the size of the job (S under a day,
M 1-3 days, L more), and its risks.

### 1. Families live as families

- **Status:** built (#1011). Called "Time with the family" and logged as "Family time". Family members are the partner and
  the children aged 2 until grown.
- **Now:** A couple is recorded and embraces, but at the camp each spouse goes about their day alone. Children
  do not stay near their parents, and nobody "goes home" together.
- **Option:** Family time as a show action. Parents and their children under 12 sometimes gather at the same
  camp spot (sitting, chatting, a parent holding the toddler) for a while, as believers do around their hut.
  Fathers hold babies too (rule: men visibly hold babies).
- **In the game:** The pieces exist. Heathen Life already walks Heathens to spots and runs the believers'
  "with partner" actions. The couples file and parentage say who belongs together.
- **Size:** M.
- **Risks:** Look-only; no slots used. Orange and red mask behaviors are never interrupted.

### 2. Children grow up learning from adults

- **Status:** built (#1011) for a child's own parents, not for camp Masters. The child goes along on 1 job in 4 and
  practices the skill on 1 lesson in 3.
- **Now:** Heathen children attend the Nursery School (stock). Otherwise they only get the 50% training share
  once they are adults.
- **Option:** "Learning from a parent." A Heathen child (age rules: child actions only) sometimes follows a
  parent or a camp Master to their job spot and watches. Each visit adds a small amount to that skill, by the
  believers' practice rule scaled down. Rascals keep their stock chase behavior.
- **In the game:** Show actions and the believers' practice rule are already in Heathen Life. Children watching
  adults is new behavior, so the owner must approve it.
- **Size:** M.
- **Risks:** Look-only; skill floats only. The new skill changes are logged in "Daily changes".

### 3. Gathering and eating as a tribe

- **Status:** option A is built (#1010). A Heathen's meal never takes any food (#1011). Option B is not built.
- **Now:** Heathens "eat" and harvest for show. Their food comes from nowhere, and they only starve while the
  believers' village starves.
- **Option A (S):** Shared meals as a show action. At mealtimes several Heathens sit together at the camp fire.
- **Option B (L):** A camp food store of their own, kept in a .dat file. Show harvests add to it, eating takes
  from it, and an empty store means Heathen hunger, never the believers'. It would be shown in the hover text
  or on a Settings line.
- **In the game:** A is easy with the existing show actions. B is new bookkeeping, and the game has no screen
  for it.
- **Size:** A is S; B is L.
- **Risks:** B must never touch the believers' store, and a famine must never kill puzzle Heathens.

### 4. Homes

- **Status:** option A is built (#1014), with no new art. New Believers has no night, so the place is used when Heathens
  relax. Option B is not built.
- **Now:** The encampment is the camp's base. Heathens may use believer buildings for show, but have no homes.
- **Option A (S-M):** Sleeping and resting places at the camp, one area per family, used at night.
- **Option B (L):** Heathen huts as new buildings with their own art.
- **In the game:** Option A reuses camp spots. Option B needs new objects, art and save data. The game has no
  free building slots for Heathens, so B would mean new art loaded by a DLL (owner rule: new art as separate
  images via DLL).
- **Size:** A is S-M; B is L.
- **Risks:** B must never use the believers' building records.

### 5. Elders

- **Status:** built (#1005), without the optional skill gain.
- **Now:** Elders retire to the encampment and do leisure only. Their roles pass to younger adults. The title
  is at most Esteemed Elder.
- **Option:** Elders as storytellers. Retired elders tell stories to children and adults, a look-only chat
  variant. Optionally, it also gives a tiny skill gain in the elder's best skill (ties in with gap 2).
- **In the game:** Story and joke actions already exist and pick only Heathen partners.
- **Size:** S.
- **Risks:** None beyond look-only.

### 6. Mourning

- **Status:** built (#1014). The "Mourned" record is in the logs only, never on the grave details (the owner,
  2026-12-12).
- **Now:** Graves, burial and memorial actions exist.
- **Option:** When a Heathen dies, their partner and children spend some time at the Shrine to the Ancestors
  over the next game day, as a show action. A "mourned by" line goes on the grave details.
- **In the game:** The memorial actions exist; this adds who uses them and when.
- **Size:** S-M.
- **Risks:** The log line must never repeat (the "never twice" rule).

### 7. Tribe knowledge

- **Status:** not built. The owner declined it (2026-12-27): "no need for the shared knowledge thing."
- **Now:** Heathens have no techs, by the look-only rule.
- **Option:** None proposed unless the owner wants one. A Heathen tech tree would be invented content and
  would change gameplay.
- **Owner question:** Should the tribe ever have shared knowledge of its own, for example the Heathen Doctor
  getting better over generations?

### 8. Heathen tribe page

- **Status:** built (#1066): "Heathen Tribe..." on the Tools tab (`src/vv5_heathen_tribe.py`). It only reads, and adds
  nothing to the Village Statistics.
- **Now:** Heathens never count in Village Statistics.
- **Option:** A separate "Heathen tribe" section or window, never mixed into the believers' rows. It would show
  size, couples, births, deaths, generations, masters and the eldest, read from the logs and the save.
- **In the game:** The patcher already reads all of this.
- **Size:** M.
- **Owner question:** Does a separate page fit the rule that Heathens never count in statistics? Nothing would
  be added to the believers' numbers.

### 9. Leadership

- **Status:** built (#1005). About every 6 to 12 hours of village time, for a dance, a story or a meal.
- **Now:** The Chief's actions are show actions ("Spreading the Word").
- **Option:** Gatherings led by the Chief. Now and then the Chief calls the adults to the camp center for a
  while: a dance, a story or a meal. This combines gaps 3A and 5.
- **Size:** S-M.
- **Risks:** The puzzle Chief stays vanilla until solved; the gathering uses a later Chief or runs after the
  puzzle is solved.

## Suggested order (as proposed on 2026-12-11)

1. **Small, visible and safe:** 5 (storytelling elders), 3A (shared meals), 9 (Chief gatherings). These reuse
   existing actions.
2. **Families:** 1 (family time), 2 (children learning from adults), 6 (mourning).
3. **Bigger:** 4A (family resting places), 8 (Heathen tribe page).
4. **Only if wanted:** 3B (camp food store), 4B (Heathen huts), 7 (tribe knowledge).
