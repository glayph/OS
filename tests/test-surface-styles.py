#!/usr/bin/env python3
"""Contract tests for hybrid surface styles, toolkit coverage and titlebar consistency."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ds = json.loads((ROOT / 'desktop/themes/design-system.json').read_text(encoding='utf-8'))
assert ds['version'] == '5.1.0'
assert ds['surface_style_default'] == 'glass-hybrid'
styles = ds['surface_styles']
assert set(styles) == {'glass-hybrid', 'neu-hybrid'}
for key, expected in (('glass-hybrid', 0.68), ('neu-hybrid', 0.32)):
    style = styles[key]
    assert abs(style['mix']['glass'] - expected) < 0.001
    assert abs(style['mix']['glass'] + style['mix']['neumorphic_depth'] - 1.0) < 0.001
    assert style['light']['surface_alpha'] > 0 and style['dark']['surface_alpha'] > 0
    assert style['performance']['css_only_fallback'] is True

theme = (ROOT / 'desktop/themes/meowos-theme').read_text(encoding='utf-8')
assert 'style glass|neu' in theme
assert 'MeowOS-GTK-$now-$surface_style' in theme
assert 'Glass Hybrid' in theme and 'Neumorphic Hybrid' in theme
assert 'wm=MeowOS-Light' in theme and 'wm=MeowOS-Dark' in theme
assert 'applied-style' in theme

dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
assert "def surface_style():" in dock
assert "'neu-hybrid' if surface_style() == 'neu-hybrid' else 'glass-hybrid'" in dock
assert "'surface-style'" in dock

settings = (ROOT / 'desktop/shell/meowos-settings').read_text(encoding='utf-8')
assert 'Surface style' in settings and 'Neumorphic Hybrid' in settings
for path in ('build/arch/packages.txt', 'build/ubuntu/packages.txt', 'installer/install-desktop.sh'):
    content = (ROOT / path).read_text(encoding='utf-8')
    assert 'qt5ct' in content and 'qt6ct' in content

qt = (ROOT / 'desktop/themes/meowos-qt-theme.sh').read_text(encoding='utf-8')
assert 'QT_STYLE_OVERRIDE=Fusion' in qt and 'QT_QPA_PLATFORMTHEME=qt5ct:qt6ct' in qt
common = (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')
assert '90-meowos-qt-theme.sh' in common and '95meowos-qt-theme' in common
assert 'QT_QUICK_CONTROLS_STYLE=Fusion' in common
session = (ROOT / 'desktop/xfce-session/meowos-session').read_text(encoding='utf-8')
assert '90-meowos-qt-theme.sh' in session
print('hybrid surface-style contract: PASS')
