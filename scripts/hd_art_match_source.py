"""Give the committed HD art of black-matted pictures the colors the game draws.

The art's generator strips the dark rim from villager outlines that were antialiased against black ("edge_unmatted" in
listing.json).  It decided that for a whole picture, so a drop shadow or a glow in the same picture lost its own dark
color too: a light halo in place of the shadow (A New Home's logo, the check mark), and every outline came out a little
lighter than in the game.  Here each of those pictures, seen through a small blur, gets the same color as the game's own;
the model's sharper detail stays.  In soft see-through places away from an outline the game's picture made bigger
smoothly stands in for the model's (it draws cracks there).  Pictures that were not un-matted stay as they are.
The method is the one of the Fish & Plant Tycoon Fix Patcher's art (match_source), so all the games' art agrees.

  python hd_art_match_source.py <art folder, e.g. assets/hd_art> <folder of the five games' pictures> [picture name ...]

Run it once on the generator's output.  The games' pictures are only read.  Needs numpy, scipy and Pillow; not part of
the patcher.
"""
from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, maximum_filter, minimum_filter

GAMES = {1: "A New Home", 2: "The Lost Children", 3: "The Secret City", 4: "The Tree of Life", 5: "New Believers"}
ROUNDS, SIGMA = 12, 0.8     # SIGMA in the game's pixels
WORKERS = 6
Image.MAX_IMAGE_PIXELS = None


def down(x, k):
    h, w = x.shape[0] // k, x.shape[1] // k
    return x.reshape(h, k, w, k, -1).mean(axis=(1, 3))


def up(x, k, how=Image.BILINEAR):
    h, w = x.shape[:2]
    return np.dstack([np.asarray(Image.fromarray(x[..., i].astype(np.float32), "F").resize((w * k, h * k), how))
                      for i in range(x.shape[2])])


def blur(x):
    return gaussian_filter(x, (SIGMA, SIGMA, 0), mode="nearest")


def match_cell(hd_u8, src_u8, k):
    """The HD cell (straight RGBA) with the colors of the game's own cell; an empty or solid cell as it is."""
    s = src_u8.astype(np.float32) / 255
    a1 = s[..., 3]
    if not ((a1 > 0) & (a1 < 1)).any():
        return hd_u8
    hd = hd_u8.astype(np.float32) / 255
    src = np.dstack([s[..., :3] * s[..., 3:4], s[..., 3:4]])
    big = np.clip(up(src, k, Image.BICUBIC), 0, 1)
    # a hard outline: clear next to solid within 3x3
    hard = (minimum_filter(a1, 3, mode="nearest") < 0.1) & (maximum_filter(a1, 3, mode="nearest") > 0.9)
    near = np.clip(up(gaussian_filter(hard.astype(np.float32), 0.7)[..., None], k) * 1.5, 0, 1)
    soft = np.clip((0.55 - big[..., 3:4]) / 0.3, 0, 1) * (1 - near)
    a = hd[..., 3:4] * (1 - soft) + big[..., 3:4] * soft
    pm = np.minimum(hd[..., :3] * hd[..., 3:4] * (1 - soft) + big[..., :3] * soft, a)
    want = blur(src[..., :3])
    for _ in range(ROUNDS):
        pm = np.clip(pm + up(want - blur(down(pm, k)), k), 0, a)
    rgb = np.where(a > 0.5 / 255, pm / np.maximum(a, 1e-6), 0)
    clear = a[..., 0] <= 0.5 / 255
    if clear.any() and not clear.all():         # clear texels keep the nearest visible color
        _, (iy, ix) = distance_transform_edt(clear, return_indices=True)
        rgb = rgb[iy, ix]
    return np.rint(np.clip(np.dstack([rgb, a]), 0, 1) * 255).astype(np.uint8)


def match_picture(tex, src, e):
    k, g = int(e["scale"]), int(e["gutter"])
    cw, ch = int(e["cell_w"]), int(e["cell_h"])
    out = tex.copy()
    for r in range(int(e["rows"])):
        for c in range(int(e["cols"])):
            y, x = r * (ch * k + 2 * g) + g, c * (cw * k + 2 * g) + g
            cell = tex[y:y + ch * k, x:x + cw * k]
            new = match_cell(cell, src[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw], k)
            if new is not cell:
                out[y - g:y + ch * k + g, x - g:x + cw * k + g] = np.pad(new, ((g, g), (g, g), (0, 0)), mode="edge")
    return out


def job(args):
    folder, games, game, e = args
    if e["source"].startswith("vvfp/"):          # the patcher's own Grey Hair heads
        own = Path(__file__).resolve().parents[1] / "assets" / "vv1_grey_hair" / Path(e["source"]).name
    else:
        own = Path(games) / f"Virtual Villagers - {GAMES[game]}" / e["source"]
    src = np.asarray(Image.open(own).convert("RGBA"))
    path = Path(folder) / e["file"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != e["png_sha256"]:
        raise ValueError(f"{path}: not the listing's picture")
    tex = np.asarray(Image.open(path).convert("RGBA"))
    new = match_picture(tex, src, e)
    if (new == tex).all():
        return e["file"], None
    Image.fromarray(new, "RGBA").save(path, compress_level=6)
    return e["file"], hashlib.sha256(path.read_bytes()).hexdigest()


def relist(text: str, file: str, old: str, new: str) -> str:
    """The listing's text with this file's png_sha256 changed, everything else byte for byte."""
    start = text.index(old, text.index(json.dumps(file)))
    return text[:start] + new + text[start + len(old):]


def main(argv):
    art, games, only = Path(argv[0]), argv[1], {n.lower() for n in argv[2:]}
    for listing in sorted(art.glob("vv*/*x/listing.json")):
        text = listing.read_bytes().decode("utf-8")
        entries = [e for e in json.loads(text)["pictures"] if e.get("edge_unmatted") and e["kind"] != "glyphs"
                   and (not only or Path(e["source"]).name.lower() in only)]
        with ProcessPoolExecutor(WORKERS) as pool:
            done = dict(pool.map(job, [(str(listing.parent), games, int(listing.parent.parent.name[2:]), e)
                                       for e in entries]))
        for e in entries:
            if done[e["file"]]:
                text = relist(text, e["file"], e["png_sha256"], done[e["file"]])
        after = {e["file"]: e.get("png_sha256") for e in json.loads(text)["pictures"] if "file" in e}
        if any(after[f] != sha for f, sha in done.items() if sha):
            raise ValueError(f"{listing}: the listing did not take the new pictures")
        listing.write_bytes(text.encode("utf-8"))
        print(f"{listing.parent.relative_to(art)}: {len(entries)} un-matted pictures, "
              f"{sum(1 for s in done.values() if s)} matched to the game's colors", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])