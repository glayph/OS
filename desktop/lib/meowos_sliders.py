"""Control Center sliders: an icon inside the round handle, the percentage inside the bar.

Gtk.Scale does the input (drag, click, scroll, keys, accessibility). The bar and
handle are painted here in the theme's colours. Brightness shows the moon and sun
frames from the icon pack (blended between frames); volume draws a speaker.
"""
from __future__ import annotations

import math
import os

import cairo
import gi
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Gdk, Gtk, PangoCairo  # noqa: E402

import meowos_motion_gtk as motion  # noqa: E402

HANDLE = 30          # bar height, and the size of the invisible native knob in the shell CSS
ICONS = os.environ.get('MEOWOS_BRIGHTNESS_ICONS', '/usr/share/meowos/brightness')
MOON_DISC = 112      # width of the moon inside its 128 px frame
MOON_STEPS = tuple(range(0, 51, 5))
SUN_STEPS = (50, 51) + tuple(range(55, 101, 5))


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def brightness_frames(value):
    """[(frame, weight)] to show at 0..100: moon below 50, sun from 50."""
    value = clamp(value, 0, 100)
    if 49 < value < 50:                               # moonset straight into the dusk sun
        return [('moon_50', 50 - value), ('sun_50', value - 49)]
    kind, steps = ('moon', MOON_STEPS) if value < 50 else ('sun', SUN_STEPS)
    below = max(step for step in steps if step <= value)
    if below == value or below == steps[-1]:
        return [(f'{kind}_{below:02d}', 1.0)]
    above = steps[steps.index(below) + 1]
    share = (value - below) / (above - below)
    return [(f'{kind}_{below:02d}', 1 - share), (f'{kind}_{above:02d}', share)]


def waves(value, muted=False):
    """Strength (0..1) of each of the three speaker waves."""
    if muted or value <= 0:
        return (0.0, 0.0, 0.0)
    return tuple(clamp(clamp(value, 0, 100) * 3 / 100 - index) for index in range(3))


FRAMES = {}


def frame(name):
    if name not in FRAMES:
        try:
            FRAMES[name] = cairo.ImageSurface.create_from_png(os.path.join(ICONS, name + '.png'))
        except (OSError, cairo.Error):
            FRAMES[name] = None
    return FRAMES[name]


def draw_brightness(cr, value, alpha=1.0):
    scale = (HANDLE - 2) / MOON_DISC
    frames = brightness_frames(value)
    cr.save()
    cr.scale(scale, scale)
    if len(frames) == 1:
        name, weight = frames[0]
        image = frame(name)
        if image is not None:
            cr.set_source_surface(image, -image.get_width() / 2, -image.get_height() / 2)
            cr.get_source().set_filter(cairo.FILTER_GOOD)
            cr.paint_with_alpha(alpha * weight)
        cr.restore()
        return
    cr.push_group()
    cr.set_operator(cairo.OPERATOR_ADD)               # a true cross-fade between frames
    for name, weight in frames:
        image = frame(name)
        if image is not None:
            cr.set_source_surface(image, -image.get_width() / 2, -image.get_height() / 2)
            cr.get_source().set_filter(cairo.FILTER_GOOD)
            cr.paint_with_alpha(weight)
    cr.pop_group_to_source()
    cr.paint_with_alpha(alpha)
    cr.restore()


def draw_volume(cr, value, colour, muted=False):
    r, g, b, a = colour
    cr.set_source_rgba(r, g, b, a)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.move_to(-11, -3.5)                              # speaker body
    cr.line_to(-7.5, -3.5)
    cr.line_to(-2.5, -8)
    cr.line_to(-2.5, 8)
    cr.line_to(-7.5, 3.5)
    cr.line_to(-11, 3.5)
    cr.close_path()
    cr.fill()
    cr.set_line_width(1.8)
    if muted or value <= 0:
        cr.move_to(2, -3.5)
        cr.line_to(9, 3.5)
        cr.move_to(9, -3.5)
        cr.line_to(2, 3.5)
        cr.stroke()
        return
    for index, strength in enumerate(waves(value)):
        if strength <= 0:
            continue
        spread = math.radians(24 + 24 * strength)
        cr.set_source_rgba(r, g, b, a * (0.35 + 0.65 * strength))
        cr.new_sub_path()
        cr.arc(-2, 0, 4.5 + 4 * index, -spread, spread)
        cr.stroke()


