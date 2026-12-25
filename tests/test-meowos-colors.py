#!/usr/bin/env python3
"""WCAG and source-of-truth regression checks for Meow OS theme colours."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop' / 'lib'))
from meowos_colors import best_foreground, contrast_ratio, palette_for, parse_hex  # noqa: E402

system = json.loads((ROOT / 'desktop' / 'themes' / 'design-system.json').read_text(encoding='utf-8'))
background_keys = ('bg_base', 'bg_surface', 'bg_sidebar', 'bg_elevated')
for mode in ('light', 'dark'):
    theme = system['themes'][mode]
    for text_key in ('text_primary', 'text_secondary', 'text_muted'):
        for background_key in background_keys:
            ratio = contrast_ratio(theme[text_key], theme[background_key])
            assert ratio >= 4.5, (mode, text_key, background_key, ratio)
    assert palette_for(mode, system)['fg'] == theme['text_primary']
    assert palette_for(mode, system)['fg_muted'] == theme['text_muted']

accents = ('#6b7280', '#0ea5e9', '#ec4899', '#3b82f6', '#8b5cf6', '#ef4444', '#f59e0b',
           '#22c55e', '#14b8a6', '#5b48e0', '#8b7cff', '#22a6b2')
for accent in accents:
    foreground = best_foreground(accent)
    assert foreground in ('#09090b', '#ffffff')
    assert contrast_ratio(foreground, accent) >= 4.5, (accent, foreground)

for invalid in ('#fff', 'red', '#12xz00', '#12345678', ''):
    try:
        parse_hex(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError(f'invalid colour unexpectedly accepted: {invalid!r}')

print('Meow OS WCAG colour/token contract: PASS')
