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
    mode = read(os.path.join(conf, 'applied')) or read(os.path.join(conf, 'mode'))
    if mode not in ('light', 'dark'):
        mode = read(f'/var/tmp/meowos-mode-{user}') if user else ''
    if isinstance(chosen, str) and chosen and os.path.exists(chosen):
        # A pair such as glass-dunes-light/-dark follows the theme, as on the desktop.
        import re
        paired = re.sub(r'-(light|dark)(\.\w+)$', lambda m: f'-{"light" if mode == "light" else "dark"}{m[2]}', chosen)
        return paired if os.path.exists(paired) else chosen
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


# The lock screen runs as another user and cannot read the home folder, so the desktop leaves it a
# softened copy of the wallpaper and the accent colour.
SHARED = '/var/tmp'


def lock_paths(user, shared=SHARED):
    return (os.path.join(shared, f'meowos-look-{user}.json'), os.path.join(shared, f'meowos-look-{user}.jpg'))


def soften(path, width=1280):
    """The picture blurred like the desktop's frosted glass, as a pixbuf `width` pixels wide."""
    import gi
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf
    info = GdkPixbuf.Pixbuf.get_file_info(path)
    if not info or info[1] <= 0 or info[2] <= 0:
        raise ValueError(f'unreadable image: {path}')
    _format, w, h = info
    height = max(1, round(width * h / w))
    # Downscale directly to the blur working size and upscale once to avoid redundant full-res copies.
    mid_w, mid_h = max(1, width // 6), max(1, height // 6)
    tiny_w, tiny_h = max(1, width // 12), max(1, height // 12)
    image = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, mid_w, mid_h, False)
    tiny = image.scale_simple(tiny_w, tiny_h, GdkPixbuf.InterpType.BILINEAR)
    mid = tiny.scale_simple(mid_w, mid_h, GdkPixbuf.InterpType.BILINEAR)
    return mid.scale_simple(width, height, GdkPixbuf.InterpType.BILINEAR)


def _replace(path, write):
    """Writes a world-readable file in a shared folder without following anyone's link."""
    import tempfile
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.meowos-')
    os.close(handle)
    try:
        write(temporary)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def publish_look(conf, user, shared=SHARED, walls=WALLS):
    """Called by the desktop whenever its wallpaper or accent may have changed."""
    import json
    def read(name):
        try:
            with open(os.path.join(conf, name), encoding='utf-8') as handle:
                return handle.read().strip()
        except (OSError, UnicodeError):
            return ''
    wall = wallpaper_for(conf, user, walls)
    # The stock wallpapers follow light and dark by themselves: only a chosen one is copied.
    chosen = os.path.dirname(wall) != walls or os.path.basename(wall) not in ('light.svg', 'dark.svg')
    state, picture = lock_paths(user, shared)
    try:
        look = {'accent': read('accent'), 'wallpaper': wall if chosen else '',
                'stamp': os.path.getmtime(wall) if chosen else 0}
        if read_look(user, shared=shared)[0] == look and (not chosen or os.path.exists(picture)):
            return
        if chosen:
            image = soften(wall)
            _replace(picture, lambda target: image.savev(target, 'jpeg', ['quality'], ['88']))
        elif os.path.exists(picture):
            os.unlink(picture)
        def write(target):
            with open(target, 'w', encoding='utf-8') as handle:
                json.dump(look, handle)
        _replace(state, write)
    except Exception as error:          # a video wallpaper or a full disk must not disturb the desktop
        print(f'meowos: lock screen look not saved: {error}')


def read_look(user, uid=None, shared=SHARED):
    """({accent, ...}, picture path or None); only files that belong to `uid` are believed."""
    import json
    import stat
    uid = os.getuid() if uid is None else uid
    def trusted(path):
        try:
            found = os.lstat(path)
        except OSError:
            return False
        return stat.S_ISREG(found.st_mode) and found.st_uid == uid and found.st_size < 8_000_000
    state, picture = lock_paths(user, shared)
    look = {}
    if trusted(state):
        try:
            with open(state, encoding='utf-8') as handle:
                look = json.load(handle)
        except (OSError, ValueError):
            pass
    if not isinstance(look, dict):
        look = {}
    return look, picture if look.get('wallpaper') and trusted(picture) else None
