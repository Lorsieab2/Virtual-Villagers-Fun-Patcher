# Make the mixer events make sense (plan, phase 1, revision 2)

The owner, 2026-12-11: "by the way, the mixer event combos often don't make sense. i would like to remove the "mixer"
versions of island events but keep the ability for players to make their own. kind of structured more the "The
Aspiring Adventurer" and "The Cooking Contest"."

The owner's answers to revision 1 (2026-12-11): (1) "just make the combos make sense": keep the mixer, but fix it so
every combination it can produce makes sense, with a checker that rejects bad combinations at build time, and remove
or repair what cannot be made sensible; (2) keep the MC situations as ordinary fixed events; (3) keep the premises
and MIX examples that can be made sensible under the rules; (4) turn each player setup, with its approaches and
outcomes, into one whole event, and remove "Export as Mixer Pieces..."; (5) add "New from The Cooking Contest" to
the Library.

**Built (2026-12-11).** The owner OKed the samples ("they're right"), chose the talk line for R8 ("(First), a ...,
talks it over with (second), a ...") and allowed an elder's peaceful death on EMO-10, RES-05 and RES-09 "if it makes
sense" (one fitting button at most, a villager of 55 or more cast, as that button's rare ending, logged like every
death). What was built: `data/living_events/sense_rules.json`, `src/vv_living_sense.py`, the generator and the static
versions under the rules, `scripts/mixer_sense_check.py` (writes `docs/event-collection/mixer-sense-report.md`),
`tests/test_mixer_sense.py`, the Player Events changes (pieces become whole events, no `.pcb`, no Export as Mixer
Pieces, "New from The Cooking Contest"). Left for a follow-up, because it needs the Story Upgrades DLLs rebuilt in all
five games: removing the in-game composer (`story_procedural.inc`, its translation strings) and the never-installed
built-in pieces (`data/procedural_pieces`, `assets/event_collection/pieces`, `scripts/procedural_pieces.py`,
`src/vv_procedural.py`). With no `.pcb` written any more, the composer finds nothing to compose. The MC situations
already ship as one fixed version each in their six series, so they are unchanged.

**Follow-up built (2026-12-12).** The composer is removed from "VVFP Story Upgrades.dll" (`story_procedural.inc` and
its calls in the collection's draw, Pick Island Event and the Custom Island Event Library; the test build's three
`VvfpStoryProbeProcedural*` probes), with its 18 translation rows (`vvfp.story/story_procedural.*`; "VVFP
Translations.dll" rebuilt for its key stems). Removed with it: `assets/event_collection/pieces/` (373 files),
`data/procedural_pieces/`, `procedural_situations.json`, `procedural_never_with.json`, `scripts/procedural_pieces.py`,
`src/vv_procedural.py`, `tests/test_procedural_pieces.py`, the pieces output of `scripts/go_events/gen_go.py` and
`gen_mie.py`, and `docs/event-collection/procedural-pieces.md` / `procedural-pieces-data.md`. Kept: the patcher's
cleanup of old `.pcb` files on a re-patch, and the GO events' ledger note on their MIXER SEED (word for word, so the
event files are unchanged). An event composed before the update and still queued finishes from its run file.

## 1. What the mixer is (unchanged findings)

| # | System | Made by | Ships as | Reaches the game today? |
|---|---|---|---|---|
| A | **The Living Event Engine** (LE): a premise ("seed") + two cast villagers, each with a random personality word + 3-5 generic buttons + a good / bad-or-mixed / rare "archetype" ending per button, all three equally likely | `src/vv_living_mixer.py` from `data/living_events/bank.json` | `Events\le_<cat>.pak` + `.lst`, 12 series, 1,200 variants of 120 seeds | Yes, all 5 games |
| A2 | **MC situations**: 95 situations, 4 approaches each, 2 outcomes written for each approach | same | `Events\mc_<cat>.pak` + `.lst`, 6 series | Yes, all 5 games |
| B | **Mixer versions of the static events** (`living_st_*`): up to 3 copies of each collection event with its choices reordered; on about one in three the sentence "(A), a <personality> villager, and (B), a <personality> villager, disagree about what should happen next. Their status alone does not settle the matter." added after the first page; or, where nothing can be reordered, a copy that recasts and leaves out one random ending | `scripts/living_from_static.py` | `Events\st_<source>.pak` + `.lst`, 58-59 series, 9,144 versions (1,562 with the sentence) | Yes, all 5 games |
| C | **Procedural pieces**: setups, answers and endings from *different* events, composed in the game at draw time | `scripts/procedural_pieces.py`, `src/vv_procedural.py`, `native/vvfp_story_upgrades/story_procedural.inc` | built-in `assets/event_collection/pieces/*.pcb` (373 files, 8.7 MB); players' `Events\pl_<x>.pcb` | Built-in: **no** (no feature row installs a `.pcb`). Players' own: yes |

