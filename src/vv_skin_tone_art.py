"""Skin tones: making a tone's sheet from the player's own game art, with nothing but Pillow.

This is the patcher's own copy of the method (scripts/skin_tone_preview.py is the development tool's, on
numpy and scipy, which the patcher does not ship with; tests/test_skin_tone_art.py holds the two to the
same result).  The owner's method, 2026-11-26:

  1. THE SKIN MASK (skin_mask).  Which pixels of a sheet are skin: a colour rule measured row by row (each
     row of cells is a head or a body painted in its own skin), small warm sheen and blush beside it, warm
     pixels enclosed by it, then three pixels' growth into skin of its own colour so necks, arms, legs,
     hands and feet are whole.  Hair, eyes, mouths, outlines, clothes and masks are never skin.
  2. REPLACE (recolour).  A skin pixel takes the tone's hue and chroma in OKLCh; its lightness is the
     tone's plus the pixel's own offset from the middle skin of its row, at SHADING strength, so the art's
     shading shows.  Chroma never falls under CHROMA_FLOOR of the tone's own (nothing ashy): where sRGB has
     no room, lightness gives way instead.
  3. Every pixel outside the mask is left exactly as it is.

A sheet here is (width, height, pixels): pixels a list of (r, g, b, a), row by row (Pillow's getdata()).
"""
from __future__ import annotations

import math
from pathlib import Path

import vv_skin_tones

ROOT = Path(__file__).resolve().parents[1]
# The owner's marking of the skin that ships with the patcher -- where the skin is, never a pixel of art
# (tests/test_skin_tone_owner_edits.py): <game folder "vv1".."vv5">/<sheet>/skin_NN.png and mask.png.
OWNER_EDITS = ROOT / "assets" / "skin_tones" / "owner_edits"

CORE = (23.5, 42.0, 0.20, 0.82, 0.45)           # hue from, hue to, saturation from, to, value from
SHADOW = (18.0, 23.5, 0.20, 0.55, 0.45)
HIGHLIGHT = (42.0, 70.0, 0.15, 0.55, 0.85)
CAP_MARGIN, CAP_MIN, CAP_MAX = 0.15, 0.55, 0.82
MIN_BLOB, GROW, MAX_SHEEN, EDGE_REACH, CLOTH_REACH = 5, 2, 8, 2, 2
BODY_FLOOR = 0.22
BLUSH_FLOOR = 0.08
ALIKE_STEPS = 3
ALIKE_HUE, ALIKE_SAT, ALIKE_DARKER, ALIKE_LIGHTER = 8.0, 0.14, 0.22, 0.15
L_FLOOR, L_CEIL = 0.14, 0.985
GIVE, SHADING, CHROMA_FLOOR, SHADOW_CHROMA = 0.3, 0.65, 0.78, 0.22
# The sheen (the owner, 2026-11-29): the lit half of a row's skin is lifted by up to sheen_gain(L), Ebony's amount on
# every tone; the same rule and numbers as scripts/skin_tone_preview.py.
SHEEN_MAX, SHEEN_POWER, SHEEN_CHROMA = 0.15, 0.9, 0.15
# Less light on Ebony (the owner, 2026-12-01, chose 85%): a tone named here keeps only this share of how far its lit
# skin rises above the tone's own lightness; the same rule and numbers as scripts/skin_tone_preview.py.
LIT_KEEP = {"Ebony": 0.85}
# A soft cap on how far a tone's lit skin may rise above the tone's own lightness (the owner, 2026-12-04: "Some of the
# ebony shading on certain sprites lightens the skin too much", then chose "B: medium cap" from the picture): the rise
# r becomes CAP * tanh(r / CAP), so small rises are almost unchanged, the order of light and dark is kept, and the
# lightest skin never reaches more than CAP above the tone.  Shadows and every other tone are untouched.
LIT_CAP = {"Ebony": 0.12}
# A tone whose SHADOWS take another color's hue and chroma, more the deeper the shadow (the owner, 2026-12-04, of
# Porcelain: "mske porcelain more like this but the shading can stay pink" -- its lit skin #fbe3d7, its shading the
# pink of the earlier Porcelain #f2cfcf).
SHADOW_TINT = {"Porcelain": "#f2cfcf"}
# FACIAL FEATURES STAY CLEAR ON EVERY TONE (the owner, 2026-12-07: "For porcelain + all tones make sure the facial
# features are apparent. The mouths and eyes disappear"): the mouth line, lip corners, lash line, eye outline, nose
# shadow and jaw shading are skin-shade pixels darker than the row's middle skin.  At SHADING strength a light tone
# lifted them toward its own color, and a dark tone squeezed them into the little room above L_FLOOR.  So below the
# middle skin every tone keeps the art's whole shading (SHADOW_SHADING: each pixel as far below the tone as it lay below
# the art's middle skin, in OKLab lightness), down to SHADOW_FLOOR; a tone with less room than that (Dark, Ebony) is
# squeezed into what it has, the order of light and dark kept.  The middle skin and the lit side are made exactly as
# before (SHADING, L_FLOOR), so every tone keeps its own lightness and its highlights.
SHADOW_SHADING, SHADOW_FLOOR = 1.0, 0.06
# A light tone whose lit skin the ceiling (L_CEIL) stops (Porcelain, a little Fair) cannot lift a cheek above its mouth as
# the art does, so its shadows go deeper by FEATURE_GIVE of what the lit side lost (the owner, 2026-12-07: a mouth as
# visible against the cheek as in the art).
FEATURE_GIVE = 0.6
# A head whose own middle skin lies HEAD_GAP or more above its row's (the row's other frames are mostly shaded neck,
# back of the head or a darker drawing) is shaded from its own middle, so its cheek is not pushed into the ceiling
# above its mouth (the owner, 2026-12-08: no head under the art's mouth contrast on Porcelain).  A head is a run of
# marked columns (HEAD_JOIN) with at least HEAD_MIN wholly marked pixels; every other head is made as before.
HEAD_GAP, HEAD_JOIN, HEAD_MIN = 0.06, 3, 15

# The lips on every tone (the owner, 2026-12-08: "Make sure the lips in porcelain are visible like the base skin
# tone!!! Across all skin tones!!!").  The lips stay out of the mark, but a head sheet's lips (lip_pixels: unmarked,
# red to pink, LIP_HUES in OKLCh degrees, at least LIP_C colorful, below LIP_LOW of the head's height, inside the
# face) keep their own hue and chroma (the same red or pink on every tone) and take the lightness a skin pixel that far
# below the middle skin takes on the tone (lip_piece: the features' whole shading).  So on every tone the lips stand
# off the cheek round them (the mark within two pixels) at least as far as on the art (OKLab distance); where sRGB has
# no room for the lip's color at that lightness the lip goes darker (LIP_STEPS down to SHADOW_FLOOR), and where even
# that is not enough (the darkest tones) lighter, at most as far above the toned cheek as it lies below the art's (a
# red lip lighter than Ebony's skin, as a pale cheek's is darker).  Alpha is kept.
LIP_HUES, LIP_C, LIP_LOW, LIP_STEPS = (330.0, 49.0), 0.06, 0.55, 16
LIP_EDGE, LIP_HIGH, LIP_SHARE, LIP_EYE_L, LIP_EYE_C, LIP_EYE_ROWS = 2, 0.3, 0.15, 0.75, 0.05, 4
LIP_LIGHT_FIRST, LIP_LIFT = 0.6, 0.05
# A warm lip (hue past LIP_WARM, up to LIP_HUES[1]) counts only where it stands off the cheek next to it (the mark
# within two pixels): LIP_STAND_L darker or LIP_STAND_C more colorful, and at least LIP_WARM_C colorful -- a warm
# cheek, blush or lash pixel does not.  A
# small mouth drawn inside the mark (at most LIP_PULL pixels, red, both darker and more colorful than its cheek, in
# the lower face, between the eyes' outer whites, with skin below it) is pulled out of it: a mouth is never skin.
LIP_WARM, LIP_WARM_C, LIP_STAND_L, LIP_STAND_C, LIP_PULL, LIP_EYE_TALL = 45.0, 0.1, 0.05, 0.03, 3, 3
# Where the head has an eye's white LIP_EYE_TALL rows tall: lips lie below its top, not within LIP_EYE_GAP rows under
# it (a glasses rim, a lower lid), and no farther out than LIP_REACH of the face's widest row past the eyes.
LIP_EYE_GAP, LIP_REACH = 1, 0.5
# A mouth's step must take it LIP_MARGIN past the art's distance (8-bit rounding and the cheek's own pixels move it).
LIP_MARGIN = 0.03
# Lips in groups more than LIP_NEAR pixels apart are not one mouth: the biggest group is.
LIP_NEAR = 3


