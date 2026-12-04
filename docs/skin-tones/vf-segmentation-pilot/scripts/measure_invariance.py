"""Step 0 of the pilot: MEASURE the anatomy idea on the game's own art before building on it.

    python measure_invariance.py <workbench game folder> <out.txt>

For every pilot sheet, for every frame column (bodies: one pose across 50 outfit rows; heads: one head turn
across 50 hair-and-face rows), at each pixel position it asks: across the rows where the CURRENT mask calls the
pixel skin, is the colour exactly the same (pose invariance of exposed anatomy)?  And where the current mask
calls it not skin, do the rows differ (clothing varies with the outfit)?  Also: silhouette agreement (alpha)
across rows, i.e. is the body geometry really repeated.
Read only: layers\\<sheet>\\Game art (locked).png and Skin mask.png.  Writes only <out.txt>.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc  # noqa: E402


def main():
    bench, out = Path(sys.argv[1]), Path(sys.argv[2])
    lines = []
    for stem in sc.pilot_sheets(bench.name):
        art, mask = sc.load(bench, stem)
        cells = sc.cells(stem, art)                      # [rows, cols, h, w, 4]
        mk = sc.cells(stem, mask[..., None])[..., 0] >= 128
        R, C, h, w = cells.shape[:4]
        rgb = cells[..., :3].astype(np.int32)
        packed = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        op = cells[..., 3] > 0
        same_skin = tot_skin = 0
        same_other = tot_other = 0
        sil = []
        modal_share = []
        for c in range(C):
            p, m, o = packed[:, c], mk[:, c], op[:, c]
            # silhouette agreement: IoU of each row's alpha with the column's majority alpha
            maj = o.mean(0) >= 0.5
            for r in range(R):
                u = (o[r] | maj).sum()
                if u:
                    sil.append((o[r] & maj).sum() / u)
            # exact colour agreement among skin rows at a position (pairs of rows)
            for y in range(h):
                for x in range(w):
                    rows = np.nonzero(m[:, y, x])[0]
                    if len(rows) >= 2:
                        vals, cnt = np.unique(p[rows, y, x], return_counts=True)
                        tot_skin += len(rows)
                        same_skin += cnt.max()
                    rows = np.nonzero(o[:, y, x] & ~m[:, y, x])[0]
                    if len(rows) >= 2:
                        vals, cnt = np.unique(p[rows, y, x], return_counts=True)
                        tot_other += len(rows)
                        same_other += cnt.max()
        lines.append(f"{stem}: {R} rows x {C} cols, cell {h}x{w}; silhouette IoU vs column majority: median "
                     f"{np.median(sil):.3f}, 10th pct {np.percentile(sil, 10):.3f}; "
                     f"current-skin pixels equal to the column's most common skin colour at that spot: "
                     f"{100 * same_skin / max(tot_skin, 1):.1f}%; non-skin pixels equal to the most common non-skin "
                     f"colour at that spot: {100 * same_other / max(tot_other, 1):.1f}%")
        print(lines[-1], flush=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
