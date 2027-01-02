#!/usr/bin/env python3
"""Contract tests for hybrid surface styles, toolkit coverage and titlebar consistency."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
ds = json.loads((ROOT / 'desktop/themes/design-system.json').read_text(encoding='utf-8'))
assert ds['version'] == '5.2.1'
assert ds['surface_style_default'] == 'glass-hybrid'
styles = ds['surface_styles']
assert {'glass-hybrid', 'neu-hybrid'} <= set(styles)
for key, expected in (('glass-hybrid', 0.68), ('neu-hybrid', 0.32)):
    style = styles[key]
    assert abs(style['mix']['glass'] - expected) < 0.001
    assert abs(style['mix']['glass'] + style['mix']['neumorphic_depth'] - 1.0) < 0.001
    assert style['light']['surface_alpha'] > 0 and style['dark']['surface_alpha'] > 0
    assert style['performance']['css_only_fallback'] is True

theme = (ROOT / 'desktop/themes/meowos-theme').read_text(encoding='utf-8')
assert 'style glass|neu' in theme
assert 'MeowOS-GTK-$now-$surface_style-v3' in theme
assert '.meowos-cache-v3' in theme and '.meowos-cache-v2' not in theme
assert 'Glass Hybrid' in theme and 'Neumorphic Hybrid' in theme
assert 'wm=MeowOS-Light' in theme and 'wm=MeowOS-Dark' in theme
assert 'applied-style' in theme
assert "wm_buttons='CHM|O'" in theme and 'button_layout string "$wm_buttons"' in theme
assert 'button:checked, .tile:checked' in theme
assert 'background-image: none;' in theme
assert theme.rfind('$surface_style_css') < theme.rfind('button:hover {')
# No white inset highlights: in dark mode they outlined every list, view and entry.
assert 'alpha(white, 0.32)' not in theme and 'alpha(white, 0.52)' not in theme
assert 'python3 "$colors_helper" palette "$now"' in theme

dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
assert "def surface_style(reread=False):" in dock and "surface_style(reread=True)" in dock
assert "add_class(surface_style())" in dock and "value if value in ('neu-hybrid', 'retro') else 'glass-hybrid'" in dock
assert "'surface-style'" in dock

settings = (ROOT / 'desktop/shell/meowos-settings').read_text(encoding='utf-8')
assert 'Surface style' in settings and 'Neumorphic Hybrid' in settings
for path in ('build/arch/packages.txt', 'build/debian/packages.txt', 'installer/install-desktop.sh'):
    content = (ROOT / path).read_text(encoding='utf-8')
    assert 'qt5ct' in content and 'qt6ct' in content

for qt_path in ('desktop/themes/meowos-qt-theme.sh', 'desktop/themes/meowos-qt-xsession'):
    qt = (ROOT / qt_path).read_text(encoding='utf-8')
    assert 'QT_STYLE_OVERRIDE=Fusion' in qt and 'QT_QPA_PLATFORMTHEME=qt6ct' in qt
    assert 'qt5ct:qt6ct' not in qt
common = (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')
assert '90-meowos-qt-theme.sh' in common and '95meowos-qt-theme' in common
assert 'QT_QUICK_CONTROLS_STYLE=Fusion' in common
assert 'QT_QPA_PLATFORMTHEME=qt6ct' in common
assert 'meowos_colors.py' in common
session = (ROOT / 'desktop/xfce-session/meowos-session').read_text(encoding='utf-8')
assert '90-meowos-qt-theme.sh' in session
xfwm = (ROOT / 'desktop/xfce/xfconf/xfce-perchannel-xml/xfwm4.xml').read_text(encoding='utf-8')
assert 'name="button_layout" type="string" value="CHM|O"' in xfwm
assert 'theme-name=adw-gtk3\n' in (ROOT / 'build/common/lightdm-gtk-greeter.conf').read_text(encoding='utf-8')
for mode, muted in (('Light', '#595e82'), ('Dark', '#b0b0b0')):
    themerc = (ROOT / f'desktop/themes/MeowOS-{mode}/xfwm4/themerc').read_text(encoding='utf-8')
    assert f'inactive_text_color={muted}' in themerc
greeter = (ROOT / 'desktop/greeter/meowos-greeter').read_text(encoding='utf-8')
assert 'palette_for(self.theme_mode)' in greeter
assert 'gtk-application-prefer-dark-theme' in greeter
assert 'css = css.replace(' not in greeter
assert 'palette_for' in dock and 'best_foreground' in dock
assert 'palette_for' in settings and 'best_foreground' in settings
assert 'label.avatar {{ color: {accent_fg}; }}' in settings
print('hybrid surface-style contract: PASS')
