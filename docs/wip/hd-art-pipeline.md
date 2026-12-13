# HD art pipeline (offline, developer tool): format and how to run it

Branch `feat/hd-art-pipeline-vv1`. VV1 (A New Home) first. Code: `src/hd_art_pipeline/hd_art_build.py` (game-agnostic) and `src/hd_art_pipeline/vv1_config.py` (which pictures VV1 loads and how each is cut, read from `src/vv_assets_vv1.py` and `data/font_glyph_tables.json`). Tests: `tests/test_hd_art_pipeline.py`.

Nothing here ships with the patcher: numpy, scipy, Pillow and onnxruntime are developer-only. The model is waifu2x swin_unet "art" (`scale2x.onnx`, `scale4x.onnx`), not in the repo.

**The owner's decision (2026-12-11):** use this for every VV, VF, PT and FT game. HD art is off by default and on in Owner's Defaults, and 4x is the Owner's Defaults choice.

## Using it in another patcher (byte for byte)

Copy `src/hd_art_pipeline/__init__.py` and `hd_art_build.py` unchanged. `hd_art_build.py` imports only the standard library, numpy, Pillow, scipy and onnxruntime, nothing of any patcher. Then write one config module per game.

## Writing a game config

A config is any importable module with `pictures(source: Path) -> list[Picture]`. `source` is a COPY of the game's folder. Run it with `--game <name>`, which loads `hd_art_pipeline.<name>_config`, or with `--config <module>`. List exactly the pictures the game loads: read them from the game's loader and sprite constructors, not from a folder listing. Each picture is a `hd_art_build.Picture`:

```python
from hd_art_pipeline.hd_art_build import Picture
Picture(key="Images/male_heads.png", path=source / "Images" / "male_heads.png",
        kind="grid", cols=7, rows=20, note="")          # a sprite sheet: cell = (W // cols) x (H // rows)
Picture(key="Images/main_BG.png", path=..., kind="whole")
Picture(key="Images/ldwarialbold.png", path=..., kind="glyphs",
        glyphs=[(65, 4, 0, 17, 20), ...], spacing=1)     # (char code, x0, y0, x1, y1) boxes, the font's spacing
```

- **key** is the name the renderer looks the art up by, as the game names the file relative to its folder. Use a prefix such as `vvfp/` for patcher-added art.
- **Sheets: use the engine's own cut.** Cells are integer-divided (any remainder is recorded and dropped). A sheet split over several files (VV's body grids) is one `grid` Picture per file, with that file's own cols x rows.
- **Fonts:** give every glyph box from the game's glyph table and the font's spacing.
- **Special cases:**
  - pictures the game picks between at run time: list them all;
  - JPEG twins the game never names: leave them out;
  - patcher art that replaces game art: same layout as the picture it replaces;
  - DRM or splash art drawn by Windows: leave it out.
- `vv1_config.py` is the worked example. Its tables come from `src/vv_assets_vv1.py` (every constructor call in the stock exe) and `data/font_glyph_tables.json`.

## Running it (exact commands, PowerShell)

```
cd src
$env:HD_ART_MODELS = "<folder with scale2x.onnx and scale4x.onnx>"
python -u -m hd_art_pipeline.hd_art_build --game vv1 --source "<COPY of the game folder>" --out "<output folder>"
python -u -m hd_art_pipeline.hd_art_build --game vv1 --source "<copy>" --out "<out>" --only male_heads.png MapX0Y0.jpg
python -u -m hd_art_pipeline.hd_art_build --game vv1 --source "<copy>" --out "<out>" --scales 4
```

The default is both scales, 2 and 4. Never point `--source` at a real game install: copy it first, because the vanilla folders are read-only for us.

### On the GPU (DirectML)

Add `--gpu <adapter number>`. This needs `onnxruntime-directml` plus `onnx` instead of plain `onnxruntime`. The two packages conflict, so keep them in a separate venv:

