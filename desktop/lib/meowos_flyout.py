#!/usr/bin/env python3
"""The Windows-style date flyout: large clock, full date and a month grid."""
import datetime
import time

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from meowos_prefs import clock_format, month_grid, shift_month  # noqa: E402

WIDTH = 318
WEEKDAYS = ('Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su')


def _styled(widget, *names):
    for name in names:
        widget.get_style_context().add_class(name)
    return widget


def _icon_button(icon, tooltip, action):
    button = _styled(Gtk.Button(tooltip_text=tooltip, can_focus=True), 'nav')
    button.add(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU))
    button.get_accessible().set_name(tooltip)
    button.connect('clicked', lambda *_: action())
    return button


class DateFlyout(Gtk.Box):
    def __init__(self, settings, focus_on, set_focus, open_settings):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        _styled(self, 'cos-flyout')
        self.settings = settings
        self.today = datetime.date.today()
        self.selected = self.today
        self.shown = (self.today.year, self.today.month)

        head = _styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL), 'fly-head')
        self.time = _styled(Gtk.Label(xalign=0), 'fly-time')
        self.date = _styled(Gtk.Label(xalign=0), 'fly-date')
        head.add(self.time)
        head.add(self.date)
        self.add(head)

        month = _styled(Gtk.Box(spacing=4), 'fly-month')
        self.title = _styled(Gtk.Button(tooltip_text='Go to today', halign=Gtk.Align.START), 'month-title')
        self.title.connect('clicked', lambda *_: self.go_today())
        month.pack_start(self.title, False, False, 0)
        month.pack_end(_icon_button('pan-down-symbolic', 'Next month', lambda: self.step(1)), False, False, 0)
        month.pack_end(_icon_button('pan-up-symbolic', 'Previous month', lambda: self.step(-1)), False, False, 0)
        self.add(month)

        grid = _styled(Gtk.Grid(column_homogeneous=True, row_spacing=2, column_spacing=2), 'fly-grid')
        first = 6 if settings['week_start'] == 'sunday' else 0
        for column in range(7):
            grid.attach(_styled(Gtk.Label(label=WEEKDAYS[(first + column) % 7]), 'weekday'), column, 0, 1, 1)
        self.days = []
        for index in range(42):
            button = _styled(Gtk.Button(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER), 'day')
            button.connect('clicked', self.pick)
            grid.attach(button, index % 7, index // 7 + 1, 1, 1)
            self.days.append(button)
        self.add(grid)

        foot = _styled(Gtk.Box(spacing=8), 'fly-foot')
        self.focus = _styled(Gtk.ToggleButton(label='Do not disturb', active=focus_on), 'chip')
        self.focus.connect('toggled', lambda w: set_focus(w.get_active()))
        foot.pack_start(self.focus, False, False, 0)
        more = _styled(Gtk.Button(label='Date and time settings'), 'chip')
        more.connect('clicked', lambda *_: open_settings())
        foot.pack_end(more, False, False, 0)
        self.add(foot)

        self._last_time = None
        self._last_date = None
        self.timer = GLib.timeout_add_seconds(1, self.tick)
        self.connect('destroy', self.stop)
        self.tick()
        self.fill()

    def stop(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def tick(self):
        time_text = time.strftime(clock_format(self.settings))
        if time_text != self._last_time:
            self._last_time = time_text
            self.time.set_text(time_text)
        today = datetime.date.today()
        date_text = f'{self.selected:%A}, {self.selected.day} {self.selected:%B %Y}'
        if date_text != self._last_date:
            self._last_date = date_text
            self.date.set_text(date_text)
        if today != self.today:
            self.today = today
            self.fill()
        return True

    def fill(self):
        year, month = self.shown
        self.title.set_label(f'{datetime.date(year, month, 1):%B %Y}')
        for button, day in zip(self.days, month_grid(year, month, self.settings['week_start'])):
            button.day = day
            button.set_label(str(day.day))
            context = button.get_style_context()
            for name, on in (('other', day.month != month), ('today', day == self.today),
                             ('selected', day == self.selected)):
                (context.add_class if on else context.remove_class)(name)
            button.get_accessible().set_name(f'{day:%A} {day.day} {day:%B %Y}')

    def step(self, delta):
        self.shown = shift_month(*self.shown, delta)
        self.fill()

    def go_today(self):
        self.selected = self.today
        self.shown = (self.today.year, self.today.month)
        self.fill()
        self.tick()

    def pick(self, button):
        self.selected = button.day
        self.shown = (button.day.year, button.day.month)
        self.fill()
        self.tick()

    def key(self, event):
        steps = {Gdk.KEY_Page_Up: -1, Gdk.KEY_Page_Down: 1}
        if event.keyval in steps:
            self.step(steps[event.keyval])
            return True
        return False
