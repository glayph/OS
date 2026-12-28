#!/usr/bin/env python3
"""Buttons that react: the shell, the app theme and the power screen all answer hover and press."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
theme = (ROOT / 'desktop/themes/meowos-theme').read_text(encoding='utf-8')
power = (ROOT / 'desktop/shell/meowos-power').read_text(encoding='utf-8')

body = dock.split('def reaction_css(', 1)[1].split('\ndef ', 1)[0]
# A wash (background-image) keeps working on tiles and switched-on toggles, which set their own colour.
assert 'button:hover:not(:disabled)' in body and 'button:active:not(:disabled)' in body
assert 'if animate else' in body, 'Animations off must remove the transitions'
assert 'css_text += reaction_css(' in dock
for source in (theme, power, body):
    assert 'button:active image' in source and '-gtk-icon-transform' in source
print('PASS  button reactions contract')
