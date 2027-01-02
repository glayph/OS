#!/usr/bin/env python3
"""Source-level regression tests for Settings responsiveness and failure recovery."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
settings = (ROOT / "desktop/shell/meowos-settings").read_text(encoding="utf-8")

power = settings.split("def power_mode_row():", 1)[1].split("\n\ndef power():", 1)[0]
assert "later(power_note" in power
assert "power_note()" not in power
assert "import grp" in settings and "grp.getgrgid(gid)" in settings
assert "run('id', '-nG')" not in settings

apps = settings.split("def apps():", 1)[1].split("\n\nclass UpdatePage", 1)[0]
assert "Gio.AppInfo.get_all()" in apps
assert "later(scan, render, owner=box" in apps
assert "batch_size = 24" in apps
assert "GLib.idle_add(add_batch)" in apps
assert "later(lambda: meowos_apps.owners" in apps

later = settings.split("def later(", 1)[1].split("\n\ndef spawn(", 1)[0]
assert "on_error=None" in later and "on_error(error)" in later
wifi = settings.split("class WifiPanel", 1)[1].split("\ndef network():", 1)[0]
assert "on_error=self.scan_failed" in wifi
assert "def scan_failed(" in wifi
update = settings.split("class UpdatePage", 1)[1].split("\n\nPAGES =", 1)[0]
assert "on_error=failed" in update
assert "self._follow_timer" in update
assert "GLib.source_remove(source)" in update

frames = settings.split("def svg_frames(", 1)[1].split("\ndef play_icon(", 1)[0]
assert "ICON_FRAME_CACHE" in frames
assert "_store_icon_frames(key, frames)" in frames

print("Settings responsiveness/recovery: PASS")

# A window cannot be snapped narrower than its widest page. A Box toolbar on Apps made that 761px,
# so Settings covered the window beside it on a 1280px screen.
assert "toolbar = Gtk.FlowBox(" in apps and "toolbar.pack_start(" not in apps
print("Settings half-screen width: PASS")
