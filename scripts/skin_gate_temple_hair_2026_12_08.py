"""The v1.35.103 release gate's temple-hair fix (2026-12-08): VV1 men's heads row 0 had hair in the mark.

Review, 2026-12-08: VV1 male_heads row 0 had its temple hair (and the hair over the forehead) marked as skin.  The hair
there is the skin's own hue, only darker, so it comes out by the eyes and by lightness against the face below them:

  the eyes       the unmarked near-white pixels inside the head (not the soft outline round it);
  the face       the mark from the eyes' top row down: its middle lightness and hue are the skin's;
  over the eyes  a marked pixel above the eyes (not the lash row just over them) TEMPLE_SOFT or more darker than the
                 face is hair (or brow, never skin either);
  at the eyes    down to the eyes' bottom row, a marked pixel TEMPLE_DARK darker than the face, or TEMPLE_SOFT darker
                 and TEMPLE_HUE degrees off its hue, is hair (the temples).

Only row 0 of VV1 male_heads is touched; nothing is added.  Every tone layer loses the same pixels, and the manifest
is pinned again.  One-shot: run it on the marks it was written for, not on its own output.

    python scripts/skin_gate_temple_hair_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]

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
TEMPLE_DARK = 0.12      # this much darker than the face, at the eyes' rows: hair
TEMPLE_SOFT = 0.04      # at least this much darker: hair over the eyes; and at the eyes' rows when off the skin's hue
TEMPLE_HUE = 12.0       # degrees off the face's hue
CELLS = [(1, "male_heads", 0)]   # (game, sheet, row): every frame of the row


def temple(lc, op, m):
    """The marked pixels of one head frame that are hair."""
    inner = ndimage.binary_erosion(op, N8)
    eyes = inner & ~m & (lc[..., 0] >= 0.8) & (np.hypot(lc[..., 1], lc[..., 2]) < 0.05)
    if not eyes.any() or m.sum() < 15:
        return np.zeros_like(m)
    rows = np.nonzero(eyes.any(1))[0]
    ey0, ey1 = rows.min(), rows.max()
    L, _C, H = SA.oklch(lc)
    yy = np.mgrid[:m.shape[0], :m.shape[1]][0]
    ref = m & (yy >= ey0)
    if ref.sum() < 10:
        ref = m
    mid = np.median(L[ref])
    mid_h = np.degrees(np.arctan2(np.median(lc[..., 2][ref]), np.median(lc[..., 1][ref]))) % 360
    off = np.abs((H - mid_h + 180) % 360 - 180)
    at_eyes = (L <= mid - TEMPLE_DARK) | ((L <= mid - TEMPLE_SOFT) & (off >= TEMPLE_HUE))
    above = (L <= mid - TEMPLE_SOFT) & (yy < ey0 - 1)
    return m & ((at_eyes & (yy <= ey1)) | above)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game, stem, row in CELLS:
        a = E.stock(game, stem)
        op = a[..., 3] > 0
        folder = args.marks / f"vv{game}" / stem
        m = (np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3] > 0) & op
        cw, ch = E.art.spec_named(game, f"{stem}.png")["cell"]
        lc = E.S.lab(a)
        take = np.zeros_like(m)
        for c in range(a.shape[1] // cw):
            s = (slice(row * ch, row * ch + ch), slice(c * cw, c * cw + cw))
            take[s] = temple(lc[s], op[s], m[s])
        print(f"vv{game} {stem} row {row}: {int(take.sum())} hair pixels out", flush=True)
        if args.write and take.any():
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, E.TONES + 1)]:
                path = folder / leaf
                if path.is_file():
                    al = np.array(Image.open(path).convert("RGBA"))[..., 3]
                    Image.fromarray(E.S.white(np.where(take, 0, al).astype(np.uint8))).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
