"""Measure (before using it) whether "smoothness" separates bald scalp from hair on the head sheets.

    python measure_scalp.py <workbench game folder> <out.txt>

For each head sheet, row and turn: the current mask's skin pieces OUTSIDE the face envelope (spots where fewer than
25% of the other rows have skin) that touch the in-envelope face skin.  For each piece: size and the mean 3x3
standard deviation of OKLab lightness (hair is streaky, a scalp is smooth).  Listed per row (sum over turns) so the
known bald rows can be compared with the hair rows.  Read only.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc  # noqa: E402

EIGHT = np.ones((3, 3), bool)


def local_std(L):
    m = ndimage.uniform_filter(L, 3)
    m2 = ndimage.uniform_filter(L * L, 3)
    return np.sqrt(np.maximum(m2 - m * m, 0))


def pieces(cur, op, L, R):
    """Yield (row, size, mean_std, top_share) for each outside-envelope piece touching the face skin."""
    s = cur.astype(np.float32)
    tot = s.sum(0)
    for n in range(R):
        prev = (tot - s[n]) / max(R - 1, 1)
        env = ndimage.binary_dilation(prev >= 0.25, EIGHT)
        inside = cur[n] & env
        out = cur[n] & ~env
        lab, k = ndimage.label(out, EIGHT)
        if not k:
            continue
        sd = local_std(L[n])
        touch = ndimage.binary_dilation(inside, EIGHT)
        for i in range(1, k + 1):
            p = lab == i
            if not (p & touch).any():
                continue
            ys = np.nonzero(p)[0]
            fy = np.nonzero(inside)[0]
            top = (ys < (fy.min() if len(fy) else 0) + 0.25 * (np.ptp(fy) if len(fy) else 1)).mean()
            yield n, int(p.sum()), float(sd[p].mean()), float(top)


def main():
    bench, out = Path(sys.argv[1]), Path(sys.argv[2])
    lines = []
    for stem in ("male_heads00", "male_heads10", "female_heads00", "female_heads10", "bigheads00", "bigheads10"):
        art, mask = sc.load(bench, stem)
        cells = sc.cells(stem, art)
        cur = sc.cells(stem, ((mask >= 128) & (art[..., 3] > 0))[..., None])[..., 0]
        op = cells[..., 3] > 0
        L = sc.to_oklab(cells[..., :3])[..., 0]
        R, C = cells.shape[:2]
        per = {}
        for c in range(C):
            for n, size, sd, top in pieces(cur[:, c], op[:, c], L[:, c], R):
                a = per.setdefault(n, [0, 0.0, 0.0])
                a[0] += size
                a[1] += sd * size
                a[2] += top * size
        lines.append(f"== {stem}: rows with outside-envelope skin touching the face (pixels, mean 3x3 L std, share on top)")
        for n in sorted(per, key=lambda n: -per[n][0])[:15]:
            size, sdw, topw = per[n]
            lines.append(f"row {n:2d}: {size:5d} px, L std {sdw / size:.4f}, top {topw / size:.2f}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
