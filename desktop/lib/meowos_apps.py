"""App manager core: what a downloaded file is, who owns an installed app, what may be removed."""
import os
import re
import shutil
import subprocess
import tempfile

ARCH = shutil.which('pacman') is not None and shutil.which('apt-get') is None
APPS_DIR = os.path.expanduser('~/Applications')
DATA = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
PREFIX = 'meowos-appimage-'
# Everything unpacked by us lives here, one folder per app, without root.
PORTABLE_PREFIX = 'meowos-portable-'
PORTABLE_DIR = os.path.join(DATA, 'meowos-apps')
TARBALL = r'\.(tar(\.(gz|xz|bz2|zst))?|tgz|txz|tbz2)$'

# Removing any of these (or anything that drags one of them out) would break the desktop.
PROTECTED = re.compile(
    r'^(gvfs.*|xfce4(-session|-settings)?|xfwm4|xfconf|lightdm.*|xorg|xserver-xorg.*|xorg-server|picom|network-?manager'
    r'|systemd.*|sudo|pkexec|polkitd?|lxpolkit|polkit-gnome|apt|dpkg|pacman|base|bash|coreutils|python3?'
    r'|python3?-(gi|gobject|xlib)|gir1\.2-.*|gtk3|libgtk-3.*|linux(-image.*|-firmware.*)?|grub.*|calamares|plymouth.*)$')


def run(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=60,
                              env={**os.environ, 'LANG': 'C.UTF-8'})
    except (OSError, subprocess.SubprocessError) as error:
        return subprocess.CompletedProcess(command, 127, '', str(error))


def classify(path):
    """How a downloaded file gets installed, or None if this system cannot.

    'deb'/'pacman' go to the system's package manager. 'portable' is unpacked into the home folder:
    archives, and packages made for another distribution.
    """
    name = os.path.basename(path).lower()
    if name.endswith('.appimage'):
        return 'appimage'
    if re.search(r'\.pkg\.tar\.(zst|xz)$', name):
        return 'pacman' if ARCH else 'portable'
    if name.endswith('.deb'):
        return 'portable' if ARCH else 'deb'
    if name.endswith('.rpm') or re.search(TARBALL, name):
        return 'portable'
    if name.endswith(('.flatpak', '.flatpakref')):
        return 'flatpak'
    if name.endswith('.snap'):
        return None if ARCH else 'snap'       # snapd is not in Arch's repositories
    if name.endswith(('.run', '.sh')):
        return 'run'
    if name.endswith('.jar'):
        return 'jar'
    return None


def stem(path):
    """The app's name as its file name tells it: without version, architecture and extension."""
    name = os.path.basename(path)
    name = re.sub(r'(\.pkg)?(' + TARBALL[:-1] + r'|\.(deb|rpm|appimage|flatpakref|flatpak|snap|run|sh|jar))$', '',
                  name, flags=re.I)
    return re.split(r'[-_ ][vV]?\d+[.\d]|[-_](x86_64|amd64|linux|x64)\b', name)[0] or name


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
    if kind == 'appimage':
        return (re.sub(r'\.appimage$', '', os.path.basename(path), flags=re.I), '',
                'Portable app: you choose where it goes')
    about = {'portable': 'Unpacked into your home folder. Its install scripts are not run and missing '
                         'libraries are not added, so it may not start.',
             'flatpak': 'Flatpak app, installed for your account. Downloads what it needs from Flathub.',
             'snap': 'Snap file without a store signature. Snap support is added if it is missing.',
             'run': 'This is a program that runs with full access to your files. Run it only if you trust it.',
             'jar': 'Java app. Java is added if it is missing.'}
    return stem(path), '', about.get(kind, '')


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'app'


_DESKTOP_DIR = None


def desktop_dir():
    global _DESKTOP_DIR
    if _DESKTOP_DIR is None:
        found = run('xdg-user-dir', 'DESKTOP')
        path = found.stdout.strip() if not found.returncode else ''
        _DESKTOP_DIR = path or os.path.expanduser('~/Desktop')
    return _DESKTOP_DIR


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
    """What a menu entry made by this installer runs from: an AppImage or an unpacked folder, or ''."""
    if not os.path.basename(desktop_file or '').startswith((PREFIX, PORTABLE_PREFIX)):
        return ''
    try:
        with open(desktop_file) as handle:
            found = re.search(r'^X-MeowOS-(?:AppImage|Portable)=(.*)$', handle.read(), re.M)
    except OSError:
        return ''
    return found.group(1) if found else ''


