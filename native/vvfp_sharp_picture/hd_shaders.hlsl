// hd_shaders.hlsl -- the HD shadow renderer's shaders (Virtual Villagers' own; native/vvfp_sharp_picture/hd_render.h).
// Compiled by scripts/build_vvfp_sharp_picture.ps1 (fxc, shader model 3) into hd_<entry>.h, g_hd_<entry>.
//
// Every draw is a quad (two triangles) in the render target's own pixels.  The vertex carries:
//   POSITION   the corner, in target pixels (the quad's edges; a target pixel's centre is at +0.5)
//   TEXCOORD0  plain draws: the corner's texture coordinate; box draws: the corner in destination logical pixels
//   COLOR0     modulation: rgb times the texel (font colors, SDL color mod), a = the draw's alpha (Ex alpha, alpha mod)
//   COLOR1     tint: rgb the tint, a its weight (the tinted blitter's lerp)
//   TEXCOORD1  box draws: the source rectangle (x, y, w, h) in logical pixels; soft draws: the same in texels
//   TEXCOORD2  box draws: the destination size (w, h) in logical pixels, the texture's texels per logical pixel;
//              soft draws: the texture's size (w, h) in texels

float4 hd_xf : register(c0);   // vs: (2 / W, -2 / H, -1, 1): target pixels to clip space
float4 hd_tx : register(c0);   // ps (box): (1 / texture width, 1 / texture height, 0, 0)

sampler2D hd_s0 : register(s0);

struct hd_vin {
    float2 pos : POSITION;
    float2 uv : TEXCOORD0;
    float4 mod : COLOR0;
    float4 tint : COLOR1;
    float4 box : TEXCOORD1;
    float4 dk : TEXCOORD2;
};

struct hd_vout {
    float4 pos : POSITION;
    float2 uv : TEXCOORD0;
    float4 mod : TEXCOORD3;
    float4 tint : TEXCOORD4;
    float4 box : TEXCOORD1;
    float4 dk : TEXCOORD2;
};

hd_vout vs_draw(hd_vin i) {
    hd_vout o;
    o.pos = float4(i.pos.x * hd_xf.x + hd_xf.z, i.pos.y * hd_xf.y + hd_xf.w, 0.5, 1.0);
    o.uv = i.uv;
    o.mod = i.mod;
    o.tint = i.tint;
    o.box = i.box;
    o.dk = i.dk;
    return o;
}

// The soft draws (ps_soft_*): a 1x picture enlarged (it has no HD art, or its HD art is not loaded now).  The card's
// own linear filter reads one texel past the source rectangle -- the next cell of a sheet: thin lines between a
// dialog's tiles -- and mixes in the color of texels nobody sees (black, alpha 0): a gray outline around white icons.
// So the four texels are read one by one (point sampling), held inside the source rectangle, each color weighted by
// its alpha.  Where all four have alpha 0 the plain average stays (a COPY keeps a hidden texel's color).
float4 hd_soft_at(float2 p, float4 box, float4 dk) {   // texel p (whole numbers)
    p = clamp(p, box.xy, box.xy + box.zw - 1.0);
    return tex2Dlod(hd_s0, float4((p + 0.5) / dk.xy, 0, 0));
}

float4 hd_soft(float2 uv, float4 box, float4 dk) {
    float2 p = uv * dk.xy - 0.5;
    float2 q = floor(p + 1.0 / 1024.0);   // a pixel on a texel's centre never falls to the one before it
    float2 f = saturate(p - q);
    float4 a = hd_soft_at(q, box, dk), b = hd_soft_at(q + float2(1, 0), box, dk);
    float4 c = hd_soft_at(q + float2(0, 1), box, dk), d = hd_soft_at(q + float2(1, 1), box, dk);
    float4 w = float4((1 - f.x) * (1 - f.y), f.x * (1 - f.y), (1 - f.x) * f.y, f.x * f.y);
    float4 wa = w * float4(a.a, b.a, c.a, d.a);
    float alpha = dot(wa, 1.0);
    if (alpha > 0.0) w = wa / alpha;
    return float4(a.rgb * w.x + b.rgb * w.y + c.rgb * w.z + d.rgb * w.w, alpha);
}

