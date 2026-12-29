"""Motion tokens: every duration, curve and spring in Meow OS is defined here, by OS role.

The shell runs them through meowos_motion; desktop/animations/generate_motion.py writes the
window-manager ones into picom.conf. Change a value here, run the generator, done.
Style: macOS-like. Unhurried, long soft landings; only window opening springs a little.
"""
from dataclasses import dataclass

from meowos_curves import CubicBezier, Spring, Steps, linear

CHROME, SURFACE = 0, 1                       # scheduler lanes: lower runs first

OUT = CubicBezier(0.22, 1.0, 0.36, 1.0)      # arrive: quick start, soft landing
IN = CubicBezier(0.4, 0.0, 1.0, 1.0)         # leave: accelerate away
TRAVEL = CubicBezier(0.28, 0.0, 0.22, 1.0)   # minimise / restore across the screen
SMOOTH = CubicBezier(0.4, 0.0, 0.6, 1.0)     # cross-fades
SPRINGY = CubicBezier(0.3, 1.25, 0.4, 1.0)  # window open: a light overshoot, like a spring
BLINK = Steps(3)                             # crisp stepped state changes

SPRINGS = {
    'snap': Spring(stiffness=900, damping=57),     # selection highlights
    'glide': Spring(stiffness=420, damping=41),    # anything a pointer can drag
}


@dataclass(frozen=True)
class Token:
    role: str
    duration_ms: int
    curve: object = OUT
    spring: str = None             # a SPRINGS name; the scheduler then ignores duration and curve
    reduced: str = 'none'          # reduced motion: 'none' (jump) or 'fade' (short opacity only)
    lane: int = CHROME
    decorative: bool = False       # first to be dropped when frames run late


def _tokens(*items):
    return {token.role: token for token in items}


TOKENS = _tokens(
    # Windows: drawn by picom (generate_motion.py).
    Token('window.open', 240, SPRINGY, reduced='fade', lane=SURFACE),
    Token('window.close', 160, IN, reduced='fade', lane=SURFACE),
    Token('window.minimize', 360, TRAVEL, lane=SURFACE),
    Token('window.restore', 320, OUT, lane=SURFACE),
    Token('menu.open', 140, OUT, reduced='fade'),
    Token('menu.close', 120, IN, reduced='fade'),
    Token('toast.enter', 220, OUT, reduced='fade'),
    Token('toast.exit', 160, IN, reduced='fade'),
    # Shell surfaces: drawn through meowos_motion.
    Token('popup.open', 220, OUT, reduced='fade'),
    Token('popup.close', 140, IN, reduced='fade'),
    Token('panel.open', 160, OUT, reduced='fade'),
    Token('panel.close', 120, IN, reduced='fade'),
    Token('switcher.reveal', 90, linear, reduced='fade'),
    Token('focus.shift', 120, OUT, spring='snap'),
    Token('control.follow', 140, OUT, spring='snap'),
    # Reserved: xfwm4 has no workspace slide, so nothing draws this yet.
    Token('workspace.switch', 180, TRAVEL, spring='glide'),
    Token('gesture.settle', 180, OUT, spring='glide'),
    Token('wallpaper.fade', 300, SMOOTH, reduced='fade', lane=SURFACE, decorative=True),
    Token('splash.fade', 160, SMOOTH, reduced='fade'),
    Token('greeter.enter', 160, OUT, reduced='fade'),
    Token('greeter.error', 300, linear),
    Token('page.switch', 160, OUT, reduced='fade', lane=SURFACE),
    Token('reveal', 140, OUT, lane=SURFACE),
    Token('control.press', 60, OUT),
    Token('control.release', 180, OUT),
)


def token(role):
    """Unknown roles are a programming error, not a silent default."""
    return TOKENS[role]


def seconds(role):
    return TOKENS[role].duration_ms / 1000
