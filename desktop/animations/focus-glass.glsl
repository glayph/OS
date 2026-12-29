#version 330
// Frosted glass plus focus blur (one window can only have one shader): windows without the focus go slightly soft and dim, so the focused one stands out.
// A 5x5 Gaussian (about one pixel of spread) keeps their text recognisable.
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);

// Only flat, colourless surfaces (very dark or very light) let the blur through. Text, icons and
// colour stay solid. c is premultiplied, so scaling all four channels is what makes it see-through.
// Is this a light window? Five spread-out reads of its own picture decide. Only the window's own
// kind of surface turns into glass, so dark text on a light window (and light on dark) stays solid.
float light_window() {
    const vec2 spots[5] = vec2[](
        vec2(1.0 / 6.0, 1.0 / 6.0),
        vec2(5.0 / 6.0, 1.0 / 6.0),
        vec2(0.5, 0.5),
        vec2(1.0 / 6.0, 5.0 / 6.0),
        vec2(5.0 / 6.0, 5.0 / 6.0)
    );
    const vec3 W = vec3(0.2126, 0.7152, 0.0722);
    float votes = 0.0;
    for (int i = 0; i < 5; i++) {
        vec4 s = texture(tex, spots[i]);
        votes += step(0.5 * max(s.a, 0.001), dot(s.rgb, W));
    }
    return step(2.5, votes);
}

vec4 glass(vec4 c, vec2 size, vec2 inv_size) {
    vec3 rgb = c.rgb / max(c.a, 0.001);
    float high = max(rgb.r, max(rgb.g, rgb.b));
    float low = min(rgb.r, min(rgb.g, rgb.b));
    float luma = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    float neutral = 1.0 - smoothstep(0.10, 0.18, high - low);
    float dark = 1.0 - smoothstep(0.22, 0.34, luma);
    float light = smoothstep(0.86, 0.93, luma);
    if (neutral * max(dark, light) <= 0.0)
        return c;
    float tone = light_window();
    dark *= 1.0 - tone;
    light *= tone;
    float surface = neutral * max(dark, light);
    // Light falls from above: the sheet is a little clearer lower down.
    float height = texcoord.y * inv_size.y;
    c *= 1.0 - surface * mix(0.42, 0.52, smoothstep(0.0, 1.0, height));
    // A thin milky veil, strongest at the top, so dark glass reads as glass and not as paint.
    c.rgb += surface * dark * mix(0.085, 0.030, smoothstep(0.0, 0.6, height)) * c.a;
    // A one pixel rim catches that light, brightest along the top edge.
    vec2 from = min(texcoord, size - texcoord);
    if (min(from.x, from.y) < 1.0)
        c.rgb = mix(c.rgb, vec3(c.a), texcoord.y < 1.0 ? 0.34 : 0.14);
    return c;
}

vec4 window_shader() {
    vec2 size = vec2(textureSize(tex, 0));
    vec2 inv_size = 1.0 / size;
    vec2 uv = texcoord * inv_size;
    vec2 lo = 0.5 * inv_size;
    vec2 hi = 1.0 - lo;
    vec2 off = 1.2 * inv_size;
    // Exact 5x5 Gaussian [1, 4, 6, 4, 1]^2 collapsed to 9 bilinear taps (offset +/-1.2 px, weight 5.0 vs 6.0).
    vec4 center = texture(tex, clamp(uv, lo, hi));
    vec4 sum = center * (6.0 * 6.0);
    sum += texture(tex, clamp(uv + vec2(-off.x, 0.0), lo, hi)) * (6.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2( off.x, 0.0), lo, hi)) * (6.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2(0.0, -off.y), lo, hi)) * (6.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2(0.0,  off.y), lo, hi)) * (6.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2(-off.x, -off.y), lo, hi)) * (5.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2( off.x, -off.y), lo, hi)) * (5.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2(-off.x,  off.y), lo, hi)) * (5.0 * 5.0);
    sum += texture(tex, clamp(uv + vec2( off.x,  off.y), lo, hi)) * (5.0 * 5.0);
    // Mostly the sharp picture, so that text in the window behind stays easy to read.
    vec4 c = mix(center, sum / 256.0, 0.35);
    c = glass(c, size, inv_size);
    c.rgb *= 0.92;
    return default_post_processing(c);
}
