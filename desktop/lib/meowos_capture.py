"""Pure helpers for Meow Capture: geometry, file names and the ffmpeg command. No GTK here."""
import os
import time

MODES = ('region', 'window', 'screen', 'freeform')
DELAYS = (0, 3, 5, 10)


def rect_from_points(x1, y1, x2, y2):
    """The rectangle between two drag points, dragged in any direction."""
    return (int(min(x1, x2)), int(min(y1, y2)), int(abs(x2 - x1)), int(abs(y2 - y1)))


def clamp(rect, width, height):
    """The part of rect that is on a width x height screen, or None."""
    x, y, w, h = (int(v) for v in rect)
    left, top = max(0, x), max(0, y)
    right, bottom = min(int(width), x + w), min(int(height), y + h)
    if right - left < 1 or bottom - top < 1:
        return None
    return (left, top, right - left, bottom - top)


def bounds(points):
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return rect_from_points(min(xs), min(ys), max(xs), max(ys))


def window_at(rects, x, y):
    """The first rectangle (given top window first) that contains the point."""
    for rect in rects:
        if rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3]:
            return rect
    return None


def output_path(folder, prefix, extension, now=None):
    """A new file name; never one that already exists."""
    stem = time.strftime(f'{prefix} %Y-%m-%d %H-%M-%S', time.localtime(now))
    path = os.path.join(folder, f'{stem}.{extension}')
    number = 2
    while os.path.exists(path):
        path = os.path.join(folder, f'{stem} ({number}).{extension}')
        number += 1
    return path


def record_command(display, rect, path, system_audio=False, microphone=False, fps=30):
    """ffmpeg arguments that record rect of an X display into an MP4."""
    x, y, w, h = rect
    w, h = w - w % 2, h - h % 2          # yuv420p needs even sides
    if w < 16 or h < 16:
        raise ValueError('Select a larger area to record')
    args = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-thread_queue_size', '512',
            '-f', 'x11grab', '-framerate', str(fps), '-video_size', f'{w}x{h}', '-i', f'{display}+{x},{y}']
    sources = [name for wanted, name in ((system_audio, '@DEFAULT_MONITOR@'), (microphone, '@DEFAULT_SOURCE@'))
               if wanted]
    for source in sources:
        args += ['-thread_queue_size', '512', '-f', 'pulse', '-i', source]
    if len(sources) == 2:
        args += ['-filter_complex', '[1:a][2:a]amix=inputs=2:duration=longest[a]', '-map', '0:v', '-map', '[a]']
    args += ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23', '-pix_fmt', 'yuv420p']
    if sources:
        args += ['-c:a', 'aac', '-b:a', '160k']
    return args + ['-movflags', '+faststart', path]
