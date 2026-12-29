"""The Meow OS motion scheduler. Deterministic and delta-time based; no GTK in this file.

A driver (meowos_motion_gtk) feeds it timestamps. Everything else follows from those numbers, so
tests can replay any frame rate, hitch or interruption exactly.
"""
import sys
import time
from collections import Counter, deque

from meowos_curves import hermite
from meowos_tokens import CHROME, SPRINGS, SURFACE, token as lookup

MAX_DT = 1 / 30                      # a hitch advances motion by at most this much
FULL, REDUCED, OFF = 'full', 'reduced', 'off'
REDUCED_FADE = 0.08                  # seconds

# Compositor-only by default: these cost no relayout and no shader.
COMPOSITOR = ('opacity', 'x', 'y', 'scale')
# Settle thresholds (distance, speed per second) for springs, by property unit.
REST = {'opacity': (0.004, 0.05), 'scale': (0.001, 0.01)}
REST_PX = (0.4, 4.0)


class FrameClock:
    """Turns timestamps (seconds, monotonic) into clamped frame steps."""

    def __init__(self, max_dt=MAX_DT):
        self.max_dt = max_dt
        self.last = None

    def reset(self):
        self.last = None

    def step(self, now):
        """(dt to animate with, real interval). The first frame after idle moves nothing."""
        if self.last is None:
            self.last = now
            return 0.0, 0.0
        interval = max(0.0, now - self.last)
        self.last = max(self.last, now)
        return min(interval, self.max_dt), interval


class Governor:
    """Watches real frame intervals and lowers the motion level when they run late.

    0: everything. 1: decorative motion is skipped. 2: app-surface motion is skipped too and
    timed chrome motion runs twice as fast. It never touches the compositor's blur or shadows.
    """
    LATE, ON_TIME = 1.5, 1.15       # multiples of the frame budget
    DOWN_AFTER, UP_AFTER = 8, 60    # frames in a row

    def __init__(self, budget=1 / 60):
        self.budget = budget
        self.level = 0
        self._late = self._good = 0

    def observe(self, interval, budget=None):
        if interval <= 0:
            return self.level
        budget = budget or self.budget
        if interval > budget * self.LATE:
            self._late, self._good = self._late + 1, 0
        elif interval < budget * self.ON_TIME:
            self._late, self._good = 0, self._good + 1
        else:
            self._late = self._good = 0
        if self._late >= self.DOWN_AFTER and self.level < 2:
            self.level, self._late = self.level + 1, 0
        elif self._good >= self.UP_AFTER and self.level > 0:
            self.level, self._good = self.level - 1, 0
        return self.level


class Inspector:
    """Counters for debugging; an optional timeline can be recorded and scrubbed."""

    def __init__(self, keep=2000):
        self.frames = self.dropped = self.deferred = self.errors = 0
        self.settle_ms = {}                      # spring role -> last settle time
        self.timeline = deque(maxlen=keep)       # (time, role, property, value)
        self.recording = False

    def at(self, when):
        """The last recorded value of every (role, property) at time `when`."""
        state = {}
        for stamp, role, prop, value in self.timeline:
            if stamp > when:
                break
            state[(role, prop)] = value
        return state


class Animation:
    __slots__ = ('owner', 'prop', 'token', 'start', 'target', 'value', 'velocity', 'elapsed',
                 'duration', 'spring', 'handoff', 'velocity0', 'update', 'done', 'lane')

    def __init__(self, owner, prop, token, start, target, velocity, duration, update, done, lane):
        self.owner, self.prop, self.token = owner, prop, token
        self.start = self.value = float(start)
        self.target = float(target)
        self.velocity = self.velocity0 = float(velocity)
        self.elapsed = 0.0
        self.duration = duration
        self.spring = SPRINGS[token.spring] if token.spring else None
        self.handoff = bool(velocity) and not self.spring
        self.update, self.done, self.lane = update, done, lane

    def advance(self, dt):
        """Moves by dt seconds; True when it has arrived."""
        self.elapsed += dt
        if self.spring:
            offset, self.velocity = self.spring.solve(self.value - self.target, self.velocity, dt)
            self.value = self.target + offset
            near, slow = REST.get(self.prop, REST_PX)
            arrived = abs(offset) < near and abs(self.velocity) < slow
        elif self.elapsed >= self.duration - 1e-9:
            arrived = True
        elif self.handoff:
            self.value, self.velocity = hermite(self.start, self.velocity0, self.target,
                                                self.duration, self.elapsed)
            return False
        else:
            eased = self.token.curve(self.elapsed / self.duration)
            value = self.start + (self.target - self.start) * eased
            if dt > 0:
                self.velocity = (value - self.value) / dt
            self.value = value
            arrived = False
        if arrived:
            self.value, self.velocity = self.target, 0.0
        return arrived

