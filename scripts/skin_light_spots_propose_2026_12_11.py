"""Light spots, VV1-VV5 heads: the proposal step behind scripts/skin_gate_light_spots_2026_12_11.py.  Hair first, then
the learned skin/hair/eye/lip/line classifier (scripts/skin_pixel_classifier.py) proposes the untoned light face
pixels, and anatomy gates keep only warm, skin-like spots away from the hair, the eyes, the brows and the lips.
The proposals were rendered, checked by eye, and the approved ones written as the reviewed list.
    python -B scripts/skin_light_spots_propose_2026_12_11.py <repo> <out dir> [game ...]
Writes <out>/<game>_<stem>.npz (add, hold), <out>/list.txt, <out>/report.txt (held-out accuracy, confusion)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

repo, outd = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
only = set(sys.argv[3:])
for p in ("src", "scripts", "tests"):
    sys.path.insert(0, str(repo / p))
import skin_pixel_classifier as K  # noqa: E402
import skin_release_gate as G  # noqa: E402
import skin_marks_audit as M  # noqa: E402
import vv_skin_tone_art as art  # noqa: E402
import skin_gate_lips_2026_12_10 as LIPS  # noqa: E402
import skin_gate_eyes_vv123_2026_12_10 as Y  # noqa: E402

G.S.IMAGES = repo / "research" / "game-images"
M.S.IMAGES = G.S.IMAGES
MARKS = repo / "assets" / "skin_tones" / "owner_edits"
outd.mkdir(parents=True, exist_ok=True)
LIGHT_L = 0.45      # lighter than this, an untoned pixel shows as a light spot on Ebony
rng = np.random.default_rng(20261211)


def protect(g, stem, a):
    """Every eye-white rule of the repo, the owner's OUT list and UNTONE (the same guard as the sweep)."""
    import skin_gate_forehead_2026_12_08 as FH
    shape = a.shape[:2]
    out = np.zeros(shape, bool)
    op = a[..., 3] > 0
    lc = G.S.lab(a)
    spec = next(s for s in art.sheets_of(int(g[2])) if Path(s["name"]).stem == stem)
    cw, ch = spec["cell"]
    for y0 in range(0, shape[0] - ch + 1, ch):
        for x0 in range(0, shape[1] - cw + 1, cw):
            s = (slice(y0, y0 + ch), slice(x0, x0 + cw))
            out[s] |= M.eye_whites(lc[s], op[s], big=cw >= 80)
    if g in ("vv1", "vv2", "vv3"):
        import skin_head_sweep as HS
        import test_skin_head_sweep as THS
        out |= HS.eye_whites(lc, op) & ~THS.owner_skin(g, stem, shape)
    else:
        import skin_vv45_heads_full as F45
        out |= F45.eye_whites(lc, op, F45.BIG_PUPIL_MAX if stem.startswith("BigHeads") else F45.PUPIL_MAX)
    try:
        out |= FH.release_eye_whites(int(g[2]), stem, a)
    except Exception:  # noqa: BLE001
        pass
    import test_skin_gate_owner_heads as TO
    for gg, s, r, f, px in TO.OUT:
        if (f"vv{gg}", s) == (g, stem):
            for y, x in px:
                out[r * 65 + y, f * 40 + x] = True
    out |= LIPS.pixels(Y.UNTONE, g, stem, shape)
    return out


