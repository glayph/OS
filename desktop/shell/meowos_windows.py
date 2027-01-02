"""Window thumbnails, the dock hover preview and the Alt+Tab switcher.

X11 keeps the pixels of a mapped window (also an obscured one) while a compositor
runs, so those previews are live. A minimized window has no pixels, so it shows the
last picture taken before it was minimized.
"""
import math
import subprocess
from collections import OrderedDict, deque

import cairo
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GdkX11', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, GdkPixbuf, GdkX11, GLib, Gtk, Pango, PangoCairo  # noqa: E402

import meowos_motion_gtk as motion

try:
    gi.require_version('Keybinder', '3.0')
    from gi.repository import Keybinder
except (ValueError, ImportError):      # optional: xfwm4 keeps its own Alt+Tab then
    Keybinder = None

THUMB_W, THUMB_H = 208, 130
TITLE_H = 28                # the title row under a thumbnail
MAX_THUMBNAILS = 32
SKIP = ('WNCK_WINDOW_DOCK', 'WNCK_WINDOW_DESKTOP')
_FONT_CACHE = {}


def _font_desc(size):
    desc = _FONT_CACHE.get(size)
    if desc is None:
        desc = Pango.FontDescription(f'Inter {size}')
        _FONT_CACHE[size] = desc
    return desc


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


def grab_when_free(owner, win, capabilities, give_up=None, owner_events=False, on_grabbed=None):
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
        if seat.grab(win.get_window(), capabilities, owner_events, None, None, None) == Gdk.GrabStatus.SUCCESS:
            if on_grabbed is not None:
                on_grabbed()
            return False
        if give_up is not None and GLib.get_monotonic_time() - began > give_up * 1000000:
            owner.close()
            return False
        return True

    if attempt():
        GLib.timeout_add(16, attempt)


def refresh_later(owner, win, windows):
    """Cached pictures show at once; new ones are read after the panel has finished appearing."""
    def run():
        if owner.win is win:
            owner.thumbs.refresh(windows, win.queue_draw)
        return False
    GLib.timeout_add(180, run)


class Thumbnails:
    """Small cached pictures of windows, newest use first."""

    def __init__(self, screen):
        self.screen = screen
        # A fixed upper bound prevents an old window history from retaining
        # unbounded pixel buffers after long desktop sessions.
        self.cache = OrderedDict()
        self.cache_version = 0
        self.windows_by_xid = {w.get_xid(): w for w in screen.get_windows()}
        self.order = []            # most recently used window ids
        self.active_timer = 0
        self.active_xid = None
        self.queue = deque()       # window ids waiting for a fresh picture
        self.idle = 0
        self.redraw = None
        screen.connect('window-opened', self.on_opened)
        screen.connect('active-window-changed', self.on_active)
        screen.connect('window-closed', self.on_closed)

    def on_opened(self, _screen, window):
        self.windows_by_xid[window.get_xid()] = window
        # A window that never had the focus would otherwise only ever show its icon.
        if usable(window):
            GLib.timeout_add(700, self._grab_new, window.get_xid())

    def _grab_new(self, xid):
        self.grab_xid(xid)
        return False

    def refresh(self, windows, redraw):
        """Fresh pictures of `windows`, without holding up the overview that asked for them."""
        self.redraw = redraw
        self.queue = deque(w.get_xid() for w in windows if not w.is_minimized())
        if self.queue and not self.idle:
            self.idle = GLib.timeout_add(20, self._grab_next)

    def cancel_refresh(self):
        self.queue, self.redraw = deque(), None
        if self.idle:
            GLib.source_remove(self.idle)
            self.idle = 0

    def _grab_next(self):
        if motion.driver().scheduler.active > 0:
            return True
        if self.queue:
            changed = self.grab_xid(self.queue.popleft())
            if changed and self.redraw:
                self.redraw()
        if self.queue:
            return True
        self.idle = 0
        return False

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
        # Reading a whole window back stalls the shell: never in the middle of a drag.
        pointer = Gdk.Display.get_default().get_default_seat().get_pointer()
        if Gdk.get_default_root_window().get_device_position(pointer)[3] & Gdk.ModifierType.BUTTON1_MASK:
            self.active_timer = GLib.timeout_add(450, self._grab_active_later, xid)
            return False
        self.grab_xid(xid)
        return False

    def on_closed(self, _screen, window):
        xid = window.get_xid()
        self.windows_by_xid.pop(xid, None)
        if self.cache.pop(xid, None) is not None:
            self.cache_version += 1
        self.order = [x for x in self.order if x != xid]
        if xid == self.active_xid and self.active_timer:
            GLib.source_remove(self.active_timer)
            self.active_timer = 0
            self.active_xid = None

    def grab_xid(self, xid):
        window = self.windows_by_xid.get(xid)
        if window is None:
            return False
        return bool(self.grab(window))

    def grab(self, window):
        if not usable(window) or window.is_minimized():
            return False
        display = Gdk.Display.get_default()
        Gdk.error_trap_push()
        try:
            foreign = GdkX11.X11Window.foreign_new_for_display(display, window.get_xid())
            if foreign is None or not foreign.is_viewable():
                return False
            w, h = foreign.get_width(), foreign.get_height()
            if w <= 0 or h <= 0:
                return False
            pixbuf = Gdk.pixbuf_get_from_window(foreign, 0, 0, w, h)
            if pixbuf is not None:
                scale = min(THUMB_W / w, THUMB_H / h)
                xid = window.get_xid()
                thumbnail = pixbuf.scale_simple(
                    max(1, int(w * scale)), max(1, int(h * scale)), GdkPixbuf.InterpType.BILINEAR)
                self.cache.pop(xid, None)
                self.cache[xid] = thumbnail
                self.cache_version += 1
                while len(self.cache) > MAX_THUMBNAILS:
                    self.cache.popitem(last=False)
                return True
        except TypeError:       # the window went away between listing and grabbing it
            pass
        finally:
            Gdk.flush()
            Gdk.error_trap_pop_ignored()
        return False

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