def remove_appimage(desktop_file):
    target = appimage_of(desktop_file)
    # Only ever delete an AppImage or a folder of ours, whatever else the entry says.
    if target.lower().endswith('.appimage') and os.path.isfile(target):
        os.remove(target)
    elif target and os.path.dirname(os.path.realpath(target)) == os.path.realpath(PORTABLE_DIR):
        shutil.rmtree(target, ignore_errors=True)
    shortcut = shortcut_path(desktop_file)
    if os.path.lexists(shortcut):
        os.remove(shortcut)
    if os.path.lexists(desktop_file):
        os.remove(desktop_file)


def _inside(root, path, root_real=None):
    """Follows links as if root were "/", so that nothing found can lie outside the unpacked app."""
    if root_real is None:
        root_real = os.path.realpath(root)
    root_prefix = root + os.sep
    root_real_prefix = root_real + os.sep
    for _ in range(20):
        path = os.path.normpath(path)
        if not path.startswith(root_prefix):
            return ''
        if not os.path.islink(path):
            return path if os.path.realpath(path).startswith(root_real_prefix) else ''
        link = os.readlink(path)
        path = os.path.join(root, link.lstrip('/')) if os.path.isabs(link) else os.path.join(os.path.dirname(path), link)
    return ''


def _is_program(path):
    if not os.path.isfile(path) or not os.access(path, os.X_OK) or re.search(r'\.so(\.\d+)*$', path):
        return False
    try:
        with open(path, 'rb') as handle:
            head = handle.read(4)
    except OSError:
        return False
    return head.startswith(b'#!') or head == b'\x7fELF'


def _files(root):
    for folder, _dirs, names in os.walk(root):
        for name in sorted(names):
            yield os.path.join(folder, name)


def find_program(root, name):
    """(program, menu name, icon file) inside an unpacked app; program is '' when unsure."""
    root_real = os.path.realpath(root)
    files = sorted(_files(root), key=lambda f: (f.count(os.sep), f))
    for entry in files:
        if not entry.endswith('.desktop'):
            continue
        resolved = _inside(root, entry, root_real)
        if not resolved:
            continue
        with open(resolved, errors='replace') as handle:
            text = handle.read(100000)
        fields = dict(reversed(re.findall(r'^(Name|Exec|Icon|NoDisplay|Type)=(.*)$', text.split('\n[Desktop Action')[0], re.M)))
        if fields.get('NoDisplay') == 'true' or fields.get('Type', 'Application') != 'Application':
            continue
        words = fields.get('Exec', '').split()
        command = words[0].strip('"') if words else ''
        if not command:
            continue
        options = [os.path.join(root, command.lstrip('/'))] if os.path.isabs(command) else []
        options += [f for f in files if os.path.basename(f) == os.path.basename(command)]
        for option in options:
            program = _inside(root, option, root_real)
            if program and _is_program(program):
                icon = fields.get('Icon', '')
                pictures = [f for f in files if icon and os.path.splitext(os.path.basename(f))[0]
                            == os.path.splitext(os.path.basename(icon))[0] and f.endswith(('.png', '.svg'))]
                def _picture_size(f):
                    if not _inside(root, f, root_real) or not os.path.isfile(f):
                        return 0
                    try:
                        return os.path.getsize(f)
                    except OSError:
                        return 0
                best = max(pictures, key=_picture_size, default='')
                return program, fields.get('Name', name), _inside(root, best, root_real) if best else ''
    helpers = re.compile(r'(sandbox|crashpad|updater|uninstall|install|\.sh$)', re.I)
    programs = [f for f in files if not os.path.islink(f) and _is_program(f)]
    key = slug(name).replace('-', '')
    named = [f for f in programs if slug(os.path.basename(f)).replace('-', '') in (key, key + 'bin')]
    apprun = [f for f in programs if os.path.basename(f) == 'AppRun']
    others = [f for f in programs if not helpers.search(os.path.basename(f))]
    chosen = (apprun or named or (others if len(others) == 1 else []))
    return (chosen[0], name, '') if chosen else ('', name, '')


