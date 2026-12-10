// vv_hd.hlsl -- the HD Art prototype's two passes (vv_hd.h), shader model 2.0 so the oldest Direct3D 9 GPUs run them.
// Compiled by scripts/build_vvfp_sharp_picture.ps1 (fxc, ps_2_0) into headers the DLL includes.  The sprite replay
// itself needs no shader (fixed-function texture stage).
//
//   hd_check    HD canvas (4W x 4H) + game frame (W x H) -> check (W x H): per game pixel, the average of its 4x4
//               block of the canvas (four bilinear taps) against the game's own pixel; alpha = the block's HD share
//               when every channel is within the tolerance, else 0 ("never wrong": the filter shows there)
//   hd_compose  HD canvas + check -> the window, over the filter's picture: the canvas fitted (four taps a window
//               pixel), its alpha the check sampled bilinearly (a soft one-game-pixel edge, so no seam) times HD Mix

sampler2D canvas : register(s0);     // the HD canvas, LINEAR, CLAMP
sampler2D other : register(s1);      // hd_check: the game frame (POINT); hd_compose: the check (LINEAR)
float4 hdConst : register(c0);       // hd_check: 1/(4W), 1/(4H), tolerance, 0;
                                     // hd_compose: 1/(4 fit w), 1/(4 fit h), HD Mix, 0

float4 four_taps(float2 uv) {
    float2 d = hdConst.xy;
    return 0.25 * (tex2D(canvas, uv + float2(-d.x, -d.y)) + tex2D(canvas, uv + float2(d.x, -d.y)) +
                   tex2D(canvas, uv + float2(-d.x, d.y)) + tex2D(canvas, uv + float2(d.x, d.y)));
}

float4 hd_check(float2 uv : TEXCOORD0) : COLOR {
    float4 block = four_taps(uv);
    float3 e = abs(block.rgb - tex2D(other, uv).rgb);
    float worst = max(e.r, max(e.g, e.b));
    float ok = step(worst, hdConst.z);
    return (ok * block.a).xxxx;
}

float4 hd_compose(float2 uv : TEXCOORD0) : COLOR {
    float4 c = four_taps(uv);
    return float4(c.rgb, tex2D(other, uv).a * hdConst.z);
}
