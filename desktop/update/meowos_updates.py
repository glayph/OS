"""What this PC could use: pending updates and missing driver packages. Needs no privileges."""
import fcntl
import glob
import os
import re
import shutil
import subprocess

HELPER = '/usr/local/libexec/meowos-update-helper'
# The image is either Debian (apt) or Arch (pacman).
ARCH = shutil.which('pacman') is not None and shutil.which('apt-get') is None


def query(*command):
    """(exit code, output); the code is None when the command could not run at all."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=120,
                                env={**os.environ, 'LANG': 'C.UTF-8'})
    except (OSError, subprocess.SubprocessError):
        return None, ''
    return result.returncode, result.stdout


def output(*command):
    return query(*command)[1]


LOCK = '/run/meowos-update.lock'


def running():
    """True while the root helper is at work, whoever started it."""
    try:
        with open(LOCK) as lock:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)     # released when the file closes
    except BlockingIOError:
        return True
    except OSError:
        pass
    return False


def helper_command(*arguments):
    local = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'meowos-update-helper')
    helper = HELPER if os.path.exists(HELPER) else local
    return ([] if os.geteuid() == 0 else ['pkexec']) + [helper, *arguments]


LAST_ERROR = ''
# Packages apt refuses to upgrade without removing something; filled in by upgrades().
HELD = []


def last_checked():
    """Epoch timestamp of the last successful package check, or None."""
    for path in ('/var/lib/apt/periodic/update-stamp', '/var/cache/meowos-updates.stamp',
                 '/var/lib/pacman/sync/core.db'):
        try:
            return os.path.getmtime(path)
        except OSError:
            continue
    return None


def upgrades():
    """[(package, new version)] that 'upgrade' would install, or None if that could not be found out."""
    global LAST_ERROR, HELD
    LAST_ERROR, HELD = '', []
    if ARCH:
        # checkupdates looks at a fresh copy of the package lists; "pacman -Qu" only knows the lists
        # of the last installation, so it kept answering "up to date".
        cmd = ('checkupdates',) if shutil.which('checkupdates') else ('pacman', '-Qu')
        good = (0, 2) if cmd[0] == 'checkupdates' else (0, 1)
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                                    env={**os.environ, 'LANG': 'C.UTF-8'})
            code, text, err = result.returncode, result.stdout, result.stderr.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            LAST_ERROR = str(exc)
            return None
        if code not in good:
            LAST_ERROR = err or f'{cmd[0]} exited with code {code}'
            return None
        return re.findall(r'^(\S+) \S+ -> (\S+)', text, re.M)
    try:
        result = subprocess.run(('apt-get', '-s', '--no-install-recommends', 'upgrade', '--with-new-pkgs'),
                                capture_output=True, text=True, timeout=120,
                                env={**os.environ, 'LANG': 'C.UTF-8'})
        code, text, err = result.returncode, result.stdout, result.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        LAST_ERROR = str(exc)
        return None
    if code != 0:
        LAST_ERROR = err or f'apt-get exited with code {code}'
        return None
    kept = re.search(r'^The following packages have been kept back:\n((?:  .*\n)+)', text, re.M)
    HELD = kept.group(1).split() if kept else []
    return re.findall(r'^Inst (\S+) (?:\[[^\]]*\] )?\((\S+)', text, re.M)


# The app installer puts Flatpak apps in the user's own installation, which apt and pacman never see.
FLATPAK_UPDATE = ['flatpak', 'update', '--user', '--noninteractive', '-y']


def flatpaks():
    """Flatpak apps and runtimes of this user that have a newer version."""
    if not shutil.which('flatpak'):
        return []
    code, text = query('flatpak', 'remote-ls', '--user', '--updates', '--columns=application')
    return sorted({line.strip() for line in text.splitlines() if line.strip()}) if code == 0 else []


def read(path, limit=None):
    try:
        with open(path) as f:
            return (f.read() if limit is None else f.read(limit)).strip()
    except OSError:
        return ''


def devices(root='/sys/bus/pci/devices'):
    """(vendor, class, has a driver) for every PCI device."""
    return [(read(d + '/vendor'), read(d + '/class'), os.path.exists(d + '/driver'))
            for d in glob.glob(root + '/*')]


# Firmware left out of the image, by PCI vendor.
FIRMWARE = {'0x10de': ('firmware-nvidia-graphics', 'Firmware for NVIDIA graphics'),
            '0x11ab': ('firmware-marvell-prestera', 'Firmware for Marvell network switches'),
            '0x15b3': ('firmware-mellanox', 'Firmware for Mellanox network hardware'),
            '0x1077': ('firmware-qlogic', 'Firmware for QLogic adapters'),
            '0x19ee': ('firmware-netronome', 'Firmware for Netronome adapters')}


# Everyday programs left out of the image to keep it small: "Set up this PC" downloads them.
BASICS = {'mpv': 'Video and music player'}


def wanted(found, cpu, bluetooth):
    """{package: reason} for this hardware."""
    need = {}
    for vendor, kind, _driver in found:
        display, audio = kind.startswith('0x03'), kind.startswith('0x04')
        if vendor in FIRMWARE:
            package, reason = FIRMWARE[vendor]
            need[package] = reason
        if display and vendor == '0x8086':
            need['intel-media-va-driver'] = 'Video acceleration for Intel graphics'
            need['mesa-vulkan-drivers'] = '3D (Vulkan) for your graphics'
        if display and vendor == '0x1002':
            need['mesa-va-drivers'] = 'Video acceleration for AMD graphics'
            need['mesa-vulkan-drivers'] = '3D (Vulkan) for your graphics'
        if audio and vendor == '0x8086':
            need['firmware-sof-signed'] = 'Sound firmware for Intel audio'
            need['alsa-ucm-conf'] = 'Speaker and microphone setup'
    if 'GenuineIntel' in cpu:
        need['intel-microcode'] = 'Processor fixes for Intel'
    if 'AuthenticAMD' in cpu:
        need['amd64-microcode'] = 'Processor fixes for AMD'
    if bluetooth:
        need['libspa-0.2-bluetooth'] = 'Bluetooth headphones and speakers'
    return need


# The same needs under Arch package names (None: already part of something installed).
ARCH_NAMES = {'intel-media-va-driver': 'intel-media-driver', 'mesa-va-drivers': 'mesa',
              'mesa-vulkan-drivers': None, 'firmware-sof-signed': 'sof-firmware', 'intel-microcode': 'intel-ucode',
              'amd64-microcode': 'amd-ucode', 'libspa-0.2-bluetooth': 'pipewire-audio',
              'firmware-nvidia-graphics': 'linux-firmware-nvidia',
              'firmware-marvell-prestera': 'linux-firmware-marvell',
              'firmware-mellanox': 'linux-firmware-mellanox',
              'firmware-netronome': 'linux-firmware-nfp'}


def arch_names(need, vendors):
    named = {ARCH_NAMES.get(p, p): why for p, why in need.items()}
    if None in named:                       # Vulkan is split by vendor on Arch
        del named[None]
        for vendor, package in (('0x8086', 'vulkan-intel'), ('0x1002', 'vulkan-radeon'), ('0x10de', 'vulkan-nouveau')):
            if vendor in vendors:
                named[package] = '3D (Vulkan) for your graphics'
    return named


def installed(package):
    if ARCH:
        return bool(output('pacman', '-Qq', package))
    return 'install ok installed' in output('dpkg-query', '-W', '-f=${Status}', package)


def available(package):
    if ARCH:
        return bool(output('pacman', '-Si', package))
    found = re.search(r'Candidate: (\S+)', output('apt-cache', 'policy', package))
    return bool(found) and found.group(1) != '(none)'


def _installed_set(packages):
    if not packages:
        return set()
    if ARCH:
        text = output('pacman', '-Qq', *packages)
        return {line.strip() for line in text.splitlines() if line.strip()}
    text = output('dpkg-query', '-W', '-f=${Package}\t${Status}\n', *packages)
    found = set()
    for line in text.splitlines():
        if '\t' in line:
            pkg, status = line.split('\t', 1)
            if 'install ok installed' in status:
                found.add(pkg.strip())
    return found


def _available_set(packages):
    if not packages:
        return set()
    if ARCH:
        text = output('pacman', '-Si', *packages)
        return set(re.findall(r'^Name\s*:\s*(\S+)', text, re.M))
    text = output('apt-cache', 'policy', *packages)
    found = set()
    current = None
    for line in text.splitlines():
        header = re.match(r'^(\S+):\s*$', line)
        if header:
            current = header.group(1)
            continue
        if current is not None:
            cand = re.match(r'^\s+Candidate:\s*(\S+)', line)
            if cand and cand.group(1) != '(none)':
                found.add(current)
    return found


def drivers():
    """[(package, reason)] recommended and not installed yet."""
    found = devices()
    need = wanted(found, read('/proc/cpuinfo', limit=4096), bool(glob.glob('/sys/class/bluetooth/hci*')))
    if ARCH:
        need = arch_names(need, {vendor for vendor, kind, _ in found if kind.startswith('0x03')})
    need.update(BASICS)
    candidates = sorted(need)
    already = _installed_set(candidates)
    missing = [p for p in candidates if p not in already]
    avail = _available_set(missing)
    return [(p, need[p]) for p in missing if p in avail]


def unsupported():
    """Network, display and sound devices that no driver has claimed."""
    names = {'0x02': 'Network adapter', '0x03': 'Display adapter', '0x04': 'Sound device'}
    return [f'{names[kind[:4]]} ({vendor[2:]})' for vendor, kind, driver in devices()
            if not driver and kind[:4] in names]


def _version_key(name):
    return [(0, int(part)) if part.isdigit() else (1, part) for part in re.split(r'(\d+)', name)]


def restart_needed():
    if os.path.exists('/run/reboot-required'):
        return True
    if ARCH:
        return not os.path.exists(f'/usr/lib/modules/{os.uname().release}')
    try:
        modules = [m for m in os.listdir('/usr/lib/modules') if os.path.isdir('/usr/lib/modules/' + m)]
    except OSError:
        return False
    if not modules:
        return False
    newest = max(modules, key=_version_key)
    return newest != os.uname().release and os.path.exists('/boot/vmlinuz-' + newest)


def secure_boot():
    found = glob.glob('/sys/firmware/efi/efivars/SecureBoot-*')
    if not found:
        return 'Not available (BIOS start-up)' if not os.path.exists('/sys/firmware/efi') else 'Unknown'
    try:
        with open(found[0], 'rb') as f:
            return 'On' if f.read()[-1:] == b'\x01' else 'Off'
    except OSError:
        return 'Unknown'
