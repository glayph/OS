"""Drives the motion scheduler from GTK 3: one frame source per process, none while idle.

While a surface is on screen its frame clock (vsync) leads; a watchdog timer takes over if that
window stops drawing. Owners that are widgets are forgotten when they are destroyed.
"""
import json
import os
import signal
import sys

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk  # noqa: E402

from meowos_motion import FULL, OFF, REDUCED, Scheduler  # noqa: E402

FRAME_MS = 16
WATCHDOG_MS = 70          # one-shot watchdog while a frame clock leads
LOW_EFFECTS_BACKOFF_S = (30, 60, 120, 300)  # exponential backoff before retrying full effects
LOW_EFFECTS_S = LOW_EFFECTS_BACKOFF_S[0]
STALL_US = 50000          # no frame for this long: the watchdog steps instead


def config_dir():
    return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'meowos')


class Policy:
    """Animations setting, reduced motion and software rendering, re-read only when changed."""

    def __init__(self, directory=None):
        self.directory = directory or config_dir()
        self._stamp = self._mode = None

    def __call__(self):
        paths = [os.path.join(self.directory, name) for name in ('settings.json', 'software-render')]
        stamp = []
        for path in paths:
            try:
                status = os.stat(path)
                stamp.append((status.st_mtime_ns, status.st_size))
            except OSError:
                stamp.append(None)
        if stamp != self._stamp:
            self._stamp, self._mode = stamp, self._read(*paths)
        return self._mode

    @staticmethod
    def _read(settings_path, render_path):
        try:
            with open(settings_path, encoding='utf-8') as handle:
                settings = json.load(handle)
        except (OSError, ValueError):
            settings = {}
        if not isinstance(settings, dict):
            settings = {}
        try:
            with open(render_path, encoding='utf-8') as handle:
                software = handle.read().strip() == '1'
        except OSError:
            software = False
        if settings.get('animations') is False or software:
            return OFF                    # the processor would draw every frame
        return REDUCED if settings.get('reduced_motion') is True else FULL


