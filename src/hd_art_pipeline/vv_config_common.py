"""Shared VV config: every picture a Virtual Villagers game loads, from that game's engine tables
(src/vv_assets_vvN.py sheet_table(): every sprite constructor call in the stock exe, with its cut) and its fonts
(data/font_glyph_tables.json).  vv2_config.py ... vv5_config.py are one line each; vv1_config.py predates this
and lists VV1 from the same tables by hand (the same result for VV1's pictures).

A file the game cuts two different ways (e.g. built whole by one call and as a sheet by another) gets one HD
picture per cut: the first cut keeps the plain key, each other cut's key ends in "#<cols>x<rows>".
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

from PIL import Image

from hd_art_pipeline.hd_art_build import Picture

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _fonts(game: int) -> dict:
    d = json.loads((ROOT / "data" / "font_glyph_tables.json").read_text(encoding="utf-8"))
    return {Path(f["sheet"]).name.casefold(): f for f in d["games"][f"vv{game}"]["fonts"].values()}


def _find(images: Path, name: str) -> Path | None:
    p = images / name
    if p.is_file():
        return p
    low = name.casefold()                                  # the games open names case-insensitively (Windows)
    for q in images.iterdir():
        if q.name.casefold() == low:
            return q
    return None


def pictures(game: int, source: Path, extra: tuple = ()) -> list:
    """Every picture VV`game` loads from `source` (a COPY of the game folder or its Images folder).
    `extra`: (key, path, cols, rows) patcher pictures drawn in place of game art."""
    images = source / "Images" if (source / "Images").is_dir() else source
    assets = importlib.import_module(f"vv_assets_vv{game}")
    import vv_picture_image as pi
    fonts = _fonts(game)
    out, cuts, missing = [], {}, []
    for spec in assets.sheet_table():
        if not getattr(spec, "used", True):
            continue
        atlas = pi.Atlas(spec.name, spec.cols, spec.rows, tuple(spec.sheets), getattr(spec, "suffix", ".png"))
        files = atlas.files()
        paths = [_find(images, f) for f in files]
        if any(p is None for p in paths):
            missing += [f for f, p in zip(files, paths) if p is None]
            continue
        if spec.name.casefold() in fonts:
            f = fonts[spec.name.casefold()]
            plan = [(paths[0], "glyphs", 1, 1)]
        elif spec.whole or (spec.cols, spec.rows) == (1, 1) and not atlas.grid:
            plan = [(paths[0], "whole", 1, 1)]
        elif not atlas.grid:
            plan = [(paths[0], "grid", spec.cols, spec.rows)]
        else:
            # a grid of files: the engine's cell is (last row's summed width) // cols by (last column's summed
            # height) // rows (vv_picture_image.Atlas.cell); each file holds its own size // cell
            across, down = atlas.sheets
            size = {p: Image.open(p).size for p in paths}
            sum_w = sum(size[paths[(down - 1) * across + x]][0] for x in range(across))
            sum_h = sum(size[paths[y * across + across - 1]][1] for y in range(down))
            cw, ch = sum_w // spec.cols, sum_h // spec.rows
            plan = [(p, "grid", size[p][0] // cw, size[p][1] // ch) for p in paths]
        for path, kind, cols, rows in plan:
            name = path.relative_to(images).as_posix()
            key = f"Images/{name}"
            cut = (kind, cols, rows)
            seen = cuts.setdefault(name.casefold(), [])
            if cut in seen:
                continue
            if seen:
                key += f"#{cols}x{rows}" if kind == "grid" else "#whole"
            seen.append(cut)
            p = Picture(key=key, path=path, kind=kind, cols=cols, rows=rows, note=getattr(spec, "where", ""))
            if kind == "glyphs":
                p.glyphs = [tuple(e) for e in f["entries"]]
                p.spacing = f["spacing"]
            out.append(p)
    for key, path, cols, rows in extra:
        out.append(Picture(key=key, path=Path(path), kind="grid" if cols * rows > 1 else "whole", cols=cols,
                           rows=rows, note="patcher art"))
    if missing:
        print(f"vv{game}: files the tables name but the copy lacks (skipped): {sorted(set(missing))}")
    return sorted(out, key=lambda p: p.key.casefold())
