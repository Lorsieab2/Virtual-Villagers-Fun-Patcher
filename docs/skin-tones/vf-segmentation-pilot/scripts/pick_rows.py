"""pick_rows.py <pilot folder> <sheet> [n]: the rows where the new mask and the current mask disagree most (by share of
the row's opaque pixels), each way, for the review panels."""
import json
import sys
from pathlib import Path

m = json.loads((Path(sys.argv[1]) / "metrics.json").read_text(encoding="utf-8"))[sys.argv[2]]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 4
pr = [r for r in m["per_row"] if r["opaque"]]
a = sorted(pr, key=lambda r: -r["current_only"] / r["opaque"])[:n]
b = sorted(pr, key=lambda r: -r["new_only"] / r["opaque"])[:n]
for name, rows in (("current only (new misses?)", a), ("new only (new over-paints?)", b)):
    print(name, [(r["row"], round(100 * r["current_only"] / r["opaque"], 1), round(100 * r["new_only"] / r["opaque"], 1)) for r in rows])
print("ROWS", ",".join(str(r) for r in sorted({r["row"] for r in a + b})))
