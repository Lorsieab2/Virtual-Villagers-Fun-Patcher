# HD Graphics: the patcher contract (shared by every LDW patcher)

Status: work in progress, 2026-12-11. Written by the Virtual Villagers (VV) chat for the Fish & Plant Tycoon (FP) and
Virtual Families (VF) chats, which copy it. VV leads the HD renderer; the others adopt it later (the owner,
2026-12-11). Where FP's laptop branch differs today, the difference is stated with the reason.

Related: docs/wip/hd-art-pipeline.md on `feat/hd-art-pipeline-vv1` (the art and its `listing.json`), the owner's
HD renderer spec (Disabled / 2x / 4x; Owner's Defaults 4x).

## 0. Where the art lives in the repository

```
assets/hd_art/<game>/<k>x/listing.json      format "vvfp-hd-art-listing", version 1
assets/hd_art/<game>/<k>x/<file>.png        the PNGs the listing names, nothing else
assets/hd_art/<game>/<k>x/bc3/<file>.dds    made at build time, NOT committed (.gitignore)
```

- `<game>`: `vv1`..`vv5` here (`ft`, `pt`, `vf1`, `vf2` in their own patchers); `<k>x`: `2x` or `4x`.
- The PNGs are the one source. `src/package_hd_art.py make_bc3` (run by `scripts/build_release.py` before it packs)
  makes a BC3 (DXT5) `.dds` of each big environment picture (kind `whole`, both logical sides 512 or more, texture
  sides multiples of 4) into `bc3/`. Each `.dds` records the `png_sha256` it was made from in its header's reserved
  bytes (offset 32, 32 bytes); one already made from the same PNG is kept, a changed PNG makes it again.
- The build ships `listing.json`, every PNG, and the `.dds` files (`package_hd_art.shipped_files`) in one ZIP a
  game beside the patcher ZIP, never in it (GitHub refuses a release file of 2 GiB or more): named by
  `src/vv_fun_patcher.py sharp_picture_hd_art_zip`, at the patcher folder's own paths, each refused at 2,000,000,000
  bytes or more. A game in `SHARP_PICTURE_HD_ART_BY_SCALE` gets one ZIP a scale. Without a game's art for the chosen
  scale a patch writes no `HDScale=` (HD off) and its warnings name the ZIP.
- `src/package_hd_art.py` imports nothing patcher-specific (standard library to install; numpy and Pillow only to
  make BC3, Pillow to install a split picture). Another patcher copies it byte for byte.

### Pictures over 95 MB

GitHub refuses files of 100 MB, and the repo keeps every file under 95 MB. For a PNG of 95 MB or more:

1. **Try lossless first.** Run oxipng (lossless; for example `oxipng -o 4 --strip safe`) on it. If it is now under
   95 MB, commit it as usual (and update its `png_sha256`).
2. **Split only if it is still 95 MB or more.** Cut it into horizontal bands, top to bottom, full width, each part
   under 90 MB: `<file>.part1.png`, `<file>.part2.png`, ... The listing entry then has no `file` or `png_sha256`.
   Instead it has:

   ```
   "parts": [{"file": "<file>.part1.png", "y": 0, "height": H1, "png_sha256": "..."},
             {"file": "<file>.part2.png", "y": H1, "height": H2, "png_sha256": "..."}, ...],
   "rgba_sha256": "<SHA-256 of the whole picture's raw RGBA, row-major, 4 bytes a pixel>"
   ```

   Every other key (`source`, `source_sha256`, `kind`, the sizes and cells) stays as for any picture.
3. **The packager stitches it.** `package_hd_art` checks each part's `png_sha256`, stacks the parts top to bottom
   (each must be `texture_w` wide, at its `y`, `height` rows; together `texture_h` rows), and checks `rgba_sha256`.
   Then it is a picture like any other: a big one gets its BC3 `.dds` (which records `rgba_sha256` instead of
   `png_sha256`), and otherwise it installs as one whole PNG named after its source key (`Images/map.png` ->
   `Images__map.png.png`). Any part missing or not matching refuses that picture, like any damaged file: the game
   keeps its own art for it, and `install`'s result names the reason under `damaged`.

## (a) Where the art installs in the game copy, and how it is checked

When HD Graphics is 2x or 4x, the patch step installs that one scale into the folder of the renderer's DLL
("VVFP Sharp Picture.dll", which lives in the patcher's files folder inside the game copy):

```
<DLL folder>\HD Art\<k>x\listing.json
<DLL folder>\HD Art\<k>x\<file>.png        lossless pictures (faces, sprite sheets, fonts)
<DLL folder>\HD Art\<k>x\<file>.dds        the big pictures, BC3 (flat, no bc3\ folder here)
<DLL folder>\HD Art\<k>x\index.txt         what the DLL reads
```

The other scale's folder is removed, and the chosen scale's folder is emptied first, so nothing stale stays.
Disabled removes both.

`package_hd_art.install(art, game_folder, dest, extra_sources)` does it, with these checks:

1. **Source check (patch time).** A picture is installed only when the game copy's own file (`<game>/<source>`; the
   patcher's own pictures, keys `vvfp/<name>`, map to the patcher's repo files through `extra_sources`) exists and
   its SHA-256 equals the listing's `source_sha256`. A picture a mod changed, or one the game does not have, is left
   out: the game keeps its own art for it. The result lists what was left out.
2. **Art check (patch time).** A `.dds` is used only when the `png_sha256` it records equals the listing's; otherwise
   the PNG is used, and only when its SHA-256 equals `png_sha256` (a split picture: its parts, checked and stitched
   as in "Pictures over 95 MB"). Neither: left out, and named under `damaged` in the result.
3. **Load check (run time, in the DLL).** index.txt carries the FNV-1a 32 of each game file as it was at patch time.
   When the game first loads that picture, the DLL hashes the file the game opened; if it differs (a mod installed
   after the patch), that picture keeps its original art for the session. Each picture is loaded once, on its first
   draw, into one GPU texture; nothing is resized or compared per frame.
4. **Tiles (run time, in the DLL).** The tile size is the graphics card's largest texture (read from the device when
   it is made), capped at 8,192. A picture wider or taller than a tile is cut into a grid of tiles, any number a side
   (up to 64), each its own texture counted in the memory budget by its own size. Cuts fall only on box edges: a
   sheet cell with its gutters, or a glyph with its gutters. So every cell or glyph lies in one tile, the draw takes
   it from that tile, and its filtering reads only its own gutter (no seams). The safety net: a picture that cannot
   be cut keeps its original art for the session, and the HD Graphics Log says why once. That covers a whole picture
   (one box), a BC3 file, a sheet with a cell or glyph bigger than a tile, or more than 64 tiles a side. A tiled
   picture is logged once too ("drawn from N x M tiles").
   The packager warns at build time about any texture over 16,384 px (`too_big`).
