"""Write "Isola Grand Event Collection" (vvN_isola_grand_event_collection): the owner's collection of island events
(docs/more-island-events/Isola_Grand_Event_Collection_V28_Consequences_Claude_Retrofit.txt, the frozen
source), one row per game.

The events are data: one version 6 branching Custom Island Event graph per event under data/event_collection/
(any folder depth; data/event_collection/shared_pools.json holds the pools they share), each with its "collection"
block (id, source lines, section, credit, draw weight, series).  This compiles every one with the patcher's own
src/vv_cie_graph.py (validate, then compile_graph) and writes:

  * assets/event_collection/<id>.cieg -- each event's compiled file, installed as "Events\\<number>.cieg" (its number
    from data/event_collection/file_numbers.tsv, which only ever grows: a number is never changed or reused);
  * assets/event_collection/vvN/manifest-<group>.txt -- the events of game N (one file per source section and per
    living series; living-<group>.pak holds each living series' variants), installed as "Events\\<group>.lst" and
    "Events\\<group>.pak", one line each:
    id<TAB>title<TAB>games<TAB>draw weight<TAB>series<TAB>credit<TAB>description<TAB>Guardians title<TAB>Guardians
    description<TAB>kind<TAB>file (Story / Cheat Upgrades' story_collection.inc reads it from "<game folder>\\Virtual
    Villagers Fun Patcher Files\\Events\\<group>.lst"): the title the game shows (its title variant's, cie-v6-
    binary.md 18), Pick Island Event's sentence (collection.description), and -- New Believers only, empty when the
    same -- both with Guardians of Isola Rewrite on (the title variant and collection.description_variants); the
    file column is the event's number (its "<number>.cieg");
  * assets/event_collection/Credits.txt ("Events\\Credits.txt" in the game), and the same text as
    docs/more-island-events/Isola Grand Event Collection - Credits.md: the source's credit ledger (lines 1-91) and
    every section's credit block, verbatim, then each event's own credit;
  * data/vvN_isola_grand_event_collection_feature.json -- the five rows, pinning every file by SHA-256.

No executable byte, no DLL of its own: Story / Cheat Upgrades (the row's prerequisite) runs the events -- its separate
choice at a natural island event (half of them; below 61 villagers none that can take more than 2), Pick Island
Event and the in-game library's "Isola Grand Event Collection"
group.  The script works on whatever event files exist (none yet is fine: the rows then ship only the manifest header
and the credits).

    python scripts/build_event_collection_features.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import vv_cie_graph as cie  # noqa: E402
import vv_living_mixer as living  # noqa: E402
import vv_event_content as content  # noqa: E402  (the content notes, filters and story traits)

sys.path.insert(0, str(ROOT / "scripts"))
from collection_check import graph_for_engine  # noqa: E402  (drops the authoring-only keys)
import collection_lib as lib  # noqa: E402

SOURCE = ROOT / "docs" / "more-island-events" / \
    "Isola_Grand_Event_Collection_V28_Consequences_Claude_Retrofit.txt"
SOURCE_SHA256 = "319712596BCCD325F47DF13B10DC895071F0306F7105B17CC8F3ED73BAE44C3E"
DATA = ROOT / "data" / "event_collection"
ASSETS = ROOT / "assets" / "event_collection"
# Short installed names (the owner, 2026-11-19: no "Path too long" when a patched game is copied or unzipped): the
# folder, "<number>.cieg", "<group>.lst" and "<group>.pak" (src/patcher_files.py PATCHER_READ_FOLDERS).
FOLDER = "Events"                           # beside the companions (src/patcher_files.py PATCHER_READ_FOLDERS)
MANIFEST_EXT, PACK_EXT = ".lst", ".pak"
NUMBERS = ROOT / "data" / "event_collection" / "file_numbers.tsv"
CREDITS_NAME = "Credits.txt"                # short: every path stays inside the game's own longest file's length
ID_MAX = 30                                 # an event id's longest
# ... in an event A New Home shows (the ids' old rule, from when the id named the event's file; the installed file is
# now "<number>.cieg", and the ids keep their lengths so no id ever changes).
VV1_ID_MAX = 22
CREDITS_MD = ROOT / "docs" / "more-island-events" / "Isola Grand Event Collection - Credits.md"
NAME = "Isola Grand Event Collection"
GAMES = (1, 2, 3, 4, 5)
NOT_EVENTS = {"manifest.json", "shared_pools.json",
              # the procedural pieces' situation tables (scripts/procedural_pieces.py), not events
              "procedural_never_with.json", "procedural_situations.json",
              # Village Solidarity's tag table and its reviewed judgement calls (scripts/tag_village_solidarity.py),
              # not events
              "solidarity_tags.json", "solidarity_review.json",
              # New Believers' Heathens in the collection's roles (heathen_roles below), not events
              "heathen_roles.json", "heathen_roles_existing.json"}
# The Living Event Engine (docs/event-collection/living-pack.md): its variants ship in one pack per game,
# "Events\\<group>.pak", and its seeds are manifest rows (id living_..., one series per category).
LIVING_NAME = "*.pak"                        # one per living series (below), in the game's Events folder
# Split files (the owner, 2026-11-15; the engine's layout, feat/97-island-events-ui 70df06497): one
# "manifest-<group>.txt" per source section and per living series, one "living-<group>.pak" per living series.  A group
# is [a-z0-9_]; it is kept short so every path stays inside VV1's deep-folder limit (VV1_ID_MAX: the file name at most
# 22 characters, as a .cieg's id): a manifest group at most 9, a living group at most 11.
MANIFEST_GROUP_MAX, LIVING_GROUP_MAX = 9, 11
MANIFEST_ROWS_MAX, MANIFEST_BYTES_MAX = 4096, 1024 * 1024
LIVING_SOURCE = ROOT / "docs" / "more-island-events" / "Isola_ALL_IN_ONE_Modular_Living_Event_Engine.txt"
LIVING_SHA256 = (ROOT / "data" / "living_events" / "SOURCE.sha256").read_text(encoding="ascii").split()[0].upper()
LIVING_CREDIT_LINE = 23815

# The source's own credit texts, by line (1-based, inclusive): the ledger, then each section's credit block.
LEDGER = (1, 91)
CREDIT_BLOCKS = (
    (6840, 6848, "V13 (Cooking Contest add-ons and the other competition add-ons)"),
    (7627, 7634, "V14 (the Golden Child scenes)"),
    (7838, 7839, "V15 (new game-exclusive island events)"),
    (8037, 8043, "V17 (the competition suite in every game)"),
    (8496, 8499, "V18 (the twelve competitions)"),
    (8906, 8909, "V20 (crises and the canon and setting guide)"),
    (9367, 9368, "V21 (the potters' trials and the crafts fair)"),
    (9555, 9560, "V22 (drawing, parenting and the pending title note)"),
    (9973, 9976, "V23 (pranks, misunderstandings and everyday chaos)"),
    (10142, 10146, "V24 (the revolutionary invention / discovery)"),
    (10434, 10438, "V27 (all ages, personality, relationships and consequences)"),
    (10949, 10951, "V28 (consequences that follow the villagers)"),
)


# The second source: the owner's Companion Anthology (data/event_collection/companion/<volume>/<id>.json are its
# events).  Its credits go in the same Credits.txt, verbatim: the anthology's own credit, then each volume's or part's.
COMPANION = ROOT / "docs" / "more-island-events" / "Isola_COMPLETE_Master_Companion_Anthology_749_Events.txt"
COMPANION_SHA256 = "D39D14DA81B04225308452425069DB3186A62065A3EE634F5C6AFD074E64FF16"
COMPANION_CREDIT_BLOCKS = (
    (1, 5, "the Companion Anthology (its title and credit)"),
    (25, 29, "Companion Volume 5 (Professions, Everyday Life and Personalities)"),
    (54, 58, "Companion Volume 5, Part 1 (Professional Specialties and Exploration)"),
    (1124, 1128, "Companion Volume 5, Part 2 (Everyday Life and Personality)"),
    (2029, 2032, "Companion Volume 5, Part 3 (Small Lives, Deep Roots)"),
    (3771, 3777, "The Lives Between Legends"),
    (5402, 5406, "The Four Ways of Knowing"),
    (6051, 6053, "Stone, Spirit, Strangers and Ordinary Lives"),
    (6769, 6771, "Volume II, The Inner Lives of Isola"),
    (7087, 7088, "The Living Catalogue"),
)

# The third source: the owner's all-in-one Living Event Engine file (data/event_collection/living/<volume>/<id>.json
# are its fixed event volumes).  Its credits go in the same Credits.txt, verbatim: the file's own credit, then each
# volume's heading and credit line.
LIVING = ROOT / "docs" / "more-island-events" / "Isola_ALL_IN_ONE_Modular_Living_Event_Engine.txt"
LIVING_SHA256 = "CBB46FCBBDB594F54B69DA9297CA21242B51D15EE7B41080C795E8555ADDF31C"
LIVING_CREDIT_BLOCKS = (
    (1, 2, "the all-in-one Living Event Engine file (its title and credit)"),
    (20202, 20206, "Experimental Medicine, Last Resorts and Comfort Care"),
    (20625, 20627, "The Healer's Hands, the Farmer's Fields, and the Weaver's Dreams"),
    (21229, 21230, "The Circle of Life, Rights, and Remembrance"),
    (21650, 21650, "Colors, Masks, Peoples and Choice (its heading; no credit line of its own)"),
    (22165, 22165, "The Unseen Horizon, Cryptids, and the Silent Gods (its heading; no credit line of its own)"),
    (22689, 22689, "The Many Ways of Isola (its heading; no credit line of its own)"),
    (23315, 23316, "The Weight of a Name (its heading; no credit line of its own)"),
)

# The fourth and fifth sources (2026-11-15): the owner's separate companion anthology "Isola - Beyond the Horizon"
# (data/event_collection/horizon/) and "Role Models and Good Examples" (data/event_collection/rolemodels/).  Their
# credits go in the same Credits.txt, verbatim: each file's title lines (neither names an author).  The Role Models
# file has CRLF line ends; Credits.txt is LF, so its lines are copied with LF ends.
HORIZON = ROOT / "docs" / "more-island-events" / "Isola_Beyond_the_Horizon_Expanded_80_Events.txt"
HORIZON_SHA256 = "8EBAE8DE40A13179AC908777E4D02F43D2DCB4F397D77A367C3A75878A266F1C"
HORIZON_CREDIT_BLOCKS = (
    (1, 3, "Beyond the Horizon: The World We Imagine (its title lines)"),
    (546, 547, "Beyond the Horizon: Expansion Volume II (its heading)"),
)
ROLEMODELS = ROOT / "docs" / "more-island-events" / "Role_Models_and_Good_Examples_40_Events.txt"
ROLEMODELS_SHA256 = "688010B259DDA145CB9B7E3AFB78658BE5FC960CE323DA9C0BB9C241B26A14AD"
ROLEMODELS_CREDIT_BLOCKS = (
    (1, 3, "Role Models and Good Examples (its title and introduction)"),
)
SOURCE_LINE_WORDS = {"companion": "companion source lines", "living": "living source lines",
                     "horizon": "Beyond the Horizon source lines", "rolemodels": "Role Models source lines"}
# The owner-approved drafts of 2026-11-15, set A (data/event_collection/drafts_a/; collection_lib.DRAFTS_A): each
# file's title line(s), verbatim (Part II's: its heading after the ChatGPT preamble).
DRAFTS_A_DIR = ROOT / "data" / "event_collection" / "drafts_a"
DRAFTS_A_FILES = (   # (source id, file name, first credit line, last)
    ("da_il01", "New Events - Inner Life (draft for owner).txt", 1, 1),
    ("da_il02", "New Events - Inner Life Part II (11-40).txt", 15, 17),
    ("da_il03", "New Events - Inner Life Part III (41-60, draft for owner).txt", 1, 1),
    ("da_il04", "New Events - Inner Life Part IV (61-80, draft for owner).txt", 1, 1),
    ("da_il05", "New Events - Inner Life Part V (81-100, draft for owner).txt", 1, 1),
    ("da_il06", "New Events - Inner Life Part VI (101-120, draft for owner).txt", 1, 1),
    ("da_il07", "New Events - Inner Life Part VII (121-140, draft for owner).txt", 1, 1),
    ("da_il08", "New Events - Inner Life Part VIII (141-160, draft for owner).txt", 1, 1),
    ("da_il09", "New Events - Inner Life Part IX (161-180, draft for owner).txt", 1, 1),
    ("da_il10", "New Events - Inner Life Part X (181-200, draft for owner).txt", 1, 1),
    ("da_wd", "New Events - What's That Doing Here (draft for owner).txt", 1, 1),
    ("da_lo", "New Events - Luck, Omens and Lavastones (draft for owner).txt", 1, 1),
)
SOURCE_LINE_WORDS.update({sid: f"{name[len('New Events - '):-len('.txt')]} source lines"
                          for sid, name, _a, _b in DRAFTS_A_FILES})


def drafts_a_credit_sources() -> list[tuple[str, Path, str, tuple]]:
    """(name, path, SHA-256, credit blocks) of each draft file of set A."""
    out = []
    for sid, name, a, b in DRAFTS_A_FILES:
        digest = (DRAFTS_A_DIR / f"DA_{sid[3:].upper()}.sha256").read_text(encoding="ascii").split()[0].upper()
        out.append((name[len("New Events - "):-len(".txt")].upper(), ROOT / "docs" / "more-island-events" / name,
                    digest, ((a, b, "the draft's title"),)))
    return out


# The owner-approved draft event files, group B (data/event_collection/drafts_b/, scripts/drafts_b/): each file's title
# and introduction lines (1-3) verbatim, as the 2026-11-15 sources above.
DRAFTS_B_FILES = (   # (source id, topic, SHA-256)
    ("draft_hum", "Humor and Absurdity", "3E0CD2569773F511D29B33C6A6DE00A35F18BC17327B72E005DEC73A2A26D6FB"),
    ("draft_tt", "Tall Tales and Self-Interest", "A3236FA05F3D2E7EF2AE25854A12D36EC31125AB9E9AE3C6784BF5C83E22908A"),
    ("draft_hon", "Honesty and Accountability", "E5D919720B552C9887EB3139505704C440532FD49DEBEB8502B5287DC90AA418"),
    ("draft_jus", "Justice and Consequences", "7B178BDA4C21DFA1BF2887F1E98255D745A71B910F6F407E827091B5B6C392F8"),
    ("draft_dep", "Departures and Exile", "E45D9DAC577D689C6B32D973E398B95F4520AE687A73C051B56073C00F6C6E66"),
    ("draft_drm", "Dreams and Ambitions", "1193D682BC84B98BCF249D015991913DA280A92B31BAF13146C99B2ED9C1A87B"),
    ("draft_fea", "Fears and Doubts", "3D9320A0ECFD2A73FF03DAEB0C8A2B92E0F84ED2B41CBC211DD75CC55F97ED9E"),
    ("draft_day", "Good, Bad and Ordinary Days", "F2DFD2C82F722F7F7D69218D64ED3D574441EEF34F260C87AEDDC905E1E136AD"),
)
# Group C, the same way (data/event_collection/drafts_c/, scripts/drafts_c/).
DRAFTS_C_FILES = (   # (source id, topic, SHA-256)
    ("draft_hea", "Healing, Psychology and Medicine", "ED3A9EB0219F81643E6541EA9864F29D2E74EC6AAEC1ED31C7516B430C225E54"),
    ("draft_adv", "Advice and Decisions", "23B661573D688709C8D1A5DD835BB01B1130148094A14613F865D6451A8620CF"),
    ("draft_fam2", "Relationships, Singlehood and Family",
     "DE9AC31AF5065BE355570BE94220D4F03F785796E4BCDD0D333226D0D98C342F"),
    ("draft_blf", "Belief and Identity", "4F86DBE789C57167E1E9DABBE90F2D176C38444884771E07D557A03605F76250"),
    ("draft_nat", "Nature, Ecology and Animals", "9748288F9599AE37FAF9C0F8C90E3DAD7D3F7FDAEA6C8FA3F7059686FB9BB4AF"),
    ("draft_div", "Disability and Diversity", "949C258F820466F38E62D371E3904F16877DB4E364CFD4E2A1E0F83E16EF07C7"),
    ("draft_his", "History and Collective Memory", "3D379DC35AC8E4E3A6C1A1CE833B3C78DA1628AAE1BFBA743E2B0CA235863529"),
    ("draft_lif", "Pondering How Life Has Gone", "C2467D9089ECE3FE49249D8269F886ED54BBA827C9F121360AB4468612C31B89"),
    # The owner's request of 2026-11-17: The Tree of Life only, the "supply" effect (cie-v6-binary.md 38)
    ("draft_sup", "Tree of Life Supplies", "0BDDD2D87DE344C9E42D246B218582F323FB809F5FE9C82ED59D6EC5B6415927"),
    # The owner's spec of 2026-11-16/17: traders (cie-v6-binary.md 39) and the village effects' showcase (40-41)
    ("draft_trd", "Island Traders", "799A6D6F5EDA095588F1186A1C9D04A61A6EC3C444A700670B885AE37664B678"),
    ("draft_vfx", "Village Moments", "EE7581865FCDECBE15B4379B8B0A13145EBE6557ADC86743ABEEBF2DC9ED8ABE"),
) + tuple(   # Living Culture (drafted 2026-11-18): each file's recorded SHA-256 (data/event_collection/DRAFT_LC*.sha256)
    (sid, lib.DRAFTS_C[sid][0], lib.recorded_sha256(sid).upper()) for sid in lib.DRAFTS_C if sid.startswith("draft_lc"))
SOURCE_LINE_WORDS.update({sid: f"{topic} source lines" for sid, topic, _ in DRAFTS_B_FILES + DRAFTS_C_FILES})
# Group D (data/event_collection/drafts_d/, scripts/drafts_d/): (source id, file name, topic, SHA-256); each file's
# first two lines (its title lines) verbatim.
DRAFTS_D_FILES = (
    ("draft_rm2", "New Events - Role Models RM-41 to RM-90 (draft for owner).txt",
     "Role Models and Good Examples, RM-41 to RM-90",
     "A162ECBEC360F51EE9E9E9053BD17BBD2F97770F41EF3AD9B4D6D581B40E6ACC"),
    ("draft_hz2", "New Events - Beyond the Horizon 081 to 130 (draft for owner).txt",
     "Beyond the Horizon, Events 081 to 130", "9FE95514318F3A6FB035DBC77C8DBDB6FBA42B17151A6E4937C9FCE7566846DE"),
    ("moments500", "Isola_500_Tiny_Island_Moments.txt", "Tiny Island Moments, T001 to T125",
     "E19BC905B00D89A8641C8128DFB678314C7EDE84714A742BC078DFB50D4EFBEB"),
    ("draft_tim2", "New Events - Tiny Island Moments T126 to T175 (draft for owner).txt",
     "Tiny Island Moments, T126 to T175", "1508F57B8A2791D96518C63FC14B76242A9F6C0FEDAEB3B1F65893AD884C24EC"),
    ("openq97", "Completed Open Questions - Isola Events v1.35.97.txt", "Armor Flavor Moments, M01 to M35",
     "C8AC158E13C04957603A45E4D870DC8E8D605CCFC5262C6B3A8DB8B701FF6A14"),
    ("armor45", "Isola_Armor_Weapons_and_Inherited_Traditions.txt", "Armor, Weapons and Inherited Traditions",
     "2BCED4A09FC028D141E5B8BD2474289A5DBDDBC284E481AE1829AC4275049380"),
    ("draft_arm2", "New Events - Armor and Heirlooms ARM-46 to ARM-95 (draft for owner).txt",
     "Armor, Weapons and Heirlooms, ARM-46 to ARM-95",
     "CC05E5ECF6FCE0252276B768107BCFF273732534F206C3D18B8CB6EBE7008E2D"),
    ("fathers30", "Isola_30_Fathers_Pregnancy_Parenthood_and_Humanity_Events.txt",
     "Fathers, Pregnancy and Parenthood", "A54E14EBC5BB2CFDFDB1E05FCE3FAA304A4E7ECFB36350452D2CD6A2CBB2FCDA"),
    # New Believers' Heathen-Exclusive Events (the owner's approval, 2026-11-23; scripts/drafts_d/gen_heathen_events.py)
    ("heathen_ex", "Heathen-Only Events (draft for owner).txt", "Heathen-Exclusive Events, HE-01 to HE-45",
     "90B5D51ABE7BCB94E1AF016BC832FD298C8C247A6D55C2D89C2C09FACB004D41"),
)
SOURCE_LINE_WORDS.update({sid: f"{topic} source lines" for sid, _f, topic, _ in DRAFTS_D_FILES})


# The owner's all-in-one Animals anthology (data/event_collection/anthology/, scripts/anthology_new/): its title and
# credit lines verbatim, as the Living Event Engine file's (its newest volumes name no author of their own).
ANTHOLOGY = ROOT / "docs" / "more-island-events" / \
    "Isola_ALL_IN_ONE_Animals_Reptiles_Fur_Feathers_Scales_Claws_Hooves_COMPLETE.txt"
ANTHOLOGY_SHA256 = "95172B7948BC94AFE35013D3CEB28092FC78790B8BA3BF67E5AC228AACBE4DE2"
ANTHOLOGY_CREDIT_BLOCKS = (
    (1, 3, "the all-in-one Animals anthology (its title and credit)"),
)
SOURCE_LINE_WORDS["anthology"] = "Animals anthology source lines"

# "(Name1)'s Harshest Critic" (data/event_collection/critic/, scripts/critic/): the owner's credit line (its own
# one-line file, the owner's wording of 2026-11-17) and the event file's title line, verbatim.
CRITIC = ROOT / "docs" / "more-island-events" / \
    "(Name1)'s Harshest Critic - Expanded v3 (Unintended Victories + your ideas).txt"
CRITIC_SHA256 = "A4445778C71F7E23C01C476258E6D002F785EF7D37D058E2B9D34F0018993149"
CRITIC_CREDIT = ROOT / "docs" / "more-island-events" / "(Name1)'s Harshest Critic - Credit.txt"
CRITIC_CREDIT_SHA256 = "563580232A116749CF546747D10A681307C92136C6616D0C4B1A5069D03D6084"
SOURCE_LINE_WORDS["critic"] = "Harshest Critic source lines"


def source_lines(path: Path = SOURCE, sha256: str = SOURCE_SHA256) -> list[str]:
    """A frozen source's lines, each with its own line ending, after checking its SHA-256."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest().upper()
    if digest != sha256:
        raise SystemExit(f"{path.name}: SHA-256 {digest}, expected {sha256}")
    return raw.decode("utf-8").splitlines(keepends=True)


