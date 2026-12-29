"""Easing curves and the spring solver. Pure maths: no GTK, no clock."""
import math


def clamp01(p):
    return 0.0 if p <= 0 else 1.0 if p >= 1 else p


def linear(p):
    return clamp01(p)


class CubicBezier:
    """The CSS / picom cubic-bezier(x1, y1, x2, y2)."""

    def __init__(self, x1, y1, x2, y2):
        if not (0 <= x1 <= 1 and 0 <= x2 <= 1):
            raise ValueError('x1 and x2 must lie in 0..1')
        self.points = (x1, y1, x2, y2)

    @staticmethod
    def _at(a, b, t):
        u = 1 - t
        return 3 * u * u * t * a + 3 * u * t * t * b + t * t * t

    def __call__(self, p):
        p = clamp01(p)
        if p in (0.0, 1.0):
            return p
        x1, y1, x2, y2 = self.points
        low, high = 0.0, 1.0
        t = 0.5
        for _ in range(40):              # bisection: x(t) is monotonic, so this cannot diverge
            t = (low + high) / 2
            x = self._at(x1, x2, t)
            if abs(x - p) < 1e-5:
                break
            if x < p:
                low = t
            else:
                high = t
        return self._at(y1, y2, t)


class Steps:
    """Hard steps, for crisp retro state changes (CSS steps(n, end))."""

    def __init__(self, count):
        if count < 1:
            raise ValueError('steps need at least one step')
        self.count = count

    def __call__(self, p):
        p = clamp01(p)
        return 1.0 if p >= 1 else math.floor(p * self.count) / self.count


class Spring:
    """A damped spring, solved exactly, so the result does not depend on the frame rate."""

    def __init__(self, stiffness, damping, mass=1.0):
        if stiffness <= 0 or damping <= 0 or mass <= 0:
            raise ValueError('stiffness, damping and mass must be positive')
        self.stiffness, self.damping, self.mass = stiffness, damping, mass
        self.omega = math.sqrt(stiffness / mass)
        self.ratio = damping / (2 * math.sqrt(stiffness * mass))

    def solve(self, offset, velocity, t):
        """(offset from the target, velocity) after t seconds."""
        w, z = self.omega, self.ratio
        if abs(z - 1) < 1e-6:
            b = velocity + w * offset
            decay = math.exp(-w * t)
            return (offset + b * t) * decay, (velocity - w * b * t) * decay
        if z < 1:
            wd = w * math.sqrt(1 - z * z)
            b = (velocity + z * w * offset) / wd
            decay = math.exp(-z * w * t)
            cos, sin = math.cos(wd * t), math.sin(wd * t)
            return (decay * (offset * cos + b * sin),
                    decay * (velocity * cos - (z * w * b + offset * wd) * sin))
        root = w * math.sqrt(z * z - 1)
        r1, r2 = -z * w + root, -z * w - root
        c1 = (velocity - r2 * offset) / (r1 - r2)
        c2 = offset - c1
        e1, e2 = math.exp(r1 * t), math.exp(r2 * t)
        return c1 * e1 + c2 * e2, c1 * r1 * e1 + c2 * r2 * e2


def hermite(start, velocity, target, duration, t):
    """(value, velocity) on a cubic that leaves `start` at `velocity` and lands on `target` at rest.

    Used when a timed animation is interrupted, so that the speed on screen does not jump.
    """
    if duration <= 0 or t >= duration:
        return target, 0.0
    s = max(0.0, t / duration)
    delta = target - start
    m = velocity * duration
    if delta * m > 0:                       # same direction: more than 3x would overshoot
        m = math.copysign(min(abs(m), 3 * abs(delta)), m)
    s2, s3 = s * s, s * s * s
    value = start + delta * (3 * s2 - 2 * s3) + m * (s3 - 2 * s2 + s)
    speed = (delta * (6 * s - 6 * s2) + m * (3 * s2 - 4 * s + 1)) / duration
    return value, speed


def bezier_css(curve):
    """The text picom and GTK CSS both accept."""
    if isinstance(curve, CubicBezier):
        return 'cubic-bezier({:g}, {:g}, {:g}, {:g})'.format(*curve.points)
    if isinstance(curve, Steps):
        return f'steps({curve.count}, end)'
    return 'linear'