class Scheduler:
    """One clock, one set of running animations, keyed by (owner, property)."""

    def __init__(self, budget=1 / 60, timer=time.perf_counter):
        self.clock = FrameClock()
        self.governor = Governor(budget)
        self.inspector = Inspector()
        self.timer = timer
        self.surface_budget = budget / 2     # past this, app-surface updates wait a frame
        self._running = {}                   # (id(owner), prop) -> animation
        self._mode, self._low_power = FULL, False
        self.wake = None                     # called when work appears (set by the driver)

    # -- global policy ---------------------------------------------------------------------
    @property
    def mode(self):
        if self._mode == FULL and self._low_power:
            return REDUCED
        return self._mode

    def set_mode(self, mode=None, low_power=None):
        if mode is not None:
            if mode not in (FULL, REDUCED, OFF):
                raise ValueError(mode)
            self._mode = mode
        if low_power is not None:
            self._low_power = bool(low_power)
        if self.mode != FULL:
            self.finish_all()

    # -- starting, retargeting, stopping ----------------------------------------------------
    @property
    def active(self):
        return len(self._running)

    def get(self, owner, prop):
        return self._running.get((id(owner), prop))

    def animate(self, owner, prop, target, role, update, start=None, velocity=None, done=None,
                lane=None, layout=False, shader=False, paint=False):
        """Animates owner's `prop` to target. update(value) draws it; done() runs on arrival.

        Interrupting a running animation continues from its current value and speed. Properties
        other than COMPOSITOR need layout=True, shader=True or paint=True (a cairo redraw), to keep
        the cost visible.
        """
        if prop not in COMPOSITOR and not (layout or shader or paint):
            raise ValueError(f'{prop!r} is not compositor-only: pass layout=True, shader=True or paint=True')
        chosen = lookup(role)
        key = (id(owner), prop)
        old = self._running.pop(key, None)
        if old is not None:
            start = old.value if start is None else start
            velocity = old.velocity if velocity is None else velocity
        if start is None:
            raise ValueError('a new animation needs a start value')
        lane = chosen.lane if lane is None else lane
        duration = chosen.duration_ms / 1000
        mode, level = self.mode, self.governor.level
        jump = mode == OFF or (level >= 1 and chosen.decorative) or (level >= 2 and lane == SURFACE)
        if mode == REDUCED:
            if prop == 'opacity' and chosen.reduced == 'fade':
                duration = min(duration, REDUCED_FADE)
            else:
                jump = True
        elif level >= 2:
            duration /= 2
        animation = Animation(owner, prop, chosen, start, target, velocity or 0.0, duration,
                               update, done, lane)
        if mode == REDUCED:
            animation.spring, animation.handoff = None, False
        if jump or (animation.value == animation.target and not animation.velocity):
            animation.value = animation.target
            self._call(update, animation.target)
            self._call(done)
            return None
        self._running[key] = animation
        self._call(update, animation.value)
        if self.wake:
            self.wake()
        return animation

    def retarget(self, owner, prop, target):
        """Moves the destination of a running animation, keeping position and speed."""
        animation = self.get(owner, prop)
        if animation is None:
            return False
        if target != animation.target:
            animation.target = float(target)
            if not animation.spring:
                animation.duration = max(animation.duration - animation.elapsed, 1 / 60)
                animation.start, animation.elapsed = animation.value, 0.0
                animation.handoff = True
                animation.velocity0 = animation.velocity
        return True

    def cancel(self, owner, prop):
        """Stops where it is; neither callback runs."""
        return self._running.pop((id(owner), prop), None) is not None

    def cancel_owner(self, owner):
        """Teardown: forgets every animation of a destroyed surface and drops its callbacks."""
        keys = [key for key in self._running if key[0] == id(owner)]
        for key in keys:
            del self._running[key]
        return len(keys)

    def owns(self, owner):
        return any(key[0] == id(owner) for key in self._running)

    def owners(self):
        return [animation.owner for animation in self._running.values()]

    def finish(self, key):
        animation = self._running.pop(key, None)
        if animation is None:
            return
        animation.value, animation.velocity = animation.target, 0.0
        self._call(animation.update, animation.target)
        self._call(animation.done)

    def finish_all(self):
        for key in list(self._running):
            self.finish(key)

    # -- the frame ---------------------------------------------------------------------------
    def tick(self, now, cadence=0.0):
        """Advances everything to `now` (seconds). Returns True while work remains.

        `cadence` is the step of a source slower than the screen (a fallback timer), so that its
        own pace is not mistaken for late frames.
        """
        dt, interval = self.clock.step(now)
        inspector = self.inspector
        if interval:
            inspector.frames += 1
            budget = max(self.governor.budget, cadence)
            inspector.dropped += max(0, round(interval / budget) - 1)
            self.governor.observe(interval, budget)
        began = self.timer()
        if not self._running:
            self.clock.reset()                # idle: the next start must not see a huge step
            return False
        items = (tuple(self._running.items()) if len(self._running) == 1
                 else sorted(self._running.items(), key=lambda item: item[1].lane))
        for key, animation in items:
            if self._running.get(key) is not animation:
                continue                      # an earlier callback replaced or removed it
            arrived = animation.advance(dt)
            if arrived:
                del self._running[key]
                if animation.spring:
                    inspector.settle_ms[animation.token.role] = round(animation.elapsed * 1000, 1)
            elif animation.lane == SURFACE and self.timer() - began > self.surface_budget:
                inspector.deferred += 1       # time still passes; only the drawing is skipped
                continue
            if inspector.recording:
                inspector.timeline.append((now, animation.token.role, animation.prop, animation.value))
            if not self._call(animation.update, animation.value):
                if self._running.get(key) is animation:
                    self._running.pop(key, None)
            elif arrived:
                self._call(animation.done)
        if not self._running:
            self.clock.reset()                # idle: the next start must not see a huge step
        return bool(self._running)

    def _call(self, callback, *args):
        if callback is None:
            return True
        try:
            callback(*args)
            return True
        except Exception as error:            # one broken surface must not stop all motion
            self.inspector.errors += 1
            print(f'meowos-motion: {type(error).__name__}: {error}', file=sys.stderr)
            return False

    def snapshot(self):
        inspector = self.inspector
        return {'mode': self.mode, 'level': self.governor.level, 'active': self.active,
                'roles': dict(Counter(a.token.role for a in self._running.values())),
                'lanes': {'chrome': sum(a.lane == CHROME for a in self._running.values()),
                          'surface': sum(a.lane == SURFACE for a in self._running.values())},
                'frames': inspector.frames, 'dropped': inspector.dropped,
                'deferred': inspector.deferred, 'errors': inspector.errors,
                'settle_ms': dict(inspector.settle_ms)}


class VelocityTracker:
    """Speed of a finger or pointer over the last moments of a drag, for the release."""
    WINDOW = 0.1

    def __init__(self):
        self.samples = deque(maxlen=16)

    def add(self, now, value):
        self.samples.append((now, value))

    def velocity(self, now):
        recent = [(t, v) for t, v in self.samples if now - t <= self.WINDOW]
        if len(recent) < 2 or recent[-1][0] <= recent[0][0]:
            return 0.0                        # the pointer rested before the release
        return (recent[-1][1] - recent[0][1]) / (recent[-1][0] - recent[0][0])