5. **Tile files (patch time).** A sheet too big to decode whole in a 32-bit game is installed as tile files. That
   means a grid or glyph sheet that would tile at 8,192, or whose RGBA is over 128 MB. `install` cuts it by the same
   rule on the same boxes (`tile_cuts`, `tile_boxes`) into tiles of at most 4,096 a side, so at most 64 MB is decoded
   at a time and any D3D9 card takes them. The files are `<file stem>.tile<j>_<i>.png`, and no file holds the whole
   sheet. In index.txt the picture's `file` is `*`, followed by one line a tile:

   ```
   T  i  j  x0  y0  x1  y1  file      tile (i, j) holds the texels [x0, x1) x [y0, y1)
   ```

   The DLL decodes one tile file at a time into its own texture. If the files don't make a whole, gapless grid, or
   a tile is bigger than the card takes, that picture keeps its original art, logged once. A whole picture is never
   cut and installs as one file. A BC3 picture is a whole picture, so there are no BC3 tiles.

index.txt, one tab-separated line a picture, then one line a glyph for fonts:

```
P  name  file  kind  logical_w  logical_h  texture_w  texture_h  cell_w  cell_h  cols  rows  gutter  fnv
G  x0  y0  x1  y1  tx  ty
```

`name`: the picture's file name, lower case; `kind`: 0 whole, 1 grid, 2 glyphs; `fnv`: 8 hex digits.

