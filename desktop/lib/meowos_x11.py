"""Small persistent X11 property publisher for the Meow OS Dock.

Batching properties through one X connection avoids starting one xprop process
per application window whenever the floating Dock moves or its buttons change.
"""
from __future__ import annotations

try:
    from Xlib import X, Xatom, display, error
except ImportError:  # The Dock retains a subprocess fallback on minimal systems.
    X = Xatom = display = error = None


class DockTargetPublisher:
    def __init__(self):
        self.connection = None
        self.atom = None
        self._atoms = {}
        self.failed = False
        if display is None:
            return
        try:
            self.connection = display.Display()
            self.connection.set_error_handler(self._on_error)
            self.atom = self.connection.intern_atom('_MEOWOS_DOCK_TARGET')
            self.connection.sync()
        except Exception:
            self.close()

    def _on_error(self, _error, _request):
        # A window can disappear between Wnck enumeration and the X request.
        # Ignore that one target instead of taking down the shell's main loop.
        self.failed = True

    def publish(self, targets):
        """Write {window_xid: (x, y)} in one batch; return False if unavailable."""
        if self.connection is None or self.atom is None:
            return False
        self.failed = False
        try:
            for xid, point in targets.items():
                window = self.connection.create_resource_object('window', int(xid))
                x, y = (int(value) & 0xffffffff for value in point)
                window.change_property(self.atom, Xatom.CARDINAL, 32,
                                       [x, y], X.PropModeReplace)
            self.connection.sync()
            # Per-window BadWindow errors are expected if an app exits during
            # the batch; valid targets are still published and the next Dock
            # refresh will reconcile the remaining windows.
            self.failed = False
            return True
        except (OSError, ValueError, TypeError, error.XError):
            self.failed = True
            return False

    def flag(self, xid, name, on):
        """Sets or removes a CARDINAL 1 property that picom rules can match."""
        if self.connection is None:
            return
        try:
            window = self.connection.create_resource_object('window', int(xid))
            atom = self._atoms.get(name)
            if atom is None:
                atom = self._atoms[name] = self.connection.intern_atom(name)
            if on:
                window.change_property(atom, Xatom.CARDINAL, 32, [1], X.PropModeReplace)
            else:
                window.delete_property(atom)
            self.connection.flush()
        except (OSError, ValueError, TypeError, error.XError):
            self.failed = True

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:
                pass
        self.connection = None
        self.atom = None
        self._atoms.clear()


class WindowShaper:
    """Sets a window's bounding shape straight through Xlib.

    Gdk.Window.shape_combine_region() had no effect on the composited shell windows
    (checked with XShape queries), which left the margins inside the blur.
    """

    def __init__(self):
        self.connection = None
        if display is None:
            return
        try:
            from Xlib.ext import shape
            self.shape = shape
            self.connection = display.Display()
            self.connection.set_error_handler(lambda *_: None)     # the window may just have closed
            if not self.connection.has_extension('SHAPE'):
                self.connection.close()
                self.connection = None
        except Exception:
            self.connection = None

    def apply(self, xid, rectangles):
        """rectangles: [(x, y, width, height)] in device pixels, or None for the whole window."""
        if self.connection is None:
            return False
        try:
            window = self.connection.create_resource_object('window', int(xid))
            if rectangles is None:
                window.shape_mask(self.shape.SO.Set, self.shape.SK.Bounding, 0, 0, X.NONE)
            else:
                window.shape_rectangles(self.shape.SO.Set, self.shape.SK.Bounding, X.Unsorted, 0, 0, rectangles)
            self.connection.sync()
        except (OSError, ValueError, TypeError, error.XError):
            return False
        return True
