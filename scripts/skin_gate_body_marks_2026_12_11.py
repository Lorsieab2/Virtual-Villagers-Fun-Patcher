"""Body markings, 2026-12-11: the tattoos, body art, straps, necklaces, shawls and anklets that the owner's outfit
descriptions name, and that had been toned with the skin, are untoned on VV1-VV5 body and action sheets; the skin
between them stays toned.

The owner's descriptions (docs/skin-tones/outfit-and-head-descriptions.md) say which outfits have markings, tattoos,
face paint, bands, armbands, anklets, bracelets, cuffs or beads, and that markings "keep their colour"; the owner,
2026-12-11: VV5 man 4's maroon markings are body art (their own color, untoned) and the skin between the stripes stays
toned.  Every row of every VV1-VV5 sheet whose outfit the descriptions name that way was swept.

MARKS lists the pixels untoned, by sheet, row and frame ("y:x0-x1,x2 ..." in the frame's own cell).  Per frame: a
toned pixel is a candidate when it is near black, or of a hue more than 40 degrees off the frame's skin (chroma 0.05
or more), or a maroon or violet 0.15 darker than the skin; a light pixel of skin strength never is.  Candidates join
into pieces of 3 pixels or more; a piece counts only when its average is clearly not skin (0.2 darker, or a hue more
than 40 degrees off), at least 60% of the opaque pixels around it are toned skin, it is not mostly the sprite's
outline, and it is under a quarter of the frame's skin (a whole limb never is a marking).  A dark mark takes in, one
step, the blended edge pixels nearer its color than the skin's and darker than the skin.

Every row found was rendered (stock | Ebony now | Ebony after) and checked by eye, and every frame of each kept row
too; 31 rows were kept.  VV5 man 4's frames 0, 7 and 15 (male_bodies10 row 4), held in the jewelry sweep until the
owner named his markings body art, are listed here too.  Rows turned down there (skin shading on feet, ankles, shins and hands; the lips on head
sheets; arm patches and stripes that could be skin) are not listed.  Pixels the jewelry list
(scripts/skin_gate_jewelry_2026_12_11.py) already holds are not repeated here.

The pixels come out of mask.png and every tone layer (alpha 0); nothing else changes.  The manifest is pinned again.

    python scripts/skin_gate_body_marks_2026_12_11.py [--write]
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

DATE = "2026-12-11"

MARKS = {
    ("vv1", "male_bodies00", 1, 12): "27:18 28:18 29:16-17 30:16",
    ("vv1", "male_bodies01", 4, 0): "28:26 29:26 30:26 31:24-25",
    ("vv1", "male_bodies01", 4, 3): "23:22 24:22-23 25:22-23 26:22",
    ("vv1", "male_bodies01", 4, 4): "23:22 24:22-23 25:22-23 26:22",
    ("vv1", "male_bodies01", 4, 5): "23:22 24:14,22-23 25:13-14,22-23 26:13,22 27:14-15",
    ("vv1", "male_bodies01", 4, 6): "23:22 24:22-23 25:22-23 26:22",
    ("vv1", "male_bodies01", 4, 8): "26:20 27:16-20 28:14-15,19",
    ("vv1", "male_bodies01", 4, 10): "23:26 24:26-27 25:25-28 26:26-27 27:26 29:13-15 30:12-15",
    ("vv1", "male_bodies01", 4, 12): "26:20 27:19-20 28:19 29:13-15 30:13,15 31:15",
    ("vv1", "male_bodies01", 4, 13): "26:20 27:19-20 28:19",
    ("vv1", "male_bodies01", 4, 14): "24:27-28 25:26,28 26:26-27 27:26 28:13-14 29:13-15 30:14,16-17 31:15-16",
    ("vv1", "male_bodies11", 4, 4): "27:30 28:28-29 29:28-29 30:28-29",
    ("vv1", "male_bodies11", 4, 5): "29:27,29 30:26,28 31:28",
    ("vv1", "male_bodies11", 4, 6): "24:15 25:14-16 26:16 30:23-24 31:24 32:23-24 33:23",
    ("vv1", "male_bodies11", 4, 8): "19:24 20:24-25 21:23,25 22:22,24,26 23:22-23,25 24:20-21,24-26 25:19,21-22 27:9-13 28:9,13",
    ("vv1", "male_bodies11", 4, 10): "22:22 23:22-23 24:20-21 25:19,21-22",
    ("vv1", "male_bodies11", 4, 11): "22:22 23:22-23 24:20-21 25:19,21-22",
    ("vv1", "male_bodies11", 4, 12): "22:22 23:22-23 24:20-21 25:21-22 29:17-20",
    ("vv1", "male_bodies11", 4, 14): "22:22 23:22-23 24:20-21 25:19,21-22",
    ("vv1", "male_bodies11", 4, 15): "22:22 23:22-23 24:20-21 25:21-22",
    ("vv2", "male_bodies01", 4, 8): "26:20 27:16-20 28:19",
    ("vv2", "male_bodies01", 4, 9): "26:20 27:17-20 28:19",
    ("vv2", "male_bodies01", 4, 10): "23:26 24:26 25:25-26,28 26:26-27 27:26",
    ("vv2", "male_bodies01", 4, 12): "26:20 27:19 28:15,19 29:13-15 30:14-15 31:15",
    ("vv2", "male_bodies01", 4, 13): "26:20 27:19 28:19",
    ("vv2", "male_bodies01", 4, 14): "28:13-14 29:13-15 30:14,16-17 31:14-16",
    ("vv4", "female_bodies10", 6, 7): "54:15 55:15-16",
    ("vv4", "male_actions00", 2, 8): "25:19-21",
    ("vv4", "male_actions02", 6, 8): "20:26 21:25 22:25-26 23:15,25-27 24:15-16,28 25:14-16",
    ("vv4", "male_actions02", 6, 16): "18:25-26 19:25,27-28 20:26-28 21:23 22:24 23:24-25 24:25-26 25:27",
    ("vv4", "male_bodies02", 6, 8): "18:28 19:27-28 20:26 21:25,27",
    ("vv4", "male_bodies02", 6, 9): "18:27 19:27 20:26 21:25,27",
    ("vv4", "male_bodies12", 6, 0): "19:22 20:21-22 21:21-22 22:22",
    ("vv4", "male_bodies12", 6, 1): "19:22 20:21-22 21:21-22",
    ("vv4", "male_bodies12", 6, 6): "19:22 20:21-22 21:21-22",
    ("vv4", "male_bodies12", 6, 7): "19:22 20:21-22 21:21 22:22",
    ("vv5", "female_actions00", 0, 4): "21:17 22:18 23:19 24:19 30:25 31:26-28",
    ("vv5", "female_actions00", 0, 5): "30:25 31:26-28",
    ("vv5", "female_actions00", 0, 6): "30:25 31:26-28",
    ("vv5", "female_actions00", 0, 7): "30:25 31:26-28",
    ("vv5", "female_actions00", 0, 9): "42:24-25 43:26 44:26",
    ("vv5", "female_actions00", 0, 13): "48:26 49:27-28",
    ("vv5", "female_actions00", 0, 14): "18:17-18,24 19:16 20:16-17 21:15 22:14-15",
    ("vv5", "female_actions00", 0, 15): "19:23 20:22-24 21:22-23 22:22 23:23",
    ("vv5", "female_actions00", 1, 5): "29:25-26 30:24",
    ("vv5", "female_actions00", 1, 14): "44:21 45:22 46:22 47:22",
    ("vv5", "female_bodies00", 0, 1): "16:15-16 17:13,15 18:14 19:14",
    ("vv5", "female_bodies00", 0, 4): "32:29-31 33:30",
    ("vv5", "female_bodies00", 0, 10): "19:19 20:19-20",
    ("vv5", "female_bodies00", 0, 11): "19:19 20:19-20",
    ("vv5", "female_bodies00", 0, 12): "19:19 20:19-20",
    ("vv5", "female_bodies00", 0, 15): "23:18 24:17 25:17",
    ("vv5", "female_bodies01", 3, 0): "20:21-23",
    ("vv5", "female_bodies01", 3, 3): "20:21-23 54:16-17 55:16",
    ("vv5", "female_bodies01", 3, 7): "50:30-31 51:30",
    ("vv5", "female_bodies01", 3, 9): "18:26-28 19:28 20:28",
    ("vv5", "female_bodies01", 3, 12): "40:24 41:24 42:24",
    ("vv5", "female_bodies01", 6, 8): "13:23 14:24 15:25 17:18-20 18:20-21 19:21-22",
    ("vv5", "female_bodies01", 6, 9): "17:18-20 18:21 19:22",
    ("vv5", "female_bodies01", 6, 10): "17:18-20 18:21 19:22",
    ("vv5", "female_bodies01", 6, 11): "17:17-20 18:20-21 19:21-22",
    ("vv5", "female_bodies01", 6, 12): "17:17-20 18:20-21 19:21-22",
    ("vv5", "female_bodies01", 6, 13): "17:17-20 18:20-21 19:21-22",
    ("vv5", "female_bodies01", 6, 14): "17:18-20 18:21 19:22",
    ("vv5", "female_bodies01", 6, 15): "13:23 14:24-25 15:25 17:17-21 18:20-21 19:21-22",
    ("vv5", "female_bodies01", 9, 10): "47:15-16 48:15-16 49:17-18 50:17-19",
    ("vv5", "female_bodies01", 9, 15): "53:22-23 54:23-25",
    ("vv5", "female_bodies02", 5, 3): "57:14 58:13 59:13-14",
    ("vv5", "female_bodies02", 5, 9): "51:20 52:20 53:20 54:19-20",
    ("vv5", "female_bodies10", 0, 0): "19:25 20:24 21:22-23",
    ("vv5", "female_bodies10", 0, 1): "19:25 20:24 21:22-23",
    ("vv5", "female_bodies10", 0, 3): "26:29 27:27-28 28:27",
    ("vv5", "female_bodies10", 0, 4): "15:20 16:19 27:28 28:27,29 29:30",
    ("vv5", "female_bodies10", 0, 7): "19:25 20:24 21:22-23 22:22",
    ("vv5", "female_bodies10", 0, 9): "28:16-17 29:16-17 30:18",
    ("vv5", "female_bodies10", 0, 10): "19:20 20:21 21:22",
    ("vv5", "female_bodies10", 0, 11): "19:20 20:19,21 21:22",
    ("vv5", "female_bodies10", 0, 12): "25:20-22",
    ("vv5", "female_bodies10", 0, 13): "19:20 20:21 21:22 25:20-22",
    ("vv5", "female_bodies10", 0, 15): "25:18 26:17 27:16 28:15,17 29:15",
    ("vv5", "female_bodies10", 1, 1): "23:23 24:23-24 25:25 26:25",
    ("vv5", "female_bodies10", 1, 3): "23:23 24:23-25 25:25",
    ("vv5", "female_bodies10", 1, 4): "23:23 24:23-25 25:25",
    ("vv5", "female_bodies10", 1, 6): "24:23-24 25:25 26:25 45:22 46:22-23 47:23 48:23",
    ("vv5", "female_bodies10", 1, 7): "23:23",
    ("vv5", "female_bodies10", 1, 9): "26:17 27:17-19",
    ("vv5", "female_bodies10", 1, 10): "28:26 29:25-27 30:24-25 31:24",
    ("vv5", "female_bodies10", 1, 13): "28:26 29:25-27 30:24-25 31:24",
    ("vv5", "female_bodies10", 1, 14): "26:17 27:17-19 29:15-16 30:15 31:15",
    ("vv5", "female_bodies11", 3, 4): "43:32 44:31-32 45:31",
    ("vv5", "female_bodies11", 3, 10): "21:26-27 22:26",
    ("vv5", "female_bodies11", 3, 14): "20:28 21:26-27 22:26",
    ("vv5", "female_bodies11", 4, 4): "43:31 44:30-31 45:30",
    ("vv5", "female_bodies11", 6, 0): "18:23-24 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 1): "18:24 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 2): "18:23-24 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 3): "18:23-24 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 4): "18:23 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 5): "17:25 18:23-24 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 6): "17:25 18:24 19:22-24 20:21-22 21:22",
    ("vv5", "female_bodies11", 6, 7): "18:24 19:22-24 20:21-22",
    ("vv5", "female_bodies12", 5, 15): "47:18 48:18 49:18",
    ("vv5", "male_actions00", 2, 8): "25:19-21",
    ("vv5", "male_actions00", 4, 0): "32:15 33:14-15 34:14-15",
    ("vv5", "male_actions00", 4, 8): "18:20 20:16,22,25 21:17 22:15 23:15-16,24-27 24:16,19,24 25:16,18-20 26:17",
    ("vv5", "male_actions00", 4, 9): "28:3-4 29:4-5 30:3-4 31:4 32:5-6 33:5,7",
    ("vv5", "male_actions00", 4, 12): "27:20 28:21 29:22 30:23 31:22",
    ("vv5", "male_actions00", 4, 14): "19:14 21:15 24:18 25:18 26:18 29:19 30:19-20",
    ("vv5", "male_actions00", 4, 16): "22:25 24:15-16,23 25:15-16,24-25 26:14-16,24 27:16,24-26 28:24 29:23-24 30:23",
    ("vv5", "male_actions02", 4, 4): "19:20 20:20-23 21:21-23",
    ("vv5", "male_actions02", 4, 6): "18:20-21 19:21 20:20 21:21",
    ("vv5", "male_actions02", 4, 7): "20:21-23 21:21-23",
    ("vv5", "male_actions02", 4, 8): "13:26 14:25 15:26",
    ("vv5", "male_actions02", 4, 12): "22:23 23:23-24 24:23-25 25:23 30:27-29 31:28-29",
    ("vv5", "male_actions02", 4, 16): "20:16-17 21:17 22:18 23:18 24:18 25:17-18",
    ("vv5", "male_actions02", 6, 8): "21:25 22:25-26 23:27 24:28 33:13 34:12-13",
    ("vv5", "male_actions02", 6, 12): "23:16 24:15 25:14-15 26:14-15",
    ("vv5", "male_actions02", 6, 16): "18:25-26 19:25-28 20:26 21:23 22:24,27 23:24-25,27-28 24:25-26 25:27",
    ("vv5", "male_bodies00", 4, 1): "22:23 23:21-22 24:22-23",
    ("vv5", "male_bodies00", 4, 9): "20:25-27 21:25-26 23:22 24:22 25:22 26:21 27:21-22 28:21 29:22",
    ("vv5", "male_bodies00", 4, 10): "23:22 24:22 25:22 26:21 27:21-22 28:21 29:22",
    ("vv5", "male_bodies00", 4, 11): "18:26 19:27 20:25-27 21:25-26 22:24 23:22 24:22 25:22 26:21 27:21-22 28:21 29:22",
    ("vv5", "male_bodies00", 4, 12): "23:22 24:22 25:22 26:16,21 27:17,21-22 28:16,21 29:16-18,22 30:17",
    ("vv5", "male_bodies00", 4, 13): "20:23 27:21-22 28:21",
    ("vv5", "male_bodies00", 4, 14): "20:27 27:21-22 28:21",
    ("vv5", "male_bodies00", 4, 15): "27:21-22 28:21",
    ("vv5", "male_bodies02", 6, 8): "18:28 19:27-28 20:26 21:25,27",
    ("vv5", "male_bodies02", 6, 9): "18:27 19:27 20:26 21:25,27 41:15 42:15 43:15-17 44:15-16",
    ("vv5", "male_bodies10", 4, 0): "19:16-18 20:16-17,19 21:18-20",
    ("vv5", "male_bodies10", 4, 1): "21:21 22:21 23:21-22 24:22-23 25:22-23 26:21-22 27:21 28:21",
    ("vv5", "male_bodies10", 4, 2): "18:19 19:16-18 20:16-17,19-20 21:18-21 22:21 23:21-22 24:21-23 25:22-23 26:21-22",
    ("vv5", "male_bodies10", 4, 3): "18:19 19:16-18 20:16-17,19 21:18-20 22:21 23:21-22 24:21-23 25:21-23 26:21-22",
    ("vv5", "male_bodies10", 4, 4): "18:19 19:16-18 20:16-17,19-20 21:15,18-21 22:21 23:21-22 24:21-23 25:21-23 26:21-22",
    ("vv5", "male_bodies10", 4, 5): "18:19 19:16-18 20:16-17,19 21:15,18-21 22:21 23:21-22 24:21-23 25:21-23 26:21-22 27:21 28:21",
    ("vv5", "male_bodies10", 4, 7): "18:19 19:16-18 20:16-17,19 21:18-20",
    ("vv5", "male_bodies10", 4, 11): "20:21-23 21:20",
    ("vv5", "male_bodies10", 4, 12): "26:23 27:21-22 28:22 29:21",
    ("vv5", "male_bodies10", 4, 13): "20:21-23 21:20",
    ("vv5", "male_bodies10", 4, 14): "23:18 24:18 25:17",
    ("vv5", "male_bodies10", 4, 15): "21:28 22:28 23:27",
    ("vv5", "male_bodies12", 6, 1): "19:22 20:21-22 21:21-22",
    ("vv5", "male_bodies12", 6, 2): "19:22 20:21-22 21:21-22",
    ("vv5", "male_bodies12", 6, 3): "19:22 20:21-22 21:21-22",
    ("vv5", "male_bodies12", 6, 4): "19:22 20:21-22 21:21-22",
    ("vv5", "male_bodies12", 6, 5): "19:22 20:21-22 21:21-22",
    ("vv5", "male_bodies12", 6, 6): "19:22 20:21-22 21:21-22",
    ("vv5", "male_bodies12", 6, 7): "19:22 20:21-22 21:21-22",
}
REVIEWED_ROWS = 30          # the 31st kept row (VV5 woman 27's anklet) is all in the jewelry list already
REVIEWED_FRAMES = 147
REVIEWED_PIXELS = 1066


def sheets():
    return L.sheets(MARKS)


def pixels(game, stem, shape):
    """Every listed pixel of one sheet, as a mask of `shape`."""
    return L.pixels(MARKS, game, stem, shape)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, default=ROOT / "research" / "game-images")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    G.S.IMAGES = args.images
    for game, stem in sheets():
        folder = args.marks / game / stem
        mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3]
        out = pixels(game, stem, mask.shape)
        frames = sum(1 for k in MARKS if k[:2] == (game, stem))
        print(f"{game} {stem}: {frames} frames, {int((out & (mask > 0)).sum())} marking pixels out", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                Image.fromarray(G.S.white(np.where(out, 0, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
