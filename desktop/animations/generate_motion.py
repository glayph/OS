#!/usr/bin/env python3
"""Writes the compositor's animation blocks in picom.conf from desktop/lib/meowos_tokens.py.

    python3 desktop/animations/generate_motion.py          rewrite picom.conf
    python3 desktop/animations/generate_motion.py --check  fail if picom.conf is out of date
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'lib'))
from meowos_curves import CubicBezier, bezier_css      # noqa: E402
from meowos_tokens import IN, PINCH, TOKENS            # noqa: E402

CONF = HERE / 'picom.conf'
FADE_IN_EARLY = CubicBezier(0.6, 0.0, 1.0, 1.0)
# picom moves a window and its shadow separately: without these the full-size shadow stays behind.
SHADOW = '''        shadow-scale-x = "scale-x";
        shadow-scale-y = "scale-y";
        shadow-offset-x = "offset-x";
        shadow-offset-y = "offset-y";'''


def s(role, share=1.0):
    return f'{TOKENS[role].duration_ms * share / 1000:g}'


def c(role):
    return bezier_css(TOKENS[role].curve)


def centre(scale):
    return f'''        scale-x = "{scale}";
        scale-y = "scale-x";
        offset-x = "(1 - scale-x) / 2 * window-width";
        offset-y = "(1 - scale-y) / 2 * window-height";'''


def to_dock(trigger, role, start, end, opacity):
    return f'''      {{ triggers = [ "{trigger}" ];
        var-p = {{ curve = "{c(role)}"; duration = {s(role)}; start = {start}; end = {end}; }};
        # Picom expressions have no comparisons or "?:"; valid is 0 or 1, so blend the two targets.
        var-target-x = "window-dock-target-valid * window-dock-target-x + (1 - window-dock-target-valid) * (window-monitor-x + window-monitor-width / 2)";
        var-target-y = "window-dock-target-valid * window-dock-target-y + (1 - window-dock-target-valid) * (window-monitor-y + window-monitor-height - 28)";
        var-q = {{ curve = "{bezier_css(PINCH)}"; duration = {s(role)}; start = {start}; end = {end}; }};
        scale-x = "1 - 0.95 * var-q";
        scale-y = "1 - 0.93 * var-p";
        offset-x = "(1 - scale-x) / 2 * window-width + var-p * (var-target-x - window-x - window-width / 2)";
        offset-y = "(1 - scale-y) / 2 * window-height + var-p * (var-target-y - window-y - window-height / 2)";
        opacity = {{ {opacity} }};
        shadow-opacity = "opacity";\n{SHADOW} }}'''


def windows():
    # picom hands a variable over by name when one animation interrupts another. Open and close
    # both use var-shrink (how much smaller than full size), so a window closed while opening
    # carries on from the size it has. Hide and show share var-p (0 window, 1 Dock) the same way.
    opening = f'''      {{ triggers = [ "open" ];
        var-shrink = {{ curve = "{c('window.open')}"; duration = {s('window.open')}; start = 0.15; end = 0; }};
{centre('1 - var-shrink')}
        opacity = {{ duration = {s('window.open', 0.6)}; start = 0; end = "window-raw-opacity"; }};
        shadow-opacity = "opacity";\n{SHADOW} }}'''
    closing = f'''      {{ triggers = [ "close" ];
        var-shrink = {{ curve = "{bezier_css(IN)}"; duration = {s('window.close')}; start = 0; end = 0.12; }};
{centre('1 - var-shrink')}
        opacity = {{ duration = {s('window.close')}; start = "window-raw-opacity-before"; end = 0; }};
        shadow-opacity = "opacity";\n{SHADOW} }}'''
    hide = to_dock('hide', 'window.minimize', 0, 1,
                   f'curve = "{bezier_css(FADE_IN_EARLY)}"; duration = {s("window.minimize", 0.9)}; '
                   'start = "window-raw-opacity-before"; end = 0;')
    show = to_dock('show', 'window.restore', 1, 0,
                   f'duration = {s("window.restore", 0.8)}; start = 0; end = "window-raw-opacity";')
    # Maximise, restore down and snapping. The patched picom only reports size jumps, so dragging
    # and interactive resizing stay glued to the pointer.
    # No saved-image-blend: cross-fading the old picture doubled the title bar mid-way.
    grow = f'curve = "{c('window.zoom')}"; duration = {s('window.zoom')};'
    zoom = f'''      {{ triggers = [ "geometry" ];
        scale-x = {{ {grow} start = "window-width-before / window-width"; end = 1; }};
        scale-y = {{ {grow} start = "window-height-before / window-height"; end = 1; }};
        offset-x = {{ {grow} start = "window-x-before - window-x"; end = 0; }};
        offset-y = {{ {grow} start = "window-y-before - window-y"; end = 0; }};
{SHADOW} }}'''
    return ',\n\n'.join((opening, closing, hide, show, zoom))


def presets(role_in, in_args, role_out, out_args):
    return (f'      {{ triggers = [ "open", "show" ]; {in_args} duration = {s(role_in)}; }},\n'
            f'      {{ triggers = [ "close", "hide" ]; {out_args} duration = {s(role_out)}; }}')


BLOCKS = {
    'windows': windows,
    'toasts': lambda: presets('toast.enter', 'preset = "fly-in"; direction = "up";',
                              'toast.exit', 'preset = "fly-out"; direction = "right";'),
    'menus': lambda: presets('menu.open', 'preset = "appear"; scale = 0.98;',
                             'menu.close', 'preset = "disappear"; scale = 0.98;'),
}


def render(text):
    for name, build in BLOCKS.items():
        pattern = re.compile(rf'(# >motion:{name}[^\n]*\n).*?(\n[ \t]*# <motion:{name})', re.S)
        text, found = pattern.subn(lambda m: m[1] + build() + m[2], text)
        if found != 1:
            raise SystemExit(f'picom.conf: expected one "motion:{name}" block, found {found}')
    return text


def main():
    current = CONF.read_text(encoding='utf-8')
    wanted = render(current)
    if '--check' in sys.argv:
        raise SystemExit(0 if wanted == current else 'picom.conf is stale: run generate_motion.py')
    CONF.write_text(wanted, encoding='utf-8')


if __name__ == '__main__':
    main()
