"""Pure geometry helpers for the Meow OS edge Snap Assist overlay."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    @property
    def right(self):
        return self.x + self.width

    @property
    def bottom(self):
        return self.y + self.height


ZONES = ("left", "right", "maximize", "top-left", "top-right", "bottom-left", "bottom-right")


def zone_at(x, y, area, edge=22, corner=None):
    """Return the snap zone for a global logical pointer position."""
    if area.width <= 0 or area.height <= 0:
        return None
    edge = max(1, int(edge))
    # Like Windows, a corner reaches further along the edge than the edge zone is deep.
    corner = max(edge, min(100, area.height // 6) if corner is None else int(corner))
    left = x <= area.x + edge
    right = x >= area.right - edge - 1
    top = y <= area.y + edge
    bottom = y >= area.bottom - edge - 1

    near_top, near_bottom = y <= area.y + corner, y >= area.bottom - corner - 1
    near_left, near_right = x <= area.x + corner, x >= area.right - corner - 1
    if (top and near_left) or (left and near_top):
        return "top-left"
    if (top and near_right) or (right and near_top):
        return "top-right"
    if (bottom and near_left) or (left and near_bottom):
        return "bottom-left"
    if (bottom and near_right) or (right and near_bottom):
        return "bottom-right"
    if top:
        return "maximize"
    if left:
        return "left"
    if right:
        return "right"
    return None


# The zone that fills the space next to a freshly snapped window.
PARTNER = {"left": "right", "right": "left", "top-left": "top-right", "top-right": "top-left",
           "bottom-left": "bottom-right", "bottom-right": "bottom-left"}


def client_rect(target, extents, shadows=(0, 0, 0, 0)):
    """What to request so that a window with `extents` (left, right, top, bottom) fills `target`.

    The position is the frame's corner (NorthWest gravity); the size is the client's.
    Apps that draw their own titlebar include an invisible shadow (`shadows`, same order, from
    _GTK_FRAME_EXTENTS) in their size: grow by it so the visible window fills the target.
    """
    sl, sr, st, sb = shadows
    target = Rect(target.x - sl, target.y - st, target.width + sl + sr, target.height + st + sb)
    left, right, top, bottom = extents
    return Rect(target.x, target.y, max(1, target.width - left - right), max(1, target.height - top - bottom))


def rect_for_zone(zone, area):
    """Return a deterministic integer target rectangle, including odd-pixel remainders."""
    if zone not in ZONES:
        raise ValueError(f"unknown snap zone: {zone}")
    if area.width <= 0 or area.height <= 0:
        raise ValueError("work area must have positive dimensions")
    half_w = area.width // 2
    right_w = area.width - half_w
    half_h = area.height // 2
    bottom_h = area.height - half_h

    if zone == "maximize":
        return Rect(area.x, area.y, area.width, area.height)
    if zone == "left":
        return Rect(area.x, area.y, half_w, area.height)
    if zone == "right":
        return Rect(area.x + half_w, area.y, right_w, area.height)
    if zone == "top-left":
        return Rect(area.x, area.y, half_w, half_h)
    if zone == "top-right":
        return Rect(area.x + half_w, area.y, right_w, half_h)
    if zone == "bottom-left":
        return Rect(area.x, area.y + half_h, half_w, bottom_h)
    return Rect(area.x + half_w, area.y + half_h, right_w, bottom_h)


# Super+arrow, as on Windows 11. Each table maps the current zone (None: floating) to the next one.
KEYS = {
    "left": {"right": "restore", "top-right": "top-left", "bottom-right": "bottom-left",
             "top-left": "top-left", "bottom-left": "bottom-left"},
    "right": {"left": "restore", "top-left": "top-right", "bottom-left": "bottom-right",
              "top-right": "top-right", "bottom-right": "bottom-right"},
    "up": {None: "maximize", "maximize": "maximize", "left": "top-left", "right": "top-right",
           "bottom-left": "left", "bottom-right": "right", "top-left": "maximize", "top-right": "maximize"},
    "down": {None: "minimize", "maximize": "restore", "left": "bottom-left", "right": "bottom-right",
             "top-left": "left", "top-right": "right", "bottom-left": "minimize", "bottom-right": "minimize"},
}


def next_zone(zone, key):
    """What Super+`key` does to a window in `zone`: a zone, "restore" or "minimize"."""
    return KEYS[key].get(zone, key if key in ("left", "right") else None)
