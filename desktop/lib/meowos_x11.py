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
            return True
        except (OSError, ValueError, TypeError, error.XError):
            self.failed = True
            return False

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:
                pass
        self.connection = None
        self.atom = None
