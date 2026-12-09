"""The game window's title-bar icon ("icon.bmp").

Each game draws its window's title-bar icon from "icon.bmp" in its own folder: SDL_RWFromFile("icon.bmp", "rb"),
SDL_LoadBMP_RW, SDL_SetWindowIcon (A New Home 0x40854F).  A New Home ships the wrong picture there: its icon.bmp is
The Lost Children's boy and girl, the art of The Lost Children's own EXE icon, so A New Home's window showed The Lost
Children's icon in its heading while its taskbar and Explorer icon (the EXE's) showed its own (the owner, 2026-12-08:
"fix the game icon for vv1 so it uses the correct one instead of the one for vv2 in its heading").  The Lost
Children, The Secret City, The Tree of Life and New Believers each ship a picture of their own and are left as they are.

So a patched A New Home gets an icon.bmp made at patch time from the player's own A New Home EXE: its 32x32 icon
from its RT_GROUP_ICON, written as the same kind of file the game ships (a bottom-up 32x32 BMP; the icon's colors and
pixels unchanged).  The game's loader has no color key and no mask, and the stock files are full square pictures, so
the icon's see-through corners are painted a light neutral gray, never left black.  No game art ships with the patcher.
"""

from __future__ import annotations

import os
import stat
import struct
from pathlib import Path

ICON_FILE = "icon.bmp"
# The games whose shipped icon.bmp is another game's picture: build id -> why.
WRONG_STOCK_ICON = {"vv1": "A New Home's icon.bmp is The Lost Children's picture"}

RT_ICON = 3
RT_GROUP_ICON = 14
SIZE = 32
# What fills the icon's see-through corners (RGB): a light neutral gray, as the stock files are full square pictures.
BACKGROUND = (232, 232, 232)


class IconError(ValueError):
    pass


def _resources(data: bytes) -> dict[int, dict[int, bytes]]:
    """Type -> id -> the first language's bytes, for the EXE's numeric resources (bounds-checked)."""
    if data[:2] != b"MZ":
        raise IconError("not a Windows program")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise IconError("not a Windows program")
    count = struct.unpack_from("<H", data, pe + 6)[0]
    optional = pe + 24
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    magic = struct.unpack_from("<H", data, optional)[0]
    directories = optional + (96 if magic == 0x10B else 112)
    rsrc_rva, rsrc_size = struct.unpack_from("<II", data, directories + 2 * 8)
    if not rsrc_rva:
        raise IconError("the program has no resources")
    sections = []
    for index in range(count):
        entry = optional + optional_size + index * 40
        vsize, rva, raw_size, raw = struct.unpack_from("<IIII", data, entry + 8)
        sections.append((rva, max(vsize, raw_size), raw, raw_size))

    def offset(rva: int, size: int) -> int:
        for start, span, raw, raw_size in sections:
            if start <= rva and rva + size <= start + span and rva - start + size <= raw_size:
                return raw + rva - start
        raise IconError("a resource lies outside the program")

    base = offset(rsrc_rva, 16)

    def entries(directory: int):
        named, ids = struct.unpack_from("<HH", data, base + directory + 12)
        for index in range(named + ids):
            name, child = struct.unpack_from("<II", data, base + directory + 16 + index * 8)
            yield name, child

    out: dict[int, dict[int, bytes]] = {}
    for kind, types in entries(0):
        if kind & 0x80000000 or not types & 0x80000000 or kind not in (RT_ICON, RT_GROUP_ICON):
            continue
        for ident, names in entries(types & 0x7FFFFFFF):
            if ident & 0x80000000 or not names & 0x80000000:
                continue
            for _language, leaf in entries(names & 0x7FFFFFFF):
                if leaf & 0x80000000:
                    continue
                rva, size = struct.unpack_from("<II", data, base + leaf)
                start = offset(rva, size)
                out.setdefault(kind, {})[ident] = data[start:start + size]
                break
    return out


def icon_dib(exe: bytes) -> bytes:
    """The program's own 32x32 icon image (the first icon group's, most colors, not PNG): its DIB as stored."""
    resources = _resources(exe)
    groups = resources.get(RT_GROUP_ICON, {})
    icons = resources.get(RT_ICON, {})
    if not groups:
        raise IconError("the program has no icon")
    group = groups[min(groups)]
    best = None
    for index in range(struct.unpack_from("<H", group, 4)[0]):
        width, height, _colors, _reserved, _planes, bits, _size, ident = struct.unpack_from(
            "<BBBBHHIH", group, 6 + index * 14)
        dib = icons.get(ident)
        if (width, height) != (SIZE, SIZE) or dib is None or dib[:4] == b"\x89PNG":
            continue
        if best is None or bits > best[0]:
            best = (bits, dib)
    if best is None:
        raise IconError("the program has no 32x32 icon")
    return best[1]


