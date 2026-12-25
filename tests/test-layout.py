#!/usr/bin/env python3
"""Pure checks for responsive startup sizing across monitor sizes."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'desktop/lib'))
from meowos_layout import fit_window_size  # noqa: E402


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


assert fit_window_size(Screen(1920, 1080), 960, 640) == (960, 640)
assert fit_window_size(Screen(800, 600), 960, 640) == (768, 560)
assert fit_window_size(Screen(640, 480), 960, 640) == (608, 440)
assert fit_window_size(Screen(320, 240), 960, 640) == (288, 200)
assert fit_window_size(None, 960, 640) == (960, 640)

print('responsive window layout: PASS')
