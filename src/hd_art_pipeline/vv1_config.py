"""A New Home (Virtual Villagers 1): which pictures the game loads and how each sheet is cut.

Everything comes from the tables already read from the stock executable (src/vv_assets_vv1.py: every sprite
constructor call, with its cols x rows; data/font_glyph_tables.json: the two fonts' glyph boxes and spacing), so
there is one source of truth.  Cells: villager heads, bodies and actions are 40 x 65.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from hd_art_pipeline.hd_art_build import Picture

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

# Patcher-added pictures VV1 draws in place of game art (same layout as the picture they replace).
PATCHER_ART = (
    ("vvfp/vvfp_grey_male_heads.png", ROOT / "assets" / "vv1_grey_hair" / "vvfp_grey_male_heads.png", 7, 20),
    ("vvfp/vvfp_grey_female_heads.png", ROOT / "assets" / "vv1_grey_hair" / "vvfp_grey_female_heads.png", 7, 20),
)


def layout_table() -> dict:
    """{file name in Images/: (kind, cols, rows, note)} for every picture the game loads."""
    import vv_assets_vv1 as a
    t = {}
    for name, cols, rows, _sites in a.ONE_SHEETS:
        t[name] = ("grid", cols, rows, "")
    for name, _sites in a.WHOLE_PICTURES:
        t.setdefault(name, ("whole", 1, 1, ""))
    for prefix, (across, down), cols, rows, _site in a.GRIDS:
        # the grid's cols x rows cells are split over across x down files, <prefix><a><b>.png; every file holds
        # (cols / across) x (rows / down) cells (bodies 16 x 10, actions 9 x 10)
        n = max(across, down)
        for i in range(n):
            for j in range(n):
                t[f"{prefix}{i}{j}.png"] = ("grid", cols // across, rows // down,
                                            f"part of the {prefix} grid ({across} x {down} files)")
    for name, _sites in a.BUTTONS:
        t[name] = ("grid", 3, 1, "button: up, over, down")
    for y in range(4):
        for x in range(4):
            t[f"MapX{x}Y{y}.jpg"] = ("whole", 1, 1, "island tile")
    for name, _site, _ctor in a.FONTS:
        t[name] = ("glyphs", 1, 1, "bitmap font")
    return t


def _fonts() -> dict:
    d = json.loads((ROOT / "data" / "font_glyph_tables.json").read_text(encoding="utf-8"))
    return {Path(f["sheet"]).name: f for f in d["games"]["vv1"]["fonts"].values()}


def pictures(source: Path) -> list:
    """Every picture A New Home loads, from `source` (a copy of the game's folder, or its Images folder)."""
    images = source / "Images" if (source / "Images").is_dir() else source
    fonts = _fonts()
    out = []
    for name, (kind, cols, rows, note) in sorted(layout_table().items(), key=lambda kv: kv[0].lower()):
        path = images / name
        if not path.is_file() and note.startswith("part of"):
            continue                    # a grid of 1 x 2 files names only two of the four candidates
        if not path.is_file():
            raise FileNotFoundError(f"{name} is not in {images}")
        p = Picture(key=f"Images/{name}", path=path, kind=kind, cols=cols, rows=rows, note=note)
        if kind == "glyphs":
            f = fonts[name]
            p.glyphs = [tuple(e) for e in f["entries"]]
            p.spacing = f["spacing"]
        out.append(p)
    for key, path, cols, rows in PATCHER_ART:
        out.append(Picture(key=key, path=path, kind="grid", cols=cols, rows=rows, note="patcher art"))
    return out


def unused(source: Path) -> list:
    """Files in Images/ the game never loads (the .jpg/.png twins it does not name, DRM pictures, etc.)."""
    images = source / "Images" if (source / "Images").is_dir() else source
    used = set(layout_table())
    return sorted(str(p.relative_to(images)).replace("\\", "/") for p in images.rglob("*")
                  if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".gif", ".bmp")
                  and not (p.parent == images and p.name in used))
