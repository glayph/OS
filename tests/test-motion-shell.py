#!/usr/bin/env python3
"""Shell features built on the motion engine: low-effects signal, desktop slide wiring, icon frames."""
import os
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop/lib'))
os.environ['XDG_CONFIG_HOME'] = tempfile.mkdtemp()
import gi                                                       # noqa: E402
gi.require_version('Gtk', '3.0')
from gi.repository import GLib                                  # noqa: E402
import meowos_motion_gtk as motion                              # noqa: E402

# Late frames switch low effects on once; recovery (or the retry timer) switches it off.
driver, seen = motion.Driver(), []
driver.on_low_effects = seen.append
driver.scheduler.governor.level = 2
driver._step(GLib.get_monotonic_time())
driver._step(GLib.get_monotonic_time())
assert seen == [True]
driver.scheduler.governor.level = 0
driver._step(GLib.get_monotonic_time())
assert seen == [True, False] and not driver._low_timer
driver.scheduler.governor.level = 2
driver._step(GLib.get_monotonic_time())
driver._restore_effects()
assert seen == [True, False, True, False] and driver.scheduler.governor.level == 0
driver.scheduler.governor.level = 2
driver._step(GLib.get_monotonic_time())
driver.shutdown()
assert seen[-1] is False and not driver._low_timer

read = lambda name: (ROOT / name).read_text(encoding='utf-8')
assert '_MEOWOS_LOWFX' in read('desktop/animations/picom.conf') and '_MEOWOS_LOWFX' in read('desktop/shell/meowos-dock')
session = read('desktop/xfce-session/meowos-session')
assert 'meowos-dock --desktop-${side,,}' in session and "'desktop-left', 'desktop-right'" in read('desktop/shell/meowos-dock')
assert 'GLib.timeout_add(16, step)' not in read('desktop/shell/meowos-settings')
print('PASS: motion shell features')
