"""The v1.35.103 release gate's face-line fix (2026-12-08): crow's feet and cheek lines are skin shading.

Review, 2026-12-08 (Ebony, 8x): VV5's gray-haired man (BigHeads10 row 3) kept the yellow-green crow's-feet and cheek
lines beside his eyes in their light art color, so on Ebony they showed as bright yellow flecks.  They are wrinkle
lines drawn on the skin (not brows, not eyes): toned with the skin, they come out as a darker line, the same as the
other face lines.

A face line, in one head frame:

  the eyes      the eye whites (skin_anatomy.eye_whites), and the eye's other near-white pixels (WHITE_L, under
                WHITE_C colorful);
  a line        an unmarked opaque yellow-green piece (LINE_HUE, LINE_C or more colorful; 8-connected, at most
                LINE_MAX pixels) from the eyes' top row to LINE_BELOW rows under their bottom row, LINE_L light, with
                LINE_NEAR or more marked pixels round one of its pixels and none of it beside an eye white;
  only skin     round it there is nothing but the mark, the eye's whites, and the see-through edge of the head (under
                half opaque), with at least two marked pixels: so never hair, a brow, a strand or face paint.

A face line goes into the mask and every tone layer, at the art's own opacity.  Nothing comes out.  The manifest is
pinned again.  One-shot: run it on the marks it was written for.

    python scripts/skin_gate_face_lines_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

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
LINE_HUE = (95.0, 140.0)    # yellow-green, OKLCh degrees
LINE_C = 0.09
LINE_L = (0.65, 0.93)
LINE_MAX = 4                # pixels in a line piece
LINE_NEAR = 3               # marked pixels in the 3 x 3 round one of its pixels
LINE_BELOW = 4              # rows under the eyes
WHITE_L, WHITE_C = 0.85, 0.07


def lines(lc, alpha, m, big):
    """The face-line pixels of one head frame."""
    op = alpha >= 200
    none = np.zeros_like(m)
    eyes = SA.eye_whites(lc, op, big)
    if not eyes.any() or m.sum() < 15:
        return none
    L, C, H = SA.oklch(lc)
    rows = np.nonzero(eyes.any(1))[0]
    yy = np.mgrid[:m.shape[0], :m.shape[1]][0]
    white = eyes | ((L >= WHITE_L) & (C < WHITE_C) & op)
    near = ndimage.convolve(m.astype(int), np.ones((3, 3), int), mode="constant")
    green = op & ~m & (H >= LINE_HUE[0]) & (H <= LINE_HUE[1]) & (C >= LINE_C)
    light = (L >= LINE_L[0]) & (L <= LINE_L[1])
    seed = green & light & ~ndimage.binary_dilation(white & ~m, N8) & (near >= LINE_NEAR) \
        & (yy >= rows.min()) & (yy <= rows.max() + LINE_BELOW)
    lab, _n = ndimage.label(green, N8)
    size = np.bincount(lab.ravel())
    out = none.copy()
    for k in np.unique(lab[seed & (size[lab] <= LINE_MAX)]):
        if k == 0:
            continue
        p = (lab == k) & light & ~eyes
        ring = ndimage.binary_dilation(p, N8) & ~p
        if p.any() and (ring <= (m | white | (alpha < 128))).all() and (ring & m).sum() >= 2:
            out |= p
    return out


def sheet_lines(game, stem, marks):
    a = E.stock(game, stem)
    m = (np.array(Image.open(marks / f"vv{game}" / stem / "mask.png").convert("RGBA"))[..., 3] > 0) & (a[..., 3] > 0)
    cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
    lc = E.S.lab(a)
    put = np.zeros_like(m)
    for y in range(0, a.shape[0] - ch + 1, ch):
        for x in range(0, a.shape[1] - cw + 1, cw):
            s = (slice(y, y + ch), slice(x, x + cw))
            put[s] = lines(lc[s], a[s][..., 3], m[s], cw >= 80)
    return put & ~m, a[..., 3]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game in range(1, 6):
        for spec in E.art.sheets_of(game):
            stem = Path(spec["name"]).stem
            folder = args.marks / f"vv{game}" / stem
            if spec["kind"] != "heads" or spec["name"].startswith("vvfp_grey") or not (folder / "mask.png").is_file():
                continue
            put, alpha = sheet_lines(game, stem, args.marks)
            if not put.any():
                continue
            print(f"vv{game} {stem}: {int(put.sum())} face-line pixels in", flush=True)
            if args.write:
                for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, E.TONES + 1)]:
                    path = folder / leaf
                    if path.is_file():
                        al = np.array(Image.open(path).convert("RGBA"))[..., 3]
                        Image.fromarray(E.S.white(np.where(put, alpha, al).astype(np.uint8))).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