def icon_bmp(exe: bytes) -> bytes:
    """icon.bmp made from the program's own 32x32 icon: the icon's header (its height halved: no mask), colors and
    pixels, behind a BMP file header."""
    dib = icon_dib(exe)
    header_size, width, height, planes, bits, compression = struct.unpack_from("<IiiHHI", dib, 0)
    if header_size != 40 or width != SIZE or height != 2 * SIZE or planes != 1 or compression != 0:
        raise IconError("the program's icon is not a plain 32x32 picture")
    used = struct.unpack_from("<I", dib, 32)[0]
    colors = (used or (1 << bits)) if bits <= 8 else 0
    stride = (width * bits + 31) // 32 * 4
    pixels = stride * SIZE
    body = 40 + colors * 4
    if len(dib) < body + pixels:
        raise IconError("the program's icon is cut short")
    palette = bytearray(dib[40:body])
    bits_data = bytearray(dib[body:body + pixels])
    mask_stride = (width + 31) // 32 * 4
    mask = dib[body + pixels:body + pixels + mask_stride * SIZE]
    _fill_see_through(palette, bits_data, mask, bits, stride, mask_stride)
    info = bytearray(dib[:40])
    struct.pack_into("<i", info, 8, SIZE)                       # height 32 (bottom-up): the mask is left out
    struct.pack_into("<I", info, 20, pixels)                    # biSizeImage
    struct.pack_into("<ii", info, 24, 3780, 3780)               # 96 DPI, as the stock files
    picture = bytes(info) + bytes(palette) + bytes(bits_data)
    return b"BM" + struct.pack("<IHHI", 14 + len(picture), 0, 0, 14 + body) + picture


def _fill_see_through(palette: bytearray, pixels: bytearray, mask: bytes, bits: int, stride: int,
                      mask_stride: int) -> None:
    """The icon's see-through pixels (its AND mask) filled with BACKGROUND.  The game's loader has no color key and no
    mask (SDL_RWFromFile, SDL_LoadBMP_RW, SDL_SetWindowIcon), and the stock icon.bmp files are full square pictures,
    so the corners are painted, never left black.  A palette entry no visible pixel uses becomes BACKGROUND (else the
    nearest entry to it); the palette stays as it was otherwise."""
    if len(mask) < mask_stride * SIZE:
        return
    hidden = [(x, y) for y in range(SIZE) for x in range(SIZE) if mask[y * mask_stride + x // 8] & (0x80 >> (x % 8))]
    if not hidden:
        return
    bgr = (BACKGROUND[2], BACKGROUND[1], BACKGROUND[0])
    if bits in (4, 8):
        per = 8 // bits
        top = (1 << bits) - 1

        def get(x: int, y: int) -> int:
            return (pixels[y * stride + x // per] >> ((per - 1 - x % per) * bits)) & top

        def put(x: int, y: int, value: int) -> None:
            at = y * stride + x // per
            shift = (per - 1 - x % per) * bits
            pixels[at] = (pixels[at] & ~(top << shift) & 0xFF) | (value << shift)

        hidden_set = set(hidden)
        used = {get(x, y) for y in range(SIZE) for x in range(SIZE) if (x, y) not in hidden_set}
        count = len(palette) // 4
        free = [n for n in range(count) if n not in used]
        if free:
            index = free[0]
            palette[index * 4:index * 4 + 4] = bytes((*bgr, 0))
        else:
            index = min(range(count), key=lambda n: sum((palette[n * 4 + k] - bgr[k]) ** 2 for k in range(3)))
        for x, y in hidden:
            put(x, y, index)
    elif bits in (24, 32):
        size = bits // 8
        for x, y in hidden:
            at = y * stride + x * size
            pixels[at:at + 3] = bytes(bgr)


def write_window_icon(game_folder: Path, build_id: str, exe: Path) -> bool:
    """For a game whose shipped icon.bmp is another game's picture (WRONG_STOCK_ICON): its icon.bmp in `game_folder`
    made from `exe`, the player's own copy of that game.  True when written."""
    if build_id not in WRONG_STOCK_ICON:
        return False
    picture = icon_bmp(Path(exe).read_bytes())
    target = Path(game_folder) / ICON_FILE
    if target.is_file() and target.read_bytes() == picture:
        return True
    temporary = target.with_name(ICON_FILE + ".vvfp-tmp")
    temporary.write_bytes(picture)
    if target.exists():
        os.chmod(target, stat.S_IWRITE | stat.S_IREAD)      # a copy of a read-only game folder keeps the flag
    temporary.replace(target)
    return True
