"""Eye whites neat (round, like the partner eye mirrored), VV4/VV5 heads -- row-run model.
    python -B detect2.py <repo> <out dir> [game ...] [--only game:stem:row:frame]
Writes <out>/<game>_<stem>.npz: add, remove, eadd, erm, ctr; list.txt one frame per line."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

args = sys.argv[1:]
only = None
if "--only" in args:
    i = args.index("--only")
    only = args[i + 1].split(":")
    only = (only[0], only[1], int(only[2]), int(only[3]))
    del args[i:i + 2]
repo, outd = Path(args[0]).resolve(), Path(args[1])
games = args[2:] or ["vv4", "vv5"]
for p in ("src", "scripts"):
    sys.path.insert(0, str(repo / p))
import skin_release_gate as G  # noqa: E402
import skin_anatomy as SA  # noqa: E402

G.S.IMAGES = repo / "research" / "game-images"
MK = repo / "assets/skin_tones/owner_edits"
N8 = np.ones((3, 3), bool)
outd.mkdir(parents=True, exist_ok=True)
STEMS = ["male_heads00", "male_heads10", "female_heads00", "female_heads10", "BigHeads00", "BigHeads10"]


def frame(l, op, m, big, dbg=False):
    L, C, Hh = SA.oklch(l)
    Cc = C
    colorful = (C >= 0.05) & ((Hh <= -40) | (Hh >= 110))
    face = m & (L >= 0.3)
    if face.sum() < 20:
        return None
    medL = float(np.median(L[face]))
    light = op & ~m & (((L >= 0.75) & ((C < 0.09) | colorful)) | ((L >= 0.5) & (C < 0.03) & ~colorful))
    iris_px = op & ~m & ~light & (colorful | (L < medL - 0.2))
    # an iris run touches unmarked light on its row
    hl = np.zeros_like(light)
    hl[:, 1:] |= light[:, :-1]
    hl[:, :-1] |= light[:, 1:]
    seed = iris_px & hl
    lab_, n = ndimage.label(iris_px, N8)
    ids = np.unique(lab_[seed])
    blobs = []
    lo, hi = (4, 80) if big else (2, 16)
    for i in ids[ids > 0]:
        b = lab_ == i
        if not lo <= b.sum() <= hi:
            continue
        yy, xx = np.nonzero(b)
        if yy.max() - yy.min() > (9 if big else 4) or xx.max() - xx.min() > (10 if big else 5):
            continue
        # it needs a dark or colored heart (a pupil or an iris), not only lid shading
        if not ((L[b] < 0.45) | colorful[b]).any():
            continue
        blobs.append(dict(b=b, y0=yy.min(), y1=yy.max(), x0=xx.min(), x1=xx.max(), cy=yy.mean(), cx=xx.mean()))
    best = None
    for i in range(len(blobs)):
        for j in range(i + 1, len(blobs)):
            e, f = blobs[i], blobs[j]
            dyy, dxx = abs(e["cy"] - f["cy"]), abs(e["cx"] - f["cx"])
            if dyy <= (3 if big else 1.5) and (8 if big else 4) <= dxx <= (40 if big else 14):
                sc = dyy + abs(e["b"].sum() - f["b"].sum()) * 0.1
                if best is None or sc < best[0]:
                    best = (sc, e, f)
    if dbg:
        print("blobs", [(b["y0"], b["y1"], b["x0"], b["x1"]) for b in blobs])
    if best is None:
        return None
    _, e, f = best
    if e["cx"] > f["cx"]:
        e, f = f, e
    yc = int(round((e["cy"] + f["cy"]) / 2))
    cols = np.nonzero((m | light)[yc])[0]
    lm, rm_ = e["cx"] - cols.min(), cols.max() - f["cx"]
    frontal = abs(lm - rm_) <= (3 if big else 2)

    def span(bl, y):
        xs = np.nonzero(bl["b"][y])[0]
        return (xs.min(), xs.max()) if xs.size else (bl["x0"], bl["x1"])

    def run(y, x, step):
        n = 0
        while 0 <= x < light.shape[1] and light[y, x]:
            n += 1
            x += step
        return n

    ys = range(min(e["y0"], f["y0"]), max(e["y1"], f["y1"]) + 1)
    outer, oe_, of_ = {}, {}, {}
    for y in range(min(e["y0"], f["y0"]) - 1, max(e["y1"], f["y1"]) + 2):
        a0, _ = span(e, y)
        _, b1 = span(f, y)
        oe_[y], of_[y] = run(y, a0 - 1, -1), run(y, b1 + 1, +1)
        outer[y] = max(oe_[y], of_[y])
    add = np.zeros_like(m)
    for y in ys:
        allow = max(outer.get(y + k, 0) for k in (-1, 0, 1))
        _, a1 = span(e, y)
        b0, _ = span(f, y)
        if b0 - a1 < 2 or not light[y, a1 + 1:b0].all():
            continue
        if not (max(oe_.get(y + k, 0) for k in (-1, 0, 1)) and max(of_.get(y + k, 0) for k in (-1, 0, 1))):
            continue
        for x in range(a1 + 1, b0):
            if light[y, x] and (x - a1) > allow and (b0 - x) > allow:
                # only light joined to an eye along the row
                if all(light[y, a1 + 1:x]) or all(light[y, x + 1:b0]):
                    add[y, x] = True
    # a cut that leaves the two whites still joined is no neat split: drop it
    if add.any():
        lab2, _ = ndimage.label(light & ~add, N8)
        se = np.unique(lab2[ndimage.binary_dilation(e["b"], N8) & (lab2 > 0)])
        sf = np.unique(lab2[ndimage.binary_dilation(f["b"], N8) & (lab2 > 0)])
        if set(se.tolist()) & set(sf.tolist()):
            add[:] = False
    # below each eye: light right under the iris that the partner eye does not have (mirrored)
    for ee, oo in ((e, f), (f, e)) if frontal else ():
        for y in (ee["y1"] + 1,):
            if y >= light.shape[0]:
                continue
            for x in range(ee["x0"], ee["x1"] + 1):
                if not light[y, x] or Cc[y, x] < 0.045:
                    continue
                if y == ee["y1"] + 2 and not add[y - 1, x]:
                    continue
                my = int(round(y + oo["cy"] - ee["cy"]))
                mx = int(round(oo["cx"] - (x - ee["cx"])))
                if 0 <= my < light.shape[0] and 0 <= mx < light.shape[1] and light[my, mx]:
                    continue
                add[y, x] = True
    return add, e, f, frontal


rep = []
for g in games:
    for stem in STEMS:
        if only and (g, stem) != only[:2]:
            continue
        sdir = MK / g / stem
        if not (sdir / "mask.png").exists():
            continue
        (cw, ch), heads = G.cell_of(g, stem)
        a = G.stock(g, stem)
        A = a[..., 3]
        m0 = (np.array(Image.open(sdir / "mask.png").convert("RGBA"))[..., 3] > 0) & (A > 0)
        lc = G.S.lab(a)
        big = cw >= 80
        eadd = np.zeros_like(m0)
        erm = np.zeros_like(m0)
        ctr = np.zeros_like(m0)
        for y0 in range(0, A.shape[0] - ch + 1, ch):
            for x0 in range(0, A.shape[1] - cw + 1, cw):
                if only and (y0 // ch, x0 // cw) != only[2:]:
                    continue
                s = (slice(y0, y0 + ch), slice(x0, x0 + cw))
                op = A[s] > 0
                r = frame(lc[s], op, m0[s] & op, big, dbg=bool(only))
                if r is None:
                    continue
                add, e, f, fr_ = r
                if add.any():
                    eadd[s] |= add
                    for ee in (e, f):
                        ctr[y0 + int(round(ee["cy"])), x0 + int(round(ee["cx"]))] = True
                    pts = " ".join(f"{y}:{x}" for y, x in zip(*np.nonzero(add)))
                    rep.append(f"{g} {stem} {y0 // ch} {x0 // cw} {int(add.sum())} {'F' if fr_ else 'S'} {pts}")
        if not only:
            np.savez_compressed(outd / f"{g}_{stem}.npz", add=eadd, remove=erm, eadd=eadd, erm=erm, ctr=ctr)
        print(g, stem, "frames", sum(1 for r in rep if r.startswith(f"{g} {stem} ")), "tone", int(eadd.sum()),
              flush=True)
if only:
    print("\n".join(rep))
else:
    (outd / "list.txt").write_text("\n".join(rep) + "\n")