class VectorSlider(Gtk.Scale):
    """A 0..100 slider; kind is 'brightness' or 'volume'."""

    def __init__(self, kind, name, tint, on_tint, animate=True):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL,
                         adjustment=Gtk.Adjustment(value=0, lower=0, upper=100,
                                                   step_increment=1, page_increment=10))
        self.kind = kind
        self.animate = animate
        self.muted = False
        self.unavailable = False
        self.shown = 0.0
        self.moving = False
        self._caption_text = None
        self._caption_layout = None
        self._caption_size = (0, 0)
        self.tint, self.on_tint = (self.rgb(value) for value in (tint, on_tint))
        self.set_draw_value(False)
        self.set_round_digits(0)
        self.set_hexpand(True)
        self.get_accessible().set_name(name)
        self.get_style_context().add_class('vector-slider')
        self.connect('value-changed', lambda *_: self.follow())
        self.connect('map', lambda *_: self.snap())
        self.connect('draw', self.paint)

    @staticmethod
    def rgb(value):
        colour = Gdk.RGBA()
        colour.parse(value)
        return colour.red, colour.green, colour.blue

    def set_unavailable(self):
        """No device behind this control: say so inside the bar."""
        self.unavailable = True
        self.set_sensitive(False)
        self.queue_draw()

    def set_muted(self, muted):
        if muted != self.muted:
            self.muted = muted
            self.queue_draw()

    def snap(self):
        if self.moving:
            motion.driver().cancel(self, 'shown')
            self.moving = False
        self.shown = self.get_value()
        self.queue_draw()

    def follow(self):
        if not self.animate or not self.get_mapped():
            self.snap()
            return
        self.moving = True
        motion.animate(self, 'shown', self.get_value(), 'control.follow', self.draw_at,
                       start=self.shown, done=self.arrived, paint=True)
        self.queue_draw()

    def draw_at(self, value):
        self.shown = max(0.0, min(100.0, value))
        self.queue_draw()

    def arrived(self):
        self.moving = False

    def paint(self, _widget, cr):
        width, height = self.get_allocated_width(), self.get_allocated_height()
        start, end = self.get_slider_range()
        centre, middle, radius = (start + end) / 2, height / 2, HANDLE / 2
        fg = self.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        dark = fg.red + fg.green + fg.blue > 1.5           # light text means a dark theme
        alpha = 1.0 if self.get_sensitive() else 0.4
        rtl = self.get_direction() == Gtk.TextDirection.RTL

        def bar(left, right):
            cr.new_sub_path()
            cr.arc(right - radius, middle, radius, -math.pi / 2, math.pi / 2)
            cr.arc(left + radius, middle, radius, math.pi / 2, 3 * math.pi / 2)
            cr.close_path()
            cr.fill()

        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.10)
        bar(0, width)
        if not self.unavailable:
            cr.set_source_rgba(*self.tint, alpha)         # the fill always wraps the handle
            if rtl:
                bar(centre - radius, width)
            else:
                bar(0, centre + radius)
        self.caption(cr, width, middle, centre, fg, rtl)

        cr.set_source_rgb(*((0.09, 0.09, 0.12) if dark else (1, 1, 1)))
        cr.arc(centre, middle, radius - 1, 0, 2 * math.pi)
        cr.fill()
        cr.save()
        cr.translate(centre, middle)
        cr.arc(0, 0, radius - 1, 0, 2 * math.pi)          # nothing leaves the handle
        cr.clip()
        if self.kind == 'brightness':
            draw_brightness(cr, self.shown, alpha)
        else:
            colour = (0.96, 0.96, 0.98, alpha) if dark else (0.11, 0.11, 0.13, alpha)
            draw_volume(cr, self.shown, colour, self.muted)
        cr.restore()
        cr.set_source_rgba(*((fg.red, fg.green, fg.blue, 0.2) if self.unavailable else (*self.tint, 1.0)))
        cr.set_line_width(2 if self.has_visible_focus() else 1)
        cr.arc(centre, middle, radius - 1, 0, 2 * math.pi)
        cr.stroke()
        return True                                       # replaces the native painting

    def caption(self, cr, width, middle, centre, fg, rtl):
        """A small percentage inside the bar, on whichever side the handle leaves free."""
        if not self.unavailable and not self.get_sensitive():
            return                                        # nothing has been read yet
        text = 'N/A' if self.unavailable else f'{self.get_value():.0f}%'
        if text != self._caption_text or self._caption_layout is None:
            layout = self._caption_layout
            if layout is None:
                layout = self.create_pango_layout(None)
                self._caption_layout = layout
            layout.set_markup(f'<span size="7000" weight="600">{text}</span>', -1)
            self._caption_size = layout.get_pixel_size()
            self._caption_text = text
        layout = self._caption_layout
        wide, tall = self._caption_size
        room = 10
        place = room if rtl else width - wide - room
        covered = (centre - HANDLE / 2 < place + wide + 4) if rtl else (centre + HANDLE / 2 > place - 4)
        if covered and not self.unavailable:
            place = width - wide - room if rtl else room  # move onto the filled part
            cr.set_source_rgba(*self.on_tint, 0.9)
        else:
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.6)
        cr.move_to(place, middle - tall / 2)
        PangoCairo.show_layout(cr, layout)
