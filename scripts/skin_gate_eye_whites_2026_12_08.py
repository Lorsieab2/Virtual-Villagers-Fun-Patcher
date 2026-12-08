"""The v1.35.103 release gate's eye-white sweep (2026-12-08): an eye white is never skin.

The release tests hold every head mark to the eye whites their detectors find (skin_head_sweep.eye_whites for VV1-VV3,
less the owner's own skin answers; skin_vv45_heads_full.eye_whites for VV4 and VV5).  A few marks still had such
pixels (VV1 women's heads 18, VV4 women's heads00 21, ...): this takes every one of them out of the mark and every tone
layer, and pins the manifest again.  Nothing is added.  The owner's own skin answers stay: the 'tone' boxes and the
headband man's specks and highlights (OWNER_SPECKS).

    python scripts/skin_gate_eye_whites_2026_12_08.py --images <folder with "Virtual Villagers - <title>/Images"> [--write]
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
import skin_gate_eyes_2026_12_07 as E  # noqa: E402


def owner_skin(game, stem, shape):
    """The owner's 'tone' boxes (scripts/skin_audit_fixes_2026_12_06.py CELL_EDITS): skin the broad eye-white rule
    calls white (VV2 man 5's white forehead patch), as tests/test_skin_head_sweep.py leaves them."""
    import skin_audit_fixes_2026_12_06 as F
    out = np.zeros(shape, bool)
    edits = F.CELL_EDITS.get((game, stem), {})
    if edits:
        (cw, ch), _ = F.G.cell_of(game, stem)
        for (r, c), ops in edits.items():
            for op, y0, y1, x0, x1 in ops:
                if op == "tone":
                    out[r * ch + y0:r * ch + y1 + 1, c * cw + x0:c * cw + x1 + 1] = True
    return out


# The owner's pale specks and highlights on VV3's headband man (2026-12-06/07, after looks in Ebony; pinned in
# tests/test_skin_gate_cheeks_highlights.py): skin, though the broad eye-white rule calls some of them white.
# (y, x) in the sheet.
OWNER_SPECKS = {
    ("vv3", "male_heads"): [
        (401, 297), (401, 298), (402, 297), (406, 25), (406, 63), (406, 64), (406, 180), (406, 181), (406, 182),
        (406, 183), (406, 184), (406, 220), (406, 221), (406, 222), (406, 223), (406, 256), (406, 257), (406, 258),
        (406, 259), (407, 24), (407, 60), (407, 61), (407, 62), (407, 180), (407, 185), (408, 23), (408, 60),
        (408, 185), (415, 135), (416, 225), (416, 261), (417, 100), (417, 225), (417, 261), (417, 262),
        (413, 182), (413, 220), (413, 221), (413, 226), (413, 261), (413, 263), (415, 186), (416, 135), (416, 187),
        (417, 226), (418, 62), (418, 63)],
    ("vv3", "male_heads_old"): [
        (401, 297), (401, 298), (402, 297), (406, 25), (406, 220), (406, 221), (406, 222), (406, 223), (406, 256),
        (406, 257), (406, 258), (406, 259), (407, 24), (408, 23), (415, 135), (416, 225), (416, 261), (417, 100),
        (417, 225), (417, 261), (417, 262), (406, 63), (406, 64), (407, 60), (407, 61), (407, 62), (408, 60),
        (416, 135), (416, 187), (418, 63)],
}


def owner_specks(game, stem, shape):
    out = np.zeros(shape, bool)
    for y, x in OWNER_SPECKS.get((game, stem), []):
        out[y, x] = True
    return out


def whites(game, stem, a):
    """The eye whites the release tests hold this sheet's mark to."""
    if game <= 3:
        import skin_head_sweep as H
        g = f"vv{game}"
        return (H.eye_whites(E.S.lab(a), a[..., 3] > 0) & ~owner_skin(g, stem, a.shape[:2])
                & ~owner_specks(g, stem, a.shape[:2]))
    import skin_vv45_heads_full as F
    return F.eye_whites(F.S.lab(a), a[..., 3] > 0, F.BIG_PUPIL_MAX if stem.startswith("BigHeads") else F.PUPIL_MAX)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--images", type=Path, required=True)
    p.add_argument("--marks", type=Path, default=ROOT / "assets" / "skin_tones" / "owner_edits")
    p.add_argument("--write", action="store_true", help="write the marks and pin them")
    args = p.parse_args(argv)
    E.S.IMAGES, E.S.MARKS = args.images, args.marks
    for game in range(1, 6):
        for spec in E.art.sheets_of(game):
            if spec["kind"] != "heads" or spec["name"].startswith("vvfp_grey"):
                continue
            stem = Path(spec["name"]).stem
            folder = args.marks / f"vv{game}" / stem
            if not (folder / "mask.png").is_file():
                continue
            a = E.stock(game, stem)
            eyes = whites(game, stem, a)
            hit = eyes & (np.array(Image.open(folder / "mask.png").convert("RGBA"))[..., 3] > 0)
            for tone in range(1, E.TONES + 1):
                path = folder / f"skin_{tone:02d}.png"
                if path.is_file():
                    hit |= eyes & (np.array(Image.open(path).convert("RGBA"))[..., 3] > 0)
            if not hit.any():
                continue
            print(f"vv{game} {stem}: {int(hit.sum())} eye-white pixels out", flush=True)
            if args.write:
                for leaf in ["mask.png"] + [f"skin_{t:02d}.png" for t in range(1, E.TONES + 1)]:
                    path = folder / leaf
                    if path.is_file():
                        al = np.array(Image.open(path).convert("RGBA"))[..., 3]
                        Image.fromarray(E.S.white(np.where(hit, 0, al).astype(np.uint8))).save(path)
    if args.write:
        E.S.skin_tone_sheets.write_manifest(args.marks)


if __name__ == "__main__":
    main()