def span(lines: list[str], first: int, last: int) -> str:
    """Source lines first..last, verbatim."""
    return "".join(lines[first - 1:last])


# The owner, 2026-11-15: the three handwritten events are credited to the owner alone; their ledger lines (L22-28)
# read so in Credits.txt (collection_manifest.OWNER_CREDITS gives the events' own credit the same words).
OWNER_LEDGER_LINES = ((22, 24, "cooking"), (25, 26, "child"), (27, 28, "faith"))


def ledger_text(lines: list[str]) -> str:
    import collection_manifest as cm
    out, n = [], LEDGER[0]
    while n <= LEDGER[1]:
        hit = next((x for x in OWNER_LEDGER_LINES if x[0] == n), None)
        if hit:
            out.append(cm.OWNER_CREDITS[hit[2]] + "\n")
            n = hit[1] + 1
        else:
            out.append(lines[n - 1])
            n += 1
    return "".join(out)


def event_files(src: Path = DATA) -> list[Path]:
    if not src.is_dir():
        return []
    return sorted(p for p in src.rglob("*.json") if p.name not in NOT_EVENTS)


def shared_pools(src: Path = DATA):
    path = src / "shared_pools.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def one_line(text: str) -> str:
    return " ".join(str(text).replace("\t", " ").split())


