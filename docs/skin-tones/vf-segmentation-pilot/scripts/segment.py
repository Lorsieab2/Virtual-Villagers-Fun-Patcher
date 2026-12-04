"""VF skin segmentation pilot (2026-12-03): skin by ANATOMY (cross-outfit / cross-hairstyle consensus), not by colour.

    python segment.py <workbench game folder> <pilot folder> [sheet ...]

Read only: <bench>\\layers\\<sheet>\\Game art (locked).png and Skin mask.png (the current colour-rule mask).
Writes only inside <pilot folder>\\<sheet>\\ and <pilot folder>\\metrics.json.  No .xcf, no GIMP, no game files.

THE METHOD ("anatomy consensus + seeded growing"), per sheet, per frame column (one pose / one head turn):
 1. Material prior (evidence, not decision): a pixel can be skin only if its OKLab colour is warm and skin-like
    (hue 30-112 deg, chroma 0.02-0.17, lightness 0.30-0.995).  This prior is NEVER widened; colour alone never
    makes a pixel skin.
 2. Anatomy anchors (rule 4/7): at the same pose, exposed anatomy is rendered with the same pixels in every
    outfit (or hairstyle) that exposes it; clothing changes with the outfit.  A pixel is an ANCHOR when at least
    K_OTHERS OTHER rows have a pixel within T_MATCH (OKLab) at the same spot of the same pose.  Only other rows
    vote, so nothing is learned from the outfit being decided (leave-one-outfit-out by construction).
 3. Anatomy envelope: every spot where any row has an anchor (dilated ENV_DIL px for small shifts between
    outfits).  It is the pose's anatomical reference ("where skin can be in this pose").
 4. Seeded region growing inside each cell from its anchors: a skin-like neighbour whose colour continues the
    skin's shading (OKLab step < T_GROW from an adjacent skin pixel) joins IF it is inside the envelope.
    Connected growth that leaves the envelope is UNCERTAIN (orange), never skin.
 5. Weak evidence (only 1..K_OTHERS-1 other rows agree, or skin-like pixels touching skin but not connected
    smoothly) is UNCERTAIN.  Uncertain pixels stay unchanged and are flagged.
 6. Classes (rule 12 colours): skin green; bodies: other opaque = clothing blue, dark lines grey; heads: other
    opaque inside the face envelope = facial detail red (eyes, brows, lips, beard), outside = hair purple.
Holiday sheets (VF2 patcher art, ONE outfit): the anchors come from the matching pose columns of the game's own
<sex>_bodies00 (frames 0-31), _actions00 (32-46) and _sit00 (47-55); the portrait from highrez_bodies_final2
(men left, women right).  So the Holiday outfit is a true held-out test: no pixel of it is used to decide it.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc
import eyes  # noqa: E402

GATE_H, GATE_C, GATE_L = (30.0, 112.0), (0.02, 0.17), (0.30, 0.995)
T_MATCH, K_OTHERS, T_GROW, ENV_DIL = 0.015, 2, 0.05, 2
T_REF = 0.04          # a grown pixel this far from the pose's reference skin colour at that spot is uncertain
PAL_STEP = 0.012      # OKLab step of the "this person's own skin colours" palette (isolated regions -> uncertain)
ISO_MIN = 4           # pixels: an isolated skin-palette region at least this big is flagged uncertain
EIGHT = np.ones((3, 3), bool)
LINE_L = 0.22


def lab_gate(rgb):
    lab = sc.to_oklab(rgb).astype(np.float32)
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(A, B)
    H = np.degrees(np.arctan2(B, A))
    gate = (H >= GATE_H[0]) & (H <= GATE_H[1]) & (C >= GATE_C[0]) & (C <= GATE_C[1]) & (L >= GATE_L[0]) & (L <= GATE_L[1])
    return lab, gate


def votes(tlab, tok, rlab, rok, same_index=None):
    """For each target cell pixel: how many reference cells have a pixel within T_MATCH at the same spot.
    tlab [T,h,w,3], tok [T,h,w]; rlab [R,h,w,3], rok [R,h,w].  same_index[t] = the reference index that IS
    target t (it never votes for itself)."""
    T = tlab.shape[0]
    out = np.zeros(tok.shape, np.int16)
    for t in range(T):
        d = np.sqrt(((rlab - tlab[t][None]) ** 2).sum(-1))            # [R,h,w]
        hit = (d < T_MATCH) & rok & tok[t][None]
        if same_index is not None and same_index[t] is not None:
            hit[same_index[t]] = False
        out[t] = hit.sum(0)
    return out


def grow(lab, op, gate, seed, env, ref=None, has_ref=None):
    """Seeded region growing in one cell.  Returns (skin, uncertain).  Where the pose's anatomical reference has a
    skin colour at a spot (ref/has_ref: the median of the other rows' anchors there), a grown pixel must also be
    within T_REF of it, else it is uncertain: a skin-coloured pattern beside a leg is not the leg."""
    skin = seed.copy()
    unsure = np.zeros_like(seed)
    h, w = seed.shape
    if ref is not None:
        far = has_ref & (np.sqrt(((lab - ref) ** 2).sum(-1)) >= T_REF)
    else:
        far = np.zeros_like(seed)
    for _ in range(60):
        cand = op & gate & ~skin & ~unsure & ndimage.binary_dilation(skin, EIGHT)
        if not cand.any():
            break
        best = np.full((h, w), np.inf, np.float32)
        ys, xs = np.nonzero(cand)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                y2, x2 = ys + dy, xs + dx
                ok = (y2 >= 0) & (y2 < h) & (x2 >= 0) & (x2 < w)
                yy, xx, y2, x2 = ys[ok], xs[ok], y2[ok], x2[ok]
                nb = skin[y2, x2]
                d = np.sqrt(((lab[yy, xx] - lab[y2, x2]) ** 2).sum(-1))
                d = np.where(nb, d, np.inf)
                best[yy, xx] = np.minimum(best[yy, xx], d)
        join = cand & (best < T_GROW)
        if not join.any():
            break
        skin |= join & env & ~far
        unsure |= join & (~env | far)
    return skin, unsure


def palette_keys(lab):
    q = np.round(lab / PAL_STEP).astype(np.int64) + 512
    return (q[..., 0] << 20) | (q[..., 1] << 10) | q[..., 2]


def face_consensus(lab, gate):
    """Heads: at each spot of one head turn, the other rows' median skin-like colour (ref) and the share of the other
    rows that show a skin-like pixel within T_REF of it there (prev).  Leave-one-row-out.  Faces sit in the same place
    in every hair-and-face row; hair changes from row to row, so a spot is FACE where most other rows agree."""
    N = lab.shape[0]
    ref = np.zeros(lab.shape, np.float32)
    prev = np.zeros(gate.shape, np.float32)
    masked = np.where(gate[..., None], lab, np.nan)
    for n in range(N):
        others = np.delete(masked, n, 0)
        with np.errstate(all="ignore"):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                r = np.nanmedian(others, 0)
        ok = ~np.isnan(r[..., 0])
        r = np.where(ok[..., None], r, 0)
        d = np.sqrt(((others - r[None]) ** 2).sum(-1))
        prev[n] = np.where(ok, (np.nan_to_num(d, nan=9) < T_REF).sum(0) / (N - 1), 0)
        ref[n] = r
    return ref, prev


HEAD_PREV = 0.5       # (v2, rejected: see METHOD.md) per-spot colour consensus on heads
CORE_PREV, ENV_PREV, PAL_T = 0.8, 0.3, 0.02
VETO_ENV = 0.25       # heads v4: a spot is inside the face envelope where >= this share of OTHER rows have skin there


def segment_heads_veto(lab, op, gate, cur):
    """Heads (v4, the pilot's head method).  Colour evidence (the current mask) AND anatomy (the face envelope of
    this head turn, from the OTHER rows' skin):  skin = current skin inside the envelope and joined (8-connected)
    to it; current skin outside the envelope (hair strands, a scalp, a collar) = UNCERTAIN, left unchanged and
    flagged; skin-like pixels inside the envelope touching skin that the colour rule left out = UNCERTAIN too.
    Nothing is added to skin by colour alone, and nothing outside the face geometry is recoloured."""
    N = lab.shape[0]
    cur = cur & op
    s = cur.astype(np.float32)
    tot = s.sum(0)
    cls = np.zeros(op.shape, np.uint8)
    env_any = np.zeros(op.shape[1:], bool)
    for n in range(N):
        prev = (tot - s[n]) / max(N - 1, 1)
        env = ndimage.binary_dilation(prev >= VETO_ENV, EIGHT, iterations=1)
        env_any |= env
        face = ndimage.binary_fill_holes(env)
        c = np.zeros(op.shape[1:], np.uint8)
        c[op[n] & face] = sc.FACE
        c[op[n] & ~face] = sc.HAIR
        # v4b (audit 2026-12-03: 7 of 8 pixels v4 flagged outside the envelope were real high foreheads and bald
        # scalps): a current-skin piece outside the envelope that JOINS the in-envelope face skin is skin (forehead,
        # scalp, ear); only pieces that do not touch the face are uncertain (hair glints, stray flecks)
        inside = cur[n] & env
        lab_o, ko = ndimage.label(cur[n] & ~env, EIGHT)
        if ko:
            touch = np.zeros(ko + 1, bool)
            touch[1:] = ndimage.maximum(ndimage.binary_dilation(inside, EIGHT), lab_o, np.arange(1, ko + 1)) > 0
            joined = touch[lab_o] & cur[n] & ~env
        else:
            joined = np.zeros_like(inside)
        skin = inside | joined
        unsure = (cur[n] & ~skin) | (op[n] & gate[n] & ~skin & env & ndimage.binary_dilation(skin, EIGHT)
                                     & ~cur[n] & (prev >= 0.5))
        c[unsure] = sc.UNSURE
        c[skin] = sc.SKIN
        cls[n] = c
    return cls, env_any


def segment_heads(lab, op, gate):
    """Heads (v3).  Hair-and-face rows are DIFFERENT faces, and the sheet repeats hairstyles in several colours, so
    neither exact recurrence (v1: blond hair recurs) nor a per-spot colour reference (v2: faces differ) works.
    Geometry does: the face sits in the same place in every row.  For each row, leaving the row itself out:
      core     = spots where >= CORE_PREV of the other rows show a skin-like pixel (cheeks, nose, chin);
      envelope = spots where >= ENV_PREV of the other rows do (forehead, temples, ears, neck);
      palette  = THIS person's own colours in their own core (so a pale or a ruddy face is judged by itself);
    skin grows from the core through smooth shading, inside the envelope, and only through colours within PAL_T
    of the person's own core palette.  Outside the envelope (a bald scalp, an ear only this head shows) or off the
    palette next to skin: uncertain.  Everything else opaque: hair outside the envelope, facial detail inside."""
    N = lab.shape[0]
    g = (op & gate).astype(np.float32)
    tot = g.sum(0)
    cls = np.zeros(op.shape, np.uint8)
    env_any = np.zeros(op.shape[1:], bool)
    for n in range(N):
        prev = (tot - g[n]) / max(N - 1, 1)
        core = prev >= CORE_PREV
        env = ndimage.binary_dilation(prev >= ENV_PREV, EIGHT, iterations=1)
        env_any |= env
        seed = op[n] & gate[n] & core
        c = np.zeros(op.shape[1:], np.uint8)
        face = ndimage.binary_fill_holes(env)
        c[op[n] & face] = sc.FACE
        c[op[n] & ~face] = sc.HAIR
        if seed.sum() < 5:
            cls[n] = c
            continue
        pal = lab[n][seed][::max(1, int(seed.sum()) // 400)]
        flat = lab[n].reshape(-1, 3)
        dmin = np.full(flat.shape[0], np.inf, np.float32)
        cand_idx = np.nonzero((op[n] & gate[n]).ravel())[0]
        if len(cand_idx):
            d = np.sqrt(((flat[cand_idx][:, None, :] - pal[None]) ** 2).sum(-1)).min(1)
            dmin[cand_idx] = d
        onpal = dmin.reshape(op.shape[1:]) < PAL_T
        skin, out_env = grow(lab[n], op[n], gate[n] & onpal, seed & onpal, env)
        touch = op[n] & gate[n] & ~skin & ndimage.binary_dilation(skin, EIGHT)
        unsure = out_env | touch
        c[unsure] = sc.UNSURE
        c[skin] = sc.SKIN
        cls[n] = c
    return cls, env_any


def segment_cells(lab, op, gate, vote, kind, env=None, cur=None):
    """lab/op/gate/vote: [N,h,w(,3)] cells of ONE pose (rows of a column).  Returns (classes, env)."""
    if kind == "head":
        return segment_heads_veto(lab, op, gate, env)    # env carries the current mask's cells for heads
    else:
        anchor = op & gate & (vote >= K_OTHERS)
        weak = op & gate & (vote >= 1) & ~anchor
    if env is None:
        env = ndimage.binary_dilation(anchor.any(0), EIGHT, iterations=ENV_DIL)
    N = lab.shape[0]
    cls = np.zeros(op.shape, np.uint8)
    # the pose's anatomical reference colour at each spot: the mean of the anchored rows, leaving the row itself out
    a3 = anchor[..., None]
    s_all, c_all = (lab * a3).sum(0), anchor.sum(0)
    face = ndimage.binary_fill_holes(ndimage.binary_dilation(env, EIGHT, iterations=1))
    for n in range(N):
        cnt = c_all - anchor[n]
        if kind == "head":
            ref, has = fref[n], prev[n] >= 0.2
        else:
            ref, has = (s_all - lab[n] * a3[n]) / np.maximum(cnt, 1)[..., None], cnt >= 2
        skin, out_env = grow(lab[n], op[n], gate[n], anchor[n] & env, env, ref, has)
        # weak or skin-like pixels touching the skin but not joined smoothly: uncertain
        touch = op[n] & gate[n] & ~skin & ndimage.binary_dilation(skin, EIGHT) & env
        unsure = out_env | (weak[n] & ~skin) | touch
        # a region in THIS person's own skin colours that no other outfit/hairstyle confirms and that is not joined
        # to the skin (a bare midriff only this outfit shows, or a beige garment): uncertain, never decided by colour
        if skin.any():
            pal = np.unique(palette_keys(lab[n][skin]))
            rest = op[n] & gate[n] & ~skin & ~unsure & (face if kind == "head" else True)
            lab_c, k = ndimage.label(rest, EIGHT)
            if k:
                inpal = np.isin(palette_keys(lab[n]), pal) & rest
                idx = np.arange(1, k + 1)
                size = ndimage.sum(rest, lab_c, idx)
                share = ndimage.sum(inpal, lab_c, idx) / np.maximum(size, 1)
                flag = np.zeros(k + 1, bool)
                flag[1:] = (size >= ISO_MIN) & (share >= 0.5)
                unsure |= flag[lab_c]
        c = np.zeros(op.shape[1:], np.uint8)
        L = lab[n][..., 0]
        if kind == "head":
            c[op[n] & face] = sc.FACE
            c[op[n] & ~face] = sc.HAIR
        else:
            c[op[n]] = sc.CLOTH
            c[op[n] & (L < LINE_L)] = sc.LINE
        if cur is not None and HYBRID:
            skin, unsure = hybrid(skin, unsure, cur[n] & op[n], anchor[n])
        c[unsure] = sc.UNSURE
        c[skin] = sc.SKIN
        cls[n] = c
    return cls, env


HYBRID = True


def hybrid(skin_a, unsure_a, cur, anchor):
    """Bodies v5 (the pilot's body method): colour evidence (the current mask) AND anatomy (cross-outfit anchors).
    * a connected piece of the current mask that holds at least one anchor (a pixel that 2+ other outfits show
      identically at this pose) is skin: anatomy confirms it, and its rims and feet come with it;
    * a piece of the current mask with NO anchor (a dress print, a beige sash, a bare midriff only this outfit
      shows) is UNCERTAIN: never decided by colour alone; it stays unchanged and is flagged;
    * a pixel only the anatomy method calls skin is added only if it is itself an anchor; grown-only: uncertain."""
    lab_c, k = ndimage.label(cur, EIGHT)
    support = np.zeros(k + 1, bool)
    if k:
        support[1:] = ndimage.maximum(anchor, lab_c, np.arange(1, k + 1)) > 0
    supported = support[lab_c] & cur
    # v5b (audit 2026-12-03: on male bodies, anchor-only additions included khaki trousers and socks that several
    # outfits SHARE): an anchor-only pixel is added only if its piece joins the confirmed skin; else uncertain
    add = skin_a & anchor & ~cur
    lab_a, ka = ndimage.label(add, EIGHT)
    if ka:
        joined = np.zeros(ka + 1, bool)
        joined[1:] = ndimage.maximum(ndimage.binary_dilation(supported, EIGHT), lab_a, np.arange(1, ka + 1)) > 0
        add_ok = joined[lab_a] & add
    else:
        add_ok = add
    skin = supported | add_ok
    unsure = (cur & ~supported) | (add & ~add_ok) | (skin_a & ~anchor & ~cur) | (unsure_a & ~skin)
    return skin, unsure & ~skin


def prep(bench, stem):
    art, mask = sc.load(bench, stem)
    lab, gate = lab_gate(art[..., :3])
    op = art[..., 3] > 0
    # anti-aliased rim pixels (partial alpha) are judged like any other: the game stores their skin colour
    return art, mask, lab, gate & op, op


def segment_sheet(bench, stem):
    cols, rows, kind = sc.LAYOUT[stem]
    art, mask, lab, gate, op = prep(bench, stem)
    C_lab, C_gate, C_op = sc.cells(stem, lab), sc.cells(stem, gate[..., None])[..., 0], sc.cells(stem, op[..., None])[..., 0]
    R, C = C_op.shape[:2]
    cls = np.zeros(C_op.shape, np.uint8)
    envs = []
    vote_all = np.zeros(C_op.shape, np.int16)
    C_cur = sc.cells(stem, (mask >= 128)[..., None])[..., 0]
    if kind != "holiday":
        for c in range(C):
            v = votes(C_lab[:, c], C_gate[:, c], C_lab[:, c], C_gate[:, c], same_index=list(range(R)))
            vote_all[:, c] = v
            cls[:, c], env = segment_cells(C_lab[:, c], C_op[:, c], C_gate[:, c], v, kind,
                                           env=C_cur[:, c] if kind == "head" else None, cur=C_cur[:, c])
            envs.append(env)
    else:
        sex = stem.split("_")[1]
        if stem.endswith("_portrait"):
            refs = [("highrez_bodies_final2", 1 if sex == "female" else 0)]
        else:
            refs = [(f"{sex}_bodies00", f) for f in range(32)] + [(f"{sex}_actions00", f) for f in range(15)] + \
                   [(f"{sex}_sit00", f) for f in range(9)]
        cache = {}
        for c, (rstem, rc) in enumerate(refs):
            if rstem not in cache:
                _, _, rlab, rgate, rop = prep(bench, rstem)
                cache[rstem] = (sc.cells(rstem, rlab), sc.cells(rstem, rgate[..., None])[..., 0])
            rl, rg = cache[rstem]
            v = votes(C_lab[:, c], C_gate[:, c], rl[:, rc], rg[:, rc])
            vote_all[:, c] = v
            # the pose's envelope comes from the reference sheet's own anchors
            rv = votes(rl[:, rc], rg[:, rc], rl[:, rc], rg[:, rc], same_index=list(range(rl.shape[0])))
            env = ndimage.binary_dilation((rg[:, rc] & (rv >= K_OTHERS)).any(0), EIGHT, iterations=ENV_DIL)
            cls[:, c], env = segment_cells(C_lab[:, c], C_op[:, c], C_gate[:, c], v, kind, env=env, cur=C_cur[:, c])
            envs.append(env)
    full_cls = sc.uncells(stem, cls[..., None], art.shape)[..., 0]
    full_vote = sc.uncells(stem, vote_all[..., None], art.shape)[..., 0]
    return art, mask, full_cls, full_vote, envs


def metrics(art, mask, cls, stem):
    op = art[..., 3] > 0
    n = int(op.sum())
    cur = (mask >= 128) & op
    new = cls == sc.SKIN
    uns = cls == sc.UNSURE
    rows = sc.LAYOUT[stem][1]
    h = sc.cell_hw(stem, art.shape)[0]
    per_row = []
    for r in range(max(rows, 1)):
        sl = slice(r * h, (r + 1) * h)
        o = op[sl]
        per_row.append({"row": r, "opaque": int(o.sum()), "new_only": int((new[sl] & ~cur[sl]).sum()),
                        "current_only": int((cur[sl] & ~new[sl]).sum()), "current_only_flagged": int((cur[sl] & uns[sl]).sum()),
                        "skin_new": int(new[sl].sum()), "skin_current": int(cur[sl].sum()),
                        "skinlike_not_skin": int(((cls[sl] == sc.CLOTH) | (cls[sl] == sc.HAIR)).sum())})
    return {"opaque": n, "skin_current": int(cur.sum()), "skin_new": int(new.sum()), "uncertain": int(uns.sum()),
            "new_only": int((new & ~cur).sum()), "current_only": int((cur & ~new).sum()),
            "current_only_flagged_uncertain": int((cur & uns).sum()), "per_row": per_row}


def main():
    bench, pilot = Path(sys.argv[1]), Path(sys.argv[2])
    stems = sys.argv[3:] or sc.pilot_sheets(bench.name)
    mfile = pilot / "metrics.json"
    allm = json.loads(mfile.read_text(encoding="utf-8")) if mfile.is_file() else {}
    for stem in stems:
        art, mask, cls, vote, envs = segment_sheet(bench, stem)
        out = pilot / stem
        out.mkdir(parents=True, exist_ok=True)
        share = np.ones(cls.shape, np.float32)
        white = np.zeros(cls.shape, bool)
        if eyes.applies(stem):    # owner rule 2026-12-03: eye whites beside a pupil are protected (eyes.py)
            cls, share, white = eyes.protect(art, cls, stem)
            print(f"{stem}: eye whites protected {int(white.sum()):,} px; edge pixels at their skin share "
                  f"{int((share < 1).sum()):,}", flush=True)
        np.save(out / "_share.npy", share)
        np.save(out / "_eyewhite.npy", white)
        np.save(out / "_classes.npy", cls)
        np.save(out / "_votes.npy", vote.astype(np.int16))
        skin = np.zeros(art.shape[:2] + (4,), np.uint8)
        skin[cls == sc.SKIN] = 255
        sc.save(out / "mask - skin (native).png", skin)
        un = np.zeros(art.shape[:2] + (4,), np.uint8)
        un[cls == sc.UNSURE] = (255, 140, 0, 255)
        sc.save(out / "mask - uncertain (native).png", un)
        lut = np.array([sc.CLASS_COLOURS[k] for k in range(7)], np.uint8)
        sc.save(out / "multiclass map (native).png", lut[cls])
        m = metrics(art, mask, cls, stem)
        allm[stem] = m
        o = m["opaque"]
        print(f"{stem}: skin new {m['skin_new']:,} vs current {m['skin_current']:,}; new-only {100*m['new_only']/o:.2f}% "
              f"current-only {100*m['current_only']/o:.2f}% (of which flagged uncertain {m['current_only_flagged_uncertain']:,}); "
              f"uncertain {100*m['uncertain']/o:.2f}% of opaque", flush=True)
        mfile.write_text(json.dumps(allm, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
