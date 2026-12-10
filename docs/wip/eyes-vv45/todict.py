"""list.txt -> SMEARS dict lines (rejects dropped) + a filtered npz dir for the final pages."""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

src, outd = Path(sys.argv[1]), Path(sys.argv[2])
REJECT = {
    ("vv4", "male_heads00", 23, 5), ("vv4", "male_heads10", 23, 5),
    ("vv4", "female_heads00", 17, 4), ("vv4", "female_heads00", 12, 4), ("vv4", "female_heads10", 12, 4),
    ("vv4", "female_heads10", 25, 3),
    ("vv5", "male_heads10", 24, 6), ("vv5", "male_heads10", 26, 0), ("vv5", "male_heads00", 26, 0),
    ("vv5", "male_heads00", 26, 3), ("vv5", "female_heads00", 24, 5), ("vv5", "female_heads00", 20, 4),
    ("vv5", "female_heads00", 13, 6), ("vv5", "female_heads10", 15, 2), ("vv5", "female_heads10", 25, 2),
    ("vv5", "female_heads10", 25, 5), ("vv5", "BigHeads00", 15, 5), ("vv5", "BigHeads10", 15, 5),
    ("vv5", "BigHeads10", 7, 4),
}
outd.mkdir(parents=True, exist_ok=True)
rows = {}
for line in (src / "list.txt").read_text().split("\n"):
    if not line.strip():
        continue
    p = line.split()
    key = (p[0], p[1], int(p[2]), int(p[3]))
    if key in REJECT:
        continue
    pts = defaultdict(list)
    for q in p[6:]:
        y, x = (int(v) for v in q.split(":"))
        pts[y].append(x)
    parts = []
    for y in sorted(pts):
        xs = sorted(pts[y])
        runs, a = [], xs[0]
        prev = a
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x
                continue
            runs.append(f"{a}-{prev}" if prev != a else f"{a}")
            if x is not None:
                a = prev = x
        parts.append(f"{y}:" + ",".join(runs))
    rows[key] = " ".join(parts)
order = {"vv4": 0, "vv5": 1}
for k in sorted(rows, key=lambda k: (order[k[0]], k[1], k[2], k[3])):
    print(f'    ("{k[0]}", "{k[1]}", {k[2]}, {k[3]}): "{rows[k]}",')
# filtered npz for the pages
for npz in src.glob("*.npz"):
    g, stem = npz.stem.split("_", 1)
    z = dict(np.load(npz))
    ch = 100 if stem.startswith("BigHeads") else 65
    cw = 80 if stem.startswith("BigHeads") else 40
    for (gg, ss, r, f) in REJECT:
        if (gg, ss) == (g, stem):
            for k in ("add", "eadd", "ctr"):
                z[k][r * ch:(r + 1) * ch, f * cw:(f + 1) * cw] = False
    np.savez_compressed(outd / npz.name, **z)
print(len(rows), "frames", file=sys.stderr)
