"""python -B zoomgrid.py <repo> <game> <stem> <row> <frame> <y0> <y1> <x0> <x1> <out.png> [marks dir]
Stock | Ebony | mask, grid with coordinates (frame-local)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

repo = Path(sys.argv[1]).resolve()
g, stem, row, fr = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
y0, y1, x0, x1 = (int(v) for v in sys.argv[6:10])
outp = sys.argv[10]
for p in ("src", "scripts"):
    sys.path.insert(0, str(repo / p))
import skin_release_gate as G  # noqa: E402
import vv_skin_tone_art as art  # noqa: E402
import vv_skin_tones as T  # noqa: E402

G.S.IMAGES = repo / "research" / "game-images"
MK = Path(sys.argv[11]) if len(sys.argv) > 11 else repo / "assets/skin_tones/owner_edits"
(cw, ch), heads = G.cell_of(g, stem)
a = G.stock(g, stem).astype(np.uint8)
W = a.shape[1]
flat = [tuple(int(v) for v in p) for p in a.reshape(-1, 4)]
first, last = row * ch * W, (row + 1) * ch * W
sk, soft = art.painted_skin(art.read_rgba(MK / g / stem / "skin_10.png")[2], flat)
here = {i - first for i in sk if first <= i < last}
wts = {i - first: v for i, v in soft.items() if first <= i < last}
r = np.array(art.recolour((W, ch, flat[first:last]), here, T.TONE_TABLE[9], ch, wts, lips=heads), np.uint8)
r = r.reshape(ch, W, 4)[:, fr * cw:(fr + 1) * cw]
st = a[row * ch:(row + 1) * ch, fr * cw:(fr + 1) * cw]
mk = np.array(Image.open(MK / g / stem / "mask.png").convert("RGBA"))[..., 3][row * ch:(row + 1) * ch, fr * cw:(fr + 1) * cw] > 0
mimg = st.copy()
mimg[mk] = (255, 0, 255, 255)
sc = 22
w, h = x1 - x0, y1 - y0
out = Image.new("RGB", (3 * (w * sc + 30) + 30, h * sc + 30), (255, 255, 255))
d = ImageDraw.Draw(out)
for k, im in enumerate((st, r, mimg)):
    bg = Image.new("RGBA", (cw, ch), (128, 160, 128, 255))
    p_ = Image.alpha_composite(bg, Image.fromarray(im)).crop((x0, y0, x1, y1)).convert("RGB")
    ox = 30 + k * (w * sc + 30)
    out.paste(p_.resize((w * sc, h * sc), Image.NEAREST), (ox, 20))
    for x in range(w):
        d.text((ox + x * sc + 4, 6), str((x0 + x) % 100), fill=(0, 0, 0))
        d.line((ox + x * sc, 20, ox + x * sc, 20 + h * sc), fill=(90, 90, 90))
    for y in range(h):
        d.line((ox, 20 + y * sc, ox + w * sc, 20 + y * sc), fill=(90, 90, 90))
for y in range(h):
    d.text((4, 20 + y * sc + 5), str(y0 + y), fill=(0, 0, 0))
out.save(outp)
