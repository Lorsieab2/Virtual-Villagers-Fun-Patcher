"""The SMALL review set for the owner (rule 18 / Directive 3): the biggest uncertain regions, a few per sheet.

    python review_set.py <workbench game folder> <pilot folder> [--per-sheet 2] [--most 14]

For every pilot sheet: the uncertain (orange) pieces, joined per cell; the biggest piece of each cell scores the
cell.  The top --per-sheet cells of each sheet (different rows), then the --most biggest overall, become review
items.  Each item: "review\\NN <sheet> row R col C.png" = original (light bg) | current mask | pilot classes, at 8x,
the uncertain piece outlined in orange on the original; and a line in "review\\REVIEW LIST.txt" saying what to
decide and where a correction would spread.
Spreading rule (proposed, NOT run): an owner correction in one cell spreads only to cells of the SAME pose column
whose pixel at the same spot is the same colour (OKLab < 0.015: the anchor rule, proven correspondence), and for
heads only to the same row's other age (heads00 <-> heads10) where the pair is "same geometry" (age_pairs.py).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc  # noqa: E402

EIGHT = np.ones((3, 3), bool)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"), ap.add_argument("pilot")
    ap.add_argument("--per-sheet", type=int, default=2), ap.add_argument("--most", type=int, default=14)
    a = ap.parse_args()
    bench, pilot = Path(a.bench), Path(a.pilot)
    cands = []
    for stem in sc.pilot_sheets(bench.name):
        f = pilot / stem / "_classes.npy"
        if not f.is_file():
            continue
        cls = np.load(f)
        art, mask = sc.load(bench, stem)
        h, w = sc.cell_hw(stem, art.shape)
        cols, rows, kind = sc.LAYOUT[stem]
        U = sc.cells(stem, (cls == sc.UNSURE)[..., None])[..., 0]
        best = []
        for r in range(U.shape[0]):
            for c in range(U.shape[1]):
                lab, k = ndimage.label(U[r, c], EIGHT)
                if k:
                    sizes = ndimage.sum(U[r, c], lab, np.arange(1, k + 1))
                    best.append((float(sizes.max()), r, c, int(np.argmax(sizes)) + 1))
        best.sort(reverse=True)
        seen_rows = set()
        mine = []
        for size, r, c, i in best:
            if r in seen_rows:
                continue
            seen_rows.add(r)
            mine.append((size, stem, r, c, i))
            if len(mine) >= a.per_sheet:
                break
        cands += mine
    cands.sort(reverse=True)
    cands = cands[:a.most]
    out = pilot / "review"
    lines = ["REVIEW LIST (owner): for each picture, is the ORANGE-outlined piece bare skin (paint it) or not (leave it)?",
             "Picture: original | current colour mask (pink) | pilot classes (green skin, orange uncertain, blue cloth,",
             "purple hair, red facial detail).  Your answer spreads only where correspondence is proven (see",
             "review_set.py).  Nothing has been changed in any .xcf.", ""]
    lut = np.array([sc.CLASS_COLOURS[k][:3] for k in range(7)], np.uint8)
    for n, (size, stem, r, c, i) in enumerate(cands, 1):
        art, mask = sc.load(bench, stem)
        cls = np.load(pilot / stem / "_classes.npy")
        h, w = sc.cell_hw(stem, art.shape)
        sl = (slice(r * h, (r + 1) * h), slice(c * w, (c + 1) * w))
        piece_lab, _ = ndimage.label((cls[sl] == sc.UNSURE), EIGHT)
        piece = piece_lab == i
        o = sc.on_bg(art[sl], (235, 235, 235)).copy()
        edge = ndimage.binary_dilation(piece, EIGHT) & ~piece
        o[edge] = (255, 140, 0)
        m = sc.on_bg(art[sl], (235, 235, 235)).copy()
        m[(mask[sl] >= 128) & (art[sl][..., 3] > 0)] = (255, 0, 200)
        k = lut[cls[sl]]
        k[art[sl][..., 3] == 0] = (20, 20, 20)
        pic = np.concatenate([o, np.full((h, 2, 3), 255, np.uint8), m, np.full((h, 2, 3), 255, np.uint8), k], 1)
        sc.save(out / f"{n:02d} {stem} row {r} col {c}.png", sc.nn(pic, 8 if h <= 100 else 4))
        ys, xs = np.nonzero(piece)
        lines.append(f"{n:02d}  {stem} row {r} col {c}: {int(size)} uncertain px at cell x {xs.min()}-{xs.max()}, "
                     f"y {ys.min()}-{ys.max()} (sheet x {c * w + xs.min()}, y {r * h + ys.min()}).  "
                     f"Current mask has {int(((mask[sl] >= 128) & piece).sum())} of them as skin.")
    (out / "REVIEW LIST.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
