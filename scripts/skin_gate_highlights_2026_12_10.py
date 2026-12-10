"""The v1.35.103 gate, 2026-12-10: light highlights of the skin left untoned are toned.

The owner kept finding "bright pixels in skin": on a dark tone a lit pixel of a limb or a face that the mark left out
stays the game's own cream or white (a toe, the rim light along a foot, a speck on the forehead or the bridge of the
nose).  The face mask rule (the owner, 2026-12-04) is that only the eyes, brows, lips and hair stay untoned; cheeks
and highlights are skin.

Every pixel listed here was looked at, 6x (stock | Ebony | Porcelain, before and after), and is a light pixel that
the marked skin closes in:

HIGHLIGHTS  bodies, limbs, hands and feet, and a few cheeks: a group of up to 6 unmarked pixels whose every opaque
            neighbor is marked skin.  Thin white lines on a VV4 top or bra (straps), pixels by a bracelet, a sandal
            or a tunic's trim, and anything by an eye or on a profile's mouth were left out.
SPECKS      VV4/VV5 big heads: a lone light pixel (OKLab L 0.85 or more) with 6 or more of its 8 neighbors marked and
            no eye white beside it, on the forehead, the hairline, between the brows or on the nose.  Pixels by an
            eye, a brow, eye shadow, the lips, a headband or the face's edge were left out (the eyelid line stays as
            drawn; the VV4 gold headdress stays as it is), and so were the 23 specks the gate audit's own rules read as
            an eye white or an odd hue (scripts/skin_marks_audit.py), the VV4 balding man's hairline speck among them:
            those wait for the owner's word.

The pixels go in at the sprite's own alpha on mask.png and every tone layer; every other pixel of the marks (the
bald crowns' partial shares among them) is left as it was.  The manifest is pinned again.

    python scripts/skin_gate_highlights_2026_12_10.py [--write]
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

HIGHLIGHTS = {    ("vv1", "male_actions00", 1, 3): "59:25",
    ("vv1", "male_actions01", 9, 3): "4:8",
    ("vv1", "male_actions01", 9, 5): "26:31",
    ("vv1", "male_heads", 0, 1): "20:27",
    ("vv1", "male_heads", 0, 2): "20:15",
    ("vv1", "male_heads", 5, 3): "17:16",
    ("vv1", "vvfp_grey_male_heads", 0, 1): "20:27",
    ("vv1", "vvfp_grey_male_heads", 0, 2): "20:15",
    ("vv2", "female_actions01", 1, 3): "46:6",
    ("vv2", "female_actions01", 5, 3): "45:6",
    ("vv2", "female_bodies01", 8, 8): "18:20",
    ("vv2", "female_bodies01", 8, 12): "18:20",
    ("vv2", "female_bodies01", 8, 13): "18:20",
    ("vv2", "female_bodies01", 8, 15): "18:20",
    ("vv2", "male_actions00", 1, 3): "59:25",
    ("vv2", "male_actions00", 1, 6): "26:34",
    ("vv2", "male_actions02", 3, 0): "49:30",
    ("vv2", "male_bodies00", 1, 2): "36:8",
    ("vv2", "male_bodies00", 1, 10): "52:16 53:16 54:16-17",
    ("vv2", "male_bodies00", 1, 11): "54:29 55:28",
    ("vv2", "male_bodies00", 1, 14): "44:6",
    ("vv2", "male_bodies00", 6, 8): "56:24",
    ("vv2", "male_bodies00", 6, 14): "52:18",
    ("vv2", "male_bodies00", 7, 8): "58:25",
    ("vv2", "male_bodies00", 7, 10): "55:19",
    ("vv2", "male_bodies00", 7, 12): "55:28",
    ("vv2", "male_bodies00", 8, 10): "55:19",
    ("vv2", "male_bodies00", 8, 12): "51:12 55:28",
    ("vv2", "male_bodies00", 8, 14): "52:18",
    ("vv2", "male_bodies00", 9, 8): "56:23-24",
    ("vv2", "male_bodies00", 9, 10): "52:17-18 53:18",
    ("vv2", "male_bodies02", 3, 11): "55:28",
    ("vv2", "male_bodies10", 1, 5): "55:18,20 56:18-19",
    ("vv2", "male_bodies10", 1, 14): "43:12",
    ("vv2", "male_bodies10", 1, 15): "36:34",
    ("vv2", "male_bodies10", 5, 13): "49:31",
    ("vv2", "male_bodies10", 7, 3): "53:23",
    ("vv2", "male_bodies10", 8, 3): "53:23",
    ("vv2", "male_bodies12", 3, 9): "48:25",
    ("vv2", "male_bodies12", 4, 13): "49:30",
    ("vv2", "male_heads", 16, 3): "25:18",
    ("vv2", "male_heads", 21, 1): "27:28",
    ("vv2", "male_heads", 21, 2): "27:16",
    ("vv3", "male_bodies12", 1, 3): "18:29",
    ("vv4", "male_actions01", 7, 3): "38:11",
    ("vv4", "male_actions02", 7, 2): "36:9",
    ("vv4", "male_bodies12", 8, 12): "42:31",
}

SPECKS = {    ("vv4", "BigHeads00", 7, 1): "35:47",
    ("vv4", "BigHeads00", 19, 1): "38:47",
    ("vv4", "BigHeads00", 24, 1): "30:45",
    ("vv4", "BigHeads00", 25, 4): "34:44",
    ("vv4", "BigHeads00", 27, 4): "32:42",
    ("vv4", "BigHeads10", 7, 1): "35:47",
    ("vv4", "BigHeads10", 11, 0): "36:39",
    ("vv4", "BigHeads10", 12, 1): "45:40",
    ("vv4", "BigHeads10", 17, 4): "33:48",
    ("vv4", "BigHeads10", 19, 1): "38:47",
    ("vv4", "BigHeads10", 23, 3): "30:50,52",
    ("vv4", "BigHeads10", 25, 4): "42:47",
    ("vv4", "BigHeads10", 26, 1): "32:40",
    ("vv5", "BigHeads00", 7, 1): "35:44",
    ("vv5", "BigHeads00", 19, 1): "38:43",
    ("vv5", "BigHeads00", 23, 3): "31:48",
    ("vv5", "BigHeads10", 7, 1): "35:44",
    ("vv5", "BigHeads10", 23, 4): "30:45",
    ("vv5", "BigHeads10", 26, 4): "30:32 32:31",
    ("vv5", "BigHeads10", 27, 3): "35:42",
}


def table():
    return {**HIGHLIGHTS, **SPECKS}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, default=ROOT / "research" / "game-images")
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    G.S.IMAGES = args.images
    for game, stem in L.sheets(table()):
        folder = args.marks / game / stem
        alpha = G.stock(game, stem)[..., 3]
        mask = np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3]
        put = L.pixels(table(), game, stem, mask.shape) & (alpha > 0)
        print(f"{game} {stem}: {int((put & (mask == 0)).sum())} highlight pixels in", flush=True)
        if args.write:
            for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, G.TONES + 1)]:
                al = np.array(Image.open(folder / leaf).convert("RGBA"))[..., 3]
                full = 255 if leaf == "mask.png" else alpha
                Image.fromarray(G.S.white(np.where(put, full, al).astype(np.uint8))).save(folder / leaf)
    if args.write:
        G.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()