"""Mask-accuracy audit by stratified sampling (VF has NO exported owner paint, so this is the stand-in; see METHOD.md).

    python audit.py make  <workbench game folder> <pilot folder> <sheet> [--n 8] [--seed 1]
    python audit.py score <pilot folder> <sheet>            (after "audit <sheet> - labels.json" is written)

make: splits the sheet's pixels into disjoint strata by (new skin, current skin, new uncertain):
   A both call it skin | B new only | C current only, new says not skin | C2 current only, new says uncertain |
   D neither, new uncertain | E neither, but skin-coloured (hard negatives: beige cloth, blond hair)
 and draws --n random pixels from each.  "audit <sheet>.png": one tile per sample (left: 41x41 context at 3x
 with the pixel boxed; right: 13x13 at 9x with the pixel boxed), numbered.  "audit <sheet> - samples.json".
score: reads the judge's labels ({"id": "S"|"C"|"H"|"F"|"?"}: skin, clothing/footwear/accessory, hair, facial
 detail, cannot tell) and estimates, for the NEW mask and the CURRENT mask, as % of the sheet's opaque pixels:
 clothes painted, hair painted, facial detail painted, skin missed; each with a +- from the sample size.
 Pixels in no stratum (dark or saturated non-skin colours that neither method calls skin) are assumed non-skin.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc  # noqa: E402
import segment as sg  # noqa: E402

STRATA = ["A", "B", "C", "C2", "D", "E"]


def strata(art, mask, cls):
    op = art[..., 3] > 0
    new, unc = cls == sc.SKIN, cls == sc.UNSURE
    cur = (mask >= 128) & op
    _, gate = sg.lab_gate(art[..., :3])
    gate &= op
    return {"A": new & cur, "B": new & ~cur, "C": ~new & cur & ~unc, "C2": ~new & cur & unc,
            "D": ~new & ~cur & unc, "E": ~new & ~cur & ~unc & gate}, op


def make(a):
    bench, pilot, stem = Path(a.bench), Path(a.pilot), a.sheet
    art, mask = sc.load(bench, stem)
    cls = np.load(pilot / stem / "_classes.npy")
    st, op = strata(art, mask, cls)
    rng = np.random.default_rng(a.seed)
    samples = []
    for name in STRATA:
        ys, xs = np.nonzero(st[name])
        take = rng.choice(len(ys), size=min(a.n, len(ys)), replace=False) if len(ys) else []
        for i in take:
            samples.append({"id": f"{name}{len([s for s in samples if s['stratum'] == name]) + 1}", "stratum": name,
                            "y": int(ys[i]), "x": int(xs[i])})
    counts = {k: int(v.sum()) for k, v in st.items()}
    pad = 21
    big = np.pad(sc.on_bg(art, (128, 128, 128)), ((pad, pad), (pad, pad), (0, 0)), constant_values=128)
    tiles = []
    for s in samples:
        y, x = s["y"] + pad, s["x"] + pad
        ctx = sc.nn(big[y - 20:y + 21, x - 20:x + 21], 3)
        zm = sc.nn(big[y - 6:y + 7, x - 6:x + 7], 9)
        t = np.full((140, 123 + 4 + 117, 3), 255, np.uint8)
        t[0:123, 0:123] = ctx
        t[0:117, 127:244] = zm
        pic = Image.fromarray(t)
        d = ImageDraw.Draw(pic)
        d.rectangle([60 - 1, 60 - 1, 63, 63], outline=(255, 0, 255))
        d.rectangle([127 + 54 - 1, 54 - 1, 127 + 63, 63], outline=(255, 0, 255))
        d.text((2, 125), s["id"], fill=(0, 0, 0))
        tiles.append(np.array(pic))
    per = 8
    while len(tiles) % per:
        tiles.append(np.full_like(tiles[0], 255))
    grid = np.concatenate([np.concatenate(tiles[i:i + per], 1) for i in range(0, len(tiles), per)], 0)
    out = pilot / stem
    sc.save(out / f"audit {stem}.png", grid)
    (out / f"audit {stem} - samples.json").write_text(json.dumps({"counts": counts, "opaque": int(op.sum()),
                                                                   "samples": samples}, indent=1), encoding="utf-8")
    print(stem, counts)


def score(a):
    pilot, stem = Path(a.pilot), a.sheet
    base = f"audit {a.tag + ' ' if a.tag else ''}{stem}"
    info = json.loads((pilot / stem / f"{base} - samples.json").read_text(encoding="utf-8"))
    labels = json.loads((pilot / stem / f"{base} - labels.json").read_text(encoding="utf-8"))
    counts, opaque = info["counts"], info["opaque"]
    frac = {}
    for name in STRATA:
        ids = [s["id"] for s in info["samples"] if s["stratum"] == name]
        got = [labels[i] for i in ids if labels.get(i, "?") != "?"]
        n = len(got)
        frac[name] = {k: (sum(g == k for g in got) / n if n else 0.0) for k in "SCHF"}
        frac[name]["n"] = n
        frac[name]["unsure"] = len(ids) - n
    new_sk, cur_sk = {"A", "B"}, {"A", "C", "C2"}

    def est(skinset, kind):
        tot, var = 0.0, 0.0
        for name in STRATA:
            inside = name in skinset
            if (kind == "S") == inside:     # missed skin counts outside; painted X counts inside
                continue
            p, n, N = frac[name][kind], max(frac[name]["n"], 1), counts[name]
            tot += N * p
            var += (N ** 2) * max(p * (1 - p), 1 / (4 * n)) / n   # wide when p is 0 or 1 on a small sample
        return 100 * tot / opaque, 100 * 1.96 * var ** 0.5 / opaque

    res = {"opaque": opaque, "counts": counts, "fractions": frac}
    true_skin = sum(counts[n] * frac[n]["S"] for n in STRATA)
    for label, skinset in (("new", new_sk), ("current", cur_sk)):
        res[label] = {"clothes_painted": est(skinset, "C"), "hair_painted": est(skinset, "H"),
                      "facial_detail_painted": est(skinset, "F"), "skin_missed": est(skinset, "S")}
        painted = sum(counts[n] for n in skinset)
        wrong = sum(counts[n] * (frac[n]["C"] + frac[n]["H"] + frac[n]["F"]) for n in skinset)
        missed = sum(counts[n] * frac[n]["S"] for n in STRATA if n not in skinset)
        # VV's denominators, for side-by-side numbers: wrong as % of painted, missed as % of (estimated) true skin
        res[label]["wrong_pct_of_painted"] = 100 * wrong / max(painted, 1)
        res[label]["missed_pct_of_skin"] = 100 * missed / max(true_skin, 1)
    # where the two masks DISAGREE (strata B and C/C2), who is right: the sharpest part of the audit
    res["disagreement"] = {n: {"pixels": counts[n], "judged_skin": frac[n]["S"], "n": frac[n]["n"]} for n in ("B", "C", "C2")}
    (pilot / stem / f"{base} - scores.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for label in ("new", "current"):
        r = res[label]
        print(f"{stem} {label:8s} clothes {r['clothes_painted'][0]:.2f}% (+-{r['clothes_painted'][1]:.2f}) "
              f"hair {r['hair_painted'][0]:.2f}% (+-{r['hair_painted'][1]:.2f}) facial {r['facial_detail_painted'][0]:.2f}% "
              f"missed {r['skin_missed'][0]:.2f}% (+-{r['skin_missed'][1]:.2f}) | VV-style: wrong {r['wrong_pct_of_painted']:.1f}% "
              f"of painted, missed {r['missed_pct_of_skin']:.1f}% of skin")
    print("   disagreement: " + "; ".join(f"{n} {d['pixels']:,} px, {100 * d['judged_skin']:.0f}% skin (n={d['n']})"
                                         for n, d in res["disagreement"].items() if d["pixels"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("bench"), m.add_argument("pilot"), m.add_argument("sheet")
    m.add_argument("--n", type=int, default=8), m.add_argument("--seed", type=int, default=1)
    s = sub.add_parser("score")
    s.add_argument("pilot"), s.add_argument("sheet")
    s.add_argument("--tag", default="", help='e.g. "(round 1 - bodies v5, heads v4)" for a kept earlier round')
    a = ap.parse_args()
    make(a) if a.cmd == "make" else score(a)
