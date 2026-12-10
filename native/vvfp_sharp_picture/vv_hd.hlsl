// vv_hd.hlsl -- HD Art's two passes of its own (vv_hd.h), shader model 2.0.  Compiled by
// scripts/build_vvfp_sharp_picture.ps1 (fxc, ps_2_0) into headers the DLL includes.  Everything else is the picture
// kit's (native/common/upscaled_art.hlsl, sharp_picture.hlsl).
//
//   hd_mask     the art map (W x H, L8: 1 where the game's pixel was last drawn from 4x art) and the kit's decisions
//               (W x H: alpha below 0.375 where the 4x block was kept) -> 1 where the 4x picture shows the game's art
//   hd_compose  the kit's 4x picture + the mask -> the window, over the filter's picture: the 4x picture fitted (four
//               bilinear taps a window pixel), its alpha the mask sampled bilinearly (a soft edge one game pixel
//               wide, so no seam) times HD Mix

sampler2D first : register(s0);      // hd_mask: the art map (POINT); hd_compose: the 4x picture (LINEAR)
sampler2D second : register(s1);     // hd_mask: the decisions (POINT); hd_compose: the mask (LINEAR)
float4 hdConst : register(c0);       // hd_compose: 1/(4 fit w), 1/(4 fit h), HD Mix, 0

float4 hd_mask(float2 uv : TEXCOORD0) : COLOR {
    float art = step(0.5, tex2D(first, uv).r);
    float kept = step(tex2D(second, uv).a, 0.375);
    return (art * kept).xxxx;
}

float4 hd_compose(float2 uv : TEXCOORD0) : COLOR {
    float2 d = hdConst.xy;
    float4 c = 0.25 * (tex2D(first, uv + float2(-d.x, -d.y)) + tex2D(first, uv + float2(d.x, -d.y)) +
                       tex2D(first, uv + float2(-d.x, d.y)) + tex2D(first, uv + float2(d.x, d.y)));
    return float4(c.rgb, tex2D(second, uv).a * hdConst.z);
}
