"""Fix the shipped Virtual Villagers skin marks (VV1-VV3) from the owner's outfit and head descriptions.

    python scripts/skin_masks_from_descriptions.py --images <folder> [--games vv1 vv2 vv3] [--write]
                                                   [--previews <folder>] [--descriptions <md>] [--marks <folder>]

--images is the folder holding each game's own art ("Virtual Villagers - A New Home/Images/...", and so on for The
Lost Children and The Secret City); nothing of it is copied into the repository.  --marks is the shipped marks
(assets/skin_tones/owner_edits, the default); with --write the fixed marks replace them there, every tone's
skin_NN.png and mask.png, and manifest.json is pinned again.  --previews writes, per game and sheet, the fixed mask,
a before/after picture in Porcelain, Warm brown and Ebony, a difference map and the review list.  The method is in
docs/skin-tones/fixing-masks-from-descriptions.md.

Skin is worked out from anatomy and the owner's words, never from colour alone (the owner's directive, 2026-12-03):
each row of a sheet is one outfit (or head) and its description says what is cloth; the same frame of every other
outfit says where arms, hands, legs and feet are (the anatomy atlas); colour only decides between those.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import skin_tone_preview as core  # noqa: E402  (to_oklab)
import skin_tone_sheets  # noqa: E402  (write_manifest)
import vv_skin_tone_art as art  # noqa: E402  (recolour)
import vv_skin_tones  # noqa: E402  (TONE_TABLE)

TITLES = {"vv1": "A New Home", "vv2": "The Lost Children", "vv3": "The Secret City"}
N8 = np.ones((3, 3), bool)
PREVIEW_TONES = (1, 6, 10)          # Porcelain, Warm brown, Ebony

IMAGES: Path = Path()
MARKS: Path = ROOT / "assets" / "skin_tones" / "owner_edits"
DESC: dict = {}


# ---- the owner's descriptions -----------------------------------------------------------------------------

ENTRY = re.compile(r"^-\s*(man|woman)\s+(\d+):\s*(.*)$")
SECTION = re.compile(r"^##\s+(VV\d)\s+(outfits|heads)")


def read_descriptions(path):
    """{(game, 'outfits'|'heads', sex, number): text} from docs/skin-tones/outfit-and-head-descriptions.md."""
    out = {}
    game = kind = None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = SECTION.match(line)
        if s:
            game, kind = s.group(1).lower(), s.group(2)
            continue
        if line.startswith("## "):
            game = kind = None
            continue
        e = ENTRY.match(line.strip())
        if e and game:
            sex = "male" if e.group(1) == "man" else "female"
            out[(game, kind, sex, int(e.group(2)))] = e.group(3)
    return out


def outfit_flags(text):
    """What an outfit's description says, as the region rules below use it."""
    t = (text or "").lower()
    f = {"text": text or ""}
    f["covered"] = bool(re.search(r"only (the )?hands and feet", t))
    f["bare"] = bool(re.search(r"shirtless|bare midriff|bare skin showing|bikini|tube top|tiny bare midriff|"
                               r"bare midriff at the back|shoulderless|one-shoulder|one-sleeved|sleeveless", t)) \
        and "no midriff" not in t
    same = re.search(r"(?<!sprite )same as (?:man|woman) (\d+)", t)
    f["same_as"] = int(same.group(1)) if same else None
    f["tan_skirt"] = bool(re.search(r"\b(tan|beige|cream) skirt\b", t))
    f["skin_cloth"] = bool(re.search(r"part of the cloth", t))
    f["long"] = bool(re.search(r"\blong\b[^,;]*\b(dress|skirt)|\brobe\b|feet show", t))
    f["sleeves"] = bool(re.search(r"sleeved shirt|yellow sleeves|robe", t)) and not f["covered"]
    # a named band at the wrist or ankle may part the hand from the arm, the foot from the leg (the owner,
    # 2026-12-04: "if i didn't specify any bracelets or anklets assume theyre connected")
    f["wrist_band"] = bool(re.search(r"bracelet|bangle|wristband|\bcuffs?\b", t))
    f["ankle_band"] = bool(re.search(r"anklet|leg bands?", t))
    return f


def head_flags(text):
    t = (text or "").lower()
    return {"text": text or "", "bald": bool(re.search(r"bald|shaved|buzz cut", t))}


# ---- pictures --------------------------------------------------------------------------------------------

_STOCK = {}


def stock(game, sheet):
    """The game's own sheet as an RGBA array."""
    if (game, sheet) not in _STOCK:
        path = IMAGES / f"Virtual Villagers - {TITLES[game]}" / "Images" / f"{sheet}.png"
        _STOCK[(game, sheet)] = np.array(Image.open(path).convert("RGBA"))
    return _STOCK[(game, sheet)]


def tone_alpha(game, sheet, tone):
    """The alpha of a shipped mark: skin_NN.png of `tone`, else mask.png; None when the sheet has neither."""
    folder = MARKS / game / sheet
    path = folder / f"skin_{tone:02d}.png"
    if not path.is_file():
        path = folder / "mask.png"
    if not path.is_file():
        return None
    return np.array(Image.open(path).convert("RGBA"))[..., 3].copy()


def current(game, sheet):
    """The shipped skin before this fix, as the Ebony mark's alpha (the one every tone starts from)."""
    return tone_alpha(game, sheet, 10)


def cell_size(game, sheet):
    return (40, 65)


def lab(a):
    return core.to_oklab(a[..., :3].astype(np.float64))


