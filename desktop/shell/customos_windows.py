"""Window thumbnails, the dock hover preview and the Alt+Tab switcher.

X11 keeps the pixels of a mapped window (also an obscured one) while a compositor
runs, so those previews are live. A minimized window has no pixels, so it shows the
last picture taken before it was minimized.
"""
import math
import subprocess

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GdkX11', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GdkPixbuf, GdkX11, GLib, Gtk, Pango, PangoCairo  # noqa: E402

try:
    gi.require_version('Keybinder', '3.0')
    from gi.repository import Keybinder
except (ValueError, ImportError):      # optional: xfwm4 keeps its own Alt+Tab then
    Keybinder = None

THUMB_W, THUMB_H = 220, 138
SKIP = ('WNCK_WINDOW_DOCK', 'WNCK_WINDOW_DESKTOP')


def usable(window):
    return not window.is_skip_tasklist() and window.get_window_type().value_name not in SKIP


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    for cx, cy, start in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                          (x + r, y + h - r, 90), (x + r, y + r, 180)):
        cr.arc(cx, cy, r, math.radians(start), math.radians(start + 90))
    cr.close_path()


def release(keys):
    """Make xfwm4 give up shortcuts it grabbed, so the shell can have them."""
    for key in keys:
        subprocess.run(['xfconf-query', '-c', 'xfce4-keyboard-shortcuts', '-p', '/xfwm4/custom/' + key, '-r'],
                       stderr=subprocess.DEVNULL, check=False)


def bind_soon(key, handler, tries=10):
    """xfwm4 drops its grab a moment after the setting changes: retry until it has."""
    def attempt(left):
        if not Keybinder.bind(key, handler) and left:
            GLib.timeout_add(700, attempt, left - 1)
        return False
    GLib.timeout_add(500, attempt, tries)


class Thumbnails:
    """Small cached pictures of windows, newest use first."""

    def __init__(self, screen):
        self.screen = screen
        self.cache = {}
        self.order = []            # most recently used window ids
        screen.connect('active-window-changed', self.on_active)
        screen.connect('window-closed', self.on_closed)
        # One small grab every few seconds, only of the window in use.
        GLib.timeout_add_seconds(3, self.tick)

    def on_active(self, screen, previous):
        if previous is not None:
            self.grab(previous)
        active = screen.get_active_window()
        if active is not None and usable(active):
            xid = active.get_xid()
            self.order = [xid] + [x for x in self.order if x != xid]
            GLib.timeout_add(450, lambda: (self.grab_xid(xid), False)[1])   # after the open animation

    def on_closed(self, _screen, window):
        xid = window.get_xid()
        self.cache.pop(xid, None)
        self.order = [x for x in self.order if x != xid]

    def tick(self):
        active = self.screen.get_active_window()
        if active is not None:
            self.grab(active)
        return True

    def grab_xid(self, xid):
        for window in self.screen.get_windows():
            if window.get_xid() == xid:
                self.grab(window)

    def grab(self, window):
        if not usable(window) or window.is_minimized():
            return
        display = Gdk.Display.get_default()
        Gdk.error_trap_push()
        try:
            foreign = GdkX11.X11Window.foreign_new_for_display(display, window.get_xid())
            if foreign is None or not foreign.is_viewable():
                return
            w, h = foreign.get_width(), foreign.get_height()
            pixbuf = Gdk.pixbuf_get_from_window(foreign, 0, 0, w, h)
            if pixbuf is not None:
                scale = min(THUMB_W / w, THUMB_H / h)
                self.cache[window.get_xid()] = pixbuf.scale_simple(
                    max(1, int(w * scale)), max(1, int(h * scale)), GdkPixbuf.InterpType.BILINEAR)
        except TypeError:       # the window went away between listing and grabbing it
            pass
        finally:
            Gdk.flush()
            Gdk.error_trap_pop_ignored()

    def get(self, window):
        self.grab(window)
        return self.cache.get(window.get_xid())

    def mru(self):
        windows = {w.get_xid(): w for w in self.screen.get_windows() if usable(w)}
        first = [windows.pop(x) for x in self.order if x in windows]
        return first + list(windows.values())


