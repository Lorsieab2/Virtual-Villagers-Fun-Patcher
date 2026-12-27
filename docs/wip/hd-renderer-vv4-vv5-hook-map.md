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
  created at run time (0x40B2A0 in VV4, 0x40B7A0 in VV5), a part of the screen is copied INTO it with `SDL_UpperBlit` (the screen
  is the source), its alpha channel is overwritten on the CPU from a mask picture (focusWindowMask.png), and the
  sprite is then drawn back like any other. This is the Focus Window (the magnifier lens). VV1's renderer refuses a
  draw whose source is the screen (`hd_drawn_from`), and never sees the CPU alpha copy, so this path needs new work
  (see the porting notes). Both games also keep VV3's two CPU screen writers (the raw frame copy and the
  alpha-graded line); VV5 adds a third, a solid filled triangle.
- **VV5's engine is VV4's, moved.** Every routine below was diffed VV4 against VV5 the same way: each pair is the
  same instruction for instruction (ratio 1.000, the same displacement sets), only the addresses differ. So VV5's
  table is VV4's with new addresses, plus the triangle and a second facade into the tinted blitter.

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
| Ex blitter's scaled path inside H2 (scale < 1, the box average) | 0x404128-0x4045B3 | 0x405018-0x405488 (the scale test `fld1; fcomp scale` at 0x404FFC) | confirmed (run against VV1's: see the last section) |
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
- **The math in `hd_math.h` holds (confirmed)**: the Ex blitter (every path, the box average included), the
  rectangle fill and the line were run in Unicorn against VV1's own on the same inputs, and wrote the same bytes
  every time; the facade's `c / 255.0` (where VV1 multiplied by the float 1/255) changes the floats in the last bit
  for 126 of the 256 byte values but never a byte drawn. See "Math checks" in the last section. VV4's float-to-int
  is `_ftol2_sse` (`cvttsd2si`, truncating like VV1's `_ftol`), and its constants are doubles where VV1's were floats
  (255.0 and 0.5 at 0x48A7A8/0x48A7B0).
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

---

## VV5 -- New Believers

`Virtual Villagers - New Believers.exe`, 991,232 bytes, **1024 x 768** (the only game of the five at that size).
Every VV1 hook has a counterpart with the same signature and the same struct offsets; every main-PC candidate below
was **confirmed** at the address given. VV5's engine routines are VV4's, moved (each pair of routines is the same
instruction for instruction: ratio 1.000, identical displacement sets), so the evidence for VV4 above applies row by
row; the VV5-specific call sites are given below. The SDL-using routines VV1 does not have: the same six as VV4
(raw frame copy, alpha-graded line, screen grab, mask alpha copy, blank-sprite creator, second text draw) plus the
filled triangle, and the window-mode switch (0x4096A0, no drawing).

| Hook | VV1 | **VV5** | Entry bytes (whole instructions) | Signature (thiscall unless noted) | Confidence |
|---|---|---|---|---|---|
| H1 picture loader | 0x40A530 | **0x40B550** (file 0xB550, ends 0x40B79B) | `81 EC 40 01 00 00` (6, = VV4's) | (image, name); ret 4 | confirmed |
| H2 Ex blitter | 0x403D70 | **0x404C40** (file 0x4C40, ends 0x4068A2) | `83 EC 5C D9 EE` (5, = VV4's) | (src, x, y, sx1, sy1, sx2, sy2, float alpha, float scale, centered); ret 28h | confirmed |
| H3 tinted blitter | 0x408C60 | **0x408F40** (file 0x8F40, ends 0x40934E) | `83 EC 34 53 8B D9` (6, = VV1's) | (sprite, x, y, sx1, sy1, sx2, sy2, tint RGBA, alpha, scale); ret 28h | confirmed |
| H4 rectangle fill | 0x403240 | **0x403B50** (file 0x3B50, ends 0x403DE0) | `83 EC 14 55 56` (5, = VV4's) | (int rect[4], r, g, b, a); ret 14h | confirmed |
| H5 line | 0x403460 | **0x403DE0** (file 0x3DE0, ends 0x404208) | `83 EC 18 8B 44 24 24` (7, = VV1's) | (x1, y1, x2, y2, r, g, b, a); ret 20h | confirmed |
| H8 colored font copy | 0x402510 | **0x402950** (file 0x2950, ends 0x402ADA) | `83 EC 0C 56 8B F1` (6, = VV4's) | (font, color RGBA); ret 4 | confirmed |
| H6/H7, Create, Convert | IAT | IAT: UpperBlit 0x495244, FreeSurface 0x495294, CreateRGBSurface 0x495298, ConvertSurface 0x4952EC | (by name via `sp_import`) | cdecl | confirmed |
| new: raw frame copy (CPU screen writer) | none | **0x403A30** (file 0x3A30, ends 0x403B47; facade `jmp` at 0x408102) | `83 7C 24 14 00` (5) | (x, y, w, h, must-be-0, const uint32 *pixels, src pitch in bytes or 0); ret 1Ch | confirmed |
| new: alpha-graded line (CPU screen writer) | none | **0x404210** (file 0x4210, ends 0x4045CA; facade 0x4082C0) | `83 EC 1C 8B 44 24 20` (7) | (x1, y1, x2, y2, color 0x00BBGGRR, float alpha1, float alpha2); ret 1Ch | confirmed |
| new: filled triangle (CPU screen writer, VV5 only) | none | **0x409350** (file 0x9350, ends 0x409593; facade 0x409E70) | `83 EC 2C 8B 44 24 34` (7) | (x1, y1, x2, y2, x3, y3, color 0x00BBGGRR); ret 1Ch | confirmed |
| new: screen grab (Focus Window) | none | **0x4045D0** (file 0x45D0, ends 0x404676; facade `jmp` at 0x4083F2) | `83 EC 24 53 8B 5C 24 30` (8) | (sprite, int rect[4], x, y); ret 10h | confirmed |
| new: mask alpha copy (Focus Window) | none | **0x40B8B0** (file 0xB8B0, ends 0x40BA8B; ecx = image; sprite thunk 0x40AE80) | `83 EC 08 80 79 04 00` (7) | (mask sprite, x, y, int rect[4] or NULL); ret 10h | confirmed |

The candidates as given by the main PC (loader 0x40B550, Ex 0x404C40, tint 0x408F40, rect 0x403B50, line 0x403DE0,
font 0x402950, screen maker 0x408480, raw frame copy 0x403A30, gradient line 0x404210, CPU screen writer 0x409350)
all hold; 0x409350 is a filled triangle. As in VV4, the main PC missed the screen grab, the mask alpha copy and the
blank-sprite creator.

Evidence, row by row (VV1 ratio = normalized diff against VV1; against VV4 every row is 1.000 with identical sets):

- H1: VV1 ratio 0.711. The packed path's `IMG_LoadTyped_RW` at 0x40B6D9, `IMG_Load` 0x40B709, the stand-in
  `SDL_CreateRGBSurface` 0x40B732, `SDL_ConvertSurface` 0x40B760. Callers: the font constructor 0x402836, ldwImage
  0x40AD9B, ldwImageGrid 0x40B1BB. (The VV5 picture-studio note that calls 0x47B8E0 a "surface loader" with callers
  0x4350B0 and 0x447CC0 does not hold: 0x47B8E0 is a three-line coordinate method (`ret 8`) called at 0x435268 and
  0x447DD5. `IMG_Load` is called only at 0x40B709, inside H1.)
- H2: VV1 ratio 0.482. The alpha 1 scale 1 `SDL_UpperBlit` fast path at 0x404D0B. 12 callers: facade methods and
  the two text draws (0x4098F8, 0x409AE4).
- H3: VV1 ratio 0.581 (VV1's routine is 0x408C60-0x40905C; its frame loop follows at 0x409060). Pre-clip 0x407E70,
  scaled body 0x4068B0 from 0x40923F. **Two facade methods reach it in VV5** (VV4 has one, calling it at 0x409BC2):
  - 0x409D80 (sprite, x, y, tint, float alpha, float scale), ret 18h: the whole picture. Callers 0x4227B8 and
    0x44F447.
  - 0x409DF0 (sprite, x, y, cell, tint, float alpha, float scale), ret 1Ch, new: cuts the cell's rectangle with
    0x40B320 (columns and rows from the sprite) and passes it to H3. Callers 0x401281, 0x43F014 (CCollectionScene
    slot 6), 0x44F4CC and 0x44F55A. **The Heathen masks are drawn here**: the village draw fetches the mask
    (vv5_heathenheads.png, sprite 0x101) at 0x472945 and draws it with 0x44F4E0 at 0x47298F, which calls 0x409DF0
    at 0x44F55A. So the masks are ordinary H3 draws (a cell of a sprite sheet) and need nothing new.
- H4: VV1 ratio 0.494. `SDL_FillRect` at 0x403C85; 4 callers (facade fills 0x408195 and 0x4081C9, H5's straight
  lines 0x403ED4, H3's untinted case 0x40933F).
- H5: VV1 ratio 0.496. Two callers: the facade line 0x4081E0 (at 0x408274; it converts a packed ARGB color with
  `c / 255.0`) and the facade line 0x408280 (at 0x4082B8; eight calls from CLightningSpell's draw 0x421FD0).
- H8: VV1 ratio 0.766. `SDL_CreateRGBSurface` at 0x4029E3. Callers: the two text draws (0x40978E, 0x40999A).
- IAT: thunks 0x47B9DE (UpperBlit), 0x47B9C0 (FreeSurface), 0x47B9BA (CreateRGBSurface), 0x47BA8C (ConvertSurface).
- Raw frame copy: facade 0x408100, called once, at 0x426728 in 0x4266F0, from theSplashScene's slot 6 (0x449C20) at
  0x449C3B: the splash video, as in VV4.
- Alpha-graded line: facade 0x4082C0, two callers. 0x4767AA in 0x476730, reached from theMainScene's slot 6 at
  0x4459C3 through 0x476EB0 (as VV4's weather streaks); and 0x41DD1B in 0x41DBF0, reached from 0x44F295 (part of a
  per-frame scene draw 0x44F130; what it draws was not identified).
- Filled triangle: sorts the three points by y, walks the two edges with float slopes (`_ftol2_sse` 0x47C9B0),
  `SDL_MapRGB` on gfx+0x30, locks it, and fills each row with `rep stosd`: opaque, **no clip test** (the caller keeps
  it on screen). One caller of its facade 0x409E70: 0x41EAD4 in 0x41E980, which rotates three points with sin/cos
  and then draws sprite 0xD (goldBall.png). 0x41E980 is called from theVillagerScene's slot 6 (0x44B3DC) and from
  0x442CE0 (theMainScene slot 6, at 0x4459F7): a pointer drawn beside the gold ball (likely).
- Screen grab: one caller, theMainScene slot 6 (0x4458C0) at 0x445996, through the facade 0x4083F0; `rect` = the
  global 0x4CD75C (the Focus Window's rectangle).
- Mask alpha copy: one caller, 0x4459A8 right after the grab, (mask sprite, 0, 0, NULL). The scene object holds the
  blank sprite at +0x20 (made at 0x44482C through the sprite constructor 0x40ADC0, which calls the blank-sprite
  creator at 0x40AE15) and the mask at +0x24 (sprite 0x33, focusWindowMask.png, fetched at 0x444840). The lens frame
  (sprite 0x34, focus_window_lens.png) is an ordinary sprite draw at 0x445A2E.
- Every `SDL_UpperBlit`, `SDL_LockSurface` (24 sites), `SDL_CreateRGBSurface`, `SDL_ConvertSurface`, `SDL_FillRect`,
  `IMG_Load`/`IMG_LoadTyped_RW`, `SDL_UpdateTexture`, `SDL_CreateTexture` and `SDL_RenderPresent` call is inside a
  routine in these two tables.

Ranges and the routines `hd_math.h` mirrors:

| Item | VV1 | **VV5** | Confidence |
|---|---|---|---|
| Screen maker (`HD_SCREEN_MAKER_LO/HI`) | 0x408380-0x408590 | **0x408480-0x4086A0** (its `SDL_CreateRGBSurface` call 0x40851B; `SDL_CreateTexture` 0x4085C0) | confirmed |
| Loader range (`HD_LOADER_LO/HI`) | 0x40A530-0x40A790 | **0x40B550-0x40B7A0** (its stand-in `SDL_CreateRGBSurface` 0x40B732, `SDL_ConvertSurface` 0x40B760) | confirmed |
| Pre-clip (`hd_game_clip`) | 0x407E30 | **0x407E70** (ret 0Ch) | confirmed |
| Scaled pre-clip (the facade's, before H2) | 0x407ED0 | 0x407F10 (ret 14h) | confirmed |
| Ex blitter's scaled body, tinted (`hd_ex_scaled`) | 0x405AD0 | **0x4068B0** (ends 0x407E62; called only from H3 at 0x40923F) | confirmed |
| Ex blitter's scaled path inside H2 (scale < 1, the box average) | 0x404128-0x4045B3 | 0x404FA8-0x405418 (the scale test `fld1; fcomp scale` at 0x404F8C) | confirmed (run against VV1's: see the last section) |
| Plain blit (SDL_UpperBlit wrapper, caught by H6) | 0x403D00 | 0x404BD0 (ret 1Ch) | confirmed |
| Text draw (uses H8/H6/H2) | 0x409160 | 0x409930 (ret 14h) and the byte-count text 0x409720 (ret 1Ch) | confirmed |
| Frame (SDL_UpdateTexture/RenderPresent; the filter's H9) | 0x403830 | 0x404680 (as in `vvfp_sharp_picture.c`; called from the frame loop 0x4095A0 at 0x409688) | confirmed |
| Hit-test reader (1x, needs no hook) | 0x40A790 | 0x40B810 (ret 8) | confirmed |
| Blank-sprite creator (a TEMP) | none | 0x40B7A0 (thiscall (image, w, h, flag); ret 0Ch; from the sprite constructor 0x40ADC0) | confirmed |
| Gfx facade | 0x407ED0-0x408C5F | 0x407F10-0x408F3F and the thunks 0x409B10-0x40A32F | confirmed |

### VV5 porting notes

- **The six engine hooks and the IAT are a table swap**, as in VV4, plus `game == 5` and the 1024 x 768 logical size
  (the frame table in `vvfp_sharp_picture.c` already has it). The loader range must end at 0x40B7A0 exactly: the
  blank-sprite creator follows it.
- **The math**: the same as VV4's, and confirmed the same way (run against VV1's; see the last section). VV5's
  doubles are 255.0 at 0x4957C0 and 0.5 at 0x4957C8; the rectangle fill and the facade line use `c / 255.0` as in
  VV4.
- **New work 1, the Focus Window**: the same three steps as VV4 (screen-source copy into the blank sprite, the mask
  alpha copy 0x40B8B0 or its thunk 0x40AE80, the sprite drawn back), from theMainScene slot 6 at 0x445996 /
  0x4459A8. One implementation serves both games.
- **New work 2, the CPU screen writers**: the raw frame copy 0x403A30 and the alpha-graded line 0x404210 (as VV4),
  and **the filled triangle 0x409350** (VV5 only): record the three points and the color and draw a solid triangle
  at K. It has no clip test of its own, so HD should not clip it either beyond the screen.
- **The Heathen masks need nothing new**: cells of vv5_heathenheads.png drawn through the new cell facade 0x409DF0
  into H3. The patcher's mask draws (Heathens Keep Their Masks, Grave Masks' `call 0x409CA0` at 0x43F910, the
  cosmetic masks) go through the game's own facade too.
- **Companion collisions: none at the entries.** No companion writes inside the first 8 bytes of any VV5 entry
  above, and none patches the four SDL IAT slots. Nearby:
  - Big Window lists the screen maker's `SDL_CreateWindow` call 0x408572 but installs nothing in VV5 (its window is
    already 1024 x 768).
  - Fullscreen Mouse: the event pump 0x404A20... and three import slots, as in VV4: no draw path.
  - Long Words writes in the justified paragraph 0x409F00 (at 0x40A11D) and the line fit (0x402636, before H8's
    entry 0x402950): text layout only. Text Fixes' lab-equipment site 0x443BB0 is game logic.
  - Game Log's VV5 site is the log writer 0x40BBB0: after the mask alpha copy's end (0x40BA8B), outside every range.
  - Golden Mushroom draws through the sprite draw 0x44F380 and builds its sheet with the cell-sprite constructor
    0x40B010: both outside the hooked routines; its picture reaches H1 like any other.
  - Skin Tones, Grave Masks, Heathens Keep Their Masks, Heathen Mausoleum and the VV5 Origins work patch or call
    game code outside every hooked routine, and draw (if at all) through the facade.
- **Patcher art drawn through the loader** (no HD art): golden_mushroom.png. (The Origins mask atlases are VV4
  only: VV5's Origins work uses the stock head, body and mask sheets.)
- **Village Solidarity**'s H10 (`VvfpHdOffscreen`) calls apply in VV5 as in VV1.

### VV5 blockers

None for the table swap. As in VV4, the Focus Window and the CPU screen writers (three in VV5: the splash video,
the weather streaks and the triangle pointer) need new renderer work before VV5 HD shows them; until then the lens
shows stale pixels and those three are missing in HD (the 1x game is unaffected).

## The Focus Window, the filled triangle and the math checks (VV4 and VV5)

The new work above is in `native/vvfp_sharp_picture/hd_focus.h` (the Focus Window, both games) and
`native/vvfp_sharp_picture/hd_tri.h` (VV5's filled triangle). Each carries its game rule, its HD drawing and its hook
rows in its top comment. Both are wired into `hd_render.h`: see "The VV4 and VV5 port" below.

### The new hooks

| Game | Hook | Address | Entry bytes (whole instructions) | Signature (thiscall) | What HD does |
|---|---|---|---|---|---|
| VV4 | blank-sprite creator | 0x40B2A0 (file 0xB2A0) | `8B 44 24 08 56` (5) | (image; w, h, flag); ret 0Ch, returns the image | after the game's call, the new surface's record becomes an OFFSCREEN render target at K (transparent black, as SDL's zero-filled surface) |
| VV4 | screen grab | 0x404640 (file 0x4640) | `83 EC 24 53 8B 5C 24 30` (8) | (gfx; sprite, int r[4], x, y); ret 10h | `HD_OP_FOCUS_GRAB`: the HD screen target's rectangle (every earlier command already drawn into it) copied at K into the sprite's target, with `SDL_UpperBlit`'s clip and the screen surface's SDL blend, in command order; the inner blit is not recorded again |
| VV4 | mask alpha copy | 0x40B3C0 (file 0xB3C0) | `83 EC 08 80 79 04 00` (7) | (image; mask sprite, x, y, int r[4] or NULL); ret 10h | `HD_OP_FOCUS_ALPHA`: the mask drawn into the sprite's target with only alpha written; the mask at K is its HD art when it has some, else focusWindowMask scaled to K once (bilinear) into a cached texture, never per frame |
| VV5 | blank-sprite creator | 0x40B7A0 (file 0xB7A0) | `8B 44 24 08 56` (5) | as VV4's | as VV4's |
| VV5 | screen grab | 0x4045D0 (file 0x45D0) | `83 EC 24 53 8B 5C 24 30` (8) | as VV4's | as VV4's |
| VV5 | mask alpha copy | 0x40B8B0 (file 0xB8B0; thunk 0x40AE80) | `83 EC 08 80 79 04 00` (7) | as VV4's | as VV4's |
| VV5 | filled triangle | 0x409350 (file 0x9350; facade 0x409E70) | `83 EC 2C 8B 44 24 34` (7) | (gfx; x1, y1, x2, y2, x3, y3, color 0x00BBGGRR); ret 1Ch | `HD_OP_TRI`: the game's exact 1x rows, drawn as K-tall bars of the color, opaque (COPY) |

The game rules the headers follow, checked against the game's own code (below):

- **Screen grab**: w = min(r[2] - r[0], sprite w - x), h likewise; nothing when w or h <= 0; then
  `SDL_UpperBlit(screen, {r[0], r[1], w, h}, sprite surface, {x, y, w, h})`.
- **Mask alpha copy**: only when both images' flags (image+4) are set and both surfaces exist. The region is the
  whole mask, or (r[0], r[1], r[2] - r[0], r[3] - r[1]); w and h are cut to the image's right and bottom edges only.
  Each pixel's alpha byte of the image := the mask's; the color bytes are untouched. (The byte it copies depends on
  where `SDL_MapRGBA` puts alpha; for the ABGR8888 sprite it is byte 3.)
- **Filled triangle**: the top vertex is the one with the strictly smallest y (two sharing the smallest y: nothing is
  drawn). The other two are "left" and "right" by x alone, not by side, so when the nearer vertex has the smaller x
  but lies right of the far edge, the rows above it are skipped (the "left" edge runs right of the "right" one). Edge
  steps are (float)(dx / dy) in doubles; rows run from the top to max(left y, right y) - 1 (the bottom row is never
  drawn), each filling trunc(xl)..trunc(xr) inclusive when not reversed; on the nearer vertex's row its edge turns
  toward the other vertex; the edges advance as float sums. Opaque `rep stosd`, no clip test.

### Math checks

The game's code was run in Unicorn 2.1.4 (x87 at 53 bits, the games' own precision; the emulator honors the
precision control) on random inputs, its SDL imports stubbed.

- **The H2 box average is confirmed**: VV4's and VV5's Ex blitters (VV4 0x404CB0, VV5 0x404C40), every path,
  including the box average (VV4 0x405018-0x405488, VV5 0x404FA8-0x405418), wrote the same bytes and made the same
  `SDL_UpperBlit` calls as VV1's 0x403D70 in 6000 cases. 3000 were random (down-scales, up-scales and alpha only), and
  3000 were down-scales where the box walk lands on exact integers (the edge case for a rounding change). Read side by
  side, the scaled path does VV1's operations in VV1's order: the x87 geometry with the 0.5 constant and truncating
  conversions (`_ftol2_sse` where VV1 calls `_ftol`), then integer box sums divided with `idiv`. So `hd_math.h`'s mirror of VV1 holds for VV4
  and VV5. The rows above say "confirmed".
- **The H4/H5 color math**: the facade's floats differ from VV1's. VV1 computes c * (float)(1/255); VV4 and VV5
  compute (float)(c / 255.0), and these differ in the last bit for 126 of the 256 byte values (3, 6, 7, 12-15,
  24-31, 48-63, 96-127, 192-254). But `hd_color_byte` (trunc(f * 255.0)) and `hd_alpha_byte`
  (trunc(f * 255.0 + 0.5)) give back c for every c from either float. So no drawn byte differs, and it does not
  matter. The renderer reads the float the game passes, so it follows the game in any case. Checked three ways:
  - exhaustively over the 256 values;
  - by VV4's and VV5's rectangle fill and line against VV1's (4000 random cases through each game's own facade
    floats, every byte in every channel, alpha 0, 1, 128, 254 and 255, clipped rectangles, straight and diagonal
    lines: 0 differences);
  - by the `hd_math.h` model against VV4's and VV5's rectangle fill (1536 cases: 0 differences).

### Tests

`tests/test_hd_focus_tri.py`, like `tests/test_hd_renderer.py`, builds a unit harness with MSVC (32-bit, /W4 /WX):
`native/vvfp_sharp_picture/hd_focus_tri_harness.c`. It includes only the two headers' game-rule parts (no Windows).
The harness checks the triangle rows (including the shared-top and left-by-x quirks), the grab and alpha
rectangles, and the mask scaling. The mask scaling is the identity at K = 1, flat stays flat, and ramps stay
monotone and in range. It also answers the Python tests' cases on stdin. When the stock executables are in
`research/stock-executables/`, the tests also:

- check that every new entry's bytes are the stock bytes;
- run VV5's triangle on 600 random triangles (small, large, shared y, shared x) against `hd_tri_spans`. A wider run
  of 12000 triangles (1.58 million rows) had 0 differences;
- run VV4's and VV5's grab and mask copy against `hd_focus_grab_rects` and `hd_focus_alpha_rects`, comparing the
  rectangles blitted and every image byte (3000 grabs and 1600 mask copies in the wider run: 0 differences);
- run VV4's and VV5's Ex blitter, rectangle fill and line against VV1's, as above.

The tests need `pefile` and `unicorn` (they skip the emulated parts when the executables are missing).

### Not settled

- **No GPU run yet**: the headers are compile-checked and their rules are tested, but the D3D side (the grab from
  the screen target, the alpha-only draw, the blank sprite's OFFSCREEN target) has not run in a game.
- **The grab reads the screen target as the replay has drawn it so far**, which matches the game's order of
  commands. If a later change splits the screen into more than one target, the grab must read the right one.
- **The triangle is drawn as the 1x rows at K** (blocky edges at large K, like H5's diagonal lines). A sharper
  version would run the same rule on the vertices times K. It would be close to the 1x shape, but not the same rows.
- **The mask cache** (4 textures, least recently used) is outside the registry's texture budget. It is small (one
  mask in the game), and it is released in `hd_stop`.

## The VV4 and VV5 port (laptop/hd-vv4-vv5)

`hd_render.h` now has `HD_VV4` and `HD_VV5` and their `HD_MAPS` rows, in the shape of VV1-VV3's. Each game's
table is one row per hook, in the enum's order; a row of va 0 is a routine the game does not have (`hd_start` skips
it, as The Secret City's work added). VV4 and VV5 rows:

| Row | Hook | VV4 | VV5 |
|---|---|---|---|
| `HD_LOAD` | H1 picture loader | 0x40B050 | 0x40B550 |
| `HD_EX` | H2 Ex blitter | 0x404CB0 | 0x404C40 |
| `HD_TINT` | H3 tinted blitter | 0x408F60 | 0x408F40 |
| `HD_RECT` | H4 rectangle fill | 0x403BC0 | 0x403B50 |
| `HD_LINE` | H5 line | 0x403E50 | 0x403DE0 |
| `HD_FONT` | H8 colored font copy | 0x4029C0 | 0x402950 |
| `HD_RAMP` | H11 graded line (`hd_ramp`, VV3's) | 0x404280 | 0x404210 |
| `HD_RAW` | H12 raw copy (`hd_raw`, VV3's) | 0x403AA0 | 0x403A30 |
| `HD_BLANK` | H13 blank-sprite creator (`hd_focus.h`) | 0x40B2A0 | 0x40B7A0 |
| `HD_GRAB` | H14 screen grab (`hd_focus.h`) | 0x404640 | 0x4045D0 |
| `HD_ALPHA` | H15 mask alpha copy (`hd_focus.h`) | 0x40B3C0 | 0x40B8B0 |
| `HD_TRI` | H16 filled triangle (`hd_tri.h`) | none (va 0) | 0x409350 |
| `HD_MAPS` | screen maker; loader | 0x4084A0-0x4086C0; 0x40B050-0x40B2A0 | 0x408480-0x4086A0; 0x40B550-0x40B7A0 |

The entry bytes are in the tables (and in the VV4 and VV5 sections above). H6, H7 and the two surface imports stay
IAT hooks by name. The pre-clip, the scaled bodies, the text draws and the frame need no rows: the hooks mirror them
with `hd_math.h` (checked against VV4's and VV5's own code, above), and the frame is the filter's own hook
(`vvfp_sharp_picture.c`).

What the port takes from The Secret City's work (`wip/hd-vv3`, merged, not copied):

- `HD_RAMP` and `HD_RAW` as rows of the table, with `hd_ramp` and `hd_raw` and their `_orig` trampolines. VV4's and
  VV5's graded line and raw copy have VV3's signatures (7 arguments, `ret 1Ch`; the color's low byte is red), so the
  same hooks serve them;
- `hd_ramp_points` (the walk and the 8.8 alpha ramp) and `hd_raw_copy_stride` (when the copy draws, and its row
  stride) in `hd_math.h`;
- `HD_OP_RAMP` (x, y and alpha triples in `hd_pts`, blended with `hd_premul` and `HD_BLEND_TRUNC`), and the raw
  copy's own RGB888 surface (`hd_create_next`), a new TEMP record per copy, then `hd_drawn_from` and an
  `HD_OP_DRAW`;
- `hd_start`'s skip of a va-0 row, which leaves VV1-VV3 without the Focus Window and triangle rows and VV4 without
  the triangle.

The Focus Window and the triangle are wired the same way: their rows are in the same table, their hooks are in
`hd_start`'s `HOOKS` and their trampolines are set there. `hd_draw_cmd` hands `HD_OP_FOCUS_GRAB`,
`HD_OP_FOCUS_ALPHA` (`hd_focus_draw`) and `HD_OP_TRI` (`hd_tri_draw`) on. `hd_stop` calls `hd_focus_stop` first.
The patcher's `SHARP_PICTURE_HD_GAMES` gains `vv4` and `vv5`. Their art is read from `assets/hd_art/vv4` and
`assets/hd_art/vv5` (2x and 4x), where the art branch puts it. The patcher and the release build already read every
game's art from `assets/hd_art/<game>/<k>x`, so they need no change for it. The VV4 and VV5 listings hold no patcher
pictures (`vvfp/...`), so `SHARP_PICTURE_HD_PATCHER_ART` needs no entries for them.

Checked by the stock games' own code in Unicorn (`tests/test_hd_renderer.py`, `tests/test_hd_focus_tri.py`):

- every row's entry bytes are the stock bytes, and each `HD_MAPS` range holds exactly one `SDL_CreateRGBSurface`
  call;
- the graded line of VV3, VV4 and VV5 against `hd_ramp_points`, every byte of the screen (9 lines x 2 colors each);
- the raw copy of VV4 and VV5 against `hd_raw_copy_stride`, every byte of the screen (300 copies each: in and out
  of the clip, skip set, pitches 0, w x 4, wider and not a multiple of 4);
- the triangle, the grab, the mask copy, the Ex blitter, the rectangle fill and the line, as above.