# Village Solidarity (the owner, 2026-11-17): the collection events' tags, kept apart from the owner-approved event
# files (scripts/tag_village_solidarity.py writes it): {event id: {"kind": "cooperative" | "repair" (optional),
# "nodes": {node id: "raise" | "lower" | "neutral"}}}.  Applied to each graph before it is compiled.
SOLIDARITY_TAGS = DATA / "solidarity_tags.json"


def solidarity_tags() -> dict:
    return json.loads(SOLIDARITY_TAGS.read_text(encoding="utf-8")) if SOLIDARITY_TAGS.is_file() else {}


_SOLIDARITY_CACHE: dict | None = None


def apply_solidarity_tags(ident: str, g: dict) -> str:
    """Event `ident`'s page tags written into its validated graph `g`; its kind ("" none)."""
    global _SOLIDARITY_CACHE
    if _SOLIDARITY_CACHE is None:
        _SOLIDARITY_CACHE = solidarity_tags()
    entry = _SOLIDARITY_CACHE.get(ident) or {}
    for nid, tag in (entry.get("nodes") or {}).items():
        node = g["nodes"].get(nid)
        targets = [node]
        split = (f"{nid}__fx", f"{nid}__text")
        if node is not None and node["type"] == "branch" and all(s in g["nodes"] for s in split):
            # The outcome-effects pass (scripts/outcome_effects.py, #821) made page X a branch over its two copies,
            # X__fx (with the added effects) and X__text: both copies keep X's tag; the branch itself shows no page.
            targets = [g["nodes"][s] for s in split]
        if node is None or tag not in cie.SOLIDARITY_CODES or any(t["type"] == "branch" for t in targets):
            raise SystemExit(f"{SOLIDARITY_TAGS.relative_to(ROOT)}: {ident} node {nid}: not a page of the event, or "
                             f"not raise, lower or neutral")
        for t in targets:
            t["solidarity"] = tag
    kind = entry.get("kind", "")
    if kind not in ("", "cooperative", "repair"):
        raise SystemExit(f"{SOLIDARITY_TAGS.relative_to(ROOT)}: {ident}: kind is cooperative or repair")
    return kind

