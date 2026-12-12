"""Check that every mixer combination makes sense, and write the report (the owner, 2026-12-11: "just make the combos
make sense"; docs/wip/fix-mixer-events-plan.md).

* The Living Event Engine: every premise's variants are generated under the rules (src/vv_living_sense.py,
  data/living_events/sense_rules.json) and every variant is checked against them again; a variant that breaks a
  rule stops the script (exit 1).  The owner's MIX examples are reported kept, repaired (with what changed) or
  dropped.
* The static events' mixer versions: each event's versions are made under R5 (the frame only where the first page
  shows the two at odds, no emergency, no harm) and R6 (a reorder only where no button refers to another or to a
  position); each is reported kept, repaired or dropped against the rules before 2026-12-11.

    python scripts/mixer_sense_check.py            # check, print the counts per game, write the report

Writes docs/event-collection/mixer-sense-report.md.  Nothing here touches a game, a save or an exe.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import vv_living_mixer as mx          # noqa: E402

REPORT = ROOT / "docs" / "event-collection" / "mixer-sense-report.md"
GAMES = (1, 2, 3, 4, 5)


def check_le(bank: mx.Bank) -> tuple[list, dict]:
    """Every LE variant (generated and checked under the rules) and the per-premise report."""
    mx.SENSE_REPORT.clear()
    variants = mx.generate(mc=False)
    s = mx.sense(bank)
    for v in variants:
        p = v.plan
        endings = [[x for slot in trio for x in (slot if isinstance(slot, tuple) else (slot,)) if x]
                   for trio in p["shown"]]
        problems = s.check(v.seed, p["roles"][0], p["roles"][1], p["personalities_all"],
                           [i for _k, i in p["choices"]], endings, "dispute" if s.dispute(v.seed) else "talk")
        if problems:
            raise SystemExit(f"{v.manifest_id} version {v.k}: " + "; ".join(problems))
    return variants, dict(mx.SENSE_REPORT)


def check_static(bank: mx.Bank) -> tuple[list[dict], dict]:
    import build_event_collection_features as bf
    import living_from_static as lfs
    events = bf.compile_events()
    pers = lfs.personalities(bank)
    lfs.STATIC_REPORT.clear()
    for e in events:
        lfs.versions(e, bank, pers)
    return events, dict(lfs.STATIC_REPORT)


def le_status(r: dict) -> str:
    """A premise is dropped with no variants left, repaired when its MIX changed or a variant was skipped."""
    if r["variants"] == 0:
        return "dropped"
    if r["skipped"] or r["mix"] in ("repaired", "dropped"):
        return "repaired"
    return "kept"


def main() -> int:
    bank = mx.Bank()
    le, le_rep = check_le(bank)
    events, st_rep = check_static(bank)
    seed_games = {sd["id"]: set(sd["games"]) for sd in bank.seeds}
    lines = ["# Mixer island events: the sense check (scripts/mixer_sense_check.py)", "",
             "The owner, 2026-12-11: \"just make the combos make sense\". Every Living Event Engine variant is made "
             "under the rules (src/vv_living_sense.py, data/living_events/sense_rules.json) and checked again before "
             "a pack is written; the static events' mixer versions follow R5 and R6. Generated; do not edit.", "",
             "Kept: already sensible. Repaired: a cast, button, ending, frame or reorder changed to fit. Dropped: "
             "nothing sensible left (the premise or the static event's versions are not drawn).", "",
             "| Game | LE premises kept | repaired | dropped | LE variants | Static events kept | repaired | "
             "dropped |", "|---|---|---|---|---|---|---|---|"]
    per_game = {}
    for g in GAMES:
        lc = Counter(le_status(r) for sid, r in le_rep.items() if g in seed_games[sid])
        sc = Counter(st_rep[e["id"]]["status"] for e in events if e["id"] in st_rep and g in (e.get("games") or GAMES))
        nv = sum(1 for v in le if g in v.games)
        per_game[g] = (lc, sc, nv)
        lines.append(f"| VV{g} | {lc['kept']} | {lc['repaired']} | {lc['dropped']} | {nv} | {sc['kept']} | "
                     f"{sc['repaired']} | {sc['dropped']} |")
    deaths = sorted({v.manifest_id for v in le if any(x == "le_arc_rare_02" for t in v.plan["outcomes"] for x in t)})
    lines += ["", f"Elder deaths (one button of a variant at most, a villager of 55 or older, a support or "
              f"give-them-space button): {', '.join(f'`{d}`' for d in deaths) or 'none'}.", "",
              "## The owner's MIX examples", "", "| Premise | MIX | What changed |", "|---|---|---|"]
    for sid in sorted(le_rep):
        r = le_rep[sid]
        if r["mix"]:
            lines.append(f"| `{sid}` | {r['mix']} | {'; '.join(r['mix_notes']) or '-'} |")
    lines += ["", "## Premises with skipped variants", "", "| Premise | Variants | Skipped |", "|---|---|---|"]
    for sid in sorted(le_rep):
        r = le_rep[sid]
        if r["skipped"] or not r["variants"]:
            lines.append(f"| `{sid}` | {r['variants']} | {r['skipped']} |")
    title = {e["id"]: e["title"] for e in events}
    lines += ["", "## Static events repaired or dropped", "", "| Event | Title | Status | What changed |",
              "|---|---|---|---|"]
    for eid in sorted(st_rep):
        r = st_rep[eid]
        if r["status"] != "kept":
            lines.append(f"| `{eid}` | {title.get(eid, '').replace('|', '/')} | {r['status']} | "
                         f"{'; '.join(r['notes']).replace('|', '/')} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for g, (lc, sc, nv) in per_game.items():
        print(f"VV{g}: LE kept {lc['kept']} repaired {lc['repaired']} dropped {lc['dropped']} ({nv} variants); "
              f"static kept {sc['kept']} repaired {sc['repaired']} dropped {sc['dropped']}")
    print(f"MIX: {dict(Counter(r['mix'] for r in le_rep.values() if r['mix']))}; elder deaths in {len(deaths)} premises")
    return 0


if __name__ == "__main__":
    sys.exit(main())
