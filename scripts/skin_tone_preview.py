"""Skin tones: the method.  The skin mask, the tone laid on the skin, and the small picture helpers.

The owner, 2026-11-26: the skin's colour is REPLACED by the tone ("instead of overlaying on the grayscale it
replaces it"), "Keep the shading from the game art though!!!", and the tones are the ten of the owner's
reference picture, Porcelain to Ebony (src/vv_skin_tones.py).  scripts/skin_tone_sheets.py uses this for
every game's sheets, the previews and the GIMP workbench.  A development tool: nothing here is shipped, and
pictures made from game art are never committed.

THE METHOD, per sheet:
  1. SKIN MASK (skin_mask).  Which pixels are skin: the colour rule, then grown into skin of its own
     colour so necks, arms, legs, hands and feet are whole (grow_alike).  Everything else -- hair, eyes, mouths, outlines,
     clothes, masks -- is never written, so it stays exactly the game's own.
  2. REPLACE, in OKLCh (shade, recolour).  A skin pixel takes the tone's hue and chroma.  Its lightness is
     the tone's own plus the pixel's offset from the middle skin of its own cell row in the game's art
     (each row is a head or a body painted in its own skin), at SHADING strength: so the tone's colour
     lands on the row's middle skin, and the art's highlights, shadows, folds and muscle lines all show.
     Chroma never drops (it rises a little into the shadows); a colour sRGB cannot hold gives up chroma,
     but never below CHROMA_FLOOR of the tone's own -- there its lightness gives way instead -- and never
     hue: nothing comes out grey (ashy).  Lightness stays between L_FLOOR and L_CEIL, and a side with no room is squeezed
     while the other is stretched a little, so dark tones keep a warm sheen and pale ones their shadows.
  3. THE PROOF (check_untouched): every pixel outside the mask is byte-identical to the game's own sheet.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

CELL_W, CELL_H = 40, 65
EIGHT = np.ones((3, 3), bool)

# ---- the tones: ONE table, src/vv_skin_tones.py ----------------------------------------------------
# Each row is (name, hex, OKLab lightness, chroma, hue in degrees) of the LIT MID-SKIN: the owner's ten,
# Porcelain to Ebony.  Tone 0 (the game's own art) is not in the table.
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import vv_skin_tones as _model  # noqa: E402

TONE_TABLE = list(_model.TONE_TABLE)


def _hex(text):
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))

# REPLACE (the owner, 2026-11-26: "instead of overlaying on the grayscale it replaces it").  All in OKLCh.
L_FLOOR, L_CEIL = 0.14, 0.985          # no skin pixel darker or lighter than this (OKLab lightness)
GIVE = 0.3                              # of a side the floor or ceiling squeezes, this much goes to the other
SHADING = 0.65                          # how much of the art's own light and dark a tone keeps (the owner's
                                        # reference is flatter than the art; 1 is the art's full shading)
CHROMA_FLOOR = 0.78                     # no skin pixel has less than this share of its tone's own chroma (the
                                        # owner, 2026-11-26: "make sure not to make anything look too ashy")
SHADOW_CHROMA = 0.22                    # chroma grows by up to this share in the deepest shadow; never shrinks
# THE SHEEN (the owner, 2026-11-29: "dark skinned people have clear highlights separating them from flat clothes";
# chose 0.15 on Ebony, then "the other tones should get appropriate shading too"): the lit half of a row's skin (from
# its middle up to its 98th percentile) is lifted, smoothly, by up to sheen_gain(L) in lightness, and its chroma
# grows by up to SHEEN_CHROMA so it stays warm.  Every tone gets Ebony's SHEEN_MAX (the owner, 2026-11-29: "use the
# ebony sheen technique on the other skin tones", row 2 of the mockups); highlights may reach white (L_CEIL).
SHEEN_MAX, SHEEN_POWER, SHEEN_CHROMA = 0.15, 0.9, 0.15
# LESS LIGHT ON EBONY (the owner, 2026-12-01: "the shading lightens the skin too much", then on their BigHeads10 cuts
# "make it a teensy bit less light"; chose 85%): a tone named here keeps only this share of how far its lit skin
# rises above the tone's own lightness.  Its shadows, chroma and hue are unchanged; every other tone keeps all of it.
LIT_KEEP = {"Ebony": 0.85}
LIT_CAP = {"Ebony": 0.12}                  # and its rise above the tone is softly capped: CAP * tanh(rise / CAP)
SHADOW_TINT = {"Porcelain": "#f2cfcf"}     # src/vv_skin_tone_art.py: the shadows lean to this pink
# FACIAL FEATURES STAY CLEAR ON EVERY TONE (the owner, 2026-12-07: "For porcelain + all tones make sure the facial
# features are apparent"): below the middle skin every tone keeps the art's whole shading (SHADOW_SHADING) down to
# SHADOW_FLOOR; the middle and the lit side as before (src/vv_skin_tone_art.py, the same rule and numbers).
SHADOW_SHADING, SHADOW_FLOOR = 1.0, 0.06
# A light tone whose lit skin the ceiling (L_CEIL) stops (Porcelain, a little Fair) cannot lift a cheek above its mouth as
# the art does, so its shadows go deeper by FEATURE_GIVE of what the lit side lost (the owner, 2026-12-07: a mouth as
# visible against the cheek as in the art).
FEATURE_GIVE = 0.6
# A head whose own middle skin lies HEAD_GAP or more above its row's is shaded from its own middle (src/vv_skin_tone_art.py,
# the same rule and numbers).
HEAD_GAP, HEAD_JOIN, HEAD_MIN = 0.06, 3, 15
# The lips on every tone (src/vv_skin_tone_art.py lip_pixels and lip_colour, the same rule and numbers): a head sheet's
# unmarked red-to-pink lips keep their own hue and chroma and are shaded onto the tone like the features, lifted (dark
# tones) until they stand off the skin at least as far as on the art.
LIP_HUES, LIP_C, LIP_LOW, LIP_STEPS = (330.0, 45.0), 0.06, 0.55, 8


def sheen_gain(L):
    """How much a tone of lightness L lifts its brightest skin: the same for every tone."""
    return SHEEN_MAX


# ---- colour ------------------------------------------------------------------------------------------

def _lin(rgb):
    c = np.asarray(rgb, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


_OK1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
                 [0.0883024619, 0.2817188376, 0.6299787005]])
_OK2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
                 [0.0259040371, 0.7827717662, -0.8086757660]])


def to_oklab(rgb):
    return np.cbrt(_lin(rgb) @ _OK1.T) @ _OK2.T


def oklab_to_linear(lab):
    return ((np.asarray(lab, float) @ np.linalg.inv(_OK2).T) ** 3) @ np.linalg.inv(_OK1).T


def _in_srgb(L, chroma, h):
    v = oklab_to_linear(np.stack([L, chroma * np.cos(h), chroma * np.sin(h)], -1))
    return ((v >= -1e-4) & (v <= 1 + 1e-4)).all(-1)


def oklch_to_rgb(L, chroma, hue, floor=None, toward=None):
    """sRGB 0..255 of OKLCh colours.  A colour outside sRGB keeps its hue always.  It first gives up chroma,
    but never below `floor` (when given): where even `floor` does not fit at that lightness -- the very
    lightest highlights and the very deepest shadows, where sRGB has no room for colour -- the lightness
    moves toward `toward` (the tone's own) just far enough that it does.  So nothing comes out grey."""
    L = np.asarray(L, float).copy()
    chroma = np.asarray(chroma, float) * np.ones_like(L)
    h = np.radians(hue) * np.ones_like(L)
    if floor is not None:
        floor = np.minimum(floor * np.ones_like(L), chroma)
        short = ~_in_srgb(L, floor, h)
        if short.any():
            lo, hi = L.copy(), toward * np.ones_like(L)        # lo: does not fit; hi: fits (the tone itself)
            for _ in range(14):
                mid = (lo + hi) / 2
                good = _in_srgb(mid, floor, h)
                hi = np.where(good, mid, hi)
                lo = np.where(good, lo, mid)
            L = np.where(short, hi, L)
    else:
        floor = np.zeros_like(L)
    lo, hi = floor.copy(), chroma.copy()
    ok = _in_srgb(L, hi, h)
    for _ in range(14):
        mid = (lo + hi) / 2
        good = _in_srgb(L, mid, h)
        lo = np.where(good, mid, lo)
        hi = np.where(good, hi, mid)
    c = np.where(ok, chroma, lo)
    v = np.clip(oklab_to_linear(np.stack([L, c * np.cos(h), c * np.sin(h)], -1)), 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255


def chroma_of(rgb):
    """The OKLCh chroma of sRGB colours 0..255."""
    lab = to_oklab(rgb)
    return np.hypot(lab[..., 1], lab[..., 2])


def hsv(a: np.ndarray):
    rgb = a[..., :3].astype(float) / 255
    mx = rgb.max(-1)
    d = mx - rgb.min(-1)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.zeros_like(mx)
    m = d > 0
    rm = m & (mx == r)
    gm = m & (mx == g) & ~rm
    bm = m & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    return h * 60, np.where(mx > 0, d / np.maximum(mx, 1e-9), 0), mx


def _tones():
    """TONE_TABLE as (name, L, chroma, hue, what, note) in OKLCh: name "S5", what "Copper"."""
    return [(f"S{i}", L, chroma, hue, what, f"{text}, exact")
            for i, (what, text, L, chroma, hue) in enumerate(TONE_TABLE, 1)]


TONES = _tones()


def tone_lab(tone):
    h = np.radians(tone[3])
    return np.array([tone[1], tone[2] * np.cos(h), tone[2] * np.sin(h)])


def tone_steps():
    """OKLab delta E from each tone's mid-skin to the next one's."""
    return [float(np.linalg.norm(tone_lab(a) - tone_lab(b))) for a, b in zip(TONES, TONES[1:])]


# ---- the skin mask (A New Home; measured 2026-11-06, docs of draft PR #707) ---------------------------

CORE = (23.5, 42.0, 0.20, 0.82, 0.45)
SHADOW = (18.0, 23.5, 0.20, 0.55, 0.45)
HIGHLIGHT = (42.0, 70.0, 0.15, 0.55, 0.85)
CAP_MARGIN, CAP_MIN, CAP_MAX = 0.15, 0.55, 0.82
MIN_BLOB = 5
GROW = 2
MAX_SHEEN = 8
EDGE_REACH = 2
CLOTH_REACH = 2
ALIKE_STEPS = 3            # how far the mask grows into skin of its own colour
ALIKE_HUE, ALIKE_SAT, ALIKE_DARKER, ALIKE_LIGHTER = 8.0, 0.14, 0.22, 0.15
BLUSH_FLOOR = 0.08
BODY_FLOOR = 0.22          # off-white and cream cloth is under this; a body's palest skin is over it


def _box(h, s, v, box, cap=None):
    h0, h1, s0, s1, v0 = box
    return (h >= h0) & (h <= h1) & (s >= s0) & (s <= (s1 if cap is None else cap)) & (v >= v0)


def colour_rule(a, cap=CORE[3], floor=CORE[2], highlight=True):
    h, s, v = hsv(a)
    r, g, b = (a[..., i].astype(int) for i in range(3))
    boxes = ((_box(h, s, v, CORE, cap) | _box(h, s, v, HIGHLIGHT)) & (s >= floor)) | _box(h, s, v, SHADOW)
    return (a[..., 3] > 0) & (r >= g) & (g >= b) & boxes


def row_cap(row, heads, cell=(CELL_W, CELL_H), front=5):
    """(cap, floor): the row's own saturation limits, from its reference skin.  The floor keeps cream and
    off-white cloth (the white vest, the striped top) out of a BODY row's seeds; a face's pale highlight
    is real skin, so heads keep the plain floor and the highlight box."""
    cw, ch = cell
    # A head's reference skin: the cheeks and chin of its front-facing cell (40 x 65 cells: x 14..26,
    # y 15..21; scaled for the big portrait heads).  None: the whole row.
    ref = row
    if heads and front is not None:
        ref = row[ch * 15 // 65:ch * 22 // 65, front * cw + cw * 14 // 40:front * cw + cw * 27 // 40]
    m = colour_rule(ref)
    if not m.any():
        return CORE[3], HIGHLIGHT[2] if heads else BODY_FLOOR
    med = float(np.median(hsv(ref)[1][m]))
    floor = HIGHLIGHT[2] if heads else BODY_FLOOR
    return float(np.clip(med + CAP_MARGIN, CAP_MIN, CAP_MAX)), floor


def skin_mask(a, heads, exclude=(), cloth=None, cell=(CELL_W, CELL_H), front=5):
    """The skin pixels of sheet `a`.  `exclude` is a list of (row, x0, y0, x1, y1) cell rectangles
    (x, y within a cell; applied to every cell of that row) that are never skin: the numbers-only
    exception table for hair or cloth painted in exactly the colours of skin.  `cloth` is
    {row: (near, also)}: in that row a pixel within CLOTH_REACH of a `near` pixel that is also `also`
    is never skin.  `cell` is the sheet's cell size and `front` a head sheet's front-facing column."""
    CELL_W, CELL_H = cell
    m = np.zeros(a.shape[:2], bool)
    for r in range(a.shape[0] // CELL_H):
        sl = slice(r * CELL_H, (r + 1) * CELL_H)
        cap, floor = row_cap(a[sl], heads, cell, front)
        m[sl] = colour_rule(a[sl], cap, floor, heads)
    never = np.zeros_like(m)
    for row, x0, y0, x1, y1 in exclude:
        for c in range(a.shape[1] // CELL_W):
            never[row * CELL_H + y0:row * CELL_H + y1, c * CELL_W + x0:c * CELL_W + x1] = True
    if cloth:
        hh, ss, vv = hsv(a)
        for row, (near, also) in cloth.items():
            sl = slice(row * CELL_H, (row + 1) * CELL_H)
            beside = ndimage.binary_dilation(near(hh[sl], ss[sl], vv[sl]) & (a[sl][..., 3] > 0), EIGHT,
                                             iterations=CLOTH_REACH)
            never[sl] |= beside & also(hh[sl], ss[sl], vv[sl])
    m &= ~never
    lab, n = ndimage.label(m, structure=EIGHT)
    if n:
        sizes = ndimage.sum(m, lab, index=np.arange(1, n + 1))
        keep = np.zeros(n + 1, bool)
        keep[1:] = sizes >= MIN_BLOB
        if not heads:
            # A body's skin always reaches the figure's outline somewhere (an arm, a leg, the neck).  A
            # skin-coloured patch wholly inside cloth is the cloth's own pattern (the cream stripes of
            # the men's striped top), so it is never skin.
            outside = ndimage.binary_dilation(a[..., 3] < 128, EIGHT, iterations=EDGE_REACH)
            keep[1:] &= ndimage.maximum(outside, lab, index=np.arange(1, n + 1)) > 0
        m = keep[lab]
    h, s, v = hsv(a)
    r, g, b = (a[..., i].astype(int) for i in range(3))
    opaque = a[..., 3] > 0
    warm_edge = opaque & (r >= g) & (g >= b) & (h >= 18) & (h <= 50) & (s <= 0.80) & (v >= 0.60)
    # A blush is pink: a neutral white or grey (an eye's white, teeth: no saturation, so hue 0) is not one.
    blush = opaque & ((h >= 340) | (h <= 10)) & (s >= BLUSH_FLOOR) & (s <= 0.45) & (v >= 0.60)
    sheen = opaque & (r >= g) & (g >= b) & (r - b >= 12) & (s >= 0.04) & (s <= 0.45) & (v >= 0.85)
    if not heads:
        warm_edge &= s >= BODY_FLOOR
    m = m | (ndimage.binary_dilation(m, EIGHT) & warm_edge & ~never)
    # Sheen and blush are skin only as SMALL patches: a big warm-white area is cloth.
    attach = (sheen | blush) & ~m & ~never
    lab, n = ndimage.label(attach, structure=EIGHT)
    if n:
        sizes = ndimage.sum(attach, lab, index=np.arange(1, n + 1))
        keep = np.zeros(n + 1, bool)
        keep[1:] = sizes <= MAX_SHEEN
        attach = keep[lab]
    for _ in range(GROW):
        m = m | (ndimage.binary_dilation(m, EIGHT) & attach)
    # Enclosed: a warm pixel with skin nearly all round it is skin too (the deep orange shade beside an
    # eye or under a brow, a bright glint).  Neutral pixels (eye whites, teeth) and dark ones never are.
    warm = opaque & ~never & (r >= g) & (g >= b) & (r - b >= 12) & (v >= 0.45) & ((h <= 50) | (h >= 340))
    glint = opaque & ~never & (s >= 0.15) & (v >= 0.85) & (h >= 20) & (h <= 75)
    lips = opaque & ((h <= 12) | (h >= 340)) & (s >= 0.50)
    for _ in range(2):
        around = ndimage.convolve(m.astype(np.uint8), np.ones((3, 3), np.uint8), mode="constant") - m
        m = m | (~m & ~lips & ((warm & (around >= 5)) | (glint & (around >= 6))))
    m = grow_alike(a, m, never)
    return m & ~orange_out(a, m, heads, CELL_H)


# Orange and yellow things are not skin (src/vv_skin_tone_art.py ORANGE_HUES: the same rule and numbers).
ORANGE_HUES = (50.0, 110.0)
ORANGE_MARGIN = 0.03
ORANGE_MOST = 0.25


def orange_out(a, m, heads, cell_h=CELL_H):
    """The pixels of mask `m` that are orange or yellow things: hue 50..110 and chroma above the complexion's
    (each head row's own median skin chroma, or a body sheet's) by ORANGE_MARGIN or half of it; none in a row or
    sheet where that would take more than ORANGE_MOST of the skin."""
    lab = to_oklab(a[..., :3])
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    out = np.zeros(m.shape, bool)
    spans = [slice(r * cell_h, (r + 1) * cell_h) for r in range(-(-m.shape[0] // cell_h))] if heads else [slice(None)]
    for sl in spans:
        skin = m[sl]
        if not skin.any():
            continue
        middle = float(np.median(chroma[sl][skin]))
        limit = middle + max(ORANGE_MARGIN, 0.5 * middle)
        taken = skin & (hue[sl] >= ORANGE_HUES[0]) & (hue[sl] <= ORANGE_HUES[1]) & (chroma[sl] > limit)
        if taken.sum() <= ORANGE_MOST * skin.sum():
            out[sl] = taken
    return out


def alike(a, m):
    """The pixels beside the mask `m` that are skin by their neighbours: opaque, warm, and of nearly the
    hue, saturation and value of the mask pixels touching them (at least two).  The deeper shade of a neck
    under a chin, of a forearm or a shin is like that; hair and cloth beside skin are not (hair is far more
    saturated or far darker, cloth another hue)."""
    h, s, v = hsv(a)
    r, g, b = (a[..., i].astype(int) for i in range(3))
    box = np.ones((3, 3))
    n = ndimage.convolve(m.astype(float), box, mode="constant")
    with np.errstate(invalid="ignore", divide="ignore"):
        hm = ndimage.convolve(np.where(m, h, 0.0), box, mode="constant") / n
        sm = ndimage.convolve(np.where(m, s, 0.0), box, mode="constant") / n
        vm = ndimage.convolve(np.where(m, v, 0.0), box, mode="constant") / n
    return ((a[..., 3] > 0) & ~m & (n >= 2) & (r >= g) & (g >= b) & (v >= 0.40)
            & (np.abs(h - hm) <= ALIKE_HUE) & (np.abs(s - sm) <= ALIKE_SAT) & (v >= vm - ALIKE_DARKER)
            & (v <= vm + ALIKE_LIGHTER))


def grow_alike(a, m, never=None):
    """The mask grown ALIKE_STEPS pixels into skin of its own colour (the owner, 2026-11-26: "color necks
    arms and legs too")."""
    for _ in range(ALIKE_STEPS):
        more = alike(a, m)
        if never is not None:
            more &= ~never
        if not more.any():
            break
        m = m | more
    return m


# ---- replace the skin's colour with the tone; the art's shading moves only its lightness -------------

def tone_scales(L, down, up, floor=None, give=None):
    """(scale_down, scale_up) for a tone of lightness L over a row whose skin goes `down` below and `up`
    above its own middle.  1 keeps the art's own shading; a side with no room (a dark tone's shadows over
    the floor, a pale tone's highlights under the ceiling) is squeezed to fit, and the other side is
    stretched by GIVE of that, so the shading stays readable at both ends of the scale.  `floor`: L_FLOOR unless
    given."""
    floor = L_FLOOR if floor is None else floor
    give = GIVE if give is None else give
    s_down = min(1.0, (L - floor) / max(down, 1e-6))
    s_up = min(1.0, (L_CEIL - L) / max(up, 1e-6))
    s_down, s_up = max(s_down, 0.0), max(s_up, 0.0)
    more_up = min(1 + give * (1 - s_down), (L_CEIL - L) / max(up, 1e-6))
    more_down = min(1 + give * (1 - s_up), (L - floor) / max(down, 1e-6))
    return (more_down if s_up < 1 else s_down), (more_up if s_down < 1 else s_up)


def shade(offset, tone, down, up):
    """The tone at lightness offsets `offset` from the row's middle skin (OKLab L).  Hue is the tone's own,
    always.  Chroma is the tone's own and grows a little into the shadows; it never shrinks, except where
    sRGB itself cannot hold it (oklch_to_rgb)."""
    _, L, chroma, hue = tone[:4]
    offset = np.asarray(offset, float)
    lit = np.clip(offset / max(up, 1e-6), 0, 1) ** SHEEN_POWER     # 0 at the middle, 1 at the top
    _s, s_up = tone_scales(L, down * SHADING, up * SHADING)          # the lit side exactly as before
    offset = np.where(offset < 0, offset * SHADOW_SHADING, offset * SHADING)
    down, up = down * SHADOW_SHADING, up * SHADING
    s_down, _s = tone_scales(L, down, up + sheen_gain(L), SHADOW_FLOOR, FEATURE_GIVE)
    out_L = np.clip(L + np.where(offset < 0, offset * s_down, offset * s_up) + lit * sheen_gain(L), SHADOW_FLOOR,
                    L_CEIL)
    out_L = np.where(out_L > L, L + LIT_KEEP.get(tone[4], 1.0) * (out_L - L), out_L)
    if tone[4] in LIT_CAP:
        out_L = np.where(out_L > L, L + LIT_CAP[tone[4]] * np.tanh((out_L - L) / LIT_CAP[tone[4]]), out_L)
    depth = np.clip(-offset / max(down, 1e-6), 0, 1)
    if tone[4] in SHADOW_TINT:
        _tl, tint_c, tint_h = _model._oklch(SHADOW_TINT[tone[4]])
        chroma = chroma + (tint_c - chroma) * depth
        hue = hue + ((tint_h - hue + 180) % 360 - 180) * depth
    return oklch_to_rgb(out_L, chroma * (1 + SHADOW_CHROMA * depth) * (1 + SHEEN_CHROMA * lit), hue,
                        CHROMA_FLOOR * chroma * np.minimum(1.0, out_L / L), L)


def lip_pixels(a, head):
    """The lips of one head (`head`: its marked pixels, a mask of `a`'s shape): unmarked, opaque, red to pink, at
    least LIP_C colorful, below LIP_LOW of the head's height, with the mark left and right in their row and below in
    their column."""
    lab = to_oklab(a[..., :3])
    C = np.hypot(lab[..., 1], lab[..., 2])
    H = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    ys = np.nonzero(head.any(1))[0]
    top, bottom = ys.min(), ys.max()
    cs = np.cumsum(head, 1)
    inside = (cs > 0) & (cs < head.sum(1, keepdims=True))
    rows = np.arange(head.shape[0])[:, None]
    lowest = np.where(head.any(0), head.shape[0] - 1 - np.argmax(head[::-1], 0), -1)[None, :]
    return (inside & ~head & (a[..., 3] > 0) & (rows >= top + LIP_LOW * (bottom - top)) & (lowest > rows)
            & (C >= LIP_C) & ((H >= LIP_HUES[0]) | (H <= LIP_HUES[1])))


def lip_colour(rgb, centre, cheek, toned, tone, down, up):
    """The colours of lip pixels `rgb` (n, 3) on `tone`: `centre` the art's middle skin lightness of their head,
    `cheek` and `toned` the cheek round the lips (OKLab) on the art and on the tone."""
    lab = to_oklab(rgb)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    hue = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    shaded = to_oklab(shade(lab[:, 0] - centre, tone, down, up).round())[:, 0]
    base = np.asarray(toned)
    target = np.linalg.norm(lab - np.asarray(cheek), axis=-1)
    best, best_d = None, np.full(len(lab), -1.0)
    done = np.zeros(len(lab), bool)
    top = np.minimum(base[0] + np.abs(lab[:, 0] - cheek[0]), L_CEIL)
    # src/vv_skin_tone_art.py _lip_steps: the shaded lightness, darker down to SHADOW_FLOOR, then lighter up to top
    steps = [np.where(shaded > SHADOW_FLOOR, shaded + (SHADOW_FLOOR - shaded) * k / LIP_STEPS, shaded)
             for k in range(LIP_STEPS + 1)]
    steps += [np.where(top > shaded, shaded + (top - shaded) * k / (2 * LIP_STEPS), shaded)
              for k in range(1, 2 * LIP_STEPS + 1)]
    for out_L in steps:
        made = oklch_to_rgb(out_L, chroma, hue, 0.0, out_L).round()
        d = np.linalg.norm(to_oklab(made) - base, axis=-1)
        take = ~done & ((d >= target - 1e-3) | (d > best_d))
        best = made if best is None else np.where(take[:, None], made, best)
        best_d = np.where(take, d, best_d)
        done |= d >= target - 1e-3
    return best


def recolour(a, mask, tone, cell_h=CELL_H, lips=False):
    """Sheet `a` with every skin (mask) pixel's colour replaced by the tone; nothing else is written -- but with
    `lips` (a head sheet) each head's lips (lip_pixels) are shaded onto the tone in their own color (lip_colour)."""
    L = to_oklab(a[..., :3])[..., 0]
    out = a.copy()
    for r in range(a.shape[0] // cell_h):
        sl = slice(r * cell_h, (r + 1) * cell_h)
        sel = mask[sl]
        if not sel.any():
            continue
        lo, mid, hi = np.percentile(L[sl][sel], (2, 50, 98))
        centre = np.full(sel.shape, mid)
        cols = np.nonzero(sel.any(0))[0]
        block = out[sl]
        mouths = []
        for run in np.split(cols, np.nonzero(np.diff(cols) > HEAD_JOIN)[0] + 1):
            head = np.zeros_like(sel)
            head[:, run[0]:run[-1] + 1] = sel[:, run[0]:run[-1] + 1]
            if head.sum() < HEAD_MIN:
                continue
            own = np.percentile(L[sl][head], 50)
            if own - mid >= HEAD_GAP:
                centre[head] = own
            mouth = lip_pixels(a[sl], head) if lips else None
            if mouth is not None and mouth.any():
                mouths.append((mouth, centre[head][0]))
        block[sel, :3] = shade(L[sl][sel] - centre[sel], tone, mid - lo, hi - mid).round().astype(np.uint8)
        for mouth, middle in mouths:
            ring = ndimage.binary_dilation(mouth, np.ones((5, 5), bool)) & sel      # the cheek round the lips
            if not ring.any():
                continue
            cheek = np.median(to_oklab(a[sl][ring][:, :3]), 0)
            toned = np.median(to_oklab(block[ring][:, :3]), 0)
            block[mouth, :3] = lip_colour(a[sl][mouth][:, :3], middle, cheek, toned, tone, mid - lo, hi - mid) \
                .round().astype(np.uint8)
        out[sl] = block
    return out


def check_untouched(stock, made, mask):
    """Step 4's proof: every pixel outside the mask (hair, eyes, clothes, alpha) is the game's own."""
    same = (stock == made).all(-1)
    return bool(same[~mask].all()) and bool((stock[..., 3] == made[..., 3]).all())


# ---- A New Home's cloth rules, and the picture helpers ---------------------------------------------

# A New Home's cloth painted in the colours of skin, by (sex, body value).  Numbers only, no art:
#   men's body 0, the off-white vest: its cream shade beside the white is cloth;
#   men's body 1, the red and cream striped top: cream beside the red is cloth.
VV1_CLOTH_RULES = {
    ("male", 0): (lambda h, s, v: (s < 0.15) & (v >= 0.85), lambda h, s, v: (s < 0.40) & (h >= 40)),
    ("male", 1): (lambda h, s, v: ((h <= 12) | (h >= 340)) & (s >= 0.55), lambda h, s, v: (h >= 44) & (s < 0.50)),
}


def _font(size=12):
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()


GRASS = (104, 142, 78, 255)


def grid(rows, cols, draw, row_labels, col_labels, title, path, zoom, size, label_w=120):
    font = _font(12 if zoom > 1 else 10)
    cw, ch, top = max(size[0] * zoom + 4, 74), size[1] * zoom + 4, 40
    out = Image.new("RGB", (label_w + cw * len(cols) + 4, top + ch * len(rows) + 6), (245, 242, 235))
    d = ImageDraw.Draw(out)
    d.text((8, 5), title, fill=(20, 20, 20), font=font)
    for j, lab in enumerate(col_labels):
        d.text((label_w + j * cw + 2, 24), lab, fill=(20, 20, 20), font=font)
    for i, r in enumerate(rows):
        d.text((6, top + i * ch + ch // 2 - 6), row_labels[i], fill=(20, 20, 20), font=font)
        for j, c in enumerate(cols):
            tile = Image.new("RGBA", size, GRASS)
            tile.alpha_composite(draw(r, c))
            out.paste(tile.resize((size[0] * zoom, size[1] * zoom), Image.NEAREST).convert("RGB"),
                      (label_w + j * cw + 2, top + i * ch))
    out.save(path)
    print("wrote", path)


def swatches(path):
    """The tone table: the ramp of mid-skin swatches with the delta E to the next, then each tone's
    shadow / own colour / highlight, then where each row stands against its published hex."""
    font = _font()
    sw = 62
    steps = tone_steps()
    out = Image.new("RGB", (16 + sw * len(TONES), 190 + 15 * len(TONES)), (245, 242, 235))
    d = ImageDraw.Draw(out)
    d.text((8, 4), "Tone ramp: each tone's mid-skin, and the OKLab delta E to the next tone", fill=(20, 20, 20), font=font)
    for j, tone in enumerate(TONES):
        mid = tuple(int(x) for x in shade(np.array([0.0]), tone, 0.14, 0.07)[0].round())
        d.rectangle((8 + j * sw, 22, 8 + (j + 1) * sw - 1, 62), fill=mid)
        d.text((8 + j * sw + 2, 64), f"S{j + 1} {tone[4]}"[:13], fill=(20, 20, 20), font=_font(9))
        if j < len(steps):
            d.text((8 + (j + 1) * sw - 14, 78), f"{steps[j]:.3f}", fill=(120, 30, 30), font=_font(9))
    d.text((8, 96), "Shadow, the tone itself, highlight", fill=(20, 20, 20), font=font)
    for j, tone in enumerate(TONES):
        for i, g in enumerate((-0.14, 0.0, 0.07)):
            c = tuple(int(x) for x in shade(np.array([g]), tone, 0.14, 0.07)[0].round())
            d.rectangle((8 + j * sw, 112 + i * 20, 8 + (j + 1) * sw - 3, 112 + (i + 1) * 20 - 2), fill=c)
    for j, tone in enumerate(TONES):
        mid = tuple(int(x) for x in shade(np.array([0.0]), tone, 0.14, 0.07)[0].round())
        line = (f"{tone[0]} ({tone[4]}): L {tone[1]:.2f} C {tone[2]:.3f} h {tone[3]:.0f}  "
                f"#{mid[0]:02x}{mid[1]:02x}{mid[2]:02x}  {tone[5]}")
        d.text((8, 180 + 15 * j), line, fill=(20, 20, 20), font=_font(10))
        print(line + (f"  next dE {steps[j]:.3f}" if j < len(steps) else ""))
    out.save(path)
    print("wrote", path)