# New Believers' Heathens in the collection's events (the owner, 2026-11-23; docs/event-collection/cie-v6-binary.md 45):
# which roles may cast an ordinary Heathen with the row "Heathens can be selected in Island Events/Heathen-Exclusive
# Events", kept apart from the owner-approved event files (the Heathen audit fills it; the owner approves each row):
#     {"events": {event id: {"roles": {role id: "allowed" | "only" | "never"}, "exclusive": true (optional)}}}
# "allowed": a believer or an ordinary Heathen; "only": an ordinary Heathen; a role it does not name stays a believer's.
# "exclusive": a Heathen-Exclusive Event -- every villager role must then be "only".  Applied to each graph before it is
# validated and compiled (a role a Heathen may not take -- a death, a disappearance, a pregnancy -- fails the build
# there for "only"; the engine never casts a Heathen there for "allowed").
# The existing added events (the owner's approved audit, 2026-11-23) are GENERATED into heathen_roles_existing.json
# (scripts/build_heathen_roles.py, "kin" for a family role: a Heathen only beside Heathen family); heathen_roles.json
# keeps the Heathen-only events.  An event named in both fails the build.
HEATHEN_ROLES = DATA / "heathen_roles.json"
HEATHEN_ROLES_EXISTING = DATA / "heathen_roles_existing.json"


def heathen_roles() -> dict:
    out: dict = {}
    for path in (HEATHEN_ROLES, HEATHEN_ROLES_EXISTING):
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        for ident, entry in (data.get("events") or {}).items():
            if ident in out:
                raise SystemExit(f"{path.relative_to(ROOT)}: {ident} is also in another Heathen roles file")
            out[ident] = entry
    return out


_HEATHEN_CACHE: dict | None = None


