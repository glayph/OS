#version 330
// Focus blur: unfocused windows are softened a little and dimmed. Four bilinear taps match 3x3 Gaussian.
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);

vec4 window_shader() {
    vec2 size = vec2(textureSize(tex, 0));
    vec2 inv_size = 1.0 / size;
    vec2 uv = texcoord * inv_size;
    vec2 lo = 0.5 * inv_size;
    vec2 hi = 1.0 - lo;
    vec2 off = 0.5 * inv_size;
    vec4 center = texelFetch(tex, clamp(ivec2(texcoord), ivec2(0), textureSize(tex, 0) - 1), 0);
    vec4 blur = (
        texture(tex, clamp(uv + vec2(-off.x, -off.y), lo, hi)) +
        texture(tex, clamp(uv + vec2( off.x, -off.y), lo, hi)) +
        texture(tex, clamp(uv + vec2(-off.x,  off.y), lo, hi)) +
        texture(tex, clamp(uv + vec2( off.x,  off.y), lo, hi))
    ) * 0.25;
    vec4 c = mix(center, blur, 0.6);
    c.rgb *= 0.93;
    return default_post_processing(c);
}