class Driver:
    def __init__(self, scheduler=None, policy=None):
        self.scheduler = scheduler or Scheduler()
        self.policy = policy or Policy()
        self.scheduler.wake = self._arm
        self._watched = {}                # id(widget) -> (widget, destroy handler)
        self._leader = None
        self._tick = self._timer = self._timer_ms = 0
        self._last = 0
        self.on_low_effects = None        # called with True/False when frames stay late / recover
        self._low = False
        self._low_timer = 0
        self._low_backoff_idx = 0

    # -- public ------------------------------------------------------------------------------
    def animate(self, owner, prop, target, role, update, **options):
        mode = self.policy()
        if mode != self.scheduler._mode:
            self.scheduler.set_mode(mode)
        if isinstance(owner, Gtk.Widget) and id(owner) not in self._watched:
            self._watched[id(owner)] = (owner, owner.connect('destroy', self._destroyed))
        animation = self.scheduler.animate(owner, prop, target, role, update, **options)
        if animation is None:
            self._release_idle()
        return animation

    def retarget(self, owner, prop, target):
        return self.scheduler.retarget(owner, prop, target)

    def cancel(self, owner, prop=None):
        if prop is None:
            self.scheduler.cancel_owner(owner)
        else:
            self.scheduler.cancel(owner, prop)
        self._release_idle()

    def running(self, owner, prop):
        return self.scheduler.get(owner, prop) is not None

    def shutdown(self):
        """Removes every source and handler."""
        if self._low:
            self._set_low(False)
        for animation_owner in self.scheduler.owners():
            self.scheduler.cancel_owner(animation_owner)
        self._stop()
        self._release_idle()

    @property
    def sources(self):
        """How many GLib sources and tick callbacks are live (0 when idle)."""
        return bool(self._tick) + bool(self._timer)

    # -- internals ----------------------------------------------------------------------------
    def _destroyed(self, widget):
        if widget is self._leader:
            self._leader, self._tick = None, 0       # GTK drops its tick callbacks itself
        self.scheduler.cancel_owner(widget)
        self._watched.pop(id(widget), None)
        if not self.scheduler.active:
            self._stop()

    def _release_idle(self):
        if not self.scheduler.active:
            self._stop()                  # first: an idle driver has no leader to keep watched
        for key, (widget, handler) in list(self._watched.items()):
            if not self.scheduler.owns(widget) and widget is not self._leader:
                del self._watched[key]
                if widget.handler_is_connected(handler):
                    widget.disconnect(handler)

    def _mapped_owner(self):
        for owner in self.scheduler.owners():
            if isinstance(owner, Gtk.Widget) and owner.get_mapped():
                return owner
        return None

    def _lead(self):
        leader = self._mapped_owner()
        if leader is None:
            return
        clock = leader.get_frame_clock()
        if clock is not None:
            interval = clock.get_refresh_info(clock.get_frame_time())[0]
            if 1000 <= interval <= 50000:
                budget = interval / 1e6
                self.scheduler.governor.budget = budget
                self.scheduler.surface_budget = budget / 2
        self._leader = leader
        self._tick = leader.add_tick_callback(self._on_frame)

    def _drop_leader(self):
        if self._leader is not None and self._tick:
            self._leader.remove_tick_callback(self._tick)
        self._leader, self._tick = None, 0

    def _arm(self):
        if not self._tick:
            self._lead()
        if not self._timer:
            self._last = GLib.get_monotonic_time()
            self._timer_ms = WATCHDOG_MS if self._tick else FRAME_MS
            self._timer = GLib.timeout_add(self._timer_ms, self._on_timer)

    def _stop(self):
        self._drop_leader()
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        self._timer_ms = 0
        self.scheduler.clock.reset()

    def _step(self, stamp_us, cadence=0.0):
        self._last = GLib.get_monotonic_time()
        more = self.scheduler.tick(stamp_us / 1e6, cadence)
        self._release_idle()
        if self.scheduler.governor.level >= 2 and not self._low:
            self._set_low(True)
        elif self.scheduler.governor.level == 0 and self._low:
            self._set_low(False)
        return more

    def _set_low(self, low, from_timer=False):
        self._low = low
        if self._low_timer:
            GLib.source_remove(self._low_timer)
            self._low_timer = 0
        if low:                           # frames are only measured while something moves
            delay = LOW_EFFECTS_BACKOFF_S[min(self._low_backoff_idx, len(LOW_EFFECTS_BACKOFF_S) - 1)]
            self._low_backoff_idx = min(self._low_backoff_idx + 1, len(LOW_EFFECTS_BACKOFF_S) - 1)
            self._low_timer = GLib.timeout_add_seconds(delay, self._restore_effects)
        elif not from_timer:
            self._low_backoff_idx = 0
        if self.on_low_effects:
            self.on_low_effects(low)

    def _restore_effects(self):
        self._low_timer = 0
        self.scheduler.governor.level = 0
        self._set_low(False, from_timer=True)
        return False

    def _on_frame(self, widget, clock):
        if widget is not self._leader:
            return False
        if not self._step(clock.get_frame_time()) or not widget.get_mapped():
            self._leader, self._tick = None, 0       # returning False removes this callback
            return False
        return True

    def _on_timer(self):
        now = GLib.get_monotonic_time()
        if self._tick and now - self._last < STALL_US:
            return True                              # frame clock is active; keep watchdog alive without churn
        if self._tick:
            self._drop_leader()
        timer = self._timer
        more = self._step(now, (self._timer_ms or FRAME_MS) / 1000)
        if not more or self._timer != timer:         # stopped, possibly restarted by a callback
            return False
        if not self._tick:
            self._lead()
        delay = WATCHDOG_MS if self._tick else FRAME_MS
        if delay != self._timer_ms:
            self._timer_ms = delay
            self._timer = GLib.timeout_add(delay, self._on_timer)
            return False
        return True


_driver = None


def driver():
    """The process-wide driver."""
    global _driver
    if _driver is None:
        _driver = Driver()
        if os.environ.get('MEOWOS_MOTION_DEBUG'):
            _driver.scheduler.inspector.recording = True
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR2, _dump)
    return _driver


def _dump():
    print('meowos-motion:', json.dumps(_driver.scheduler.snapshot()), file=sys.stderr, flush=True)
    return True


def animate(owner, prop, target, role, update, **options):
    return driver().animate(owner, prop, target, role, update, **options)


def fade(window, target, role, start=None, done=None):
    """Window opacity: the compositor does the blending."""
    if start is None:
        start = window.get_opacity()
    window.set_opacity(start)
    return animate(window, 'opacity', target, role, window.set_opacity, start=start, done=done)