def apply_heathen_roles(ident: str, g: dict) -> None:
    """Event `ident`'s Heathen roles written into its engine graph `g` (before it is validated)."""
    global _HEATHEN_CACHE
    if _HEATHEN_CACHE is None:
        _HEATHEN_CACHE = heathen_roles()
    entry = _HEATHEN_CACHE.get(ident)
    if not entry:
        return
    where = f"{HEATHEN_ROLES.relative_to(ROOT)}: {ident}"
    roles = g.get("roles") or {}
    for rid, mode in (entry.get("roles") or {}).items():
        r = roles.get(rid)
        if not isinstance(r, dict) or r.get("kind", "villager") != "villager":
            raise SystemExit(f"{where}: {rid} is not a villager role of the event")
        if not isinstance(mode, str) or mode not in cie.HEATHENS_MODES:
            raise SystemExit(f"{where}: {rid} is never, allowed, kin or only")
        if mode == "never":
            r.pop("heathens", None)
        else:
            r["heathens"] = mode
    if entry.get("exclusive"):
        open_roles = [rid for rid, r in roles.items() if isinstance(r, dict)
                      and r.get("kind", "villager") == "villager" and r.get("heathens") != "only"]
        if open_roles:
            raise SystemExit(f"{where}: a Heathen-Exclusive Event, but {', '.join(open_roles)} is not \"only\"")


def compile_events(src: Path = DATA, only: set[str] | None = None) -> list[dict]:
    """Every event under `src`: {id, title, games, weight, series, credit, lines, cieg}.  A problem fails the build.
    `only`: just those collection ids (the tests)."""
    pools = shared_pools(src)
    out, seen = [], {}
    todo = []
    for path in event_files(src):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format") != "vvfp-cie-graph" or not isinstance(data.get("collection"), dict):
            continue
        if only is not None and str(data["collection"].get("id", "")) not in only:
            continue
        engine = graph_for_engine(data)
        apply_heathen_roles(str(data["collection"].get("id", "")), engine)   # cie-v6-binary.md 45
        todo.append((path, data, engine))
    # Every event validated, in worker processes (cie.validate_all: the results are validate's own, in order); the
    # rows require Scrolling Popups.
    checked = cie.validate_all([engine for _p, _d, engine in todo], scrolling=True, shared_pools=pools)
    for (path, data, _engine), (g, problems) in zip(todo, checked):
        if problems:
            raise SystemExit(f"{path.relative_to(ROOT)}: " + "; ".join(problems[:5]))
        meta = data["collection"]
        ident = str(meta.get("id", ""))
        cap = VV1_ID_MAX if 1 in g.get("games", data.get("games", [])) else ID_MAX
        if not re.fullmatch(r"[a-z0-9_]+", ident) or len(ident) > cap:
            raise SystemExit(f"{path.relative_to(ROOT)}: collection id {ident!r} must be [a-z0-9_], at most "
                             f"{cap} characters (a deep game folder's paths must still fit)")
        if ident in seen:
            raise SystemExit(f"{path.relative_to(ROOT)}: collection id {ident} is also {seen[ident]}")
        seen[ident] = path.relative_to(ROOT).as_posix()
        kind = apply_solidarity_tags(ident, g)
        out.append({
            "id": ident,
            "title": one_line(g.get("title", data.get("title", ident))),
            "games": sorted(int(n) for n in g.get("games", data.get("games", []))),
            "weight": int(meta.get("draw_weight", 1) or 1),
            "series": one_line(meta.get("series") or ""),
            "credit": one_line(meta.get("credit", "")),
            "graph": g,
            "description": one_line(meta.get("description", "")),
            "description_variants": meta.get("description_variants") or [],
            # the title the lists show (manifest.txt: Pick Island Event, the library, Game Mechanics) when it differs
            # from the event's own popup title: one series' files told apart ("The Harshest Critic (1 of 6)")
            "list_title": one_line(meta.get("list_title", "")),
            "lines": meta.get("lines"),
            "source": meta.get("source", "v28"),
            "section": meta.get("section", ""),
            # collection.mixer_only (the coordinator, 2026-11-16): an event that already runs elsewhere (More Island
            # Events' own DLL) gives only its mixer versions; its static form is in no manifest
            "mixer_only": meta.get("mixer_only") is True,
            # The content controls written in (src/vv_event_content.py): the source's tag table's node tags.
            "cieg": cie.compile_graph(content.inject(g, content.node_tags_for(meta.get("source", "v28"), ident, g),
                                                         content.extras_for(meta.get("source", "v28"), ident, g))[0]),
            "solidarity": kind,
        })
    return sorted(out, key=lambda e: e["id"])


# How the new events come (the owner, 2026-11-15 and 2026-11-27), the plain words every island-event row says.
PLAIN = ("Each natural island event has a 30% chance (the island event replacement chance, a slider in the More "
         "Island Events and Creator row's Settings: 0 to 100%, 30% unless moved, 50% in Owner's Defaults) to be one "
         "of these instead (never a rescue event or the "
         "two opening events). Every event can come at any population, but while the village has fewer than 61 "
         "villagers an event that can kill or make disappear more than 2 villagers in one of its endings is left "
         "out (a lost pregnancy counts as no one). From 61 villagers the food and tech points they give or take "
         "come in a random size each time (small, normal, large or huge, in the game's own ranges).")

GUARDIANS = "guardians_of_isola"            # Guardians of Isola Rewrite (New Believers): the engine's patch name


def description_with(e: dict, patches: tuple[str, ...]) -> str:
    """The event's Pick Island Event sentence with `patches` on: the first description variant whose patch is on."""
    for v in e["description_variants"]:
        if v["if"].get("patch") in patches:
            return one_line(v["description"])
    return e["description"]


def manifest_line(game: int, e: dict) -> str:
    title = e.get("list_title") or one_line(cie.event_title(e["graph"], game))
    description = e["description"]
    extra = ["", ""]
    if game == 5:
        alt_title = e.get("list_title") or one_line(cie.event_title(e["graph"], game, (GUARDIANS,)))
        alt_description = description_with(e, (GUARDIANS,))
        extra = [alt_title if alt_title != title else "", alt_description if alt_description != description else ""]
    # Village Solidarity (column 10, only when the event has a kind): "cooperative" or "repair".
    kind = [e["solidarity"]] if e.get("solidarity") else []
    # Its compiled file's name (column 11, "<number>.cieg" in the game: file_numbers), when the build numbered it.
    if e.get("file"):
        kind = (kind or [""]) + [e["file"]]
    return "\t".join([e["id"], title, ",".join(str(n) for n in e["games"]), str(e["weight"]), e["series"],
                      e["credit"], description] + extra + kind)


def living_line(r: dict) -> str:
    """A Living Event Engine seed's row: its event is in living.pak (the id's living_ prefix says so)."""
    return "\t".join([r["id"], r["title"], ",".join(str(n) for n in r["games"]), str(r["weight"]), r["series"],
                      one_line(r["credit"]), one_line(r["description"]), "",
                      one_line(r.get("guardians_description", ""))])


def manifest_text(game: int, events: list[dict], living_rows: list[dict] | None = None) -> str:
    rows = ["# Isola Grand Event Collection: the events of this game, read by VVFP Story Upgrades.dll.",
            "# id\ttitle\tgames\tdraw weight\tseries\tcredit\tdescription\tGuardians title\tGuardians description"]
    for e in events:
        if game in e["games"] and not e.get("mixer_only"):
            rows.append(manifest_line(game, e))
    for r in living_rows or []:
        rows.append(living_line(r))
    return "\n".join(rows) + "\n"


