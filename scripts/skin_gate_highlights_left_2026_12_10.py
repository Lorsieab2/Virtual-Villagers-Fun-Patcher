"""The v1.35.103 gate, 2026-12-10: the pale skin patches left untoned on VV4/VV5 male heads 10 and 11 are toned.

The owner, 2026-12-10, of VV4 The Tree of Life male_heads10 row 10 frame 5 and row 11 frame 5 on the darkest tone:
"why do these two heads have giant white patches on them".  Those are the art's pale highlight pixels on the forehead,
the bridge of the nose and (row 11) the cheeks, left out of the mark, so on a dark tone they stay the game's own cream
and white.  The owner's rules: "the eye whites are already correct so the rest of the light pixels are skin"
(2026-12-10); only the eyes, brows, lips and hair stay untoned, and cheeks and highlights are skin (2026-12-04); masks
come from anatomy, never color alone.

LEFT lists the pixels made skin, by sheet, row and frame ("y:x0-x1,x2 ..." in the frame's own cell).  Each frame was
read pixel by pixel against the mark and looked at zoomed (stock | darkest tone before | after | lightest tone before |
after):
  - row 10 frame 5 (the squinting man): the eye whites kept are the ones in each eye's own box, beside the pupil (the
    left eye's two sides, the right eye's inner side); toned are the pale stripe up the forehead between the hair
    (VV4 male_heads10 only; elsewhere it is already skin), the white across the top of the right eye, which the left
    eye draws as a lid, the pixel of the bridge between the two eyes' whites, and (VV4 male_heads10) the white
    outside the left eye's box;
  - row 11 frame 5 (the blue-eyed man): the two 4 x 4 eye boxes are kept whole; toned are the pale forehead between the
    bangs (already skin on VV5 male_heads10) and the pale left cheek under the left eye.
The same faces on the other male head sheets (VV4 male_heads00, VV5 male_heads00 and male_heads10) take the same
pixels wherever they are still left out; the blond highlight on top of row 11's hair stays untoned (hair).

The pixels go in at the sprite's own alpha on mask.png and every tone layer; nothing else changes.  The audit counts
them only as owner-approved exceptions (skin_marks_audit.owner_highlights_left).  The manifest is pinned again.

    python scripts/skin_gate_highlights_left_2026_12_10.py [--write]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import skin_gate_lips_2026_12_10 as L  # noqa: E402
import skin_release_gate as G  # noqa: E402

QUOTE = "why do these two heads have giant white patches on them"
DATE = "2026-12-10"

_R10 = "19:22-24 20:21 21:21"
_R11 = "17:19-20 18:18-21 19:19-20 25:17-19 26:17-18 27:17"
LEFT = {
    ("vv4", "male_heads10", 10, 5): "16:21-22 17:21-22 18:21 19:21-24 20:16,21 21:16,21",
    ("vv4", "male_heads10", 11, 5): _R11,
    ("vv4", "male_heads00", 10, 5): _R10,
    ("vv4", "male_heads00", 11, 5): _R11,
    ("vv5", "male_heads00", 10, 5): _R10,
    ("vv5", "male_heads00", 11, 5): _R11,
    ("vv5", "male_heads10", 10, 5): _R10,
    ("vv5", "male_heads10", 11, 5): "25:17-19 26:17-18 27:17",
}


def sheets():
    return L.sheets(LEFT)


def pixels(game, stem, shape):
    """Every listed pixel of one sheet, as a mask of `shape`."""
    return L.pixels(LEFT, game, stem, shape)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, default=ROOT / "research" / "game-images")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    G.S.IMAGES = args.images
    for game, stem in sheets():
        folder = args.marks / game / stem
        alpha = G.stock(game, stem)[..., 3]
        mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3]
        put = pixels(game, stem, mask.shape) & (alpha > 0)
        frames = sum(1 for k in LEFT if k[:2] == (game, stem))
        print(f"{game} {stem}: {frames} frames, {int((put & (mask == 0)).sum())} highlight pixels in", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                full = 255 if leaf == "mask.png" else alpha
                Image.fromarray(G.S.white(np.where(put, full, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