def draw_card(cr, widget, window, pixbuf, x, y, dark, note=''):
    """A thumbnail with the window title under it, at (x, y)."""
    fg = (0.95, 0.95, 1.0) if dark else (0.08, 0.09, 0.17)
    rounded(cr, x, y, THUMB_W, THUMB_H, 10)
    cr.set_source_rgba(*fg, 0.06)
    cr.fill()
    if pixbuf is not None:
        px, py = x + (THUMB_W - pixbuf.get_width()) // 2, y + (THUMB_H - pixbuf.get_height()) // 2
        cr.save()
        rounded(cr, px, py, pixbuf.get_width(), pixbuf.get_height(), 8)
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, px, py)
        cr.paint()
        cr.restore()
    else:
        icon = window.get_icon()
        Gdk.cairo_set_source_pixbuf(cr, icon, x + (THUMB_W - icon.get_width()) // 2,
                                    y + (THUMB_H - icon.get_height()) // 2)
        cr.paint()
    layout = widget.create_pango_layout((note + ' · ' if note else '') + window.get_name())
    layout.set_width((THUMB_W - 8) * Pango.SCALE)
    layout.set_ellipsize(Pango.EllipsizeMode.END)
    layout.set_alignment(Pango.Alignment.CENTER)
    cr.set_source_rgba(*fg, 0.9)
    cr.move_to(x + 4, y + THUMB_H + 8)
    PangoCairo.show_layout(cr, layout)


def overlay_window(title):
    """An override-redirect window the compositor can blend."""
    win = Gtk.Window(type=Gtk.WindowType.POPUP)
    win.set_title(title)
    visual = win.get_screen().get_rgba_visual()
    if visual and win.get_screen().is_composited():
        win.set_visual(visual)
    win.set_app_paintable(True)
    return win


def paint_panel(cr, width, height, dark, alpha=1.0):
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    rounded(cr, 0.5, 0.5, width - 1, height - 1, 18)
    base = (0.12, 0.13, 0.22) if dark else (0.98, 0.98, 1.0)
    cr.set_source_rgba(*base, 0.94 * alpha)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, (0.14 if dark else 0.9) * alpha)
    cr.set_line_width(1)
    cr.stroke()