**Difference from FP's laptop branch today:** FP installs `listing.json` + PNGs only. VV adds `index.txt` and the
`.dds` files because the renderer is native C in a 32-bit game: it parses a flat text index with no JSON parser and
no SHA-256 code, and BC3 keeps the 4x set inside the 32-bit process (all 4x art resident: 810 MB of GPU memory with
BC3, about 4x that for the big pictures without it). The folder name and place are the same as FP's. A patcher that
adopts VV's renderer runs `install` (or the same steps) so `index.txt` is there.

## (b) The INI file: section, keys, defaults, bad values

The file is `Sharp Picture.ini` beside the DLL (the same file the AI 4K Filter reads), section `[Sharp Picture]`:

| key | values | missing or bad |
|---|---|---|
| `HDScale` | `2` or `4`: HD Graphics at that scale | `0`: HD off (the filter as released). Any other value, including `1`, is off in a shipped build (`1` is a 1x GPU check, debug builds only). |
| `HDBudgetMB` | 64-2048: the art textures' GPU budget, least-recently-drawn evicted past it | 1024 at 4x, 512 at 2x; clamped to 64-2048. The patcher does not write it. |
| `Style`, `Strength`, `Stretch` | the filter's, unchanged (`Style=ai-4k\|pixel-sharp`, `Strength=0..100`, `Stretch=0\|1`) | as released |

The patcher writes `HDScale=` only when HD is on (`vv_fun_patcher.sharp_picture_ini_text`: the kit's `ini_text`, then
`HDScale=<k>`); Disabled writes no `HDScale` line. FP writes the same key the same way.

## GPU memory (all of a scale's art resident at once)

| game | 2x | 4x lossless | 4x with BC3 on the big pictures |
|---|---|---|---|
| VV1 | 0.21 GB | 1.16 GB | 0.81 GB |
| VV2 | | 1.57 GB | 1.09 GB |
| VV3 | | 2.06 GB | 1.45 GB |

The renderer never holds all of it: each picture is uploaded at its first draw and textures are kept under
`HDBudgetMB` (1024 MB at 4x, 512 MB at 2x), least recently drawn evicted first, so only what the scenes on screen
draw is resident. A texture that cannot be made (out of video memory) is tried once more after every picture not
drawn in the current frame is released; if it still fails, that picture stays on its original art for the session;
a device failure stops HD for the session and the filter draws. Integrated GPUs (Iris Xe class) share system memory;
the BC3 copies matter most there. Live run 3 (VV1 at 4x on an integrated GPU, title, village, Options dialog,
Villager Detail, Technologies): peak private bytes 234 MB, virtual size 598 MB, GPU process memory (dedicated plus
shared) 427 MB.