def _quote(text):
    for char in '\\"$`':
        text = text.replace(char, '\\' + char)
    return '"' + text.replace('%', '%%') + '"'


def _write_entry(name, command, folder, icon=''):
    entry = os.path.join(DATA, 'applications', f'{PORTABLE_PREFIX}{slug(name)}.desktop')
    os.makedirs(os.path.dirname(entry), exist_ok=True)
    label = ' '.join(name.split())
    with open(entry, 'w') as handle:
        handle.write(f'[Desktop Entry]\nType=Application\nName={label}\nExec={command}\n'
                     f'Icon={icon or "application-x-executable"}\nX-MeowOS-Portable={folder}\n')
    return entry


def install_portable(path):
    """Unpacks an archive or a foreign package into the home folder and adds it to the menu."""
    name = stem(path)
    os.makedirs(PORTABLE_DIR, exist_ok=True)
    work = tempfile.mkdtemp(prefix='.unpack-', dir=PORTABLE_DIR)
    try:
        root = os.path.join(work, 'root')
        os.mkdir(root)

        def unpack(archive, into):
            # bsdtar refuses "..", absolute paths and writing through links unless told otherwise.
            done = subprocess.run(['bsdtar', '-xf', archive, '-C', into, '--no-same-owner'],
                                  capture_output=True, text=True, errors='replace')
            if done.returncode:
                raise OSError('The file could not be unpacked. It may be damaged.')

        if path.lower().endswith('.deb'):
            outer = os.path.join(work, 'deb')
            os.mkdir(outer)
            unpack(os.path.abspath(path), outer)
            data = [f for f in os.listdir(outer) if f.startswith('data.tar')]
            if not data:
                raise OSError('This is not a Debian package.')
            unpack(os.path.join(outer, data[0]), root)
        else:
            unpack(os.path.abspath(path), root)
        program, label, icon = find_program(root, name)
        if not program:
            raise OSError('No program to start was found in this file. It may be source code or a library; '
                          'use "Open archive" to look inside.')
        target = os.path.join(PORTABLE_DIR, slug(name))
        backup = None
        if os.path.lexists(target):
            backup = os.path.join(work, 'backup')
            os.rename(target, backup)
        try:
            os.rename(root, target)
        except OSError:
            if backup is not None and os.path.lexists(backup):
                os.rename(backup, target)
            raise
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
        moved = lambda f: os.path.join(target, os.path.relpath(f, root)) if f else ''
        libraries = [os.path.join(target, d) for d in ('usr/lib', 'usr/lib64', 'usr/lib/x86_64-linux-gnu', 'lib')
                     if os.path.isdir(os.path.join(target, d))]
        command = _quote(moved(program))
        if libraries:
            command = f'env {_quote("LD_LIBRARY_PATH=" + ":".join(libraries))} {command}'
        return _write_entry(label, command, target, moved(icon))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def install_jar(path):
    name = stem(path)
    folder = os.path.join(PORTABLE_DIR, slug(name))
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, os.path.basename(path))
    shutil.copyfile(path, target)
    return _write_entry(name, f'java -jar {_quote(target)}', folder)


FLATHUB = 'https://dl.flathub.org/repo/flathub.flatpakrepo'
FLATPAK_ENTRIES = os.path.join(DATA, 'flatpak/exports/share/applications')


def flatpak_commands(path):
    source = '--from' if path.lower().endswith('.flatpakref') else '--bundle'
    return [['flatpak', 'remote-add', '--user', '--if-not-exists', 'flathub', FLATHUB],
            ['flatpak', 'install', '--user', '--noninteractive', '-y', source, os.path.abspath(path)]]


def install_flatpak(path):
    """Menu entries the install added."""
    listing = lambda: {os.path.join(FLATPAK_ENTRIES, f) for f in os.listdir(FLATPAK_ENTRIES)} \
        if os.path.isdir(FLATPAK_ENTRIES) else set()
    before = listing()
    for command in flatpak_commands(path):
        done = subprocess.run(command, capture_output=True, text=True, errors='replace')
        if done.returncode:
            lines = (done.stderr or done.stdout).strip().splitlines()
            raise OSError(lines[-1] if lines else 'Flatpak could not install this file.')
    return sorted(listing() - before)