class Preview:
    """Hovering a dock icon shows its windows; click one to bring it forward."""
    PAD, GAP = 12, 10

    def __init__(self, thumbs, is_dark, bar_height):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.bar_height = bar_height
        self.win = None
        self.ids = ()
        self.hover = -1
        self.delay = self.leaving = self.refresher = 0

    def cancel(self, name):
        source = getattr(self, name)
        if source:
            GLib.source_remove(source)
            setattr(self, name, 0)

    def enter(self, button, ids):
        self.cancel('leaving')
        self.cancel('delay')
        if ids == self.ids and self.win:
            return
        self.delay = GLib.timeout_add(300, self.show, button, ids)

    def leave(self, *_):
        self.cancel('delay')
        self.cancel('leaving')
        self.leaving = GLib.timeout_add(250, self.hide)
        return False

    def windows(self):
        return [w for w in self.thumbs.screen.get_windows() if w.get_xid() in self.ids]

    def show(self, button, ids):
        self.delay = 0
        self.hide()
        self.ids = ids
        found = self.windows()[:5]
        origin = button.get_window()
        if not found or origin is None:
            return False
        a = button.get_allocation()
        _ok, ox, oy = origin.get_origin()
        width = 2 * self.PAD + len(found) * THUMB_W + (len(found) - 1) * self.GAP
        height = 2 * self.PAD + THUMB_H + 28
        display = Gdk.Display.get_default()
        area = (display.get_primary_monitor() or display.get_monitor(0)).get_geometry()
        x = max(area.x + 8, min(ox + a.x + a.width // 2 - width // 2, area.x + area.width - width - 8))
        y = area.y + area.height - self.bar_height() - height - 16
        win = overlay_window('customos-preview')
        win.set_default_size(width, height)
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK
                       | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        win.connect('draw', self.draw)
        win.connect('enter-notify-event', lambda *_: (self.cancel('leaving'), False)[1])
        win.connect('leave-notify-event', self.leave)
        win.connect('motion-notify-event', self.motion)
        win.connect('button-press-event', self.press)
        win.move(x, y)
        win.show_all()
        self.win = win
        self.refresher = GLib.timeout_add(500, lambda: (self.win.queue_draw(), True)[1])
        return False

    def draw(self, widget, cr):
        dark = self.is_dark()
        paint_panel(cr, widget.get_allocated_width(), widget.get_allocated_height(), dark)
        for index, window in enumerate(self.windows()[:5]):
            x = self.PAD + index * (THUMB_W + self.GAP)
            if index == self.hover:
                rounded(cr, x - 5, self.PAD - 5, THUMB_W + 10, THUMB_H + 36, 12)
                cr.set_source_rgba(0.5, 0.45, 1.0, 0.16)
                cr.fill()
            draw_card(cr, widget, window, self.thumbs.get(window), x, self.PAD, dark,
                      'Minimized' if window.is_minimized() else '')
            if index == self.hover:        # close button
                cr.arc(x + THUMB_W - 12, self.PAD + 12, 9, 0, 2 * math.pi)
                cr.set_source_rgb(0.92, 0.28, 0.33)
                cr.fill()
                cr.set_source_rgb(1, 1, 1)
                cr.set_line_width(1.6)
                for dx in (-3.5, 3.5):
                    cr.move_to(x + THUMB_W - 12 - dx, self.PAD + 8.5)
                    cr.line_to(x + THUMB_W - 12 + dx, self.PAD + 15.5)
                cr.stroke()
        return True

    def index_at(self, x):
        index = int((x - self.PAD) // (THUMB_W + self.GAP))
        return index if 0 <= index < min(len(self.windows()), 5) else -1

    def motion(self, widget, event):
        index = self.index_at(event.x)
        if index != self.hover:
            self.hover = index
            widget.queue_draw()

    def press(self, _widget, event):
        index = self.index_at(event.x)
        if index < 0:
            return True
        window = self.windows()[index]
        left = self.PAD + index * (THUMB_W + self.GAP)
        if event.x > left + THUMB_W - 24 and event.y < self.PAD + 24:
            window.close(event.time)
        else:
            window.activate(event.time)
        self.hide()
        return True

    def hide(self):
        self.leaving = 0
        self.cancel('refresher')
        self.hover = -1
        self.ids = ()
        if self.win:
            win, self.win = self.win, None
            win.destroy()
        return False


class Switcher:
    """Alt+Tab: the highlight glides between cards and the panel fades in."""
    PAD, GAP, PER_ROW = 18, 14, 5

    def __init__(self, thumbs, is_dark, animations):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.animations = animations
        self.win = None
        self.items = []
        self.index = 0
        if Keybinder is not None:
            Keybinder.init()
            release(('<Alt>Tab', '<Alt><Shift>Tab'))
            bind_soon('<Alt>Tab', lambda *_: self.step(1))
            bind_soon('<Alt><Shift>Tab', lambda *_: self.step(-1))

    def step(self, delta):
        if self.win is None:
            self.open(delta)
        else:
            self.index = (self.index + delta) % len(self.items)
            self.win.queue_draw()

    def cell(self, index):
        row, column = divmod(index, self.columns)
        return (self.PAD + column * (THUMB_W + self.GAP), self.PAD + row * (THUMB_H + 30 + self.GAP))

    def open(self, delta):
        self.items = self.thumbs.mru()[:10]
        if not self.items:
            return
        active = self.thumbs.screen.get_active_window()
        self.index = (delta % len(self.items)) if active in self.items else 0
        display = Gdk.Display.get_default()
        area = (display.get_primary_monitor() or display.get_monitor(0)).get_geometry()
        fit = max(1, (area.width - 2 * self.PAD) // (THUMB_W + self.GAP))
        self.columns = min(len(self.items), self.PER_ROW, fit)
        rows = math.ceil(len(self.items) / self.columns)
        width = 2 * self.PAD + self.columns * (THUMB_W + self.GAP) - self.GAP
        height = 2 * self.PAD + rows * (THUMB_H + 30 + self.GAP) - self.GAP
        self.glide = list(self.cell(0 if active in self.items else self.index))
        self.shown = GLib.get_monotonic_time()
        win = overlay_window('customos-switcher')
        win.set_default_size(width, height)
        win.connect('draw', self.draw)
        win.connect('key-press-event', self.key)
        win.connect('key-release-event', self.release)
        win.move(area.x + (area.width - width) // 2, area.y + (area.height - height) // 2)
        win.show_all()
        self.win = win
        seat = display.get_default_seat()
        seat.grab(win.get_window(), Gdk.SeatCapabilities.KEYBOARD, True, None, None, None)
        self.frames = GLib.timeout_add(16, self.frame)

    def frame(self):
        if self.win is None:
            return False
        # Alt may have been released before the grab was in place.
        pointer = Gdk.Display.get_default().get_default_seat().get_pointer()
        mask = self.win.get_window().get_device_position(pointer)[3]
        if not mask & Gdk.ModifierType.MOD1_MASK:
            self.commit()
            return False
        target = self.cell(self.index)
        ease = 0.28 if self.animations() else 1
        for axis in (0, 1):
            self.glide[axis] += (target[axis] - self.glide[axis]) * ease
        self.win.queue_draw()
        return True

    def draw(self, widget, cr):
        dark = self.is_dark()
        age = (GLib.get_monotonic_time() - self.shown) / 160000
        alpha = min(1, age) if self.animations() else 1
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        paint_panel(cr, width, height, dark, alpha)
        cr.push_group()
        x, y = self.glide
        rounded(cr, x - 7, y - 7, THUMB_W + 14, THUMB_H + 42, 14)
        cr.set_source_rgba(0.45, 0.40, 1.0, 0.24)
        cr.fill()
        for index, window in enumerate(self.items):
            draw_card(cr, widget, window, self.thumbs.cache.get(window.get_xid()), *self.cell(index), dark)
        cr.pop_group_to_source()
        cr.paint_with_alpha(alpha)
        return True

    def key(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close()
        elif event.keyval in (Gdk.KEY_Tab, Gdk.KEY_Right):
            self.step(1)
        elif event.keyval in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Left):
            self.step(-1)
        elif event.keyval == Gdk.KEY_Return:
            self.commit()
        return True

    def release(self, _widget, event):
        if event.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Meta_L):
            self.commit()
        return True

    def commit(self):
        if self.win is None:
            return
        target = self.items[self.index]
        stamp = GdkX11.x11_get_server_time(self.win.get_window())
        self.close()
        if target in self.thumbs.screen.get_windows():
            target.activate(stamp)

    def close(self):
        if self.win is not None:
            Gdk.Display.get_default().get_default_seat().ungrab()
            win, self.win = self.win, None
            win.destroy()
