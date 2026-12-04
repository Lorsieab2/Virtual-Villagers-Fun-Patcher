"""Diagnostic pictures for the VF skin segmentation pilot (rule 12) and the recolour proof (rules 15-16).

    python diagnostics.py <workbench game folder> <pilot folder> <sheet> [--rows r,r,...] [--frames f,f,...] [--k 4]

Needs segment.py's <pilot>\\<sheet>\\_classes.npy.  Read only from <bench>\\layers\\ (and the bench's own
skin_tone_tools.py for the APPROVED recolour: Replace, VV shade(), sheen, Ebony LIT_KEEP 0.85).  Writes only in
<pilot>\\<sheet>\\.
Per row: "row NN - panels.png", 7 bands top to bottom:
  1 original on dark, 2 original on light, 3 binary skin mask (new), 4 multiclass map (green skin, purple hair,
  blue clothing, red facial details, orange uncertain, grey lines), 5 overlay, 6 uncertainty mask,
  7 NEW vs CURRENT colour-rule mask: magenta = new calls skin, current does not; cyan = current calls skin, new
    does not; dim green = both.  (There is no exported owner paint for VF: this is NOT an error map vs the owner.)
  8-9 the pilot mask in "Replace (current)" (the approved look; Filter A was tried and the owner chose Replace),
  S10 Ebony and S2 Fair; 10 Replace S10 Ebony with the CURRENT mask.
Also: "row NN - before-after.gif" (every frame of the row: original | Replace Ebony | Replace S2 | Replace Ebony
current mask), "cross-outfit frame F.png" (one pose, every row), "four classes (native).png", "diff map <look>
(native).png" for Ebony, and "diff check.txt": per look, dimensions,
alpha, changed pixels outside the mask (containment) AND the recolour check (shading order, chroma, hue), which
is validated separately from the mask.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segcore as sc  # noqa: E402

DARK, LIGHT = (40, 40, 40), (235, 235, 235)


def tools_of(bench):
    spec = importlib.util.spec_from_file_location("vf_tools_" + bench.name, bench / "skin_tone_tools.py")
    sys.path.insert(0, str(bench))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def recolour(tools, art, skin, stem, tone_index=9, share=None):
    """The approved recolour, as the .xcf composites it: the tone's shading over the game art where the mask is.
    share (owner rule 2026-12-03, eyes.py): an edge pixel between an eye white and skin takes the tone only at its
    skin share (0..1); everywhere else the share is 1."""
    h = sc.cell_hw(stem, art.shape)[0]
    layer = tools.shaded_everywhere(art, skin, tools.VV_TONES[tone_index], h)
    out = art.copy()
    if share is None:
        out[skin, :3] = layer[skin, :3]
    else:
        s = share[skin][:, None]
        out[skin, :3] = np.clip(np.rint(art[skin, :3] * (1 - s) + layer[skin, :3].astype(np.float64) * s), 0, 255).astype(np.uint8)
    return out


def recolour_quality(art, look, skin):
    """Recolour accuracy (separate from containment): between 4-neighbour skin pixels whose original lightness differs
    by > 0.01 (OKLab), the share whose order flips (highlight/shadow order lost); flat share (difference squashed to
    < 0.002); and the recoloured skin's chroma and hue spread (grey = low chroma; orange/purple = hue drift)."""
    L0 = sc.to_oklab(art[..., :3])
    L1 = sc.to_oklab(look[..., :3])
    flips = flat = tot = 0
    for dy, dx in ((0, 1), (1, 0)):
        a = skin[:skin.shape[0] - dy, :skin.shape[1] - dx] & skin[dy:, dx:]
        d0 = L0[dy:, dx:, 0] - L0[:L0.shape[0] - dy, :L0.shape[1] - dx, 0]
        d1 = L1[dy:, dx:, 0] - L1[:L1.shape[0] - dy, :L1.shape[1] - dx, 0]
        m = a & (np.abs(d0) > 0.01)
        tot += int(m.sum())
        flips += int((m & (np.sign(d0) != np.sign(d1)) & (np.abs(d1) >= 0.002)).sum())
        flat += int((m & (np.abs(d1) < 0.002)).sum())
    lab = L1[skin]
    C = np.hypot(lab[:, 1], lab[:, 2])
    H = np.degrees(np.arctan2(lab[:, 2], lab[:, 1]))
    q = lambda v, p: float(np.percentile(v, p)) if len(v) else float("nan")  # noqa: E731
    return (f"shading order: {100 * flips / max(tot, 1):.2f}% of {tot:,} neighbour pairs flipped, "
            f"{100 * flat / max(tot, 1):.2f}% flattened; chroma p1 {q(C, 1):.3f} median {q(C, 50):.3f}; "
            f"hue p1-p99 {q(H, 1):.1f}-{q(H, 99):.1f} deg; lightness p1-p99 {q(lab[:, 0], 1):.3f}-{q(lab[:, 0], 99):.3f}")


