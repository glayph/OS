"""App manager core: what a downloaded file is, who owns an installed app, what may be removed."""
import os
import re
import shutil
import subprocess

ARCH = shutil.which('pacman') is not None and shutil.which('apt-get') is None
APPS_DIR = os.path.expanduser('~/Applications')
DATA = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
PREFIX = 'meowos-appimage-'

# Removing any of these (or anything that drags one of them out) would break the desktop.
PROTECTED = re.compile(
    r'^(thunar|gvfs.*|xfce4(-session|-settings)?|xfwm4|xfconf|lightdm.*|xorg|xserver-xorg.*|xorg-server|picom|network-?manager'
    r'|systemd.*|sudo|pkexec|polkitd?|lxpolkit|polkit-gnome|apt|dpkg|pacman|base|bash|coreutils|python3?'
    r'|python3?-(gi|gobject|xlib)|gir1\.2-.*|gtk3|libgtk-3.*|linux(-image.*|-firmware.*)?|grub.*|calamares|plymouth.*)$')


def run(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=60,
                              env={**os.environ, 'LANG': 'C.UTF-8'})
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(command, 127, '', str(error))


def classify(path):
    """'deb', 'pacman', 'appimage', or None for a file this system cannot install."""
    name = os.path.basename(path).lower()
    if name.endswith('.appimage'):
        return 'appimage'
    if name.endswith('.deb') and not ARCH:
        return 'deb'
    if re.search(r'\.pkg\.tar\.(zst|xz)$', name) and ARCH:
        return 'pacman'
    return None


def describe(path):
    """(name, version, one line about it) read from the file itself."""
    kind = classify(path)
    if kind == 'deb':
        out = run('dpkg-deb', '-f', path, 'Package', 'Version', 'Description').stdout
        fields = dict(re.findall(r'^(Package|Version|Description): (.*)$', out, re.M))
        return fields.get('Package', ''), fields.get('Version', ''), fields.get('Description', '')
    if kind == 'pacman':
        out = run('pacman', '-Qip', path).stdout
        fields = dict(re.findall(r'^(Name|Version|Description)\s*: (.*)$', out, re.M))
        return fields.get('Name', ''), fields.get('Version', ''), fields.get('Description', '')
    stem = re.sub(r'\.appimage$', '', os.path.basename(path), flags=re.I)
    return stem, '', 'Portable app: you choose where it goes'


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'app'


def desktop_dir():
    found = run('xdg-user-dir', 'DESKTOP')
    path = found.stdout.strip() if not found.returncode else ''
    return path or os.path.expanduser('~/Desktop')


def shortcut_path(entry):
    return os.path.join(desktop_dir(), os.path.basename(entry))


def install_appimage(path, folder=None, desktop=False):
    """Copies an AppImage to a folder (~/Applications by default) and adds it to the menu."""
    name = describe(path)[0]
    folder = os.path.abspath(os.path.expanduser(folder or APPS_DIR))
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, os.path.basename(path))
    if os.path.realpath(path) != os.path.realpath(target):
        shutil.copyfile(path, target)
    os.chmod(target, 0o755)
    entry = os.path.join(DATA, 'applications', f'{PREFIX}{slug(name)}.desktop')
    os.makedirs(os.path.dirname(entry), exist_ok=True)
    quoted = target.replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$').replace('`', '\\`').replace('%', '%%')
    label = ' '.join(name.split())
    with open(entry, 'w') as handle:
        handle.write(f'[Desktop Entry]\nType=Application\nName={label}\nExec="{quoted}"\n'
                     f'Icon=application-x-executable\nX-MeowOS-AppImage={target}\n')
    if desktop:
        os.makedirs(desktop_dir(), exist_ok=True)
        shutil.copyfile(entry, shortcut_path(entry))
        os.chmod(shortcut_path(entry), 0o755)
    return entry


def appimage_of(desktop_file):
    """The AppImage a menu entry made by install_appimage runs, or ''."""
    if not os.path.basename(desktop_file or '').startswith(PREFIX):
        return ''
    try:
        with open(desktop_file) as handle:
            found = re.search(r'^X-MeowOS-AppImage=(.*)$', handle.read(), re.M)
    except OSError:
        return ''
    return found.group(1) if found else ''


def remove_appimage(desktop_file):
    target = appimage_of(desktop_file)
    # Only ever delete an AppImage, whatever else the entry says.
    if target.lower().endswith('.appimage') and os.path.isfile(target):
        os.remove(target)
    if os.path.isfile(shortcut_path(desktop_file)):
        os.remove(shortcut_path(desktop_file))
    os.remove(desktop_file)


def owners(files):
    """{path: package} for the menu entries that belong to a system package."""
    files = [f for f in files if f and f.startswith('/usr/')]
    if not files:
        return {}
    found = {}
    if ARCH:
        for path, package in re.findall(r'^(.*?) is owned by (\S+) ', run('pacman', '-Qo', *files).stdout, re.M):
            found[path] = package
    else:
        for package, path in re.findall(r'^([^:\s,]+)(?::\w+)?: (/.*)$', run('dpkg', '-S', *files).stdout, re.M):
            found[path] = package
    return found


def removable(package):
    return bool(package) and not PROTECTED.match(package) and not package.startswith('meowos')


def removal_plan(package):
    """(packages that would go, reason it is refused). The root helper runs this same check."""
    if ARCH:
        result = run('pacman', '-R', '--print', '--print-format', '%n', package)
        if result.returncode:
            return [], 'Other installed software needs it.'
        gone = result.stdout.split()
    else:
        result = run('apt-get', '-s', 'remove', package)
        if result.returncode:
            return [], 'The system could not plan this removal.'
        gone = re.findall(r'^Remv (\S+)', result.stdout, re.M)
    blocked = [name for name in gone if not removable(name.split(':')[0])]
    if blocked:
        return gone, 'Meow OS needs ' + ', '.join(blocked[:3]) + '.'
    return gone, ''
