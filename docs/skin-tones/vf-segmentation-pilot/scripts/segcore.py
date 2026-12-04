"""Shared helpers for the VF skin segmentation pilot (2026-12-03).  Read only: layers\\<sheet>\\*.png."""
from pathlib import Path

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

# sheet: (columns, rows, kind)   (vfskin.SHEETS, plus VF2's patcher-added Holiday sheets)
LAYOUT = {
    "male_heads00": (12, 50, "head"), "male_heads10": (12, 50, "head"),
    "female_heads00": (12, 50, "head"), "female_heads10": (12, 50, "head"),
    "male_bodies00": (32, 50, "body"), "female_bodies00": (32, 50, "body"),
    "male_actions00": (15, 50, "body"), "female_actions00": (15, 50, "body"),
    "male_sit00": (9, 50, "body"), "female_sit00": (9, 50, "body"),
    "bigheads00": (6, 50, "head"), "bigheads10": (6, 50, "head"),
    "highrez_bodies_final2": (2, 50, "body"),
}
for _sex in ("female", "male"):
    for _b in (50, 51, 52, 53):
        LAYOUT[f"Holiday_{_sex}_body{_b}"] = (56, 1, "holiday")
        LAYOUT[f"Holiday_{_sex}_body{_b}_portrait"] = (1, 1, "holiday")

PILOT = ["female_bodies00", "male_bodies00", "female_actions00", "female_sit00", "male_heads00", "female_heads00",
         "male_heads10", "female_heads10", "bigheads00", "bigheads10", "highrez_bodies_final2"]
PILOT_VF2_EXTRA = ["Holiday_female_body50", "Holiday_female_body50_portrait"]


def pilot_sheets(game):
    return PILOT + (PILOT_VF2_EXTRA if game.upper() == "VF2" else [])


def load(bench: Path, stem):
    art = np.array(Image.open(bench / "layers" / stem / "Game art (locked).png").convert("RGBA"))
    mpath = bench / "layers" / stem / "Skin mask.png"
    mask = np.array(Image.open(mpath).convert("RGBA"))[..., 3] if mpath.is_file() else np.zeros(art.shape[:2], np.uint8)
    return art, mask


def cell_hw(stem, shape):
    cols, rows, _ = LAYOUT[stem]
    return shape[0] // max(rows, 1), shape[1] // cols


def cells(stem, a):
    """[rows, cols, h, w, ch] view-copy of a sheet cut into cells (any leftover at the bottom/right is dropped)."""
    cols, rows, _ = LAYOUT[stem]
    h, w = cell_hw(stem, a.shape)
    a = a[:rows * h, :cols * w]
    return a.reshape(rows, h, cols, w, -1).transpose(0, 2, 1, 3, 4).copy()


def uncells(stem, c, shape):
    """Inverse of cells(): back to a full sheet of `shape` (leftover filled with 0)."""
    rows, cols, h, w = c.shape[:4]
    out = np.zeros(tuple(shape[:2]) + c.shape[4:], c.dtype)
    out[:rows * h, :cols * w] = c.transpose(0, 2, 1, 3, *range(4, c.ndim)).reshape((rows * h, cols * w) + c.shape[4:])
    return out


# ---- OKLab -------------------------------------------------------------------------------------------------
def to_oklab(rgb):
    x = np.asarray(rgb, np.float64) / 255.0
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    lms = np.cbrt(lin @ M1.T)
    return lms @ M2.T


# ---- pictures ----------------------------------------------------------------------------------------------
CLASS_COLOURS = {  # rule 12 colours
    0: (0, 0, 0, 0),          # background
    1: (0, 255, 0, 255),      # skin: bright green
    2: (160, 32, 240, 255),   # hair (and facial hair): purple
    3: (0, 90, 255, 255),     # clothing / footwear / accessories: blue
    4: (230, 0, 0, 255),      # facial details, protected (eyes, brows, lips, teeth): red
    5: (255, 140, 0, 255),    # uncertain: orange
    6: (90, 90, 90, 255),     # outline / dark line
}
SKIN, HAIR, CLOTH, FACE, UNSURE, LINE = 1, 2, 3, 4, 5, 6


def on_bg(a, bg):
    al = a[..., 3:4].astype(float) / 255
    return (a[..., :3] * al + np.array(bg, float) * (1 - al)).clip(0, 255).astype(np.uint8)


def nn(img, k):
    return np.repeat(np.repeat(img, k, 0), k, 1)


def save(path, arr):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(path)
