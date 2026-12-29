#!/usr/bin/env python3
"""The motion engine: frame-rate independence, interruption, degradation and teardown."""
import gc
import math
import pathlib
import sys
import weakref

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop/lib'))
from meowos_curves import CubicBezier, Spring, Steps, hermite                      # noqa: E402
from meowos_motion import (FULL, MAX_DT, OFF, REDUCED, FrameClock, Scheduler,      # noqa: E402
                           VelocityTracker)
from meowos_tokens import CHROME, SPRINGS, SURFACE, TOKENS                         # noqa: E402


class Surface:
    def __init__(self):
        self.seen, self.finished = [], 0

    def update(self, value):
        self.seen.append(value)

    def done(self):
        self.finished += 1


def go(scheduler, surface, prop='x', target=100, role='popup.open', **more):
    more.setdefault('start', 0)
    return scheduler.animate(surface, prop, target, role, surface.update, done=surface.done, **more)


def run(scheduler, fps, seconds, start=0.0):
    frames = round(seconds * fps)
    for frame in range(frames + 1):
        scheduler.tick(start + frame / fps)
    return start + frames / fps


# Curves.
for curve in (CubicBezier(0.18, 0.72, 0.24, 1.0), Steps(3)):
    assert curve(0) == 0 and curve(1) == 1 and curve(-1) == 0 and curve(2) == 1
assert Steps(3)(0.5) == 1 / 3

# Springs: exact for any step size, and no visible bounce in any preset.
for preset in list(SPRINGS.values()) + [Spring(100, 5), Spring(100, 40)]:
    once = preset.solve(1.0, 0.0, 0.2)
    offset, speed = 1.0, 0.0
    for _ in range(50):
        offset, speed = preset.solve(offset, speed, 0.004)
    assert math.isclose(offset, once[0], abs_tol=1e-9) and math.isclose(speed, once[1], abs_tol=1e-7)
for name, preset in SPRINGS.items():
    lowest = min(preset.solve(1.0, 0.0, t / 1000)[0] for t in range(1000))
    assert lowest > -0.01, f'{name} overshoots by {-lowest:.3f}'

# Frame clock: the first frame moves nothing, hitches are clamped, time never runs backwards.
clock = FrameClock()
assert clock.step(10.0) == (0.0, 0.0)
assert clock.step(12.0) == (MAX_DT, 2.0)
assert clock.step(11.0) == (0.0, 0.0)

# Delta time: the same moment in time gives the same picture at any frame rate.
for role in ('popup.open', 'focus.shift'):
    values = []
    for fps in (40, 60, 120, 240):          # all above the 30 fps clamp
        scheduler, surface = Scheduler(budget=1 / fps), Surface()
        go(scheduler, surface, role=role)
        run(scheduler, fps, 0.05)
        values.append(surface.seen[-1])
    assert max(values) - min(values) < 1e-6, (role, values)

# Arrival: exact target, done once, nothing left behind.
scheduler, surface = Scheduler(), Surface()
go(scheduler, surface)
run(scheduler, 60, 0.5)
assert surface.seen[-1] == 100 and surface.finished == 1 and scheduler.active == 0
assert scheduler.clock.last is None

# Interruption: position and speed carry over, for springs and for timed curves.
for role in ('popup.open', 'focus.shift'):
    scheduler, surface = Scheduler(), Surface()
    go(scheduler, surface, role=role)
    now = run(scheduler, 60, 0.05)
    before = scheduler.get(surface, 'x')
    value, speed = before.value, before.velocity
    assert speed > 0
    go(scheduler, surface, target=-50, role=role, start=None)
    after = scheduler.get(surface, 'x')
    assert after.value == value and after.velocity == speed, role
    scheduler.tick(now + 0.001)
    assert after.value > value, f'{role}: momentum must carry on briefly before turning'
    run(scheduler, 60, 1.0, now + 0.001)
    assert surface.seen[-1] == -50 and surface.finished == 1, 'the interrupted run never reports done'
    jumps = [abs(b - a) for a, b in zip(surface.seen, surface.seen[1:])]
    assert max(jumps) < 60, (role, max(jumps))

# Hermite handoff keeps the speed and never overshoots when already heading there.
assert math.isclose(hermite(0, 200, 100, 1.0, 1e-6)[1], 200, rel_tol=1e-3)
assert max(hermite(0, 100000, 100, 1.0, t / 100)[0] for t in range(101)) <= 100 + 1e-9

# Resize during an animation: the destination moves, the picture does not jump.
for role in ('popup.open', 'gesture.settle'):
    scheduler, surface = Scheduler(), Surface()
    go(scheduler, surface, role=role)
    now = run(scheduler, 60, 0.05)
    value = surface.seen[-1]
    assert scheduler.retarget(surface, 'x', 300)
    scheduler.tick(now + 1 / 60)
    assert value <= surface.seen[-1] < value + 60, (role, value, surface.seen[-1])
    run(scheduler, 60, 1.0, now + 1 / 60)
    assert surface.seen[-1] == 300 and surface.finished == 1
assert not Scheduler().retarget(Surface(), 'x', 1)

# A drag released mid-fling hands its speed to the spring.
tracker = VelocityTracker()
for step in range(6):
    tracker.add(step * 0.016, step * 16.0)