**The choice is logged** (the shipped DLL, not a debug build): `HD Graphics Log.txt` in the DLL's folder, started
fresh each session, 200 lines at most, written only when something happens (never per frame): how HD started (scale,
pictures installed, budget, or "without HD art"); a picture whose HD art was not used (the game's file differs from
the one the art was made from, the file is missing or damaged, or no graphics memory for it) and that its original
art is drawn; each time the budget released pictures (budget, MB before, how many; first 20 times); a retry after
releasing pictures to make room; and why HD stopped (the AI 4K Filter then draws). Each game's art is taken into
the renderer branch with its address table (hd_render.h's HD_MAPS): A New Home, then The Lost Children and The
Secret City (their routines are A New Home's, only moved). The Secret City adds two routines that write the screen's
pixels themselves, hooked too: the fading line 0x403D20 (the rain: each pixel its own alpha, the game's exact walk
and ramp, checked against the stock routine in unicorn) and the raw copy 0x403610 (the Flash intro's frames: each
copy is uploaded as it is drawn, so the intro is drawn by HD, at its own 1x detail). The Tree of Life and New
Believers follow (their routines are the same ones built by a newer compiler: other bytes, the same signatures, struct
offsets and arithmetic; docs/wip/hd-renderer-vv4-vv5-hook-map.md), with The Secret City's two screen writers (the
splash video's raw copy, the weather's graded line) and two things of their own: the Focus Window (the magnifier
lens, a picture made from the screen: hd_focus.h) and, in New Believers, a filled triangle (hd_tri.h). Their art
(assets/hd_art/vv4 and vv5, 2x and 4x) is made on feat/hd-art-pipeline-vv1 like the others' and read from the same
place.

## (c) The Upscaling tab control

On each HD game's page of the Upscaling tab (the games in `SHARP_PICTURE_HD_GAMES`: A New Home, The Lost
Children, The Secret City, The Tree of Life and New Believers):

- Label: **HD Graphics:**
- Choices (radio buttons, one line): **Disabled** / **2x HD Graphics** / **4x HD Graphics**
- Help text under it: `PICTURE_HD_HELP` in `src/vv_fun_patcher_gui.py`: what HD does, that the AI 4K Filter works
  on top of the HD picture with its style and Strength (Strength 0: Pixel-Sharp alone), Owner's Defaults, the
  fallback to the filter for the session, that HD keeps all its art loaded only when the card has room, and **Use it
  with Fix Vanilla Bugs** (its full screen mouse fix maps clicks through `VvfpSharpPictureRect`).
- Saved at once in the patcher's settings under its own key `picture_hd`: `{"vv1": 0|2|4}`; a missing or bad value
  is 0.
- Default Patches: **Disabled**. Owner's Defaults: **4x HD Graphics**, with the AI 4K Filter on at Strength 50.
- The row is self-contained: `build_picture_hd_row(parent, variable, on_change)` in `src/vv_fun_patcher_gui.py`
  packs it into any frame. The Upscaling tab (feat/upscaling-tab) gives it an empty frame per game
  (`upscaling_hd_frames[game]`) between the filter box and the preview.

How it combines with the rest of the tab (the owner, 2026-12-11: every picture setting lives only on this tab):

- **HD off:** exactly the released AI 4K Filter at its style and Strength.
- **HD 2x/4x:** the HD renderer draws every frame, and the AI 4K Filter's fit works on top of it in the tab's style
  and Strength (`hd_show`; Strength 0: Pixel-Sharp alone), shown with the tab's per-game Picture size
  (`upscaling_fits`, the same `Stretch=` key). Picture size **Off is never grayed out** (owner ruling, PR #1001):
  with HD or the filter on, Off keeps the game's shape (`Stretch=0`) and Stretch to Screen fills the window
  (`Stretch=1`). A saved "bars" value reads as Off.
- Integration with the Upscaling tab (PR #1001): the row packs into `upscaling_hd_frames[game]`; its scale goes to
  `upscaling_companion_needed(filter_on, fit, hd_scale)` (also from `_upscaling_fit_only_ids`), so HD alone ships the
  DLL; `HDScale=` is added in `sharp_picture_ini_text(game)` after the kit's `ini_text` (untouched); the tab's
  preview reads `App._upscaling_preview_settings(game)`.
- **Any HD failure** (no Direct3D 9Ex, a device or texture failure, a hook check that does not match the game): HD
  stops for the session and the filter, as set, draws from the next frame on. A picture with no HD art, or a changed
  one, is drawn from the game's own picture at k times, so nothing is ever missing.
- HD needs the renderer's DLL installed: until #1001 merges that comes with the AI 4K Filter row; after it, HD on
  also installs it.

## (d) How the patcher's own windows pick HD art

Previews, Picture Studio, pickers and popups that show a game picture use the shared picture kit's helper (FP's kit
7.3, `src/picture_kit/hd_art.py`, copied byte for byte): `open_hd_art(root, game, scale, image_cls)` with `root` the
patcher's own `assets/hd_art` (never the game copy's `HD Art` folder), returning an `HdArt` or None when HD is
Disabled or the art is not there. It finds a picture by its `source` key in `listing.json`, refuses one whose game
bytes differ (`source_sha256`, pass `source_bytes`) and checks each PNG against `png_sha256` before use. Every PNG
named in the listing ships, so this works for the big pictures too (the `.dds` copies are for the game only).