def run_command(path):
    """A terminal that runs an installer script as the user and stays open to show the result."""
    path = os.path.abspath(path)
    if path.lower().endswith('.sh'):
        program = ['bash', path]
    else:
        os.chmod(path, os.stat(path).st_mode | 0o100)
        program = [path]
    return ['xfce4-terminal', '--disable-server', '--hold', '--working-directory=' + os.path.dirname(path), '-x', *program]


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


def _simulate(arguments):
    """Package names a dry run would remove, or None if it cannot be planned."""
    if ARCH:
        result = run('pacman', *arguments, '--print', '--print-format', '%n')
        return None if result.returncode else result.stdout.split()
    result = run('apt-get', '-s', *arguments)
    # "remove" prints Remv lines, "purge" prints Purg lines.
    return None if result.returncode else re.findall(r'^(?:Remv|Purg) (\S+)', result.stdout, re.M)


def _blocked(names):
    return [name for name in names if not removable(name.split(':')[0])]


def remove_command(package):
    """(command, packages that would go, reason it is refused).

    First choice takes the app's settings in system folders and the parts only it used. If that would
    touch something Meow OS needs, only the app itself is removed.
    """
    if ARCH:
        for flag in ('-Rns', '-Rn'):
            gone = _simulate([flag, package])
            if gone is not None and not _blocked(gone):
                return ['pacman', flag, '--noconfirm', '--noprogressbar', package], gone, ''
    else:
        deep = _simulate(['purge', '--auto-remove', package])
        if deep is not None:
            # Leave alone whatever was already unused before this removal.
            # Each dry run takes seconds, so skip the ones that could not change the answer.
            orphans = set(_simulate(['autoremove']) or ()) if len(deep) > 1 else set()
            targets = [name for name in deep if name == package or name not in orphans] or [package]
            gone = deep if targets == deep else _simulate(['purge', *targets])
            if gone is not None and not _blocked(gone):
                return ['apt-get', '-o', 'DPkg::Lock::Timeout=120', '-y', 'purge', *targets], gone, ''
        gone = _simulate(['purge', package])
        if gone is not None and not _blocked(gone):
            return ['apt-get', '-o', 'DPkg::Lock::Timeout=120', '-y', 'purge', package], gone, ''
    if gone is None:
        return [], [], 'Other installed software needs it.' if ARCH else 'The system could not plan this removal.'
    return [], gone, 'Meow OS needs ' + ', '.join(_blocked(gone)[:3]) + '.'


def removal_plan(package):
    """(packages that would go, reason it is refused). The root helper runs this same check."""
    _command, gone, refused = remove_command(package)
    return gone, refused


SYSTEM_ENTRIES = '/usr/share/applications'


def system_entry(entry):
    """The packaged menu entry behind a personal copy of the same name, else the entry itself."""
    packaged = os.path.join(SYSTEM_ENTRIES, os.path.basename(entry))
    return packaged if entry and os.path.isfile(packaged) else entry


def personal(entry):
    """A menu entry in the user's own folder with no packaged app behind it."""
    name = os.path.basename(entry or '')
    return (bool(entry) and system_entry(entry) == entry and not name.startswith('meowos')
            and os.path.dirname(os.path.realpath(entry)) == os.path.realpath(os.path.join(DATA, 'applications')))


def remove_leftovers(entry):
    """Personal copies and desktop shortcuts that outlive an uninstalled app."""
    name = os.path.basename(entry or '')
    if not name.endswith('.desktop') or os.path.isfile(os.path.join(SYSTEM_ENTRIES, name)):
        return
    for path in (os.path.join(DATA, 'applications', name), os.path.join(desktop_dir(), name)):
        if os.path.lexists(path):
            os.remove(path)


def package_entries(package):
    """Menu entries shipped by an installed package."""
    if not package:
        return []
    listing = run('pacman', '-Qlq', package) if ARCH else run('dpkg', '-L', package)
    return [line for line in listing.stdout.splitlines() if '/applications/' in line and line.endswith('.desktop')]