per_game = {}
for gi in range(1, 6):
    g = f"vv{gi}"
    if only and g not in only:
        continue
    tr_X, tr_y, te_X, te_y, cands = [], [], [], [], []
    for spec in art.sheets_of(gi):
        if spec["kind"] != "heads":
            continue
        stem = Path(spec["name"]).stem
        if not (MARKS / g / stem / "mask.png").exists():
            continue
        try:
            a = G.stock(g, stem).astype(np.uint8)
        except Exception:  # noqa: BLE001
            continue
        mask = np.array(Image.open(MARKS / g / stem / "mask.png").convert("RGBA"))[..., 3] > 0
        guard = protect(g, stem, a)
        lips = LIPS.pixels(LIPS.LIPS, g, stem, mask.shape)
        cw, ch = spec["cell"]
        for r in range(a.shape[0] // ch):
            for f in range(a.shape[1] // cw):
                sl = (slice(r * ch, (r + 1) * ch), slice(f * cw, (f + 1) * cw))
                rgba = a[sl]
                op = rgba[..., 3] > 0
                skin = mask[sl] & op
                if skin.sum() < 20:
                    continue
                eyes = guard[sl] & op
                X, mass, shape = K.features(rgba, skin, eyes)
                L = X[..., 0]
                strong = shape & (X[..., K.FEATURES.index("palette_dist")] < 0.03)
                y = K.labels(op, skin, mass, L, eyes=eyes, lips=lips[sl], hair_shape=strong)
                # training / held-out samples: up to 80 pixels per class per frame
                test = r % 3 == 0
                for c in range(len(K.NAMES)):
                    idx = np.flatnonzero(y.ravel() == c)
                    if len(idx) > 80:
                        idx = rng.choice(idx, 80, replace=False)
                    (te_X if test else tr_X).append(X.reshape(-1, X.shape[-1])[idx])
                    (te_y if test else tr_y).append(np.full(len(idx), c, np.int8))
                # candidates: untoned light pixels in the face, joined to the skin, never an eye or a lip
                # a light spot: at least as light as this face's own skin (median - 0.08), or near-white
                face = ndimage.binary_dilation(K.face_hull(skin), K.N8)
                mid = float(np.median(L[skin]))
                chroma = X[..., K.FEATURES.index("chroma")]
                white = (L >= 0.80) & (chroma < 0.05)
                light = op & ~skin & ((L >= max(LIGHT_L, mid - 0.08)) | white) & face & ~eyes & ~lips[sl]
                comp, n = ndimage.label(light, K.N8)
                if not n:
                    continue
                ok = np.zeros(n + 1, bool)
                ok[np.unique(comp[light & ndimage.binary_dilation(skin, K.N8)])] = True
                ok[0] = False
                cand = ok[comp]
                # gates (never added, whatever the model says): the hair's shape or the hair's colors; a neutral
                # white within 2 px of an eye white or a pupil (an eye's own white the guards missed)
                pupils = op & ~skin & (L < K.LINE_L) & K.face_hull(skin)
                near_eye = ndimage.binary_dilation(eyes | pupils, K.N8, iterations=2) & white
                hairy = shape | (X[..., K.FEATURES.index("palette_dist")] < K.PALETTE_MATCH)
                # only warm, skin-like colors: the orange-tan highlights (neutral whites were decided by the
                # sweep); within 0.12 of one of this face's own skin colors (a gate, never a feature)
                lab = K.oklab(rgba[..., :3])
                hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
                warm = (chroma >= 0.03) & (hue >= 15) & (hue <= 115)
                sk = lab[skin]
                if len(sk) > 200:
                    sk = sk[np.linspace(0, len(sk) - 1, 200).astype(int)]
                near_skin = np.zeros(op.shape, bool)
                ys_, xs_ = np.nonzero(cand)
                if len(ys_):
                    dd = np.linalg.norm(lab[ys_, xs_][:, None, :] - sk[None, :, :], axis=-1).min(axis=1)
                    near_skin[ys_, xs_] = dd < 0.12
                # the eye's own ring (R1: never shrink an eye): 4-touching an eye white, a pupil or an unmarked white
                N4 = ndimage.generate_binary_structure(2, 1)
                big = rgba.shape[1] >= 80
                eye_any = eyes | pupils | (white & ~skin & K.face_hull(skin))
                ring = ndimage.binary_dilation(eye_any, N4)
                # brows: above an eye (up to 4 rows, 8 on big heads), more colorful than this face's skin
                up = 8 if big else 4
                around = ndimage.binary_dilation(eyes | pupils, N4, iterations=2)
                above = np.zeros(op.shape, bool)
                for k in range(1, up + 1):
                    above[:-k] |= around[k:]
                brow = above & (chroma > float(np.median(chroma[skin])) + 0.03)
                # lips: below the eyes, red or pink (OKLab hue under 45), more colorful than this face's skin
                eye_rows = np.nonzero((eyes | pupils).any(axis=1))[0]
                below = np.zeros(op.shape, bool)
                below[(eye_rows.max() + 1) if len(eye_rows) else 0:] = True
                lip = below & (hue < 45) & (chroma > float(np.median(chroma[skin])) + 0.02)
                gate = hairy | near_eye | ~warm | ~near_skin | ring | brow | lip
                for yy, xx in zip(*np.nonzero(cand)):
                    cands.append((stem, r, f, int(yy), int(xx), bool(gate[yy, xx]), X[yy, xx]))
        print(g, stem, "frames done", len(cands), "candidates so far", flush=True)
    Xtr, ytr = np.concatenate(tr_X), np.concatenate(tr_y)
    Xte, yte = np.concatenate(te_X), np.concatenate(te_y)
    clf = K.train(Xtr, ytr)
    pred, _ = K.predict(clf, Xte)
    conf = K.confusion(yte, pred)
    acc = float((pred == yte).mean())
    clf = K.train(np.concatenate([Xtr, Xte]), np.concatenate([ytr, yte]))
    Xc = np.array([c[6] for c in cands]) if cands else np.zeros((0, len(K.FEATURES)), np.float32)
    pc, pp = K.predict(clf, Xc)
    per_game[g] = (acc, conf, len(cands))
    sheets = {}
    lines = []
    for (stem, r, f, yy, xx, inshape, _), c, p in zip(cands, pc, pp):
        spec = art.spec_named(gi, f"{stem}.png") if hasattr(art, "spec_named") else None
        if stem not in sheets:
            a_shape = G.stock(g, stem).shape[:2]
            sheets[stem] = (np.zeros(a_shape, bool), np.zeros(a_shape, bool))
        (cw, ch), _ = G.cell_of(g, stem)
        Y_, X_ = r * ch + yy, f * cw + xx
        skin_ok = c == K.SKIN and p[K.SKIN] >= 0.7 and not inshape
        sheets[stem][0 if skin_ok else 1][Y_, X_] = True
        lines.append(f"{g} {stem} r{r} f{f} y{yy} x{xx} {'add' if skin_ok else 'hold'} {K.NAMES[c]} "
                     f"p_skin={p[K.SKIN]:.2f} shape={int(inshape)}")
    for stem, (add, hold) in sheets.items():
        np.savez_compressed(outd / f"{g}_{stem}.npz", add=add, hold=hold)
        print(g, stem, "add", int(add.sum()), "hold", int(hold.sum()), flush=True)
    with open(outd / "list.txt", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
with open(outd / "report.txt", "a", encoding="utf-8") as fh:
    for g, (acc, conf, n) in per_game.items():
        fh.write(f"{g}: held-out accuracy {acc:.4f} (heads of rows 0, 3, 6, ...), candidates {n}\n")
        fh.write("  truth \\ predicted: " + " ".join(f"{x:>6}" for x in K.NAMES) + "\n")
        for i, row in enumerate(conf):
            fh.write(f"  {K.NAMES[i]:>17}: " + " ".join(f"{v:>6}" for v in row) + "\n")
print(open(outd / "report.txt", encoding="utf-8").read())
