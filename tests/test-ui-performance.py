#!/usr/bin/env python3
"""Regression guards for high-cardinality UI, polling and rendering hot paths."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
windows = (ROOT / 'desktop/shell/meowos_windows.py').read_text(encoding='utf-8')
dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
tasks = (ROOT / 'desktop/apps/meowos-tasks').read_text(encoding='utf-8')
theme = (ROOT / 'desktop/themes/meowos-theme').read_text(encoding='utf-8')
profile = (ROOT / 'desktop/animations/meowos-profile').read_text(encoding='utf-8')
settings = (ROOT / 'desktop/shell/meowos-settings').read_text(encoding='utf-8')
publisher = (ROOT / 'desktop/lib/meowos_x11.py').read_text(encoding='utf-8')
common = (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')

# Hover/expose must not trigger repeated full-window readbacks.
assert 'MAX_THUMBNAILS = 32' in windows
assert 'timeout_add_seconds(3, self.tick)' not in windows
assert 'timeout_add(500, self._refresh)' not in windows
assert 'def _refresh(self):' not in windows
assert 'def screenshot(area):' not in windows
preview_show = windows.split('    def show(self, button, ids):', 1)[1].split('    def draw(', 1)[0]
assert 'self.thumbs.grab(' not in preview_show
assert 'self.items = [w for w in self.thumbs.screen.get_windows()' in preview_show
preview_draw = windows.split('    def draw(self, widget, cr):', 1)[1].split('    def index_at(', 1)[0]
assert 'self.thumbs.cache.get(window.get_xid())' in preview_draw
assert 'def windows(self):\n        return self.items' in windows
taskview_open = windows.split('class TaskView:', 1)[1].split('    def current(', 1)[0]
assert 'self.thumbs.grab(' not in taskview_open
assert 'self.refresh_snapshot()' in taskview_open
assert 'workspace_windows = {workspace: [] for workspace in self.workspaces}' in windows

# Dock target updates use one persistent connection and unchanged GTK buttons survive.
assert 'target_publisher.publish(changed)' in dock
assert 'button._meowos_signature = signature' in dock
assert 'button = previous.pop(app_id, None)' in dock
assert 'if layout_changed or maximized_changed or placement_changed:' in dock
assert "self.screen.connect('active-window-changed', self.on_active_window_changed)" in dock
assert 'def on_active_window_changed(self, *_):' in dock
control_center = dock.split('class ControlCenter:', 1)[1].split('class ', 1)[0]
assert "WORKER.submit('control-probe', self.probe)" in control_center
assert "threading.Thread(target=self.probe" not in control_center
assert 'def publish(self, targets):' in publisher
assert 'self.connection.sync()' in publisher
assert 'window.change_property(' in publisher
assert 'meowos_x11.py' in common

# Process enumeration stays off GTK's thread, cannot overlap, and graphs are page-scoped.
process_refresh = tasks.split('    def refresh(self):', 1)[1].split('    def _apply_scan(', 1)[0]
assert 'threading.Thread(target=scan' in process_refresh
assert '_scan_lock.acquire(blocking=False)' in process_refresh
task_tick = tasks.split('    def tick(self):', 1)[1].split('    def message(', 1)[0]
assert 'if visible is self.performance:' in task_tick
assert 'elif visible is self.processes and self.ticks % 3 == 0:' in task_tick
performance_init = tasks.split('class Performance(', 1)[1].split('    def set_compact(', 1)[0]
assert 'self.io = self.counters()' in performance_init
assert 'if w < 2 or h < 2' in tasks
assert 'self.disk_samples' in performance_init and 'self.net_samples' in performance_init

# Dense button surfaces no longer get individual multi-layer shadows/gradients.
assert 'button, .button { background-image: none;' in theme
assert 'button, .button { background-image: linear-gradient' not in theme
assert 'button, .button' in theme and 'box-shadow: none;' in theme

# Automatic smooth mode requires a real hardware renderer, not just a render node.
assert 'glxinfo -B' in profile
for software in ('llvmpipe', 'softpipe', 'swrast'):
    assert software in profile
assert 'python-xlib' in (ROOT / 'build/arch/packages.txt').read_text(encoding='utf-8')
assert 'python3-xlib' in (ROOT / 'build/ubuntu/packages.txt').read_text(encoding='utf-8')
assert 'mesa-utils' in (ROOT / 'build/arch/packages.txt').read_text(encoding='utf-8')
assert 'mesa-utils' in (ROOT / 'build/ubuntu/packages.txt').read_text(encoding='utf-8')

# Compact layout contracts are shared by both high-traffic applications.
assert 'is_compact_layout(width)' in settings
assert 'sidebar_width(width)' in settings
assert 'ThreadPoolExecutor(max_workers=4' in settings
assert 'SETTINGS_EXECUTOR.submit(target)' in settings
assert 'GLib.child_watch_add' in settings and 'proc.wait' not in settings
assert windows.count("self.thumbs.screen.connect('window-closed', self.on_window_closed)") == 1
assert 'is_compact_layout(width)' in tasks
assert 'sidebar_width(width, preferred=160, minimum=104)' in tasks
assert '.main.compact' in tasks

print('UI high-cardinality performance / responsive layout contracts: PASS')