Per game: about 4,300-4,400 whole static events stay (about 1,070-1,100 draw entries; a series counts once). The mixer
is 76-77 of about 1,150 draw entries. The event replacement slider and the stock events' odds are not touched by
anything in this plan.

## 2. What goes wrong today (measured in the shipped data)

The generator only blocks a short list of exclusions (`bank.compat`: 3 seed rules, 4 personality clashes, 54
seed/approach pairs, 4 seed/role pairs). Everything else is allowed, so:

- **The cast ignores the premise.** "Two siblings disagree…" is followed by a musician and a visiting Isolan; "A
  scientist publishes a conclusion…" by a chief and a master parent. The two villagers are any two roles.
- **Endings ignore the premise and the button.** The 38 archetype endings are shared by all 120 premises and picked
  for coverage, not fit: "A rare creature is glimpsed" after a family talk; "An unexpected birth or reunion" after
  "Try a Magical Method If Available"; "The affected person refuses to cooperate after their wishes were ignored"
  right after "Seek the Affected Person's Wishes".
- **No severity match.** "The central villager leaves for a time and their fate remains unknown." (`vanish`) and "A
  beloved elder dies after a long illness" (`kill`) can follow any light premise, as one ending in three. Some
  versions put the elder's death behind **every** button (a goat eating a ribbon, `living_le_odd_04` version 0; a
  missing cooking pot, `living_le_foo_08` version 2) or three of four (cryptid tracks, `living_le_bel_05` version 1;
  a novice asked to lead, `living_le_gov_03` version 0; a predator by the nursery, `living_le_ani_10` version 2).
- **The "disagree" sentence goes anywhere.** It follows premises that are not disagreements ("An elder wonders
  whether their life mattered") and static events in the middle of an emergency (The Undertow's rip current, The
  Night of the Big Wind, The Struck Tree).
- **Buttons that don't fit.** "Turn the Disagreement into a Friendly Contest" on "An elder wonders whether their life
  mattered"; "Use Animal Assistance with Appropriate Care" on a scientist's unchecked measurements.

## 3. The rules (each one is checked by the build)

Every rule is data in `data/living_events/sense_rules.json` (new; owner-reviewable, one line per decision) plus code
in the checker (section 4). A rule that needs a judgment call is a tag on a piece, so the owner can change it later
without code.

### R1. The cast fits the premise

- Each of the 120 premises gets a **cast line**: who the two villagers are, taken from the premise's own nouns, with
  the engine's existing role features (age bands, skill, special roles, and relations: `sibling_of`, `child_of`,
  `parent_of`, `spouse_of`, `grandparent_of`; cie-v6-binary.md 33).
  - "Two siblings disagree about caring for an aging relative": `first` and `second` are siblings (`sibling_of`), and a
    third role, an elderly villager (55+), is their parent (`child_of`).
  - "The chief cooks a disappointing feast": `first` is the chief (VV3's Tribal Chief; elsewhere the village leader,
    the existing council-member stand-in), `second` a cook.
  - "A scientist publishes a conclusion before checking the measurements": `first` a master scientist, `second` an
    apprentice or a skeptical observer.
- Ages fit the actions: no child or teenager in a premise about adult life, work or leadership; a premise about a
  child casts a child (3-13) as its subject.
- A premise whose people the engine cannot cast (only an animal, or "the family" with no one in it) casts the
  premise's own subject and one fitting helper, or is dropped (R7).