def share_of(alpha_mark, sprite_a):
    """A mark's alpha against the sprite's own: the share of the pixel that is skin, 0..255 (as the patcher reads
    it, vv_skin_tone_art.painted_skin)."""
    s = np.zeros(alpha_mark.shape, np.int32)
    on = (alpha_mark > 0) & (sprite_a > 0)
    s[on] = np.minimum(255, (alpha_mark[on].astype(np.int32) * 255 + sprite_a[on] - 1) // sprite_a[on])
    return s


def dist_to(samples, cand):
    """Each candidate's OKLab distance to the nearest sample."""
    if len(samples) == 0 or len(cand) == 0:
        return np.full(len(cand), np.inf)
    out = np.empty(len(cand))
    for i in range(0, len(cand), 2048):
        d = ((cand[i:i + 2048, None, :] - samples[None, :, :]) ** 2).sum(-1)
        out[i:i + 2048] = np.sqrt(d.min(1))
    return out


def subsample(x, n=600, seed=0):
    if len(x) > n:
        return x[np.random.default_rng(seed).choice(len(x), n, replace=False)]
    return x


# ---- sheets and families ---------------------------------------------------------------------------------

def sheets(game):
    """(sheet, kind, sex, first number) of every head, body and action sheet.  Row r of a body or action sheet
    *_bodies<across><down> / *_actions0<down> is outfit 10 * down + r."""
    out = []
    downs = (0, 1) if game == "vv1" else (0, 1, 2)
    for sex in ("male", "female"):
        out.append((f"{sex}_heads", "heads", sex, 0))
        if game != "vv1":
            out.append((f"{sex}_heads_old", "heads", sex, 0))
        for across in (0, 1):
            for d in downs:
                out.append((f"{sex}_bodies{across}{d}", "outfits", sex, 10 * d))
        for d in downs:
            out.append((f"{sex}_actions0{d}", "outfits", sex, 10 * d))
    return out


def family(game, stem):
    """The sheets sharing this sheet's frames (same columns, same poses)."""
    m = re.match(r"(male|female)_(bodies(\d)|actions0|heads)", stem)
    sex = m.group(1)
    return [s for s, k, sx, f in sheets(game) if sx == sex and (
        (m.group(2).startswith("bodies") and s.startswith(f"{sex}_bodies{m.group(3)}")) or
        (m.group(2) == "actions0" and s.startswith(f"{sex}_actions")) or
        (m.group(2) == "heads" and "heads" in s))]


_CELLS = {}


def family_cells(game, stem):
    """({number: (mask rows, opaque rows)}, atlas): every row of the family, and per cell position the share of
    rows whose shipped mark has skin there (the anatomy atlas: arms, hands, legs and feet are skin in most
    outfits)."""
    fam = tuple(family(game, stem))
    if (game, fam) not in _CELLS:
        info = {s: f for s, k, sx, f in sheets(game)}
        cells, stack = {}, []
        for s in fam:
            a = stock(game, s)
            A = a[..., 3].astype(np.int32)
            m = share_of(current(game, s), A) > 0
            cw, ch = cell_size(game, s)
            for r in range(m.shape[0] // ch):
                rm, ra = m[r * ch:(r + 1) * ch], A[r * ch:(r + 1) * ch] > 0
                key = info[s] + r if "heads" not in s else (s, r)
                cells[key] = (rm, ra)
                stack.append(rm)
        _CELLS[(game, fam)] = (cells, np.mean(np.array(stack, float), 0))
    return _CELLS[(game, fam)]


_TORSO = {}


def torso_zone(game, stem, sex):
    """Men only: cell positions that are skin in most shirtless outfits and almost never in clothed ones -- the
    chest and back a shirt covers."""
    key = (game, tuple(family(game, stem)))
    if key not in _TORSO:
        cells, _ = family_cells(game, stem)
        bare, dressed = [], []
        for n, (rm, ra) in cells.items():
            if not isinstance(n, int):
                continue
            fl = outfit_flags(DESC.get((game, "outfits", sex, n)))
            if re.search(r"shirtless", fl["text"].lower()):
                bare.append(rm)
            elif not fl["bare"] and fl["text"]:
                dressed.append(rm)
        if len(bare) >= 2 and len(dressed) >= 2:
            _TORSO[key] = (np.mean(bare, 0) >= 0.4) & (np.mean(dressed, 0) < 0.3)
        else:
            _TORSO[key] = None
    return _TORSO[key]


def iou(a, b):
    return (a & b).sum() / max(1, (a | b).sum())


def closest_vote(cells, refs, me, xs):
    """Skin where two of the three reference outfits whose outline in this frame is closest have it."""
    ranked = sorted((iou(me, cells[n][1][:, xs]), n) for n in refs)
    near = [n for _, n in ranked[-3:]]
    return np.mean([cells[n][0][:, xs] for n in near], 0) >= 0.5


# ---- region rules ----------------------------------------------------------------------------------------

def same_sprite_limit(game, stem, src, ra, rf, cw):
    """Where the described same-sprite outfit `src` has skin, cell by cell (exactly where the silhouettes match,
    with a two-pixel margin where they differ a little)."""
    cells, _ = family_cells(game, stem)
    limit = np.ones(ra.shape, bool)
    matched = []
    if src not in cells:
        return limit, matched
    om, oa = cells[src]
    for c in range(ra.shape[1] // cw):
        xs = slice(c * cw, (c + 1) * cw)
        me, o = ra[:, xs] > 0, oa[:, xs]
        if not me.any():
            continue
        v = om[:, xs]
        if iou(me, o) >= 0.9:
            limit[:, xs] = v | (ndimage.binary_dilation(v, N8) & (rf[:, xs] >= 0.5))
            matched.append(c)
        else:
            limit[:, xs] = ndimage.binary_dilation(v, N8, iterations=2)
    return limit, matched


def skirt_limit(game, stem, sex, num, rm, ra, rl, rf, cw):
    """A long skirt or dress: below the top garment (the last row the top spans at least 40% of the figure), skin
    only where two of the three long-dress outfits (not skin-coloured) whose outline in that frame is closest show
    it: hands and feet."""
    cells, _ = family_cells(game, stem)
    refs = []
    for n in cells:
        if isinstance(n, int) and n != num:
            f = outfit_flags(DESC.get((game, "outfits", sex, n)))
            if f["long"] and not (f["tan_skirt"] or f["skin_cloth"]):
                refs.append(n)
    limit = np.ones(rm.shape, bool)
    arm = subsample(rl[rm & (rf >= 0.5)])
    if len(refs) < 3 or len(arm) < 10:
        return limit
    yy = np.arange(rm.shape[0])[:, None]
    for c in range(rm.shape[1] // cw):
        xs = slice(c * cw, (c + 1) * cw)
        me = ra[:, xs] > 0
        if not me.any():
            continue
        ys = np.nonzero(me.any(1))[0]
        y0, y1 = ys[0], ys[-1]
        upper = me & ~rm[:, xs] & (yy < y0 + 0.6 * (y1 - y0))
        far = np.zeros(me.shape, bool)
        if upper.any():
            far[upper] = dist_to(arm, rl[:, xs][upper]) > 0.05
        wide = far.sum(1) >= 0.4 * np.maximum(1, me.sum(1))
        if not wide.any():
            continue
        waist = np.nonzero(wide)[0][-1] + 1
        keep = ndimage.binary_dilation(closest_vote(cells, refs, me, xs), N8)
        limit[waist:, xs] = keep[waist:]
    return limit


def dress_limit(game, stem, sex, num, rm, ra, rl, rf, cw):
    """Skin-coloured pattern the owner calls "part of the cloth" (VV2 woman 5: skin only on the arms, lower legs
    and feet outside the dress): in each frame, the three plain dresses whose outline in that frame is closest say
    where skin shows.  In the upper 45% of the figure, skin where two of them show it, one pixel either way (the
    arms); below, only where all three show it, one pixel more only where nearly every outfit has skin (hands,
    lower legs and feet) -- the swirls lying against the legs are the dress."""
    cells, _ = family_cells(game, stem)
    refs = []
    for n in cells:
        if not isinstance(n, int) or n == num:
            continue
        f = outfit_flags(DESC.get((game, "outfits", sex, n)))
        if re.search(r"\bdress\b", f["text"].lower()) and not (f["bare"] or f["covered"] or f["tan_skirt"]
                                                                  or f["skin_cloth"] or f["same_as"] is not None):
            refs.append(n)
    limit = np.ones(rm.shape, bool)
    arm = subsample(rl[rm & (rf >= 0.5)])
    if len(refs) < 3 or len(arm) < 10:
        return limit
    for c in range(rm.shape[1] // cw):
        xs = slice(c * cw, (c + 1) * cw)
        me = ra[:, xs] > 0
        if not me.any():
            continue
        ranked = sorted((iou(me, cells[n][1][:, xs]), n) for n in refs)
        vote = np.mean([cells[n][0][:, xs] for _, n in ranked[-3:]], 0)
        upper = ndimage.binary_dilation(vote >= 0.5, N8)
        all3 = vote >= 0.99
        lower = all3 | (ndimage.binary_dilation(all3, N8) & (rf[:, xs] >= 0.7))
        ys = np.nonzero(me.any(1))[0]
        cut = int(ys[0] + 0.45 * (ys[-1] - ys[0]))
        # outside the dress: in each column, below the dress's lowest clearly-cloth pixel (inside the figure, far
        # from the arms' colour), or the whole column when the dress does not reach it -- the bare lower legs
        inner = ndimage.binary_erosion(me, N8)
        cloth = np.zeros(me.shape, bool)
        cloth[inner] = dist_to(arm, rl[:, xs][inner]) > 0.08
        cloth[:cut] = False
        outside = np.zeros(me.shape, bool)
        for x in range(me.shape[1]):
            hit = np.nonzero(cloth[:, x])[0]
            outside[(hit[-1] + 1) if len(hit) else cut:, x] = True
        outside &= rf[:, xs] >= 0.3
        limit[:cut, xs] = upper[:cut]
        limit[cut:, xs] = (lower | outside)[cut:]
    return limit


def fix_sheet(game, stem, kind, sex, first, t_add=0.022, steps=3):
    """(old share, new mask, per-row counts) of one sheet: the region rules, then growth into missed skin."""
    a = stock(game, stem)
    A = a[..., 3].astype(np.int32)
    share = share_of(current(game, stem), A)
    m = share > 0
    L = lab(a)
    cw, ch = cell_size(game, stem)
    _, rf = family_cells(game, stem)
    new = m.copy()
    heads = kind == "heads"
    rows = []
    for r in range(A.shape[0] // ch):
        ys = slice(r * ch, (r + 1) * ch)
        num = first + r
        text = DESC.get((game, kind, sex, num))
        fl = head_flags(text) if heads else outfit_flags(text)
        rm, ra, rl = m[ys], A[ys], L[ys]
        interior = ndimage.binary_erosion(rm, N8) & (ra == 255)
        conf = interior & (rf >= 0.5)
        if conf.sum() < 30:
            conf = interior
        samples = subsample(rl[conf])
        Lv = rl[..., 0]
        C = np.hypot(rl[..., 1], rl[..., 2])
        Hh = np.degrees(np.arctan2(rl[..., 2], rl[..., 1]))
        if len(samples) >= 10:
            sC = np.hypot(samples[:, 1], samples[:, 2])
            sH = np.degrees(np.arctan2(samples[:, 2], samples[:, 1]))
            lo_L = np.percentile(samples[:, 0], 3) - 0.03
            lo_C = np.percentile(sC, 3) * 0.7
            lo_H, hi_H = np.percentile(sH, 2) - 6, np.percentile(sH, 98) + 6
            material = (Lv >= lo_L) & (C >= lo_C) & (Hh >= lo_H) & (Hh <= hi_H)
            off_hue = rm & (C > 0.045) & ((Hh < lo_H - 12) | (Hh > hi_H + 12))
        else:
            material = np.zeros_like(rm)
            off_hue = np.zeros_like(rm)
        # 1. removals: colour plainly off this row's skin hue (cloth, accessories, markings) ...
        remove = off_hue.copy()
        # ... eye whites: near-white pixels touching a pupil or lash (never skin) ...
        if heads:
            near_dark = ndimage.binary_dilation((Lv < 0.40) & (ra > 0), N8)
            remove |= rm & (C < 0.035) & (Lv > 0.72) & near_dark
        if not heads and fl["text"]:
            # ... the described same sprite in other clothes gives this outfit's anatomy ...
            if fl["same_as"] is not None:
                limit, _ = same_sprite_limit(game, stem, fl["same_as"], ra, rf, cw)
                remove |= rm & ~limit
            # ... off the atlas core (skin in < 25% of outfits) a pixel stays only on strong skin-material evidence
            # from this outfit's own arms, hands, legs and feet ...
            core_samples = subsample(rl[interior & (rf >= 0.5)], seed=1)
            if len(core_samples) >= 30:
                off = rm & (rf < 0.25) & ~remove
                d_off = np.zeros(rm.shape)
                d_off[off] = dist_to(core_samples, rl[off])
                remove |= off & (d_off > (0.022 if fl["covered"] else 0.035))
            # ... a long skirt or dress covers the legs: a skin-coloured skirt is cut everywhere below the top;
            # any other long dress only off the atlas core (a leg in a slit or a foot under the hem is skin) ...
            if fl["tan_skirt"] or (fl["long"] and not fl["covered"]):
                limit = skirt_limit(game, stem, sex, num, rm, ra, rl, rf, cw)
                remove |= rm & ~limit & (True if fl["tan_skirt"] else (rf < 0.5))
            # ... skin-coloured pattern the owner calls cloth: skin only outside the dress outline ...
            if fl["skin_cloth"]:
                remove |= rm & ~dress_limit(game, stem, sex, num, rm, ra, rl, rf, cw)
            # ... a man's shirt, top, vest, poncho, robe or overalls covers the chest and back ...
            if sex == "male" and not fl["bare"] and re.search(r"shirt|top|vest|poncho|robe|overalls",
                                                              fl["text"].lower()):
                tz = torso_zone(game, stem, sex)
                if tz is not None:
                    remove |= rm & tz
            # ... and in a clothed outfit, skin-coloured patches wholly off the core touching no core skin and not
            # the figure's edge (a hand ends an arm, a shoulder joins it; a pattern patch on a dress joins nothing)
            if not fl["bare"]:
                keep = rm & ~remove
                core_skin = keep & (rf >= 0.25)
                lab_off, n = ndimage.label(keep & (rf < 0.25), N8)
                if n:
                    joined = np.unique(lab_off[ndimage.binary_dilation(core_skin, N8) & (lab_off > 0)])
                    rim = np.unique(lab_off[ndimage.binary_dilation(ra == 0, N8) & (lab_off > 0)])
                    remove |= (lab_off > 0) & ~np.isin(lab_off, joined) & ~np.isin(lab_off, rim)
        rr = rm & ~remove
        # 2. additions: grow from the skin into skin-material pixels with skin on >= 3 sides, gated by anatomy
        if fl.get("covered") or (heads and not fl.get("bald")):
            gate = np.zeros_like(rm)
        elif heads:
            gate = rf >= 0.03
        else:
            gate = rf >= (0.12 if fl["bare"] else 0.5)
            if fl["skin_cloth"] or fl["tan_skirt"] or fl["long"]:
                gate = gate & ~remove
        cand_ok = (ra > 0) & gate & material
        dist_c = np.full(rm.shape, np.inf)
        idx = cand_ok & ~rr
        dist_c[idx] = dist_to(samples, rl[idx])
        cur = rr.copy()
        for _ in range(6 if fl.get("bald") else steps):
            nbc = ndimage.convolve(cur.astype(int), np.ones((3, 3), int), mode="constant") - cur
            take = ~cur & cand_ok & (nbc >= 3) & (dist_c <= t_add)
            if not take.any():
                break
            cur |= take
        new[ys] = cur
        rows.append({"row": r, "number": num, "described": bool(fl["text"])})
    return share, new, rows


# ---- checks across frames --------------------------------------------------------------------------------

def outfit_groups(game):
    """Per sex and sheet set, the sheets sharing outfit numbers: bodies0<d>, bodies1<d>, actions0<d>."""
    downs = (0, 1) if game == "vv1" else (0, 1, 2)
    return [[f"{sex}_bodies0{d}", f"{sex}_bodies1{d}", f"{sex}_actions0{d}"] for sex in ("male", "female")
            for d in downs]


def cloth_consistency(game, new):
    """Garment pixels in the skin mask in one frame while the same garment is cloth in the others: per outfit, the
    colours of its unmasked pixels across all its frames and sheets (its cloth) and of its masked pixels where the
    atlas says skin (its skin); a masked pixel whose colour is within 0.012 of the cloth and 2.5 times nearer the
    cloth than the skin is cloth.  One pass over the fixer's masks.  Returns {sheet: flagged}."""
    flagged = {}
    for stems in outfit_groups(game):
        data = {}
        for s in stems:
            a = stock(game, s)
            data[s] = (a, lab(a), new[s], family_cells(game, s)[1])
            flagged[s] = np.zeros(new[s].shape, bool)
        for r in range(10):
            cloth, skin = [], []
            for s in stems:
                a, L, m, rf = data[s]
                ys = slice(r * 65, (r + 1) * 65)
                A = a[ys][..., 3] == 255
                cloth.append(L[ys][ndimage.binary_erosion(A, N8) & ~ndimage.binary_dilation(m[ys], N8)])
                skin.append(L[ys][m[ys] & A & (rf >= 0.5)])
            cloth = subsample(np.concatenate(cloth), 2500, 3)
            skin = subsample(np.concatenate(skin), 2500, 4)
            if len(cloth) < 20 or len(skin) < 20:
                continue
            for s in stems:
                a, L, m, rf = data[s]
                ys = slice(r * 65, (r + 1) * 65)
                mm = m[ys] & (a[ys][..., 3] == 255)
                if not mm.any():
                    continue
                c = L[ys][mm]
                dc, ds = dist_to(cloth, c), dist_to(skin, c)
                f = np.zeros(mm.shape, bool)
                f[mm] = (dc < 0.012) & (dc * 2.5 < ds)
                flagged[s][ys] |= f
    return flagged


def hands_and_feet(game, stem, sex, first, share, new):
    """Bare hands and feet stay skin in every frame (the owner, 2026-12-03).  In each frame, pixels the old marks
    called skin where nearly every outfit shows skin in that frame (atlas >= 0.7: hands, feet, forearms) or in
    the bottom eight rows of the figure (the feet), and that a rule took out, come back when their colour is the
    outfit's skin (within 0.035 of its own hands and feet).  A skin-coloured skirt or skin-coloured cloth is left
    as its rule made it (that rule keeps the closest dresses' hands and feet), so the hem stays cloth; a described
    same sprite
    ("same as woman 4") limits them to where that outfit has skin, one pixel either way.  Returns the restored."""
    a = stock(game, stem)
    A = a[..., 3].astype(np.int32)
    L = lab(a)
    _, rf = family_cells(game, stem)
    back = np.zeros(new.shape, bool)
    for r in range(A.shape[0] // 65):
        ys = slice(r * 65, (r + 1) * 65)
        fl = outfit_flags(DESC.get((game, "outfits", sex, first + r)))
        om, nm, ra, rl = share[ys] > 0, new[ys], A[ys] > 0, L[ys]
        lost = om & ~nm
        if not lost.any():
            continue
        feet = np.zeros_like(om)
        for c in range(om.shape[1] // 40):
            xs = slice(c * 40, (c + 1) * 40)
            yy = np.nonzero(ra[:, xs].any(1))[0]
            if len(yy):
                feet[yy[-1] - 7:yy[-1] + 1, xs] = ra[yy[-1] - 7:yy[-1] + 1, xs]
        if fl["tan_skirt"] or fl["skin_cloth"]:
            continue        # their hands and feet come from the closest dresses' (skirt_limit, dress_limit)
        else:
            zone = feet | (rf >= 0.7)
        if fl["same_as"] is not None:
            # the described same sprite says where this outfit's hands and feet are, frame by frame
            src = family_cells(game, stem)[0].get(fl["same_as"])
            if src is not None:
                zone &= ndimage.binary_dilation(src[0], N8)
        samples = subsample(rl[nm & (rf >= 0.5) & (A[ys] == 255)], 800, 5)
        cand = lost & zone
        if len(samples) < 10 or not cand.any():
            continue
        d = np.full(om.shape, np.inf)
        d[cand] = dist_to(samples, rl[cand])
        back[ys] = cand & (d <= 0.035)
    return back


def strands(Lv, op):
    """Hair, straw and grass are drawn in strands, light and dark side by side; skin, its highlights and shading
    too, shades smoothly: the spread of lightness over 3 by 3 opaque pixels is above 0.06."""
    w = op.astype(float)
    n3 = np.maximum(ndimage.uniform_filter(w, 3), 1e-6)
    mu = ndimage.uniform_filter(Lv * w, 3) / n3
    return np.sqrt(np.maximum(ndimage.uniform_filter(Lv * Lv * w, 3) / n3 - mu * mu, 0)) > 0.06


def bare_skin(game, stem, sex, first, new, keep_out):
    """Every bare skin pixel of a body is toned (the audit of 2026-12-04 found a bare back, a lower leg and foot,
    and a hand and forearm left untoned).  In each frame the mask grows, a pixel a step and up to 15 steps, into
    the opaque pixels beside it whose colour is this frame's own skin (within 0.04 of its masked pixels where at
    least half of all outfits have skin, and with colour: never white or grey) and where at least one outfit in
    five has skin.  For a shirtless or bare outfit that is its own masked pixels anywhere in the frame, and its
    shadow too (its hue within 15 degrees, its colourfulness, up to 0.30 darker but never lighter, so lighter
    markings keep their colour).  Beside a skin-coloured skirt or cloth it grows only where half of
    all outfits have skin, within 0.025, and never into strands (straw, grass).  The pixels the cross-frame
    cloth check took out (`keep_out`) stay out, but for a shirtless or bare outfit, whose skin-coloured parts
    are skin.
    Returns {row: pixels added}; `new` is changed in place."""
    a = stock(game, stem)
    A = a[..., 3]
    L = lab(a)
    _, rf = family_cells(game, stem)
    added = {}
    for r in range(new.shape[0] // 65):
        fl = outfit_flags(DESC.get((game, "outfits", sex, first + r)))
        pale = fl["tan_skirt"] or fl["skin_cloth"]
        ys = slice(r * 65, (r + 1) * 65)
        for c in range(new.shape[1] // 40):
            xs = slice(c * 40, (c + 1) * 40)
            m, lc, op = new[ys, xs], L[ys, xs], A[ys, xs] == 255
            core = ndimage.binary_erosion(m, N8) & op
            if core.sum() < 10:             # thin limbs only: all of the mask
                core = m & op
            if not fl["bare"]:
                core &= rf[:, xs] >= 0.5
            if core.sum() < 10:
                continue
            fs = subsample(lc[core], 800, 13)
            fh = np.degrees(np.arctan2(np.median(lc[core][:, 2]), np.median(lc[core][:, 1])))
            medC = np.median(np.hypot(lc[core][:, 1], lc[core][:, 2]))
            medL = np.median(lc[core][:, 0])
            allow = op.copy()
            if pale:                    # beside skin-coloured cloth: only usual bare skin, and never strands
                allow &= (rf[:, xs] >= 0.5) & ~keep_out[ys, xs] & ~strands(lc[..., 0], op)
            elif not fl["bare"]:        # a shirtless back or chest is skin wherever it is
                allow &= (rf[:, xs] >= 0.2) & ~keep_out[ys, xs]
            n = 0
            for _ in range(15):
                cand = ndimage.binary_dilation(m, N8) & allow & ~m
                if not cand.any():
                    break
                # never into white or grey cloth: skin has colour
                cc = np.hypot(lc[cand][:, 1], lc[cand][:, 2])
                ok = ((dist_to(fs, lc[cand]) <= (0.025 if pale else 0.04)) & (cc > max(0.03, medC * 0.5))
                      & (cc < medC * 1.4))        # nor into brighter-coloured markings and medallions
                # yellow markings and medallions are yellower and more colourful than the skin beside them
                hue_c = np.degrees(np.arctan2(lc[cand][:, 2], lc[cand][:, 1]))
                ok &= ~((((hue_c - fh + 180) % 360 - 180) > 10) & (cc > medC * 1.1))
                if fl["bare"] and not pale:
                    # a bare back or chest in shadow: the skin's own hue and colourfulness, darker
                    # (darker only: lighter yellow or tan markings keep their colour)
                    hue = np.degrees(np.arctan2(lc[cand][:, 2], lc[cand][:, 1]))
                    ok |= ((np.abs((hue - fh + 180) % 360 - 180) < 15) & (cc > medC * 0.6) & (cc < medC * 1.6)
                           & (lc[cand][:, 0] > medL - 0.30) & (lc[cand][:, 0] < medL + 0.02))
                grow = np.zeros_like(m)
                grow[cand] = ok
                if not grow.any():
                    break
                m |= grow
                n += int(grow.sum())
            if n:
                added[r] = added.get(r, 0) + n
    return added


def stray_sweep(game, stem, new):
    """Stray toned specks on cloth (the owner, 2026-12-04): in each frame, every 8-connected patch of the mask is
    looked at with the anatomy atlas.  A patch is cloth when it is
      - 2 pixels or fewer and nowhere a usual hand, foot or forearm (atlas below 0.7),
      - 8 pixels or fewer and nowhere usual bare skin (atlas below 0.5), or
      - 20 pixels or fewer and wholly off the core (atlas below 0.25),
    unless it touches the figure's outline (a hand or the neck showing past the cloth) or lies in the bottom eight
    rows of the figure (a foot); a speck on cloth sits inside the figure.  Returns {row: pixels taken out}, and clears
    them in `new`."""
    A = stock(game, stem)[..., 3] > 0
    _, rf = family_cells(game, stem)
    out = {}
    for r in range(new.shape[0] // 65):
        for c in range(new.shape[1] // 40):
            ys, xs = slice(r * 65, (r + 1) * 65), slice(c * 40, (c + 1) * 40)
            m, ra, rc = new[ys, xs], A[ys, xs], rf[:, xs]
            if not m.any():
                continue
            yy = np.nonzero(ra.any(1))[0]
            feet = np.zeros_like(m)
            feet[max(yy[-1] - 7, 0):yy[-1] + 1] = True
            edge = ra & ~ndimage.binary_erosion(ra, N8, border_value=0)
            lab_, n = ndimage.label(m, N8)
            for i in range(1, n + 1):
                comp = lab_ == i
                size, top = int(comp.sum()), float(rc[comp].max())
                if (comp & (feet | edge)).any():
                    continue
                if (size <= 2 and top < 0.7) or (size <= 8 and top < 0.5) or (size <= 20 and top < 0.25):
                    m[comp] = False
                    out[r] = out.get(r, 0) + size
    return out


def wrists_and_ankles(game, stem, sex, first, new):
    """Hands join arms and feet join legs (the owner, 2026-12-04: "please account for hands connected to arms and
    wrists. and legs and feet. if i didn't specify any bracelets or anklets assume theyre connected").  In each
    frame, a hand- or foot-sized patch of skin (60 pixels or fewer) no more than four pixels from another patch is
    joined to it through the pixels between them that are where limbs usually are (atlas 0.35 and up) and are the
    outfit's skin, not its cloth (within 0.035 of its skin colours and a quarter nearer them than its cloth's).  A named bracelet or cuff keeps the wrists (the upper 70% of the figure) as they are, a named anklet or
    leg band the ankles (the lower 30%).  On a skin-coloured skirt or cloth only usual bare-skin positions (atlas
    0.5 and up) are joined.  At most 12 pixels join one pair.
    Returns ({row: pixels added}, {row: gaps closed}, {row: gaps left}); `new` is changed in place."""
    a = stock(game, stem)
    A = a[..., 3]
    L = lab(a)
    _, rf = family_cells(game, stem)
    added, closed, left = {}, {}, {}
    near = ndimage.generate_binary_structure(2, 2)
    for r in range(new.shape[0] // 65):
        ys = slice(r * 65, (r + 1) * 65)
        fl = outfit_flags(DESC.get((game, "outfits", sex, first + r)))
        m_row, op = new[ys], A[ys] > 0
        skin = subsample(L[ys][m_row & (rf >= 0.5) & (A[ys] == 255)], 800, 6)
        cloth = subsample(L[ys][ndimage.binary_erosion(op, N8) & ~ndimage.binary_dilation(m_row, N8)], 800, 7)
        if len(skin) < 10:
            continue
        for c in range(new.shape[1] // 40):
            xs = slice(c * 40, (c + 1) * 40)
            m, ra, rc, lc = m_row[:, xs], op[:, xs], rf[:, xs], L[ys][:, xs]
            yy = np.nonzero(ra.any(1))[0]
            if not m.any() or not len(yy):
                continue
            lower = np.zeros_like(m)
            lower[int(yy[0] + 0.7 * (yy[-1] - yy[0])):] = True
            allowed = ra & (rc >= 0.35)
            if fl["wrist_band"]:
                allowed &= lower
            if fl["ankle_band"]:
                allowed &= ~lower
            if fl["tan_skirt"] or fl["skin_cloth"]:
                allowed &= rc >= 0.5
            lab_, n = ndimage.label(m, N8)
            if n < 2:
                continue
            grown = [ndimage.binary_dilation(lab_ == i, near, iterations=2) for i in range(1, n + 1)]
            sizes = np.bincount(lab_.ravel())[1:]
            for i in range(n):
                for j in range(i + 1, n):
                    if min(sizes[i], sizes[j]) > 60:
                        continue        # a hand or a foot is the smaller of the two
                    bridge = grown[i] & grown[j] & ~m & ra
                    if not bridge.any():
                        continue
                    ok = bridge & allowed
                    if ok.any():
                        cand = lc[ok]
                        ds = dist_to(skin, cand)
                        dc = dist_to(cloth, cand) if len(cloth) >= 10 else np.full(len(ds), np.inf)
                        take = np.zeros_like(ok)
                        take[ok] = (ds <= 0.035) & (ds * 1.25 <= dc)
                        if 0 < take.sum() <= 12:
                            trial = m | take
                            tl, _ = ndimage.label(trial, N8)
                            pi = tl[lab_ == i + 1][0]
                            if (tl[lab_ == j + 1] == pi).any():
                                m |= take
                                added[r] = added.get(r, 0) + int(take.sum())
                                closed[r] = closed.get(r, 0) + 1
                                continue
                    left[r] = left.get(r, 0) + 1
    return added, closed, left


def face_features(game, stem, new):
    """Eyebrows, lips, eyes and eye whites are never skin (the owner, 2026-12-04: "Keep eyebrows lips and eye
    color normal. And eye whites.").  In each head, against the colours of its own face (the mask's inner pixels
    where most heads have skin):
      - eye whites: near-white (lightness above 0.72, chroma below 0.03) beside a pupil or lash (a dark patch,
        lightness below 0.40, of 20 pixels or fewer -- not the hair -- within two pixels, or a dark pixel up to two
        pixels to the side,
        below the top third of the face);
      - lips and coloured eyes: redder than the face's reddest (97th percentile of a*, + 0.03) or bluer/greener
        than its least yellow (3rd percentile of b*, - 0.04);
      - eyebrows, pupils, lashes: darker than the face's darkest (5th percentile, - 0.05) and more than 0.07
        from every face colour (shading at the face's edge is the face's own colour, only darker);
      - the iris: a pixel touching an eye white, darker than the face's middle by 0.10 and more than 0.05 from it;
      - grey or white hair: nearly grey (chroma below 0.035) and more than 0.08 from every face colour;
      - any hair: more than 0.04 from every face colour and less than half as far from the head's own hair
        (its unmasked pixels more than two pixels from the mask);
    a lip or brow pixel on the face's outline against the background is left (that is the face's own shading);
    then hair specks: patches of 6 pixels or fewer that do not touch the face.
    Before that, hair is cut from the mask (hair is never skin): the mask not joined to the cheeks' own skin, or
    of the head's own hair hue and drawn in strands, or where hardly any head has skin; then the face's holes and
    gaps that are its colour, a lighter highlight or smooth shading of its hue are filled, so that no skin of the
    face is left untoned (docs/skin-tones/fixing-masks-from-descriptions.md, step 6, gives every threshold).
    Returns ({row: pixels taken out}, {row: pixels filled}); `new` is changed in
    place."""
    a = stock(game, stem)
    A = a[..., 3]
    L = lab(a)
    _, rf = family_cells(game, stem)
    out, filled = {}, {}
    for r in range(new.shape[0] // 65):
        for c in range(new.shape[1] // 40):
            ys, xs = slice(r * 65, (r + 1) * 65), slice(c * 40, (c + 1) * 40)
            m, lc, op = new[ys, xs], L[ys, xs], A[ys, xs] == 255
            inner = ndimage.binary_erosion(m, N8) & op
            if (inner & (rf[:, xs] >= 0.5)).sum() >= 15:
                inner &= rf[:, xs] >= 0.5        # the face where most heads have skin, not painted hair
            if inner.sum() < 15:            # a small or broken face: all of its mask
                inner = m & op
            if inner.sum() < 15:
                continue
            Lv, aa, bb = lc[..., 0], lc[..., 1], lc[..., 2]
            face = lc[inner & (Lv >= 0.22)] if (inner & (Lv >= 0.22)).sum() >= 15 else lc[inner]
            C = np.hypot(aa, bb)
            # a pupil or lash is a small dark patch; the hair's big dark mass is not (so a pale forehead under
            # dark hair is not an eye white)
            dark_px = (Lv < 0.40) & (A[ys, xs] > 0)
            dl, dn = ndimage.label(dark_px, N8)
            small = np.isin(dl, 1 + np.nonzero(np.bincount(dl.ravel())[1:] <= 20)[0]) if dn else dark_px
            pupils = ndimage.binary_dilation(small, N8, iterations=2)
            # ... or a dark pixel beside it, left or right, below the top third of the face (a pupil joined to the
            # eye's outline)
            fy = np.nonzero(m.any(1))[0]
            # (not the face's own dark outline against the background: a light highlight beside it is skin)
            edge_dark = ndimage.binary_dilation(A[ys, xs] == 0, N8, iterations=2)
            side = ndimage.binary_dilation(dark_px & ~edge_dark, np.ones((3, 5), bool))
            side[:fy[0] + (fy[-1] - fy[0]) // 3 if len(fy) else 0] = False
            pupils |= side
            eye_whites = (Lv > 0.72) & (C < 0.03) & (A[ys, xs] > 0) & pupils
            # an eye white lies level with the pupils (a row above or below at most): on a very pale face the
            # near-white skin of the eyelids and the eye corners is skin
            low_small = small.copy()
            if len(fy):
                low_small[:fy[0] + (fy[-1] - fy[0]) // 3] = False
            py = np.nonzero(low_small.any(1))[0]
            if len(py):
                band = np.zeros_like(m)
                band[max(py.min() - 1, 0):py.max() + 2] = True
                eye_whites &= band
            # hair is never skin, light, blond, grey or red (the owner through the audit of 2026-12-04): the face's
            # own skin is sampled where it must be -- the cheeks under the eyes, or the neck in a back view -- and
            # only the mask that is that skin (or its highlight or shading, joined to it) is kept
            sex = "male" if stem.startswith("male") else "female"
            bald = head_flags(DESC.get((game, "heads", sex, r)))["bald"]
            # (the eyes are the whites where faces are; a white glint in the hair is not one)
            wy, wx = np.nonzero(eye_whites & (rf[:, xs] >= 0.5))
            win = np.zeros_like(m)
            if len(wy):
                ey = int(np.median(wy))
                win[ey + 2:ey + 9, max(int(np.percentile(wx, 10)) - 3, 0):int(np.percentile(wx, 90)) + 4] = True
            ref = win & op & m
            hp = op & ((~ndimage.binary_dilation(m, N8, iterations=2)) | (rf[:, xs] < 0.2)) & ~eye_whites
            if ref.sum() < 6:
                # no eyes in sight (a back view) or none found: the neck (the mask's bottom rows) or where nearly
                # every head has skin in this frame, whichever is further from the head's own hair (its pixels away
                # from the mask, and where heads seldom have skin)
                tries = []
                if len(fy):
                    low = np.zeros_like(m)
                    low[max(fy[-1] - 5, 0):fy[-1] + 1] = True
                    tries.append(low & op & m)
                tries.append(op & m & (rf[:, xs] >= 0.8))
                tries = [t for t in tries if t.sum() >= 6]
                if len(tries) > 1 and hp.sum() >= 10:
                    hs = subsample(lc[hp], 400, 12)
                    tries.sort(key=lambda t: -np.median(dist_to(hs, lc[t])))
                ref = tries[0] if tries else ref
            if ref.sum() >= 6:
                rl_ = lc[ref]
                core = np.abs(rl_[:, 0] - np.median(rl_[:, 0])) < 0.12
                cheek = rl_[core] if core.sum() >= 6 else rl_
            else:
                cheek = face
            fh = np.degrees(np.arctan2(np.median(cheek[:, 2]), np.median(cheek[:, 1])))
            hue_off = np.abs((np.degrees(np.arctan2(bb, aa)) - fh + 180) % 360 - 180)
            medC = np.median(np.hypot(cheek[:, 1], cheek[:, 2]))
            yellower = np.zeros_like(m)
            rough = strands(Lv, op)
            if not bald and ref.sum() >= 6:
                dd = np.full(m.shape, np.inf)
                dd[m] = dist_to(subsample(cheek, 800, 11), lc[m])
                tone = (hue_off < 15) & (C > medC * 0.6) & (C < medC * 1.6)      # its highlight or shading
                # hair close in colour to the skin is told by its hue: blond and straw hair is yellower than the skin
                # (hue 85-105 against the skin's 65-85), red-brown hair redder (48 against 65).  The head's own hair
                # (its pixels away from the mask, and where heads seldom have skin) says which way; a pixel past half
                # the way from the cheek's hue to the hair's is hair.  Grey and white hair has no hue and is left
                # to the grey rule below
                signed = (np.degrees(np.arctan2(bb, aa)) - fh + 180) % 360 - 180
                if hp.sum() >= 10 and np.median(C[hp]) > 0.05:
                    gap = np.median(signed[hp])
                    if gap > 12:
                        # (only where it is drawn in strands: a face's own light highlight is often as yellow as
                        # blond hair, but smooth)
                        yellower = (signed > max(gap / 2, 10)) & (C > 0.03) & rough
                    elif gap < -12:
                        # (and about as dark as that hair: the face's own orange shading at its edge, beside the
                        # hair, is redder than the cheeks too but much lighter than the hair)
                        yellower = ((signed < min(gap / 2, -10)) & (C > 0.05) & (dd > 0.06) & rough
                                    & (Lv < np.median(cheek[:, 0]) - 0.12) & (Lv < np.median(Lv[hp]) + 0.12))
                # a smooth highlight, or smooth shading near the skin's hue
                light = ~rough & (C > medC * 0.5) & ((Lv > np.median(cheek[:, 0])) | (hue_off < 25))
                skin_like = m & ((dd <= 0.05) | tone | light) & ~yellower
                lab_s, ns = ndimage.label(skin_like, N8)
                keep_ids = np.unique(lab_s[ndimage.binary_dilation(ref, N8) & skin_like])
                # only where the face seldom is (under half of all heads have skin there in this frame): the
                # face's own highlights and shading inside the face stay skin
                apart = m & ~np.isin(lab_s, keep_ids[keep_ids > 0])
                cl = np.median(cheek[:, 0])
                unlike = (dd > 0.08) & (rough | (Lv < cl - 0.25) | ((C < medC * 0.5) & (Lv < cl - 0.05)))
                hair_cut = apart & ((rf[:, xs] < 0.5) | unlike | yellower)
                # and hair the colour of the skin, joined to it: where hardly any head has skin in this frame
                # (under 15 in 100), more than two pixels from where most have, and drawn in strands or more than
                # six pixels from the cheek (a chin or jaw that juts out is still skin)
                far = ndimage.distance_transform_edt(~ref) > 6
                hair_cut |= (m & (rf[:, xs] < 0.15) & (rough | far)
                             & ~ndimage.binary_dilation(rf[:, xs] >= 0.4, N8, iterations=2))
                # never where nearly every head has skin (80 in 100): the chin, jaw, neck and middle of the face
                hair_cut &= rf[:, xs] < 0.8
                # nor the face's own light rim beside the hair (the owner's Ebony check, 2026-12-04: a light band at
                # the outer eye corners, the jaw and the chin): no darker than the cheeks' middle by more than 0.20,
                # the skin's own hue and colourfulness, strands or not (beside the hair every pixel is rough)
                hair_cut &= ~(~yellower & (hue_off < 20) & (C > medC * 0.6) & (C < medC * 1.6)
                              & (Lv > cl - 0.20))
                # and its orange shading beside red-brown hair: redder than the cheeks (up to 45 degrees) but
                # lighter than that hair by more than 0.12, where a face often is (35 heads in 100: not orange hair
                # on top of the head)
                if hp.sum() >= 10:
                    hair_cut &= ~(~yellower & (hue_off < 45) & (C > medC * 0.6) & (C < medC * 1.6)
                                  & (Lv > np.median(Lv[hp]) + 0.12) & (Lv > cl - 0.45) & (rf[:, xs] >= 0.35)
                                  & ndimage.binary_dilation(m & (dd <= 0.05), N8))
                m[hair_cut] = False
                if hair_cut.any():
                    out[r] = out.get(r, 0) + int(hair_cut.sum())
            inner = ndimage.binary_erosion(m, N8) & op & (rf[:, xs] >= 0.5)
            if inner.sum() >= 15:
                face = lc[inner & (Lv >= 0.22)] if (inner & (Lv >= 0.22)).sum() >= 15 else lc[inner]
            # the face's colours are skin: hair the old marks painted over the forehead or the side of the face
            # (grey or white hair most of all) is not one of them, else the fill below grows into it -- so a colour
            # nearer the head's own hair than the cheeks' skin is left out
            pale_face = np.median(cheek[:, 0]) > 0.85     # a very pale face (its cheeks lighter than 0.85)
            if ref.sum() >= 6 and hp.sum() >= 10:
                near_skin = (dist_to(subsample(cheek, 800, 14), face)
                             <= dist_to(subsample(lc[hp], 800, 15), face))
                if near_skin.sum() >= 15:
                    face = face[near_skin]
            # every skin pixel of the face goes in, highlights and light patches too (the owner, 2026-12-04: "reads
            # like he has vitiligo with the coloring. Not all the skin is colored"): the holes and gaps inside the
            # face that are its colour (within 0.06) or a lighter highlight of its hue; the features come out below
            fs = subsample(face, 800, 10)
            medL = np.median(face[:, 0])
            region = ndimage.binary_fill_holes(ndimage.binary_closing(m, N8, iterations=2)) & op
            # around the eyes of a very pale face (its cheeks lighter than 0.85), the near-white eyelids and eye
            # corners are skin: the rows from two above the eye whites to two below, five pixels either side
            around = np.zeros_like(m)
            ewy, ewx = np.nonzero(eye_whites)
            if len(ewy) and pale_face:
                around[max(ewy.min() - 2, 0):ewy.max() + 3, max(ewx.min() - 5, 0):ewx.max() + 6] = True
            # the holes first, on their own; then out into gaps open to the hair, a pixel a step, for four steps
            # (always at least the first: a face with no holes, or none of its colour, still grows to its edge)
            for step in range(5):
                cand = (region if step == 0 else ndimage.binary_dilation(m, N8)) & op & ~m & ~eye_whites
                if not bald:
                    cand &= rf[:, xs] >= 0.3      # never out into where hair usually is
                if not cand.any():
                    if step == 0:
                        continue
                    break
                ok = (dist_to(fs, lc[cand]) <= 0.05) | ((Lv[cand] > medL) & (hue_off[cand] < 20)
                                                         & (C[cand] > medC * 0.5) & (C[cand] < medC * 1.6))
                # and its smooth shading: the skin's hue, darker, not drawn in strands (the features come out below)
                ok |= (~rough[cand] & (hue_off[cand] < 25) & (Lv[cand] > max(medL - 0.30, 0.45))
                       & (C[cand] > medC * 0.5) & (C[cand] < medC * 1.8))
                # (with some of the skin's colour: grey or white hair over the brows is not an eyelid)
                ok |= around[cand] & (Lv[cand] > 0.35) & (C[cand] >= medC * 0.3) & (C[cand] < medC * 1.6)
                grow = np.zeros_like(m)
                grow[cand] = ok & ~yellower[cand]       # never back into the hair cut above
                if not grow.any():
                    if step == 0:
                        continue
                    break
                m |= grow
                filled[r] = filled.get(r, 0) + int(grow.sum())
            whites = m & eye_whites
            coloured = m & ((aa > np.percentile(face[:, 1], 97) + 0.03) |
                            (bb < np.percentile(face[:, 2], 3) - 0.04))
            d = np.full(m.shape, np.inf)
            d[m] = dist_to(subsample(face, 800, 8), lc[m])
            dark = m & (Lv < np.percentile(face[:, 0], 5) - 0.05) & (d > 0.10)
            iris = m & ndimage.binary_dilation(eye_whites, N8) & (Lv < np.median(face[:, 0]) - 0.10) & (d > 0.05)
            # (not the face's own orange shading at the eye's outer corner: redder than the skin by 20 to 60
            # degrees -- a blond brow is not --, as colourful, and lighter than 0.50: the irises are black, grey,
            # blue, green or a dark brown)
            redder = (fh - np.degrees(np.arctan2(bb, aa)) + 180) % 360 - 180
            orange_rim = (redder > 20) & (redder < 60) & (C > medC * 0.6) & (C < medC * 1.6) & (Lv > 0.50)
            iris &= ~orange_rim
            # the face's own outline against the background is skin shading, not a feature
            rim = ndimage.binary_dilation(A[ys, xs] == 0, N8)
            grey = m & (C < 0.035) & (d > 0.08)      # grey or white hair stays hair
            # hair the old marks painted: nearer this head's own hair (its unmasked pixels away from the face)
            # than its face, by half
            hair_px = op & ~ndimage.binary_dilation(m, N8, iterations=2) & ~eye_whites
            hair = m & False
            # the face's orange rim beside red-brown hair is that hair's hue (and redder than the face), but much
            # lighter than it: skin, not hair nor a lip
            # (on the face's edge only, its outermost pixels: a lip inside the face is no rim)
            # and beside the face's own skin (an orange hair highlight is not)
            rim_skin = (orange_rim & ~ndimage.binary_erosion(ndimage.binary_fill_holes(m), N8)
                        & ndimage.binary_dilation(m & (d <= 0.05), N8))
            if hair_px.sum() >= 15:
                rim_skin &= Lv > np.median(Lv[hair_px]) + 0.15
            coloured &= ~rim_skin
            if hair_px.sum() >= 15:
                dh = np.full(m.shape, np.inf)
                dh[m] = dist_to(subsample(lc[hair_px], 800, 9), lc[m])
                # drawn in strands, or dark, or grey -- not a smooth coloured highlight
                hair = m & (dh * 2 < d) & (d > 0.04) & (rough | (Lv < medL - 0.25)
                                                        | ((C < medC * 0.5) & (Lv < medL - 0.05)))
                hair &= ~rim_skin

            # nothing near-black is skin: pupils, lashes and black hair the old marks painted
            black = m & (Lv < 0.22)
            # and grey or dark-grey hair: much greyer than the cheeks (under 40 in 100 of their chroma) and unlike
            # the face, or dark and greyish
            # (a very pale face's own near-white highlights are lighter than its middle, grey hair is darker)
            black |= m & (((C < medC * 0.4) & (d > 0.05) & (Lv < medL - 0.05))
                                    | ((Lv < medL - 0.25) & (C < medC * 0.6)))
            gone = whites | iris | grey | hair | ((coloured | dark | black) & ~rim)
            # where the eyes are, the brows above them, and the nose and mouth below them (the owner, 2026-12-04:
            # "Mens heads need work esp in ligher tones bc their facial features are getting erased/colored"):
            # light and blond brows are near the face's colour, so these places go by position
            wy, wx = np.nonzero(eye_whites)
            if len(wy):
                y0, y1, x0, x1 = wy.min(), wy.max(), wx.min(), wx.max() + 1
                medL, meda, medb = (np.median(face[:, k]) for k in range(3))
                brow = np.zeros_like(m)
                brow[max(y0 - 3, 0):y0, x0:x1] = True
                eyes = np.zeros_like(m)
                eyes[y0:y1 + 1, x0:x1] = True
                low = np.zeros_like(m)
                low[y1 + 1:y1 + 11, x0:x1] = True
                # brows (dark, or blond: yellower than the face), lashes, irises and pupils (darker), and the
                # nose and mouth lines and lips (darker, or pinker than the face)
                # (a line is darker than the pixels around it -- broad shading of the eyelids, cheeks and chin
                # is not a line)
                line = (ndimage.grey_closing(np.where(op, Lv, 1.0), size=(3, 3)) - Lv) > 0.08
                # (a blond brow is yellower and still darker than the face; a light yellowish eyelid is skin)
                feat = brow & ((Lv < medL - 0.15) | (line & (Lv < medL - 0.08))
                               | ((bb > medb + 0.03) & (Lv < medL - 0.04)))
                feat |= eyes & (Lv < medL - 0.08) & (d > 0.05)
                # (the face's own edge, beside the hair or its outline, is no nose or mouth line: shading; nor is
                # a line that is one of the face's own colours -- the shading at the mouth's corners and the chin)
                inside = ndimage.binary_erosion(m, N8)
                feat |= low & ((line & inside & (Lv < medL - 0.10) & (d > 0.04)) | ((aa > meda + 0.06) & (d > 0.04)))
                gone |= m & feat & ~rim
            # nor is the orange rim of the face beside red-brown hair a brow, lash, mouth line or lip
            gone &= ~(rim_skin & ~whites)
            m[gone] = False
            lab_, n = ndimage.label(m, N8)
            if n > 1:
                sizes = np.bincount(lab_.ravel())[1:]
                big = ndimage.binary_dilation(lab_ == np.argmax(sizes) + 1, N8)
                for i in range(n):
                    comp = lab_ == i + 1
                    if sizes[i] <= 6 and not (comp & big).any():
                        m[comp] = False
                        gone |= comp
            if gone.any():
                out[r] = out.get(r, 0) + int(gone.sum())
    return out, filled


def fix_game(game):
    """{sheet: (old share, new mask)}, the counts of the cross-frame checks and the stray sweep's
    {sheet: {row: pixels}}."""
    result, counts = {}, {"cloth_consistency": 0, "hands_and_feet": 0, "stray_sweep": 0}
    for stem, kind, sex, first in sheets(game):
        share, new, _ = fix_sheet(game, stem, kind, sex, first)
        result[stem] = (share, new)
    # A skin-coloured skirt takes its hands and feet from the long dresses: from their fixed masks, not their old
    # marks (an old mark that painted a pale skirt would carry over).  So the tan-skirt rows are done again.
    tan = {(sex, n) for (g, k, sex, n), t in DESC.items() if g == game and k == "outfits"
           and outfit_flags(t)["tan_skirt"]}
    if tan:
        for stem, kind, sex, first in sheets(game):
            if kind == "heads":
                continue
            cells, _ = family_cells(game, stem)
            for r in range(result[stem][1].shape[0] // 65):
                f = outfit_flags(DESC.get((game, "outfits", sex, first + r)))
                if f["long"] and not f["tan_skirt"]:
                    cells[first + r] = (result[stem][1][r * 65:(r + 1) * 65].copy(), cells[first + r][1])
        for stem, kind, sex, first in sheets(game):
            rows = [r for r in range(result[stem][1].shape[0] // 65) if (sex, first + r) in tan]
            if kind == "heads" or not rows:
                continue
            _, again, _ = fix_sheet(game, stem, kind, sex, first)
            for r in rows:
                result[stem][1][r * 65:(r + 1) * 65] = again[r * 65:(r + 1) * 65]
    flagged = cloth_consistency(game, {s: n for s, (_, n) in result.items()})
    for s, f in flagged.items():
        counts["cloth_consistency"] += int(f.sum())
        result[s][1][f] = False
    for stem, kind, sex, first in sheets(game):
        if kind == "heads":
            continue
        share, new = result[stem]
        back = hands_and_feet(game, stem, sex, first, share, new)
        counts["hands_and_feet"] += int(back.sum())
        new |= back
    counts["bare_skin"] = 0
    for stem, kind, sex, first in sheets(game):
        if kind == "heads":
            continue
        grown = bare_skin(game, stem, sex, first, result[stem][1],
                          flagged.get(stem, np.zeros(result[stem][1].shape, bool)))
        counts["bare_skin"] += sum(grown.values())
    strays = {}
    for stem, kind, sex, first in sheets(game):
        if kind == "heads":
            continue
        swept = stray_sweep(game, stem, result[stem][1])
        if swept:
            strays[stem] = {first + r: n for r, n in swept.items()}
            counts["stray_sweep"] += sum(swept.values())
    joins = {}
    for stem, kind, sex, first in sheets(game):
        if kind == "heads":
            continue
        added, closed, left = wrists_and_ankles(game, stem, sex, first, result[stem][1])
        joins[stem] = (sum(closed.values()), sum(added.values()), sum(left.values()),
                       {first + r: closed[r] for r in closed})
        counts["gaps_closed"] = counts.get("gaps_closed", 0) + joins[stem][0]
        counts["gap_pixels"] = counts.get("gap_pixels", 0) + joins[stem][1]
        counts["gaps_left"] = counts.get("gaps_left", 0) + joins[stem][2]
    counts["face_features"], counts["face_filled"] = 0, 0
    for stem, kind, sex, first in sheets(game):
        if kind == "heads":
            took, filled = face_features(game, stem, result[stem][1])
            if took:
                strays[stem] = {first + r: n for r, n in took.items()}
                counts["face_features"] += sum(took.values())
            counts["face_filled"] += sum(filled.values())
    return result, counts, strays, joins


# ---- writing ---------------------------------------------------------------------------------------------

def white(alpha):
    out = np.zeros(alpha.shape + (4,), np.uint8)
    out[alpha > 0, :3] = 255
    out[..., 3] = alpha
    return out


def tone_marks(game, stem, new):
    """{file name: alpha} of the fixed marks: each tone keeps its own soft edges where it already had skin, a pixel
    the fix adds is whole skin, a pixel it takes out is nothing; mask.png is white wherever there is skin."""
    A = stock(game, stem)[..., 3].astype(np.int32)
    marks = {"mask.png": np.where(new & (A > 0), 255, 0).astype(np.uint8)}
    for tone in range(1, vv_skin_tones.TONE_COUNT + 1):
        old = tone_alpha(game, stem, tone)
        s = share_of(old, A) if old is not None else np.zeros(A.shape, np.int32)
        s = np.where(new, np.where(s > 0, s, 255), 0)
        alpha = (s * A + 254) // 255
        marks[f"skin_{tone:02d}.png"] = np.where(new & (A > 0), np.maximum(alpha, 1), 0).astype(np.uint8)
    return marks


def recoloured(game, stem, share_or_new, tone):
    """The sheet in one tone, as the patcher makes it from marks (soft shares become weights)."""
    a = stock(game, stem)
    h, w = a.shape[:2]
    px = [tuple(int(v) for v in p) for p in a.reshape(-1, 4)]
    s = share_or_new.reshape(-1)
    mask = set(np.nonzero(s > 0)[0].tolist())
    weights = {int(i): int(s[i]) for i in np.nonzero((s > 0) & (s < 255))[0]}
    out = art.recolour((w, h, px), mask, vv_skin_tones.TONE_TABLE[tone - 1], 65, weights)
    return np.array(out, np.uint8).reshape(h, w, 4)


def write_previews(game, stem, share, new, folder):
    """<sheet> - fixed mask.png, <sheet> - before and after.png (rows: Porcelain, Warm brown, Ebony; left the
    shipped marks, right the fixed) and <sheet> - differences.png (grey kept, green added, red taken out)."""
    folder.mkdir(parents=True, exist_ok=True)
    a = stock(game, stem)
    A = a[..., 3].astype(np.int32)
    marks = tone_marks(game, stem, new)
    Image.fromarray(white(marks["skin_10.png"])).save(folder / f"{stem} - fixed mask.png")
    new_share = share_of(marks["skin_10.png"], A)
    rows = []
    for tone in PREVIEW_TONES:
        before = recoloured(game, stem, share, tone)
        after = recoloured(game, stem, new_share, tone)
        gap = np.zeros((a.shape[0], 8, 4), np.uint8)
        rows.append(np.concatenate([before, gap, after], 1))
    gap = np.zeros((8, rows[0].shape[1], 4), np.uint8)
    picture = np.concatenate(sum(([r, gap] for r in rows), [])[:-1], 0)
    Image.fromarray(picture).save(folder / f"{stem} - before and after.png")
    old = share > 0
    diff = np.zeros(a.shape, np.uint8)
    diff[..., :3] = (a[..., :3] * 0.35).astype(np.uint8)
    diff[..., 3] = np.where(A > 0, 255, 0)
    diff[old & new] = (200, 200, 200, 255)
    diff[new & ~old] = (0, 220, 0, 255)
    diff[old & ~new] = (230, 0, 0, 255)
    Image.fromarray(diff).save(folder / f"{stem} - differences.png")


def match_layers(game):
    """Every tone layer follows its sheet's mask.png (the owner, 2026-12-04: "Use the newest masks for everything
    even picture studio"; Picture Studio and the patch read skin_NN.png before mask.png).  A layer pixel outside the
    mask is cleared; a mask pixel the layer lacks gets the mask's alpha (whole skin).  Every sheet folder, the
    carried baby included.  Returns {sheet: pixels changed in all layers}."""
    out = {}
    for sheet_dir in sorted(p for p in (MARKS / game).iterdir() if p.is_dir()):
        mask_path = sheet_dir / "mask.png"
        if not mask_path.is_file():
            continue
        ma = np.array(Image.open(mask_path).convert("RGBA"))[..., 3]
        changed = 0
        for leaf in sorted(sheet_dir.glob("skin_*.png")):
            la = np.array(Image.open(leaf).convert("RGBA"))[..., 3]
            fixed = np.where(ma > 0, np.where(la > 0, la, ma), 0).astype(np.uint8)
            if (fixed != la).any():
                changed += int((fixed != la).sum())
                Image.fromarray(white(fixed)).save(leaf)
        if changed:
            out[sheet_dir.name] = changed
    return out


def apply_masks(game, folder):
    """Bring in fixed masks made elsewhere (VV4/VV5): "<sheet> - fixed mask.png" in `folder`, white = skin, black =
    not, the sheet's own size.  Every tone's mark and mask.png lose their skin wherever the fixed mask is black;
    nothing is added.  Returns {sheet: pixels taken out}."""
    out = {}
    for sheet_dir in sorted(p for p in (MARKS / game).iterdir() if p.is_dir()):
        path = Path(folder) / f"{sheet_dir.name} - fixed mask.png"
        if not path.is_file():
            continue
        black = np.array(Image.open(path).convert("L")) == 0
        removed = 0
        for leaf in sorted(sheet_dir.glob("*.png")):
            rgba = np.array(Image.open(leaf).convert("RGBA"))
            if rgba.shape[:2] != black.shape:
                raise SystemExit(f"{path} is {black.shape[::-1]}, {leaf} is {rgba.shape[1::-1]}")
            cut = black & (rgba[..., 3] > 0)
            if leaf.name == "skin_10.png":
                removed = int(cut.sum())
            rgba[cut] = 0
            Image.fromarray(rgba).save(leaf)
        out[sheet_dir.name] = removed
    return out


def main(argv=None):
    global IMAGES, MARKS, DESC
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path,
                   help='folder holding "Virtual Villagers - <title>/Images" for each game')
    p.add_argument("--games", nargs="+", default=["vv1", "vv2", "vv3"], choices=sorted(TITLES))
    p.add_argument("--apply-masks", nargs=2, metavar=("GAME", "FOLDER"),
                   help='take skin out of GAME\'s marks wherever FOLDER\'s "<sheet> - fixed mask.png" is black')
    p.add_argument("--descriptions", type=Path, default=ROOT / "docs" / "skin-tones" /
                   "outfit-and-head-descriptions.md")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="replace the marks with the fixed ones and pin them")
    p.add_argument("--previews", type=Path, help="write fixed masks, before/after pictures and review lists here")
    args = p.parse_args(argv)
    IMAGES, MARKS = args.images, args.marks
    if args.apply_masks:
        game, folder = args.apply_masks
        removed = apply_masks(game, folder)
        skin_tone_sheets.write_manifest(MARKS)
        print(game, "sheets", len(removed), "pixels removed", sum(removed.values()))
        return removed
    if args.images is None:
        p.error("--images is needed to fix masks from the descriptions")
    DESC = read_descriptions(args.descriptions)
    summary = {}
    for game in args.games:
        result, counts, strays, joins = fix_game(game)
        gaps = [f"{stem}: {c} wrist or ankle gaps closed ({px} px), {lf} left with cloth or a named band between; "
                f"outfits: " + (", ".join(f"{n} ({k})" for n, k in sorted(rows.items())) or "none")
                for stem, (c, px, lf, rows) in joins.items()]
        print(game, "wrists and ankles", *gaps, sep="\n  ")
        if args.previews:
            (args.previews / game.upper()).mkdir(parents=True, exist_ok=True)
            (args.previews / game.upper() / "wrist and ankle check.txt").write_text(
                "\n".join(gaps) + "\n", encoding="utf-8")
        swept = [f"{stem}: {'man' if stem.startswith('male') else 'woman'} {'head ' if 'heads' in stem else ''}"
                 f"{n}: {px} px{' (eyebrows, lips, eyes, eye whites, hair specks)' if 'heads' in stem else ''}"
                 for stem, rows in strays.items() for n, px in sorted(rows.items())]
        print(game, "stray sweep", *swept, sep="\n  ")
        if args.previews:
            (args.previews / game.upper()).mkdir(parents=True, exist_ok=True)
            (args.previews / game.upper() / "stray sweep.txt").write_text(
                "\n".join(swept or ["Nothing"]) + "\n", encoding="utf-8")
        per = {"rows_changed": 0, "pixels_added": 0, "pixels_removed": 0, **counts, "review": []}
        for stem, kind, sex, first in sheets(game):
            share, new = result[stem]
            old = share > 0
            per["pixels_added"] += int((new & ~old).sum())
            per["pixels_removed"] += int((old & ~new).sum())
            for r in range(new.shape[0] // 65):
                ys = slice(r * 65, (r + 1) * 65)
                if (old[ys] != new[ys]).any():
                    per["rows_changed"] += 1
                text = DESC.get((game, kind, sex, first + r))
                if not text and (old[ys].any() or new[ys].any()):
                    per["review"].append(f"{stem} row {r}: no description, the rules that need one were not used")
            if args.previews:
                write_previews(game, stem, share, new, args.previews / game.upper())
            if args.write:
                for leaf, alpha in tone_marks(game, stem, new).items():
                    (MARKS / game / stem).mkdir(parents=True, exist_ok=True)
                    Image.fromarray(white(alpha)).save(MARKS / game / stem / leaf)
        if args.previews:
            lines = per["review"] or ["Nothing: every row was decided from its description and the anatomy."]
            (args.previews / game.upper() / "review list.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        if args.write:
            matched = match_layers(game)
            print(game, "tone layers made to follow mask.png:", matched or "none needed")
        summary[game] = per
        print(game, json.dumps({k: v for k, v in per.items() if k != "review"}), "review", len(per["review"]))
    if args.write:
        skin_tone_sheets.write_manifest(MARKS)
    return summary


if __name__ == "__main__":
    main()
