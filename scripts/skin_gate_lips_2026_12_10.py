"""The v1.35.103 gate, 2026-12-10: the lips toned as skin come out of the marks.

The owner, 2026-12-08: "Make sure the lips ... are visible like the base skin" -- the lips keep their art color
and stand out from the skin on every tone (src/vv_skin_tone_art.py, lip_pixels and lip_piece, shades the unmarked
lips onto each tone).  The gate audit of 2026-12-10 (scripts/skin_marks_audit.py, "lips toned") found lip pixels
inside the skin mark on every game, so those pixels were toned flat with the skin: on Ebony VV5's bald man (BigHeads10
row 13) lost most of his mouth.

LIPS lists each pixel taken out, by sheet, row and frame ("y:x0-x1,x2 ..." in the frame's own cell).  Each one was
looked at, 6x, stock | Ebony | Porcelain before and after: a pixel of the audit's lips rule that, once out of the
mark, the toner's own lips rule (lip_pixels) takes for the lips, and that lies in the mouth's place (two or more rows
below the eye whites, in the lower part of the face).  The rest of the audit's "lips toned" pixels are not mouths
(an eye's corner, eye makeup, a hair strand, the VV5 red-haired girl's blush the owner had toned on 2026-12-07) and
are left as they are.

The pixels leave mask.png and every tone layer; nothing else changes.  The manifest is pinned again.

    python scripts/skin_gate_lips_2026_12_10.py [--write]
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
import skin_release_gate as G  # noqa: E402

LIPS = {    ("vv1", "female_heads", 8, 0): "18:26",
    ("vv1", "female_heads", 13, 2): "18:17",
    ("vv1", "female_heads", 13, 3): "18:14",
    ("vv1", "female_heads", 13, 4): "18:23-24",
    ("vv1", "female_heads", 13, 6): "19:17-19",
    ("vv1", "female_heads", 16, 0): "18:27",
    ("vv1", "female_heads", 16, 6): "19:18",
    ("vv1", "female_heads", 19, 6): "20:19",
    ("vv2", "female_heads", 7, 2): "25:17",
    ("vv2", "female_heads", 7, 3): "24:15",
    ("vv2", "female_heads", 19, 0): "24:25",
    ("vv2", "female_heads_old", 3, 2): "26:18",
    ("vv2", "female_heads_old", 7, 3): "24:15",
    ("vv2", "female_heads_old", 8, 1): "24:26",
    ("vv2", "female_heads_old", 11, 4): "24:25",
    ("vv2", "female_heads_old", 14, 3): "24:15",
    ("vv2", "female_heads_old", 19, 0): "24:25",
    ("vv2", "female_heads_old", 27, 1): "24:27",
    ("vv2", "male_heads", 8, 5): "27:22",
    ("vv2", "male_heads", 10, 5): "27:21",
    ("vv2", "male_heads_old", 10, 4): "27:24",
    ("vv2", "male_heads_old", 24, 5): "28:20",
    ("vv2", "male_heads_old", 25, 1): "27:25",
    ("vv2", "male_heads_old", 25, 2): "27:17",
    ("vv2", "male_heads_old", 25, 6): "27:19-20",
    ("vv3", "female_heads", 5, 1): "25:26",
    ("vv3", "female_heads", 5, 4): "25:25",
    ("vv3", "female_heads", 10, 1): "25:26",
    ("vv3", "female_heads", 10, 4): "26:24",
    ("vv3", "female_heads", 11, 3): "26:17",
    ("vv3", "female_heads", 24, 1): "25:25-26",
    ("vv3", "female_heads", 24, 2): "25:16",
    ("vv3", "female_heads_old", 5, 1): "25:26",
    ("vv3", "female_heads_old", 5, 4): "25:25",
    ("vv3", "female_heads_old", 9, 5): "26:23",
    ("vv3", "female_heads_old", 11, 3): "26:17",
    ("vv3", "female_heads_old", 20, 4): "26:25",
    ("vv3", "female_heads_old", 24, 1): "25:25",
    ("vv3", "female_heads_old", 28, 5): "28:21-22",
    ("vv3", "male_heads", 8, 1): "24:25",
    ("vv3", "male_heads", 8, 2): "24:18",
    ("vv3", "male_heads", 14, 1): "25:27",
    ("vv3", "male_heads", 28, 5): "26:22-23",
    ("vv3", "male_heads_old", 8, 1): "24:25",
    ("vv3", "male_heads_old", 14, 1): "25:27",
    ("vv3", "male_heads_old", 28, 5): "26:22-23",
    ("vv4", "BigHeads00", 13, 1): "52:40-42 53:41-43",
    ("vv4", "BigHeads00", 18, 2): "53:43",
    ("vv4", "BigHeads10", 13, 1): "52:40-42 53:41-43",
    ("vv4", "BigHeads10", 18, 2): "53:43",
    ("vv4", "female_heads10", 0, 4): "27:22",
    ("vv4", "male_heads00", 13, 4): "25:26",
    ("vv4", "male_heads00", 27, 6): "27:14",
    ("vv4", "male_heads00", 28, 5): "26:23-24",
    ("vv4", "male_heads10", 2, 0): "26:21",
    ("vv4", "male_heads10", 13, 4): "25:24,26",
    ("vv4", "male_heads10", 27, 6): "27:14",
    ("vv4", "male_heads10", 28, 5): "26:23-24",
    ("vv5", "BigHeads00", 13, 1): "52:37-39 53:38-40",
    ("vv5", "BigHeads00", 18, 2): "53:40",
    ("vv5", "BigHeads10", 13, 0): "51:43-50",
    ("vv5", "BigHeads10", 13, 1): "52:37-39 53:38-40",
    ("vv5", "BigHeads10", 18, 2): "53:40",
    ("vv5", "BigHeads10", 19, 3): "48:32",
    ("vv5", "male_heads00", 13, 4): "25:24,26",
    ("vv5", "male_heads00", 27, 6): "27:14",
    ("vv5", "male_heads00", 28, 5): "26:23-24",
    ("vv5", "male_heads10", 3, 6): "25:17",
    ("vv5", "male_heads10", 13, 4): "25:24,26",
    ("vv5", "male_heads10", 27, 6): "27:14",
    ("vv5", "male_heads10", 28, 5): "26:23-24",
}


def pixels(table, game, stem, shape):
    """The listed pixels of one sheet as a mask of `shape`."""
    (cw, ch), _ = G.cell_of(game, stem)
    out = np.zeros(shape, bool)
    for (g, s, row, frame), spans in table.items():
        if (g, s) != (game, stem):
            continue
        for part in spans.split():
            y, xs = part.split(":")
            for run in xs.split(","):
                a, _, b = run.partition("-")
                out[row * ch + int(y), frame * cw + int(a):frame * cw + int(b or a) + 1] = True
    return out


def sheets(table):
    return sorted({(g, s) for g, s, _r, _f in table})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    for game, stem in sheets(LIPS):
        folder = args.marks / game / stem
        mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3]
        out = pixels(LIPS, game, stem, mask.shape)
        print(f"{game} {stem}: {int((out & (mask > 0)).sum())} lip pixels out", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                Image.fromarray(G.S.white(np.where(out, 0, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()