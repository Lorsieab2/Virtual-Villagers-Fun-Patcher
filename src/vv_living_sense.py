"""The rules that make every Living Event Engine combination make sense (the owner, 2026-12-11: "just make the combos
make sense"; docs/wip/fix-mixer-events-plan.md section 3).

The rules are data (data/living_events/sense_rules.json); this module reads them and answers, for one premise
("seed"): who may be cast (R1), which buttons fit (R2), which endings fit that premise and that button (R3), whether an
ending's harm suits the premise's severity (R4), whether the "disagree" sentence or the talk line introduces the cast
(R5), and whether a variant keeps enough to ship (R7).  The generator (src/vv_living_mixer.py) only draws what these
answers allow; scripts/mixer_sense_check.py runs `check` on every variant before a pack is written and on the shipped
packs (tests/test_mixer_sense.py), so a combination that breaks a rule can never ship.

The static events' mixer versions have their own two rules here too: `static_frame_fits` (R5) and `order_free` (R6).

Repository only: nothing shipped imports it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "data" / "living_events" / "sense_rules.json"
ROLE_PREFIX = "le_role_"
# The bank's own seed tags, in the rules' words.
BANK_TAG = {"child_subject": "child", "elder_death_ok": "elder_end"}
HARM_ORDER = ("none", "mood", "loss", "injury", "vanish", "death")
MIN_BUTTONS = 3                 # R7: a variant keeps at least three buttons ...
MIN_ENDINGS = 2                 # ... each with at least a good and an adverse ending
MAX_DEATH_BUTTONS = 1           # R4: a death behind one button of a variant at most


class Sense:
    def __init__(self, bank, path: Path | str = RULES):
        self.bank = bank
        self.raw = json.loads(Path(path).read_text(encoding="utf-8"))
        r = self.raw
        self.talk_line = r["talk_line"]
        self.classes = {k: set(v) for k, v in r["button_classes"].items()}
        self.needs = {k: set(v) for k, v in r["button_needs"].items() if k != "note"}
        self.never = {k: set(v) for k, v in r["button_never"].items() if k != "note"}
        self.endings = {k: v for k, v in r["endings"].items() if k != "note"}
        self.severity_harm = {k: set(v) for k, v in r["severity_harm"].items() if k != "note"}
        self.light_never = set(r["light_never"])
        self.seeds = r["seeds"]
        missing = [s["id"] for s in bank.seeds if s["id"] not in self.seeds]
        if missing:
            raise ValueError(f"{Path(path).name}: no rules for {', '.join(missing)}")
        unknown = [a for a in self.endings if a not in bank.arc] + \
                  [a["id"] for a in bank.archetypes if a["id"] not in self.endings]
        if unknown:
            raise ValueError(f"{Path(path).name}: endings out of step with the bank: {unknown}")
        for sid, s in self.seeds.items():
            for pair in s["cast"]:
                for rid in pair:
                    if ROLE_PREFIX + rid not in bank.role:
                        raise ValueError(f"{sid}: no role {rid}")

    # ---- the premise ----------------------------------------------------------------------------------------------
    def tags(self, seed_id: str) -> set[str]:
        seed = self.bank.seed[seed_id]
        out = {BANK_TAG.get(t, t) for t in seed["tags"]}
        out |= set(self.seeds[seed_id].get("tags", ()))
        if self.dispute(seed_id):
            out.add("dispute")
        return out

    def dispute(self, seed_id: str) -> bool:
        return bool(self.seeds[seed_id].get("dispute"))

    def severity(self, seed_id: str) -> str:
        t = {BANK_TAG.get(x, x) for x in self.bank.seed[seed_id]["tags"]} | set(self.seeds[seed_id].get("tags", ()))
        if t & {"somber", "medical"}:
            return "serious"
        if "playful" in t:
            return "light"
        return "normal"

    def casts(self, seed_id: str) -> list[tuple[str, str]]:
        return [(ROLE_PREFIX + a, ROLE_PREFIX + b) for a, b in self.seeds[seed_id]["cast"]]

    def relation(self, seed_id: str, a: str, b: str) -> tuple[str, str, str] | None:
        """(role, kind, other role) the cast must keep, or None."""
        s = self.seeds[seed_id]
        rel = s.get("relation")
        if not rel:
            return None
        pairs = self.casts(seed_id)
        only = s.get("relation_cast")
        if only is not None and (a, b) not in [pairs[i] for i in only]:
            return None
        return tuple(rel)

    def min_age(self, seed_id: str, slot: str) -> int | None:
        return (self.seeds[seed_id].get("min_age") or {}).get(slot)

    def personality_ok(self, seed_id: str, slot: str, pers: str) -> bool:
        return not (slot == "first" and pers in self.seeds[seed_id].get("first_never", ()))

    # ---- buttons (R2) ---------------------------------------------------------------------------------------------
    def button_classes(self, ident: str) -> set[str]:
        return self.classes[ident]

    def button_fits(self, seed_id: str, ident: str) -> str:
        """'' when the button fits the premise, else why not."""
        t = self.tags(seed_id)
        if ident in self.needs and not (self.needs[ident] & t):
            return f"the button needs one of {sorted(self.needs[ident])}"
        if ident in self.never and self.never[ident] & t:
            return f"the button never goes with {sorted(self.never[ident] & t)}"
        return ""

    # ---- endings (R3, R4) -----------------------------------------------------------------------------------------
    def harm(self, arc: str) -> str:
        return self.endings[arc]["harm"]

    def ending_fits(self, seed_id: str, a: str, b: str, ident: str, arc: str) -> str:
        """'' when the ending fits the premise, the cast and the button, else why not."""
        rule = self.endings[arc]
        t = self.tags(seed_id)
        sev = self.severity(seed_id)
        if rule.get("needs") and not (set(rule["needs"]) & t):
            return f"the ending needs one of {rule['needs']}"
        if rule.get("never") and set(rule["never"]) & t:
            return f"the ending never goes with {sorted(set(rule['never']) & t)}"
        if rule.get("after") and not (set(rule["after"]) & self.classes[ident]):
            return f"the ending never follows a {'/'.join(sorted(self.classes[ident]))} button"
        if rule["harm"] not in self.severity_harm[sev]:
            return f"a {rule['harm']} ending on a {sev} premise"
        if sev == "light" and arc in self.light_never:
            return "a loss ending on a light premise"
        cast = rule.get("needs_cast")
        roles = [self.bank.role[x]["tags"] for x in (a, b)]
        if cast == "novice_master" and not (any("novice" in r for r in roles)
                                            and any(("master" in r or "elder" in r) for r in roles)):
            return "the ending needs a novice and a master in the cast"
        if cast == "elder" and not any("elder" in r for r in roles):
            return "the ending needs a villager of 55 or older in the cast"
        return ""

    # ---- a whole variant ------------------------------------------------------------------------------------------
    def check(self, seed_id: str, a: str, b: str, personalities: list, buttons: list[str],
              endings: list[list[str]], frame: str) -> list[str]:
        """Every rule a variant breaks (empty: it makes sense).  buttons: approach / choice ids; endings[i]: the
        archetypes behind button i (good first, then adverse, then a rare one); frame: 'dispute' or 'talk'."""
        out = []
        if (a, b) not in self.casts(seed_id):
            out.append(f"R1 cast: {a[len(ROLE_PREFIX):]} and {b[len(ROLE_PREFIX):]} are not this premise's people")
        for slot, pers in zip(("first", "second"), personalities):
            for p in pers if isinstance(pers, (list, tuple)) else ([pers] if isinstance(pers, str) else []):
                if not self.personality_ok(seed_id, slot, p):
                    out.append(f"R1 personality: {p} contradicts the premise")
        want = "dispute" if self.dispute(seed_id) else "talk"
        if frame != want:
            out.append(f"R5 frame: the {frame} line on a {'dispute' if want == 'dispute' else 'non-dispute'} premise")
        if len(buttons) < MIN_BUTTONS:
            out.append(f"R7 buttons: {len(buttons)} (at least {MIN_BUTTONS})")
        deaths = 0
        for ident, arcs in zip(buttons, endings):
            why = self.button_fits(seed_id, ident)
            if why:
                out.append(f"R2 button {ident}: {why}")
            groups = [self.bank.arc[x]["group"] for x in arcs]
            if "good" not in groups or not ({"mixed", "bad"} & set(groups)):
                out.append(f"R7 button {ident}: needs a good and an adverse ending")
            for arc in arcs:
                why = self.ending_fits(seed_id, a, b, ident, arc)
                if why:
                    out.append(f"R3/R4 {ident} -> {arc}: {why}")
            if any(self.harm(x) == "death" for x in arcs):
                deaths += 1
        if deaths > MAX_DEATH_BUTTONS:
            out.append(f"R4 death behind {deaths} buttons (at most {MAX_DEATH_BUTTONS})")
        return out


# ---- The static events' mixer versions (R5, R6) -------------------------------------------------------------------

# The first page already shows the two at odds (its own words).
DISPUTE_WORDS = re.compile(r"\b(disagree\w*|argu\w*|insist\w*|refus\w*|quarrel\w*|bicker\w*|debat\w*|squabbl\w*|"
                           r"disput\w*|feud\w*|object(?:s|ed|ing)?|can't agree|cannot agree|won't agree|at odds|"
                           r"rival\w*|complain\w*|accus\w*)\b", re.I)
# An emergency on the page: never "disagree about what should happen next" there.
EMERGENCY_WORDS = re.compile(r"\b(storm\w*|current\w*|undertow|rip|tide\w*|wave\w*|flood\w*|fire\w*|flame\w*|blaze\w*|"
                             r"smok\w*|lightning|thunder\w*|wind|gale\w*|hurricane\w*|cyclone\w*|drown\w*|sink\w*|"
                             r"collaps\w*|earthquake\w*|erupt\w*|volcan\w*|landslide\w*|rockfall\w*|fever\w*|bleed\w*|"
                             r"blood\w*|wound\w*|injur\w*|fall(?:s|en|ing)?|fell|trapped|stranded|lost at sea|"
                             r"missing|scream\w*|panic\w*|danger\w*|attack\w*|predator\w*|shark\w*|venom\w*|poison\w*|"
                             r"sick\w*|ill|illness|faint\w*|unconscious|choking|cliff\w*)\b", re.I)
HARM_EFFECTS = ("kill", "vanish", "die_unrecovered", "baby_lost", "birth_then_die", "sick", "deliver_early")
# A choice that refers to another choice or to a position keeps the author's order (R6).
ORDER_CUES = re.compile(r"^\s*(?:[A-Ea-e1-9][.):]|first\b|second\b|third\b|then\b|instead\b|or\b|both\b|neither\b|"
                        r"none of\b|all of\b|option [a-e1-9]\b)|\bthe other\b|\b(?:do|try|choose|pick) both\b|"
                        r"\bboth (?:of them|ideas|options|plans|ways)\b|\bneither\b|\ball of the above\b|"
                        r"\b(?:first|second|third|last) (?:choice|option)\b", re.I)


def harms(node) -> bool:
    """Whether any effect in a graph (or node) harms a villager: a death, a disappearance, an illness, a lost
    pregnancy, or a health loss."""
    if isinstance(node, dict):
        if node.get("do") in HARM_EFFECTS:
            return True
        if node.get("do") in ("health", "health_change") and (node.get("min", 1) or 0) < 0:
            return True
        return any(harms(v) for v in node.values())
    if isinstance(node, list):
        return any(harms(v) for v in node)
    return False


def static_frame_fits(first_page_text: str, graph: dict) -> str:
    """'' when a static event's first page may take the "disagree" sentence (R5), else why not."""
    if not DISPUTE_WORDS.search(first_page_text or ""):
        return "its first page does not show the two at odds"
    if EMERGENCY_WORDS.search(first_page_text or ""):
        return "an emergency on its first page"
    if harms(graph.get("nodes")):
        return "an ending harms a villager"
    return ""


def order_free(graph: dict, qid: str) -> bool:
    """Whether question `qid`'s buttons may change order (R6): none refers to another or to a position, none is
    conditional, and no page of the event names a choice by position."""
    ch = graph["nodes"][qid].get("choices") or []
    if len(ch) < 2:
        return False
    if any(c.get("if") or ORDER_CUES.search(c.get("label") or "") for c in ch):
        return False
    pos = re.compile(r"\b(?:first|second|third|last) (?:choice|option|answer)\b", re.I)
    return not any(pos.search(n.get("text") or "") for n in graph["nodes"].values())
