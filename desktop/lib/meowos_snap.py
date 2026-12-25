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


def zone_at(x, y, area, edge=22):
    """Return the snap zone for a global logical pointer position."""
    if area.width <= 0 or area.height <= 0:
        return None
    edge = max(1, int(edge))
    left = x <= area.x + edge
    right = x >= area.right - edge - 1
    top = y <= area.y + edge
    bottom = y >= area.bottom - edge - 1

    if top and left:
        return "top-left"
    if top and right:
        return "top-right"
    if bottom and left:
        return "bottom-left"
    if bottom and right:
        return "bottom-right"
    if top:
        return "maximize"
    if left:
        return "left"
    if right:
        return "right"
    return None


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
