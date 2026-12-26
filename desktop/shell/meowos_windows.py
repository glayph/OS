"""Window thumbnails, the dock hover preview and the Alt+Tab switcher.

X11 keeps the pixels of a mapped window (also an obscured one) while a compositor
runs, so those previews are live. A minimized window has no pixels, so it shows the
last picture taken before it was minimized.
"""
import math
import subprocess
from collections import OrderedDict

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
MAX_THUMBNAILS = 32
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


def grab_when_free(owner, win, capabilities, give_up=None):
    """Grabs input for `win`, retrying while the hotkey that opened it is still held.

    While Tab is down, the hotkey's own grab makes ours fail with "already grabbed". Closing on
    that first refusal meant Alt+Tab and Super+Tab showed nothing. After `give_up` seconds the
    overlay closes, so one that can never get input does not stay on screen.
    """
    seat = Gdk.Display.get_default().get_default_seat()
    began = GLib.get_monotonic_time()

    def attempt():
        if owner.win is not win:            # closed in the meantime
            return False
        if seat.grab(win.get_window(), capabilities, True, None, None, None) == Gdk.GrabStatus.SUCCESS:
            return False
        if give_up is not None and GLib.get_monotonic_time() - began > give_up * 1000000:
            owner.close()
            return False
        return True

    if attempt():
        GLib.timeout_add(16, attempt)


class Thumbnails:
    """Small cached pictures of windows, newest use first."""

    def __init__(self, screen):
        self.screen = screen
        # A fixed upper bound prevents an old window history from retaining
        # unbounded pixel buffers after long desktop sessions.
        self.cache = OrderedDict()
        self.order = []            # most recently used window ids
        self.active_timer = 0
        self.active_xid = None
        screen.connect('active-window-changed', self.on_active)
        screen.connect('window-closed', self.on_closed)

    def on_active(self, screen, previous):
        active = screen.get_active_window()
        # Capture only the settled active window. Capturing the previous and new
        # window on every focus change made rapid Alt+Tab generate two full-size
        # X11 readbacks per key press on the GTK main thread.
        if self.active_timer:
            GLib.source_remove(self.active_timer)
            self.active_timer = 0
        self.active_xid = None
        if active is not None and usable(active):
            xid = active.get_xid()
            self.order = [xid] + [x for x in self.order if x != xid]
            self.active_xid = xid
            self.active_timer = GLib.timeout_add(450, self._grab_active_later, xid)   # after the open animation

    def _grab_active_later(self, xid):
        self.active_timer = 0
        self.grab_xid(xid)
        return False

    def on_closed(self, _screen, window):
        xid = window.get_xid()
        self.cache.pop(xid, None)
        self.order = [x for x in self.order if x != xid]
        if xid == self.active_xid and self.active_timer:
            GLib.source_remove(self.active_timer)
            self.active_timer = 0
            self.active_xid = None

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
            if w <= 0 or h <= 0:
                return
            pixbuf = Gdk.pixbuf_get_from_window(foreign, 0, 0, w, h)
            if pixbuf is not None:
                scale = min(THUMB_W / w, THUMB_H / h)
                xid = window.get_xid()
                thumbnail = pixbuf.scale_simple(
                    max(1, int(w * scale)), max(1, int(h * scale)), GdkPixbuf.InterpType.BILINEAR)
                self.cache.pop(xid, None)
                self.cache[xid] = thumbnail
                while len(self.cache) > MAX_THUMBNAILS:
                    self.cache.popitem(last=False)
        except TypeError:       # the window went away between listing and grabbing it
            pass
        finally:
            Gdk.flush()
            Gdk.error_trap_pop_ignored()

    def get(self, window):
        xid = window.get_xid()
        cached = self.cache.get(xid)
        if cached is not None:
            self.cache.move_to_end(xid)
        return cached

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
        if icon is not None:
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


def paint_dimmed(cr, pixbuf, amount):
    if pixbuf is not None:
        cr.set_operator(cairo.OPERATOR_SOURCE)
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
    else:
        cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0.01, 0.01, 0.04, amount)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)


