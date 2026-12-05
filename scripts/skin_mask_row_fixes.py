"""Fix the VV1-VV3 skin marks row by row, for the rows the owner's eye check found wrong (2026-12-04).

The owner, 2026-12-04: "Theres heads where the skin isnt totaly colored in esp close to the hairline / Why in the
heck are the tan clothes still colored? And the first male head?"  Every row of every VV1-VV3 sheet was looked at
by eye (game art beside Ebony); the rows below had toned hair or cloth, or skin left untoned.  This works on the
committed marks (assets/skin_tones/owner_edits), one listed row at a time, and only on those rows:

  hair   (heads): hair is never skin, whatever its colour (orange, blond, grey, brown);
  cloth  (bodies): cloth is never skin, tan, khaki, straw and cream included;
  fill   (heads and bodies): the skin next to the marked skin -- the face up to the hairline, the arms, hands, legs
         and feet -- is skin.

Each row is told apart by colour against two palettes of its own, taken over all its frames: the skin (where the
row's mark has skin and nearly every row of the sheet has skin too, kept to the colours near their middle) and the
rest (hair or cloth: its unmarked pixels where hardly any row has skin).  A marked pixel nearer the rest than the
skin is taken out; an unmarked pixel beside the skin, close to it in OKLab and of its hue, and much nearer it than to
the rest, is put in, a pixel at a time.  A face's holes (brows, eyes, lips) are never grown into.  Bald scalps,
an almost bald head's short hair and long skirts have operations of their own.  Then every skin_NN layer is made to
follow mask.png, and the manifest is pinned again.

docs/skin-tones/fixing-masks-row-by-row.md gives the thresholds and the list of rows.

    python scripts/skin_mask_row_fixes.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import skin_masks_from_descriptions as S  # noqa: E402

N8 = np.ones((3, 3), bool)

# (game, sheet): {row: operations}.  From the eye check of 2026-12-04 (game art beside Ebony, every frame).
H, F, C = ("hair", "fill"), ("fill",), ("cloth", "fill")
# an almost bald head: its short hair is the top four rows of the head in each frame, and its colours are those
# of the scalp's shading, so it is told apart by place, not colour
CAP = ("cap",)
# a bald head: its scalp is skin where most heads have hair, so the fill is not held to where rows have skin
B = ("fill", "bald")
# a long tan skirt (VV3 women 18 and 19): it covers the legs, where most outfits have skin
SK = ("cloth", "skirt", "fill")
# the owner's close-ups of 2026-12-04: skin cut off from the mark (FR, HF), and a chest that is dress (NK)
FR = ("fill", "free")
HF = ("hair", "fill", "free")
NK = ("cloth", "fill", "neck")
MD = ("fill", "free", "midriff")
NECK_ROWS = 4
# the held baby on carrying.png: column 3 of row 0 (40 pixels wide), within its top 25 rows in every game
BABY_X, BABY_ROWS = 120, 25
CAP_DEPTH = 4


def _rows(ops, *rows):
    return {r: ops for r in rows}


ROWS: dict = {
    # VV1.  Men 1 and 14 are shirtless (the cream between the red tattoos, and the pale chest, are skin).
    ("vv1", "male_heads"): {**_rows(H, 0, 2, 3, 4, 5, 7, 13, 17), **_rows(B, 15, 16, 19)},
    ("vv1", "female_heads"): _rows(H, 0, 3, 6, 13, 16, 17, 18),
    ("vv1", "male_bodies00"): _rows(F, 4),
    # Man 19's gold robe: the owner, "color the left thigh and the neck" / "and the right knee".
    ("vv1", "male_bodies01"): {**_rows(F, 5, 6), **_rows(FR, 9)},
    ("vv1", "male_bodies11"): {**_rows(F, 5, 6), **_rows(FR, 9)},
    ("vv1", "male_actions01"): {**_rows(F, 5, 6), **_rows(FR, 9)},
    # Woman 3: "hand uncolored"; woman 5: "only a tiny bit of neck is showing"; woman 9: "fix midriff".
    ("vv1", "female_bodies00"): {**_rows(FR, 3), **_rows(MD, 9), **_rows(NK, 5)},
    ("vv1", "female_bodies10"): {**_rows(FR, 3), **_rows(MD, 9), **_rows(NK, 5)},
    ("vv1", "female_actions00"): {**_rows(C, 1), **_rows(FR, 3), **_rows(MD, 9), **_rows(NK, 5)},
    # VV2.  Man 16 wears a tan shirt and woman 4 a tan dress; man 22 is almost bald and man 29 bald.
    ("vv2", "male_heads"): {**_rows(H, 0, 1, 5, 7, 11, 13, 14, 15, 19, 20, 21, 23, 24, 26, 27),
                            **_rows(CAP, 22), **_rows(B, 29)},
    ("vv2", "male_heads_old"): {**_rows(H, 0, 1, 4, 5, 7, 11, 12, 13, 14, 17, 19, 20, 21, 23, 24, 25, 26, 27,
                                        28),
                                **_rows(F, 22), **_rows(B, 29)},
    ("vv2", "female_heads"): {**_rows(H, 1, 2, 4, 5, 6, 7, 13, 16, 18, 19, 22, 23, 24, 26, 27, 28, 29),
                              **_rows(HF, 17)},
    ("vv2", "female_heads_old"): _rows(H, 1, 2, 4, 5, 7, 13, 16, 17, 18, 19, 22, 23, 24, 25, 26, 27, 28, 29),
    ("vv2", "female_bodies00"): _rows(C, 4, 7),
    ("vv2", "female_bodies10"): _rows(C, 4),
    ("vv2", "female_actions00"): {**_rows(C, 4), **_rows(F, 1)},
    ("vv2", "female_actions01"): _rows(F, 5, 7),
    ("vv2", "female_actions02"): {**_rows(F, 4, 5), **_rows(FR, 3), **_rows(MD, 9)},
    # Women 23 and 29 are VV1 women 3 and 9's sprites.
    ("vv2", "female_bodies02"): {**_rows(C, 0), **_rows(FR, 3), **_rows(MD, 9)},
    ("vv2", "female_bodies12"): {**_rows(C, 0), **_rows(FR, 3), **_rows(MD, 9)},
    ("vv2", "male_bodies00"): _rows(F, 4),
    ("vv2", "male_bodies01"): {**_rows(C, 6), **_rows(F, 5)},
    ("vv2", "male_bodies11"): {**_rows(C, 6), **_rows(F, 5)},
    ("vv2", "male_actions00"): _rows(F, 5),
    ("vv2", "male_actions01"): {**_rows(C, 6), **_rows(F, 5)},
    ("vv2", "male_actions02"): {**_rows(C, 3), **_rows(F, 1, 4, 5, 9)},
    ("vv2", "male_bodies02"): _rows(F, 1, 5, 9),
    # VV3.  Men 28 and 29 are bald; women 18 and 19 wear tan skirts and 19 a white necklace; woman 12 a lavender
    # skirt.
    ("vv3", "male_heads"): {**_rows(H, 0, 2, 4, 5, 6, 7, 10, 12, 13, 14, 16, 17, 18, 19, 22, 24, 26, 27),
                            **_rows(F, 28)},
    ("vv3", "male_heads_old"): _rows(H, 1, 3, 6, 10, 12, 14, 15, 16, 17, 18, 19, 20, 22, 24, 26, 27),
    ("vv3", "female_heads"): {**_rows(H, 0, 2, 3, 4, 5, 7, 23, 25, 28, 29), **_rows(HF, 8, 17)},
    ("vv3", "female_heads_old"): _rows(H, 2, 3, 4, 5, 7, 8, 11, 15, 18, 21, 23, 24, 25, 26, 28, 29),
    ("vv3", "female_bodies01"): _rows(SK, 2, 8, 9),
    ("vv3", "female_bodies11"): _rows(SK, 2, 8, 9),
    ("vv3", "female_actions01"): _rows(SK, 2, 8, 9),
    ("vv3", "female_bodies12"): _rows(C, 6),
    ("vv3", "male_actions02"): _rows(C, 7),
}


def palette(lc, sel, n, seed):
    return S.subsample(lc[sel], n, seed)


def fix_row(game, stem, row, ops, new):
    """Fix one row of `new` (the sheet's mask, changed in place).  Returns (pixels out, pixels in)."""
    a = S.stock(game, stem)
    A = a[..., 3]
    L = S.lab(a)
    _, rf = S.family_cells(game, stem)
    cw, ch = S.cell_size(game, stem)
    ys = slice(row * ch, (row + 1) * ch)
    cols = new.shape[1] // cw
    m_row, lc_row, op_row = new[ys], L[ys], A[ys] == 255
    if "cap" in ops:
        cap = np.zeros_like(m_row)
        yy = np.arange(ch)[:, None]
        for c in range(cols):
            xs = slice(c * cw, (c + 1) * cw)
            vis = np.nonzero((A[ys, xs] > 0).any(1))[0]
            if len(vis):
                top = vis[0]
                # the band of short hair across the top of the head, and the darker row just under it
                cap[:, xs] = (yy < top + CAP_DEPTH) | ((yy == top + CAP_DEPTH) & (lc_row[:, xs, 0] < 0.80))
        out_n = int((m_row & cap).sum())
        m_row[cap] = False
        return out_n, 0
    rf_row = np.tile(rf, (1, cols)) if rf.shape[1] == cw else rf
    # below the waist of each frame (a long skirt covers the legs there, where most outfits show skin)
    low = np.zeros_like(m_row)
    if "skirt" in ops:
        for c in range(cols):
            xs = slice(c * cw, (c + 1) * cw)
            yy = np.nonzero((A[ys, xs] > 0).any(1))[0]
            if len(yy):
                low[yy[0] + (yy[-1] - yy[0]) * 35 // 100:, xs] = True
    # the row's own skin: marked where nearly every row has skin, kept to colours near their middle
    core = m_row & op_row & (rf_row >= 0.8) & (lc_row[..., 0] >= 0.22)
    if "heads" in stem:
        # a head's skin is sampled in the lower half of its face (cheeks, chin): a fringe can cover the forehead
        for c in range(cols):
            xs = slice(c * cw, (c + 1) * cw)
            yy = np.nonzero(m_row[:, xs].any(1))[0]
            if len(yy):
                core[:(yy[0] + yy[-1]) // 2, xs] = False
    if core.sum() < 20:
        core = m_row & op_row & (lc_row[..., 0] >= 0.22)
    if core.sum() < 20:
        return 0, 0
    med = np.median(lc_row[core], 0)
    near = core & (np.sqrt(((lc_row - med) ** 2).sum(-1)) < 0.12)
    if near.sum() >= 20:
        core = near
    skin = palette(lc_row, core, 900, 1)
    # the rest: unmarked where hardly any row has skin (hair or cloth), and, for hair or cloth, marked pixels
    # there too (the marks being fixed painted some of it)
    rest_sel = op_row & ~m_row & (rf_row < 0.15)
    if "hair" in ops or "cloth" in ops:
        rest_sel |= op_row & m_row & (rf_row < 0.05)
    rest_sel &= ~ndimage.binary_dilation(core, N8, iterations=1)
    if rest_sel.sum() < 10 or "bald" in ops:
        # (a bald scalp's untoned patches sit where most heads have hair: the rest is what lies off the head)
        rest_sel = op_row & ~m_row & ~ndimage.binary_dilation(m_row, N8, iterations=2)
    rest = palette(lc_row, rest_sel, 900, 2)
    out_n, in_n = 0, 0
    if "hair" in ops or "cloth" in ops:
        # out: a marked pixel nearer the rest than the skin; where most rows have skin (arms, hands, faces), only
        # when it is much nearer (its shading can be nearer a tan cloth than the skin's middle)
        sel = m_row & op_row
        ds = np.full(m_row.shape, np.inf)
        dr = np.full(m_row.shape, np.inf)
        ds[sel] = S.dist_to(skin, lc_row[sel])
        dr[sel] = S.dist_to(rest, lc_row[sel])
        take = sel & (dr < ds) & ((rf_row < 0.7) | (dr < ds * 0.5))
        if "free" in ops:
            # (a close-up face the owner wants whole: only hair where hardly any head has skin comes out)
            take &= rf_row < 0.15
        # below the waist of a long skirt, nearer the cloth is cloth
        take |= sel & low & (dr < ds)
        if "heads" in stem:
            # the lower half of a face (cheeks, chin) is skin unless much nearer the hair, or where hardly any head
            # has skin (hair hanging beside the face); VV3's close-up frame has its face where other frames have hair
            lowface = np.zeros_like(m_row)
            for c in range(cols):
                xs = slice(c * cw, (c + 1) * cw)
                yy = np.nonzero(m_row[:, xs].any(1))[0]
                if len(yy):
                    lowface[(yy[0] + yy[-1]) // 2:, xs] = True
            take &= ~lowface | (dr < ds * 0.5) | (rf_row < 0.15)
            # a face's pale yellow highlight (the bald scalps are full of it) is skin, however near a blond fringe
            chroma = np.hypot(lc_row[..., 1], lc_row[..., 2])
            # (a blond fringe's own highlights are more colorful)
            take &= ~(((lc_row[..., 0] >= 0.95) & (chroma >= 0.05))
                      | ((lc_row[..., 0] >= 0.90) & (chroma >= 0.04) & (chroma <= 0.10)))
        m_row[take] = False
        out_n += int(take.sum())
    if "fill" in ops:
        # in: the skin as it now is (all of the row's marked colours), its shading too
        keep = m_row & op_row & (lc_row[..., 0] >= 0.22)
        if keep.sum() >= 20:
            skin = palette(lc_row, keep, 1200, 3)
        sk = lc_row[keep] if keep.sum() >= 20 else skin
        medL = np.median(sk[:, 0])
        medC = np.median(np.hypot(sk[:, 1], sk[:, 2]))
        fh = np.degrees(np.arctan2(np.median(sk[:, 2]), np.median(sk[:, 1])))
        # a face's untoned holes are its features (brows, eyes, lips): they stay out
        holes = np.zeros_like(m_row)
        if "heads" in stem:
            for c in range(cols):
                xs = slice(c * cw, (c + 1) * cw)
                holes[:, xs] = ndimage.binary_fill_holes(m_row[:, xs]) & ~m_row[:, xs]
                yy = np.nonzero((A[ys, xs] > 0).any(1))[0]
                if "bald" in ops and len(yy):
                    # a bald scalp has no features: its top third's holes are untoned skin
                    holes[:yy[0] + (yy[-1] - yy[0]) // 3, xs] = False
        for _ in range(6):
            cand = np.zeros_like(m_row)
            for c in range(cols):             # a pixel a step, frame by frame (never across into the next)
                xs = slice(c * cw, (c + 1) * cw)
                cand[:, xs] = ndimage.binary_dilation(m_row[:, xs], N8)
            cand &= op_row & ~m_row & ~holes & ((rf_row >= 0.2) | ("bald" in ops))
            if not cand.any():
                break
            lcc = lc_row[cand]
            ds_c = S.dist_to(skin, lcc)
            dr_c = S.dist_to(rest, lcc)
            C = np.hypot(lcc[:, 1], lcc[:, 2])
            hue = np.abs((np.degrees(np.arctan2(lcc[:, 2], lcc[:, 1])) - fh + 180) % 360 - 180)
            ok = ((ds_c <= 0.05) & (ds_c < dr_c * 0.7)) | ((ds_c <= 0.10) & (ds_c < dr_c * 0.5))
            # a highlight: the skin's hue (within 25 degrees), lighter, and nearer the skin than the rest
            ok |= (hue < 25) & (C > medC * 0.5) & (lcc[:, 0] >= medL) & (ds_c < dr_c)
            # its shading or highlight: the skin's hue (within 15 degrees) and colourfulness, nearer the skin
            ok |= ((hue < 15) & (C > medC * 0.6) & (C < medC * 1.5) & (lcc[:, 0] > medL - 0.30)
                   & (lcc[:, 0] < medL + 0.15) & (ds_c < dr_c * 0.8))
            # never a color of another hue (green or blue face paint, red lips)
            ok &= hue < 50
            grow = np.zeros_like(m_row)
            grow[cand] = ok
            if not grow.any():
                break
            m_row |= grow
            in_n += int(grow.sum())
        if "heads" in stem:
            # the forehead's pale highlight between the hairline and the brows: the brows and eyes cut it off
            # from the rest of the face, so it is found by colour, not by touching the mark.  It may sit in a hole
            # of the mark: no feature is pale, colorful and yellow (eye whites are near grey, brows dark, lips red)
            cand = op_row & ~m_row & (rf_row >= 0.3)
            lcc = lc_row[cand]
            C = np.hypot(lcc[:, 1], lcc[:, 2])
            hue_abs = np.degrees(np.arctan2(lcc[:, 2], lcc[:, 1]))
            ok = (lcc[:, 0] >= 0.85) & (C >= 0.06) & (hue_abs >= 40) & (hue_abs <= 115)
            if ok.any():
                ok[ok] = S.dist_to(skin, lcc[ok]) < S.dist_to(rest, lcc[ok]) * 0.8
            grow = np.zeros_like(m_row)
            grow[cand] = ok
            m_row |= grow
            in_n += int(grow.sum())
        if "free" in ops:
            # the owner's close-ups ("color the left thigh and the neck", "hand uncolored", "fix midriff", a whole
            # close-up face): skin patches cut off from the mark by cloth, hair or a feature, or where few rows
            # have skin.  Within four pixels of the mark in the same frame, never into a face's features, any pixel
            # close to the row's skin and of its hue, and much nearer it than the rest, is put in.
            for _ in range(8):
                cand = np.zeros_like(m_row)
                for c in range(cols):
                    xs = slice(c * cw, (c + 1) * cw)
                    cand[:, xs] = ndimage.binary_dilation(m_row[:, xs], N8, iterations=4)
                cand &= op_row & ~m_row & ~holes
                if not cand.any():
                    break
                lcc = lc_row[cand]
                ds_c = S.dist_to(skin, lcc)
                dr_c = S.dist_to(rest, lcc)
                hue = np.abs((np.degrees(np.arctan2(lcc[:, 2], lcc[:, 1])) - fh + 180) % 360 - 180)
                ok = (ds_c <= 0.15) & (ds_c < dr_c * 0.8) & (hue < 35)
                grow = np.zeros_like(m_row)
                grow[cand] = ok
                if not grow.any():
                    break
                m_row |= grow
                in_n += int(grow.sum())
    if "midriff" in ops:
        # VV1 woman 9 (VV2 woman 29), the owner: "fix midriff".  The bare band between her red crop top and red skirt
        # is skin in deep shade: muted brown-pink, far darker than the lit skin, so it is told from the saturated
        # red cloth by its proportions (green at least 0.38 of red, blue 0.6 to 0.95 of green), next to the mark
        rgb = S.stock(game, stem)[ys][..., :3].astype(float)
        r_, g_, b_ = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        shade = (op_row & (r_ >= 110) & (g_ >= 0.38 * r_) & (g_ <= 0.80 * r_)
                 & (b_ >= 0.6 * g_) & (b_ <= 0.95 * g_))
        for _ in range(8):
            cand = np.zeros_like(m_row)
            for c in range(cols):
                xs = slice(c * cw, (c + 1) * cw)
                cand[:, xs] = ndimage.binary_dilation(m_row[:, xs], N8)
            grow = cand & ~m_row & shade
            if not grow.any():
                break
            m_row |= grow
            in_n += int(grow.sum())
    if "neck" in ops:
        # VV1 woman 5, the owner: "too much of the chest is colored only a tiny bit of neck is showing".  Down the
        # middle of the chest, from four pixels under the top of the frame to the hot-pink waistband, is dress.
        rgb = S.stock(game, stem)[ys][..., :3].astype(int)
        pink = (rgb[..., 0] > 190) & (rgb[..., 1] < 90) & (rgb[..., 2] > 90) & op_row
        for c in range(cols):
            xs = slice(c * cw, (c + 1) * cw)
            vis = np.nonzero((A[ys, xs] > 0).any(1))[0]
            py, px = np.nonzero(pink[:, xs])
            if not len(vis) or not len(py):
                continue
            cx = int(np.median(px))
            band = np.zeros((ch, cw), bool)
            band[vis[0] + NECK_ROWS:py.min(), max(0, cx - 3):cx + 4] = True
            cut = m_row[:, xs] & band
            out_n += int(cut.sum())
            m_row[:, xs] &= ~band
    for c in range(cols):
        xs = slice(c * cw, (c + 1) * cw)
        m = new[ys, xs]
        # specks the fix left apart from the body or face
        lab_, n = ndimage.label(m, N8)
        if n > 1:
            sizes = np.bincount(lab_.ravel())[1:]
            for i in range(n):
                if sizes[i] <= 3:
                    m[lab_ == i + 1] = False
                    out_n += int(sizes[i])
    return out_n, in_n


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--only", nargs="*", default=None, help="game:sheet:row to do (default: every listed row)")
    p.add_argument("--write", action="store_true", help="write the fixed marks and pin them")
    args = p.parse_args(argv)
    S.IMAGES, S.MARKS = args.images, args.marks
    todo = {}
    for (game, stem), rows in ROWS.items():
        for row, ops in rows.items():
            if args.only is None or f"{game}:{stem}:{row}" in args.only:
                todo.setdefault((game, stem), {})[row] = ops
    for (game, stem), rows in sorted(todo.items()):
        cur = S.current(game, stem)
        new = S.share_of(cur, S.stock(game, stem)[..., 3].astype(np.int32)) > 0
        for row, ops in sorted(rows.items()):
            o, i = fix_row(game, stem, row, ops, new)
            print(f"{game} {stem} row {row} {'+'.join(ops)}: {o} out, {i} in", flush=True)
        if args.write:
            for leaf, alpha in S.tone_marks(game, stem, new).items():
                Image.fromarray(S.white(alpha)).save(args.marks / game / stem / leaf)
    if args.only is None:
        # the held baby: the owner, "the baby sprites are identical across all 5 vv games + vf1 (not vf2)".  Its
        # cell is pixel-identical in VV1-VV5 (every visible pixel), so VV1-VV3 take VV5's mark, the most complete.
        src = np.array(Image.open(args.marks / "vv5" / "carrying" / "mask.png").convert("RGBA"))[..., 3] > 0
        by, bx = slice(0, BABY_ROWS), slice(BABY_X, BABY_X + 40)
        for game in ("vv1", "vv2", "vv3"):
            cur = S.current(game, "carrying")
            new = S.share_of(cur, S.stock(game, "carrying")[..., 3].astype(np.int32)) > 0
            new[by, bx] = src[by, bx]
            print(f"{game} carrying baby: {int(new[by, bx].sum())} marked", flush=True)
            if args.write:
                for leaf, alpha in S.tone_marks(game, "carrying", new).items():
                    Image.fromarray(S.white(alpha)).save(args.marks / game / "carrying" / leaf)
            todo.setdefault((game, "carrying"), {})
    if args.write:
        for game in sorted({g for g, _ in todo}):
            S.match_layers(game)
        S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
