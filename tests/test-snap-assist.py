#!/usr/bin/env python3
"""Unit tests for Snap Assist edge detection and geometry."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop/lib"))
from meowos_snap import Rect, rect_for_zone, zone_at  # noqa: E402

area = Rect(0, 0, 1000, 800)
cases = [
    ((0, 0), "top-left"),
    ((999, 0), "top-right"),
    ((0, 799), "bottom-left"),
    ((999, 799), "bottom-right"),
    ((500, 0), "maximize"),
    ((0, 400), "left"),
    ((999, 400), "right"),
    ((500, 400), None),
]
for point, expected in cases:
    assert zone_at(*point, area) == expected, (point, zone_at(*point, area), expected)

odd = Rect(-1600, 50, 1001, 701)
assert rect_for_zone("left", odd) == Rect(-1600, 50, 500, 701)
assert rect_for_zone("right", odd) == Rect(-1100, 50, 501, 701)
assert rect_for_zone("top-left", odd) == Rect(-1600, 50, 500, 350)
assert rect_for_zone("top-right", odd) == Rect(-1100, 50, 501, 350)
assert rect_for_zone("bottom-left", odd) == Rect(-1600, 400, 500, 351)
assert rect_for_zone("bottom-right", odd) == Rect(-1100, 400, 501, 351)
assert rect_for_zone("maximize", odd) == odd
assert zone_at(100, 100, Rect(0, 0, 0, 10)) is None
try:
    rect_for_zone("unknown", odd)
except ValueError:
    pass
else:
    raise AssertionError("invalid zones must be rejected")

print("snap assist geometry: PASS")

# The frame is added around the requested client size, so it has to be taken off first.
from meowos_snap import PARTNER, client_rect  # noqa: E402

assert client_rect(Rect(0, 25, 640, 731), (5, 5, 28, 5)) == Rect(0, 25, 630, 698)
assert all(PARTNER[PARTNER[zone]] == zone for zone in PARTNER)
assert zone_at(5, 60, area) == "top-left" and zone_at(995, 740, area) == "bottom-right"
print("snap assist frame and partner zones: PASS")

from meowos_snap import next_zone  # noqa: E402

# A window with its own titlebar: the invisible shadow goes outside the target.
assert client_rect(Rect(640, 25, 640, 731), (0, 0, 0, 0), (26, 26, 23, 29)) == Rect(614, 2, 692, 783)
assert next_zone(None, "left") == "left" and next_zone("left", "up") == "top-left"
assert next_zone("left", "right") == "restore" and next_zone("maximize", "down") == "restore"
assert next_zone(None, "down") == "minimize" and next_zone(None, "up") == "maximize"
print("snap assist shadows and keys: PASS")

# The preview is sized with resize(), which GTK ignores on a non-resizable window.
dock = (pathlib.Path(__file__).resolve().parents[1] / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
snap = dock.split('class SnapAssist:', 1)[1].split('def pointer_state', 1)[0]
assert 'preview.set_resizable(False)' not in snap
