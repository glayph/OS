"""Small GTK window-layout helpers shared by Meow OS desktop applications."""

COMPACT_BREAKPOINT = 620


def is_compact_layout(width, breakpoint=COMPACT_BREAKPOINT):
    """Whether the window is too narrow for a labelled navigation sidebar."""
    return int(width) < int(breakpoint)


def sidebar_width(width, preferred=208, minimum=128):
    """Return an icon-rail width on compact screens and a bounded sidebar otherwise."""
    width = max(1, int(width))
    if is_compact_layout(width):
        return min(80, max(64, int(width * 0.24)))
    return min(int(preferred), max(int(minimum), int(width * 0.25)))


def fit_window_size(screen, requested_width, requested_height, horizontal_padding=32, vertical_padding=40, monitor=None):
    """Keep a requested startup size inside the active monitor's usable work area.

    A window manager may honour the default size literally. Using the work area
    rather than the full monitor geometry prevents windows from opening beneath
    panels/docks or beyond the visible edge on smaller displays.
    """
    requested = (max(1, int(requested_width)), max(1, int(requested_height)))
    if screen is None:
        return requested

    try:
        count = int(screen.get_n_monitors())
        if count <= 0:
            return requested
        if monitor is None:
            monitor = int(screen.get_primary_monitor())
            get_display = getattr(screen, 'get_display', None)
            if callable(get_display):
                display = get_display()
                get_pointer = getattr(display, 'get_pointer', None)
                get_at_point = getattr(screen, 'get_monitor_at_point', None)
                if callable(get_pointer) and callable(get_at_point):
                    ptr = get_pointer()
                    if len(ptr) >= 3:
                        at_ptr = int(get_at_point(int(ptr[1]), int(ptr[2])))
                        if 0 <= at_ptr < count:
                            monitor = at_ptr
        else:
            monitor = int(monitor)
        if monitor < 0 or monitor >= count:
            monitor = 0
        get_workarea = getattr(screen, 'get_monitor_workarea', None)
        area = get_workarea(monitor) if callable(get_workarea) else screen.get_monitor_geometry(monitor)
        available_width = max(1, int(area.width) - max(0, int(horizontal_padding)))
        available_height = max(1, int(area.height) - max(0, int(vertical_padding)))
    except (AttributeError, IndexError, TypeError, ValueError):
        return requested

    return min(requested[0], available_width), min(requested[1], available_height)


def edge_strut(areas, area, size, edge, screen_height):
    """Space a bar of `size` reserves at the top or bottom of `area`, as an EWMH strut.

    Struts are measured from the edge of the whole X screen, so reserving one for a monitor
    that has another monitor beyond that edge would also block that other monitor: then 0.
    """
    def beyond(other):
        if other.x >= area.x + area.width or area.x >= other.x + other.width:
            return False
        if edge == 'top':
            return other.y + other.height <= area.y
        return other.y >= area.y + area.height

    if any(beyond(other) for other in areas):
        return 0
    return area.y + size if edge == 'top' else screen_height - (area.y + area.height) + size


def theme_request_path(username, state_dir='/var/tmp'):
    """Return a per-user, non-privileged lock-screen theme request path."""
    import re
    import os

    username = str(username or '')
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', username):
        raise ValueError('invalid account name')
    return os.path.join(state_dir, f'meowos-theme-request-{username}')


def write_theme_request(username, mode, state_dir='/var/tmp'):
    """Publish a light/dark request for that user's already-running session."""
    import fcntl
    import os
    import stat

    if mode not in ('light', 'dark'):
        raise ValueError('theme request must be light or dark')
    path = theme_request_path(username, state_dir)
    flags = os.O_WRONLY | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    fd = os.open(path, flags, 0o666)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('theme request target must be a regular file')
        # The greeter and the logged-in user's dock are different Unix users.
        # The request carries no privileged command, only a validated enum.
        try:
            os.fchmod(fd, 0o666)
        except PermissionError:
            pass
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.ftruncate(fd, 0)
        os.write(fd, (mode + '\n').encode('ascii'))
    finally:
        os.close(fd)
    return path


def consume_theme_request(username, state_dir='/var/tmp'):
    """Read and clear one validated request; safe to call on every file event."""
    import fcntl
    import os
    import stat

    path = theme_request_path(username, state_dir)
    flags = os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        fcntl.flock(fd, fcntl.LOCK_EX)
        with os.fdopen(fd, 'r+', encoding='ascii', closefd=False) as request:
            mode = request.read(16).strip().lower()
            request.seek(0)
            request.truncate()
    except (OSError, UnicodeError):
        return None
    finally:
        os.close(fd)
    return mode if mode in ('light', 'dark') else None
