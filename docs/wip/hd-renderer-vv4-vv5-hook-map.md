# HD renderer hook map: The Tree of Life (VV4) and New Believers (VV5)

Research only (no code). This is where the HD shadow renderer's hooks go in VV4 and VV5, worked out from A New
Home's renderer (`native/vvfp_sharp_picture/hd_render.h` on `feat/hd-shadow-renderer-vv1`, 94ebfaa56). It follows
the format of `docs/wip/hd-renderer-vv2-vv5-hook-map.md` on `research/hd-hook-map-vv2-vv5` (7f012a1e9), which maps
VV2 and VV3. The main-PC researcher's starting candidates (coordinator, 2026-12-12) were checked one by one; each
row says whether it held.

## How it was found

- Exes: copies of the clean games from this laptop's vanilla game folder (static analysis only: nothing was run,
  and no exe or install was changed). A New Home's exe was read the same way for the VV1 side.
  - `Virtual Villagers - The Tree of Life.exe`: 929,792 bytes, MD5 0FA1B3AE6ECEF31E87B2935BD5177AD8.
  - `Virtual Villagers - New Believers.exe`: 991,232 bytes, MD5 A4D5A0C05032D48935E358E71B4D0FF3.
- Tools: capstone 5.0.7 and pefile (Python). Function starts are the direct `call` targets in .text, the
  `mov ecx,[ecx]; jmp` facade targets and the MSVC RTTI vtables (class names from the type descriptors).
