"""The v1.35.103 release gate's brows pass (2026-12-08): a brow is never skin.

The owner's rule: brows are never skin (the face mask keeps only eyes, brows, lips and hair untoned).  The marks had
brows in them on VV4/VV5 heads and BigHeads (gray, brown and olive brows over the eyes).  A brow is found from the eye
whites (skin_anatomy.eye_whites), not by color alone:

  the band       the marked pixels BROW_TOP..BROW_BOTTOM rows over an eye white's top, over its columns (BROW_SIDE more
                 on either side);
  brow-colored   a pixel there BROW_DARK or more darker than the frame's middle skin; or BROW_SOFT darker and either
                 grayer (chroma under BROW_GRAY of the skin's) or BROW_HUE degrees or more off the skin's hue (hair-colored);
  the lash line  a piece of those (8-connected) that touches an eye white (no skin row between them; the white grown
                 through the light hueless unmarked pixels joined to it, BROW_WHITE_L / BROW_WHITE_C) is the lash line,
                 an eye feature the 12-07 contrast rule keeps toned: it stays.

Every other brow-colored piece in the band comes out of the mark, in every tone layer, and the manifest is pinned again.
Nothing is added.  The owner's hand-ruled cells (skin_gate_eyes_2026_12_07.SKIP) are left alone.

The forehead wins: a half-light pixel at the top of the forehead can be BROW_DARK under the frame's middle skin and
still light enough for the forehead rule (skin_gate_forehead_2026_12_08.forehead).  After this pass, every pixel it
took that the forehead rule puts back in (not an eye white of the release tests) went back: 351 pixels over the five
games (18 of them, VV1 men's temple hair and VV5 BigHeads hair strands, came out again with the temple and triage
fixes).

    python scripts/skin_gate_brows_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

See docs/skin-tones/release-gate-2026-12-05.md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import skin_anatomy as SA  # noqa: E402
import skin_gate_eyes_2026_12_07 as E  # noqa: E402

N8 = np.ones((3, 3), bool)
BROW_TOP, BROW_BOTTOM, BROW_SIDE = 6, 2, 2   # rows over an eye white's top (6 up to 2 up), columns past it
BROW_DARK = 0.15        # this much darker than the middle skin: a brow
BROW_SOFT = 0.05        # at least this much darker when grayer or off the skin's hue
BROW_GRAY = 0.5         # chroma under this share of the skin's: gray
BROW_HUE = 25.0         # degrees off the skin's hue: hair-colored
BROW_WHITE_L, BROW_WHITE_C = 0.75, 0.06   # an eye white's own edge: light and hueless, unmarked, joined to it


def brows(lc, op, m, big):
    """The marked pixels of one head frame that are brows."""
    if m.sum() < 15:
        return np.zeros_like(m)
    eyes = SA.eye_whites(lc, op, big)
    if not eyes.any():
        return np.zeros_like(m)
    L, C, H = SA.oklch(lc)
    mid, mid_c = np.median(L[m]), np.median(C[m])
    mid_h = np.degrees(np.arctan2(np.median(lc[..., 2][m]), np.median(lc[..., 1][m]))) % 360
    off = np.abs((H - mid_h + 180) % 360 - 180)
    colored = (L <= mid - BROW_DARK) | ((L <= mid - BROW_SOFT) & ((C < BROW_GRAY * mid_c) | (off >= BROW_HUE)))
    band = np.zeros_like(m)
    lab, n = ndimage.label(eyes, N8)
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lab == k)
        y0 = ys.min()
        band[max(0, y0 - BROW_TOP):max(0, y0 - BROW_BOTTOM + 1),
             max(0, xs.min() - BROW_SIDE):xs.max() + BROW_SIDE + 1] = True
    cand = m & band & colored
    pieces, n = ndimage.label(cand, N8)
    if not n:
        return np.zeros_like(m)
    # the whole white (eye_whites can stop a row short of its edge): the light unmarked pixels joined to it
    whole = ndimage.binary_propagation(eyes, N8, mask=eyes | (op & ~m & (L >= BROW_WHITE_L) & (C < BROW_WHITE_C)))
    lash = np.unique(pieces[ndimage.binary_dilation(whole, N8)])
    return cand & ~np.isin(pieces, lash[lash > 0])


def fix_sheet(game, stem, marks):
    """The sheet's new mark and the pixels taken out."""
    a = E.stock(game, stem)
    op = a[..., 3] > 0
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & op
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    lc = E.S.lab(a)
    take = np.zeros_like(m)
    for y in range(0, a.shape[0] - ch + 1, ch):
        for x in range(0, a.shape[1] - cw + 1, cw):
            if (game, stem, y // ch, x // cw) in E.SKIP:
                continue
            s = (slice(y, y + ch), slice(x, x + cw))
            take[s] = brows(lc[s], op[s], m[s], cw >= 80)
    return m & ~take, take


def cells(take, game, stem):
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    return sorted({(int(y // ch), int(x // cw)) for y, x in zip(*np.nonzero(take))})


def head_sheets():
    for game in range(1, 6):
        for spec in E.art.sheets_of(game):
            if spec["kind"] == "heads" and not spec["name"].startswith("vvfp_grey"):
                yield game, Path(spec["name"]).stem


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game, stem in head_sheets():
        try:
            new, take = fix_sheet(game, stem, args.marks)
        except FileNotFoundError:
            continue
        print(f"vv{game} {stem}: {int(take.sum())} brow pixels out of {len(cells(take, game, stem))} frames", flush=True)
        if args.write and take.any():
            out = args.marks / f"vv{game}" / stem
            Image.fromarray(E.S.white(np.where(new, 255, 0).astype(np.uint8))).save(out / "mask.png")
            for tone in range(1, E.TONES + 1):
                path = out / f"skin_{tone:02d}.png"
                if path.is_file():
                    old = np.array(Image.open(path).convert("RGBA"))[..., 3]
                    Image.fromarray(E.S.white(np.where(take, 0, old).astype(np.uint8))).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
