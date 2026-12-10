"""The Picture tab's preview scene (src/picture_kit/filter_preview.py, "THE GAME'S HOOK"): each game's own Villager
Details screen with a plain adult villager on it, drawn at run time from the player's vanilla game files (read only;
nothing is written or cached).

    preview_scene(game_id, folder) -> (frame, focus) or None

frame: a vv_picture_image.Image (width, height, data: RGBA rows) of the whole screen at the game's own size;
focus: (x, y, w, h) in game pixels around the villager's head.  None when the files cannot be read.

WHAT EACH GAME'S DETAILS SCREEN DRAWS (read from the stock executables):

  A New Home (VV1): the screen 0x449146 draws its background VD_BG.png (its string at 0x482254, pushed at
    0x44990E for the constructor call 0x449914) whole at (0, 0) through 0x4093A0, then the figure 0x437340 for the chosen villager.  0x437340, an
    adult: the body through the centred scaled draw 0x409410 (sheet, x, y, row, column, percent): <sex>_bodies,
    (0x78, 0xE9), row = body, column 0xB, 200%; then the head: <sex>_heads, (0x78, 0xE4), row = head, column =
    the screen's own head turn [game+0x3E030] (a random 0-6, re-rolled now and then), 200%.
  The Lost Children (VV2): the screen 0x4654B0 draws VD_BG_2.png ([screen+0x484], built at 0x4665DF from the
    string at 0x490484) whole at (0, 0) through 0x4095A0, then the figure 0x445540.  An adult under 1,100 age units:
    the centred scaled draw 0x409600 -> 0x408CF0: <sex>_bodies at (0x78, 0xE9), row = body, column 0xB, 200%; the
    young head sheet at (0x78, 0xD4), row = head, column = the head turn [game+0xE574FC] (random 0-6), 200%.
  The Secret City (VV3): the screen 0x46DCD0 draws sprite 0x5B (VD_BG_2.png: the resource table entry at
    0x4AA6B0 names the string at 0x482F28) at (0, 0) through 0x42EB90 (call at 0x46DCEB), then the figure
    0x4568E0: the same places as VV2 -- body (0x78, 0xE9) column 0xB, head (0x78, 0xD4) column = the turn
    [0x4B162C], both at 200% -- through 0x409FB0 -> 0x4093A0, which places the cell's top-left (no centring).
  The Tree of Life (VV4): the screen 0x447D30 draws sprite 0xEC (VD_BG_2.jpg: the sprite table entry at 0x4C3288
    names the string at 0x490AC0) at (0, 0), 100%, through 0x44CDB0 (call at 0x447D4F), then 0x460BF0, which calls
    the Details figure 0x45F550(0x84, 0x10D) (vv_pictures_vv4.plan_details).
  New Believers (VV5): the screen draws sprite 0xD3 (VD_BG_2.jpg: the table entry at 0x4D1688 names the string at
    0x49C850) at (0, 0), 100%, through 0x44FEF0 (call at 0x44B2A9), then 0x468980, which calls the Details figure
    0x466C40(0xF0, 0x181, 0) (vv_pictures_vv5.Planner.plan_details).

The villager is a plain adult: a man of 30 years (600 age units), head 0, body 0, with the head turned to the
player.  Only the background and the figure are drawn (not the screen's text, bars or buttons).
"""
from __future__ import annotations

from pathlib import Path

import vv_picture_image as pi

SCREEN = {"vv1": (800, 600), "vv2": (800, 600), "vv3": (800, 600), "vv4": (800, 600), "vv5": (1024, 768)}
BACKGROUND = {"vv1": "VD_BG.png", "vv2": "VD_BG_2.png", "vv3": "VD_BG_2.png", "vv4": "VD_BG_2.jpg",
              "vv5": "VD_BG_2.jpg"}
ADULT_AGE = 600                 # 30 years
# VV1-VV3: the Details figure's places (see above): body (x, y, column), head (x, y), percent.
BODY_AT, BODY_COLUMN = (0x78, 0xE9), 0xB
HEAD_AT = {"vv1": (0x78, 0xE4), "vv2": (0x78, 0xD4), "vv3": (0x78, 0xD4)}
PERCENT = 200
# The head turn shown: the screen picks its turn at random; these columns face the player.
FRONT_COLUMN = {"vv1": 5, "vv2": 5, "vv3": 5}
PORTRAIT_FACING = 1             # VV4 record +0x2E38 / VV5 +0x2F3C, C-mod 3: the middle portrait head
VV4_FIGURE_AT = (0x84, 0x10D)
VV5_FIGURE_AT = (0xF0, 0x181)


