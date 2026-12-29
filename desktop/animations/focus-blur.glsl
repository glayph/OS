#version 330
// Focus blur: unfocused windows are softened a little and dimmed. Nine reads, not 25.
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);

vec4 window_shader() {
    ivec2 at = ivec2(texcoord), last = textureSize(tex, 0) - 1;
    vec4 sum = vec4(0.0);
    for (int x = -1; x <= 1; x++)
        for (int y = -1; y <= 1; y++)
            sum += texelFetch(tex, clamp(at + ivec2(x, y), ivec2(0), last), 0) * float((2 - abs(x)) * (2 - abs(y)));
    vec4 c = mix(texelFetch(tex, at, 0), sum / 16.0, 0.6);
    c.rgb *= 0.93;
    return default_post_processing(c);
}