def paint_panel(cr, width, height, dark, alpha=1.0, clear=True):
    if clear:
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
        self.items = []
        self.hover = -1
        self.card_w = THUMB_W
        self.delay = self.leaving = 0
        self.thumbs.screen.connect('window-closed', self.on_window_closed)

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
        return self.items

    def on_window_closed(self, _screen, window):
        xid = window.get_xid()
        self.items = [item for item in self.items if item.get_xid() != xid]
        if not self.items:
            self.hide()
        elif self.win is not None:
            self.win.queue_draw()

    def show(self, button, ids):
        self.delay = 0
        self.hide()
        self.ids = ids
        wanted = set(ids)
        self.items = [w for w in self.thumbs.screen.get_windows() if w.get_xid() in wanted][:5]
        found = self.items
        origin = button.get_window()
        if not found or origin is None:
            return False
        # Use the most recent activation snapshots. Hover must not synchronously
        # read back and resize five full application windows just to show a card.
        a = button.get_allocation()
        _ok, ox, oy = origin.get_origin()
        display = Gdk.Display.get_default()
        monitor = display.get_monitor_at_window(origin) or display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return False
        area = monitor.get_geometry()
        count = len(found)
        max_w = max(120, area.width - 16)
        raw_w = 2 * self.PAD + count * THUMB_W + (count - 1) * self.GAP
        if raw_w > max_w:
            self.card_w = max(80, (max_w - 2 * self.PAD - (count - 1) * self.GAP) // count)
        else:
            self.card_w = THUMB_W
        scale = self.card_w / THUMB_W
        card_h = max(60, int(THUMB_H * scale))
        width = 2 * self.PAD + count * self.card_w + (count - 1) * self.GAP
        height = 2 * self.PAD + card_h + 28
        x = max(area.x + 8, min(ox + a.x + a.width // 2 - width // 2, area.x + area.width - width - 8))
        y = area.y + area.height - self.bar_height() - height - 16
        win = overlay_window('meowos-preview')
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
        return False

    def draw(self, widget, cr):
        dark = self.is_dark()
        paint_panel(cr, widget.get_allocated_width(), widget.get_allocated_height(), dark)
        scale = self.card_w / THUMB_W
        card_h = max(60, int(THUMB_H * scale))
        for index, window in enumerate(self.windows()[:5]):
            x = self.PAD + index * (self.card_w + self.GAP)
            if index == self.hover:
                rounded(cr, x - 5, self.PAD - 5, self.card_w + 10, card_h + 36, 12)
                cr.set_source_rgba(0.5, 0.45, 1.0, 0.16)
                cr.fill()
            # Do not turn an expose/redraw into a synchronous X11 readback. A
            # missing or stale snapshot is represented by the app icon until
            # the activation debounce has produced a new cached image.
            pixbuf = self.thumbs.cache.get(window.get_xid())
            note = 'Minimized' if window.is_minimized() else ''
            if scale < 1.0:
                cr.save()
                cr.translate(x, self.PAD)
                cr.scale(scale, scale)
                draw_card(cr, widget, window, pixbuf, 0, 0, dark, note)
                cr.restore()
            else:
                draw_card(cr, widget, window, pixbuf, x, self.PAD, dark, note)
            if index == self.hover:        # close button
                cx, cy = x + self.card_w - 12, self.PAD + 12
                cr.arc(cx, cy, 9, 0, 2 * math.pi)
                cr.set_source_rgb(0.92, 0.28, 0.33)
                cr.fill()
                cr.set_source_rgb(1, 1, 1)
                cr.set_line_width(1.6)
                for dx in (-3.5, 3.5):
                    cr.move_to(cx - dx, cy - 3.5)
                    cr.line_to(cx + dx, cy + 3.5)
                cr.stroke()
        return True

    def index_at(self, x):
        index = int((x - self.PAD) // (self.card_w + self.GAP))
        return index if 0 <= index < len(self.items) else -1

    def motion(self, widget, event):
        index = self.index_at(event.x)
        if index != self.hover:
            self.hover = index
            widget.queue_draw()

    def press(self, _widget, event):
        windows = self.items
        index = int((event.x - self.PAD) // (self.card_w + self.GAP))
        if not (0 <= index < len(windows)):
            return True
        window = windows[index]
        left = self.PAD + index * (self.card_w + self.GAP)
        cx, cy = left + self.card_w - 12, self.PAD + 12
        if math.hypot(event.x - cx, event.y - cy) <= 12:
            window.close(event.time)
        else:
            window.activate(event.time)
        self.hide()
        return True

    def hide(self):
        self.leaving = 0
        self.hover = -1
        self.ids = ()
        self.items = []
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
        self.frames = 0
        self.backdrop = None
        self.columns = 1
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
        seat = display.get_default_seat()
        pointer = seat.get_pointer()
        monitor = None
        if pointer is not None:
            _screen, px, py = pointer.get_position()
            monitor = display.get_monitor_at_point(px, py)
        monitor = monitor or display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            self.items = []
            return
        area = monitor.get_geometry()
        fit = max(1, (area.width - 2 * self.PAD) // (THUMB_W + self.GAP))
        self.columns = min(len(self.items), self.PER_ROW, fit)
        rows = math.ceil(len(self.items) / self.columns)
        width = 2 * self.PAD + self.columns * (THUMB_W + self.GAP) - self.GAP
        height = 2 * self.PAD + rows * (THUMB_H + 30 + self.GAP) - self.GAP
        self.glide = list(self.cell(0 if active in self.items else self.index))
        self.shown = GLib.get_monotonic_time()
        # Do not synchronously read the entire desktop on the GTK event thread.
        # In an uncomposited session the dim layer is intentionally opaque.
        self.backdrop = None
        self.panel = ((area.width - width) // 2, (area.height - height) // 2, width, height)
        win = overlay_window('meowos-switcher')
        win.set_default_size(area.width, area.height)
        win.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK)
        win.connect('draw', self.draw)
        win.connect('key-press-event', self.key)
        win.connect('key-release-event', self.release)
        win.move(area.x, area.y)
        win.show_all()
        self.win = win
        # No time limit: releasing Alt always ends the switcher (see frame).
        grab_when_free(self, win, Gdk.SeatCapabilities.KEYBOARD)
        if self.frames:
            GLib.source_remove(self.frames)
        self.frames = GLib.timeout_add(16, self.frame)

    def frame(self):
        if self.win is None:
            self.frames = 0
            return False
        gdk_win = self.win.get_window()
        if gdk_win is None:
            return True
        # Alt may have been released before the grab was in place.
        pointer = Gdk.Display.get_default().get_default_seat().get_pointer()
        mask = gdk_win.get_device_position(pointer)[3]
        if not mask & Gdk.ModifierType.MOD1_MASK:
            self.commit()
            return False
        age = (GLib.get_monotonic_time() - self.shown) / 160000
        alpha = min(1, age) if self.animations() else 1
        target = self.cell(self.index)
        settled = abs(target[0] - self.glide[0]) <= 0.5 and abs(target[1] - self.glide[1]) <= 0.5
        if not settled:
            ease = 0.28 if self.animations() else 1
            for axis in (0, 1):
                self.glide[axis] += (target[axis] - self.glide[axis]) * ease
        else:
            self.glide[0], self.glide[1] = target[0], target[1]
        if alpha < 1 or not settled:
            self.win.queue_draw()
        return True

    def draw(self, widget, cr):
        dark = self.is_dark()
        age = (GLib.get_monotonic_time() - self.shown) / 160000
        alpha = min(1, age) if self.animations() else 1
        left, top, width, height = self.panel
        paint_dimmed(cr, self.backdrop, 0.55 * alpha)
        cr.translate(left, top)
        paint_panel(cr, width, height, dark, alpha, clear=False)
        if alpha < 1:
            cr.push_group()
        x, y = self.glide
        rounded(cr, x - 7, y - 7, THUMB_W + 14, THUMB_H + 42, 14)
        cr.set_source_rgba(0.45, 0.40, 1.0, 0.24)
        cr.fill()
        for index, window in enumerate(self.items):
            draw_card(cr, widget, window, self.thumbs.cache.get(window.get_xid()), *self.cell(index), dark)
        if alpha < 1:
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
        elif event.keyval == Gdk.KEY_Down:
            self.step(self.columns)
        elif event.keyval == Gdk.KEY_Up:
            self.step(-self.columns)
        elif event.keyval == Gdk.KEY_Return:
            self.commit()
        return True

    def release(self, _widget, event):
        if event.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Meta_L, Gdk.KEY_Meta_R):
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
        if self.frames:
            GLib.source_remove(self.frames)
            self.frames = 0
        self.backdrop = None
        self.items = []
        if self.win is not None:
            Gdk.Display.get_default().get_default_seat().ungrab()
            win, self.win = self.win, None
            win.destroy()


class TaskView:
    """Super+Tab: the windows of this desktop, with a strip of all desktops below.

    Click a window or desktop to go there, drag a window onto a desktop to move it,
    Ctrl+Super+arrows stay with the window manager.
    """
    CARD_W, CARD_H, GAP = THUMB_W, THUMB_H + 30, 26
    DESK_W, DESK_H = 172, 104

    def __init__(self, thumbs, is_dark):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.win = None
        self.hits = []             # (x, y, w, h, kind, value), later entries are on top
        self.pointer = (-1, -1)
        self.dragging = None
        self.pressed = None
        self.selected = 0
        self.backdrop = None
        self.last_hover = (None, None)
        self.redraw_timer = 0
        self.snapshot_mru = []
        self.workspaces = []
        self.workspace_windows = {}
        self.thumbs.screen.connect('window-opened', self.on_window_change)
        self.thumbs.screen.connect('window-closed', self.on_window_change)
        self.thumbs.screen.connect('active-workspace-changed', self.on_workspace_change)
        if Keybinder is not None:
            Keybinder.init()
            release(('<Super>Tab',))
            bind_soon('<Super>Tab', lambda *_: self.toggle())

    def toggle(self):
        self.close() if self.win else self.open()

    def open(self):
        display = Gdk.Display.get_default()
        seat = display.get_default_seat()
        pointer = seat.get_pointer()
        monitor = None
        if pointer is not None:
            _screen, px, py = pointer.get_position()
            monitor = display.get_monitor_at_point(px, py)
        monitor = monitor or display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            return
        self.area = monitor.get_geometry()
        self.refresh_snapshot()
        self.selected = 0
        self.dragging = None
        self.pressed = None
        self.last_hover = (None, None)
        self.backdrop = None
        win = overlay_window('meowos-taskview')
        win.set_default_size(self.area.width, self.area.height)
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                       | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        win.connect('draw', self.draw)
        win.connect('key-press-event', self.key)
        win.connect('button-press-event', self.press)
        win.connect('button-release-event', self.drop)
        win.connect('motion-notify-event', self.motion)
        win.move(self.area.x, self.area.y)
        win.show_all()
        self.win = win
        grab_when_free(self, win, Gdk.SeatCapabilities.ALL, give_up=3)

    def current(self):
        screen = self.thumbs.screen
        active = screen.get_active_workspace()
        if active is not None:
            return active
        return self.workspaces[0] if self.workspaces else None

    def windows(self, workspace):
        return self.workspace_windows.get(workspace, [])

    def refresh_snapshot(self):
        self.workspaces = self.thumbs.screen.get_workspaces()
        self.snapshot_mru = self.thumbs.mru()
        self.workspace_windows = {workspace: [] for workspace in self.workspaces}
        for window in self.snapshot_mru:
            workspace = window.get_workspace()
            if window.is_pinned():
                for items in self.workspace_windows.values():
                    items.append(window)
            elif workspace in self.workspace_windows:
                self.workspace_windows[workspace].append(window)

    def on_window_change(self, *_args):
        if self.win is not None:
            self.refresh_snapshot()
            self.win.queue_draw()

    def on_workspace_change(self, *_args):
        if self.win is not None:
            self.win.queue_draw()

    def draw(self, widget, cr):
        dark = True                # the backdrop is dimmed in both themes
        fg = (0.95, 0.95, 1.0)
        width, height = self.area.width, self.area.height
        paint_dimmed(cr, self.backdrop, 0.68)
        self.hits = []

        workspaces = self.workspaces
        current = self.current()
        found = self.workspace_windows.get(current, []) if current is not None else []
        columns = max(1, min(len(found), (width - 80) // (self.CARD_W + self.GAP)))
        rows = math.ceil(len(found) / columns) if found else 0
        avail_h = max(80, height - self.DESK_H - 110)
        card_gap = self.GAP
        if rows > 0 and rows * (self.CARD_H + card_gap) - card_gap > avail_h:
            card_gap = max(12, self.GAP // 2)
            card_h = max(60, (avail_h - (rows - 1) * card_gap) // rows)
            card_scale = min(1.0, card_h / self.CARD_H)
            card_w = max(80, int(self.CARD_W * card_scale))
            card_h = int(self.CARD_H * card_scale)
        else:
            card_scale, card_w, card_h = 1.0, self.CARD_W, self.CARD_H
        top = max(40, (height - self.DESK_H - 90 - rows * (card_h + card_gap) + card_gap) // 2)
        for index, window in enumerate(found):
            row, column = divmod(index, columns)
            in_row = min(columns, len(found) - row * columns)
            x = (width - in_row * (card_w + card_gap) + card_gap) // 2 + column * (card_w + card_gap)
            y = top + row * (card_h + card_gap)
            box = (x - 8, y - 8, card_w + 16, card_h + 16)
            hover = self.inside(box)
            rounded(cr, *box, 14)
            cr.set_source_rgba(0.45, 0.40, 1.0, 0.28 if hover or index == self.selected else 0.07)
            cr.fill()
            pixbuf = self.thumbs.cache.get(window.get_xid())
            note = 'Minimized' if window.is_minimized() else ''
            if card_scale < 1.0:
                cr.save()
                cr.translate(x, y)
                cr.scale(card_scale, card_scale)
                draw_card(cr, widget, window, pixbuf, 0, 0, dark, note)
                cr.restore()
            else:
                draw_card(cr, widget, window, pixbuf, x, y, dark, note)
            self.hits.append((*box, 'window', window))
            if hover:
                self.cross(cr, x + card_w - 6, y + 6, 'close', window)
        if not found:
            self.text(cr, widget, 'No open windows on this desktop', width // 2, height // 2 - 60, fg, 14)

        count = len(workspaces)
        desk_gap = 14
        max_total_w = max(120, width - 40)
        total_slots = count + 1
        raw_total = total_slots * (self.DESK_W + desk_gap) - desk_gap
        if raw_total > max_total_w:
            desk_w = max(64, (max_total_w - (total_slots - 1) * desk_gap) // total_slots)
        else:
            desk_w = self.DESK_W
        total = total_slots * (desk_w + desk_gap) - desk_gap
        x = (width - total) // 2
        y = height - self.DESK_H - 50
        icon_step_x = max(16, (desk_w - 24) // 4)
        for index, workspace in enumerate(workspaces):
            box = (x, y, desk_w, self.DESK_H)
            rounded(cr, *box, 12)
            cr.set_source_rgba(*fg, 0.14 if self.inside(box) else 0.07)
            cr.fill_preserve()
            if workspace == current:
                cr.set_source_rgb(0.45, 0.40, 1.0)
                cr.set_line_width(2)
                cr.stroke()
            else:
                cr.new_path()
            for n, window in enumerate(self.workspace_windows.get(workspace, [])[:8]):
                pixbuf = window.get_mini_icon()
                if pixbuf is not None:
                    ix = x + 12 + (n % 4) * icon_step_x
                    iy = y + 28 + (n // 4) * 32
                    Gdk.cairo_set_source_pixbuf(cr, pixbuf, ix, iy)
                    cr.paint()
            self.text(cr, widget, f'Desktop {index + 1}', x + desk_w // 2, y + self.DESK_H + 8, fg, 10)
            self.hits.append((*box, 'desk', workspace))
            if count > 1 and self.inside(box):
                self.cross(cr, x + desk_w - 12, y + 12, 'remove', workspace)
            x += desk_w + desk_gap
        box = (x, y, desk_w, self.DESK_H)
        rounded(cr, *box, 12)
        cr.set_source_rgba(*fg, 0.14 if self.inside(box) else 0.05)
        cr.fill()
        self.text(cr, widget, '+', x + desk_w // 2, y + 30, fg, 22)
        self.text(cr, widget, 'New desktop', x + desk_w // 2, y + self.DESK_H + 8, fg, 10)
        self.hits.append((*box, 'add', None))

        if self.dragging is not None:
            cr.save()
            cr.translate(self.pointer[0] - self.CARD_W // 4, self.pointer[1] - self.CARD_H // 4)
            cr.scale(0.5, 0.5)
            draw_card(cr, widget, self.dragging, self.thumbs.cache.get(self.dragging.get_xid()), 0, 0, dark)
            cr.restore()
        return True

    def inside(self, box):
        x, y, w, h = box
        return x <= self.pointer[0] < x + w and y <= self.pointer[1] < y + h

    def cross(self, cr, x, y, kind, value):
        cr.arc(x, y, 10, 0, 2 * math.pi)
        cr.set_source_rgb(0.92, 0.28, 0.33)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(1.6)
        for dx in (-4, 4):
            cr.move_to(x - dx, y - 4)
            cr.line_to(x + dx, y + 4)
        cr.stroke()
        self.hits.append((x - 10, y - 10, 20, 20, kind, value))

    @staticmethod
    def text(cr, widget, value, centre, y, colour, size):
        layout = widget.create_pango_layout(value)
        layout.set_font_description(Pango.FontDescription(f'Inter {size}'))
        width, _height = layout.get_pixel_size()
        cr.set_source_rgba(*colour, 0.9)
        cr.move_to(centre - width // 2, y)
        PangoCairo.show_layout(cr, layout)

    def hit(self, x, y, kinds=None):
        for bx, by, bw, bh, kind, value in reversed(self.hits):
            if bx <= x < bx + bw and by <= y < by + bh and (kinds is None or kind in kinds):
                return kind, value
        return None, None

    def redraw_soon(self):
        if self.redraw_timer:
            GLib.source_remove(self.redraw_timer)
        self.redraw_timer = GLib.timeout_add(120, self._do_redraw)

    def _do_redraw(self):
        self.redraw_timer = 0
        if self.win is not None:
            self.win.queue_draw()
        return False

    def motion(self, widget, event):
        self.pointer = (event.x, event.y)
        if self.pressed and event.state & Gdk.ModifierType.BUTTON1_MASK:
            if abs(event.x - self.pressed[1]) + abs(event.y - self.pressed[2]) > 12:
                self.dragging = self.pressed[0]
        new_hover = self.hit(event.x, event.y)
        if self.dragging is not None or new_hover != self.last_hover:
            self.last_hover = new_hover
            widget.queue_draw()

    def press(self, _widget, event):
        kind, value = self.hit(event.x, event.y)
        self.pointer = (event.x, event.y)
        self.pressed = (value, event.x, event.y) if kind == 'window' and event.button == 1 else None
        return True

    def drop(self, widget, event):
        kind, value = self.hit(event.x, event.y)
        dragged, self.dragging, self.pressed = self.dragging, None, None
        screen = self.thumbs.screen
        if dragged is not None:
            if kind == 'desk':
                dragged.move_to_workspace(value)
                self.refresh_snapshot()
                self.redraw_soon()
        elif kind == 'window':
            self.go(value, event.time)
        elif kind == 'close':
            value.close(event.time)
            self.redraw_soon()
        elif kind == 'desk':
            value.activate(event.time)
            self.close()
        elif kind == 'add':
            screen.change_workspace_count(len(screen.get_workspaces()) + 1)
            self.refresh_snapshot()
            self.redraw_soon()
        elif kind == 'remove':
            # The window manager moves the windows of a removed desktop to the last one left.
            workspaces = screen.get_workspaces()
            for index in range(value.get_number(), len(workspaces) - 1):
                for window in screen.get_windows():
                    if usable(window) and window.get_workspace() == workspaces[index + 1]:
                        window.move_to_workspace(workspaces[index])
            screen.change_workspace_count(len(workspaces) - 1)
            self.refresh_snapshot()
            self.redraw_soon()
        else:
            self.close()
        widget.queue_draw()
        return True

    def go(self, window, stamp):
        self.close()
        workspace = window.get_workspace()
        if workspace is not None and workspace != self.current():
            workspace.activate(stamp)
        window.activate(stamp)

    def key(self, widget, event):
        current = self.current()
        found = self.windows(current) if current is not None else []
        if event.keyval == Gdk.KEY_Escape or (event.keyval == Gdk.KEY_Tab and event.state & Gdk.ModifierType.SUPER_MASK):
            self.close()
        elif event.keyval in (Gdk.KEY_Tab, Gdk.KEY_Right) and found:
            self.selected = (self.selected + 1) % len(found)
            widget.queue_draw()
        elif event.keyval == Gdk.KEY_Left and found:
            self.selected = (self.selected - 1) % len(found)
            widget.queue_draw()
        elif event.keyval == Gdk.KEY_Return and found:
            self.go(found[self.selected % len(found)], event.time)
        return True

    def close(self):
        if self.redraw_timer:
            GLib.source_remove(self.redraw_timer)
            self.redraw_timer = 0
        self.backdrop = None
        self.hits = []
        self.snapshot_mru = []
        self.workspaces = []
        self.workspace_windows = {}
        self.dragging = None
        self.pressed = None
        self.last_hover = (None, None)
        if self.win is not None:
            Gdk.Display.get_default().get_default_seat().ungrab()
            win, self.win = self.win, None
            win.destroy()
