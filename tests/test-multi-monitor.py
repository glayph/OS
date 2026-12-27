#!/usr/bin/env python3
"""Bars are per monitor, and a strut never reserves space across another monitor."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop/lib"))
from meowos_layout import edge_strut  # noqa: E402
from meowos_snap import Rect  # noqa: E402

left, right = Rect(0, 0, 1280, 800), Rect(1280, 0, 1280, 720)
side = [left, right]
assert edge_strut(side, left, 25, "top", 800) == 25
assert edge_strut(side, right, 25, "top", 800) == 25
assert edge_strut(side, left, 44, "bottom", 800) == 44
assert edge_strut(side, right, 44, "bottom", 800) == 124        # 80 px below it plus the dock

upper, lower = Rect(0, 0, 1920, 1080), Rect(0, 1080, 1920, 1080)
stack = [upper, lower]
assert edge_strut(stack, upper, 44, "bottom", 2160) == 0
assert edge_strut(stack, lower, 25, "top", 2160) == 0
assert edge_strut(stack, upper, 25, "top", 2160) == 25
assert edge_strut(stack, lower, 44, "bottom", 2160) == 44

dock = (ROOT / "desktop/shell/meowos-dock").read_text(encoding="utf-8")
assert "class DockBar:" in dock and "def sync_bars(self):" in dock
assert "self.topbar = TopBar(dock, self)" in dock

print("multi-monitor bars and struts: PASS")