- **VV4 and VV5 were built by a newer compiler than VV1-VV3** (stack cookies, `_ftol2_sse`, folded one-line
  getters such as `mov eax,[ecx]; ret` at 0x41DDD0, int3 padding instead of nops), so the byte-for-byte and
  instruction-for-instruction diffs that VV2 and VV3 pass cannot pass here. Each routine was matched by meaning:
  - **call graph**: the same callers (the engine's facade) and callees (the pre-clip, the hit-flag getter, the
    scaled body, the rectangle fill) as VV1's routine, and the same SDL imports in the same order;
  - **signature**: the same `ret` size and the same stack offset for every argument it reads;
  - **struct offsets**: a normalized instruction diff (absolute addresses and call targets masked; struct
    displacements, immediates and stack offsets kept) of each pair of routines. For every hooked routine the set of
    non-stack displacements is **identical** to VV1's (none only in VV1, none only in VV4/VV5); the instruction
    ratio is given as a measure of how much the compiler changed the code;
  - **arithmetic**, where `hd_math.h` mirrors it (the Ex blitter's scaled geometry, the pre-clip, the rectangle clip):
    read side by side, operation by operation.
- Every SDL call site was accounted for (each `SDL_UpperBlit`, `SDL_LockSurface`, `SDL_CreateRGBSurface`,
  `SDL_ConvertSurface`, `SDL_FillRect` and `IMG_Load` call belongs to a routine below), so a draw path that does not
  end in a listed routine would have shown up as an unexplained lock or blit.
- Companion collisions: every hex constant in `native/` that falls in a listed routine was checked against the
  companion's own tables; the companions that patch import slots were listed by the import names they look up.
- **Confidence:** *confirmed* means the routine's role, signature and struct offsets were proven statically as
  above (call graph, imports, `ret` size, argument offsets, displacement sets); the code itself differs from VV1's
  only as the newer compiler arranges it. *likely* means the role was inferred from the code but not seen running
  (or the arithmetic matches step by step but was not run against `hd_math.h`). *unsure* means it still needs a
  live check.
- File offsets: in both exes .text and .rdata start at file offset = VA - 0x400000, so every address below is its
  own file offset less 0x400000 (VV4 0x40B050 is file 0xB050).

## Shared facts (VV1, VV4 and VV5)

- All of them use **SDL2 2.0.3** (the same `SDL2.dll`, MD5 9294A6A1...9068) and SDL2_image 2.0.0, with loose
  `Images\` folders. VV4 and VV5 import exactly VV1's 46 SDL2 and 2 SDL2_image functions (only the IAT addresses
  differ), through `jmp [slot]` thunks, so H6, H7, `SDL_CreateRGBSurface` and `SDL_ConvertSurface` stay IAT hooks
  via `sp_import`, with no per-game addresses. Nothing imports `SDL_SetSurfaceAlphaMod`, `SDL_SetSurfaceBlendMode`
  or `SDL_UpperBlitScaled`: every scaled or faded draw is the engine's own CPU code, as in VV1.
- `SDL_Surface` and `SDL_PixelFormat` offsets (`HD_S_*`) are the same.
- **The gfx object's offsets are the same:** target +0x30, logical w/h +0x08/+0x0C, clip +0x60..+0x6C. So are the
  image object (`*image` is the surface, `image[4]` the flag the loader sets), the sprite (+4: image) and the font
  (+12: image; its colored-copy cache list at +0x41C, as in VV1).
- The engine's facade is the same design: small methods that `mov ecx,[ecx]` and call or `jmp` the real routines.
  Every caller of the Ex blitter, the plain blit, the tinted blitter, the rectangle fill and the line is a facade
  method or a text draw, so no game code reaches the primitives another way.
- Text: both text draws call the colored font copy (H8), the pre-clip, SDL_UpperBlit (H6) and the Ex blitter (H2),
  as VV1's 0x409160 does. They need no hook of their own.
- The hit-test reader (`LockSurface` + `SDL_GetRGBA`) reads the 1x surface, as in VV1. **Nothing checks an image's
  size against HD art.**
- **New in VV4 and VV5 (not in VV1-VV3):** an offscreen picture made from the screen itself. A blank sprite is
  created at run time (0x40B2A0 in VV4), a part of the screen is copied INTO it with `SDL_UpperBlit` (the screen
  is the source), its alpha channel is overwritten on the CPU from a mask picture (focusWindowMask.png), and the
  sprite is then drawn back like any other. This is the Focus Window (the magnifier lens). VV1's renderer refuses a
  draw whose source is the screen (`hd_drawn_from`), and never sees the CPU alpha copy, so this path needs new work
  (see the porting notes). Both games also keep VV3's two CPU screen writers (the raw frame copy and the
  alpha-graded line).

---

## VV4 -- The Tree of Life

`Virtual Villagers - The Tree of Life.exe`, 929,792 bytes, 800 x 600. Every VV1 hook has a counterpart with the
same signature and the same struct offsets; every main-PC candidate below was **confirmed** at the address given.
The SDL-using routines VV1 does not have: the raw frame copy, the alpha-graded line, the screen grab, the mask
alpha copy, the blank-sprite creator, a second text draw, and a window-mode switch (0x409470, no drawing).

| Hook | VV1 | **VV4** | Entry bytes (whole instructions) | Signature (thiscall unless noted) | Confidence |
|---|---|---|---|---|---|
| H1 picture loader | 0x40A530 | **0x40B050** (file 0xB050, ends 0x40B29B) | `81 EC 40 01 00 00` (6) | (image, name); ret 4 | confirmed |
| H2 Ex blitter | 0x403D70 | **0x404CB0** (file 0x4CB0, ends 0x406912) | `83 EC 5C D9 EE` (5) | (src, x, y, sx1, sy1, sx2, sy2, float alpha, float scale, centered); ret 28h | confirmed |
| H3 tinted blitter | 0x408C60 | **0x408F60** (file 0x8F60, ends 0x40936E) | `83 EC 34 53 8B D9` (6, = VV1's) | (sprite, x, y, sx1, sy1, sx2, sy2, tint RGBA, alpha, scale); ret 28h | confirmed |
| H4 rectangle fill | 0x403240 | **0x403BC0** (file 0x3BC0, ends 0x403E50) | `83 EC 14 55 56` (5) | (int rect[4], r, g, b, a); ret 14h | confirmed |
| H5 line | 0x403460 | **0x403E50** (file 0x3E50, ends 0x404278) | `83 EC 18 8B 44 24 24` (7, = VV1's) | (x1, y1, x2, y2, r, g, b, a); ret 20h | confirmed |
| H8 colored font copy | 0x402510 | **0x4029C0** (file 0x29C0, ends 0x402B4A) | `83 EC 0C 56 8B F1` (6) | (font, color RGBA); ret 4 | confirmed |
| H6/H7, Create, Convert | IAT | IAT: UpperBlit 0x48A244, FreeSurface 0x48A294, CreateRGBSurface 0x48A298, ConvertSurface 0x48A2EC | (by name via `sp_import`) | cdecl | confirmed |
| new: raw frame copy (CPU screen writer) | none | **0x403AA0** (file 0x3AA0, ends 0x403BB7; facade `jmp` at 0x408172) | `83 7C 24 14 00` (5) | (x, y, w, h, must-be-0, const uint32 *pixels, src pitch in bytes or 0); ret 1Ch | confirmed |
| new: alpha-graded line (CPU screen writer) | none | **0x404280** (file 0x4280, ends 0x40463A; facade 0x4082F0) | `83 EC 1C 8B 44 24 20` (7) | (x1, y1, x2, y2, color 0x00BBGGRR, float alpha1, float alpha2); ret 1Ch | confirmed |
| new: screen grab (Focus Window) | none | **0x404640** (file 0x4640, ends 0x4046E6; facade `jmp` at 0x408422) | `83 EC 24 53 8B 5C 24 30` (8) | (sprite, int rect[4], x, y); ret 10h | confirmed |
| new: mask alpha copy (Focus Window) | none | **0x40B3C0** (file 0xB3C0, ends 0x40B59B; ecx = image; sprite thunk 0x40A970) | `83 EC 08 80 79 04 00` (7) | (mask sprite, x, y, int rect[4] or NULL); ret 10h | confirmed |

The candidates as given by the main PC (loader 0x40B050, Ex 0x404CB0, tint 0x408F60, rect 0x403BC0, line
0x403E50, font 0x4029C0, screen maker 0x4084A0, raw frame copy 0x403AA0, gradient line 0x404280) all hold. The
main PC missed the screen grab and the mask alpha copy (the Focus Window), and the blank-sprite creator.

Evidence, row by row (normalized diff against VV1: instruction ratio; the displacement sets are identical in every
pair):

- H1: the same import sequence (`SDL_RWFromMem` / `IMG_LoadTyped_RW` / `SDL_FreeRW` for the packed path, `IMG_Load`,
  the 100 x 100 `SDL_CreateRGBSurface` stand-in at 0x40B232, `SDL_AllocFormat(ARGB8888)`, `SDL_ConvertSurface` at
  0x40B260, `SDL_FreeFormat`, `SDL_FreeSurface`), the same `.png` test that sets `image[4]`, the same
  `*image = converted surface`. Callers: the font constructor 0x4028A6, ldwImage 0x40A88B, ldwImageGrid 0x40ACBB.
  Ratio 0.711 (0.896 mnemonics).
- H2: the same alpha <= 0 and scale <= 0 early returns, the same alpha 1 scale 1 `SDL_UpperBlit` fast path (0x404D7B),
  the scaled size `trunc(w * scale)` / `trunc(h * scale)`, the centering `(dw - w) / 2`, the screen tests on
  gfx+0x08/+0x0C and the four clip amounts, in the same order as VV1's 0x403E66-0x403F60. 12 callers, all facade
  methods and the two text draws. Ratio 0.482 (0.703): the per-pixel loops are laid out differently.
- H3: calls the pre-clip 0x407EE0 (VV1 0x407E30), the sprite's hit-flag getter, `SDL_MapRGB`/`MapRGBA` on the
  target, locks target and source, calls the scaled body 0x406920 (VV1 0x405AD0), and otherwise the facade draw
  0x408AE0 (ends in H2) and H4. Same argument offsets as VV1 (tint at [esp+64h] after the prologue). Ratio 0.591.
  The picture-studio notes (`docs/picture-studio-assets-vv4.md`) already name it: the disabled look.
- H4: the same reject test (x1 > cx2, x2 < cx1, y1 > cy2, y2 < cy1), clip in place, `SDL_FillRect` of `MapRGB` when
  a == 1, else a locked blend; 4 callers (two facade fills, H5's straight lines at 0x403F44, H3's untinted case).
  Ratio 0.494 (0.795).
- H5: straight lines go to H4 (0x403F44), diagonal ones are a locked Bresenham walk; one caller, the facade 0x4082E4.
  Ratio 0.496.
- H8: white returns the font's own surface (`[font+0Ch]` then `*image`), any other color searches the +0x41C list
  and else makes a copy (`SDL_CreateRGBSurface` 0x402A53, lock both, AND `MapRGBA(r, g, b, 255)`). Callers: the two
  text draws. Ratio 0.766 (0.895).
- IAT: the four slots hold the named imports (pefile), and the game calls them only through the thunks 0x470A5E,
  0x470A40, 0x470A3A and 0x470B0C (`jmp [slot]`).
- Raw frame copy: reached from the facade method 0x408170, called once, from 0x420AD8 in theSplashScene's vtable slot
  6 (0x446960) through 0x420AA0, which asks a decoder object for its frame and copies it to the screen at (x, y). It
  checks the whole rectangle against the clip (no clipping: off-clip frames are skipped), locks gfx+0x30 and copies
  32-bit pixels row by row.
- Alpha-graded line: reached only from 0x46B6D0 (through 0x4082F0), part of the per-frame draw of the object at
  0x6C461C (called from theMainScene's slot 6 at 0x4425BF; random endpoints from 0x4036D0, next to the sunbeam.png
  sprite: likely the weather's streaks). Both endpoints must lie inside the clip (else nothing is drawn). It walks a
  Bresenham line and blends `dst = dst * (255 - a) >> 8 + c * a >> 8` per channel, `a` going from `alpha1 * 255 +
  0.5` to `alpha2 * 255 + 0.5` in 8.8 fixed point.
- Screen grab: `SDL_UpperBlit(gfx+0x30, &src, sprite's surface, &dst)`, the screen as the SOURCE, the rectangle cut
  to the sprite's size. One caller: theMainScene slot 6 (0x4424B0) at 0x442586 (`rect` = the global 0x4BF23C, the
  Focus Window's rectangle).
- Mask alpha copy: needs `image[4]` set on both (the blank sprite is made with it set); copies byte 3 (alpha) of
  every mask pixel into the image's pixel, both locked (the byte picked by `MapRGBA(255, 255, 255, 0)`'s low byte, so
  it is the alpha byte for both ARGB8888 and ABGR8888). One caller, 0x442598, right after the grab, with the mask
  sprite 19 (focusWindowMask.png) and (0, 0, NULL).

Ranges and the routines `hd_math.h` mirrors:

| Item | VV1 | **VV4** | Confidence |
|---|---|---|---|
| Screen maker (`HD_SCREEN_MAKER_LO/HI`) | 0x408380-0x408590 | **0x4084A0-0x4086C0** (its `SDL_CreateRGBSurface` call 0x40853B) | confirmed |
| Loader range (`HD_LOADER_LO/HI`) | 0x40A530-0x40A790 | **0x40B050-0x40B2A0** (its stand-in `SDL_CreateRGBSurface` 0x40B232, `SDL_ConvertSurface` 0x40B260) | confirmed |
| Pre-clip (`hd_game_clip`) | 0x407E30 | **0x407EE0** (ret 0Ch; the same tests and moves in the same order) | confirmed |
| Scaled pre-clip (the facade's, before H2) | 0x407ED0 | 0x407F80 (ret 14h) | confirmed |
| Ex blitter's scaled body, tinted (`hd_ex_scaled`, the tint's scale < 1 path) | 0x405AD0 | **0x406920** (ends 0x407ED2; called only from H3 at 0x40925F) | confirmed |
| Ex blitter's scaled path inside H2 (scale < 1, the box average) | 0x404128-0x4045B3 | 0x405018-0x405488 (the scale test `fld1; fcomp scale` at 0x404FFC) | likely |
| Plain blit (SDL_UpperBlit wrapper, caught by H6) | 0x403D00 | 0x404C40 (ret 1Ch; identical but for the call target) | confirmed |
| Text draw (uses H8/H6/H2) | 0x409160 | 0x409700 (ret 14h) and the byte-count text 0x4094F0 (ret 1Ch) | confirmed |
| Frame (SDL_UpdateTexture/RenderPresent; the filter's H9) | 0x403830 | 0x4046F0 (as in `vvfp_sharp_picture.c`) | confirmed |
| Hit-test reader (1x, needs no hook) | 0x40A790 | 0x40B310 (ret 8) | confirmed |
| Blank-sprite creator (`SDL_CreateRGBSurface` outside both ranges: a TEMP) | none | 0x40B2A0 (thiscall (image, w, h, flag); ret 0Ch; via the sprite constructor 0x40A8B0) | confirmed |
| Gfx facade | 0x407ED0-0x408C5F | 0x407F80-0x408F5F and the thunks 0x409960-0x40A05F | confirmed |

### VV4 porting notes

- **The six engine hooks and the IAT are a table swap**: the `hd_site` rows above (entry bytes are whole
  instructions, none relative), the two return-address ranges, and `game == 4` in `hd_start`. The loader range
  must end at 0x40B2A0 exactly: the blank-sprite creator follows it, and its `SDL_CreateRGBSurface` (return
  0x40B2CA) must stay a TEMP. (H1's `hd_in_load` gate keeps it out anyway.)
- **The math in `hd_math.h` should hold, but re-check it against VV4's own code before trusting it** (likely, not
  confirmed): the scaled geometry, the pre-clip and the rectangle clip are the same operations in the same order;
  the box average was not compared line by line. VV4's float-to-int is `_ftol2_sse` (`cvttsd2si`, truncating like
  VV1's `_ftol`), and its constants are doubles where VV1's were floats (255.0 and 0.5 at 0x48A7A8/0x48A7B0). The
  facade now builds the color floats as `c / 255.0` (double, then stored as float) where VV1 multiplied by the float
  1/255, so the floats H4 and H5 receive may differ from VV1's in the last bit: check `hd_color_byte` and
  `hd_alpha_byte` against VV4's rectangle fill and line conversions.
- **New work 1, the Focus Window** (theMainScene slot 6, each frame the lens is shown):
  1. `SDL_UpperBlit` from the screen into the blank sprite: H6 sees it, but `hd_drawn_from` refuses a SCREEN
     source, so the sprite's render target keeps stale pixels. It needs a "copy from the screen target" command
     (the screen's K-scale target, the rectangle at K, into the sprite's target, in command order).
  2. The mask alpha copy 0x40B3C0 writes the sprite's 1x pixels on the CPU: a hook there (or on its thunk 0x40A970)
     must record "the target's alpha := the mask's alpha" (a draw of the mask's texture with only alpha written),
     so the HD lens gets the mask's HD edge.
  3. The sprite is then drawn by the plain facade draw (0x409960 at 0x442611): H6 records it from the OFFSCREEN
     target, as in VV1. The lens frame focus_window_lens.png (sprite 20) is an ordinary sprite draw.
- **New work 2, the CPU screen writers**: the raw frame copy (splash video) and the alpha-graded line (weather)
  write gfx+0x30's pixels directly, so HD never sees them. Hook 0x403AA0 (record the rectangle as an uploaded TEMP
  texture drawn 1:1 with a copy blend) and 0x404280 (record the line's points with their per-point alpha, as H5's
  Bresenham walk but graded; both endpoints inside the clip or nothing).
- **Companion collisions: none at the entries.** No companion writes inside the first 8 bytes of any VV4 entry
  above, and none patches the four SDL IAT slots. (The 4K filter hooks UpdateTexture, Clear, Copy and Present,
  which HD already shares.) Nearby:
  - Big Window checks the screen maker's `SDL_CreateWindow` call at 0x408592 (read only) and replaces that one
    import slot: not the `SDL_CreateRGBSurface` call at 0x40853B, so the return-address range still holds.
  - Fullscreen Mouse patches the `SDL_CreateRenderer`, `SDL_GetMouseState` and `SDL_WarpMouseInWindow` import slots
    and the event pump (0x404A90...): no draw path.
  - Long Words writes inside the justified paragraph 0x409C30 (at 0x409E4D) and the line fit (0x402686): text
    layout, before any draw. Text Fixes swaps one label's vtable and briefly changes a font's letter spacing
    (font+8, read by 0x409700): both are read by the draws, so HD records the result.
  - Scrolling Popups sets the clip (gfx+0x60..+0x6C) and draws through the game's own facade: HD reads the clip at
    each hook, so scrolled boxes come out clipped the same way.
  - Game Log's VV4 site is the log writer 0x40B6C0, which the loader calls for a missing picture: outside H1's bytes.
  - Golden Mushroom (0x44C640, 0x41460A), Cloth Sacks, Fruit Supply and the VV4 candidates write only game logic
    (0x41xxxx-0x46xxxx) and draw through the facade.
- **Patcher art drawn through the loader** (no HD art, so smoothed 1x next to HD neighbors, an art-pipeline
  question as in VV2): the Origins mask atlases (`vvfp_mask_atlas00.png`, `vvfp_bighead_mask_atlas00.png`, drawn
  through the head-draw thunk 0x409A70) and `golden_mushroom.png`.
- **Village Solidarity** covers all five games and draws offscreen with SDL directly, so its H10
  (`VvfpHdOffscreen`) calls apply in VV4 as in VV1.

### VV4 blockers

None for the table swap. The Focus Window and the two CPU screen writers need new renderer work (above) before VV4
HD shows them; until then the lens shows stale pixels and the splash video and weather streaks are missing in HD
(the 1x game is unaffected).