def living_source_line(n: int) -> str:
    """Line n of the frozen Living Event Engine source, after checking its SHA-256."""
    raw = LIVING_SOURCE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest().upper()
    if digest != LIVING_SHA256:
        raise SystemExit(f"{LIVING_SOURCE.name}: SHA-256 {digest}, expected {LIVING_SHA256}")
    return raw.decode("utf-8").split("\n")[n - 1].rstrip("\r")


def credits_text(events: list[dict], lines: list[str] | None = None, living_on: bool = False) -> str:
    """The credits: the ledger and each section's credit block verbatim, then each event's own credit (and, with the
    Living Event Engine, its source's credit line verbatim)."""
    lines = lines if lines is not None else source_lines()
    out = ["ISOLA GRAND EVENT COLLECTION - CREDITS\n",
           "\n",
           f"Source: {SOURCE.name} (SHA-256 {SOURCE_SHA256}). The texts below are copied from it verbatim, except "
           "that the three handwritten events (L22-28) are credited to the owner alone (the owner, 2026-11-15).\n",
           "\n",
           f"THE CREDIT LEDGER (source lines {LEDGER[0]}-{LEDGER[1]})\n",
           "\n",
           ledger_text(lines),
           "\n"]
    for first, last, what in CREDIT_BLOCKS:
        out += [f"SECTION CREDIT: {what} (source lines {first}-{last})\n", "\n", span(lines, first, last), "\n"]
    comp = source_lines(COMPANION, COMPANION_SHA256)
    out += ["THE COMPANION ANTHOLOGY\n",
            "\n",
            f"Source: {COMPANION.name} (SHA-256 {COMPANION_SHA256}). The texts below are copied from it verbatim.\n",
            "\n"]
    for first, last, what in COMPANION_CREDIT_BLOCKS:
        out += [f"COMPANION CREDIT: {what} (companion source lines {first}-{last})\n", "\n", span(comp, first, last),
                "\n"]
    liv = source_lines(LIVING, LIVING_SHA256)
    out += ["THE LIVING EVENT ENGINE'S EVENT VOLUMES\n",
            "\n",
            f"Source: {LIVING.name} (SHA-256 {LIVING_SHA256}). The texts below are copied from it verbatim.\n",
            "\n"]
    for first, last, what in LIVING_CREDIT_BLOCKS:
        out += [f"LIVING CREDIT: {what} (living source lines {first}-{last})\n", "\n", span(liv, first, last), "\n"]
    drafts_b = tuple((f"NEW EVENTS: {topic.upper()}",
                      ROOT / "docs" / "more-island-events" / f"New Events - {topic} (draft for owner).txt", digest,
                      ((1, 3, f"{topic} (its title and introduction)"),))
                     for _sid, topic, digest in DRAFTS_B_FILES + DRAFTS_C_FILES) \
        + tuple((f"NEW EVENTS: {topic.upper()}", ROOT / "docs" / "more-island-events" / fname, digest,
                 ((1, 2, f"{topic} (its title lines)"),))
                for _sid, fname, topic, digest in DRAFTS_D_FILES)
    for name, path, digest, blocks in (("BEYOND THE HORIZON", HORIZON, HORIZON_SHA256, HORIZON_CREDIT_BLOCKS),
                                       ("ROLE MODELS AND GOOD EXAMPLES", ROLEMODELS, ROLEMODELS_SHA256,
                                        ROLEMODELS_CREDIT_BLOCKS), *drafts_a_credit_sources(), *drafts_b,
            ("THE ANIMALS ANTHOLOGY'S NEWEST VOLUMES", ANTHOLOGY, ANTHOLOGY_SHA256, ANTHOLOGY_CREDIT_BLOCKS),
            ("(NAME1)'S HARSHEST CRITIC", CRITIC, CRITIC_SHA256, ((1, 1, "its title line"),)),
            ("(NAME1)'S HARSHEST CRITIC, THE OWNER'S", CRITIC_CREDIT, CRITIC_CREDIT_SHA256,
             ((1, 1, "the credit line"),))):
        src = [s.replace("\r\n", "\n") for s in source_lines(path, digest)]
        out += [f"{name}\n", "\n",
                f"Source: {path.name} (SHA-256 {digest}). The texts below are copied from it verbatim.\n", "\n"]
        for first, last, what in blocks:
            out += [f"{name} CREDIT: {what} (source lines {first}-{last})\n", "\n", span(src, first, last), "\n"]
    out += ["EACH EVENT'S CREDIT\n", "\n"]
    if not events:
        out.append("(No event of the collection is in this build yet.)\n")
    for e in events:
        if e.get("mixer_only"):
            continue      # More Island Events' own events: their credits are that patch's, never listed twice
        which = SOURCE_LINE_WORDS.get(e.get("source"), "source lines")
        where = f" ({which} {e['lines'][0]}-{e['lines'][1]})" if isinstance(e.get("lines"), list) else ""
        out.append(f"{e['title']}{where}: {e['credit']}\n")
    if living_on:
        out += ["\n",
                f"THE LIVING EVENT ENGINE (source: {LIVING_SOURCE.name}, SHA-256 {LIVING_SHA256}, line "
                f"{LIVING_CREDIT_LINE}, verbatim)\n",
                "\n",
                living_source_line(LIVING_CREDIT_LINE) + "\n",
                "\n",
                "Its situation seeds, roles, personalities, approaches and outcomes (the Living Engine bank, lines "
                "23812-25133) and its authored situations and outcomes (MC, lines 25134-26616) are combined by the "
                "patcher into the events in " + LIVING_NAME + "; the same credit covers both.\n"]
    return "".join(out)


def read_numbers(path: Path = NUMBERS) -> dict[str, int]:
    """{event id: its file number} of the committed table ("<number><TAB><id>" lines, '#' a comment)."""
    out: dict[str, int] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        number, ident = line.split("\t")
        out[ident] = int(number)
    return out


def file_numbers(ids: list[str], path: Path = NUMBERS, write: bool = False) -> dict[str, int]:
    """Every event id's file number (the owner, 2026-11-19: "just number the added events"): the committed table's,
    and the next free numbers for ids it does not have yet (in sorted order), appended at its end.  A number is never
    changed or given to another id, even when its event leaves the collection, so a reinstall never scrambles
    anything; the ids stay the events' identity everywhere (picks, logs, saved runs)."""
    table = read_numbers(path)
    new = sorted(set(ids) - set(table))
    if new:
        top = max(table.values(), default=0)
        for k, ident in enumerate(new, 1):
            table[ident] = top + k
        if write:
            rows = ["# Isola Grand Event Collection: each event's installed file, \"Events\\<number>.cieg\"",
                    "# (scripts/build_event_collection_features.py).  Append only: never change or reuse a number."]
            rows += [f"{n}\t{i}" for i, n in sorted(table.items(), key=lambda kv: kv[1])]
            path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    return table


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def description(game: int, count: int, living_count: int = 0) -> str:
    return (
        "Adds the Isola Grand Event Collection, the owner's large collection of island events (written with ChatGPT; "
        "the credits come with it, in \"Virtual Villagers Fun Patcher Files\\" + FOLDER + "\\" + CREDITS_NAME + "\"). " + PLAIN + " "
        "When one of these events -- or one of More Island Events' -- comes (Story / Cheat Upgrades), the game's own "
        "event does not come that time; never while the village is in trouble (the game's own rescue rule, little "
        "food, much sickness, few grown villagers), and when none can happen, the game's own event comes. It never "
        "takes a share of the game's own draw, so the game's own events keep their chances among themselves. "
        "Each event needs the villagers it names "
        "(never the protected ones for anything harmful); when it cannot be cast, another is drawn. Pick Island Event "
        "lists them (with what each needs), and the Custom Island Event library has them in its own \"" + NAME
        + "\" group. " + (f"{count} events in this game in this build. " if count else "")
        + (f"The Living Event Engine adds {living_count} situations, each shown as one of its owner-written "
           "variants with the villagers' names (each category counts as one event in the draw). "
           if living_count else "")
        + "Off by default; Owner's Defaults, Select All and Classic VV Difficulty (The Tree of Life, New Believers) "
        "tick it, with More Island Events (the \"More Island Events and Creator\" row). "
        "**Needs Story / Cheat Upgrades (on by default), which runs these events; ticking this ticks it.** "
        "**Needs Scrolling Popups, which keeps every page of these events on the screen; ticking this ticks it.** "
        "**Unverified in play: the events have not been seen in a running game** (emulated)."
    )


