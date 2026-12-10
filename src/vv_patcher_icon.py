"""The patcher's own window and taskbar icon: the icon of the game chosen on the One Game tab.

The owner, 2026-12-09: "hey do you mind putting the game icons as the patcher icon".  No game art ships with the
patcher, so each icon is read at run time from the player's own game EXE: its first RT_GROUP_ICON's 32x32 picture
(the most colors), with its see-through parts kept.  Only the 32x32 (the owner, 2026-12-09: "32 px is good"): the
EXEs' 256 pictures are box art, and Windows scales the 32 where it needs another size.  The EXE is only read, never
written; nothing is cached on disk or written anywhere.  With no game chosen, or an EXE whose icon cannot be read,
the patcher keeps its own island icon (assets/Island.png).

The pictures on both sides of the patcher's title are the same icon at 64 px (the owner, 2026-12-10: "32 px
doubled", every pixel a crisp 2x2 block), and the island pictures when no game's icon can be shown.
"""

from __future__ import annotations

import base64
import struct
from pathlib import Path

import vv_window_icon
from vv_picture_image import PNG_MAGIC, Image, decode_png

SIZES = (32,)
# The picture beside the patcher's title: the 32x32 icon doubled.
TITLE_SIZE = 64
# The largest EXE the patcher reads for its icon (the five games are under 1 MB).
MAX_EXE_BYTES = 64 * 1024 * 1024


class IconError(ValueError):
    pass


def _dib_image(dib: bytes) -> Image:
    """An icon's DIB (BITMAPINFOHEADER, colors, pixels, AND mask) as straight RGBA."""
    if len(dib) < 40:
        raise IconError("an icon picture is cut short")
    header_size, width, height, planes, bits, compression = struct.unpack_from("<IiiHHI", dib, 0)
    height //= 2                                                # the height counts the pixels and the mask
    if header_size < 40 or width <= 0 or height <= 0 or width > 256 or height > 256 or compression != 0 \
            or bits not in (1, 4, 8, 24, 32):
        raise IconError("an icon picture is not a plain picture")
    used = struct.unpack_from("<I", dib, 32)[0]
    colors = (used or (1 << bits)) if bits <= 8 else 0
    palette_at = header_size
    pixels_at = palette_at + colors * 4
    stride = (width * bits + 31) // 32 * 4
    mask_at = pixels_at + stride * height
    mask_stride = (width + 31) // 32 * 4
    if len(dib) < mask_at:
        raise IconError("an icon picture is cut short")
    has_mask = len(dib) >= mask_at + mask_stride * height
    image = Image(width, height)
    out = image.data
    any_alpha = bits == 32 and any(dib[pixels_at + i * 4 + 3] for i in range(width * height))
    for y in range(height):
        row = pixels_at + (height - 1 - y) * stride               # bottom-up
        mask_row = mask_at + (height - 1 - y) * mask_stride
        for x in range(width):
            if bits == 32:
                b, g, r, a = dib[row + x * 4:row + x * 4 + 4]
            elif bits == 24:
                b, g, r = dib[row + x * 3:row + x * 3 + 3]
                a = 255
            else:
                per = 8 // bits
                index = (dib[row + x // per] >> ((per - 1 - x % per) * bits)) & ((1 << bits) - 1)
                at = palette_at + index * 4
                b, g, r = dib[at:at + 3] if index < colors else (0, 0, 0)
                a = 255
            if not any_alpha:
                hidden = has_mask and dib[mask_row + x // 8] & (0x80 >> (x % 8))
                a = 0 if hidden else 255
            at = (y * width + x) * 4
            out[at:at + 4] = bytes((r, g, b, a))
    return image


def icon_images(exe: bytes) -> dict[int, Image]:
    """{size: RGBA picture} for the sizes in SIZES the program's first icon group has (most colors of each)."""
    try:
        resources = vv_window_icon._resources(exe)
    except (vv_window_icon.IconError, struct.error, IndexError) as exc:
        raise IconError(str(exc)) from exc
    groups = resources.get(vv_window_icon.RT_GROUP_ICON, {})
    icons = resources.get(vv_window_icon.RT_ICON, {})
    if not groups:
        raise IconError("the program has no icon")
    group = groups[min(groups)]
    best: dict[int, tuple[int, bytes]] = {}
    try:
        for index in range(struct.unpack_from("<H", group, 4)[0]):
            width, height, _colors, _reserved, _planes, bits, _size, ident = struct.unpack_from(
                "<BBBBHHIH", group, 6 + index * 14)
            width, height = width or 256, height or 256
            data = icons.get(ident)
            if data is None or width != height or width not in SIZES:
                continue
            if data[:8] == PNG_MAGIC:
                bits = 64                                       # a PNG picture is full color with alpha
            elif len(data) >= 16:
                bits = struct.unpack_from("<H", data, 14)[0]
            else:
                continue                                        # a picture too short to read: skip it
            if width not in best or bits > best[width][0]:
                best[width] = (bits, data)
    except struct.error as exc:
        raise IconError("the program's icon list is cut short") from exc
    out: dict[int, Image] = {}
    for size, (_bits, data) in sorted(best.items()):
        try:
            picture = decode_png(data) if data[:8] == PNG_MAGIC else _dib_image(data)
        except (IconError, ValueError, struct.error, IndexError):
            continue                                            # one bad picture: the other sizes still serve
        if (picture.width, picture.height) == (size, size):
            out[size] = picture
    if not out:
        raise IconError("the program has no icon picture the patcher can read")
    return out


def exe_icon_images(path: Path) -> dict[int, Image]:
    """icon_images of the EXE at `path`, read only."""
    path = Path(path)
    if not path.is_file() or path.suffix.lower() != ".exe":
        raise IconError("not a program file")
    if path.stat().st_size > MAX_EXE_BYTES:
        raise IconError("the program is too large")
    with open(path, "rb") as handle:                            # read only
        return icon_images(handle.read())


def title_image(images: dict[int, Image]) -> Image:
    """The picture beside the patcher's title (the owner, 2026-12-10: the game's own icon, big, at 64 px; "32 px
    doubled"): the 32x32 icon with every pixel a crisp 2x2 block, its see-through parts kept."""
    return images[32].scaled(TITLE_SIZE // 32)


def photo(tk_mod, master, image: Image):
    """A Tk PhotoImage of `image`."""
    return tk_mod.PhotoImage(master=master, data=base64.b64encode(image.to_png()))


def photos(tk_mod, master, images: dict[int, Image]) -> list:
    """Tk PhotoImages of `images`, largest first (as Tk's iconphoto takes them)."""
    return [tk_mod.PhotoImage(master=master, data=base64.b64encode(images[size].to_png()))
            for size in sorted(images, reverse=True)]


def show(tk_mod, root, icons: list) -> None:
    """`icons` (Tk PhotoImages, largest first) as the icon of `root`, of every window open now, and of every window
    opened later."""
    root.iconphoto(True, *icons)
    stack = list(root.winfo_children())
    while stack:
        widget = stack.pop()
        if isinstance(widget, tk_mod.Toplevel):
            try:
                widget.iconphoto(False, *icons)
            except tk_mod.TclError:
                pass                                            # a window closing as the game changed
        stack.extend(widget.winfo_children())


def set_taskbar_id() -> None:
    """On Windows: the patcher's own taskbar identity, so its taskbar button shows the patcher's window icon (the
    chosen game's) instead of Python's, and is not grouped with other Python windows."""
    import sys
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VirtualVillagersFunPatcher")
    except (AttributeError, OSError):
        pass
