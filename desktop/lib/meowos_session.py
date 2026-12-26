#!/usr/bin/env python3
"""The hand-over from login to desktop: start-up flags and the picture shown in between.

The login screen, the splash, the session script and the shell are separate processes, so
they agree through empty files in the runtime directory and the X root window.
"""
from __future__ import annotations

import os

STARTING = 'meowos-starting'            # written before anything in the session runs
COMPOSITOR = 'meowos-compositor-ready'  # theme applied and compositor running
SHELL = 'meowos-shell-ready'            # top bar, dock and desktop are on screen
WALLS = '/usr/share/backgrounds/meowos'


def runtime_path(name, environ=None):
    environ = os.environ if environ is None else environ
    base = environ.get('XDG_RUNTIME_DIR')
    return os.path.join(base, name) if base else os.path.join('/tmp', f'{name}-{os.getuid()}')


def mark(name):
    try:
        with open(runtime_path(name), 'w', encoding='utf-8'):
            pass
    except OSError:
        pass


def is_marked(name):
    return os.path.exists(runtime_path(name))


def must_wait():
    """True only while a login is in progress; a shell started by hand never waits."""
    return is_marked(STARTING) and not is_marked(COMPOSITOR)


def wallpaper_for(conf, user=None, walls=WALLS):
    """The picture the desktop is about to show, readable before the theme is applied."""
    def read(path):
        try:
            with open(path, encoding='utf-8') as handle:
                return handle.read().strip()
        except (OSError, UnicodeError):
            return ''
    try:
        import json
        chosen = json.loads(read(os.path.join(conf, 'wallpaper.json')) or '""')
    except ValueError:
        chosen = ''
    if isinstance(chosen, str) and chosen and os.path.exists(chosen):
        return chosen
    mode = read(os.path.join(conf, 'applied')) or read(os.path.join(conf, 'mode'))
    if mode not in ('light', 'dark'):
        mode = read(f'/var/tmp/meowos-mode-{user}') if user else ''
    return os.path.join(walls, 'dark.svg' if mode == 'dark' else 'light.svg')


def cover_surface(path, width, height, areas):
    """A screen-sized cairo surface with `path` covering every monitor, cropped, never stretched."""
    import cairo
    import gi
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gdk, GdkPixbuf
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    cr = cairo.Context(surface)
    _format, w, h = GdkPixbuf.Pixbuf.get_file_info(path)
    for x, y, aw, ah in areas:
        scale = max(aw / w, ah / h)
        image = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, int(w * scale + 1), int(h * scale + 1), False)
        cr.save()
        cr.rectangle(x, y, aw, ah)
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, image, x + (aw - image.get_width()) // 2, y + (ah - image.get_height()) // 2)
        cr.paint()
        cr.restore()
    surface.flush()
    return surface


def set_root_picture(surface):
    """Leave a picture on the X root window that outlives this process (no black gap)."""
    from Xlib import X, Xatom, display
    connection = display.Display()
    connection.set_close_down_mode(X.RetainPermanent)
    screen = connection.screen()
    root = screen.root
    width, height = surface.get_width(), surface.get_height()
    stride = surface.get_stride()
    data = bytes(surface.get_data())            # little-endian RGB24 is already BGRX, as X wants
    pixmap = root.create_pixmap(width, height, screen.root_depth)
    context = pixmap.create_gc()
    rows = max(1, 200000 // stride)             # stay under the X request size limit
    for top in range(0, height, rows):
        count = min(rows, height - top)
        pixmap.put_image(context, 0, top, width, count, X.ZPixmap, screen.root_depth, 0,
                         data[top * stride:(top + count) * stride])
    for name in ('_XROOTPMAP_ID', 'ESETROOT_PMAP_ID'):
        root.change_property(connection.intern_atom(name), Xatom.PIXMAP, 32, [pixmap.id])
    root.change_attributes(background_pixmap=pixmap)
    root.clear_area(0, 0, width, height)
    context.free()
    connection.sync()
    connection.close()