# Porcelain's lightness is shaded like every other tone's (the owner tried Ebony's shading on 2026-12-04, then: "I
# like the before porcelain better").


def sheen_gain(L):
    """How much a tone of lightness L lifts its brightest skin: the same for every tone."""
    return SHEEN_MAX

# A New Home's cloth painted in the colours of skin, by (sex, body value): (near, also) -- a pixel within
# CLOTH_REACH of a `near` pixel that is also `also` is never skin.  Numbers only, no art.
VV1_CLOTH_RULES = {
    ("male", 0): (lambda h, s, v: s < 0.15 and v >= 0.85, lambda h, s, v: s < 0.40 and h >= 40),      # the white vest
    ("male", 1): (lambda h, s, v: (h <= 12 or h >= 340) and s >= 0.55, lambda h, s, v: h >= 44 and s < 0.50),  # stripes
}
MASK_ALPHA = 32             # a painted mask's pixel this opaque or more, and light, is skin
BABY_CELL = (3, 0)          # the held baby's column and row on carrying.png, every game
# ORANGE AND YELLOW THINGS ARE NOT SKIN (the owner, 2026-11-28: "be careful painting orange and yellow things"):
# a pixel the colour rule took whose OKLCh hue is orange through yellow and whose chroma is clearly above its own
# complexion's (the median chroma of the skin of its head row -- each head row is a head with its own complexion --
# or, on a body sheet, of the whole sheet: every body of a sheet has the same skin, and a row can be mostly cloth),
# by ORANGE_MARGIN or half that median, whichever is more.  Lit skin is only a little stronger and stays.  A row
# (heads) or sheet (bodies) where that would take more than ORANGE_MOST of the skin keeps it all: a face is never
# stripped.  The owner's own painting always wins (mask_for: `hand`).
ORANGE_HUES = (50.0, 110.0)
ORANGE_MARGIN = 0.03
ORANGE_MOST = 0.25


# ---- colour ------------------------------------------------------------------------------------------

def hsv(r: int, g: int, b: int):
    """(hue in degrees, saturation, value) of an 8-bit colour."""
    rf, gf, bf = r / 255, g / 255, b / 255
    mx = max(rf, gf, bf)
    d = mx - min(rf, gf, bf)
    if d > 0:
        if mx == rf:
            h = ((gf - bf) / d) % 6
        elif mx == gf:
            h = (bf - rf) / d + 2
        else:
            h = (rf - gf) / d + 4
    else:
        h = 0.0
    return h * 60, (d / mx if mx > 0 else 0.0), mx


_LINEAR = [c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in range(256)]


def lightness(r: int, g: int, b: int) -> float:
    """OKLab lightness of an 8-bit colour."""
    lr, lg, lb = _LINEAR[r], _LINEAR[g], _LINEAR[b]
    l_ = (0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb) ** (1 / 3)
    m_ = (0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb) ** (1 / 3)
    s_ = (0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb) ** (1 / 3)
    return 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_


def chroma(r: int, g: int, b: int) -> float:
    """OKLCh chroma of an 8-bit colour."""
    lr, lg, lb = _LINEAR[r], _LINEAR[g], _LINEAR[b]
    l_ = (0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb) ** (1 / 3)
    m_ = (0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb) ** (1 / 3)
    s_ = (0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb) ** (1 / 3)
    return math.hypot(1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
                      0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def hue_and_chroma(r: int, g: int, b: int):
    """OKLCh (hue in degrees 0..360, chroma) of an 8-bit colour."""
    lr, lg, lb = _LINEAR[r], _LINEAR[g], _LINEAR[b]
    l_ = (0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb) ** (1 / 3)
    m_ = (0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb) ** (1 / 3)
    s_ = (0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb) ** (1 / 3)
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return math.degrees(math.atan2(bb, a)) % 360, math.hypot(a, bb)


def _linear_rgb(L: float, c: float, cos_h: float, sin_h: float):
    a, b = c * cos_h, c * sin_h
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
            -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
            -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)


def _fits(L: float, c: float, cos_h: float, sin_h: float) -> bool:
    return all(-1e-4 <= v <= 1 + 1e-4 for v in _linear_rgb(L, c, cos_h, sin_h))


def oklch_to_rgb(L: float, c: float, hue: float, floor: float, toward: float):
    """The 8-bit sRGB colour of an OKLCh colour.  Outside sRGB it keeps its hue always; it gives up chroma
    first, never below `floor`, and where even that does not fit its lightness moves toward `toward`."""
    cos_h, sin_h = math.cos(math.radians(hue)), math.sin(math.radians(hue))
    floor = min(floor, c)
    if not _fits(L, floor, cos_h, sin_h):
        lo, hi = L, toward
        for _ in range(14):
            mid = (lo + hi) / 2
            if _fits(mid, floor, cos_h, sin_h):
                hi = mid
            else:
                lo = mid
        L = hi
    if not _fits(L, c, cos_h, sin_h):
        lo, hi = floor, c
        for _ in range(14):
            mid = (lo + hi) / 2
            if _fits(L, mid, cos_h, sin_h):
                lo = mid
            else:
                hi = mid
        c = lo
    out = []
    for v in _linear_rgb(L, c, cos_h, sin_h):
        v = min(max(v, 0.0), 1.0)
        v = v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
        out.append(int(round(v * 255)))         # round half to even, as the development tool rounds
    return tuple(out)


# ---- the skin mask -----------------------------------------------------------------------------------

def _in_box(h, s, v, box, cap=None):
    return box[0] <= h <= box[1] and box[2] <= s <= (box[3] if cap is None else cap) and v >= box[4]


def _seed(px, hsv_of, cap, floor):
    r, g, b, a = px
    if a == 0 or not (r >= g >= b):
        return False
    h, s, v = hsv_of
    return ((_in_box(h, s, v, CORE, cap) or _in_box(h, s, v, HIGHLIGHT)) and s >= floor) or _in_box(h, s, v, SHADOW)


def _median(values):
    values = sorted(values)
    n = len(values)
    return values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2


def _neighbours(i, w, h):
    """The up to eight pixels round pixel number i."""
    x, y = i % w, i // w
    for dy in (-1, 0, 1):
        yy = y + dy
        if 0 <= yy < h:
            for dx in (-1, 0, 1):
                xx = x + dx
                if (dx or dy) and 0 <= xx < w:
                    yield yy * w + xx


