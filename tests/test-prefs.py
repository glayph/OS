#!/usr/bin/env python3
"""Settings store, calendar grid and profile import/export."""
import datetime
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop/lib'))
import meowos_prefs as prefs  # noqa: E402

grid = prefs.month_grid(2026, 12, 'sunday')
assert len(grid) == 42 and grid[0] == datetime.date(2026, 11, 29)
assert prefs.month_grid(2026, 12, 'monday')[0] == datetime.date(2026, 11, 30)
assert prefs.shift_month(2026, 12, 1) == (2027, 1)
assert prefs.shift_month(2027, 1, -1) == (2026, 12)
prefs.month_grid(*prefs.shift_month(1, 1, -5))
prefs.month_grid(*prefs.shift_month(9999, 12, 5))

assert prefs.bar_format(prefs.DEFAULTS) == '%a %d %b   %H:%M'
assert prefs.clock_format({**prefs.DEFAULTS, 'clock24': False, 'show_seconds': True}) == '%I:%M:%S %p'

with tempfile.TemporaryDirectory() as conf:
    path = pathlib.Path(conf)
    (path / 'settings.json').write_text('[1]')
    assert prefs.load(conf) == prefs.DEFAULTS
    (path / 'settings.json').write_text(json.dumps({'size': 'huge', 'float': 'yes', 'corners': 'square'}))
    loaded = prefs.load(conf)
    assert (loaded['size'], loaded['float'], loaded['corners']) == ('compact', True, 'square')
    prefs.save('dock_align', 'left', conf)
    (path / 'accent').write_text('#ff0000\n')
    profile = prefs.export_profile(conf)
    prefs.reset(conf)
    assert prefs.load(conf) == prefs.DEFAULTS and not (path / 'accent').exists()
    prefs.import_profile(profile, conf)
    assert prefs.load(conf)['dock_align'] == 'left' and (path / 'accent').read_text() == '#ff0000\n'
    prefs.import_profile({'meowos_profile': 1, 'theme': {'accent': '$(reboot)', '../x': 'a'}}, conf)
    assert not (path / 'accent').exists() and not (path.parent / 'x').exists()
    try:
        prefs.import_profile({'settings': {}}, conf)
    except ValueError:
        pass
    else:
        raise AssertionError('foreign JSON accepted')
    assert prefs.set_display_name('  Meow\n  User ', conf) == 'Meow User'
    assert prefs.display_name('fallback', conf) == 'Meow User'
    prefs.set_display_name('', conf)
    assert prefs.display_name('fallback', conf) == 'fallback'
print('preferences ok')

# Every interface scale the Settings page offers must survive export and import.
import os  # noqa: E402
import tempfile as _tempfile  # noqa: E402
for _scale in ('auto', '100', '125', '150', '200'):
    with _tempfile.TemporaryDirectory() as _a, _tempfile.TemporaryDirectory() as _b:
        prefs.write_text_atomic(os.path.join(_a, 'scale'), _scale + '\n')
        prefs.import_profile(prefs.export_profile(_a), _b)
        with open(os.path.join(_b, 'scale')) as _f:
            assert _f.read().strip() == _scale
print('scale round trip ok')