def draw_card(cr, widget, window, pixbuf, x, y, dark, note='', w=THUMB_W, h=THUMB_H):
    """A thumbnail fitted into (w, h) with the app icon and window title under it."""
    fg = (0.95, 0.95, 1.0) if dark else (0.08, 0.09, 0.17)
    rounded(cr, x, y, w, h, 8)
    cr.set_source_rgba(*fg, 0.06)
    cr.fill()
    if pixbuf is not None:
        scale = min(w / pixbuf.get_width(), h / pixbuf.get_height())
        pw, ph = pixbuf.get_width() * scale, pixbuf.get_height() * scale
        cr.save()
        rounded(cr, x + (w - pw) / 2, y + (h - ph) / 2, pw, ph, 6)
        cr.clip()
        cr.translate(x + (w - pw) / 2, y + (h - ph) / 2)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
        cr.paint()
        cr.restore()
    else:
        icon = window.get_icon()
        if icon is not None:
            Gdk.cairo_set_source_pixbuf(cr, icon, x + (w - icon.get_width()) // 2, y + (h - icon.get_height()) // 2)
            cr.paint()
    layout = widget.create_pango_layout((note + ' · ' if note else '') + window.get_name())
    layout.set_font_description(_font_desc(9))
    layout.set_ellipsize(Pango.EllipsizeMode.END)
    mini = window.get_mini_icon()
    icon_w = mini.get_width() + 6 if mini is not None else 0
    max_text_w = max(1, int(w - icon_w - 4))
    layout.set_width(max_text_w * Pango.SCALE)
    text_w, text_h = layout.get_pixel_size()
    left = x + max(2, (w - icon_w - text_w) // 2)
    if mini is not None:
        Gdk.cairo_set_source_pixbuf(cr, mini, left, y + h + (TITLE_H - mini.get_height()) // 2)
        cr.paint()
    cr.set_source_rgba(*fg, 0.9)
    cr.move_to(left + icon_w, y + h + (TITLE_H - text_h) // 2)
    PangoCairo.show_layout(cr, layout)


def grid(count, max_w, max_h, card_w, card_h, gap, per_row):
    """(columns, card width, card height) of the largest grid, at most full size, that fits."""
    count = max(1, count)
    best = (min(count, per_row), 64, 40)
    for columns in range(min(count, per_row), 0, -1):
        rows = math.ceil(count / columns)
        scale = min(1.0, (max_w - (columns - 1) * gap) / (columns * card_w),
                    (max_h - (rows - 1) * gap - rows * TITLE_H) / (rows * card_h))
        if scale * card_w > best[1]:
            best = (columns, int(scale * card_w), int(scale * card_h))
    return best


def pointer_monitor():
    display = Gdk.Display.get_default()
    pointer = display.get_default_seat().get_pointer()
    monitor = None
    if pointer is not None:
        _screen, px, py = pointer.get_position()
        monitor = display.get_monitor_at_point(px, py)
    return monitor or display.get_primary_monitor() or display.get_monitor(0)


def place_panel(win, centre_in, width, height):
    """Puts a panel window of (width, height) in the middle of `centre_in`."""
    win.resize(width, height)
    win.move(centre_in.x + (centre_in.width - width) // 2, centre_in.y + (centre_in.height - height) // 2)
    gdk_win = win.get_window()
    if gdk_win is not None and not win.get_screen().is_composited():
        # No alpha without a compositor: cut the corners off the window itself.
        region = cairo.Region(cairo.RectangleInt(0, 16, width, max(1, height - 32)))
        for row in range(16):
            inset = 16 - int((256 - (16 - row - 0.5) ** 2) ** 0.5)
            region.union(cairo.RectangleInt(inset, row, width - 2 * inset, 1))
            region.union(cairo.RectangleInt(inset, height - 1 - row, width - 2 * inset, 1))
        gdk_win.shape_combine_region(region, 0, 0)


def overlay_window(title):
    """An override-redirect window the compositor can blend."""
    win = Gtk.Window(type=Gtk.WindowType.POPUP)
    win.set_title(title)
    visual = win.get_screen().get_rgba_visual()
    if visual and win.get_screen().is_composited():
        win.set_visual(visual)
    win.set_app_paintable(True)
    return win


def paint_panel(cr, width, height, dark, alpha=1.0, clear=True):
    if clear:
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)
    rounded(cr, 0.5, 0.5, width - 1, height - 1, 18)
    base = (0.12, 0.13, 0.22) if dark else (0.98, 0.98, 1.0)
    cr.set_source_rgba(*base, 0.96 * alpha)
    cr.fill_preserve()
    cr.set_source_rgba(1, 1, 1, (0.14 if dark else 0.9) * alpha)
    cr.set_line_width(1)
    cr.stroke()


class Preview:
    """Hovering a dock icon shows its windows; click one to bring it forward."""
    PAD, GAP = 12, 10

    def __init__(self, thumbs, is_dark, bar_height, animations=lambda: True):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.bar_height = bar_height
        self.animations = animations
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
        # When moving across running dock icons, switch the preview immediately.
        if self.win is not None:
            self.show(button, ids)
            return
        self.delay = GLib.timeout_add(220, self.show, button, ids)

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
        y = max(area.y, area.y + area.height - self.bar_height() - height - 8)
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
        if self.animations():
            win.set_opacity(0.0)
        win.show_all()
        if self.animations():
            motion.fade(win, 1.0, 'panel.open', start=0.0)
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
                rounded(cr, x - 4, self.PAD - 4, self.card_w + 8, card_h + TITLE_H + 8, 12)
                cr.set_source_rgba(0.5, 0.45, 1.0, 0.16)
                cr.fill()
            # Do not turn an expose/redraw into a synchronous X11 readback. A
            # missing or stale snapshot is represented by the app icon until
            # the activation debounce has produced a new cached image.
            pixbuf = self.thumbs.cache.get(window.get_xid())
            note = 'Minimized' if window.is_minimized() else ''
            draw_card(cr, widget, window, pixbuf, x, self.PAD, dark, note, self.card_w, card_h)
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

    def index_at(self, x, y=None):
        index = int((x - self.PAD) // (self.card_w + self.GAP))
        if not (0 <= index < len(self.items)):
            return -1
        left = self.PAD + index * (self.card_w + self.GAP)
        if not (left <= x < left + self.card_w):
            return -1
        if y is not None:
            scale = self.card_w / THUMB_W
            card_h = max(60, int(THUMB_H * scale))
            if not (self.PAD <= y < self.PAD + card_h + TITLE_H):
                return -1
        return index

    def motion(self, widget, event):
        index = self.index_at(event.x, event.y)
        if index != self.hover:
            self.hover = index
            widget.queue_draw()

    def press(self, _widget, event):
        windows = self.items
        index = self.index_at(event.x, event.y)
        if index < 0:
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
    """Alt+Tab: a small panel of window previews on the monitor in use."""
    PAD, GAP, PER_ROW, CARD_W, CARD_H = 12, 8, 6, 184, 115
    PAGE = 12                   # further windows are on the following pages

    def __init__(self, thumbs, is_dark, animations):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.animations = animations
        self.win = None
        self.items = []
        self.index = 0
        self.frames = 0
        self.columns = 1
        self._dirty = False
        self._draw_idle = 0
        self._grabbed = False
        self._static_surface = None
        self._static_key = None
        if Keybinder is not None:
            Keybinder.init()
            release(('<Alt>Tab', '<Alt><Shift>Tab'))
            bind_soon('<Alt>Tab', lambda *_: self.step(1))
            bind_soon('<Alt><Shift>Tab', lambda *_: self.step(-1))

    def _mark_dirty(self):
        if self.win is None:
            return
        if not self._dirty:
            self._dirty = True
            if not self._draw_idle:
                self._draw_idle = GLib.idle_add(self._flush_draw)

    def _flush_draw(self):
        self._draw_idle = 0
        if self._dirty and self.win is not None:
            self._dirty = False
            self.win.queue_draw()
        else:
            self._dirty = False
        return False

    def _on_grabbed(self):
        self._grabbed = True

    def _on_grab_broken(self, _widget, _event):
        if self.win is not None:
            self.close()
        return False

    def step(self, delta):
        if self.win is None:
            self.open(delta)
        else:
            shown = self.page()
            self.index = (self.index + delta) % len(self.items)
            if self.index not in shown:
                self.jump()
                refresh_later(self, self.win, [self.items[i] for i in self.page()])
            else:
                self.aim()
            self._mark_dirty()

    def jump(self):
        """The highlight moves to the selection at once (a new page, a new panel)."""
        if self.win is not None:
            motion.driver().cancel(self.win, 'glide_x')
            motion.driver().cancel(self.win, 'glide_y')
        self.glide = list(self.cell(self.index))

    def aim(self):
        """Springs the highlight to the selection; a new choice mid-way keeps its speed."""
        target = self.cell(self.index)
        drv = motion.driver()
        for axis, name in enumerate(('glide_x', 'glide_y')):
            running = drv.scheduler.get(self.win, name)
            velocity = running.velocity if running is not None else 0.0
            if target[axis] == self.glide[axis] and velocity == 0:
                continue

            def draw(value, axis=axis):
                self.glide[axis] = value
                self._mark_dirty()

            motion.animate(self.win, name, target[axis], 'focus.shift', draw,
                           start=self.glide[axis], paint=True)

    def cell(self, index):
        row, column = divmod(index % self.PAGE, self.columns)
        return (self.PAD + column * (self.card_w + self.GAP),
                self.PAD + row * (self.card_h + TITLE_H + self.GAP))

    def page(self):
        start = self.index - self.index % self.PAGE
        return range(start, min(start + self.PAGE, len(self.items)))

    def open(self, delta):
        self.items = self.thumbs.mru()
        monitor = pointer_monitor()
        if not self.items or monitor is None:
            self.items = []
            return
        active = self.thumbs.screen.get_active_window()
        self.index = (delta % len(self.items)) if active in self.items else 0
        area = monitor.get_geometry()
        self.columns, self.card_w, self.card_h = grid(
            min(len(self.items), self.PAGE), area.width * 9 // 10 - 2 * self.PAD, area.height * 8 // 10 - 2 * self.PAD,
            self.CARD_W, self.CARD_H, self.GAP, self.PER_ROW)
        rows = math.ceil(min(len(self.items), self.PAGE) / self.columns)
        width = 2 * self.PAD + self.columns * (self.card_w + self.GAP) - self.GAP
        height = 2 * self.PAD + rows * (self.card_h + TITLE_H + self.GAP) - self.GAP
        self.glide = list(self.cell(0 if active in self.items else self.index))
        self.shown = GLib.get_monotonic_time()
        self.moved = None          # hovering selects only once the pointer really moves
        self._dirty = False
        self._grabbed = False
        self._static_surface = None
        self._static_key = None
        win = overlay_window('meowos-switcher')
        win.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK
                       | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        win.connect('draw', self.draw)
        win.connect('key-press-event', self.key)
        win.connect('key-release-event', self.release)
        win.connect('grab-broken-event', self._on_grab_broken)
        win.connect('motion-notify-event', self.motion)
        win.connect('button-press-event', self.click)
        # A quick Alt+Tab only switches windows: the panel appears if Alt stays held.
        win.set_opacity(0 if self.animations() else 1)
        place_panel(win, area, width, height)
        win.show_all()
        place_panel(win, area, width, height)
        self.win = win
        refresh_later(self, win, [self.items[i] for i in self.page()])
        # No time limit: releasing Alt always ends the switcher (see frame).
        grab_when_free(self, win, Gdk.SeatCapabilities.ALL, on_grabbed=self._on_grabbed)
        if self.frames:
            GLib.source_remove(self.frames)
        self.revealed = False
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
        if not self.revealed and GLib.get_monotonic_time() - self.shown >= 60000:
            self.revealed = True
            if self.animations():
                motion.fade(self.win, 1.0, 'switcher.reveal', start=0.0)
        if self.revealed and self._grabbed:
            self.frames = 0
            return False
        return True

    def draw(self, widget, cr):
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        dark = self.is_dark()
        page = self.page()
        page_key = tuple(
            (self.items[i].get_xid(), self.items[i].is_minimized(), self.items[i].get_name())
            for i in page
        )
        scale_factor = max(1, widget.get_scale_factor())
        static_key = (page_key, dark, width, height, self.card_w, self.card_h, self.thumbs.cache_version, scale_factor)
        if self._static_surface is None or self._static_key != static_key:
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, width * scale_factor), max(1, height * scale_factor))
            surface.set_device_scale(scale_factor, scale_factor)
            scr = cairo.Context(surface)
            paint_panel(scr, width, height, dark)
            for index in page:
                window = self.items[index]
                draw_card(scr, widget, window, self.thumbs.cache.get(window.get_xid()), *self.cell(index), dark,
                          'Minimized' if window.is_minimized() else '', self.card_w, self.card_h)
            self._static_surface = surface
            self._static_key = static_key
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_surface(self._static_surface, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        x, y = self.glide
        rounded(cr, x - 4, y - 4, self.card_w + 8, self.card_h + TITLE_H + 8, 11)
        cr.set_source_rgba(0.45, 0.40, 1.0, 0.22)
        cr.fill_preserve()
        cr.set_source_rgba(0.55, 0.50, 1.0, 0.95)
        cr.set_line_width(1.5)
        cr.stroke()
        return True

    def index_at(self, x, y):
        for index in self.page():
            left, top = self.cell(index)
            if left <= x < left + self.card_w and top <= y < top + self.card_h + TITLE_H:
                return index
        return -1

    def motion(self, _widget, event):
        if self.win is None:            # fading out
            return True
        if self.moved is None:
            self.moved = (event.x_root, event.y_root)
        elif (event.x_root, event.y_root) != self.moved:
            index = self.index_at(event.x, event.y)
            if index >= 0 and index != self.index:
                self.index = index
                self.aim()
        return True

    def click(self, _widget, event):
        index = self.index_at(event.x, event.y)
        if index >= 0:
            self.index = index
            self.commit()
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
            # Go to the window's desktop first, so that activating it never drags it to this one.
            workspace = target.get_workspace()
            if workspace is not None and workspace != self.thumbs.screen.get_active_workspace():
                workspace.activate(stamp)
            target.activate(stamp)

    def close(self):
        if self.frames:
            GLib.source_remove(self.frames)
            self.frames = 0
        if self._draw_idle:
            GLib.source_remove(self._draw_idle)
            self._draw_idle = 0
        self._dirty = False
        self._grabbed = False
        self._static_surface = None
        self._static_key = None
        self.thumbs.cancel_refresh()
        if self.win is not None:
            Gdk.Display.get_default().get_default_seat().ungrab()
            win, self.win = self.win, None
            motion.driver().cancel(win)
            if self.animations() and win.get_opacity() > 0:
                motion.fade(win, 0.0, 'panel.close', done=win.destroy)
            else:
                self.items = []
                win.destroy()


class TaskView:
    """Super+Tab: a compact panel with this desktop's windows and a strip of all desktops.

    Click a window or desktop to go there, drag a window onto a desktop to move it, click
    outside to leave. Ctrl+Super+arrows stay with the window manager.
    """
    PAD, GAP, PER_ROW, CARD_W, CARD_H = 14, 10, 5, THUMB_W, THUMB_H
    DESK_W, DESK_H, DESK_GAP = 104, 52, 8

    def __init__(self, thumbs, is_dark, animations=lambda: True):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.animations = animations
        self.win = None
        self.hits = []             # (x, y, w, h, kind, value), later entries are on top
        self.pointer = (-1, -1)
        self.dragging = None
        self.pressed = None
        self.selected = 0
        self.last_hover = (None, None)
        self.redraw_timer = 0
        self._draw_pending = False
        self._draw_idle = 0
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
        monitor = pointer_monitor()
        if monitor is None:
            return
        self.area = monitor.get_geometry()
        self.refresh_snapshot()
        self.selected = 0
        self.dragging = None
        self.pressed = None
        self.pointer = (-1, -1)
        self.last_hover = (None, None)
        win = overlay_window('meowos-taskview')
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                       | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        win.connect('draw', self.draw)
        win.connect('key-press-event', self.key)
        win.connect('button-press-event', self.press)
        win.connect('button-release-event', self.drop)
        win.connect('motion-notify-event', self.motion)
        self.win = win
        self.relayout()
        if self.animations():
            win.set_opacity(0.0)
        win.show_all()
        if self.animations():
            motion.fade(win, 1.0, 'panel.open', start=0.0)
        self.relayout()
        refresh_later(self, win, self.snapshot_mru)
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

    def relayout(self):
        """Sizes the panel to what it shows, so that it covers no more screen than needed."""
        found = self.windows(self.current())
        max_w = self.area.width * 9 // 10 - 2 * self.PAD
        self.columns, self.card_w, self.card_h = grid(
            len(found), max_w, self.area.height * 8 // 10 - self.DESK_H - 40,
            self.CARD_W, self.CARD_H, self.GAP, self.PER_ROW)
        slots = len(self.workspaces) + 1
        self.desk_w = max(24, min(self.DESK_W, (max_w - (slots - 1) * self.DESK_GAP) // max(1, slots)))
        strip = slots * (self.desk_w + self.DESK_GAP) - self.DESK_GAP
        cards = min(self.columns, len(found)) * (self.card_w + self.GAP) - self.GAP if found else 260
        rows = math.ceil(len(found) / self.columns) if found else 0
        self.cards_h = rows * (self.card_h + TITLE_H + self.GAP) - self.GAP if found else 56
        self.width = 2 * self.PAD + max(strip, cards)
        self.height = 2 * self.PAD + self.cards_h + 12 + self.DESK_H + 20
        place_panel(self.win, self.area, self.width, self.height)

    def on_window_change(self, *_args):
        if self.win is not None:
            self.refresh_snapshot()
            self.relayout()
            self.win.queue_draw()

    def on_workspace_change(self, *_args):
        self.on_window_change()

    def draw(self, widget, cr):
        dark = self.is_dark()
        fg = (0.95, 0.95, 1.0) if dark else (0.08, 0.09, 0.17)
        paint_panel(cr, self.width, self.height, dark)
        self.hits = []
        current = self.current()
        found = self.windows(current)
        for index, window in enumerate(found):
            row, column = divmod(index, self.columns)
            in_row = min(self.columns, len(found) - row * self.columns)
            x = (self.width - in_row * (self.card_w + self.GAP) + self.GAP) // 2 + column * (self.card_w + self.GAP)
            y = self.PAD + row * (self.card_h + TITLE_H + self.GAP)
            box = (x - 4, y - 4, self.card_w + 8, self.card_h + TITLE_H + 8)
            hover = self.inside(box)
            if hover or index == self.selected:
                rounded(cr, *box, 11)
                cr.set_source_rgba(0.45, 0.40, 1.0, 0.22)
                cr.fill()
            draw_card(cr, widget, window, self.thumbs.cache.get(window.get_xid()), x, y, dark,
                      'Minimized' if window.is_minimized() else '', self.card_w, self.card_h)
            self.hits.append((*box, 'window', window))
            if hover:
                self.cross(cr, x + self.card_w - 10, y + 10, 'close', window)
        if not found:
            self.text(cr, widget, 'No open windows', self.width // 2, self.PAD + 18, fg, 11)

        count = len(self.workspaces)
        slots = count + 1
        x = (self.width - slots * (self.desk_w + self.DESK_GAP) + self.DESK_GAP) // 2
        y = self.PAD + self.cards_h + 12
        for index, workspace in enumerate(self.workspaces):
            box = (x, y, self.desk_w, self.DESK_H)
            rounded(cr, *box, 9)
            cr.set_source_rgba(*fg, 0.14 if self.inside(box) else 0.06)
            cr.fill_preserve()
            if workspace == current:
                cr.set_source_rgb(0.45, 0.40, 1.0)
                cr.set_line_width(1.5)
                cr.stroke()
            else:
                cr.new_path()
            icons = [w.get_mini_icon() for w in self.windows(workspace)]
            icons = [i for i in icons if i is not None][:max(0, (self.desk_w - 8) // 20)]
            ix = x + (self.desk_w - len(icons) * 20 + 4) // 2
            for icon in icons:
                Gdk.cairo_set_source_pixbuf(cr, icon, ix, y + (self.DESK_H - icon.get_height()) // 2)
                cr.paint()
                ix += 20
            self.text(cr, widget, str(index + 1), x + self.desk_w // 2, y + self.DESK_H + 3, fg, 8)
            self.hits.append((*box, 'desk', workspace))
            if count > 1 and self.inside(box):
                self.cross(cr, x + self.desk_w - 10, y + 10, 'remove', workspace)
            x += self.desk_w + self.DESK_GAP
        box = (x, y, self.desk_w, self.DESK_H)
        rounded(cr, *box, 9)
        cr.set_source_rgba(*fg, 0.14 if self.inside(box) else 0.04)
        cr.fill()
        self.text(cr, widget, '+', x + self.desk_w // 2, y + 12, fg, 17)
        self.hits.append((*box, 'add', None))

        if self.dragging is not None:
            draw_card(cr, widget, self.dragging, self.thumbs.cache.get(self.dragging.get_xid()),
                      self.pointer[0] - 48, self.pointer[1] - 30, dark, '', 96, 60)
        return True

    def inside(self, box):
        x, y, w, h = box
        return x <= self.pointer[0] < x + w and y <= self.pointer[1] < y + h

    def cross(self, cr, x, y, kind, value):
        cr.arc(x, y, 9, 0, 2 * math.pi)
        cr.set_source_rgb(0.92, 0.28, 0.33)
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(1.6)
        for dx in (-3.5, 3.5):
            cr.move_to(x - dx, y - 3.5)
            cr.line_to(x + dx, y + 3.5)
        cr.stroke()
        self.hits.append((x - 10, y - 10, 20, 20, kind, value))

    @staticmethod
    def text(cr, widget, value, centre, y, colour, size):
        layout = widget.create_pango_layout(value)
        layout.set_font_description(_font_desc(size))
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
            self.refresh_snapshot()
            self.relayout()
            self.win.queue_draw()
        return False

    def _queue_draw_coalesced(self):
        if self.win is None or self._draw_pending:
            return
        self._draw_pending = True
        self._draw_idle = GLib.idle_add(self._flush_draw)

    def _flush_draw(self):
        self._draw_idle = 0
        pending = self._draw_pending
        self._draw_pending = False
        if pending and self.win is not None:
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
            self._queue_draw_coalesced()

    def press(self, _widget, event):
        if not (0 <= event.x < self.width and 0 <= event.y < self.height):
            self.close()
            return True
        kind, value = self.hit(event.x, event.y)
        self.pointer = (event.x, event.y)
        self.pressed = (value, event.x, event.y) if kind == 'window' and event.button == 1 else None
        return True

    def drop(self, widget, event):
        if self.win is None:
            return True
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
        widget.queue_draw()
        return True

    def go(self, window, stamp):
        current = self.current()
        self.close()
        workspace = window.get_workspace()
        if workspace is not None and workspace != current:
            workspace.activate(stamp)
        window.activate(stamp)

    def key(self, widget, event):
        current = self.current()
        found = self.windows(current) if current is not None else []
        if event.keyval == Gdk.KEY_Escape or (event.keyval == Gdk.KEY_Tab and event.state & Gdk.ModifierType.SUPER_MASK):
            self.close()
        elif found and event.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Right, Gdk.KEY_Left,
                                        Gdk.KEY_Down, Gdk.KEY_Up):
            step = {Gdk.KEY_Tab: 1, Gdk.KEY_Right: 1, Gdk.KEY_ISO_Left_Tab: -1, Gdk.KEY_Left: -1,
                    Gdk.KEY_Down: self.columns, Gdk.KEY_Up: -self.columns}[event.keyval]
            self.selected = (self.selected + step) % len(found)
            widget.queue_draw()
        elif event.keyval == Gdk.KEY_Return and found:
            self.go(found[self.selected % len(found)], event.time)
        return True

    def close(self):
        if self.redraw_timer:
            GLib.source_remove(self.redraw_timer)
            self.redraw_timer = 0
        if self._draw_idle:
            GLib.source_remove(self._draw_idle)
            self._draw_idle = 0
        self._draw_pending = False
        self.thumbs.cancel_refresh()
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
            if self.animations():
                # The picture on screen stays while it fades; it no longer takes input or redraws.
                for handler in (self.draw, self.key, self.press, self.drop, self.motion):
                    win.disconnect_by_func(handler)
                motion.fade(win, 0.0, 'panel.close', done=win.destroy)
            else:
                win.destroy()


class SnapPicker:
    """The rest of Snap Assist: after a window takes one side, offer the others for the free side."""
    PAD, GAP, PER_ROW, CARD_W, CARD_H = 12, 8, 3, 184, 115

    def __init__(self, thumbs, is_dark):
        self.thumbs = thumbs
        self.is_dark = is_dark
        self.win = None
        self.items = []
        self.index = 0
        self.timeout = 0

    def open(self, windows, free, place):
        """`free` is the empty part of the screen; `place(window, time)` puts a window there."""
        self.close()
        self.items = windows[:9]
        if not self.items:
            return
        self.place = place
        self.index = 0
        self.columns, self.card_w, self.card_h = grid(
            len(self.items), free.width - 4 * self.PAD, free.height - 4 * self.PAD,
            self.CARD_W, self.CARD_H, self.GAP, self.PER_ROW)
        rows = math.ceil(len(self.items) / self.columns)
        width = 2 * self.PAD + self.columns * (self.card_w + self.GAP) - self.GAP
        height = 2 * self.PAD + rows * (self.card_h + TITLE_H + self.GAP) - self.GAP
        win = overlay_window('meowos-snap-picker')
        win.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.BUTTON_PRESS_MASK
                       | Gdk.EventMask.POINTER_MOTION_MASK)
        win.connect('draw', self.draw)
        win.connect('key-press-event', self.key)
        win.connect('button-press-event', self.click)
        win.connect('motion-notify-event', self.motion)
        place_panel(win, free, width, height)
        win.show_all()
        place_panel(win, free, width, height)
        self.win = win
        self.thumbs.refresh(self.items, win.queue_draw)
        grab_when_free(self, win, Gdk.SeatCapabilities.ALL, give_up=2)
        self.timeout = GLib.timeout_add_seconds(30, self.close)

    def cell(self, index):
        row, column = divmod(index, self.columns)
        return (self.PAD + column * (self.card_w + self.GAP),
                self.PAD + row * (self.card_h + TITLE_H + self.GAP))

    def index_at(self, x, y):
        for index in range(len(self.items)):
            left, top = self.cell(index)
            if left <= x < left + self.card_w and top <= y < top + self.card_h + TITLE_H:
                return index
        return -1

    def draw(self, widget, cr):
        dark = self.is_dark()
        paint_panel(cr, widget.get_allocated_width(), widget.get_allocated_height(), dark)
        x, y = self.cell(self.index)
        rounded(cr, x - 4, y - 4, self.card_w + 8, self.card_h + TITLE_H + 8, 11)
        cr.set_source_rgba(0.45, 0.40, 1.0, 0.22)
        cr.fill()
        for index, window in enumerate(self.items):
            draw_card(cr, widget, window, self.thumbs.cache.get(window.get_xid()), *self.cell(index), dark,
                      'Minimized' if window.is_minimized() else '', self.card_w, self.card_h)
        return True

    def motion(self, widget, event):
        index = self.index_at(event.x, event.y)
        if index >= 0 and index != self.index:
            self.index = index
            widget.queue_draw()
        return True

    def click(self, _widget, event):
        self.choose(self.index_at(event.x, event.y), event.time)
        return True

    def key(self, widget, event):
        if event.keyval in (Gdk.KEY_Tab, Gdk.KEY_Right):
            self.index = (self.index + 1) % len(self.items)
            widget.queue_draw()
        elif event.keyval == Gdk.KEY_Down:
            self.index = (self.index + self.columns) % len(self.items)
            widget.queue_draw()
        elif event.keyval in (Gdk.KEY_ISO_Left_Tab, Gdk.KEY_Left):
            self.index = (self.index - 1) % len(self.items)
            widget.queue_draw()
        elif event.keyval == Gdk.KEY_Up:
            self.index = (self.index - self.columns) % len(self.items)
            widget.queue_draw()
        else:
            self.choose(self.index if event.keyval == Gdk.KEY_Return else -1, event.time)
        return True

    def choose(self, index, stamp):
        """Index -1 (Escape or a click elsewhere) just closes."""
        window = self.items[index] if 0 <= index < len(self.items) else None
        self.close()
        if window is not None and window in self.thumbs.screen.get_windows():
            self.place(window, stamp)

    def close(self):
        if self.timeout:
            GLib.source_remove(self.timeout)
            self.timeout = 0
        if self.win is not None:
            self.thumbs.cancel_refresh()
            Gdk.Display.get_default().get_default_seat().ungrab()
            win, self.win = self.win, None
            win.destroy()
        self.items = []
        return False
