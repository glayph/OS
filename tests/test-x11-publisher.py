#!/usr/bin/env python3
"""Xvfb smoke/scale test for batched Dock target properties."""
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop/lib'))
from Xlib import X, Xatom, display  # noqa: E402
from meowos_x11 import DockTargetPublisher  # noqa: E402

owner = display.Display()
root = owner.screen().root
windows = []
for index in range(64):
    window = root.create_window(10 + index, 10, 80, 60, 0, owner.screen().root_depth,
                                X.InputOutput, X.CopyFromParent)
    window.map()
    windows.append(window)
owner.sync()

publisher = DockTargetPublisher()
assert publisher.connection is not None, 'cannot connect to the X server'
targets = {window.id: (index * 13 - 200, index * 7 + 30) for index, window in enumerate(windows)}
durations = []
for sample in range(11):
    started = time.perf_counter()
    assert publisher.publish(targets)
    elapsed_ms = (time.perf_counter() - started) * 1000
    if sample >= 1:  # discard the first connection/cache warm-up sample
        durations.append(elapsed_ms)
owner.sync()
atom = owner.intern_atom('_MEOWOS_DOCK_TARGET')
for index, window in enumerate(windows):
    prop = window.get_full_property(atom, Xatom.CARDINAL)
    expected = [((index * 13 - 200) & 0xffffffff), index * 7 + 30]
    assert prop is not None and list(prop.value) == expected, (index, list(prop.value) if prop else None)

# A dead window in a batch must not abort properties for the remaining clients.
assert publisher.publish({windows[0].id: (1, 2), 0x7fffffff: (3, 4), windows[-1].id: (5, 6)})
owner.sync()
prop = windows[-1].get_full_property(atom, Xatom.CARDINAL)
assert list(prop.value) == [5, 6]
publisher.close()
for window in windows:
    window.destroy()
owner.close()
durations.sort()
median_ms = durations[len(durations) // 2]
p95_ms = durations[min(len(durations) - 1, int(len(durations) * 0.95))]
print(f'X11 Dock target batch publish: PASS (64 windows, median {median_ms:.2f} ms, p95 {p95_ms:.2f} ms, {len(durations)} samples)')