- The personality words keep the existing clash list (P1-P4) and add: none that contradicts the premise ("a
  confident" on "A quiet villager dislikes being praised in public"; "a cheerful" on a grieving subject).

### R2. Each button fits the premise

- Every approach and choice-set choice gets **fits** tags (`dispute`, `personal`, `craft`, `animal`, `belief`,
  `food`, `medical`, `celebration`, `governance`, `object`, `other_community`, `elder`, `child`), and every premise
  gets its own tags. A button is offered only when it shares a tag with the premise, except the general `talk`
  buttons ("Speak Candidly About the Problem", "Offer a Compromise", ...), which fit any premise with two people who
  can talk.
- Magic, prayer, animal labor and experiments only where the premise invites them (the existing C6 rule widened from
  "personal" to every premise without an `animal`, `belief`, `craft` or `medical` tag).
- Buttons that name a disagreement ("Turn the Disagreement into a Friendly Contest", "Respectfully Disagree", "Invite
  Several Disagreeing Voices") only on `dispute` premises. Joking and contest buttons never on `somber` or `medical`
  premises.

### R3. Each ending fits the premise AND the button

- Every archetype ending gets **needs** tags (what must be in the premise or the cast) and **after** tags (which
  button families can lead to it). Examples, from the endings' own words:
  - "A rare creature is glimpsed, but no one can agree what it was.": needs `animal` or `belief`.
  - "An unexpected birth or reunion changes the day's priorities.": needs a family or other-community premise; never
    after magic, prayer or an experiment.
  - "A surprising visitor returns a treasured object with no explanation." and "An important heirloom is lost and
    cannot be recovered.": need an `object` premise (a ribbon, a pot, a keepsake, an heirloom).
  - "A novice gains experience while a master gains perspective.": needs a novice and a master in the cast.
  - "The person most affected feels heard…" and "The affected person refuses to cooperate after their wishes were
    ignored.": need an affected person; the second never after "Seek the Affected Person's Wishes", "Let the Other
    Person Choose" or "Ask What the Person Involved Actually Wants".
  - "The villagers discover a practical improvement worth remembering." and "The experiment yields ambiguous
    evidence…": only after an act or experiment button, never after "Decline to Participate" or "Keep the Matter
    Private".
  - "The tradition is preserved…" and "Two different customs coexist…": need a tradition or custom in the premise.
  - Endings tagged `resolves` never on `supernatural` premises (the source's rule 9, already in the bank's tags).
- MIX examples: the owner's own pairs are kept when they pass; an ending that fails uses the replacement already
  recorded for it (`MIX_ALTERNATIVES`), or is dropped from that button.

### R4. Severity match

Each premise gets a severity from its tags: **light** (`playful`, `celebration`, `food`, oddities), **normal**,
**serious** (`somber`, `medical`). Each ending has a harm level from its effects:

| Harm | Endings |
|---|---|
| none / mood | most good and mixed endings, "Someone feels excluded…", "A fragile friendship ends…" |
| small loss | "A rushed choice wastes scarce supplies." (food), "The village gains knowledge at the cost of time and materials." |
| injury | "The effort causes minor injury or exhaustion, requiring rest and care." |
| disappearance | "The central villager leaves for a time and their fate remains unknown." |
| death | "A beloved elder dies after a long illness…" |

- **Light** premises: none, mood or small loss only.
- **Normal**: up to injury, and an injury only after a button where someone does something physical (an act button,
  or a choice-set button such as "Allow a Cautious Trial and Monitor Its Effects.").
- **Serious**: may also take the death ending, but only on premises tagged `elder_death_ok` (already in the bank:
  ART-03, ART-09) or about an elder's illness or decline, and never on more than one button of a version.
- **Disappearance** only where leaving is the premise ("An Isolan wants to join another community voluntarily"; "A
  villager wants to leave a tradition they once cherished" is about a tradition, not leaving, so not there).
- A button with no fitting rare ending has just its good and adverse endings (no rare roll).

### R5. The "disagree" sentence only where a disagreement fits

- **LE premises:** only on premises tagged `dispute` (two people want different things: siblings, two cooks, two
  believers, two storytellers, a tie, a council decision, a goat-and-ribbon "what now" between the ribbon's maker and
  the ceremony's elder). Other premises name their subject without it (R8, new joining words for the owner to
  approve).
- **Static mixer versions:** only when the first page already shows those two villagers at odds (its own words:
  disagree, argue, insist, refuse, can't agree…) **and** no ending of the first question harms anyone (no death,
  disappearance, injury or illness), **and** the page has none of the emergency words (storm, current, wave, flood,
  fire, lightning, drown, collapse, fever, bleeding, lost at sea…). Otherwise the version has no sentence. The
  Undertow, The Struck Tree and The Night of the Big Wind lose it.

### R6. Shuffled copies only where the order doesn't matter

A question's choices are reordered only when none of them refers to another choice or to a position ("Instead",
"Or", "Both", "Neither", "First", "Then", "None of the above", "the other"), none is conditional (`if=`), and no later
page refers to "the first/second choice". Otherwise that question keeps the author's order (the copy may still
reorder other questions; a copy that changes nothing is not shipped). The "recast and leave one random ending out"
copies stay: they only change who is cast and which endings can come, never the words.

### R7. What cannot be made sensible is removed

After R1-R6, a premise ships only if it keeps at least 3 buttons that each have at least 2 fitting endings, and a
cast the engine can make. Otherwise it is dropped (listed in `docs/event-collection/living-events.md` with its
reason). The same for a MIX example (repaired by R3, or dropped). The checker writes the full kept / repaired /
dropped table for the owner before anything ships.

### R8. New joining words (need the owner's OK)

Premises that are not disagreements need a line that names the two cast villagers without "disagree". Proposed,
built from the frame's own pattern: "(First), <a/an> <personality> <role>, talks it over with (second), <a/an>
<personality> <role>." The sample below marks it NEW. Alternatively the owner may prefer no line at all (the premise
alone, with the subject's name put in place of "A villager"/"An elder").

## 4. The checker (build time)

- `scripts/mixer_sense_check.py` (new), run by `src/vv_living_mixer.py` and `scripts/living_from_static.py` before any
  pack is written, and by `scripts/build_event_collection_features.py`:
  - LE: every variant the generator makes is checked against R1-R5 and R7; the generator only draws from pieces the
    rules allow, so a failure means a bug, and the build stops with the variant, the rule and the reason.
  - Static versions: R5 and R6 on every version.
  - Writes `docs/event-collection/mixer-sense-report.md`: per premise and per static event, kept / repaired /
    dropped, and why.
- `tests/test_mixer_sense.py` (new): runs the checker on the shipped packs (decoded, not the generator's own idea of
  them), and plants one bad combination of each kind to prove each rule rejects it.
- MC situations go through the R4 severity check too (report only: their endings were written for their approaches).

## 5. Decisions taken in this plan

- **MC situations** become ordinary fixed events: one compiled `.cieg` per situation, in their 6 category series (a
  series counts as one event, so the odds stay as they are today), out of the living packs.
- **C (built-in procedural pieces): dropped.** They are never installed, so no player has seen them. They split whole
  events, including the owner's, into pieces and recombine setups, answers and endings from different events, which
  is exactly what produces nonsense; making them fit would mean tagging about 21,000 endings against 15,000 answers,
  and every event they come from already ships whole. With players' pieces made into whole events at install time
  (below), the game's composer (`story_procedural.inc`) has no users left, so it, `data/procedural_pieces/`,
  `procedural_situations.json`, `procedural_never_with.json`, `assets/event_collection/pieces/` and the Pick rows
  "<title> (varies)" go too. A composed event already queued in a save still finishes from the bytes in its run file
  (procedural-pieces.md 4).
- **Players' own `Piece:` files:** at install (and in Check File and Preview), each setup becomes one whole event: the
  setup is the question, the approaches of its family are the choices, and the outcomes that answer each approach
  are that choice's random endings with their weights (The Aspiring Adventurer's shape). Effects, roles, filters and
  tags carry over. Check File says "made into one event". "Export as Mixer Pieces..." is removed from the Library;
  "Save as Player Event..." stays.