def row(game: int, files: list[tuple[str, str, bytes]], count: int, living_count: int = 0) -> dict:
    return {
        "id": f"vv{game}_isola_grand_event_collection",
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": description(game, count, living_count),
        "output_tag": "Isola Grand Event Collection",
        "dependencies": [f"vv{game}_story_cheat_upgrades", f"vv{game}_scrolling_popups"],
        "behavior_changes": [
            "Story / Cheat Upgrades (native/vvfp_story_upgrades/story_collection.inc), once for each natural island "
            "event, 3 seconds before it is due with nothing armed or on its way (and no God Power armed in New "
            "Believers): past the two opening events and outside trouble (the stock rescue predicate, little food, "
            "much sickness, few grown villagers), the game's own random routine passes the player's chance in 100 "
            "(\"# event_replace_percent=N\" in the installed patches' list, 30 when none: SC_REPLACE_PERCENT), "
            "and one new event is armed in the natural one's place; below 61 villagers (the living "
            "villagers the game lists and the babies being carried; New Believers' believers only) an event one of "
            "whose endings can kill or make disappear more than 2 villagers is left out of the draw (unless No Safeguards "
            "for Island Events (and Additional Events too) is installed). From 61 villagers each food or tech-point effect of a new event takes a random "
            "size (small, normal, large or huge, the game's own ranges; a gain stays a gain, a loss a loss). Every event that can happen "
            "is equally likely, More Island Events' and the collection's alike: one draw over all of them, each "
            "collection event by its draw weight (1), a series as one event; when none can be cast the game's own "
            "event comes. The event is armed as a purchase arms one, and the island timer's keeper is then given "
            "a new natural time after it, drawn as the game's own trigger draws one (12-23, 10-19 or 8-15 hours), "
            "so the new event takes the natural event's place.",
            f"The events of this game are compiled .cieg files in \"Virtual Villagers Fun Patcher Files\\{FOLDER}\" "
            "(each named by its number, data/event_collection/file_numbers.tsv), "
            "listed in its *.lst files (one per source section and living series); Pick Island Event lists them (strict casting: every requirement must hold) "
            "and the in-game library's \"Isola Grand Event Collection\" group sells them (the library's casting: a "
            "requirement nobody meets is dropped, the protected villagers' safety never).",
        ] + ([
            "The Tree of Life (the owner, 2026-11-17): an event whose words give or take cutting tools, bars of soap or "
            "cloth bolts (a sack is a cloth bolt) changes the game's own counts (the \"supply\" effect, "
            "docs/event-collection/cie-v6-binary.md 38; [0x4D8618], [0x4D8D98], [0x4D8ACC]): cutting tools and cloth "
            "within 0..6, or 0..99 when \"VVFP VV4 Supply Cap.dll\" says every site of Up to 99 Cutting "
            "Tools/Soap/Cloth is written; soap within 0..99; never below 0; a count already above the cap is never "
            "lowered by a gain. Before The Cutting Tool, Soap Invented or Cloth Invented is solved the item's words "
            "are story only. Each change has its line in the event's Island Events log entry.",
        ] if game == 4 else []),
        "explicit_non_changes": [
            "No executable byte is patched and no island event of the game's own changes, nor its chance among the "
            "game's own events: the stock draw is never widened. A natural event a new event replaces does not come "
            "that time; the next natural time is drawn as the game's own trigger draws it.",
            "Nothing is written to the save; the due roll is kept beside it, deleted once delivered or cancelled.",
        ],
        "evidence_status": ("the roll, its edge, its rates, the due time, the waits, the trouble guard, the choice and "
                            "the save's file emulated in tests/test_collection_trigger.py; the files and the rows in "
                            "tests/test_event_collection_package.py; runtime/player confirmation pending"),
        "companion_files": [
            {"source": source, "destination": destination, "sha256": sha(data)}
            for source, destination, data in files
        ],
        "patches": [],
        "runtime_detours": [],
    }


_LIVING_CACHE: dict = {}


def living_build(events: list[dict] | None = None) -> tuple[list, dict[int, dict[str, bytes]]]:
    """The Living Event Engine's variants and packs, with every static event's mixer versions
    (scripts/living_from_static.py) when `events` is given; built once per process."""
    if "built" not in _LIVING_CACHE:
        extra = []
        if events is not None:
            import living_from_static as lfs
            extra, _LIVING_CACHE["static_only"] = lfs.build(events)
        _LIVING_CACHE["built"] = living.build(extra=extra)
    return _LIVING_CACHE["built"]


def _short(name: str, cap: int, taken: set[str]) -> str:
    """A [a-z0-9_] group name of at most `cap` characters, unique among `taken`."""
    base = re.sub(r"[^a-z0-9_]", "_", name.lower()).strip("_")[:cap] or "g"
    out, n = base, 2
    while out in taken:
        tail = str(n)
        out, n = base[:cap - len(tail)] + tail, n + 1
    taken.add(out)
    return out


def manifest_groups(events: list[dict]) -> dict[str, str]:
    """{event id: its manifest group}: one group per source section (a section two sources share is told apart)."""
    taken: set[str] = set()
    names: dict[tuple[str, str], str] = {}
    out = {}
    for e in events:
        key = (e["source"], e.get("section") or e["source"])
        if key not in names:
            names[key] = _short(key[1], MANIFEST_GROUP_MAX, taken)
        out[e["id"]] = names[key]
    return out


def living_group(series: str, taken: dict[str, str]) -> str:
    """The file group of a living series (living_le_per -> le_per, living_st_companion -> st_compani)."""
    if series not in taken:
        taken[series] = _short(series.removeprefix("living_"), LIVING_GROUP_MAX, set(taken.values()))
    return taken[series]


