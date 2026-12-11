"""The v1.35.103 gate, 2026-12-10: each VV4/VV5 eye's white is a neat shape like the other eye mirrored.

The owner, 2026-12-10, of VV4 The Tree of Life male_heads10 row 20 frame 5 on the Ebony tone: "fix this guy's eyes.
the right one should be like the left. same for all heads", and then "i mean the right eye is not a neat circle like
the left one. and the smeared eye too."  On Ebony his left eye is a neat white round the green iris; the white of the
right one ran on across the bridge of the nose, and a light cream pixel under the left one smeared it.  The owner,
the same day: "the eye whites are already correct so the rest of the light pixels are skin" -- so no eye white grows
past what the stock art draws.

SMEARS lists the light pixels (left out of the mark) made skin, by sheet, row and frame ("y:x0-x1,x2 ..." in the
frame's own cell).  Candidates, per head frame of the twelve VV4/VV5 head sheets, with both eyes found (an iris blob
with a dark or colored heart and light on its row) and paired at one height:
  - the strip between the eyes: on a row where unmarked light runs unbroken from one iris to the other, the light
    further from each iris than the widest outer white of either eye (that row or the next) -- so each eye keeps on
    its inner side what the other eye mirrored keeps on its outer side; both eyes must show an outer white, and the
    cut must leave the two whites apart;
  - a frontal face only: a cream pixel (chroma 0.045 or more, never a hueless white) right under an iris where the
    other eye, mirrored, has no light.
Each changed frame was looked at, 6x (stock | Ebony before | after | Porcelain before | after | Ebony after on the
eyes); doubtful ones were left out (profiles, a pixel by the face's edge, face paint and masks, hair, and cuts that
left a ragged white).  No stock eye white was found toned (the gate audit's "eye whites toned" is 0 on VV4/VV5), so
nothing is untoned.  Irises, pupils, brows, lashes, the drawn lid line, hair, headbands, masks, face paint and lips
are never in the list.

The pixels go in at the sprite's own alpha on mask.png and every tone layer; nothing else changes.  The audit counts
them only as owner-approved exceptions (skin_marks_audit.owner_eye_smears).  The manifest is pinned again.

    python scripts/skin_gate_eyes_vv45_2026_12_10.py [--write]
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

SMEARS = {
    ("vv4", "BigHeads00", 0, 4): "44:50,52",
    ("vv4", "BigHeads00", 2, 4): "39:44-46 40:45 41:45 46:35",
    ("vv4", "BigHeads00", 4, 4): "46:51-53",
    ("vv4", "BigHeads00", 5, 5): "45:32",
    ("vv4", "BigHeads00", 7, 1): "43:50",
    ("vv4", "BigHeads00", 7, 5): "47:34",
    ("vv4", "BigHeads00", 10, 4): "47:51",
    ("vv4", "BigHeads00", 10, 5): "50:44,47",
    ("vv4", "BigHeads00", 15, 3): "39:47-49 40:47-49 41:48",
    ("vv4", "BigHeads00", 15, 4): "39:44-46 40:44-46",
    ("vv4", "BigHeads00", 20, 1): "45:39-40",
    ("vv4", "BigHeads00", 22, 4): "37:42-44 38:43-45 39:44-45 40:44",
    ("vv4", "BigHeads00", 23, 5): "40:41 41:41",
    ("vv4", "BigHeads10", 0, 4): "44:50,52",
    ("vv4", "BigHeads10", 5, 5): "45:32",
    ("vv4", "BigHeads10", 7, 1): "43:50",
    ("vv4", "BigHeads10", 8, 5): "45:41",
    ("vv4", "BigHeads10", 15, 3): "39:47-49 40:47-49 41:48",
    ("vv4", "BigHeads10", 15, 4): "39:44-46 40:44-46",
    ("vv4", "BigHeads10", 22, 4): "37:42-44 38:43-45 39:44-45 40:44",
    ("vv4", "BigHeads10", 23, 5): "40:41",
    ("vv4", "female_heads00", 3, 5): "17:21-22 18:21",
    ("vv4", "female_heads00", 13, 6): "23:21",
    ("vv4", "female_heads00", 15, 4): "19:23-24 20:23-24 22:21",
    ("vv4", "female_heads00", 24, 5): "23:25",
    ("vv4", "female_heads00", 26, 5): "23:23",
    ("vv4", "female_heads10", 3, 5): "17:21-22 18:21",
    ("vv4", "female_heads10", 15, 4): "19:23-24 20:23-24 22:21",
    ("vv4", "female_heads10", 24, 5): "23:25",
    ("vv4", "male_heads00", 0, 5): "23:20-21",
    ("vv4", "male_heads00", 2, 5): "23:22-23",
    ("vv4", "male_heads00", 5, 5): "26:21",
    ("vv4", "male_heads00", 11, 5): "22:20 23:20",
    ("vv4", "male_heads00", 12, 6): "22:17",
    ("vv4", "male_heads00", 17, 5): "22:20",
    ("vv4", "male_heads00", 22, 5): "25:26",
    ("vv4", "male_heads00", 26, 5): "26:18",
    ("vv4", "male_heads10", 0, 5): "23:20-21",
    ("vv4", "male_heads10", 2, 5): "23:22-23",
    ("vv4", "male_heads10", 5, 5): "26:21",
    ("vv4", "male_heads10", 10, 5): "23:18",
    ("vv4", "male_heads10", 11, 5): "22:20 23:20",
    ("vv4", "male_heads10", 12, 6): "22:17",
    ("vv4", "male_heads10", 15, 5): "23:26",
    ("vv4", "male_heads10", 17, 5): "22:20",
    ("vv4", "male_heads10", 20, 5): "22:21-22 23:21-22 24:19",
    ("vv4", "male_heads10", 21, 5): "24:18-19",
    ("vv4", "male_heads10", 22, 5): "25:26",
    ("vv4", "male_heads10", 26, 5): "26:18",
    ("vv5", "BigHeads00", 0, 4): "44:47,49",
    ("vv5", "BigHeads00", 2, 5): "37:35-36 38:36-38 39:36-37 40:35-38",
    ("vv5", "BigHeads00", 3, 1): "45:38",
    ("vv5", "BigHeads00", 4, 4): "46:48-50",
    ("vv5", "BigHeads00", 7, 1): "43:47",
    ("vv5", "BigHeads00", 10, 4): "47:48",
    ("vv5", "BigHeads00", 15, 3): "39:44-46 40:43-47 41:44-46",
    ("vv5", "BigHeads00", 15, 4): "39:40-44 40:40-44 44:47",
    ("vv5", "BigHeads00", 17, 2): "41:28",
    ("vv5", "BigHeads00", 20, 1): "45:36-37",
    ("vv5", "BigHeads00", 22, 4): "37:39-41 38:40-42 39:41-42 40:41",
    ("vv5", "BigHeads00", 23, 5): "40:38 41:38",
    ("vv5", "BigHeads10", 0, 4): "44:47,49",
    ("vv5", "BigHeads10", 2, 5): "37:35-36 38:36-38 39:36-37 40:35-38",
    ("vv5", "BigHeads10", 4, 4): "46:48-50,52",
    ("vv5", "BigHeads10", 6, 1): "41:43",
    ("vv5", "BigHeads10", 6, 5): "43:29",
    ("vv5", "BigHeads10", 7, 1): "43:47",
    ("vv5", "BigHeads10", 10, 4): "47:48",
    ("vv5", "BigHeads10", 15, 4): "44:47",
    ("vv5", "BigHeads10", 17, 2): "41:28",
    ("vv5", "BigHeads10", 20, 1): "45:36-37",
    ("vv5", "BigHeads10", 22, 4): "37:39-41 38:40-42 39:41-42 40:41",
    ("vv5", "BigHeads10", 24, 1): "46:39",
    ("vv5", "BigHeads10", 24, 4): "46:45",
    ("vv5", "female_heads00", 3, 5): "17:21-22 18:21",
    ("vv5", "female_heads00", 14, 6): "21:18-19",
    ("vv5", "female_heads00", 15, 4): "19:23-24 20:23-24",
    ("vv5", "female_heads00", 26, 5): "23:23",
    ("vv5", "female_heads10", 14, 6): "21:18-19",
    ("vv5", "female_heads10", 26, 5): "23:23",
    ("vv5", "male_heads00", 0, 5): "23:20-21",
    ("vv5", "male_heads00", 2, 5): "23:22-23",
    ("vv5", "male_heads00", 5, 5): "26:21",
    ("vv5", "male_heads00", 6, 5): "24:20-21",
    ("vv5", "male_heads00", 11, 5): "22:20 23:20",
    ("vv5", "male_heads00", 12, 6): "22:17",
    ("vv5", "male_heads00", 17, 5): "22:20",
    ("vv5", "male_heads00", 21, 5): "24:18-19",
    ("vv5", "male_heads00", 22, 5): "25:26",
    ("vv5", "male_heads00", 26, 5): "26:18",
    ("vv5", "male_heads10", 0, 5): "23:20-21",
    ("vv5", "male_heads10", 2, 5): "23:22-23",
    ("vv5", "male_heads10", 5, 5): "26:21",
    ("vv5", "male_heads10", 6, 5): "24:20-21",
    ("vv5", "male_heads10", 10, 5): "23:18",
    ("vv5", "male_heads10", 11, 5): "22:20 23:20",
    ("vv5", "male_heads10", 12, 6): "22:17",
    ("vv5", "male_heads10", 15, 5): "23:26",
    ("vv5", "male_heads10", 17, 5): "22:20",
    ("vv5", "male_heads10", 20, 5): "22:21-22 23:21-22 24:19",
    ("vv5", "male_heads10", 21, 5): "24:18-19",
    ("vv5", "male_heads10", 22, 5): "25:26",
    ("vv5", "male_heads10", 26, 5): "26:18",
}
REVIEWED_FRAMES = 103
REVIEWED_PIXELS = 263


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, default=ROOT / "research" / "game-images")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    G.S.IMAGES = args.images
    for game, stem in L.sheets(SMEARS):
        folder = args.marks / game / stem
        alpha = G.stock(game, stem)[..., 3]
        mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3]
        put = L.pixels(SMEARS, game, stem, mask.shape) & (alpha > 0)
        frames = sum(1 for k in SMEARS if k[:2] == (game, stem))
        print(f"{game} {stem}: {frames} frames, {int((put & (mask == 0)).sum())} eye smear pixels in", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                full = 255 if leaf == "mask.png" else alpha
                Image.fromarray(G.S.white(np.where(put, full, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()