Speed rule (FP's laptop measurement, 2026-12-11: decoding and shrinking one 4x background in plain Python takes about
41 s):

- **Do not call `HdArt.picture` (or decode HD PNGs) on a window's thread, and do not use the 4x art in windows.**
  Windows use the **2x** art (whatever the game's scale), shrunk to the size the window shows.
- Make each window-size picture **once, off the window's thread**, and **cache it on disk** keyed by
  `png_sha256` + the target size (FP: `picture_image.hd_picture` / `hd_png`). Later opens read the cached PNG.
- Until the cached picture is ready, show the original picture; swap when it is.

Note for whoever copies kit 7.3: its `tests/test_filter_preview.py` needs the new `zoom_label` key in its widget list
and its TEXTS key set (FP commit 2f62709, tests only).

VV's patcher windows do not use HD art yet; when they do, they follow this section.

## (e) Skin tones with HD Graphics on

Owner rules: everyone shows their set tone; a toned villager appears toned at once (no default-then-toned flash).

**Done (patch time, `package_hd_art`'s derived pictures; the owner, 2026-12-11: "make every resized/toned form once
and cache it"):** each tone sheet the patcher makes at 1x (`vvfp_skin_NN_<sheet>` in Images) gets that tone's HD sheet
for the chosen scale, made from the sheet's HD art and the 1x pair (the sheet, its tone copy). Every skin rule (lips,
eyes, brows, hair, forehead, both eyes alike, the owner's hand edits) is already in the 1x copy, so the HD sheet keeps
them:

1. **Which texels change:** those whose 1x pixel the tone copy changed (the mask is the 1x difference, scaled per cell,
   never across cells: 1x pixel (x, y) of cell (c, r) covers texels `origin + [k*x, k*x+k) x [k*y, k*y+k)` with
   `origin = (c*(cell_w*k + 2*gutter) + gutter, r*(cell_h*k + 2*gutter) + gutter)`; a gutter texel follows the cell's
   edge pixel it extrudes). Every other texel is the HD art's own, byte for byte (tested). Alpha is never changed.
2. **The change:** a changed texel is the toned color plus the HD art's own detail there (the texel less the base
   color), the detail scaled by the toned pixel's luma over the base's (held to 0.2..3). The toned and base colors are
   spread smooth (bilinear within the cell, over changed pixels only, so an unchanged neighbor such as an eye white or
   hair lends nothing), so the tone follows the HD art's shapes, not the 1x squares.
3. **Install:** each HD tone sheet goes into `HD Art\<k>x` with its own `index.txt` line (name: the 1x tone file's
   name; the base sheet's layout; fnv: the tone file's FNV), so the renderer loads it like any other picture: once, at
   first draw, no change to the DLL. Tile files apply as to any sheet.
4. **Cache:** `HD Art\Toned <k>x`, one file per (DERIVE_VERSION, k, the HD art's `png_sha256`, the base sheet's and the
   tone copy's SHA-256); a patch with nothing changed copies from it (VV1 4x: 150 sheets made in about 2 minutes the
   first time, a few seconds after), and a file no longer used is removed. Only the scale chosen is made; GPU memory
   holds only the tones on screen (the renderer's lazy load and budget).

Later, if memory needs it: the same mapping as a pixel shader (base HD texture + HD mask + a small per-tone mapping
texture), which avoids one sheet per tone. Not needed for VV1 at 2x or 4x.
