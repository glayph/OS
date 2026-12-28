#!/usr/bin/env python3
"""Light and dark: wallpaper pairs follow the mode, the switch cross-fades, Settings stays in step."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
settings = (ROOT / 'desktop/shell/meowos-settings').read_text(encoding='utf-8')

for source in (dock, settings):
    assert "r'-(light|dark)(\\.\\w+)$'" in source
assert 'def fade_step' in dock and "settings()['animations']:\n            self.previous" in dock
assert 'box.mode_watch.connect' in settings and 'handler_block' in settings
assert (ROOT / 'desktop/wallpapers/glass-dunes-light.svg').is_file()
assert (ROOT / 'desktop/wallpapers/glass-dunes-dark.svg').is_file()
print('PASS  light and dark contract')