assert math.isclose(tracker.velocity(0.08), 1000, rel_tol=0.01)
assert tracker.velocity(1.0) == 0, 'a rested pointer has no fling'
scheduler, surface = Scheduler(), Surface()
go(scheduler, surface, start=80, target=80, role='gesture.settle', velocity=tracker.velocity(0.08))
run(scheduler, 60, 1.0)
assert max(surface.seen) > 90 and surface.seen[-1] == 80

# A two second hitch advances one clamped step, so nothing tunnels past its path.
scheduler, surface = Scheduler(), Surface()
go(scheduler, surface)
scheduler.tick(0)
scheduler.tick(2.0)
assert surface.finished == 0 and 0 < surface.seen[-1] < 100
assert scheduler.inspector.dropped > 100

# Sustained low frame rate: the governor steps down, then recovers.
scheduler = Scheduler()
now = 0.0
for _ in range(40):
    now += 0.1
    scheduler.governor.observe(0.1)
assert scheduler.governor.level == 2
app, chrome, extra = Surface(), Surface(), Surface()
go(scheduler, app, role='page.switch')
assert app.finished == 1, 'app surfaces jump at level 2'
go(scheduler, extra, prop='opacity', target=1, role='wallpaper.fade')
assert extra.finished == 1, 'decorative motion is skipped'
assert go(scheduler, chrome).duration == TOKENS['popup.open'].duration_ms / 2000
for _ in range(200):
    scheduler.governor.observe(1 / 60)
assert scheduler.governor.level == 0
# A 30 Hz screen is not "late" when the budget says so.
slow = Scheduler(budget=1 / 30)
for _ in range(100):
    slow.governor.observe(1 / 30)
assert slow.governor.level == 0

# A 16 ms fallback timer on a 144 Hz screen is not late either.
fast = Scheduler(budget=1 / 144)
now = 0.0
for _ in range(6):
    go(fast, Surface())
    while fast.active:
        fast.tick(now, cadence=0.016)
        now += 0.016
assert fast.governor.level == 0 and fast.inspector.dropped == 0

# Lanes: chrome is drawn first; app surfaces wait when the frame is already spent.
order = []
cost = [0.0]
scheduler = Scheduler(timer=lambda: cost[0])
for name, lane in (('app', SURFACE), ('bar', CHROME)):
    def update(value, name=name):
        order.append(name)
        cost[0] += 0.02
    scheduler.animate(name, 'x', 10, 'popup.open', update, start=0, lane=lane)
order.clear()
scheduler.tick(0)
scheduler.tick(1 / 60)
assert order == ['bar', 'bar'] and scheduler.inspector.deferred == 2, order

# Reduced motion, low power and off are global.
for setup in ({'mode': REDUCED}, {'low_power': True}):
    scheduler, moved, faded = Scheduler(), Surface(), Surface()
    scheduler.set_mode(**setup)
    go(scheduler, moved)
    assert moved.seen == [100] and moved.finished == 1
    assert go(scheduler, faded, prop='opacity', target=1).duration <= 0.08
scheduler, surface = Scheduler(), Surface()
go(scheduler, surface)
scheduler.set_mode(OFF)
assert surface.seen[-1] == 100 and surface.finished == 1 and scheduler.active == 0
again = Surface()
assert go(scheduler, again) is None and again.seen == [100]
scheduler.set_mode(FULL)

# Only compositor properties by default.
try:
    go(scheduler, surface, prop='width')
except ValueError:
    pass
else:
    raise AssertionError('layout properties need an explicit opt-in')
assert go(scheduler, surface, prop='width', layout=True) is not None

# Teardown: no callback after cancel, no reference kept.
scheduler, surface = Scheduler(), Surface()
go(scheduler, surface)
go(scheduler, surface, prop='opacity', target=1)
assert scheduler.cancel_owner(surface) == 2 and scheduler.active == 0
count = len(surface.seen)
run(scheduler, 60, 0.3)
assert len(surface.seen) == count and surface.finished == 0
ghost = weakref.ref(surface)
del surface
gc.collect()
assert ghost() is None, 'the scheduler leaked a destroyed surface'


# A callback may cancel others mid-frame, and one that raises is dropped, not fatal.
def boom(value):
    if value:
        raise RuntimeError('broken surface')


scheduler, fine = Scheduler(), Surface()
scheduler.animate('bad', 'x', 10, 'popup.open', boom, start=0)
go(scheduler, fine)
run(scheduler, 60, 0.5)
assert scheduler.inspector.errors == 1 and fine.finished == 1 and scheduler.active == 0
scheduler, second = Scheduler(), Surface()
scheduler.animate('a', 'x', 10, 'popup.open', lambda v: v and scheduler.cancel_owner(second), start=0)
go(scheduler, second)
run(scheduler, 60, 0.5)
assert second.finished == 0 and scheduler.active == 0

# Inspector: settle time and a scrubbable timeline.
scheduler, surface = Scheduler(), Surface()
scheduler.inspector.recording = True
go(scheduler, surface, role='focus.shift')
assert scheduler.snapshot()['roles'] == {'focus.shift': 1}
run(scheduler, 60, 1.0)
assert 50 < scheduler.snapshot()['settle_ms']['focus.shift'] < 500
half = scheduler.inspector.at(0.05)[('focus.shift', 'x')]
assert 0 < half < 100
print('PASS: motion engine')
