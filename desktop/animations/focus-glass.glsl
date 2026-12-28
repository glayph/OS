#version 330
// Frosted glass plus focus blur (one window can only have one shader): windows without the focus go slightly soft and dim, so the focused one stands out.
// A 5x5 Gaussian (about one pixel of spread) keeps their text recognisable.
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);

// Only flat, colourless surfaces (very dark or very light) let the blur through. Text, icons and
// colour stay solid. c is premultiplied, so scaling all four channels is what makes it see-through.
vec4 glass(vec4 c) {
    vec3 rgb = c.rgb / max(c.a, 0.001);
    float high = max(rgb.r, max(rgb.g, rgb.b));
    float low = min(rgb.r, min(rgb.g, rgb.b));
    float luma = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    float neutral = 1.0 - smoothstep(0.10, 0.18, high - low);
    float dark = 1.0 - smoothstep(0.22, 0.34, luma);
    float light = smoothstep(0.86, 0.93, luma);
    float surface = neutral * max(dark, light);
    // Light falls from above: the sheet is a little clearer lower down.
    vec2 size = vec2(textureSize(tex, 0));
    float height = texcoord.y / size.y;
    c *= 1.0 - surface * mix(0.36, 0.46, smoothstep(0.0, 1.0, height));
    // A thin milky veil, strongest at the top, so dark glass reads as glass and not as paint.
    c.rgb += surface * dark * mix(0.050, 0.015, smoothstep(0.0, 0.6, height)) * c.a;
    // A one pixel rim catches that light, brightest along the top edge.
    vec2 from = min(texcoord, size - texcoord);
    if (min(from.x, from.y) < 1.0)
        c.rgb = mix(c.rgb, vec3(c.a), texcoord.y < 1.0 ? 0.34 : 0.14);
    return c;
}

vec4 window_shader() {
    ivec2 last = textureSize(tex, 0) - 1;
    ivec2 at = ivec2(texcoord);
    float weight[3] = float[](6.0, 4.0, 1.0);
    vec4 sum = vec4(0.0);
    for (int x = -2; x <= 2; x++)
        for (int y = -2; y <= 2; y++)
            sum += texelFetch(tex, clamp(at + ivec2(x, y), ivec2(0), last), 0) * weight[abs(x)] * weight[abs(y)];
    // Mostly the sharp picture, so that text in the window behind stays easy to read.
    vec4 c = mix(texelFetch(tex, at, 0), sum / 256.0, 0.35);
    c = glass(c);
    c.rgb *= 0.92;
    return default_post_processing(c);
}
