"""Young/old head pairs (Directive 3): classify each pair FIRST; each age is then segmented on its own (segment.py).

    python age_pairs.py <workbench game folder> <pilot folder>

Pairs: <sex>_heads00 / <sex>_heads10 and bigheads00 / bigheads10, same row and column (checked, not assumed: the
silhouette overlap is measured per pair).  Per pixel of a pair, with the current masks as CANDIDATE labels only:
  hair->skin (balding/receding: candidate scalp), skin->hair, hair->transparent (thinner/smaller hair),
  transparent->hair, skin->skin changed (shading, wrinkles, face contour), hair->hair changed (colour: greying).
Per row (all head turns together) a pair kind:
  "same geometry, hair colour"  silhouette IoU >= 0.95, little hair->skin, face mostly unchanged
  "local age changes"           IoU >= 0.90 and (hair->skin or changed face skin)
  "altered hair"                IoU <  0.90, face mostly unchanged
  "altered face"                more than half the shared face skin changed
  "mix"                         otherwise
Writes "age pairs <game>.txt" and, per pair sheet, "age pairs <young> vs <old> - row NN.png" for a few rows
(young | old | transition map: red hair->skin, blue skin->hair, grey hair->transparent, yellow skin changed,
purple hair recoloured, green skin unchanged).  The comparison is supporting evidence only: never "changed =
hair" or "unchanged = skin"; scalps found here are candidates for the review set, not decisions.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc  # noqa: E402

PAIRS = [("male_heads00", "male_heads10"), ("female_heads00", "female_heads10"), ("bigheads00", "bigheads10")]


def main():
    bench, pilot = Path(sys.argv[1]), Path(sys.argv[2])
    lines = [f"Young/old head pairs, {bench.name}.  Shares are of the pair's young opaque pixels unless said.", ""]
    for young, old in PAIRS:
        ay, my = sc.load(bench, young)
        ao, mo = sc.load(bench, old)
        if ay.shape != ao.shape:
            lines.append(f"{young} vs {old}: DIFFERENT SIZES {ay.shape} {ao.shape}: not paired")
            continue
        cy, co = sc.cells(young, ay), sc.cells(old, ao)
        sy = sc.cells(young, (my >= 128)[..., None])[..., 0]
        so = sc.cells(old, (mo >= 128)[..., None])[..., 0]
        R = cy.shape[0]
        ly, lo = sc.to_oklab(cy[..., :3]), sc.to_oklab(co[..., :3])
        de = np.sqrt(((ly - lo) ** 2).sum(-1))
        lines.append(f"== {young} vs {old} ({R} rows)")
        kinds = {}
        maps = {}
        for r in range(R):
            oy, oo = cy[r, ..., 3] > 0, co[r, ..., 3] > 0
            Sy, So = sy[r] & oy, so[r] & oo
            Hy, Ho = oy & ~Sy, oo & ~So
            n = max(int(oy.sum()), 1)
            iou = (oy & oo).sum() / max((oy | oo).sum(), 1)
            t = {"hair->skin": Hy & So, "skin->hair": Sy & Ho, "hair->transparent": Hy & ~oo,
                 "transparent->hair": ~oy & Ho, "skin changed": Sy & So & (de[r] > 0.02),
                 "hair recoloured": Hy & Ho & (de[r] > 0.05), "skin unchanged": Sy & So & (de[r] <= 0.02)}
            share = {k: v.sum() / n for k, v in t.items()}
            face_changed = t["skin changed"].sum() / max((Sy & So).sum(), 1)
            if face_changed > 0.5:
                kind = "altered face"
            elif iou >= 0.95 and share["hair->skin"] < 0.01 and face_changed < 0.2:
                kind = "same geometry, hair colour"
            elif iou >= 0.90:
                kind = "local age changes"
            elif face_changed < 0.2:
                kind = "altered hair"
            else:
                kind = "mix"
            kinds.setdefault(kind, []).append(r)
            maps[r] = t
            lines.append(f"row {r:2d}: {kind:27s} IoU {iou:.3f}; face skin changed {100 * face_changed:5.1f}%; "
                         + "; ".join(f"{k} {100 * v:.1f}%" for k, v in share.items() if k != "skin unchanged"))
        lines.append("summary: " + "; ".join(f"{k}: {len(v)} rows" for k, v in kinds.items()))
        lines.append("")
        # pictures: the rows with the most hair->skin (candidate scalps) and the most altered faces
        pick = sorted(maps, key=lambda r: -maps[r]["hair->skin"].sum())[:3] + \
            sorted(maps, key=lambda r: -maps[r]["skin changed"].sum())[:2]
        for r in dict.fromkeys(pick):
            t = maps[r]
            tm = np.zeros(cy.shape[1:4] + (3,), np.uint8)
            tm[(cy[r, ..., 3] > 0) | (co[r, ..., 3] > 0)] = (30, 30, 30)
            for k, col in (("skin unchanged", (0, 140, 0)), ("hair recoloured", (160, 32, 240)),
                           ("skin changed", (255, 220, 0)), ("hair->transparent", (128, 128, 128)),
                           ("transparent->hair", (90, 60, 160)), ("skin->hair", (0, 90, 255)), ("hair->skin", (255, 0, 0))):
                tm[t[k]] = col
            rowpic = []
            for c in range(cy.shape[1]):
                rowpic.append(np.concatenate([sc.on_bg(cy[r, c], (235, 235, 235)), sc.on_bg(co[r, c], (235, 235, 235)),
                                              tm[c]], 0))
            sc.save(pilot / "age pairs" / f"age pairs {young} vs {old} - row {r:02d}.png",
                    sc.nn(np.concatenate(rowpic, 1), 3))
    (pilot / f"age pairs {bench.name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(l for l in lines if l.startswith(("==", "summary"))))


if __name__ == "__main__":
    main()
