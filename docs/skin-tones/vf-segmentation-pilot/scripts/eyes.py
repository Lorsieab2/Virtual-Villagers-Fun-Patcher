"""Owner rule 2026-12-03 (relayed by the VV chat): "make sure to preserve eye whites next to the pupils".

Eye whites are a protected facial detail (red class), never skin, in every head and portrait sheet:
  * IRIS/PUPIL = opaque pixels that are dark (OKLab L < IRIS_L) or coloured off the skin hue range
    (chroma > IRIS_C and hue outside 30-112 deg: blue, green, grey-blue irises);
  * EYE WHITE  = light (L > WHITE_L), low-chroma (C < WHITE_C) pixels within NEAR px of an iris/pupil pixel,
    grown only through light low-chroma pixels and never more than GROW_MAX px from the iris, and never
    in a piece larger than MAX_FRAC of the cell (a light low-chroma piece that big is a highlight, not an eye);
  * these pixels become FACE (protected) whatever the mask said, so the recolour never touches them;
  * EDGE pixels (skin 8-adjacent to an eye white) get at most their SKIN SHARE: share = where the pixel's chroma
    sits between the eye white's chroma and the nearby skin's chroma (0 = white, 1 = skin), so a half-white edge
    takes half the tone.  The share map is saved as <pilot>\\<sheet>\\_share.npy (1 everywhere else).
Nothing is widened: this only REMOVES pixels from skin (or scales their recolour down).
"""
import numpy as np
from scipy import ndimage

import segcore as sc

IRIS_L, IRIS_C = 0.50, 0.05
WHITE_L, WHITE_C = 0.72, 0.045
NEAR, GROW_MAX, MAX_FRAC, MIN_PX = 2, 5, 0.02, 3
EIGHT = np.ones((3, 3), bool)

EYE_KINDS = ("head",)                      # heads00/10 and bigheads00/10
EYE_STEMS = ("highrez_bodies_final2",)     # portraits; plus every Holiday *_portrait


def applies(stem):
    kind = sc.LAYOUT[stem][2]
    return kind in EYE_KINDS or stem in EYE_STEMS or stem.endswith("_portrait")


def protect(art, cls, stem):
    """Returns (cls with eye whites as FACE, share map float32, eye-white mask)."""
    lab = sc.to_oklab(art[..., :3])
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    C = np.hypot(a, b)
    hue = np.degrees(np.arctan2(b, a)) % 360
    op = art[..., 3] > 0
    # hair is never an iris (a light forehead pixel beside a black fringe is skin, not an eye white)
    iris = op & (cls != sc.HAIR) & ((L < IRIS_L) | ((C > IRIS_C) & ((hue < 30) | (hue > 112))))
    light = op & (L > WHITE_L) & (C < WHITE_C) & (cls != sc.HAIR) & (cls != sc.CLOTH)
    h, w = sc.cell_hw(stem, art.shape)
    near = ndimage.binary_dilation(iris, EIGHT, iterations=NEAR)
    reach = ndimage.binary_dilation(iris, EIGHT, iterations=GROW_MAX)
    seed = light & near
    white = ndimage.binary_propagation(seed, EIGHT, mask=light & reach)
    # a piece too big for an eye is a highlight (a bald crown, a white collar), and a 1-2 px fleck is a glint:
    # neither is an eye white
    lab_w, k = ndimage.label(white, EIGHT)
    if k:
        size = ndimage.sum(white, lab_w, np.arange(1, k + 1))
        # cells are counted per piece: a piece crossing cells is never an eye
        ok = np.zeros(k + 1, bool)
        ok[1:] = (size <= MAX_FRAC * h * w) & (size >= MIN_PX)
        white = ok[lab_w] & white
    out = cls.copy()
    out[white] = sc.FACE
    # edge share: skin pixels touching an eye white
    share = np.ones(cls.shape, np.float32)
    edge = (out == sc.SKIN) & ndimage.binary_dilation(white, EIGHT)
    if edge.any():
        skin_core = (out == sc.SKIN) & ~edge
        # local means by a 7x7 box (normalised by how many pixels of that kind are in the box)
        def local_mean(v, m):
            num = ndimage.uniform_filter(np.where(m, v, 0.0), 7)
            den = ndimage.uniform_filter(m.astype(np.float64), 7)
            return np.where(den > 0, num / np.maximum(den, 1e-9), np.nan)
        cw = local_mean(C, white)
        cs = local_mean(C, skin_core)
        s = (C - cw) / np.maximum(cs - cw, 1e-3)
        s = np.where(np.isfinite(s), np.clip(s, 0.0, 1.0), 1.0)
        share[edge] = s[edge]
    return out, share, white
