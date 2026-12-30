#!/usr/bin/env python3
"""One validated store for every Meow OS customisation, plus small pure helpers."""
from __future__ import annotations

import datetime
import fcntl
import json
import os
import re
import tempfile

import meowos_tiles

# key: (default, allowed values). A bool default accepts only booleans.
OPTIONS = {
    'size': ('compact', ('compact', 'medium', 'large')),
    'float': (True, None),
    'animations': (True, None),
    'reduced_motion': (False, None),
    'focus_blur': (False, None),
    'frosted': (True, None),
    'glass': ('standard', ('off', 'standard', 'full')),     # 'off' is from older versions
    'clock24': (True, None),
    'night': (False, None),
    'dock_align': ('center', ('center', 'left')),
    'bar_height': ('compact', ('compact', 'normal', 'large')),
    'clock_position': ('left', ('left', 'center', 'right')),
    'show_date': (True, None),
    'show_seconds': (False, None),
    'week_start': ('sunday', ('sunday', 'monday')),
    'corners': ('round', ('round', 'soft', 'square')),
    'opacity': ('100', ('70', '85', '100')),
    'tiles': (meowos_tiles.DEFAULT, None),
}
DEFAULTS = {key: default for key, (default, _allowed) in OPTIONS.items()}
BAR_HEIGHTS = {'compact': 25, 'normal': 30, 'large': 36}
CORNER_SCALE = {'round': 1.0, 'soft': 0.5, 'square': 0.0}
# Plain-text files that meowos-theme reads, with the values each accepts.
THEME_FILES = {
    'mode': r'light|dark|auto',
    'accent': r'#[0-9a-fA-F]{6}',
    'surface-style': r'glass-hybrid|neu-hybrid|retro',
    'scale': r'auto|100|110|125|150|175|200',
    'cursor-size': r'24|32|48',
    'window-buttons': r'left|right',
    'profile': r'eco|balanced|smooth|auto',
}


def config_dir():
    return os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'meowos')


def clean(data):
    """Keep only known keys holding allowed values."""
    result = {}
    if not isinstance(data, dict):
        return result
    for key, (default, allowed) in OPTIONS.items():
        value = data.get(key)
        if key == 'tiles':
            layout = meowos_tiles.clean(value)
            if layout is not None:
                result[key] = layout
        elif isinstance(default, bool):
            if isinstance(value, bool):
                result[key] = value
        elif isinstance(value, str) and value in allowed:
            result[key] = value
    # "Glass effect: Off" used to be the way to switch frosted glass off.
    if result.get('glass') == 'off':
        result.setdefault('frosted', False)
        result['glass'] = 'standard'
    return result


def _read_json(path, fallback):
    try:
        with open(path, encoding='utf-8') as handle:
            return json.load(handle)
    except ValueError:
        try:
            os.replace(path, path + '.bak')
        except OSError:
            pass
        return fallback
    except OSError:
        return fallback


def write_text_atomic(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.prefs.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


_LOAD_CACHE = {}


def _invalidate_load_cache(path):
    for key in [k for k in _LOAD_CACHE if k[0] == path]:
        _LOAD_CACHE.pop(key, None)


def load(conf=None):
    path = os.path.join(conf or config_dir(), 'settings.json')
    try:
        stat = os.stat(path)
        key = (path, stat.st_mtime_ns, stat.st_size)
    except OSError:
        return dict(DEFAULTS)
    cached = _LOAD_CACHE.get(key)
    if cached is not None:
        return dict(cached)
    stored = _read_json(path, {})
    result = {**DEFAULTS, **clean(stored)}
    _LOAD_CACHE[key] = result
    return dict(result)


def save(key, value, conf=None):
    folder = conf or config_dir()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'settings.json')
    lock_path = path + '.lock'
    with open(lock_path, 'a+', encoding='utf-8') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        data = _read_json(path, {})
        if not isinstance(data, dict):
            data = {}
        data[key] = value
        write_text_atomic(path, json.dumps(data))
        _invalidate_load_cache(path)


