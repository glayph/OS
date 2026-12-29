#!/usr/bin/env python3
"""Control center tile layout: which quick settings show, in what order, how wide. No GTK here."""
from __future__ import annotations

COLUMNS = 4
# id: (title, symbolic icon, default width in columns)
CATALOG = {
    'wifi': ('Wi-Fi', 'network-wireless-symbolic', 2),
    'bluetooth': ('Bluetooth', 'bluetooth-active-symbolic', 2),
    'focus': ('Focus', 'notifications-disabled-symbolic', 2),
    'dark': ('Dark mode', 'weather-clear-night-symbolic', 2),
    'night': ('Night light', 'weather-clear-symbolic', 1),
    'mute': ('Mute', 'audio-volume-muted-symbolic', 1),
    'mic': ('Mic off', 'microphone-sensitivity-muted-symbolic', 1),
    'awake': ('Keep awake', 'view-reveal-symbolic', 1),
    'airplane': ('Airplane', 'airplane-mode-symbolic', 2),
    'screenshot': ('Screenshot', 'camera-photo-symbolic', 2),
    'performance': ('Power mode', 'preferences-system-symbolic', 2),
    'tasks': ('Tasks', 'view-list-symbolic', 1),
    'wallpaper': ('Wallpaper', 'image-x-generic-symbolic', 1),
}
DEFAULT = [[name, CATALOG[name][2]] for name in (
    'wifi', 'bluetooth', 'focus', 'dark', 'night', 'mute', 'mic', 'awake', 'screenshot', 'performance')]


def clean(value):
    """A stored or imported layout: known tiles only, each once, one or two columns wide."""
    if not isinstance(value, list):
        return None
    result, seen = [], set()
    for item in value:
        if (isinstance(item, (list, tuple)) and len(item) == 2 and isinstance(item[0], str)
                and item[0] in CATALOG and item[0] not in seen
                and not isinstance(item[1], bool) and item[1] in (1, 2)):
            seen.add(item[0])
            result.append([item[0], int(item[1])])
    return result


def _index(layout, name):
    return next((i for i, item in enumerate(layout) if item[0] == name), None)


def move(layout, name, to):
    """Put a tile at position `to`, clamped to the list."""
    result = [list(item) for item in layout]
    at = _index(result, name)
    if at is not None:
        item = result.pop(at)
        result.insert(max(0, min(to, len(result))), item)
    return result


def position(layout, name):
    return _index(layout, name)


def resize(layout, name):
    return [[key, 3 - span if key == name else span] for key, span in layout]


def remove(layout, name):
    return [list(item) for item in layout if item[0] != name]


def add(layout, name):
    result = [list(item) for item in layout]
    if name in CATALOG and _index(result, name) is None:
        result.append([name, CATALOG[name][2]])
    return result


def pack(layout, columns=COLUMNS):
    """[(id, column, row, span)], filling rows left to right without splitting a tile."""
    placed, column, row = [], 0, 0
    for name, span in layout:
        if column + span > columns:
            column, row = 0, row + 1
        placed.append((name, column, row, span))
        column += span
    return placed
