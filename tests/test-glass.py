#!/usr/bin/env python3
"""Frosted glass: the shell turns translucent only with blur, and picom blurs only shaped surfaces."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
picom = (ROOT / 'desktop/animations/picom.conf').read_text(encoding='utf-8')
profile = (ROOT / 'desktop/animations/meowos-profile').read_text(encoding='utf-8')

assert "frosted = surface == 'glass-hybrid' and blur_active()" in dock
assert "not blur_active():" in dock.split('def clip_to_glass(', 1)[1].split('def walk', 1)[0]
assert 'mark_blur 1' in profile and 'eco) mark_blur 0' in profile
glass = picom.split('# Frosted glass:', 1)[1].split('},', 1)[0]
for name in ('dock', 'menu', 'control', 'topbar', 'calendar', 'context'):
    assert f"'meowos-{name}'" in glass, name
assert 'blur-background = true;' in glass
# Full-window surfaces are not shaped to a card, so they must never be blurred.
plain = picom.split("{ match = \"name = 'meowos-preview'", 1)[1].split('},', 1)[0]
assert 'blur-background = false;' in plain
print('PASS  frosted glass contract')

# Glass for applications and focus blur: both shaders ship with every image.
for name in ('glass.glsl', 'focus-glass.glsl'):
    shader = ROOT / 'desktop/animations' / name
    assert shader.is_file() and 'glass(' in shader.read_text(encoding='utf-8')
    assert f'shader = "/etc/xdg/meowos/{name}"' in picom
    for script in ('build/common/desktop.sh', 'installer/configure-system.sh'):
        assert f'/etc/xdg/meowos/{name}' in (ROOT / script).read_text(encoding='utf-8'), script
apps = picom.split('# Frosted glass for every application', 1)[1].split('},', 1)[0]
for part in ("'normal'", "'dialog'", "'popup_menu'", 'opacity = 0.99;', 'blur-background = true;'):
    assert part in apps, part
assert 'elif sharp; then' in profile
# GDK's shape call had no effect on composited windows, so the shell shapes through Xlib.
assert 'gdk_win.shape_combine_region(' not in dock and 'class WindowShaper:' in (
    ROOT / 'desktop/lib/meowos_x11.py').read_text(encoding='utf-8')
print('PASS  focus blur and window shaping contract')