def export_profile(conf=None):
    conf = conf or config_dir()
    files = {}
    for name, pattern in THEME_FILES.items():
        try:
            with open(os.path.join(conf, name), encoding='utf-8') as handle:
                value = handle.read().strip()
        except OSError:
            continue
        if re.fullmatch(pattern, value):
            files[name] = value
    pins = _read_json(os.path.join(conf, 'dock.json'), None)
    profile = {'meowos_profile': 1, 'settings': clean(_read_json(os.path.join(conf, 'settings.json'), {})),
               'theme': files}
    if isinstance(pins, list):
        profile['pins'] = [p for p in pins if isinstance(p, str)]
    return profile


def import_profile(profile, conf=None):
    """Apply an exported profile. Unknown keys and unsafe values are ignored."""
    version = profile.get('meowos_profile') if isinstance(profile, dict) else None
    if isinstance(version, bool) or version != 1:
        raise ValueError('not a Meow OS profile')
    conf = conf or config_dir()
    os.makedirs(conf, exist_ok=True)
    settings = {**DEFAULTS, **clean(profile.get('settings'))}
    settings_path = os.path.join(conf, 'settings.json')
    lock_path = settings_path + '.lock'
    with open(lock_path, 'a+', encoding='utf-8') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        write_text_atomic(settings_path, json.dumps(settings))
        _invalidate_load_cache(settings_path)
        theme = profile.get('theme') if isinstance(profile.get('theme'), dict) else {}
        for name, pattern in THEME_FILES.items():
            value = theme.get(name)
            path = os.path.join(conf, name)
            if isinstance(value, str) and re.fullmatch(pattern, value):
                write_text_atomic(path, value + '\n')
            elif os.path.exists(path):
                os.unlink(path)
        pins = profile.get('pins')
        if isinstance(pins, list):
            write_text_atomic(os.path.join(conf, 'dock.json'), json.dumps([p for p in pins if isinstance(p, str)]))


def reset(conf=None):
    """Back to the shipped look. Pinned apps, photo and name are personal data and stay."""
    conf = conf or config_dir()
    os.makedirs(conf, exist_ok=True)
    settings_path = os.path.join(conf, 'settings.json')
    lock_path = settings_path + '.lock'
    with open(lock_path, 'a+', encoding='utf-8') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        for name in ('settings.json', *THEME_FILES):
            path = os.path.join(conf, name)
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
        _invalidate_load_cache(settings_path)


def month_grid(year, month, week_start='sunday'):
    """Six full weeks covering the month, as dates, so the flyout never changes height."""
    first = datetime.date(year, month, 1)
    offset = (first.weekday() + (1 if week_start == 'sunday' else 0)) % 7
    start = first - datetime.timedelta(days=offset)
    return [start + datetime.timedelta(days=index) for index in range(42)]


def shift_month(year, month, delta):
    index = year * 12 + (month - 1) + delta
    index = max(1 * 12 + 1, min(index, 9999 * 12 + 10))     # month_grid needs a day on both sides
    return index // 12, index % 12 + 1


def clock_format(settings):
    seconds = ':%S' if settings['show_seconds'] else ''
    return f'%H:%M{seconds}' if settings['clock24'] else f'%I:%M{seconds} %p'


def bar_format(settings):
    return ('%a %d %b   ' if settings['show_date'] else '') + clock_format(settings)


# --- the person ------------------------------------------------------------
def avatar_path(home=None):
    """~/.face is the freedesktop convention LightDM and file managers already read."""
    return os.path.join(home or os.path.expanduser('~'), '.face')


def display_name(fallback, conf=None):
    try:
        with open(os.path.join(conf or config_dir(), 'display-name'), encoding='utf-8') as handle:
            name = handle.read().strip()
    except (OSError, UnicodeError):
        name = ''
    return name or fallback


def set_display_name(name, conf=None):
    name = ' '.join(''.join(c for c in name if c.isprintable()).split())[:48]
    path = os.path.join(conf or config_dir(), 'display-name')
    if name:
        write_text_atomic(path, name + '\n')
    elif os.path.exists(path):
        os.unlink(path)
    return name
