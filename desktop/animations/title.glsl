#version 330
// Glass title bar. Done here and not with picom's frame-opacity: during minimise and close
// animations that option leaves an unscaled copy of the frame behind and blanks the title.
in vec2 texcoord;
uniform sampler2D tex;
vec4 default_post_processing(vec4 c);

vec4 window_shader() {
    vec4 c = texelFetch(tex, clamp(ivec2(texcoord), ivec2(0), textureSize(tex, 0) - 1), 0);
    // 28px: the top frame extent of the MeowOS xfwm4 theme. c is premultiplied.
    if (texcoord.y < 28.0)
        c *= 0.80;
    return default_post_processing(c);
}