// A plain draw: the texel, times the modulation, lerped to the tint; alpha times the draw's.
float4 hd_tex_out(float4 t, float4 mod, float4 tint) {
    float3 c = lerp(t.rgb * mod.rgb, tint.rgb, tint.a);
    return float4(c, t.a * mod.a);
}

float4 ps_tex(float2 uv : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4) : COLOR {
    return hd_tex_out(tex2D(hd_s0, uv), mod, tint);
}

float4 ps_soft_tex(float2 uv : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4, float4 box : TEXCOORD1,
                   float4 dk : TEXCOORD2) : COLOR {
    return hd_tex_out(hd_soft(uv, box, dk), mod, tint);
}

// SDL 2.0.3's per-pixel-alpha blit (SDL_BLENDMODE_BLEND, no alpha or color mod: BlitRGBtoRGBPixelAlpha): alpha 255
// copies, alpha 0 leaves the pixel, else d + ((s - d) * a >> 8).  Drawn ONE / INVSRCALPHA with alpha a / 256, the
// source term s * a / 256 less half a level, so the blender's rounding lands where the game's shift truncates.
float4 hd_sdl_out(float4 t) {
    float a = floor(t.a * 255.0 + 0.5);
    clip(a - 0.5);
    if (a > 254.5) return float4(t.rgb, 1.0);
    return float4(t.rgb * (a / 256.0) - 0.5 / 255.0, a / 256.0);
}

float4 ps_sdl(float2 uv : TEXCOORD0) : COLOR {
    return hd_sdl_out(tex2D(hd_s0, uv));
}

float4 ps_soft_sdl(float2 uv : TEXCOORD0, float4 box : TEXCOORD1, float4 dk : TEXCOORD2) : COLOR {
    return hd_sdl_out(hd_soft(uv, box, dk));
}

// The Ex blitter's blend in the game's integers: out = (A' * s + (255 - A') * d + 127) >> 8 (the weights add up to
// 255 and the sum is shifted by 8, so each layer comes out about 1/256 darker than an exact blend, and a pixel of
// alpha 0 still becomes (255 * d + 127) >> 8).  Drawn ONE / INVSRCALPHA (HD_BLEND_RGB): the alpha (A' + 1) / 256
// makes the blender's term d * (255 - A') / 256, less d / 2^17 so no pixel lands on a tie; the color
// (A' * s - 0.5) / 256 (never below 0) moves the blender's round-to-nearest to where the game's shift truncates.
float4 hd_ex_out(float3 s, float ap) {
    return float4(max(ap * s - 0.5, 0.0) / 65280.0, (ap + 1.0) / 256.0 + 1.0 / 131072.0);
}

// The Ex blitter at scale 1: A' = (af * a + 127) >> 8, af the draw's alpha byte (mod.a), every pixel of the
// rectangle drawn (alpha 0 too).
float4 hd_ex_texel(float4 t, float4 mod, float4 tint) {
    float3 s = floor(lerp(t.rgb * mod.rgb, tint.rgb, tint.a) * 255.0 + 0.5);
    float a = floor(t.a * 255.0 + 0.5);
    float af = floor(mod.a * 255.0 + 0.5);
    return hd_ex_out(s, floor((af * a + 127.0) / 256.0));
}

float4 ps_ex(float2 uv : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4) : COLOR {
    return hd_ex_texel(tex2D(hd_s0, uv), mod, tint);
}

float4 ps_soft_ex(float2 uv : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4, float4 box : TEXCOORD1,
                  float4 dk : TEXCOORD2) : COLOR {
    return hd_ex_texel(hd_soft(uv, box, dk), mod, tint);
}