```
python -m venv <tools folder>\hd-venv-dml
<tools folder>\hd-venv-dml\Scripts\python.exe -m pip install onnxruntime-directml onnx numpy scipy pillow
<tools folder>\hd-venv-dml\Scripts\python.exe -u -m hd_art_pipeline.hd_art_build --game vv1 --source "<copy>" --out "<out>" --gpu 1
```

The stock model gives wrong pictures on DirectML, so `directml_safe_model()` rewrites it in memory before use. Both rewrites give identical numbers on the CPU:
- Reshape `allowzero` is set to 0. DirectML refuses `allowzero=1`, and no shape here ever holds a 0.
- The one constant negative Pad, a 6-pixel crop, becomes a Slice. DirectML computes negative pads wrongly: every pixel was off, with a mean error of 0.40.

Checked on 2026-12-11 against the CPU output, on female heads 4x, two map tiles 2x and the arrow glow 2x:
- The finished pictures differ by at most 1 step of 255.
- No value is off by more than 1, so the cache is shared and the provider is not part of the cache key.

Adapter numbers follow Windows' adapter order. Pick the discrete GPU; on the build machine that is adapter 1, and adapter 0 failed on a map tile. Each new input shape costs a one-time compile, so the first pictures of a run are slow.

A rerun reuses everything in `<out>/cache` whose key still matches, so only changed pictures are made again. The cache key is sha256 of the source file's sha256, the model name, the scale, `PIPELINE_VERSION` and the layout (kind, cols, rows, glyph boxes, gutter, pad). Change `PIPELINE_VERSION` whenever the processing changes, and every picture is made again.

Samples: `python scripts/hd_art_samples.py --images <copy>/Images --models <onnx folder> --out <folder>` (VV1 sample choices), and `scripts/hd_font_sample.py` for fonts.