def band(img, label, k):
    img = sc.nn(img, k)
    pad = np.full((img.shape[0], 150, 3), 255, np.uint8)
    pic = Image.fromarray(np.concatenate([pad, img], 1))
    ImageDraw.Draw(pic).text((4, 4), label, fill=(0, 0, 0))
    return np.array(pic)


def strip(a, stem, r, frames):
    h, w = sc.cell_hw(stem, a.shape)
    return np.concatenate([a[r * h:(r + 1) * h, f * w:(f + 1) * w] for f in frames], 1)


def overlay(art, cls, bg):
    base = sc.on_bg(art, bg).astype(float)
    out = base.copy()
    for k, col, s in ((sc.SKIN, (0, 255, 0), 0.55), (sc.UNSURE, (255, 140, 0), 0.75)):
        m = cls == k
        out[m] = base[m] * (1 - s) + np.array(col) * s
    return out.astype(np.uint8)


def vs_current(cls, cur, op):
    new = cls == sc.SKIN
    out = np.zeros(cls.shape + (3,), np.uint8)
    out[op] = (70, 70, 70)
    out[new & cur] = (0, 110, 0)
    out[new & ~cur] = (255, 0, 255)
    out[cur & ~new] = (0, 230, 255)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"), ap.add_argument("pilot"), ap.add_argument("sheet")
    ap.add_argument("--rows", default=""), ap.add_argument("--frames", default=""), ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--cross", default="")
    a = ap.parse_args()
    bench, pilot, stem = Path(a.bench), Path(a.pilot), a.sheet
    out = pilot / stem
    art, mask = sc.load(bench, stem)
    cls = np.load(out / "_classes.npy")
    op = art[..., 3] > 0
    cur = (mask >= 128) & op
    new = cls == sc.SKIN
    tools = tools_of(bench)
    sf = out / "_share.npy"
    share = np.load(sf) if sf.is_file() else None
    ef = out / "_eyewhite.npy"
    eyew = np.load(ef) if ef.is_file() else np.zeros(cls.shape, bool)
    eb_new = recolour(tools, art, new, stem, share=share)
    eb_cur = recolour(tools, art, cur, stem)
    rp_s2 = recolour(tools, art, new, stem, 1, share=share)
    # Filter A (tint) was shown beside Replace on 2026-12-03; the owner chose "replace is better": Replace only.
    looks = {"Replace (current) S10 Ebony": eb_new, "Replace (current) S2 Fair": rp_s2}
    lut = np.array([sc.CLASS_COLOURS[k][:3] for k in range(7)], np.uint8)
    cols, rows, kind = sc.LAYOUT[stem]
    frames = [int(x) for x in a.frames.split(",")] if a.frames else list(range(cols))
    for r in ([int(x) for x in a.rows.split(",")] if a.rows else []):
        S = lambda x: strip(x, stem, r, frames)  # noqa: E731
        mc = lut[cls]
        mc[~op] = (20, 20, 20)
        un = np.where((cls == sc.UNSURE)[..., None], np.array([255, 140, 0], np.uint8), np.uint8(0))
        bands = [band(S(sc.on_bg(art, DARK)), f"{stem} row {r}\noriginal, dark", a.k),
                 band(S(sc.on_bg(art, LIGHT)), "original, light", a.k),
                 band(S(np.repeat((new * 255).astype(np.uint8)[..., None], 3, 2)), "skin mask (new)", a.k),
                 band(S(mc), "multiclass", a.k),
                 band(S(overlay(art, cls, DARK)), "overlay", a.k),
                 band(S(un), "uncertain", a.k),
                 band(S(vs_current(cls, cur, op)), "new vs current\nmagenta new only\ncyan current only", a.k),
                 *[band(S(sc.on_bg(v, LIGHT)), name.replace(") ", ")\n") + "\nnew mask", a.k) for name, v in looks.items()],
                 band(S(sc.on_bg(eb_cur, LIGHT)), "Replace (current)\nS10 Ebony\nCURRENT mask", a.k)]
        sc.save(out / f"row {r:02d} - panels.png", np.concatenate(bands, 0))
        # animated before/after of the whole row (every frame): original | Replace Ebony | Filter A Ebony |
        # Replace S2 | Filter A S2 (all with the new mask) | Replace Ebony with the CURRENT mask
        h, w = sc.cell_hw(stem, art.shape)
        pics = []
        for f in range(cols):
            cell = lambda x: x[r * h:(r + 1) * h, f * w:(f + 1) * w]  # noqa: E731
            pics.append(Image.fromarray(sc.nn(np.concatenate(
                [sc.on_bg(cell(x), LIGHT) for x in (art, eb_new, rp_s2, eb_cur)], 1), 3)))
        pics[0].save(out / f"row {r:02d} - before-after.gif", save_all=True, append_images=pics[1:], duration=160, loop=0)
    for f in ([int(x) for x in a.cross.split(",")] if a.cross else []):
        h, w = sc.cell_hw(stem, art.shape)
        R = max(rows, 1)
        per = 10
        tiles = []
        for r in range(R):
            c = (slice(r * h, (r + 1) * h), slice(f * w, (f + 1) * w))
            mc = lut[cls[c]]
            mc[~op[c]] = (20, 20, 20)
            tiles.append(np.concatenate([sc.on_bg(art[c], DARK), mc, vs_current(cls[c], cur[c], op[c])], 0))
        while len(tiles) % per:
            tiles.append(np.zeros_like(tiles[0]))
        grid = np.concatenate([np.concatenate(tiles[i:i + per], 1) for i in range(0, len(tiles), per)], 0)
        sc.save(out / f"cross-outfit frame {f:02d} (art, multiclass, new vs current; rows left-right 0-9, 10-19...).png",
                sc.nn(grid, 2))
    # the four classes (Directive 3): definite skin (green), definite non-skin (blue), mixed boundary (yellow: a
    # skin pixel with part alpha or beside non-skin: it takes the tone, its share is the alpha), uncertain (orange)
    four = np.zeros(art.shape[:2] + (4,), np.uint8)
    cross = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
    from scipy import ndimage
    rim = new & ((art[..., 3] < 255) | ndimage.binary_dilation(~new & ~(cls == sc.UNSURE), cross))
    four[op & ~new] = (0, 90, 255, 255)
    four[new] = (0, 255, 0, 255)
    four[rim] = (255, 230, 0, 255)
    four[cls == sc.UNSURE] = (255, 140, 0, 255)
    sc.save(out / "four classes (native; green skin, blue non-skin, yellow mixed, orange uncertain).png", four)
    # whole-sheet diff proof (rule 15), for every look
    lines = [f"{stem}: definite skin {int((new & ~rim).sum()):,}; mixed boundary {int(rim.sum()):,}; uncertain "
             f"{int((cls == sc.UNSURE).sum()):,}; definite non-skin {int((op & ~new & ~(cls == sc.UNSURE)).sum()):,}"]
    for name, v in looks.items():
        d = (v != art).any(-1)
        outside = d & ~new
        if name.endswith("Ebony"):
            diff = np.zeros(art.shape[:2] + (3,), np.uint8)
            diff[op] = (40, 40, 40)
            diff[d] = (255, 255, 255)
            diff[outside] = (255, 0, 0)
            sc.save(out / f"diff map {name} (native; white changed, red changed outside mask).png", diff)
        lines += [f"{stem} / {name}: dimensions {art.shape} -> {v.shape}: {'same' if art.shape == v.shape else 'DIFFERENT'}; "
                  f"alpha identical: {bool((art[..., 3] == v[..., 3]).all())}; changed pixels {int(d.sum()):,}; "
                  f"changed outside the new skin mask {int(outside.sum()):,}; uncertain pixels changed "
                  f"{int((d & (cls == sc.UNSURE)).sum()):,} (must be 0); skin pixels the look left as they were "
                  f"{int((new & ~d).sum()):,}; protected eye whites changed "
                  f"{int((d & eyew).sum()):,} (must be 0)",
                  f"    recolour check: {recolour_quality(art, v, new)}"]
    (out / "diff check.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