// A fill: the color (a blended rectangle or line comes premultiplied the game's way: rgb = (A * c) >> 8, drawn with
// ONE / INVSRCALPHA, so only the destination's term is the GPU's rounding).
float4 ps_color(float4 mod : TEXCOORD3) : COLOR {
    return mod;
}

// The tinted blitter (0x408C60) per pixel, in the game's integers: c = (tA * t >> 8) + ((255 - tA) * s >> 8);
// a = sa, times ta / 255 (truncated) when ta != 255; out = (a * c >> 8), drawn with ONE / INVSRCALPHA (alpha a).
// tint: rgb the tint, a its weight tA; mod.a: ta.
float4 hd_tint_out(float4 t, float4 mod, float4 tint) {
    float3 s = floor(t.rgb * mod.rgb * 255.0 + 0.5);
    float sa = floor(t.a * 255.0 + 0.5);
    float3 tc = floor(tint.rgb * 255.0 + 0.5);
    float ta = floor(tint.a * 255.0 + 0.5);
    float da = floor(mod.a * 255.0 + 0.5);
    float3 c = floor(ta * tc / 256.0) + floor((255.0 - ta) * s / 256.0);
    float a = da < 254.5 ? floor(da * sa / 255.0 + 0.0001) : sa;
    return float4(floor(a * c / 256.0) / 255.0, a / 255.0);
}

float4 ps_tint(float2 uv : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4) : COLOR {
    return hd_tint_out(tex2D(hd_s0, uv), mod, tint);
}

float4 ps_soft_tint(float2 uv : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4, float4 box : TEXCOORD1,
                    float4 dk : TEXCOORD2) : COLOR {
    return hd_tint_out(hd_soft(uv, box, dk), mod, tint);
}

// The Ex blitter at scale != 1: each output pixel the plain average (truncated) of its box of source pixels, alpha
// included; its alpha A' = (af * a + 127) >> 8 with af the draw's alpha byte; a box whose average alpha is 0 is
// skipped.  The boxes are the game's own (its double walk lands either side of exact integers, so no closed form
// matches it): the span table (sampler s1, two floats a texel: first and last source pixel, logical) holds output
// pixel i's columns at row dk.w, its rows at row dk.w + 1.  K texels per logical pixel: the box is K times as many.
sampler2D hd_spans : register(s1);
float4 hd_sp : register(c1);   // ps (box): (1 / span table width, 1 / span table height, 0, 0)

float2 hd_span(float i, float row) {
    return tex2Dlod(hd_spans, float4((i + 0.5) * hd_sp.x, (row + 0.5) * hd_sp.y, 0, 0)).rg;
}

float4 ps_box(float2 d : TEXCOORD0, float4 mod : TEXCOORD3, float4 tint : TEXCOORD4, float4 box : TEXCOORD1,
              float4 dk : TEXCOORD2) : COLOR {
    float2 i = floor(d);
    float2 sx = hd_span(i.x, dk.w);
    float2 sy = hd_span(i.y, dk.w + 1.0);
    float k = dk.z;
    float2 t0 = float2(sx.x, sy.x) * k;
    float2 n = float2(sx.y - sx.x + 1.0, sy.y - sy.x + 1.0) * k;
    float4 sum = 0;
    clip(min(n.x, n.y) - 0.5);
    [loop] for (int y = 0; y < 64; ++y) {
        if (y >= n.y) break;
        [loop] for (int x = 0; x < 64; ++x) {
            if (x >= n.x) break;
            sum += tex2Dlod(hd_s0, float4((t0 + float2(x, y) + 0.5) * hd_tx.xy, 0, 0));
        }
    }
    float count = n.x * n.y;
    float4 avg = floor((floor(sum * 255.0 + 0.5) + 0.5) / count);
    clip(avg.a - 0.5);
    float af = floor(mod.a * 255.0 + 0.5);
    float a = floor((af * avg.a + 127.0) / 256.0);
    float3 s = floor(lerp(avg.rgb / 255.0 * mod.rgb, tint.rgb, tint.a) * 255.0 + 0.5);
    return hd_ex_out(s, a);
}