When a full run ends it prints `summarize()`: sizes on disk, megatexels, and GPU memory with every picture resident, both lossless RGBA8 and with BC3/DXT5 for the big environment pictures only (whole pictures with both sides 512 or more at 1x, the same rule the renderer's packager uses; text-heavy help screens stay lossless). Faces, outlines and fonts always stay lossless.

## Output layout

```
<out>/vv1/2x/<file>.png      2x art
<out>/vv1/2x/listing.json
<out>/vv1/4x/<file>.png      4x art
<out>/vv1/4x/listing.json
<out>/cache/<cache_key>.png  plus <cache_key>.json
```

`<file>` is the source key with "/" turned into "__", plus ".png". For example, `Images/male_heads.png` becomes `Images__male_heads.png.png`.

## Repo layout (decided 2026-12-11; the laptop branch and the renderer use exactly this)

The finished art is committed into the repo, copied unchanged from `<out>/<game>/<scale>/` (never the cache):

```
assets/hd_art/<game>/<scale>/listing.json
assets/hd_art/<game>/<scale>/<file>.png
```

- `<game>` is `vv1` ... `vv5` (later `vf1`, `vf2`, `pt`, `ft` in their own patchers, same shape); `<scale>` is `2x` or `4x`.
- Nothing else goes in these folders: no cache files, no samples, no scratch.
- One commit per game and scale. Every file stays under 95 MB (GitHub refuses 100 MB); the largest so far is about 11 MB, so no Git LFS.
- `.gitattributes` marks `assets/hd_art/**` as `-text`, so the PNGs and `listing.json` keep their exact bytes (`png_sha256` is checked against them).
- The renderer finds a picture by its `source` key in `listing.json`, never by guessing a file name.

**BC3 (.dds) files are not committed.** The PNGs are the one source. The BC3/DXT5 copies of the big environment pictures (whole pictures with both sides 512 or more at 1x; faces, outlines, fonts and text-heavy help screens stay lossless) are made from these PNGs by one encoder, the renderer's packager on `feat/hd-shadow-renderer-vv1`, when the patcher is built or when the art is first cached on the player's machine. Each made .dds records the `png_sha256` it came from, so a changed PNG makes it again. The 23 VV1 .dds files the renderer helper made with its own encoder are test output only; they are not a second source and are not committed. If shipping ever needs pre-made .dds files, they go beside the PNGs as `assets/hd_art/<game>/<scale>/bc3/<file without .png>.dds`, made by that same packager.

## listing.json (format "vvfp-hd-art-listing", version 1; stable)

The top level has these keys: `format`, `version`, `game`, `scale`, `model`, `pipeline_version` and `pictures` (a list). Each picture has:

| key | meaning |
|---|---|
| `file` | the PNG's name in this folder (straight RGBA8, not premultiplied) |
| `source` | the game's own name of the picture, e.g. `Images/male_heads.png`; patcher art is `vvfp/<name>` |
| `source_sha256` | the SHA-256 of the source file |
| `scale` | k: 2 or 4 |
| `model` | e.g. `waifu2x/swin_unet/art/scale4x` |
| `pipeline_version` | the pipeline's version; changing it invalidates the cache |
| `cache_key` | sha256 of (source sha256, model, scale, pipeline version, layout), first 32 hex digits |
| `kind` | `whole`, `grid` or `glyphs` |
| `logical_w`, `logical_h` | the original picture's size: gameplay and layout always use these |
| `texture_w`, `texture_h` | the PNG's size |
| `cell_w`, `cell_h`, `cols`, `rows` | the engine's cut: cell = logical size // cols, rows (integer division, as 0x409F90 does it) |
| `gutter` | texels of extruded edge around every cell or glyph (0 for whole pictures) |
| `unused_remainder` | only when the size doesn't divide: right and bottom logical pixels the engine never draws (not in the texture) |
| `edge_unmatted` | true when the picture's edges were black-matted and un-matted (see below) |
| `spacing`, `glyphs` | fonts only (see below) |
| `mapping` | the same rule in words |
| `png_sha256` | the SHA-256 of the PNG |
| `note` | optional |

**Whole pictures** (`kind` whole, or a 1 x 1 grid). The texture is exactly k*W x k*H, and logical (x, y) maps to texel (k*x, k*y). Sample with clamp addressing.

**Grids** (sprite sheets).
- Cell (c, r) covers the logical rect (c*cell_w, r*cell_h, cell_w, cell_h).
- Its texels start at (c*(cell_w*k + 2*gutter) + gutter, r*(cell_h*k + 2*gutter) + gutter) and are exactly cell_w*k x cell_h*k.
- A sub-rect at (x, y) inside the cell maps to (k*x, k*y) from that origin.
- The gutter repeats the cell's own edge texels, alpha included, so bilinear sampling with D3D9 texel centers never reads a neighbor cell.
- Every cell was upscaled alone and padded only with its own edge pixels.

**Fonts** (`kind` glyphs).
- `glyphs` is a list of `{"code", "logical": [x0, y0, x1, y1], "texels": [x0, y0, x1, y1], "advance"}`.
- `logical` is the glyph box in the original font picture; `texels` is its box in the HD atlas, exactly k times the size, with `gutter` texels of extrusion around it.
- `advance` is the box width plus the font's `spacing`, exactly as the game advances. Line height, baseline and wrapping stay logical.
- A character the font lacks uses the first glyph, as in the game.
- One white atlas per font: apply text colors at draw time.

## Pictures over 95 MB

GitHub refuses files of 100 MB, and every committed file stays under 95 MB. For a PNG of 95 MB or more:

1. **Try lossless first.** Run oxipng on it (lossless, e.g. `oxipng -o 4 --strip safe <file>`). If it is now under 95 MB, keep it as one file and write its new `png_sha256`.
2. **Split only if it is still 95 MB or more.** Cut it into full-width horizontal bands, top to bottom, each part under 90 MB, named `<file>.part1.png`, `<file>.part2.png`, ... (`<file>` as in "Output layout").
3. **List it.** The picture's entry has no `file` and no `png_sha256`. Instead it has:

```
"parts": [{"file": "<file>.part1.png", "y": 0,  "height": H1, "png_sha256": "..."},
          {"file": "<file>.part2.png", "y": H1, "height": H2, "png_sha256": "..."}, ...],
"rgba_sha256": "<SHA-256 of the whole picture's raw RGBA8, row-major, 4 bytes a pixel>"
```

Every other key stays as for any picture. The parts' heights add up to `texture_h`, and each part is `texture_w` wide.

The renderer's packager (`src/package_hd_art.py`, VV's renderer branch) checks each part's `png_sha256`, stitches the parts, and checks the size and `rgba_sha256`. After that the picture is treated like any other. If anything doesn't match, that picture is refused like a damaged file, and the game keeps its own art. The patcher contract (`docs/wip/hd-patcher-contract.md`, "Pictures over 95 MB") has the install side.

