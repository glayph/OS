#!/usr/bin/env python3
"""Icon states of the Control Center sliders, and their wiring to the system controls."""
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop/lib'))
# The mapping functions need no display, so GTK is stubbed where it is absent.
try:
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk  # noqa: F401
except (ImportError, ValueError):
    gi = types.ModuleType('gi')
    gi.require_version = lambda *_: None
    repository = types.ModuleType('gi.repository')
    repository.Gdk = repository.GLib = repository.PangoCairo = None
    repository.Gtk = types.SimpleNamespace(Scale=object)
    sys.modules.update({'gi': gi, 'gi.repository': repository})

try:
    import cairo  # noqa: F401
except ImportError:
    sys.modules['cairo'] = types.ModuleType('cairo')

from meowos_sliders import MOON_STEPS, SUN_STEPS, brightness_frames, waves  # noqa: E402

assert brightness_frames(0) == [('moon_00', 1.0)]
assert brightness_frames(45) == [('moon_45', 1.0)]
assert brightness_frames(50) == [('sun_50', 1.0)]
assert brightness_frames(100) == [('sun_100', 1.0)]
icons = ROOT / 'desktop/icons/brightness'
for tenth in range(1001):
    mix = brightness_frames(tenth / 10)
    assert abs(sum(weight for _name, weight in mix) - 1) < 1e-9
    assert all((icons / (name + '.png')).is_file() for name, _weight in mix), mix
assert len(list(icons.glob('*.png'))) == len(MOON_STEPS) + len(SUN_STEPS)

assert waves(0) == (0, 0, 0) and waves(80, muted=True) == (0, 0, 0)
assert waves(1)[0] > 0 and waves(1)[1:] == (0, 0)
assert waves(50) == (1, 0.5, 0) and waves(100) == (1, 1, 1)
assert all(sum(waves(v)) <= sum(waves(v + 1)) for v in range(100))

dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
assert "self.slider('brightness', 'Brightness', self.light.set)" in dock
assert "self.slider('volume', 'Volume', set_volume)" in dock
assert "self.slider('Display'" not in dock and "self.slider('Sound'" not in dock
assert 'meowos_sliders.py' in (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')
assert 'icons/brightness' in (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')
print('PASS: Control Center sliders')
