// Virtual Villagers' own last pass for the AI 4K Filter (the owner, 2026-12-11: the released filter's speed is the
// benchmark; the Strength slider must cost next to nothing).  The picture kit's shaders (../common/sharp_picture.hlsl,
// the Fish & Plant Tycoon Fix Patcher's shared file) are included unchanged; only this one entry is VV's.
//
//   fit_columns_vv  the kit's fit_columns, except the Strength's Pixel-Sharp sample: one hardware-bilinear fetch of
//                   the original frame (s2, LINEAR, CLAMP; set by vvfp_sharp_picture.c) at the sharp-bilinear
//                   coordinate, instead of four point fetches and a bilinear blend in the shader.  At Strength 100
//                   (strength.x = 1) that work is skipped and the picture is the filter's alone, as in v1.35.103.

#include "../common/sharp_picture.hlsl"

sampler2D frame_linear : register(s2);   // LINEAR, CLAMP: the original frame (fit_columns_vv's Strength only)

// pixel_sharp_at's coordinate (flat inside a block, a ramp on its seam), sampled once with the hardware's bilinear
float3 pixel_sharp_linear(float2 inv, float2 local) {
    float2 scale = fitRect.zw / fitMap.xy;
    float2 whole = max(floor(scale), 1.0);
    float2 u = local / scale;
    float2 cell = floor(u);
    float2 d = frac(u) - 0.5;
    float2 range = 0.5 - 0.5 / whole;
    float2 m = cell + (d - clamp(d, -range, range)) * whole + 0.5;
    return tex2Dlod(frame_linear, float4(m * inv, 0, 0)).rgb;
}

float4 fit_columns_vv(float2 vpos : VPOS) : COLOR {
    float2 p = floor(vpos + 0.25);
    float local = p.y + 0.5 - fitRect.y;
    if (local < 0.0 || local >= fitRect.w || p.x + 0.5 < fitRect.x || p.x + 0.5 >= fitRect.x + fitRect.z) {
        return float4(0.0, 0.0, 0.0, 1.0);
    }
    float c = fitMap.z * (local * fitMap.y / fitRect.w) + fitMap.w - 0.5;
    float lo = floor(c - fitKernel.y) + 1.0;
    float3 sum = 0.0;
    float wsum = 0.0;
    [unroll] for (int k = 0; k < 8; ++k) {
        if (k < fitKernel.z) {
            float w = catmull_rom((lo + k - c) * fitKernel.x);
            sum += w * texel(float2(p.x, lo + k));
            wsum += w;
        }
    }
    float3 ai = saturate(sum / wsum);
    [branch] if (strength.x < 1.0) {
        ai = lerp(pixel_sharp_linear(strength.yz, p + 0.5 - fitRect.xy), ai, strength.x);
    }
    return float4(ai, 1.0);
}
