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

---

## VV3 -- The Secret City

`Virtual Villagers - The Secret City.exe`, 831,488 bytes. All nine of VV1's routines are present and identical. The
normalized diff ratio is 1.000, except where it is 0.99: the loader and the tinted blitter, whose only differences
are the relative targets of their calls to small helper routines. **VV3 also adds two CPU drawing routines that write
the screen surface's pixels directly.** No VV1 hook sees them, so in HD their pixels would be lost. Both need new
hooks (H11 and H12 below).

| Hook | VV1 | **VV3** | Entry bytes (= VV1's) | Signature | Confidence |
|---|---|---|---|---|---|
| H1 picture loader | 0x40A530 | **0x40B3D0** (ends 0x40B5FA) | `81 EC 38 01 00 00` (6) | as VV1 | confirmed |
| H2 Ex blitter | 0x403D70 | **0x404620** (ends 0x406372) | `83 EC 60 D9 84 24 80 00 00 00` (10) | as VV1 | confirmed |
| H3 tinted blitter | 0x408C60 | **0x4095D0** (ends 0x4099CC) | `83 EC 34 53 8B D9` (6) | as VV1 | confirmed |
| H4 rectangle fill | 0x403240 | **0x403730** (ends 0x40394F) | `83 EC 14 53 56` (5) | as VV1 | confirmed |
| H5 line | 0x403460 | **0x403950** (ends 0x403D18) | `83 EC 18 8B 44 24 24` (7) | as VV1 | confirmed |
| H8 colored font copy | 0x402510 | **0x4027E0** (ends 0x402960) | `83 EC 0C 53 56` (5) | as VV1 | confirmed |
| H6/H7, Create, Convert | IAT | IAT: UpperBlit 0x47C230, FreeSurface 0x47C240, CreateRGBSurface 0x47C228, ConvertSurface 0x47C2C0 | by name | cdecl | confirmed |
| **H11 gradient line (new)** | none | **0x403D20** (ends 0x4040D7) | `83 EC 18 8B 44 24 1C` (7: sub esp,18h; mov eax,[esp+1Ch]) | thiscall gfx (x1, y1, x2, y2, color, float alpha_from, float alpha_to); ret 1Ch | confirmed (code); likely (role: rain) |
| **H12 raw pixel copy (new)** | none | **0x403610** (IDA has no function here; reached only by `jmp`) | `51 8B 44 24 18` (5: push ecx; mov eax,[esp+18h]) | thiscall gfx (x, y, w, h, skip, const uint32 *pixels, src_pitch_bytes); ret 1Ch | confirmed (code); likely (role: Flash intro) |

Ranges and the other routines:

| Item | VV1 | **VV3** | Confidence |
|---|---|---|---|
| Screen maker (`HD_SCREEN_MAKER_LO/HI`) | 0x408380-0x408590 | **0x408C40-0x408E50** (its `SDL_CreateRGBSurface` call 0x408CCD) | confirmed |
| Loader range (`HD_LOADER_LO/HI`) | 0x40A530-0x40A790 | **0x40B3D0-0x40B600** (stand-in `SDL_CreateRGBSurface` 0x40B59F, `SDL_ConvertSurface` 0x40B5CD) | confirmed |
| Pre-clip | 0x407E30 | **0x4086E0** | confirmed |
| Ex blitter's scaled body, tinted | 0x405AD0 | **0x406380** | confirmed |
| Ex blitter's scaled path inside H2 | 0x404128-0x4045B3 | 0x4049D8-0x404E63 (+0x8B0) | confirmed |
| Plain blit (caught by H6) | 0x403D00 | 0x4045B0 | confirmed |
| Text draw (uses H8/H6/H2) | 0x409160 | 0x409CD0 (identical), plus a new variant **0x409AD0** (called by 0x40A0C0) that makes the same draw calls, so no hook is needed | confirmed |
| Frame (the filter's H9) | 0x403830 | 0x4040E0 | confirmed |
| Hit-test reader (1x) | 0x40A790 | 0x40B630 | confirmed |
| Gfx facade | 0x407ED0-0x408C5F | 0x408780-0x4095CF; new methods 0x408980 (`mov ecx,[ecx]; jmp 0x403610`) and 0x408AB0 (`mov ecx,[ecx]; jmp 0x403D20`); the facade singleton is fetched by 0x408940 (`mov eax,[0x4B34A8]`) | confirmed |

### H11: the gradient line, 0x403D20 (VV3 only among VV1-VV3)

- **Who draws it:** only 0x41F656, through facade 0x408AB0, inside a particle loop at 0x41F5F0. The loop's count comes
  from the global float [0x4B86EC] times a constant. Each streak goes from (p[-1], p[0]) to (p[1], p[2]) in gray
  RGB 7F 7F 7F, with `alpha_from` = p[+0x10] x k and `alpha_to` = 0.0. Streaks that leave x 0xB9..0x31B or
  y -15..0x1E0 are respawned at random. That is the weather's **rain**: falling streaks that fade along their length.
- **Arguments** (as pushed by 0x41F630-0x41F656): x1, y1, x2, y2, then the color dword with bytes R, G, B (the
  fourth byte is unused), alpha_from and alpha_to as 32-bit floats. ECX is the gfx object, the same as H4/H5.
- **What it does:**
  - It draws only when both ends lie inside the clip rectangle (gfx+0x60..+0x6C, inclusive, the same test as VV1's
    diagonal line).
  - It locks gfx+0x30 (the current target) and walks the line Bresenham-style along the major axis.
  - Each pixel gets the truncating blend `d = (c*A >> 8) + (d*(255-A) >> 8)` per channel (as `hd_ref_rect`). A starts
    at `ftol(alpha_from*255 + 0.5)` and steps linearly in 8.8 fixed point to `ftol(alpha_to*255 + 0.5)`.
  - It uses `SDL_MapRGB`/`SDL_MapRGBA(255,255,255,0)` to find the byte order (0x403D85-0x403DF5). The per-pixel step
    is at 0x403E45-0x404007, for `hd_math.h` to transcribe exactly.
- **HD:** record it as HD_OP_POINTS with a per-point alpha. A per-command color plus an alpha ramp needs either a
  per-point mod (as `hd_pts` with a third value) or a small vertex stream. The straight-line case is drawn by this
  routine itself (it does not hand off to H4 as H5 does), so record every line it accepts.

### H12: the raw pixel copy, 0x403610 (the Flash intro)

- **Who draws it:** only 0x4379B6 (sub_437980, through facade 0x408980), which is called by the intro screen's draw
  method 0x46C690 (vtable 0x49EAA0) on the singleton at 0x595820. Before the copy, sub_437980 calls its player
  object's vtable+0xC. That is 0x437D50 (class vtable 0x49D564), which steps the **Flash control** a frame and draws
  it into a DIB section: sub_440330 creates an `AtlAxWin` host for `flash.ocx`, then `CreateDIBSection`. It returns
  the DIB's bits. The movie is `Assets\ldw_flash.swf`, the LDW intro.
- **What it does:**
  - It returns at once if `skip` != 0.
  - It draws only if the whole rectangle x..x+w-1, y..y+h-1 lies inside the clip.
  - It locks gfx+0x30 and copies w x h 32-bit pixels row by row, **opaque and with no format conversion**, from
    `pixels`. The row stride is `src_pitch_bytes/4`, or w when it is 0. The target's pitch must be a multiple of 4.
  - It unlocks.
- **This contradicts `docs/wip/hd-art-pipeline.md`** (feat/hd-art-pipeline-vv1). Its "Not covered" note says the
  Flash intro is "outside SDL, so the renderer never draws it". In fact its frames are composited INTO the SDL screen
  by this routine. With HD on and no H12, the intro would show black (or the last recorded frame). It needs no HD
  art, but it does need a draw.
- **HD options:**
  - (a) Hook it as a TEMP upload: copy the w x h pixels into a dynamic texture each call, then HD_OP_DRAW with
    HD_BLEND_COPY at (x, y). This costs one upload per intro frame, only while the intro plays.
  - (b) Let HD stand aside for frames that contain an H12 call: the filter draws the game's own frame, which already
    holds the copy.
  
  (a) keeps one path. (b) is simplest, but it switches presenters mid-session.
- The same Flash host exists in VV4 and VV5 (`AtlAxWin80`, `flash.ocx`), which matters for the laptop's section.

### VV3 porting notes

- H1-H8: a table swap as in VV2, with the rows above, the two ranges and `game == 3`.
- Add **H11** (gradient line) and **H12** (raw pixel copy) as VV3-only sites, with their own trampolines; the
  install stays all or none. Their entries hold whole instructions of 7 and 5 bytes with no relative operands, so they
  can be copied into the trampoline as they are. Hooking the 7-byte facade `jmp`s (0x408AB0, 0x408980) instead would
  need the rel32 fixed up. Hook the routines.
- Both write to gfx+0x30 (the current target), so `hd_target` handles offscreen targets as usual.
- No other CPU writer: every other `SDL_LockSurface` in VV3 is in a routine VV1 also has (H2, H3, H4, H5, H8, the
  hit-test reader). A raw `E8`/`E9` scan found 0x403610 as the only call site outside IDA's functions.
- **Companion collisions: none at the entries** (H1-H8, H11, H12) or the SDL IAT slots. Nearby:
  - Big Window rewrites the window size inside the screen maker (0x408D2A, 800x600). That does not touch the
    `SDL_CreateRGBSurface` return range.
  - Skin Tones hooks the call sites of draw thunk 0x409F80 (`mov ecx,[ecx]; jmp 0x4090F0`, a facade method that ends
    in H2).
  - `shared/vvfp_multi_answer.h` and `shared/scroll_popup.h` only *call* the pre-clip and text routines. They name
    VV3-range addresses in comments but do not patch them.
- Skin Tones' toned sheets and Village Solidarity's H10: as in VV2.

### VV3 blockers

- None for H1-H8.
- H11 and H12 need the helper to choose a recording form (a per-point alpha ramp for H11; a per-frame upload or the
  filter-fallback for H12). Their roles (rain, the Flash intro) are read from the code; a live look would confirm
  them, but no rule here asks for one. The draw arithmetic is confirmed statically.
