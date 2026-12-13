# HD renderer hook map: The Lost Children (VV2) and The Secret City (VV3)

Research only (no code). This is where the HD shadow renderer's hooks go in VV2 and VV3, worked out from A New
Home's renderer (`native/vvfp_sharp_picture/hd_render.h` on `feat/hd-shadow-renderer-vv1`, 94ebfaa56). VV4 and
VV5 are mapped in their own section on the laptop's branch (coordinator, 2026-12-12), so they are left out here.

## How it was found

- Exes: copies of the clean games in `Downloads\Vanilla Games\`, analyzed under `C:\Claude Worktrees\VV\hd-research\`
  (static analysis only: nothing was run, and no exe or install was changed).
- Each VV1 hooked routine was matched by its shape (imports called, `ret` size, instruction mix, prologue), then
  checked with a **normalized instruction diff**: every instruction compared, with absolute addresses masked and
  struct offsets, immediates and stack offsets kept. IDA Pro 9.4 (batch mode) gave the function bounds and
  cross-references. Raw `E8`/`E9` scans caught code IDA leaves outside any function.
- **Confidence:** *confirmed* means the normalized diff is identical to VV1, or differs only in call targets, and
  the role was checked from its callers. *likely* means the role was inferred from the code but not seen running.
  *unsure* means it still needs a live check.

## Shared facts (VV1, VV2 and VV3)

- All of them use **SDL2 2.0.3** (the same `SDL2.dll`, MD5 9294A6A1...9068) and SDL2_image 2.0.0, with loose
  `Images\` folders. The SDL import set is the same in all three games (only the IAT addresses differ), so H6, H7,
  `SDL_CreateRGBSurface` and `SDL_ConvertSurface` stay IAT hooks via `sp_import`, with no per-game addresses. The
  games call SDL through `jmp [slot]` thunks, so patching the IAT slot catches every call.
- `SDL_Surface` and `SDL_PixelFormat` offsets (`HD_S_*`) are the same.
- **The gfx object's offsets are the same:** target +0x30, logical w/h +0x08/+0x0C, clip +0x60..+0x6C. The image
  object is the same too: `*image` is the surface and `image[4]` is the hit-test flag. So are the sprite (+4: image)
  and the font (+12: image). The normalized diffs keep every displacement, and none differ.
- The engine's facade: the game draws through small methods (VV1 0x407ED0-0x408C5F) that `mov ecx,[ecx]` and call or
  `jmp` the real routines. They need no hooks (they end in the hooked routines), but they are how the new VV3
  routines are reached.
- Text: the text draw (VV1 0x409160) calls the colored font copy (H8), the pre-clip, SDL_UpperBlit (H6) when the
  text's alpha is 0xFF, and otherwise the Ex blitter (H2). It needs no hook of its own in any of these games.
- The hit-test reader (VV1 0x40A790: `LockSurface` + `SDL_GetRGBA`) reads the 1x surface. HD leaves the 1x
  surfaces alone, so the hit test is unchanged. **Nothing checks an image's size against HD art:** the game only
  ever sees the 1x surfaces.

---

## VV2 -- The Lost Children

`Virtual Villagers - The Lost Children.exe`, 724,992 bytes. Every one of VV1's hooked routines is **instruction-for-
instruction identical** to VV1's (the normalized diff ratio is 1.000 for all nine routines): only their addresses
moved. VV2 has exactly VV1's 15 SDL-using functions, so it has no extra draw path.

| Hook | VV1 | **VV2** | Entry bytes (= VV1's, same length) | Signature (thiscall unless noted) | Confidence |
|---|---|---|---|---|---|
| H1 picture loader | 0x40A530 | **0x40A730** (ends 0x40A95A) | `81 EC 38 01 00 00` (6) | (image, name); ret 4 | confirmed |
| H2 Ex blitter | 0x403D70 | **0x404000** (ends 0x405D52) | `83 EC 60 D9 84 24 80 00 00 00` (10) | (src, x, y, sx1, sy1, sx2, sy2, float alpha, float scale, centered); ret 28h | confirmed |
| H3 tinted blitter | 0x408C60 | **0x408E60** (ends 0x40925C) | `83 EC 34 53 8B D9` (6) | (sprite, x, y, sx1, sy1, sx2, sy2, tint RGBA, alpha, scale); ret 28h | confirmed |
| H4 rectangle fill | 0x403240 | **0x4034D0** (ends 0x4036EF) | `83 EC 14 53 56` (5) | (int rect[4], r, g, b, a); ret 14h | confirmed |
| H5 line | 0x403460 | **0x4036F0** (ends 0x403AB8) | `83 EC 18 8B 44 24 24` (7) | (x1, y1, x2, y2, r, g, b, a); ret 20h | confirmed |
| H8 colored font copy | 0x402510 | **0x4027A0** (ends 0x402920) | `83 EC 0C 53 56` (5) | (font, color RGBA); ret 4 | confirmed |
| H6/H7, Create, Convert | IAT | IAT: UpperBlit 0x47419C, FreeSurface 0x474178, CreateRGBSurface 0x474188, ConvertSurface 0x474140 | (by name via `sp_import`) | cdecl | confirmed |

Ranges and the routines `hd_math.h` mirrors:

| Item | VV1 | **VV2** | Confidence |
|---|---|---|---|
| Screen maker (`HD_SCREEN_MAKER_LO/HI`) | 0x408380-0x408590 | **0x408610-0x408820** (its `SDL_CreateRGBSurface` call 0x40869D) | confirmed |
| Loader range (`HD_LOADER_LO/HI`) | 0x40A530-0x40A790 | **0x40A730-0x40A990** (its stand-in `SDL_CreateRGBSurface` 0x40A8FF, `SDL_ConvertSurface` 0x40A92D) | confirmed |
| Pre-clip (`hd_game_clip`) | 0x407E30 | **0x4080C0** | confirmed |
| Ex blitter's scaled body, tinted (`hd_ex_scaled`, the tint's scale < 1 path) | 0x405AD0 | **0x405D60** | confirmed |
| Ex blitter's scaled path inside H2 | 0x404128-0x4045B3 | 0x4043B8-0x404843 (+0x290) | confirmed |
| Plain blit (SDL_UpperBlit wrapper, caught by H6) | 0x403D00 | 0x403F90 | confirmed |
| Text draw (uses H8/H6/H2) | 0x409160 | 0x409360 | confirmed |
| Frame (SDL_UpdateTexture/RenderPresent; the filter's H9) | 0x403830 | 0x403AC0 | confirmed |
| Hit-test reader (1x, needs no hook) | 0x40A790 | 0x40A990 | confirmed |
| Gfx facade | 0x407ED0-0x408C5F | 0x408160-0x408E5F | confirmed |

**These match the VV2 rows already in the helper's working tree** (hd_render.h, uncommitted when this was written):
all six VAs, lengths and bytes agree.

### VV2 porting notes

- This is a table swap: the `hd_site` rows above, the two return-address ranges, and `game == 2` in `hd_start`. The
  math in `hd_math.h` holds as it is, because the bodies are identical (the same x87 code and the same constants).
- The colored font copy, the plain blit, the text and the hit test behave exactly as in VV1.
- **Companion collisions: none at the entries.** No companion writes inside the first 10 bytes of any VV2 entry
  above, and none patches the four SDL IAT slots. (The 4K filter hooks UpdateTexture, Clear, Copy and Present,
  which HD already shares.) Two companions are nearby:
  - Big Window rewrites the window size inside the screen maker (0x4086FA, 800x600). That is the `SDL_CreateWindow`
    arguments, not the `SDL_CreateRGBSurface` call, so the return-address range still holds.
  - Skin Tones hooks at the call sites of a 7-byte draw thunk, 0x4095D0 (`mov ecx,[ecx]; jmp 0x408A40`, a facade
    method that ends in H2). It runs before H2 and does not overlap it.
- **Skin Tones' toned sheets** (`vvfp_skin_<NN>_<sheet>.png`, made by the game's own sheet constructor, so they go
  through H1): these are STATIC records whose names have no HD art. At 2x/4x they draw as smoothed 1x art next to HD
  neighbors. This is an art-pipeline question (toned HD sheets), not a hook question.
- **Village Solidarity** covers all five games and draws offscreen with SDL directly, so its H10
  (`VvfpHdOffscreen`) calls apply in VV2 as in VV1.

### VV2 blockers

None.