- **"New from The Cooking Contest"** is added to the Custom Island Event Library beside the two templates already there
  (`data/cie_graphs/`): roles, its `{H}`/`{I}` lists for variety, a question, choice pages and random endings; the
  player picks the games.

## 6. Ten before / after samples (real data)

"Before" is what ships now (regenerated with `vv_living_mixer.generate()` and decoded from the shipped packs). "After"
uses only the bank's own premises, roles, buttons and endings under the rules. `{a personality}` stands for the
random personality word. For each button: its endings, each equally likely.

### 1. `living_le_odd_04` "A goat eats an important-looking ceremonial ribbon." (light)

**Before (version 0):** (first), a {personality} Nature practitioner, and (second), a {personality} spiritual elder,
disagree about what should happen next. Their status alone does not settle the matter.
- Laugh Along If Nobody Is Hurt.: The result inspires a new song, pattern, or story. / The attempt fails and the participants must admit uncertainty. / **A beloved elder dies after a long illness…** (kills)
- Take the Matter Seriously.: The participants learn something useful… / The chosen approach helps today but creates work for tomorrow. / **A beloved elder dies…**
- Invite Everyone to Improvise a Solution.: A novice gains experience while a master gains perspective. / The change proves useful… / **A beloved elder dies…**
- Let the Person Most Embarrassed Decide.: A long-held misunderstanding is gently corrected. / **The effort causes minor injury…** / **A beloved elder dies…**

