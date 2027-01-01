#!/usr/bin/env python3
"""Meow Capture: geometry, file names, the ffmpeg command and the system wiring."""
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'desktop/lib'))
import meowos_capture as c  # noqa: E402

assert c.rect_from_points(30, 40, 10, 20) == (10, 20, 20, 20)
assert c.clamp((-5, -5, 20, 20), 100, 100) == (0, 0, 15, 15)
assert c.clamp((200, 0, 10, 10), 100, 100) is None
assert c.bounds([(1, 9), (7, 2), (4, 4)]) == (1, 2, 6, 7)
assert c.window_at([(0, 0, 10, 10), (0, 0, 50, 50)], 5, 5) == (0, 0, 10, 10)
assert c.window_at([(0, 0, 10, 10)], 10, 10) is None
with tempfile.TemporaryDirectory() as folder:
    first = c.output_path(folder, 'Screenshot', 'png', 0)
    pathlib.Path(first).touch()
    assert c.output_path(folder, 'Screenshot', 'png', 0).endswith(' (2).png')
plain = c.record_command(':0', (3, 4, 101, 51), 'a.mp4')
assert '100x50' in plain and ':0+3,4' in plain and 'pulse' not in plain and plain[-1] == 'a.mp4'
both = c.record_command(':0', (0, 0, 64, 64), 'a.mp4', True, True)
assert both.count('pulse') == 2 and '-filter_complex' in both
try:
    c.record_command(':0', (0, 0, 10, 10), 'a.mp4')
except ValueError:
    pass
else:
    raise AssertionError('a tiny area must be refused')

build = (ROOT / 'build/common/desktop.sh').read_text()
for name in ('meowos-capture', 'meowos_capture.py', 'meowos-capture.desktop'):
    assert name in build, name
assert 'apps/meowos-capture' in (ROOT / 'installer/configure-system.sh').read_text()
for packages in ('build/debian/packages.txt', 'build/arch/packages.txt'):
    assert 'ffmpeg' in (ROOT / packages).read_text().split(), packages
