#!/usr/bin/env python3
"""The GTK driver on a real display: vsync source, stalls, teardown, resize and zero idle work."""
import gc
import json
import os
import pathlib
import sys
import tempfile
import weakref

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop/lib'))
os.environ['XDG_CONFIG_HOME'] = tempfile.mkdtemp()
import gi                                                       # noqa: E402
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk                             # noqa: E402
import cairo                                                    # noqa: E402,F401
import meowos_motion_gtk as motion                              # noqa: E402
from meowos_motion import FULL, OFF, REDUCED                    # noqa: E402
from meowos_sliders import VectorSlider                         # noqa: E402

driver = motion.driver()


def pump(until=lambda: False, seconds=1.0):
    end = GLib.get_monotonic_time() + seconds * 1e6
    while not until() and GLib.get_monotonic_time() < end:
        Gtk.main_iteration_do(False)
        GLib.usleep(1000)
    return until()


def window():
    win = Gtk.Window()
    win.resize(200, 100)
    win.show_all()
    pump(win.get_mapped)
    return win


def idle():
    return driver.scheduler.active == 0 and driver.sources == 0


# A fade on a mapped window arrives, then nothing is left running.
win, finished = window(), []
motion.fade(win, 0.2, 'popup.open', start=1.0, done=lambda: finished.append(1))
assert driver.sources >= 1
assert pump(lambda: bool(finished)), 'fade never finished'
assert abs(win.get_opacity() - 0.2) < 0.01 and idle() and not driver._watched
win.destroy()

# A surface that never draws (never mapped) still finishes through the watchdog timer.
unmapped, finished = Gtk.Window(), []
motion.animate(unmapped, 'x', 50, 'popup.open', lambda v: None, start=0, done=lambda: finished.append(1))
assert pump(lambda: bool(finished)) and idle()
unmapped.destroy()

# Destroying a surface mid-animation: no more callbacks, no sources, no reference kept.
win, seen = window(), []
motion.animate(win, 'x', 500, 'gesture.settle', seen.append, start=0, done=lambda: seen.append('done'))
motion.animate(win, 'opacity', 0.5, 'popup.open', win.set_opacity, start=1.0)
pump(seconds=0.05)
win.destroy()
count = len(seen)
assert idle() and not driver._watched
pump(seconds=0.3)
assert len(seen) == count and 'done' not in seen
ghost = weakref.ref(win)
del win
for _ in range(3):
    gc.collect()
    pump(seconds=0.02)
assert ghost() is None, 'destroyed window is still referenced'

# Destroying the leading window leaves another surface's animation running.
first, second, finished = window(), window(), []
motion.animate(first, 'x', 10, 'gesture.settle', lambda v: None, start=0)
motion.animate(second, 'x', 10, 'gesture.settle', lambda v: None, start=0, done=lambda: finished.append(1))
first.destroy()
assert pump(lambda: bool(finished), 2.0) and idle()
second.destroy()

# Resize during an animation: the new destination is reached.
win, values = window(), []
motion.animate(win, 'x', 100, 'gesture.settle', values.append, start=0)
pump(seconds=0.04)
win.resize(400, 300)
assert driver.retarget(win, 'x', 300)
assert pump(lambda: not driver.running(win, 'x'), 2.0) and values[-1] == 300 and idle()
win.destroy()

# A done callback that destroys its own window (popup dismissal).
win = window()
ghost = weakref.ref(win)
motion.fade(win, 0.0, 'popup.close', start=1.0, done=win.destroy)
del win
assert pump(lambda: driver.scheduler.active == 0) and idle() and not driver._watched
assert driver.scheduler.inspector.errors == 0

# Settings and software rendering decide the mode, without restarting.
conf = pathlib.Path(os.environ['XDG_CONFIG_HOME']) / 'meowos'
conf.mkdir(exist_ok=True)
policy = motion.Policy(str(conf))
assert policy() == FULL
(conf / 'settings.json').write_text(json.dumps({'reduced_motion': True}))
assert policy() == REDUCED
(conf / 'settings.json').write_text(json.dumps({'animations': False}))
assert policy() == OFF
(conf / 'settings.json').write_text('[]')
(conf / 'software-render').write_text('1\n')
assert policy() == OFF
win, values = window(), []
assert motion.animate(win, 'x', 5, 'popup.open', values.append, start=0) is None
assert values == [5] and idle() and not driver._watched
(conf / 'software-render').write_text('0\n')

# Control Center slider follows through the shared engine.
slider = VectorSlider('volume', 'Volume', '#7766ff', '#ffffff')
win = Gtk.Window()
win.add(slider)
win.resize(300, 40)
win.show_all()
pump(slider.get_mapped)
slider.set_value(80)
assert slider.moving
assert pump(lambda: not slider.moving, 2.0) and slider.shown == 80 and idle()
slider.set_value(10)
pump(seconds=0.03)
win.destroy()
assert idle()
driver.shutdown()
assert driver.sources == 0 and driver.scheduler.inspector.errors == 0
print('PASS: motion GTK driver')