**After:** cast: (first) a weaver (made the ribbon), (second) a spiritual elder (the ceremony). Dispute: the sentence stays.
- Laugh Along If Nobody Is Hurt.: The result inspires a new song, pattern, or story. / A small success comes with an unexpected embarrassment.
- Take the Matter Seriously.: The tradition is preserved, though its meaning continues to be debated. / An avoidable misunderstanding damages trust.
- Invite Everyone to Improvise a Solution.: The village enjoys a memorable day without any larger crisis. / The idea works for some villagers and not for others. / A surprising visitor returns a treasured object with no explanation.
- Let the Person Most Embarrassed Decide.: The person most affected feels heard and makes their own choice. / Everyone is safe, though the result is awkward and disappointing.

Fixed: no death or injury on a light premise (R4); "novice/master" ending removed (no novice cast, R3); the cast are the ribbon's maker and the ceremony's elder (R1).

### 2. `living_le_foo_08` "A prized cooking pot goes missing before dinner." (light, object)

**Before (version 2):** (first), a {personality} elderly villager, and (second), a {personality} rookie, disagree…
- Every one of the four buttons can end "A beloved elder dies after a long illness…" (one in three each). "Use the Familiar Approach." can end "A novice gains experience…"; "Ask an Experienced Villager for Advice." "The villagers discover a practical improvement…".