def _dilate(pixels: set, w, h, steps=1, within=None):
    """`pixels` grown `steps` times by one pixel in the eight directions (`within`: only these rows)."""
    out = set(pixels)
    edge = pixels
    for _ in range(steps):
        new = set()
        for i in edge:
            for j in _neighbours(i, w, h):
                if j not in out and (within is None or within[0] <= j // w < within[1]):
                    new.add(j)
        out |= new
        edge = new
    return out


def _blobs(pixels: set, w, h):
    """The 8-connected groups of `pixels`."""
    left, groups = set(pixels), []
    while left:
        start = left.pop()
        group, stack = [start], [start]
        while stack:
            for j in _neighbours(stack.pop(), w, h):
                if j in left:
                    left.discard(j)
                    group.append(j)
                    stack.append(j)
        groups.append(group)
    return groups


def skin_mask(sheet, heads: bool, cell=(40, 65), front=5, cloth=None, hand=None):
    """The skin pixels of `sheet`, as a set of pixel numbers.  `heads`: a sheet of heads (else bodies).
    `cell`: the cell size.  `front`: a head sheet's front-facing column, whose cheeks give a row's reference
    skin (None: the whole row).  `cloth`: {row: (near, also)} cloth rules.  `hand`: the owner's hand-made
    mask for the sheet, a set of pixel numbers -- on heads it says where skin may be (everything but hair),
    on bodies it adds to the rule (The Lost Children)."""
    w, h, px = sheet
    cw, ch = cell
    opaque = [i for i, p in enumerate(px) if p[3] > 0]
    hsv_of = {i: hsv(*px[i][:3]) for i in opaque}
    rows = h // ch
    m: set[int] = set()
    floor = HIGHLIGHT[2] if heads else BODY_FLOOR
    by_row = [[] for _ in range(rows + 1)]
    for i in opaque:
        by_row[min(i // w // ch, rows)].append(i)
    for row in range(rows):
        if heads and front is not None:
            y0, y1 = row * ch + ch * 15 // 65, row * ch + ch * 22 // 65
            x0, x1 = front * cw + cw * 14 // 40, front * cw + cw * 27 // 40
            ref = [i for i in by_row[row] if y0 <= i // w < y1 and x0 <= i % w < x1]
        else:
            ref = by_row[row]
        sats = [hsv_of[i][1] for i in ref if _seed(px[i], hsv_of[i], CORE[3], CORE[2])]
        cap = min(max(_median(sats) + CAP_MARGIN, CAP_MIN), CAP_MAX) if sats else CORE[3]
        m.update(i for i in by_row[row] if _seed(px[i], hsv_of[i], cap, floor))
    never: set[int] = set()
    for row, (near, also) in (cloth or {}).items():
        if 0 <= row < rows:
            beside = _dilate({i for i in by_row[row] if near(*hsv_of[i])}, w, h, CLOTH_REACH,
                             (row * ch, (row + 1) * ch))
            never.update(i for i in beside if i in hsv_of and also(*hsv_of[i]))
    m -= never
    outside = None
    if not heads:
        outside = _dilate({i for i, p in enumerate(px) if p[3] < 128}, w, h, EDGE_REACH)
    kept: set[int] = set()
    for group in _blobs(m, w, h):
        if len(group) >= MIN_BLOB and (outside is None or any(i in outside for i in group)):
            kept.update(group)
    m = kept

    def warm_order(i):
        r, g, b, _ = px[i]
        return r >= g >= b

    def warm_edge(i):
        hh, s, v = hsv_of[i]
        return warm_order(i) and 18 <= hh <= 50 and s <= 0.80 and v >= 0.60 and (heads or s >= BODY_FLOOR)

    def attaches(i):
        hh, s, v = hsv_of[i]
        r, _, b, _ = px[i]
        sheen = warm_order(i) and r - b >= 12 and 0.04 <= s <= 0.45 and v >= 0.85
        # a blush is pink: a neutral white or grey (an eye's white, teeth) is not one
        blush = (hh >= 340 or hh <= 10) and BLUSH_FLOOR <= s <= 0.45 and v >= 0.60
        return sheen or blush

    m |= {i for i in _dilate(m, w, h) - m if i in hsv_of and i not in never and warm_edge(i)}
    attach = {i for i in opaque if i not in m and i not in never and attaches(i)}
    small: set[int] = set()
    for group in _blobs(attach, w, h):
        if len(group) <= MAX_SHEEN:
            small.update(group)
    for _ in range(GROW):
        m |= {i for i in _dilate(m, w, h) - m if i in small}
    for _ in range(2):
        more = set()
        for i in _dilate(m, w, h) - m:
            if i not in hsv_of or i in never:
                continue
            hh, s, v = hsv_of[i]
            r, _, b, _ = px[i]
            if (hh <= 12 or hh >= 340) and s >= 0.50:           # lips
                continue
            around = sum(1 for j in _neighbours(i, w, h) if j in m)
            warm = warm_order(i) and r - b >= 12 and v >= 0.45 and (hh <= 50 or hh >= 340)
            glint = s >= 0.15 and v >= 0.85 and 20 <= hh <= 75
            if (warm and around >= 5) or (glint and around >= 6):
                more.add(i)
        m |= more
    for _ in range(ALIKE_STEPS):
        more = alike(sheet, m, hsv_of) - never
        if not more:
            break
        m |= more
    m -= orange_out(sheet, m, heads, ch)
    if hand is not None:
        if heads:
            lit = {i for i in opaque if hsv_of[i][2] >= 0.45 and 12 <= hsv_of[i][0] <= 78 and hsv_of[i][1] >= 0.08}
            m = (m | lit) & hand
        else:
            m = m | hand
    return {i for i in m if px[i][3] > 0}


def orange_out(sheet, m: set, heads: bool, cell_h=65) -> set:
    """The pixels of the mask `m` that are orange or yellow things, not skin (ORANGE_HUES above): only ever a
    part of `m`."""
    w, h, px = sheet
    groups = {}
    for i in m:
        groups.setdefault(i // w // cell_h if heads else 0, []).append(i)
    out = set()
    for members in groups.values():
        hc = {i: hue_and_chroma(*px[i][:3]) for i in members}
        middle = _median([c for _, c in hc.values()])
        limit = middle + max(ORANGE_MARGIN, 0.5 * middle)
        taken = {i for i, (hue, c) in hc.items() if ORANGE_HUES[0] <= hue <= ORANGE_HUES[1] and c > limit}
        if len(taken) <= ORANGE_MOST * len(members):
            out |= taken
    return out


def alike(sheet, m: set, hsv_of=None) -> set:
    """The pixels beside the mask `m` that are skin by their neighbours: opaque, warm, and of nearly the
    hue, saturation and value of the mask pixels touching them (at least two)."""
    w, h, px = sheet
    out = set()
    for i in _dilate(m, w, h) - m:
        r, g, b, a = px[i]
        if a == 0 or not (r >= g >= b):
            continue
        hh, s, v = hsv_of[i] if hsv_of is not None else hsv(r, g, b)
        if v < 0.40:
            continue
        near = [j for j in _neighbours(i, w, h) if j in m]
        if len(near) < 2:
            continue
        hm = sm = vm = 0.0
        for j in near:
            jh, js, jv = hsv_of[j] if hsv_of is not None else hsv(*px[j][:3])
            hm += jh
            sm += js
            vm += jv
        hm, sm, vm = hm / len(near), sm / len(near), vm / len(near)
        if abs(hh - hm) <= ALIKE_HUE and abs(s - sm) <= ALIKE_SAT and vm - ALIKE_DARKER <= v <= vm + ALIKE_LIGHTER:
            out.add(i)
    return out


def baby_mask(sheet, cell) -> set:
    """The held baby's skin: the warm, lit pixels of its one cell of the carried-things sheet."""
    w, _, px = sheet
    cw, ch = cell
    out = set()
    for y in range(BABY_CELL[1] * ch, (BABY_CELL[1] + 1) * ch):
        for x in range(BABY_CELL[0] * cw, (BABY_CELL[0] + 1) * cw):
            r, g, b, a = px[y * w + x]
            if a == 255 and r >= g >= b:
                hh, s, v = hsv(r, g, b)
                if 20 <= hh <= 62 and s >= 0.18 and v >= 0.60:
                    out.add(y * w + x)
    return out


# ---- replace -----------------------------------------------------------------------------------------

def _percentile(ordered, q):
    """The q-th percentile of an ordered list, between neighbours in a straight line."""
    at = (len(ordered) - 1) * q / 100
    lo = int(math.floor(at))
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (at - lo)


def tone_scales(L, down, up, floor=None, give=None):
    """How much of the art's shading below and above a row's middle skin a tone of lightness L keeps: 1, or
    less where the floor (L_FLOOR, or `floor`) or the ceiling is in the way -- and then a little more on the other
    side."""
    floor = L_FLOOR if floor is None else floor
    give = GIVE if give is None else give
    s_down = max(min(1.0, (L - floor) / max(down, 1e-6)), 0.0)
    s_up = max(min(1.0, (L_CEIL - L) / max(up, 1e-6)), 0.0)
    more_up = min(1 + give * (1 - s_down), (L_CEIL - L) / max(up, 1e-6))
    more_down = min(1 + give * (1 - s_up), (L - floor) / max(down, 1e-6))
    return (more_down if s_up < 1 else s_down), (more_up if s_down < 1 else s_up)


def shade(offset, tone, down, up):
    """The 8-bit colour of tone `tone` (a vv_skin_tones.TONE_TABLE row) at lightness `offset` from a row's
    middle skin, the row's skin reaching `down` below and `up` above it.  Below the middle the art's whole shading
    is kept down to SHADOW_FLOOR (the facial features); the middle and the lit side as before."""
    _name, _hex, L, c, hue = tone
    lit = min(max(offset / max(up, 1e-6), 0.0), 1.0) ** SHEEN_POWER
    _s, s_up = tone_scales(L, down * SHADING, up * SHADING)         # the lit side exactly as before
    offset, down, up = offset * (SHADOW_SHADING if offset < 0 else SHADING), down * SHADOW_SHADING, up * SHADING
    s_down, _s = tone_scales(L, down, up + sheen_gain(L), SHADOW_FLOOR, FEATURE_GIVE)
    out_L = min(max(L + (offset * s_down if offset < 0 else offset * s_up) + lit * sheen_gain(L), SHADOW_FLOOR),
                L_CEIL)
    if out_L > L:
        out_L = L + LIT_KEEP.get(_name, 1.0) * (out_L - L)
        if _name in LIT_CAP:
            out_L = L + LIT_CAP[_name] * math.tanh((out_L - L) / LIT_CAP[_name])
    depth = min(max(-offset / max(down, 1e-6), 0.0), 1.0)
    if _name in SHADOW_TINT and depth > 0:
        _tl, tint_c, tint_h = vv_skin_tones._oklch(SHADOW_TINT[_name])
        c = c + (tint_c - c) * depth
        hue = hue + ((tint_h - hue + 180) % 360 - 180) * depth
    return oklch_to_rgb(out_L, c * (1 + SHADOW_CHROMA * depth) * (1 + SHEEN_CHROMA * lit), hue,
                        CHROMA_FLOOR * c * min(1.0, out_L / L), L)


def _heads(members, w):
    """The marked pixels of one sheet row split into its heads: runs of marked columns with at most HEAD_JOIN - 1
    unmarked columns between them (a frame's head is apart from the next one's)."""
    by_x: dict[int, list[int]] = {}
    for i in members:
        by_x.setdefault(i % w, []).append(i)
    heads, run, last = [], [], None
    for x in sorted(by_x):
        if last is not None and x - last > HEAD_JOIN:
            heads.append(run)
            run = []
        run += by_x[x]
        last = x
    if run:
        heads.append(run)
    return heads


def _oklab(rgb):
    """OKLab (L, a, b) of an 8-bit colour."""
    hue, c = hue_and_chroma(*rgb)
    return lightness(*rgb), c * math.cos(math.radians(hue)), c * math.sin(math.radians(hue))


def _lip_red(p):
    hue, c = hue_and_chroma(*p[:3])
    return p[3] != 0 and c >= LIP_C and (hue >= LIP_HUES[0] or hue <= LIP_HUES[1])


def _lip_warm(p):
    return hue_and_chroma(*p[:3])[0] > LIP_WARM and hue_and_chroma(*p[:3])[0] < LIP_HUES[0]


def lip_pixels(px, w, head, marked):
    """The lips of one head (`head`: its marked pixel numbers; `marked`: the sheet's): unmarked, opaque, red to pink
    (LIP_HUES) and colorful (LIP_C), over the chin (the mark below them in their column), and inside the face (the mark
    left and right of them in their row) -- or, in a head with none of those (a profile, its mouth on the face's
    edge), the mark on one side within LIP_EDGE pixels.  A piece of them (8-connected) is the lips if it reaches below
    LIP_LOW of the head's height, or if an eye (an unmarked white, LIP_EYE_L light and under LIP_EYE_C colorful, beside
    a dark pupil, inside the face) lies above it (a face looking up has its mouth high in the head).  A warm one (hue
    past LIP_WARM) must stand off its cheek; a piece beside a tall eye white not reaching below it is the eye's
    outline; and a small mouth drawn inside the mark is pulled out of it (LIP_PULL).  See
    docs/skin-tones/tone-rules-2026-12-04.md, "Lips on every tone"."""
    rows: dict[int, list[int]] = {}
    lowest: dict[int, int] = {}
    for i in head:
        y, x = divmod(i, w)
        rows.setdefault(y, []).append(x)
        lowest[x] = max(lowest.get(x, y), y)
    top, bottom = min(rows), max(rows)
    span = {y: (min(xs), max(xs)) for y, xs in rows.items()}
    own = set(head)

    def stands_off(i, both=False):
        # against the cheek next to it (the head's mark within two pixels): darker or more colorful (both: and)
        ring = [j for dy in range(-2, 3) for dx in range(-2, 3) for j in [i + dy * w + dx]
                if j != i and j in own and abs(j % w - i % w) <= 2]
        if not ring:
            return False
        dark = lightness(*px[i][:3]) <= _median([lightness(*px[j][:3]) for j in ring]) - LIP_STAND_L
        red = chroma(*px[i][:3]) >= _median([chroma(*px[j][:3]) for j in ring]) + LIP_STAND_C
        return (dark and red) if both else (dark or red)

    inside, edge = set(), set()
    for y, (lo, hi) in span.items():
        for x in range(max(0, lo - LIP_EDGE), min(w, hi + LIP_EDGE + 1)):
            i = y * w + x
            if i in marked or px[i][3] == 0 or lowest.get(x, -1) <= y or not _lip_red(px[i]):
                continue
            if _lip_warm(px[i]) and (chroma(*px[i][:3]) < LIP_WARM_C or not stands_off(i)):
                continue
            (inside if lo < x < hi else edge).add(i)

    def over_an_eye(piece):
        # a brow (or a pink brow mark) sits over an eye: an unmarked white just below it, inside the face (the mark
        # under it; a light rim under the chin is not an eye)
        for i in piece:
            for k in range(1, LIP_EYE_ROWS + 1):
                for d in (-1, 0, 1):
                    j = i + k * w + d
                    if j < len(px) and j not in marked and px[j][3] and lowest.get(j % w, -1) > j // w \
                            and lightness(*px[j][:3]) >= LIP_EYE_L and chroma(*px[j][:3]) < LIP_EYE_C:
                        return True
        return False

    def alone(piece):
        # a mouth is a small red piece; one that runs on into a wide red (hair) is not
        seen, todo = set(piece), list(piece)
        while todo:
            i = todo.pop()
            for d in (-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1):
                j = i + d
                if 0 <= j < len(px) and j not in seen and j not in marked and _lip_red(px[j]):
                    seen.add(j)
                    todo.append(j)
                    if len(seen) > LIP_SHARE * len(head):
                        return False
        return True

    # the eyes: unmarked whites inside the face
    eyes = [i for y, (lo, hi) in span.items() for i in range(y * w + lo + 1, y * w + hi)
            if i not in marked and px[i][3] and lowest.get(i % w, -1) > y
            and lightness(*px[i][:3]) >= LIP_EYE_L and chroma(*px[i][:3]) < LIP_EYE_C]
    # an eye's white is LIP_EYE_TALL rows tall or more (teeth are not); a piece beside one (within LIP_EDGE columns)
    # that does not reach below it is the eye's outline
    tall = []
    for piece in _pieces(set(eyes), w):
        ys = [i // w for i in piece]
        if max(ys) - min(ys) + 1 >= LIP_EYE_TALL:
            tall.append((min(ys), max(ys), min(i % w for i in piece), max(i % w for i in piece)))
    tall_white = {i for piece in _pieces(set(eyes), w) for i in piece
                  if any(t0 <= i // w <= t1 and x0 <= i % w <= x1 for t0, t1, x0, x1 in tall)}
    reach = LIP_REACH * max(hi - lo + 1 for lo, hi in span.values())

    def by_an_eye(piece, low):
        if not tall:
            return False
        # an eye's outline: beside a tall white (LIP_EDGE columns), not reaching below it
        if any(low <= ey1 and any(x0 - LIP_EDGE <= i % w <= x1 + LIP_EDGE for i in piece) for _t, ey1, x0, x1 in tall):
            return True
        # a glasses rim (or a lower lid) right under an eye's white: one within LIP_EYE_GAP rows over it
        if any(i - k * w + d in tall_white for i in piece for k in range(1, LIP_EYE_GAP + 1) for d in (-1, 0, 1)):
            return True
        # LIP_REACH: lips lie under the eyes, no farther out than LIP_REACH of the face's width past them (red hair past
        # the ear is not a mouth)
        ex0, ex1 = min(t[2] for t in tall), max(t[3] for t in tall)
        return low <= min(t[0] for t in tall) or not any(ex0 - reach <= i % w <= ex1 + reach for i in piece)

    found = set()
    for pool in (inside, edge):
        out, high = [], []
        pieces = _pieces(pool, w)
        lowest_piece = max((max(i // w for i in piece) for piece in pieces), default=None)
        for piece in pieces:
            low = max(i // w for i in piece)
            if over_an_eye(piece) or not alone(piece) or by_an_eye(piece, low):
                continue
            if pool is inside and low >= top + LIP_LOW * (bottom - top):
                out += piece
            elif (pool is inside or low == lowest_piece) and low >= top + LIP_HIGH * (bottom - top):
                high.append(piece)
        out = out + [i for piece in high for i in piece]       # high in the face: a face looking up
        if out:
            # and the mouth's corner where it runs on past the face's edge
            for piece in _pieces(inside | edge, w):
                if not piece.isdisjoint(out):
                    out = set(out) | (piece & edge)
            # one mouth: where the lips found lie in groups more than LIP_NEAR apart (an eye's outline, a collar), the
            # group with the most pixels (then the lowest, then the first) is the mouth
            groups = _groups(set(out), w, LIP_NEAR)
            found = max(groups, key=lambda g: (len(g), max(i // w for i in g), -min(g)))
            break
    # a small mouth drawn inside the mark: below the eyes, between their outer whites, in the lower face
    if eyes:
        ey1 = max(i // w for i in eyes)
        ex0, ex1 = min(i % w for i in eyes), max(i % w for i in eyes)
        pull = {i for i in own if ey1 < i // w and ex0 <= i % w <= ex1 and lowest[i % w] > i // w
                and i // w >= top + LIP_LOW * (bottom - top) and _lip_red(px[i]) and not _lip_warm(px[i])
                and stands_off(i, both=True)}
        near = {i + d for i in found for d in (-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1)}
        pieces = [p for p in _pieces(pull, w) if len(p) <= LIP_PULL]
        if found:
            found |= {i for p in pieces if not p.isdisjoint(near) for i in p}
        elif pieces:
            # the one nearest the eyes' middle, the lowest of those
            mid = (ex0 + ex1) / 2
            found = set(min(pieces, key=lambda p: (min(abs(i % w - mid) for i in p), -max(i // w for i in p))))
    return sorted(found)


def _groups(pixels: set, w, near):
    """pixels split into groups: two pixels at most 
ear apart across and down are in the same group."""
    pool, out = set(pixels), []
    while pool:
        group, todo = set(), [pool.pop()]
        while todo:
            i = todo.pop()
            group.add(i)
            y, x = divmod(i, w)
            for j in [j for j in pool if abs(j // w - y) <= near and abs(j % w - x) <= near]:
                pool.discard(j)
                todo.append(j)
        out.append(group)
    return out


def _pieces(pixels: set, w):
    """`pixels` (pixel numbers in a sheet `w` wide) split into 8-connected pieces."""
    pool, out = set(pixels), []
    while pool:
        piece, todo = set(), [pool.pop()]
        while todo:
            i = todo.pop()
            piece.add(i)
            for d in (-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1):
                if i + d in pool:
                    pool.discard(i + d)
                    todo.append(i + d)
        out.append(piece)
    return out


def _lip_steps(shaded, top, cheek_L, gap=0.0):
    """The lightnesses a lip tries, in order.  On a light tone (the toned cheek at least LIP_LIGHT_FIRST): its shaded
    one, then darker in LIP_STEPS down to SHADOW_FLOOR, then lighter in 2 x LIP_STEPS up to `top`.  On a darker tone:
    lighter first -- from its shaded one, but at least the art's lip-to-cheek lightness gap (and LIP_LIFT) over the
    toned cheek, up to `top` in 2 x LIP_STEPS (a
    red lip lighter and more colorful than dark skin, as the art's reads on its cheek) -- and only then darker."""
    darker = [shaded + (SHADOW_FLOOR - shaded) * k / LIP_STEPS for k in range(LIP_STEPS + 1)] \
        if shaded > SHADOW_FLOOR else [shaded]
    if cheek_L >= LIP_LIGHT_FIRST:
        out = darker
        if top > shaded:
            out += [shaded + (top - shaded) * k / (2 * LIP_STEPS) for k in range(1, 2 * LIP_STEPS + 1)]
        return out
    start = min(max(shaded, cheek_L + max(LIP_LIFT, gap)), top)
    lighter = [start + (top - start) * k / (2 * LIP_STEPS) for k in range(2 * LIP_STEPS + 1)]
    return lighter + darker


def lip_piece(rgbs, centre, cheek, toned, tone, down, up):
    """The colours of one piece of lips (8-connected), as one: a mouth is one coherent red with the art's shading in
    it, never a speckle of dark and light steps.  Its middle pixel (the median lightness, the first of equals in sheet
    order) walks the steps (_lip_steps from its own shaded lightness and gap, `top` raised by how far the piece's
    darkest pixel lies under the middle one); at each step every pixel
    keeps its own hue and chroma and its own lightness offset from the middle one on the art, and the first step at
    which the piece's mean OKLab distance from the toned cheek reaches the art's mean distance (and LIP_MARGIN more) wins (else the
    farthest)."""
    labs = [_oklab(rgb) for rgb in rgbs]
    lch = [hue_and_chroma(*rgb) for rgb in rgbs]
    ref_L = sorted(lab[0] for lab in labs)[len(labs) // 2]
    target = sum(math.dist(lab, cheek) for lab in labs) / len(labs)
    gap = abs(ref_L - cheek[0])
    shaded = lightness(*shade(ref_L - centre, tone, down, up))
    # room for the whole piece: its pixels darker than the middle one lie that much under it
    top = min(toned[0] + max(gap, target * (1 + LIP_MARGIN)) + ref_L - min(lab[0] for lab in labs), L_CEIL)
    best, best_d = None, -1.0
    for out_L in _lip_steps(shaded, top, toned[0], gap):
        made = []
        for lab, (hue, c) in zip(labs, lch):
            L = min(max(out_L + lab[0] - ref_L, 0.0), L_CEIL)
            made.append(oklch_to_rgb(L, c, hue, 0.0, L))
        d = sum(math.dist(_oklab(m), toned) for m in made) / len(made)
        if d >= target * (1 + LIP_MARGIN):
            return made
        if d > best_d:
            best, best_d = made, d
    return best

def recolour(sheet, mask: set, tone, cell_h=65, weights=None, lips=False):
    """The sheet's pixels with every skin pixel's colour replaced by the tone; alpha and every other pixel
    exactly as they were -- but with `lips` (a head sheet) each head's lips (lip_pixels) are shaded onto the tone in
    their own color (lip_piece).  Returns a new list of (r, g, b, a).

    `weights` ({pixel: 1..254}, the owner's soft-edged "Paths" cuts, 2026-11-30): a pixel listed there gets only
    that share of the tone over the game's own colour (weight/255), as the GIMP workbench shows a part-painted
    pixel; a pixel of `mask` not listed is wholly toned.  The row's shading is measured on its wholly or mostly
    painted pixels only, so a soft edge does not move it."""
    w, h, px = sheet
    weights = weights or {}
    out = list(px)
    rows: dict[int, list[int]] = {}
    for i in mask:
        rows.setdefault(i // w // cell_h, []).append(i)
    for members in rows.values():
        light = {}
        for i in members:
            rgb = px[i][:3]
            if rgb not in light:
                light[rgb] = lightness(*rgb)
        solid = [i for i in members if weights.get(i, 255) >= 128] or members
        ordered = sorted(light[px[i][:3]] for i in solid)
        lo, mid, hi = (_percentile(ordered, q) for q in (2, 50, 98))
        made = {rgb: shade(L - mid, tone, mid - lo, hi - mid) for rgb, L in light.items()}
        lifted = {}
        mouths = []
        solid_set = set(solid)
        for head in _heads(members, w):
            mine = [light[px[i][:3]] for i in head if i in solid_set]
            if len(mine) < HEAD_MIN:
                continue
            own = _percentile(sorted(mine), 50)
            centre = mid
            if own - mid >= HEAD_GAP:
                centre = own
                cache = {}
                for i in head:
                    rgb = px[i][:3]
                    if rgb not in cache:
                        cache[rgb] = shade(light[rgb] - own, tone, mid - lo, hi - mid)
                    lifted[i] = cache[rgb]
            if lips:
                mouth = lip_pixels(px, w, head, mask)
                if mouth:
                    mouths.append((mouth, centre))
        for i in members:
            toned = lifted.get(i) or made[px[i][:3]]
            share = weights.get(i, 255)
            if share < 255:
                toned = tuple(int(round((t * share + o * (255 - share)) / 255)) for t, o in zip(toned, px[i][:3]))
            out[i] = toned + (px[i][3],)
        for mouth, centre in mouths:
            mouth = set(mouth)
            for piece in _pieces(mouth, w):
                # the cheek round each piece of the lips: the mark within two pixels of it (a mouth pulled out of
                # the mark is not its own cheek)
                ring = {j for i in piece for dy in range(-2, 3) for dx in range(-2, 3) for j in [i + dy * w + dx]
                        if j in mask and j not in mouth}
                if not ring:
                    continue
                cheek = [_oklab(px[j][:3]) for j in ring]
                toned = [_oklab(out[j][:3]) for j in ring]
                cheek = tuple(_median([v[k] for v in cheek]) for k in range(3))
                toned = tuple(_median([v[k] for v in toned]) for k in range(3))
                for i, made in zip(sorted(piece), lip_piece([px[i][:3] for i in sorted(piece)], centre, cheek, toned,
                                                            tone, mid - lo, hi - mid)):
                    out[i] = made + (px[i][3],)
    return out


# ---- a game's sheets ---------------------------------------------------------------------------------

def sheets_of(game: int):
    """Every sheet of `game` (1..5) skin shows on: dicts of name, kind ("heads", "bodies" or "baby"), cell,
    front (a head sheet's front-facing column, or None), sex and first (the body value of its first row)."""
    out = []

    def add(name, kind, cell=(40, 65), front=None, sex=None, first=0):
        out.append({"name": name, "kind": kind, "cell": cell, "front": front, "sex": sex, "first": first})

    thirds = (0, 1) if game == 1 else (0, 1, 2)
    for sex in ("male", "female"):
        if game == 1:
            add(f"{sex}_heads.png", "heads", front=5, sex=sex)
            # Grey Hair at 55's grey heads (native/vv1_grey_hair: shipped into Images before these are made;
            # skipped when that patch is not in the game).  The DLL draws their copy for a grey villager.
            add(f"vvfp_grey_{sex}_heads.png", "heads", front=5, sex=sex)
        elif game in (2, 3):
            add(f"{sex}_heads.png", "heads", front=5, sex=sex)
            add(f"{sex}_heads_old.png", "heads", front=5, sex=sex)
        else:
            add(f"{sex}_heads00.png", "heads", front=5, sex=sex)
            add(f"{sex}_heads10.png", "heads", front=5, sex=sex)
        for across in (0, 1):
            for down in thirds:
                add(f"{sex}_bodies{across}{down}.png", "bodies", sex=sex, first=10 * down)
        for down in thirds:
            add(f"{sex}_actions0{down}.png", "bodies", sex=sex, first=10 * down)
    add("carrying.png", "baby", cell=(40, 25 if game in (1, 2) else 40))
    if game in (4, 5):
        add("BigHeads00.png", "heads", cell=(80, 100))
        add("BigHeads10.png", "heads", cell=(80, 100))
        add("BigBodies.png", "bodies", cell=(80, 130))
    return out


def mask_for(game: int, spec: dict, sheet, hand=None) -> set:
    """The skin mask of one of sheets_of(game)'s sheets."""
    if spec["kind"] == "baby":
        return baby_mask(sheet, spec["cell"])
    cloth = None
    if game == 1 and spec["kind"] == "bodies" and spec["sex"]:
        rows = sheet[1] // spec["cell"][1]
        cloth = {body - spec["first"]: rule for (sex, body), rule in VV1_CLOTH_RULES.items()
                 if sex == spec["sex"] and 0 <= body - spec["first"] < rows}
    return skin_mask(sheet, spec["kind"] == "heads", spec["cell"], spec["front"], cloth, hand)


def installed_name(tone: int, name: str) -> str:
    """A tone's sheet as "VVFP Skin Tones.dll" looks for it in a game's Images folder."""
    return f"vvfp_skin_{tone:02d}_{name}"


def tone_sheet(game: int, spec: dict, sheet, tone: int, mask: set | None = None):
    """The pixels of tone `tone`'s (1..TONE_COUNT) copy of a sheet."""
    if mask is None:
        mask = mask_for(game, spec, sheet)
    return recolour(sheet, mask, vv_skin_tones.TONE_TABLE[tone - 1], spec["cell"][1],
                    lips=spec["kind"] == "heads")


def spec_named(game: int, name: str) -> dict | None:
    """The one of sheets_of(game)'s sheets called `name` (any letter case), or None: a sheet skin never shows on."""
    wanted = str(name).casefold()
    return next((s for s in sheets_of(game) if s["name"].casefold() == wanted), None)


def painted_mask(layer, own) -> set:
    """The skin the owner's mask.png marks: `layer` and `own` are the same pixels (r, g, b, a) of the mask layer
    and of the sheet (the whole sheet, or any run of its rows); returns their numbers in that run.  A pixel is
    skin where the layer is light and opaque enough and the sprite is not clear."""
    return {i for i, (r, g, b, a) in enumerate(layer) if a >= MASK_ALPHA and max(r, g, b) > 127 and own[i][3] > 0}


def painted_skin(layer, own):
    """(skin, soft) of a tone's own skin_NN.png over the same pixels of the sheet (see painted_mask): every pixel
    the layer marks where the sprite is not clear, and {pixel: share 1..254} of the part-painted ones -- the layer's
    alpha against the sprite's own (a colour layer is built with the sprite's alpha, so its faint outline is wholly
    skin): the owner's cuts have soft edges."""
    skin, soft = set(), {}
    for i, (_r, _g, _b, a) in enumerate(layer):
        mine = own[i][3]
        if a > 0 and mine > 0:
            skin.add(i)
            share = min(255, (a * 255 + mine - 1) // mine)
            if share < 255:
                soft[i] = share
    return skin, soft


# ---- the files -----------------------------------------------------------------------------------------

def _find(folder: Path, name: str):
    wanted = name.lower()
    for path in folder.iterdir():
        if path.name.lower() == wanted:
            return path
    return None


def _edit(edits, stem: str, leaf: str):
    for folder in edits:
        path = Path(folder) / stem / leaf
        if path.is_file():
            return path
    return None


def read_rgba(path) -> tuple:
    """(width, height, [(r, g, b, a), ...]) of a PNG, rows top to bottom, by the patcher's own pure-Python PNG reader
    (vv_picture_image): players need no extra package (Codex, PR #900)."""
    import vv_picture_image
    image = vv_picture_image.decode_png(Path(path).read_bytes())
    data = image.data
    return image.width, image.height, [tuple(data[i:i + 4]) for i in range(0, len(data), 4)]


def write_rgba(path, width: int, height: int, pixels) -> None:
    """Write RGBA pixels as a PNG with the patcher's own encoder (no extra package)."""
    import itertools
    import vv_picture_image
    data = bytearray(itertools.chain.from_iterable(pixels))
    Path(path).write_bytes(vv_picture_image.Image(width, height, data).to_png())


def write_tone_sheets(game: int, images: Path, out: Path, edits=None, tones=None, report=None,
                      names=None) -> list[str]:
    """Every tone's copy of every sheet of `game`, made from the pictures in `images` (the player's own
    game) and written to `out` under the names "VVFP Skin Tones.dll" looks for.  `edits`: folders of the
    owner's marking, the first that has a file winning (default: the shipped OWNER_EDITS of the game) -- a
    sheet's skin_NN.png there is where tone NN has skin on it (white where the owner painted that tone's
    colour layer), and its mask.png the skin of every tone that has none of its own.  Only WHERE the skin
    is comes from the owner: the colours and the shading are always made here, from the player's own
    picture.  A sheet the game does not have is skipped.  Nothing in `images` is
    changed (unless `out` is `images`, where only the new names are written).  `names`: only these sheets (any
    letter case; default every one).  Returns the names written."""
    images, out = Path(images), Path(out)
    if edits is None:
        edits = [OWNER_EDITS / f"vv{game}"]
    tones = list(tones or range(1, vv_skin_tones.TONE_COUNT + 1))
    only = None if names is None else {str(n).casefold() for n in names}
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for spec in sheets_of(game):
        if only is not None and spec["name"].casefold() not in only:
            continue
        source = _find(images, spec["name"])
        if source is None:
            continue
        stem = Path(spec["name"]).stem
        sheet = read_rgba(source)
        mask = None
        mask_layer = _edit(edits, stem, "mask.png")
        if mask_layer is not None:
            layer = read_rgba(mask_layer)
            if layer[:2] == sheet[:2]:
                mask = painted_mask(layer[2], sheet[2])
        for tone in tones:
            painted = _edit(edits, stem, f"skin_{tone:02d}.png")
            skin, soft = None, None
            if painted is not None:
                layer = read_rgba(painted)
                if layer[:2] == sheet[:2]:
                    skin, soft = painted_skin(layer[2], sheet[2])
            if skin is None:
                if mask is None:
                    mask = mask_for(game, spec, sheet)
                skin = mask
            pixels = recolour(sheet, skin, vv_skin_tones.TONE_TABLE[tone - 1], spec["cell"][1], soft,
                              lips=spec["kind"] == "heads")
            name = installed_name(tone, spec["name"])
            write_rgba(out / name, sheet[0], sheet[1], pixels)
            written.append(name)
        if report is not None:
            report(spec["name"])
    return written


# ---- HD Art's skin data (the LDW Ultimate HD Remaster, approach 2) ---------------------------------------------
# Not one 4x copy per tone (the coordinator, 2026-12-10: the picture kit may tone 4x art on the GPU with a mask and
# a tone table, so every 4x sheet stays resident once): per sheet, the skin mask (each 1x pixel's share of the tone,
# 0..255, soft cuts and VV4's bald-crown shares included) and, per tone, a per-cell table of the game's colour ->
# the toned colour (at a whole share).  The renderer that reads them is the kit's to come; nothing installs these.

def hd_sheet(name: str) -> str:
    """The kit's <sheet> of a sheet: its 4x art file's name without ".png" (the listing key's last part, lower case,
    the game's extension kept: "male_heads.png" for Images\\Male_Heads.png, whose art is images\\male_heads.png.png)."""
    return name.replace("\\", "/").split("/")[-1].lower()


def hd_mask_name(sheet: str) -> str:
    return f"hd_mask_{hd_sheet(sheet)}.png"


def hd_skin_data(game: int, spec: dict, sheet, edits=None, tones=None):
    """(mask, tables) of one sheet: mask, a share 0..255 per pixel (row by row); tables, {tone: {"x,y": [[r, g, b,
    tr, tg, tb], ...]}} per cell (column x, row y) -- each skin colour of the cell and its toned colour."""
    if edits is None:
        edits = [OWNER_EDITS / f"vv{game}"]
    w, h, px = sheet
    stem = Path(spec["name"]).stem
    base = None
    layer_path = _edit(edits, stem, "mask.png")
    if layer_path is not None:
        layer = read_rgba(layer_path)
        if layer[:2] == sheet[:2]:
            base = painted_mask(layer[2], px)
    share = [0] * (w * h)
    tables = {}
    cw, ch = spec["cell"]
    for tone in list(tones or range(1, vv_skin_tones.TONE_COUNT + 1)):
        skin, soft = None, None
        painted = _edit(edits, stem, f"skin_{tone:02d}.png")
        if painted is not None:
            layer = read_rgba(painted)
            if layer[:2] == sheet[:2]:
                skin, soft = painted_skin(layer[2], px)
        if skin is None:
            if base is None:
                base = mask_for(game, spec, sheet)
            skin, soft = base, {}
        for i in skin:
            share[i] = max(share[i], soft.get(i, 255))
        toned = recolour(sheet, skin, vv_skin_tones.TONE_TABLE[tone - 1], ch, None, lips=spec["kind"] == "heads")
        cells: dict[str, dict] = {}
        for i in sorted(skin):
            key = f"{i % w // cw},{i // w // ch}"
            cells.setdefault(key, {}).setdefault(px[i][:3], toned[i][:3])
        tables[tone] = {k: [list(rgb) + list(t) for rgb, t in v.items()] for k, v in cells.items()}
    return share, tables


def hd_lut_name(tone: int, sheet: str) -> str:
    return f"hd_lut_{tone:02d}_{hd_sheet(sheet)}.png"


def hd_cells_name(sheet: str) -> str:
    return f"hd_cells_{hd_sheet(sheet)}.txt"


def luminance(r: int, g: int, b: int) -> int:
    """Rec.601 luminance as the kit's shader indexes the LUT: (77R + 150G + 29B) >> 8."""
    return (77 * r + 150 * g + 29 * b) >> 8


def lut_row(pairs) -> list[tuple[int, int, int]]:
    """256 toned colors indexed by source luminance, from exact (src rgb, toned rgb) pairs: each pair at lum(src)
    (pairs sharing a luminance averaged), the gaps interpolated linearly, the ends held flat; no pairs: identity
    gray."""
    sums: dict[int, list[int]] = {}
    for src, toned in pairs:
        s = sums.setdefault(luminance(*src), [0, 0, 0, 0])
        for k in range(3):
            s[k] += toned[k]
        s[3] += 1
    if not sums:
        return [(v, v, v) for v in range(256)]
    known = {L: tuple(int(round(s[k] / s[3])) for k in range(3)) for L, s in sums.items()}
    keys = sorted(known)
    row = []
    j = 0
    for L in range(256):
        if L <= keys[0]:
            row.append(known[keys[0]])
        elif L >= keys[-1]:
            row.append(known[keys[-1]])
        else:
            while keys[j + 1] < L:
                j += 1
            a, b = keys[j], keys[j + 1]
            t = (L - a) / (b - a)
            row.append(tuple(int(round(known[a][k] + (known[b][k] - known[a][k]) * t)) for k in range(3)))
    return row


def hd_luts(spec: dict, sheet, tables) -> dict:
    """{tone: rows} of one sheet (hd_skin_data's tables): one lut_row per cell, row = y * columns + x."""
    w, h, _px = sheet
    cw, ch = spec["cell"]
    columns, rows = max(1, w // cw), max(1, h // ch)
    return {tone: [lut_row([(tuple(p[:3]), tuple(p[3:6])) for p in cells.get(f"{x},{y}", [])])
                   for y in range(rows) for x in range(columns)]
            for tone, cells in tables.items()}


def write_hd_skin_data(game: int, images: Path, out: Path, edits=None, tones=None) -> list[str]:
    """HD's skin data (the picture kit's mask + tone-LUT shader; the format fixed with the Fish & Plant Tycoon Fix
    Patcher, 2026-12-10) of every sheet of `game` found in `images`, into `out` (the game's "Upscaled Art"): per sheet
    the 1x mask (hd_mask_name: the share 0..255 in r = g = b = a) and "hd_cells_<sheet>.txt" ("cw ch"); per tone and
    sheet "hd_lut_NN_<sheet>.png" (256 wide, one row per cell, the toned color at each source luminance).  The kit
    looks for them beside <sheet>'s 4x art ("images/<sheet>.png", picture_kit.upscaled_art's listing key + ".png"),
    so they go in `out`/images, <sheet> being hd_sheet of the game's own file name.  Returns the paths written,
    relative to `out` ("/" separators)."""
    images, out = Path(images), Path(out)
    folder = out / "images"
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for spec in sheets_of(game):
        source = _find(images, spec["name"])
        if source is None:
            continue
        sheet = read_rgba(source)
        share, tables = hd_skin_data(game, spec, sheet, edits, tones)
        name = source.name
        write_rgba(folder / hd_mask_name(name), sheet[0], sheet[1], [(s, s, s, s) for s in share])
        (folder / hd_cells_name(name)).write_text(f"{spec['cell'][0]} {spec['cell'][1]}", encoding="ascii")
        written += [hd_mask_name(name), hd_cells_name(name)]
        for tone, rows in hd_luts(spec, sheet, tables).items():
            write_rgba(folder / hd_lut_name(tone, name), 256, len(rows), [c + (255,) for row in rows for c in row])
            written.append(hd_lut_name(tone, name))
    return ["images/" + n for n in written]


# ---- at patch time (vv_fun_patcher._write_skin_tone_sheets) --------------------------------------------------
STAMP = "vvfp-skin-tones.json"      # in Images: what the sheets there were made from, so a second patch is quick
MAKER = 8                           # raised whenever the sheets this file makes change (3: soft-edged cuts;
                                    # 4: Porcelain shaded like Ebony; 5: Porcelain #fbe3d7 with pink shadows,
                                    # its own shading again, 2026-12-04; 6: Ebony's lit skin softly capped;
                                    # 7: every tone keeps the art's whole dark shading, 2026-12-07;
                                    # 8: a head shaded from its own middle, the lips follow the tone, 2026-12-08)
PREFIX = "vvfp_skin_"               # every file this makes (installed_name); no game has a file named so


def _sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _made_from(game: int, images: Path, edits) -> dict:
    """What decides a game's tone sheets: this maker, the player's own sheets, and the owner's shipped marking."""
    sources = {}
    for spec in sheets_of(game):
        source = _find(images, spec["name"])
        if source is not None:
            sources[spec["name"]] = _sha256(source)
    marks = {}
    for folder in edits:
        if Path(folder).is_dir():
            for path in sorted(Path(folder).rglob("*.png")):
                marks[path.relative_to(folder).as_posix()] = _sha256(path)
    return {"maker": MAKER, "game": game, "sheets": sources, "marking": marks}


def install(game: int, images: Path, edits=None) -> list[str]:
    """The tone sheets of `game` in its Images folder, made from the pictures there.  When the sheets already
    there were made from the same pictures by the same maker (the stamp), nothing is done.  Returns the names
    made (none when they were up to date).  The game's own pictures are only read."""
    import json
    images = Path(images)
    if edits is None:
        edits = [OWNER_EDITS / f"vv{game}"]
    made_from = _made_from(game, images, edits)
    stamp = images / STAMP
    if stamp.is_file():
        try:
            was = json.loads(stamp.read_text(encoding="utf-8"))
        except ValueError:
            was = {}
        if ({key: was.get(key) for key in made_from} == made_from
                and all((images / name).is_file() for name in was.get("files", []))):
            return []
    remove(images)
    written = write_tone_sheets(game, images, images, edits=edits)
    stamp.write_text(json.dumps(dict(made_from, files=sorted(written)), indent=1), encoding="utf-8")
    return written


def remove(images: Path) -> list[str]:
    """Take a game's tone sheets out of its Images folder: the files the stamp lists and every file with the
    sheets' own prefix -- names no game has.  Returns the names removed."""
    import json
    images = Path(images)
    stamp = images / STAMP
    names = set()
    if stamp.is_file():
        try:
            names = {str(name) for name in json.loads(stamp.read_text(encoding="utf-8")).get("files", [])}
        except ValueError:
            names = set()
    if images.is_dir():
        names |= {path.name for path in images.iterdir() if path.name.lower().startswith(PREFIX)}
    removed = []
    for name in sorted(names):
        path = images / Path(name).name
        if path.is_file() and path.name.lower().startswith(PREFIX):
            path.unlink()
            removed.append(path.name)
    if stamp.is_file():
        stamp.unlink()
    return removed