def split_rows(group: str, lines: list[tuple[str, str]]) -> list[tuple[str, list[str]]]:
    """[(file group, its lines)]: `lines` (series, line) cut at series boundaries so that no file passes
    MANIFEST_ROWS_MAX rows or MANIFEST_BYTES_MAX bytes; a series is never split."""
    chunks: list[list[str]] = [[]]
    size = 0
    by_series: dict[str, list[str]] = {}
    order: list[str] = []
    for ser, line in lines:
        key = ser or f"\0{len(order)}"
        if key not in by_series:
            by_series[key] = []
            order.append(key)
        by_series[key].append(line)
    for key in order:
        block = by_series[key]
        b = sum(len(x.encode("utf-8")) + 1 for x in block)
        if chunks[-1] and (len(chunks[-1]) + len(block) > MANIFEST_ROWS_MAX - 2 or size + b > MANIFEST_BYTES_MAX - 512):
            chunks.append([])
            size = 0
        if len(block) > MANIFEST_ROWS_MAX - 2 or b > MANIFEST_BYTES_MAX - 512:
            raise SystemExit(f"manifest group {group}: one series outgrows a manifest file")
        chunks[-1] += block
        size += b
    if len(chunks) == 1:
        return [(group, chunks[0])]
    return [(f"{group[:MANIFEST_GROUP_MAX - 1]}{i + 1}"[:MANIFEST_GROUP_MAX], c) for i, c in enumerate(chunks)]


MANIFEST_HEAD = ["# Isola Grand Event Collection: events of this game, read by VVFP Story Upgrades.dll.",
                 "# id\ttitle\tgames\tdraw weight\tseries\tcredit\tdescription\tGuardians title\tGuardians description"]


def static_mixer_line(game: int, v) -> str:
    """A static event's mixer seed row: the event's own title, description, credit and games, its own id and series."""
    e = dict(v.plan["static"], file="")      # a living seed's row: its event is in the pack, never a .cieg
    fields = manifest_line(game, e).split("\t")
    fields[0], fields[4], fields[3] = v.manifest_id, v.series, "1"
    return "\t".join(fields)


def living_groups(variants: list) -> dict[str, str]:
    """{living series: its file group}, the same in every game (series in sorted order)."""
    lg: dict[str, str] = {}
    for s in sorted({v.series for v in variants}):
        living_group(s, lg)
    return lg


def game_manifests(game: int, events: list[dict], variants: list, groups: dict[str, str],
                   lg: dict[str, str]) -> dict[str, bytes]:
    """{file group: manifest-<group>.txt bytes} for one game."""
    per_group: dict[str, list[tuple[str, str]]] = {}
    for e in events:
        if game in e["games"] and not e.get("mixer_only"):
            per_group.setdefault(groups[e["id"]], []).append((e["series"], manifest_line(game, e)))
    for r in living.manifest_rows(game, variants):
        per_group.setdefault(living_group(r["series"], lg), []).append((r["series"], living_line(r)))
    seen = set()
    for v in variants:
        if v.bank == 2 and game in v.games and v.manifest_id not in seen:
            seen.add(v.manifest_id)
            per_group.setdefault(living_group(v.series, lg), []).append((v.series, static_mixer_line(game, v)))
    out = {}
    for grp, lines in per_group.items():
        for name, chunk in split_rows(grp, lines):
            if name in out:
                raise SystemExit(f"manifest group {name} is made twice")
            out[name] = ("\n".join(MANIFEST_HEAD + chunk) + "\n").encode("utf-8")
    return out


def build(src: Path = DATA, assets: Path = ASSETS, data_dir: Path = ROOT / "data", docs: Path = CREDITS_MD,
          write: bool = True, living_on: bool | None = None) -> dict[int, dict]:
    """Compile, write the files and the five rows; returns them by game.  The Living Event Engine's packs and rows
    come with the shipped collection (`living_on` None: when `src` is the shipped data)."""
    if living_on is None:
        living_on = Path(src) == DATA
    lines = source_lines()
    events = compile_events(src)
    credits = credits_text(events, lines, living_on)
    variants, packs = living_build(events) if living_on else ([], {})
    groups = manifest_groups(events)
    lg = living_groups(variants)
    numbers = file_numbers([e["id"] for e in events], write=write and Path(src) == DATA)
    for e in events:
        e["file"] = str(numbers[e["id"]])
    rows = {}
    planned: dict[Path, bytes] = {}
    for e in events:
        planned[assets / f"{e['id']}.cieg"] = e["cieg"]
    planned[assets / CREDITS_NAME] = credits.encode("utf-8")
    rel = assets.relative_to(ROOT).as_posix()
    for game in GAMES:
        manifests = game_manifests(game, events, variants, groups, lg)
        files = [(f"{rel}/{CREDITS_NAME}", f"{FOLDER}/{CREDITS_NAME}", credits.encode("utf-8"))]
        for grp in sorted(manifests):
            name = f"manifest-{grp}.txt"
            planned[assets / f"vv{game}" / name] = manifests[grp]
            files.append((f"{rel}/vv{game}/{name}", f"{FOLDER}/{grp}{MANIFEST_EXT}", manifests[grp]))
        living_count = 0
        for series, data in sorted((packs.get(game) or {}).items()):
            name = f"living-{lg[series]}.pak"
            planned[assets / f"vv{game}" / name] = data
            files.append((f"{rel}/vv{game}/{name}", f"{FOLDER}/{lg[series]}{PACK_EXT}", data))
            # the Living Engine's own situations; a static event's mixer versions (bank 2) are that event again
            living_count += sum(1 for s in living.read_pack(data)["seeds"] if s["bank"] in (0, 1))
        mine = [e for e in events if game in e["games"]]
        files += [(f"{rel}/{e['id']}.cieg", f"{FOLDER}/{e['file']}.cieg", e["cieg"]) for e in mine]
        rows[game] = row(game, files, len(mine), living_count)
    if write:
        for path, data in planned.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for stale in list(assets.glob("*.cieg")) + list(assets.glob("vv*/manifest*.txt")) + \
                list(assets.glob("vv*/living*.pak")):
            if stale not in planned:
                stale.unlink()
        docs.write_bytes(credits.encode("utf-8"))
        if living_on and "static_only" in _LIVING_CACHE:
            import living_from_static as lfs
            lfs.write_static_only_doc(events, [v for v in variants if v.bank == 2], _LIVING_CACHE["static_only"])
        for game, record in rows.items():
            (data_dir / f"vv{game}_isola_grand_event_collection_feature.json").write_text(
                json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return rows


def main() -> None:
    rows = build()
    for game, record in rows.items():
        names = [f["source"].rsplit("/", 1)[-1] for f in record["companion_files"]]
        packs_ = [n for n in names if n.startswith("living-")]
        size = sum((ASSETS / f"vv{game}" / n).stat().st_size for n in packs_)
        print(f"vv{game}: {sum(n.endswith('.cieg') for n in names)} events, "
              f"{sum(n.startswith('manifest-') for n in names)} manifests, {len(packs_)} living packs "
              f"({size:,} bytes) -> data/vv{game}_isola_grand_event_collection_feature.json")
    # The Game Mechanics page's index (src/vv_game_mechanics_collection.py), the living seeds from the variants (the
    # static events' mixer versions are those events, already in it).
    import vv_game_mechanics_collection as gc
    gc.write_index([(v.manifest_id, v.graph) for v in living_build()[0] if v.bank != 2])
    print("wrote data/event_collection_index.json")


if __name__ == "__main__":
    main()
