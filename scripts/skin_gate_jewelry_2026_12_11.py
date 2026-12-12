"""Jewelry and fur wraps, 2026-12-11: bands, anklets, bracelets and wraps that had been toned with the skin are
untoned, fully, on VV1-VV5 body and action sheets; the skin stays toned up to the band's edge.

The owner, 2026-12-11:
  - VV5 BigBodies row 14 frame 1, the dark wrist bands: "JEWELRY" -- every band pixel on both wrists and the ankle,
    in every frame where the same bands appear;
  - VV4 man 28 (male_bodies12 row 8, male_actions02 row 8): the cream pieces on the shins and feet are "FUR WRAPS";
    they stay untoned and the skin around them stays toned;
  - VV5 female_bodies12 row 4: "you toned her orange anklet and bracelet by mistake"; the pale shape behind the
    shoulder is her shoulder and arm and stays toned.  Then every VV1-VV5 body and action sheet was swept for other
    orange or colored bands toned with the skin.

BANDS lists the pixels untoned, by sheet, row and frame ("y:x0-x1,x2 ..." in the frame's own cell).  Per frame:
a toned pixel is a band candidate when its color is not skin (a saturated orange or amber, a dark purple or maroon,
a blue or green), the candidates join into pieces of 3 pixels or more, and a piece is a band only when at least 70%
of the opaque pixels around it are toned skin (a band crosses the skin; a cloth edge does not); the band's blended
edge pixels, nearer the band's color than the skin's, join it.  For man 28 the wraps are the untoned fur closed over
its own 2-pixel gaps (holes filled) in the lower half of the frame, and the toned specks inside it.  Every frame was
rendered (stock | Ebony now | Ebony after) and checked by eye; frames held there are in DOUBTFUL, never written.

The pixels come out of mask.png and every tone layer (alpha 0); nothing else changes.  The manifest is pinned again.

    python scripts/skin_gate_jewelry_2026_12_11.py [--write]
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

QUOTE = "you toned her orange anklet and bracelet by mistake"
DATE = "2026-12-11"

BANDS = {
    ("vv1", "female_actions00", 4, 5): "26:25-27 27:26",
    ("vv1", "female_bodies10", 9, 6): "17:15 18:13-14 19:13-14",
    ("vv1", "female_bodies10", 9, 12): "44:14 45:14-16 46:15-17",
    ("vv1", "male_bodies10", 1, 4): "27:25,27 28:24-27 29:24-25",
    ("vv1", "male_bodies10", 6, 9): "47:24 48:24 49:23-25 50:22-26 51:21,23-27 52:24-26 53:25",
    ("vv1", "male_bodies10", 6, 13): "45:28 46:27-28 47:26-29 48:24-29 49:26-30 50:27-29 51:28",
    ("vv3", "male_bodies02", 9, 12): "34:15 35:14-15 36:13-16 37:14-16 38:15-16",
    ("vv3", "male_bodies12", 9, 6): "33:27 34:27 35:26-27 36:26-27 37:26-28 38:26-28",
    ("vv4", "female_actions00", 2, 13): "53:23 54:24 55:23-24 56:24",
    ("vv4", "female_actions00", 2, 14): "14:32 15:32-33 16:32-33",
    ("vv4", "female_actions01", 7, 0): "35:16,20 36:17-19",
    ("vv4", "female_actions01", 7, 1): "35:18-19 36:17-18",
    ("vv4", "female_actions01", 9, 15): "15:34 16:33-34 17:34",
    ("vv4", "female_actions02", 7, 14): "20:23-24,27-29 21:23,28-29",
    ("vv4", "female_actions02", 8, 16): "25:10 26:10-11,13-14 27:12 28:12 29:13",
    ("vv4", "female_bodies00", 2, 3): "31:30 32:30-31 33:31-32",
    ("vv4", "female_bodies00", 5, 0): "16:23 17:23 18:21-22 19:21 20:21 21:20",
    ("vv4", "female_bodies00", 5, 1): "16:23 17:23 18:21-22 19:21 20:21 21:20",
    ("vv4", "female_bodies00", 5, 2): "18:21-22 19:21 20:21 21:20",
    ("vv4", "female_bodies00", 5, 3): "18:21-22 19:21 20:21 21:20",
    ("vv4", "female_bodies00", 5, 6): "16:23 17:23 18:21-22 19:21 20:21 21:20",
    ("vv4", "female_bodies11", 8, 1): "27:16-17 28:16-18 29:16-18 30:13,15-18 31:14,17 32:18",
    ("vv4", "male_actions00", 2, 8): "21:12-15 22:13-15 23:13",
    ("vv4", "male_actions01", 7, 8): "19:15-16 20:16-17 21:14-17 22:15-17,19 23:15-17,20 24:16,18-20,22 25:18-23 26:19,21 27:19",
    ("vv4", "male_actions02", 8, 0): "39:13 40:12 41:10-11 42:10 50:29 51:19,26",
    ("vv4", "male_actions02", 8, 1): "48:31 50:29 51:26 53:23,29",
    ("vv4", "male_actions02", 8, 2): "33:16 34:15-16 35:15-17 36:13-18 37:15-18 40:14,19-21 41:19-21 42:19-21 43:20-21 44:20 51:23 53:27-29",
    ("vv4", "male_actions02", 8, 3): "35:14 36:14-16 37:12-17 38:14-17 39:15 40:14 41:18-21 42:19-21 43:19-21 44:20-21 50:29 53:23,29",
    ("vv4", "male_actions02", 8, 4): "53:25-26 57:18 58:18,25",
    ("vv4", "male_actions02", 8, 5): "53:25-26 56:24 57:18 58:18,25",
    ("vv4", "male_actions02", 8, 6): "53:25-26 57:18 58:18,25",
    ("vv4", "male_actions02", 8, 7): "53:25-26 56:24 57:18 58:18,25",
    ("vv4", "male_actions02", 8, 8): "34:11 41:28,30",
    ("vv4", "male_actions02", 8, 9): "47:32 48:30,32-34 50:29",
    ("vv4", "male_actions02", 8, 10): "50:7 51:7,10 52:8-9 53:8-9,22 54:8,19,21-22 55:18-19",
    ("vv4", "male_actions02", 8, 11): "47:22 51:14 52:14-15",
    ("vv4", "male_actions02", 8, 12): "48:18-19 49:19 50:19 51:31",
    ("vv4", "male_actions02", 8, 13): "49:29 51:28 53:23,26 54:24,26",
    ("vv4", "male_actions02", 8, 14): "55:17,19,22-25",
    ("vv4", "male_actions02", 8, 15): "45:22 46:22 56:22",
    ("vv4", "male_actions02", 8, 16): "50:19 51:17,19,26-29",
    ("vv4", "male_bodies11", 9, 15): "33:24-25 34:20-24",
    ("vv4", "male_bodies12", 0, 0): "20:24 21:22-23 22:22-23 23:22",
    ("vv4", "male_bodies12", 0, 1): "21:22-23 22:22-23",
    ("vv4", "male_bodies12", 0, 2): "21:22-23 22:22-23 23:22",
    ("vv4", "male_bodies12", 0, 3): "21:22-23 22:22-23",
    ("vv4", "male_bodies12", 0, 4): "21:22-23 22:22-23",
    ("vv4", "male_bodies12", 0, 5): "20:24 21:22-23 22:22-23 23:22 24:23 25:23 26:20-22 27:20-22 28:21",
    ("vv4", "male_bodies12", 0, 6): "21:22-23 22:22-23",
    ("vv4", "male_bodies12", 0, 7): "20:24 21:22-23 22:22-23 23:22",
    ("vv4", "male_bodies12", 6, 3): "23:23-24,26 24:23-25,27 25:22",
    ("vv4", "male_bodies12", 8, 0): "44:35 45:33-34 46:32,34 47:32 48:32 52:10-13 53:12,14",
    ("vv4", "male_bodies12", 8, 1): "42:35-36 51:22 52:19-20",
    ("vv4", "male_bodies12", 8, 2): "47:28 48:24,27 50:24",
    ("vv4", "male_bodies12", 8, 3): "34:8 49:27 50:24-26 51:23 52:16-17",
    ("vv4", "male_bodies12", 8, 4): "43:30 45:30 46:29 47:29 48:28 51:16 52:16 53:17 55:20",
    ("vv4", "male_bodies12", 8, 5): "42:29 43:30 50:24 51:20,24 52:22,24",
    ("vv4", "male_bodies12", 8, 6): "49:25-27",
    ("vv4", "male_bodies12", 8, 7): "47:28,30 48:29-30 51:14 52:14",
    ("vv4", "male_bodies12", 8, 8): "54:30 55:30 56:31 57:31",
    ("vv4", "male_bodies12", 8, 9): "49:22 50:22,24 52:24",
    ("vv4", "male_bodies12", 8, 10): "49:30 50:30 52:27 53:27-28",
    ("vv4", "male_bodies12", 8, 11): "50:17 53:28,30 55:32",
    ("vv4", "male_bodies12", 8, 12): "48:16 49:17 50:19 51:19 52:21 53:34",
    ("vv4", "male_bodies12", 8, 13): "46:33 51:22 52:22 53:22 54:23,25",
    ("vv4", "male_bodies12", 8, 14): "49:28 51:30 52:31-32 53:26 55:29",
    ("vv4", "male_bodies12", 8, 15): "55:28 57:32",
    ("vv5", "BigBodies", 14, 1): "55:29 56:29-30 57:28-31 58:26-28 59:25-27 60:26 61:26",
    ("vv5", "BigBodies", 16, 1): "64:32-33 65:33 66:33",
    ("vv5", "BigBodies", 24, 1): "35:49 36:50-52 37:50-52 38:50-51 39:50-52 40:52 41:52",
    ("vv5", "BigBodies", 26, 1): "53:58-59 54:59-60 55:60,62 56:59-63",
    ("vv5", "female_actions00", 0, 3): "33:24 34:23 35:23",
    ("vv5", "female_actions00", 0, 12): "22:13 23:14 24:13-15 25:14",
    ("vv5", "female_actions00", 0, 13): "17:19 18:18-19 19:18-19",
    ("vv5", "female_actions00", 0, 14): "19:23 20:24-25",
    ("vv5", "female_actions00", 6, 13): "59:18 60:18 61:17-18",
    ("vv5", "female_actions01", 4, 15): "11:11 12:8-11,31-32 13:32",
    ("vv5", "female_actions01", 5, 5): "24:25-27 25:26",
    ("vv5", "female_actions01", 5, 7): "24:25-27 25:26",
    ("vv5", "female_actions01", 5, 12): "28:23-25 29:25-29 30:25-28",
    ("vv5", "female_actions02", 4, 10): "18:34 19:34-35 20:35 21:35",
    ("vv5", "female_actions02", 4, 11): "23:23 24:23,25 25:23-25 26:23-24",
    ("vv5", "female_actions02", 4, 13): "24:13 25:13 26:12-13 27:11-12 28:11",
    ("vv5", "female_actions02", 4, 14): "16:11-12 17:11-13 18:11,13 19:11",
    ("vv5", "female_bodies00", 5, 0): "16:23 17:23 18:21-22 19:21 20:21 21:20",
    ("vv5", "female_bodies00", 5, 1): "16:23 17:23 18:21-22 19:21 20:21 21:20",
    ("vv5", "female_bodies00", 5, 2): "18:21-22 19:21 20:21 21:20",
    ("vv5", "female_bodies00", 5, 3): "18:21-22 19:21 20:21 21:20",
    ("vv5", "female_bodies00", 5, 6): "16:23 17:23 18:21-22 19:21 20:21 21:20",
    ("vv5", "female_bodies00", 6, 0): "18:23 19:23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 1): "18:19-20,23 19:20,23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 2): "18:23 19:23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 3): "18:20,23 19:20,23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 4): "18:23 19:23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 5): "18:23 19:23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 6): "18:23 19:23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies00", 6, 7): "18:23 19:23 20:20-22 21:18-19,21 22:18,21 23:20",
    ("vv5", "female_bodies01", 8, 3): "30:28,30 31:28-29",
    ("vv5", "female_bodies01", 8, 5): "30:29 31:28-29 32:27",
    ("vv5", "female_bodies01", 8, 8): "28:10-12 29:12 30:12",
    ("vv5", "female_bodies01", 9, 8): "43:25 44:25 45:25 46:25",
    ("vv5", "female_bodies02", 4, 1): "51:21-24 52:22-24",
    ("vv5", "female_bodies02", 4, 2): "31:28 32:27-28 33:27-29 34:29",
    ("vv5", "female_bodies02", 4, 3): "31:28-30 32:29",
    ("vv5", "female_bodies02", 4, 4): "29:29 30:30 31:28-30 32:29",
    ("vv5", "female_bodies02", 4, 8): "19:18-19 20:18-20 21:20-22 22:21 23:21 30:13 31:10-12 32:11-12 33:13",
    ("vv5", "female_bodies02", 4, 10): "51:16-20 52:16 53:16",
    ("vv5", "female_bodies02", 5, 6): "55:16 56:14-15",
    ("vv5", "female_bodies02", 7, 6): "53:18 54:16-17",
    ("vv5", "female_bodies10", 0, 4): "17:17-18 18:17 19:16",
    ("vv5", "female_bodies10", 0, 5): "17:16-18 18:15,17 19:16",
    ("vv5", "female_bodies10", 1, 7): "24:23-25 25:24-25 26:24-25",
    ("vv5", "female_bodies10", 6, 13): "19:20 20:18-20 21:19 22:19 23:20",
    ("vv5", "female_bodies10", 7, 4): "24:26-27 25:28 26:27",
    ("vv5", "female_bodies10", 7, 11): "13:22-23 14:24",
    ("vv5", "female_bodies10", 7, 12): "13:22-23 14:24",
    ("vv5", "female_bodies10", 7, 13): "13:22-23 14:24 53:35 54:35 55:35 56:35",
    ("vv5", "female_bodies10", 7, 14): "13:22-23 14:24",
    ("vv5", "female_bodies10", 7, 15): "13:22-23 14:24",
    ("vv5", "female_bodies11", 1, 11): "38:18 39:18 40:18 41:18 42:18",
    ("vv5", "female_bodies11", 1, 13): "37:18 38:18 39:18 40:18 41:18 42:18 43:17",
    ("vv5", "female_bodies12", 4, 0): "17:25 18:25-26 19:24-25 20:23-24 21:20,22-23 22:21-22 23:22-23 50:12 51:12 52:12-17 53:13-16",
    ("vv5", "female_bodies12", 4, 1): "15:20 16:18-19 17:17-18,25 18:17,25-26 19:16-17,24-25 20:18,23-24 21:19-20,22-23 22:20-22 23:22-23 49:22 50:17,21-22 51:17-21 52:17-20",
    ("vv5", "female_bodies12", 4, 2): "19:24-25 20:23-24 21:22",
    ("vv5", "female_bodies12", 4, 3): "19:24 20:23-24 21:22",
    ("vv5", "female_bodies12", 4, 4): "19:24 20:23-24 21:22",
    ("vv5", "female_bodies12", 4, 5): "19:24 20:23-24 21:22",
    ("vv5", "female_bodies12", 4, 6): "16:18 17:17-18 18:17,25-26 19:17,24-25 20:18,23-24 21:19-20,22 22:20-22 23:22",
    ("vv5", "female_bodies12", 4, 7): "19:24 20:23-24 21:22-23",
    ("vv5", "female_bodies12", 4, 11): "20:17-20 21:19-21 22:21-22",
    ("vv5", "female_bodies12", 4, 12): "19:18 20:17-20 21:19-21",
    ("vv5", "female_bodies12", 4, 13): "19:18 20:17-20 21:16",
    ("vv5", "female_bodies12", 6, 5): "21:23-24 22:22",
    ("vv5", "male_actions00", 2, 8): "21:12-15 22:13-15 23:13",
    ("vv5", "male_actions00", 4, 7): "30:28 31:29-30 32:30",
    ("vv5", "male_actions00", 4, 8): "18:21 19:19,22 20:17-18,23-24 21:16,19,24-25",
    ("vv5", "male_actions00", 4, 9): "30:10-11 31:10 32:11-12 33:10-11 34:9-10",
    ("vv5", "male_actions00", 4, 11): "22:28 23:27 24:27,29 25:25,28 26:26,28 27:25,27-28 28:23-24 29:23-24 30:23",
    ("vv5", "male_actions00", 4, 14): "20:14 21:14 22:15 23:19-20 24:19",
    ("vv5", "male_actions00", 4, 16): "22:23 23:24-25 24:25",
    ("vv5", "male_actions02", 3, 15): "50:19-20 51:20",
    ("vv5", "male_actions02", 8, 13): "48:24 49:24-25 50:25-26",
    ("vv5", "male_actions02", 9, 11): "23:24 24:23,25 25:24,26 26:27",
    ("vv5", "male_actions02", 9, 13): "18:19,21-22 19:19-20",
    ("vv5", "male_actions02", 9, 15): "50:20 51:20 52:20 53:20",
    ("vv5", "male_actions02", 9, 16): "18:19 19:20 20:19,22 21:20-22 22:19,22 23:20",
    ("vv5", "male_bodies00", 4, 4): "28:26 29:25-26 30:25",
    ("vv5", "male_bodies00", 4, 10): "19:27 20:25-27 21:25-26 22:27",
    ("vv5", "male_bodies00", 4, 13): "20:24-27 21:23-25 22:23 23:22 24:22 25:22 26:21",
    ("vv5", "male_bodies00", 4, 14): "20:24-26 21:23-25 22:23 23:22 24:22 25:22 26:21",
    ("vv5", "male_bodies00", 4, 15): "20:24-27 21:23-27 22:23,27 23:22 24:22 25:22 26:21",
    ("vv5", "male_bodies02", 8, 14): "26:29 27:29 28:27-29 29:28 30:27-28 31:27",
    ("vv5", "male_bodies11", 9, 15): "33:24-25 34:20-24",
    ("vv5", "male_bodies12", 0, 0): "21:22-23 22:22-23 23:22",
    ("vv5", "male_bodies12", 0, 1): "21:22-23 22:22-23",
    ("vv5", "male_bodies12", 0, 2): "21:22-23 22:22-23 23:22",
    ("vv5", "male_bodies12", 0, 3): "21:22-23 22:22-23",
    ("vv5", "male_bodies12", 0, 4): "21:22-23 22:22",
    ("vv5", "male_bodies12", 0, 5): "20:24 21:22-23 22:22-23 23:22 24:23 25:23 26:20-22 27:20-22 28:21",
    ("vv5", "male_bodies12", 0, 6): "21:22-23 22:22-23",
    ("vv5", "male_bodies12", 0, 7): "20:24 21:22-23 22:22-23 23:22",
    ("vv5", "male_bodies12", 6, 3): "23:23-24,26 24:23-25,27 25:22",
    ("vv5", "male_bodies12", 7, 9): "51:25 52:22-26 53:23,26-27 54:25-27",
}
REVIEWED_FRAMES = 163
REVIEWED_PIXELS = 1255

# Held, never written: found by the sweep but not clearly a band.  VV5 man 4's chest markings (male_bodies10 row 4)
# were held here until the owner named them body art (2026-12-11); they are in
# scripts/skin_gate_body_marks_2026_12_11.py now.
DOUBTFUL = {}
DOUBTFUL_FRAMES = 0
DOUBTFUL_PIXELS = 0


def sheets():
    return L.sheets(BANDS)


def pixels(game, stem, shape):
    """Every listed pixel of one sheet, as a mask of `shape`."""
    return L.pixels(BANDS, game, stem, shape)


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
        frames = sum(1 for k in BANDS if k[:2] == (game, stem))
        print(f"{game} {stem}: {frames} frames, {int((out & (mask > 0)).sum())} band pixels out", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                Image.fromarray(G.S.white(np.where(out, 0, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
