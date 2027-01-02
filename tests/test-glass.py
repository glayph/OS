#!/usr/bin/env python3
"""Frosted glass: the shell turns translucent only with blur, and picom blurs only shaped surfaces."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
picom = (ROOT / 'desktop/animations/picom.conf').read_text(encoding='utf-8')
profile = (ROOT / 'desktop/animations/meowos-profile').read_text(encoding='utf-8')

assert "frosted = surface == 'glass-hybrid' and blur_active()" in dock
assert "alpha = 0.42 if frosted else 1.0 if surface == 'glass-hybrid'" in dock   # no blur, no see-through
assert "not blur_active():" in dock.split('def clip_to_glass(', 1)[1].split('def walk', 1)[0]
assert 'mark_blur 1' in profile and 'mark_blur 0' in profile
glass = picom.split('# Shell bars and popup menus:', 1)[1].split('},', 1)[0]
for name in ('dock', 'menu', 'control', 'topbar', 'calendar', 'context'):
    assert f"'meowos-{name}'" in glass, name
assert 'blur-background = false;' in glass
# Full-window surfaces are not shaped to a card, so they must never be blurred.
plain = picom.split("{ match = \"name = 'meowos-preview'", 1)[1].split('},', 1)[0]
assert 'blur-background = false;' in plain
print('PASS  frosted glass contract')

# Glass modes: Standard draws window contents untouched; "All apps" and focus blur are opt-in blocks.
for name in ('glass.glsl', 'sidebar.glsl', 'focus-blur.glsl', 'title.glsl'):
    assert (ROOT / 'desktop/animations' / name).is_file(), name
    assert f'shader = "/etc/xdg/meowos/{name}"' in picom
    for script in ('build/common/desktop.sh', 'installer/configure-system.sh'):
        assert f'/etc/xdg/meowos/{name}' in (ROOT / script).read_text(encoding='utf-8'), script
# picom's frame-opacity breaks window animations (unscaled frame left behind, title blanked).
assert '\nframe-opacity' not in picom and '(frame-)?opacity' in profile
assert picom.count('# >all-apps') == picom.count('# <all-apps') == 1
assert "'/# >all-apps/,/# <all-apps/d'" in profile and "'/# >focus$/,/# <focus$/d'" in profile
sys.path.insert(0, str(ROOT / 'desktop/lib'))
import meowos_prefs  # noqa: E402
assert meowos_prefs.DEFAULTS['glass'] == 'standard' and meowos_prefs.DEFAULTS['focus_blur'] is False
assert meowos_prefs.clean({'glass': 'bogus'}) == {} and meowos_prefs.clean({'glass': 'off'}) == {'glass': 'standard', 'frosted': False}
# GDK's shape call had no effect on composited windows, so the shell shapes through Xlib.
assert 'gdk_win.shape_combine_region(' not in dock and 'class WindowShaper:' in (
    ROOT / 'desktop/lib/meowos_x11.py').read_text(encoding='utf-8')
assert meowos_prefs.clean({'glass': 'off', 'frosted': True}) == {'glass': 'standard', 'frosted': True}
print('PASS  focus blur and window shaping contract')

# Only a window's own kind of surface turns to glass (dark text on a light window stays solid),
# browsers are never see-through, and software rendering draws no animation frames.
for name in ('glass.glsl', 'sidebar.glsl'):
    assert 'light_window()' in (ROOT / 'desktop/animations' / name).read_text(encoding='utf-8'), name
assert "class_g *= 'hromium'" in picom.split('# >all-apps', 1)[1].split('# <all-apps', 1)[0]
assert 'mark_render "$software"' in profile
print('PASS  glass readability and software motion contract')