**After:** cast: (first) a cook (the pot's owner), (second) a rookie (borrowed it to practice). Dispute: the sentence stays.
- Try a New Method on a Small Scale.: The villagers discover a practical improvement worth remembering. / The chosen approach helps today but creates work for tomorrow.
- Use the Familiar Approach.: The result works better than expected, though nobody claims universal proof. / Everyone is safe, though the result is awkward and disappointing.
- Ask an Experienced Villager for Advice.: A long-held misunderstanding is gently corrected. / An avoidable misunderstanding damages trust. / A surprising visitor returns a treasured object with no explanation.
- Let the Participants Settle It Together.: The choice strengthens an unexpected friendship. / The action creates a new dispute that needs a separate conversation.

### 3. `living_le_cel_01` "The chief cooks a disappointing feast." (light, chief)

**Before (version 1):** (first), a {personality} teenager, and (second), a {personality} child, disagree…
- Seek the Affected Person's Wishes: Two different customs coexist… / Someone feels excluded and withdraws… / **The central villager leaves for a time and their fate remains unknown.** (the teenager disappears)
- Try a Magical Method If Available: The result works better than expected… / The tradition is preserved… / **An unexpected birth or reunion changes the day's priorities.**
- Wait and Gather Evidence: The choice strengthens an unexpected friendship. / An avoidable misunderstanding damages trust. / An important heirloom is lost and cannot be recovered.
- Make a Joke If Everyone Is Comfortable: A long-held misunderstanding is gently corrected. / A small success comes with an unexpected embarrassment. / A surprising visitor returns a treasured object…

**After:** cast: (first) the chief (VV3) / the village leader (other games), who cooked; (second) a cook. Dispute: the sentence stays.
- Seek the Affected Person's Wishes: The person most affected feels heard and makes their own choice. / Someone feels excluded and withdraws from the gathering.
- Make a Joke If Everyone Is Comfortable: The village enjoys a memorable day without any larger crisis. / A small success comes with an unexpected embarrassment.
- Celebrate the Unexpected Result: The result inspires a new song, pattern, or story. / Everyone is safe, though the result is awkward and disappointing.
- Use a Familiar Method: The result works better than expected, though nobody claims universal proof. / The village gains knowledge at the cost of time and materials.

Fixed: no disappearance (R4), no magic button on a feast (R2), no birth, heirloom or visitor endings without an object or family premise (R3), the cook is cast (R1).

### 4. `living_le_fam_02` "Two siblings disagree about caring for an aging relative." (serious)

**Before (version 1):** (first), a {personality} musician, and (second), a {personality} visiting Isolan, disagree…
- Seek the Affected Person's Wishes: The person most affected feels heard… / A rushed choice wastes scarce supplies. / **A rare creature is glimpsed, but no one can agree what it was.**
- Recruit Willing Helpers: The choice strengthens an unexpected friendship. / The villagers discover that confidence was mistaken for competence. / **The central villager leaves for a time and their fate remains unknown.**
- Offer a Compromise: The village enjoys a memorable day without any larger crisis. / The affected person refuses to cooperate after their wishes were ignored. / A chance observation preserves a piece of knowledge thought lost.
- Decline to Participate: Two different customs coexist… / The tradition is preserved… / **An important heirloom is lost and cannot be recovered.**

**After:** cast: (first) and (second) are siblings (`sibling_of`), adults; their parent, an elderly villager, is the relative (`child_of`). Dispute: the sentence stays.
- Seek the Affected Person's Wishes: The person most affected feels heard and makes their own choice. / The immediate problem is solved, but a relationship remains strained.
- Recruit Willing Helpers: The choice strengthens an unexpected friendship. / The chosen approach helps today but creates work for tomorrow.
- Offer a Compromise: The compromise satisfies neither side completely but allows cooperation. / The action creates a new dispute that needs a separate conversation.
- Decline to Participate: Someone feels excluded and withdraws from the gathering. / An avoidable misunderstanding damages trust.

### 5. `living_le_res_02` "A villager asks to stop an exhausting treatment." (serious, medical, consent)

**Before (version 0):** (first), a {personality} Magic practitioner, and (second), a {personality} Nature practitioner, disagree…
- Ask What the Person Involved Actually Wants.: The choice strengthens an unexpected friendship. / The chosen approach helps today… / **The central villager leaves for a time and their fate remains unknown.**
- Offer Private Support Without Taking Control.: The result inspires a new song, pattern, or story. / **A rushed choice wastes scarce supplies.** / A fragile friendship ends…
- Invite a Trusted Person to Mediate.: A long-held misunderstanding is gently corrected. / Everyone is safe… / A rare creature is glimpsed…
- Give Them Space and Revisit the Issue Later.: The participants learn something useful… / The villagers discover that confidence was mistaken for competence. / A chance observation preserves a piece of knowledge…

**After:** cast: (first) the patient, an adult or elderly villager; (second) a master healer. Dispute (patient and healer): the sentence stays.
- Ask What the Person Involved Actually Wants.: The person most affected feels heard and makes their own choice. / The immediate problem is solved, but a relationship remains strained.
- Offer Private Support Without Taking Control.: The choice strengthens an unexpected friendship. / The compromise satisfies neither side completely but allows cooperation.
- Invite a Trusted Person to Mediate.: A long-held misunderstanding is gently corrected. / The action creates a new dispute that needs a separate conversation.
- Give Them Space and Revisit the Issue Later.: The chosen approach helps today but creates work for tomorrow. / An avoidable misunderstanding damages trust.

### 6. `living_le_ani_10` "A small predator takes shelter beside the nursery." (normal, animal)

**Before (version 1):** (first), a {personality} master parent, and (second), a {personality} friend, disagree…
- Invent a New Tool or Technique: The participants learn something useful… / **The tradition is preserved, though its meaning continues to be debated.** / A chance observation…
- Offer Kindness Without Demanding Agreement: The choice strengthens an unexpected friendship. / A small success comes with an unexpected embarrassment. / **An unexpected birth or reunion changes the day's priorities.**
- Postpone Until Feelings Settle: **The village enjoys a memorable day without any larger crisis.** / The action creates a new dispute… / **The central villager leaves for a time and their fate remains unknown.**
- Invite the Villagers to Improvise: A long-held misunderstanding… / The village gains knowledge at the cost of time and materials. / A rare creature is glimpsed…

**After:** cast: (first) a master parent (the nursery), (second) a master scientist. Dispute: the sentence stays.
- Observe the Creature or Habitat Before Acting.: The result works better than expected, though nobody claims universal proof. / The attempt fails and the participants must admit uncertainty. / A rare creature is glimpsed, but no one can agree what it was.
- Ask a Knowledgeable Keeper or Naturalist.: The villagers discover a practical improvement worth remembering. / The idea works for some villagers and not for others.
- Choose the Least Disruptive Practical Response.: Everyone is safe, though the result is awkward and disappointing. / The chosen approach helps today but creates work for tomorrow.
- Allow a Cautious Trial and Monitor Its Effects.: The change proves useful but takes time for others to accept. / The effort causes minor injury or exhaustion, requiring rest and care.

### 7. `living_le_art_05` "A scientist publishes a conclusion before checking the measurements." (normal, craft)

**Before (version 1):** (first), a {personality} chief, and (second), a {personality} master parent, disagree…
- Ask an Apprentice What They Noticed: The villagers discover a practical improvement… / An avoidable misunderstanding… / **The central villager leaves for a time…**
- Use Animal Assistance with Appropriate Care: **Two different customs coexist…** / The idea works for some villagers and not for others. / **An unexpected birth or reunion changes the day's priorities.**
- Set a Firm Boundary: The result inspires a new song… / The chosen approach helps today… / A chance observation preserves a piece of knowledge…
- Keep the Matter Private: The result works better than expected… / The attempt fails… / An important heirloom is lost…

**After:** cast: (first) a master scientist (who published), (second) an apprentice. Dispute: the sentence stays.
- Ask an Apprentice What They Noticed: A novice gains experience while a master gains perspective. / The villagers discover that confidence was mistaken for competence.
- Try a Small Experiment: The experiment yields ambiguous evidence and a better question. / The villagers discover a practical improvement worth remembering. / A chance observation preserves a piece of knowledge thought lost.
- Wait and Gather Evidence: A long-held misunderstanding is gently corrected. / A promising idea is abandoned before it can be evaluated fairly.
- Speak Candidly About the Problem: The immediate problem is solved, but a relationship remains strained. / The group becomes divided over who deserves credit.

### 8. `living_le_bel_05` "A supposed cryptid leaves tracks near the gardens." (normal, belief, supernatural)

**Before (version 1):** (first), a {personality} elderly villager, and (second), a {personality} council member, disagree…
- Invite Several Disagreeing Voices / Invent a New Tool or Technique / Wait and Gather Evidence: each can end **"A beloved elder dies after a long illness…"** (one in three).
- Try the Idea for One Day Only: Two different customs coexist… / The villagers discover that confidence was mistaken for competence. / A surprising visitor returns a treasured object…

**After:** cast: (first) a gardener (the gardens), (second) a skeptical observer. Dispute: the sentence stays.
- Investigate the Claim Without Assuming an Answer.: The experiment yields ambiguous evidence and a better question. / The attempt fails and the participants must admit uncertainty. / A rare creature is glimpsed, but no one can agree what it was.
- Honor the Belief Without Requiring Agreement.: Two different customs coexist without either disappearing. / The tradition is preserved, though its meaning continues to be debated.
- Ask a Skeptic and a Believer to Compare Interpretations.: The choice strengthens an unexpected friendship. / The action creates a new dispute that needs a separate conversation.
- Leave the Mystery Unresolved.: Everyone is safe, though the result is awkward and disappointing. / The idea works for some villagers and not for others.

Fixed: no death (R4); no ending that settles the mystery ("A long-held misunderstanding is gently corrected" is tagged `resolves`, R3).

### 9. `living_le_emo_10` "An elder wonders whether their life mattered." (serious, not a dispute)

**Before (version 1):** (first), a {personality} cook, and (second), a {personality} master healer, **disagree about what should happen next.** …
- Seek the Affected Person's Wishes: The choice strengthens an unexpected friendship. / **The effort causes minor injury or exhaustion…** / **An unexpected birth or reunion…**
- Use a Familiar Method: The person most affected feels heard… / A promising idea is abandoned… / A surprising visitor returns a treasured object…
- Apologize and Repair the Relationship: **The village enjoys a memorable day without any larger crisis.** / **A rushed choice wastes scarce supplies.** / An important heirloom is lost…
- **Turn the Disagreement into a Friendly Contest**: The result works better than expected… / The tradition is preserved… / **The central villager leaves for a time and their fate remains unknown.**

**After:** cast: (first) an elderly villager (55+), (second) a friend or a grandchild (`grandchild_of`). Not a dispute, so no "disagree" sentence; NEW (R8): "(First), a {personality} elderly villager, talks it over with (second), a {personality} friend."
- Ask What the Person Involved Actually Wants.: The person most affected feels heard and makes their own choice. / The idea works for some villagers and not for others.
- Offer Private Support Without Taking Control.: The result inspires a new song, pattern, or story. / The choice strengthens an unexpected friendship.
- Give Them Space and Revisit the Issue Later.: The immediate problem is solved, but a relationship remains strained. / An avoidable misunderstanding damages trust.

Three buttons, each with two fitting endings: the minimum R7 keeps.

### 10. `living_st_df6169` The Undertow (static event B001, mixer version 0)

**Before:** the first page: (subject) has swum out past the reef and feels the current pulling. Then: **"(Subject), a {personality} villager, and (friend), a {personality} villager, disagree about what should happen next. Their status alone does not settle the matter."** Choices "Wave and Shout for Help" / "Swim Across the Current"; two endings each, including a drowning and a disappearance at sea.

**After:** no sentence (endings of the first question kill and vanish, and the page has "current" and "reef": R5). The copy keeps its other change, the two choices in the other order (neither refers to the other: R6). The same for The Struck Tree and The Night of the Big Wind.

## 7. Saves, logs and old installs (unchanged)

- **Logs** hold plain text written when the event played; no reader maps a logged line back to a mixer id. Old logs
  read as before. A test feeds an old log with LE and `living_st` lines through the log readers.
- **Queued or in-progress events** finish from the bytes in their run file, with or without the old pack. A native
  test proves it for an LE variant and a composed player-piece event.
- **History files** ("... Living Events - Save S.dat", "... Living Events <group> - Save S.dat") stay and stay in use
  for LE and the static versions; the pack CRC changes, so the first draw after the update starts a fresh history (the
  existing rule for a foreign file). Nothing deletes them on update; Start Over still does.
- **Old installs:** a re-patch replaces the `.pak` / `.lst` files, removes `mc_*.pak` (MC moves to `.cieg`) and any
  `.pcb`; the cleanup regex in `src/vv_fun_patcher.py` keeps recognizing them. Until the re-patch, the new DLL ignores
  `.pcb` files.

## 8. Files the work touches

- Generator and rules: `src/vv_living_mixer.py`, `scripts/living_from_static.py`, `data/living_events/bank.json`
  (tags only, the owner's words unchanged), `data/living_events/sense_rules.json` (new),
  `scripts/mixer_sense_check.py` (new), `scripts/build_event_collection_features.py`, the five
  `data/vvN_isola_grand_event_collection_feature.json` rows, `assets/event_collection/vvN/` packs and manifests,
  `data/event_collection_index.json`.
- MC to fixed events: the same build plus `data/event_collection/content_tags/`.
- C removed: `native/vvfp_story_upgrades/story_procedural.inc` and its callers (`story_collection.inc`,
  `story_more_events.inc`, `story_graph.inc`, `vvfp_story_upgrades.c`), `scripts/procedural_pieces.py`,
  `data/procedural_pieces/`, `data/event_collection/procedural_situations.json`, `procedural_never_with.json`,
  `assets/event_collection/pieces/`; 24 translated strings (`story_procedural.*` stems; the `story_living.*` ones
  stay); `scripts/go_events/gen_go.py`, `gen_mie.py`, `tag_village_solidarity.py`, `build_event_content_tags.py`,
  `src/vv_solidarity_endings.py` references.
- Players: `src/vv_player_events.py` (pieces into whole events), `src/vv_procedural.py` (kept only for reading a
  `Piece:` block, or folded into `vv_player_events.py`), `src/vv_player_events_ui.py`, `src/vv_cie_library_window.py`
  (remove "Export as Mixer Pieces...", add "New from The Cooking Contest"), `data/cie_graphs/` (the new template),
  `docs/player-events-format.md` section 6.
- Game Mechanics: `src/vv_game_mechanics_collection.py` (the Living Event Engine section counts what ships; MC
  listed as events).
- Docs: `docs/event-collection/living-events.md`, `living-pack.md`, `living-from-static.md`, `procedural-pieces.md`
  (retired), the new `mixer-sense-report.md`.
- Tests: new `tests/test_mixer_sense.py`; update `test_living_*.py`, `test_player_events.py`,
  `test_pick_collection_list.py`, `test_game_mechanics_collection.py`, `test_collection_trigger.py`,
  `test_casualty_limit.py` and the others that pin the packs; retire `test_procedural_pieces.py`; the test DLL.

## 9. Order of work (after the owner OKs section 6)

1. Tags and rules data, the checker, its test (planted bad combinations). Report: kept / repaired / dropped per premise
   and per static event, for the owner before the packs are rebuilt.
2. Generator changes (LE, static versions), MC as fixed events; rebuild packs and rows.
3. C removal and players' pieces into whole events; Library changes.
4. Docs, translations, Game Mechanics page; full suite through the heavy-job runner; Codex review; ship in the next
   release.

## 10. Open for the owner

- OK the ten samples (section 6)?
- R8: the new line "(First), a ... , talks it over with (second), a ... ." for non-dispute premises, or no line?
- R4: may serious premises about an elder's decline (EMO-10, RES-05, RES-09) ever take "A beloved elder dies after a
  long illness…"? The plan says only ART-03 and ART-09 (already marked by the bank), and never on more than one
  button.
