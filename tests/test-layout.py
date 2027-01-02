#!/usr/bin/env python3
"""Pure checks for responsive startup sizing across monitor sizes."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop/lib'))
from meowos_layout import fit_window_size, is_compact_layout, sidebar_width  # noqa: E402


class Area:
    def __init__(self, width, height):
        self.width, self.height = width, height


class Screen:
    def __init__(self, width, height):
        self.area = Area(width, height)

    def get_n_monitors(self):
        return 1

    def get_primary_monitor(self):
        return 0

    def get_monitor_workarea(self, _monitor):
        return self.area


class MultiScreen:
    def __init__(self, areas, primary=0):
        self.areas = [Area(w, h) for w, h in areas]
        self.primary = primary

    def get_n_monitors(self):
        return len(self.areas)

    def get_primary_monitor(self):
        return self.primary

    def get_monitor_workarea(self, monitor):
        return self.areas[monitor]


assert fit_window_size(Screen(1920, 1080), 960, 640) == (960, 640)
assert fit_window_size(Screen(800, 600), 960, 640) == (768, 560)
assert fit_window_size(Screen(640, 480), 960, 640) == (608, 440)
assert fit_window_size(Screen(320, 240), 960, 640) == (288, 200)
assert fit_window_size(None, 960, 640) == (960, 640)
dual = MultiScreen([(1920, 1080), (800, 600)], primary=0)
assert fit_window_size(dual, 960, 640) == (960, 640)
assert fit_window_size(dual, 960, 640, monitor=1) == (768, 560)
assert is_compact_layout(288)
assert is_compact_layout(608)
assert not is_compact_layout(620)
assert not is_compact_layout(820)
assert 64 <= sidebar_width(288) <= 80
assert 64 <= sidebar_width(608) <= 80
assert 128 <= sidebar_width(820) <= 208

print('responsive window layout: PASS')
