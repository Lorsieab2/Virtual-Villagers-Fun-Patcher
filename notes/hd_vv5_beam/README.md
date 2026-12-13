VV5 light-beam difference (HD renderer, HDScale=1 GPU reference vs the CPU picture)

Source: VV5 live check, pass 1 (test DLL, HDDiffEvery=30, tolerance 2), village with 6 villagers, daytime.
Frames 5700-5880 (checks 190-196); measured on frame 5760 (check 192).

check 192: 74,767 pixels over 2, largest 10, 9+: 2 pixels. 238 commands: blit 225, ex 7, ex scaled 1, rect 2.
The report's "last draw" for the worst tiles is main_UI_Top_1024.png / main_UI_BG_1024.png from 00404C29
(DRAW, blend 4). That is only the UI frame drawn last on top; it is NOT the cause (see the opaque UI below).

The difference is always GPU brighter, never darker (46,940 of 46,940 over-2 pixels on frame 5700).
It is proportional to brightness: mean gpu/cpu ratio over the over-2 pixels = 1.021 / 1.021 / 1.024 (R/G/B).

Region means (gpu - cpu, average of R,G,B), frame 5760:
  left ray band, top-left box   x180-250 y60-180   +3.04 (max 5.0)  cpu (166,175,129) gpu (169,179,131)
  left ray band, lower          x230-290 y300-450  +2.48 (max 4.7)
  middle band, top              x400-470 y60-200   +1.45 (max 3.3)
  right band                    x800-880 y200-400  +1.16 (max 2.0)
  grass between bands           x320-380 y420-480  +1.49
  grass between bands, right    x700-760 y420-480  +1.30
  bottom UI panel (opaque)      x300-700 y660-740  +0.03
  top bar (opaque)              x600-700 y5-30     +0.00

Sample pixels (cpu -> gpu):
  200,70   (172,192,174) -> (175,195,176)
  230,130  (193,200,144) -> (196,202,147)
  162,73   (142,168,174) -> (147,176,181)
  170,79   (151,172,175) -> (158,180,184)
  400,300  (87,106,51)   -> (89,108,53)
  From the report: 192,64 9DBAAB -> A0BEAF; 192,128 8E9A64 -> 929E66; 224,128 BEC38C -> C2C78F.

Shape: beam_diffmask.png (|gpu-cpu| x25). Slanted ray bands (left x~170-320, middle-top x~390-500,
right x~770-930) sit on a smaller uniform bias over the whole play field; the opaque UI is clean.
The top-left of the left band has a straight-edged box (x~170-260, y~40-190) that is brighter still,
where two ray sprites overlap.

Reading: the whole field gets about +1.5, and each overlapping ray layer adds about +1 to +1.5 more.
That fits a per-layer rounding bias (GPU rounds or uses an exact alpha; the CPU truncates, i.e. x*a>>8)
adding up across alpha layers, not a wrong blend mode. The 7 Ex draws plus 1 Ex scaled in these frames are
the likely layers (sunbeam / RisingLightRays / InvertedLightBeam family). The debug report does not list the
per-pixel draw count or the Ex sprite names; an HD_DEBUG dump of the Ex draws (site, sprite, alpha, blend)
for one frame would settle which sprite and which op.

Crops: beam_topleft_*.png and beam_rightband_*.png = CPU | GPU | diff x25, enlarged 2x.
