"""The re-tone of 2026-12-13: light face pixels by the eyes and on a forehead that were left untoned are skin
(VV4/VV5 head sheets).

The owner's face rule (2026-12-04): only the eyes, brows, lips and hair stay untoned.  The owner, 2026-12-10: "the eye
whites are already correct so the rest of the light pixels are skin" (light forehead pixels are skin), and
2026-12-11: "Make sure all light spots are covered on the face!!!" (no lone specks).  The Virtual Villagers chat
applied these pixels under those rules; the owner did not pick or review them one by one.

RETONE lists the pixels made skin, by sheet, row and frame ("y:x0-x1,x2 ..." in the frame's own cell).  They are the
pixels the release audit (scripts/skin_marks_audit.py) newly counted as "light left out" between 2026-12-08 and
2026-12-13 that are neither an eye, a brow, a lip, hair nor jewelry, each checked by eye (stock | the 12-08 mark | the
mark before this | after, zoomed; notes/skin-retone-43/):
  (a) 37 cream pixels (the audit's chroma 0.05 or more: skin by the 12-10 sweep's own rule, which no eye white
      reaches) at the bridge of the nose, under the eyes and one on a forehead, which the owner's heads gate of
      2026-12-08 (scripts/skin_gate_owner_heads_2026_12_08.py, pass D) took out as an eye's white;
  (b) 6 lone light pixels at the bridge of the nose, never toned, left as specks when the 12-10 sweep and the 12-11
      light spots toned the skin round them;
  (c) 15 more light pixels of the same spots, joined to a listed pixel (the rest of a cream bar under an eye, a
      second bridge pixel, the top of the forehead spot), so that no lone speck is left when the listed pixel is
      toned (the audit found two).
The eye whites inside an eye that pass D took out (among them New Believers' man 22: "Fix the guys right eye too"),
the pixels the 12-10 sweep and the 12-11 light spots hold for the owner (their DOUBTFUL), hair, and jewelry and wraps
stay as they are.

The pixels go in at the sprite's own alpha on mask.png and every tone layer; nothing else changes.  The audit counts
them only as owner-approved exceptions (skin_marks_audit.owner_retone), which here means covered by the
owner's rules above, not approved pixel by pixel.  The manifest is pinned again.

    python scripts/skin_gate_retone_2026_12_13.py [--write]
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

QUOTE = "Make sure all light spots are covered on the face!!!"
DATE = "2026-12-13"

RETONE = {
    # (a) cream skin at the bridge of the nose, under the eyes and one forehead pixel, untoned on 2026-12-08 by
    # skin_gate_owner_heads_2026_12_08 pass D ("an eye's white marked as skin"), with the rest of the same spot
    ("vv4", "BigHeads10", 24, 0): "48:37",
    ("vv4", "female_heads00", 0, 5): "23:23",
    ("vv4", "female_heads00", 7, 6): "21:17",
    ("vv4", "female_heads00", 16, 7): "18:23",
    ("vv4", "female_heads00", 26, 5): "20:22",
    ("vv4", "female_heads10", 0, 5): "23:23",
    ("vv4", "female_heads10", 0, 7): "18:21",
    ("vv4", "female_heads10", 7, 6): "21:17",
    ("vv4", "female_heads10", 14, 7): "21:16",
    ("vv4", "female_heads10", 16, 4): "23:24",
    ("vv4", "female_heads10", 19, 7): "18:25",
    ("vv4", "female_heads10", 22, 2): "24:20",
    ("vv4", "female_heads10", 29, 2): "24:17",
    ("vv4", "male_heads00", 12, 2): "23:20",
    ("vv4", "male_heads00", 12, 4): "22:22 23:21",
    ("vv4", "male_heads00", 12, 5): "23:19",
    ("vv4", "male_heads00", 18, 7): "12:24",
    ("vv4", "male_heads10", 12, 2): "23:20",
    ("vv4", "male_heads10", 12, 4): "22:22 23:21",
    ("vv4", "male_heads10", 12, 5): "23:19",
    ("vv4", "male_heads10", 18, 7): "12:24",
    ("vv5", "BigHeads00", 19, 5): "45:27-28",
    ("vv5", "BigHeads00", 23, 3): "29:49 30:49",
    ("vv5", "BigHeads10", 12, 0): "44:37-41",
    ("vv5", "BigHeads10", 18, 1): "46:37",
    ("vv5", "BigHeads10", 18, 2): "49:44-45",
    ("vv5", "BigHeads10", 24, 0): "48:34",
    ("vv5", "female_heads00", 0, 5): "23:23,26",
    ("vv5", "female_heads00", 7, 6): "21:17",
    ("vv5", "male_heads00", 12, 2): "23:20",
    ("vv5", "male_heads00", 12, 4): "22:22 23:21",
    ("vv5", "male_heads00", 12, 5): "23:19",
    ("vv5", "male_heads10", 12, 2): "23:20",
    ("vv5", "male_heads10", 12, 4): "22:22 23:21",
    ("vv5", "male_heads10", 12, 5): "23:19",
    ("vv5", "male_heads10", 28, 7): "16:22",
    # (b) lone light specks at the bridge of the nose, never toned, closed in by the 12-10 and 12-11 toning, with the
    # bridge pixel above each that pass D took out
    ("vv4", "BigHeads00", 22, 4): "35:42 36:43",
    ("vv4", "BigHeads10", 22, 4): "35:42 36:43",
    ("vv5", "BigHeads00", 15, 4): "38:41",
    ("vv5", "BigHeads00", 22, 4): "35:39 36:40",
    ("vv5", "BigHeads10", 10, 1): "43:43",
    ("vv5", "BigHeads10", 22, 4): "35:39 36:40",
}
REVIEWED_FRAMES = 42
REVIEWED_PIXELS = 58


def sheets():
    return L.sheets(RETONE)


def pixels(game, stem, shape):
    """Every listed pixel of one sheet, as a mask of `shape`."""
    return L.pixels(RETONE, game, stem, shape)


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
        frames = sum(1 for k in RETONE if k[:2] == (game, stem))
        print(f"{game} {stem}: {frames} frames, {int((put & (mask == 0)).sum())} light pixels in", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                full = 255 if leaf == "mask.png" else alpha
                Image.fromarray(G.S.white(np.where(put, full, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
