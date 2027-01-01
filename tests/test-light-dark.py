#!/usr/bin/env python3
"""Light and dark: wallpaper pairs follow the mode, the switch cross-fades, Settings stays in step."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
settings = (ROOT / 'desktop/shell/meowos-settings').read_text(encoding='utf-8')

for source in (dock, settings):
    assert "r'-(light|dark)(\\.\\w+)$'" in source
assert "'wallpaper.fade'" in dock and "shell_motion():\n            self.previous" in dock
assert 'box.mode_watch.connect' in settings and 'handler_block' in settings
assert (ROOT / 'desktop/wallpapers/glass-dunes-light.svg').is_file()
assert (ROOT / 'desktop/wallpapers/glass-dunes-dark.svg').is_file()
print('PASS  light and dark contract')

# The Dock sits on white in the light theme and near black in the dark one: a dark icon tile needs a rim
# that keeps 3:1 against both.
def _luminance(colour):
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return sum(w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
               for w, v in zip((0.2126, 0.7152, 0.0722), channels))


ICONS = pathlib.Path(__file__).resolve().parents[1] / 'desktop/icons/MeowOS-Icons/scalable/apps'
for name in ('utilities-terminal', 'xfce4-terminal', 'org.xfce.terminal', 'rustyfiles', 'meowos-start'):
    assert 'stroke="#85858f"' in (ICONS / f'{name}.svg').read_text(), f'{name} has no visible rim'
for background in ('#ffffff', '#2c2c2c'):
    pair = sorted((_luminance('#85858f'), _luminance(background)))
    assert (pair[1] + 0.05) / (pair[0] + 0.05) >= 3, background
print('Dock icon rim contrast: PASS')