## How each picture is made (pipeline 1.0)

**Detecting premultiplied (black-matted) edges.** `is_black_matted(picture)` looks at the half-clear pixels, alpha 0.25-0.75. If their color / alpha is within 0.7-1.3 of the nearest solid pixel's brightness, the edges were antialiased against black: their color is already multiplied by alpha. It is decided once per whole picture, never per cell. VV1's heads and bodies are matted; its buttons, huts and glows are not.

1. **Cut.** Each cell or glyph is cut out alone and padded only with its own edge pixels. Big pictures are tiled (192-pixel tile centers, 16-pixel overlap discarded).
2. **Color.** The color is upscaled with no edge in it:
   - if the picture is black-matted (its edge colors are already multiplied by alpha, which is true of the villager heads and bodies), those colors are divided by alpha;
   - edge pixels whose color can't be trusted, and clear pixels, take the nearest solid color.

   This removed the dark rims.
3. **Alpha.** The alpha goes through the model as 3 channels. On hard cut-out outlines, it is bicubic, steepened to about one 1x pixel wide (no stair steps).
4. **Correction.** A masked back-projection, done on premultiplied color and alpha through a 0.8-pixel blur, keeps the color and alpha totals of every small area, except on hard outlines. Faint shadows, glows and sparkles keep their strength.
5. **Finish.** Clear texels take the nearest visible color, so bilinear sampling never pulls black in.

## Samples and evidence

These are made by `scripts/hd_art_samples.py` and `scripts/hd_font_sample.py`, from a copy of the Images folder. Each sample is drawn at the same logical size, 4 screen pixels per game pixel, on gray and on a checkerboard. The numbers are in the samples' `*_numbers.json`.

## Pictures the exes name but no vanilla game ships (checked 2026-12-11, read-only)

Configs skip these and print them. There is no art to process:

- SPLASH1/2/3_BG.JPG (VV2-VV5). The game builds them only when the file exists (VV2 0x40A690) and falls back to SPLASH_BG.JPG, which ships.
- loading_logo.png and menu_logo.png (VV3-VV5).
- small_logo.png (VV3-VV5).
- story3_page1mask.png (VV3, VV4).
- VV5 only: Tech_colorcarving_slice1-6.png and the four collecting_*_collectionscreen.png. These are VV4 files left in VV5's table. They ship in VV4, and VV4's art covers them.

The evidence:

- **No packed archives.** No .zip or .pak exists in any game folder. The Assets folders hold only .dat game data, sm.xml and ldw_flash.swf.
- **The "PK\x03\x04" in each exe is code.** It is the unzip library's signature compare, inside .text, not an archive.
- **No embedded art.** The exes' .rsrc holds only icons and the manifest, and no exe contains an image signature.
- **No copies elsewhere.** A search of every vanilla VV folder finds none of these names.

**Not covered:** ldw_flash.swf (VV3-VV5, 8 JPEGs), the LDW intro. The Flash control renders it into a bitmap, and the game copies each frame onto its screen with its own raw copy routine (The Secret City 0x403610). The renderer hooks that copy and draws each frame as it comes, at the intro's own 1x detail; it has no HD art.