def preview_scene(game_id: str, folder) -> tuple | None:
    """(frame, focus) for `game_id` ("vv1".."vv5") from the vanilla game folder `folder` (the one holding
    Images), or None when it cannot be drawn."""
    if game_id not in SCREEN or folder is None or not str(folder).strip():
        return None
    root = Path(folder)
    if not (root / "Images").is_dir():
        return None
    try:
        source = pi.FolderSource(root)
        plan, sheets = _figure(game_id, source)
        frame = _background(game_id, source)
        head = None
        for call in plan:
            piece = sheets.piece(call)
            frame.draw(piece, call.x, call.y, pi.surface_alpha(call.alpha))
            if call.what == "head":
                head = (call, piece)
        if head is None:
            return None
        call, piece = head
        box = piece.bbox()
        if box is None:
            return None
        left, top, right, bottom = box
        return frame, (call.x + left, call.y + top, right - left, bottom - top)
    except (OSError, ValueError, KeyError, IndexError, pi.PictureError):
        return None


def _background(game_id: str, source) -> pi.Image:
    """The Details background, whole at (0, 0), on an opaque screen of the game's size."""
    import vv_pictures_assets
    width, height = SCREEN[game_id]
    data = source.read(BACKGROUND[game_id])
    if not data:
        raise pi.PictureError("The Villager Details background was not found.")
    bg = vv_pictures_assets.decode_picture(data)
    if (bg.width, bg.height) == (width, height):
        frame = pi.Image(width, height, bg.data)
        frame.data[3::4] = b"\xff" * (width * height)
        return frame
    frame = pi.Image(width, height, b"\0\0\0\xff" * (width * height))
    frame.draw(bg, 0, 0)
    return frame


def _figure(game_id: str, source) -> tuple[list, pi.Sheets]:
    """The Details figure's blits (vv_picture_image.Draw, in the game's order) and the sheets they cut."""
    if game_id == "vv4":
        import vv_pictures_vv4 as p4
        renderer = p4.load(source)
        look = p4.Look(female=False, age=ADULT_AGE)
        pose = p4.Pose(view="details", portrait_facing=PORTRAIT_FACING)
        return p4.plan_details(renderer.sheets, renderer.tables(), look, pose, *VV4_FIGURE_AT), renderer.sheets
    if game_id == "vv5":
        import vv_pictures_vv5 as p5
        renderer = p5.load(source)
        if renderer.planner is None:
            raise pi.PictureError(renderer.problem or "New Believers' drawing tables were not found.")
        pose = p5.Pose(view="details", x=VV5_FIGURE_AT[0], y=VV5_FIGURE_AT[1], portrait_facing=PORTRAIT_FACING)
        return renderer.planner.plan_details(p5.Look(male=True, age=ADULT_AGE), pose, 0), renderer.sheets
    sheets = pi.Sheets(source)
    if game_id == "vv1":
        import vv_pictures_vv1 as p1
        body, head = p1.ATLASES[p1.BODIES[True]], p1.ATLASES[p1.HEADS[True]]
        centred = True
    elif game_id == "vv2":
        import vv_pictures_vv2 as p2
        body, head = p2.ATLAS["m_bodies"], p2.ATLAS["m_heads"]
        centred = True
    else:
        import vv_pictures_vv3 as p3
        body, head = p3.ATLASES[("male", "bodies")], p3.ATLASES[("male", "heads")]
        centred = False             # 0x4093A0 places the top-left

    def draw(atlas: pi.Atlas, x: int, y: int, row: int, col: int, what: str) -> pi.Draw:
        name, rect = sheets.cell(atlas, col, row)
        if centred:                 # VV1 0x408AF0 / VV2 0x408CF0: centred on the unscaled cell
            dx, dy = pi.centre_offset(rect[2] - rect[0], rect[3] - rect[1], PERCENT)
            x, y = x + dx, y + dy
        return pi.Draw(name, rect, x, y, pi.percent_scale(PERCENT), what=what)

    plan = [draw(body, *BODY_AT, 0, BODY_COLUMN, "body"),
            draw(head, *HEAD_AT[game_id], 0, FRONT_COLUMN[game_id], "head")]
    return plan, sheets
