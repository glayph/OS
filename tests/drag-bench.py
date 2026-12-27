#!/usr/bin/env python3
"""Drags the active window for a few seconds and reports frames on screen and CPU per process.

Run inside a desktop session: drag-bench.py [seconds]. The pointer moves 120 times a second.
"""
import os
import sys
import threading
import time

from Xlib import X, display
from Xlib.ext import xtest

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 6
WATCHED = ('meowos-dock', 'xfwm4', 'picom', 'xfce4-terminal', 'xfsettingsd')


def cpu_seconds():
    total = {}
    for pid in filter(str.isdigit, os.listdir('/proc')):
        try:
            words = open(f'/proc/{pid}/cmdline', 'rb').read().decode(errors='replace').split('\0')
            name = next((n for n in WATCHED for w in words[:2] if os.path.basename(w) == n), None)
            if name:
                fields = open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()
                total[name] = total.get(name, 0) + (int(fields[11]) + int(fields[12])) / os.sysconf('SC_CLK_TCK')
        except OSError:
            pass
    return total


mover = display.Display()
root = mover.screen().root
active = root.get_full_property(mover.intern_atom('_NET_ACTIVE_WINDOW'), X.AnyPropertyType).value[0]
window = mover.create_resource_object('window', active)
where = window.translate_coords(root, 0, 0)
width = window.get_geometry().width
# translate_coords gives the root position seen from the window: the sign is reversed.
left, top = -where.x, -where.y
grab_x, grab_y = left + width // 2, top - 14
line = top + 60                      # a scanline through the window body
done = threading.Event()
frames = []


def watch():
    """A new picture of the scanline is a new frame of the drag."""
    reader = display.Display()
    screen = reader.screen().root
    size = reader.screen().width_in_pixels
    last = None
    while not done.is_set():
        picture = bytes(screen.get_image(0, line, size, 1, X.ZPixmap, 0xffffffff).data)
        if picture != last:
            frames.append(time.monotonic())
            last = picture
        time.sleep(0.003)


def move(x, y):
    xtest.fake_input(mover, X.MotionNotify, x=x, y=y)
    mover.sync()


move(grab_x, grab_y)
xtest.fake_input(mover, X.ButtonPress, 1)
mover.sync()
time.sleep(0.2)
before = cpu_seconds()
watcher = threading.Thread(target=watch)
watcher.start()
start = time.monotonic()
step = 0
while time.monotonic() - start < SECONDS:
    phase = step % 120
    move(grab_x + (phase if phase < 60 else 120 - phase) * 4, grab_y + 20 + (phase % 30))
    step += 1
    time.sleep(max(0, start + step / 120 - time.monotonic()))
elapsed = time.monotonic() - start
done.set()
watcher.join()
after = cpu_seconds()
xtest.fake_input(mover, X.ButtonRelease, 1)
move(grab_x, grab_y)
mover.sync()
gaps = sorted(b - a for a, b in zip(frames, frames[1:]))
worst = gaps[int(len(gaps) * 0.95)] * 1000 if gaps else 0
usage = ' '.join(f'{n}={(after[n] - before.get(n, 0)) / elapsed * 100:.1f}%' for n in sorted(after))
print(f'fps={len(frames) / elapsed:.1f} p95_gap_ms={worst:.1f} worst_ms={gaps[-1] * 1000 if gaps else 0:.0f} cpu: {usage}')
