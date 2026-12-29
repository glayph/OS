#version 330
// Settings in Standard glass: only the sidebar is glass, so its pictures and cards stay exact.
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);

// Only flat, colourless surfaces (very dark or very light) let the blur through. Text, icons and
// colour stay solid. c is premultiplied, so scaling all four channels is what makes it see-through.
// Is this a light window? Five spread-out reads of its own picture decide. Only the window's own
// kind of surface turns into glass, so dark text on a light window (and light on dark) stays solid.
ivec2 win_size;
vec2 win_fsize;
vec2 win_inv_size;

float light_window() {
    // Sample only inside the sidebar (x < 250) and below the 28px title bar.
    const vec2 spots[5] = vec2[](
        vec2(1.0 / 6.0, 1.0 / 6.0),
        vec2(5.0 / 6.0, 1.0 / 6.0),
        vec2(0.5, 0.5),
        vec2(1.0 / 6.0, 5.0 / 6.0),
        vec2(5.0 / 6.0, 5.0 / 6.0)
    );
    const vec3 W = vec3(0.2126, 0.7152, 0.0722);
    float sb_w = min(249.0, win_fsize.x) * win_inv_size.x;
    float top = min(28.0 * win_inv_size.y, 0.5);
    float votes = 0.0;
    for (int i = 0; i < 5; i++) {
        vec2 uv = vec2(sb_w * spots[i].x, mix(top, 1.0, spots[i].y));
        vec4 s = texture(tex, uv);
        votes += step(0.5 * max(s.a, 0.001), dot(s.rgb, W));
    }
    return step(2.5, votes);
}

vec4 glass(vec4 c) {
    // The title bar, as title.glsl draws it on other windows.
    if (texcoord.y < 28.0)
        return c * 0.80;
    if (texcoord.x >= 250.0)
        return c;
    vec3 rgb = c.rgb / max(c.a, 0.001);
    float high = max(rgb.r, max(rgb.g, rgb.b));
    float low = min(rgb.r, min(rgb.g, rgb.b));
    float luma = dot(rgb, vec3(0.2126, 0.7152, 0.0722));
    float neutral = 1.0 - smoothstep(0.10, 0.18, high - low);
    float dark = 1.0 - smoothstep(0.22, 0.34, luma);
    float light = smoothstep(0.86, 0.93, luma);
    // 2px frame plus the 248px sidebar (see _fit_sidebar in meowos-settings).
    // The five reads that judge the window are only paid where they can matter.
    if (neutral * max(dark, light) <= 0.0)
        return c;
    win_size = textureSize(tex, 0);
    win_fsize = vec2(win_size);
    win_inv_size = 1.0 / win_fsize;
    float tone = light_window();
    dark *= 1.0 - tone;
    light *= tone;
    float surface = neutral * max(dark, light);
    // Light falls from above: the sheet is a little clearer lower down.
    vec2 size = win_fsize;
    float height = texcoord.y * win_inv_size.y;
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
    return default_post_processing(glass(texelFetch(tex, ivec2(texcoord), 0)));
}
