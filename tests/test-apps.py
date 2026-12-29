#!/usr/bin/env python3
"""App manager core: file types, protected packages and AppImage install/remove."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'desktop/lib'))
temporary = tempfile.mkdtemp()
os.environ.update(HOME=temporary, XDG_DATA_HOME=temporary + '/data')
sys.dont_write_bytecode = True
import meowos_apps as apps  # noqa: E402

apps.ARCH = False
assert apps.classify('/x/Game.AppImage') == 'appimage'
assert apps.classify('/x/a_1.0_amd64.deb') == 'deb'
assert apps.classify('/x/setup.exe') is None and apps.classify('/x/a.pkg.tar.zst') == 'portable'
for name, kind in (('a.rpm', 'portable'), ('a.tar.gz', 'portable'), ('a.tgz', 'portable'), ('a.flatpakref', 'flatpak'),
                   ('a.flatpak', 'flatpak'), ('a.snap', 'snap'), ('a.run', 'run'), ('a.sh', 'run'), ('a.jar', 'jar'), ('a.zip', None)):
    assert apps.classify('/x/' + name) == kind, name
assert apps.stem('/x/cool-tool-2.1.0-x86_64.tar.gz') == 'cool-tool' and apps.stem('/x/app_1.0_amd64.deb') == 'app'
for name in ('xfwm4', 'lightdm', 'sudo', 'python3', 'linux-image-amd64', 'meowos-thing', ''):
    assert not apps.removable(name), name
for name in ('mpv', 'chromium', 'gimp', 'python3-numpy'):
    assert apps.removable(name), name
source = Path(temporary) / 'My Tool $x.AppImage'
source.write_text('#!/bin/sh\n')
entry = apps.install_appimage(str(source))
target = Path(apps.appimage_of(entry))
assert target.is_file() and os.access(target, os.X_OK) and target.parent == Path(apps.APPS_DIR)
assert '\\$x' in Path(entry).read_text()
apps.remove_appimage(entry)
assert not target.exists() and not Path(entry).exists() and source.exists()
custom = Path(temporary) / 'Programs here'
apps.desktop_dir = lambda: temporary + '/Desktop'
entry = apps.install_appimage(str(source), str(custom), True)
target = Path(apps.appimage_of(entry))
assert target.parent == custom and Path(apps.shortcut_path(entry)).is_file()
apps.remove_appimage(entry)
assert not target.exists() and not Path(apps.shortcut_path(entry)).exists()
apps.SYSTEM_ENTRIES = temporary + '/system'
apps.desktop_dir = lambda: temporary + '/Desktop'
os.makedirs(apps.SYSTEM_ENTRIES)
mine = Path(temporary) / 'data/applications/thing.desktop'
shortcut = Path(temporary) / 'Desktop/thing.desktop'
for path in (mine, shortcut):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('[Desktop Entry]')
assert apps.personal(str(mine))
packaged = Path(apps.SYSTEM_ENTRIES) / 'thing.desktop'
packaged.write_text('[Desktop Entry]')
assert apps.system_entry(str(mine)) == str(packaged) and not apps.personal(str(mine))
apps.remove_leftovers(str(packaged))
assert mine.exists() and shortcut.exists()      # still installed: keep them
packaged.unlink()
apps.remove_leftovers(str(packaged))
assert not mine.exists() and not shortcut.exists()


def fake(plans):
    apps._simulate = lambda arguments: plans.get(' '.join(arguments))


fake({'purge --auto-remove game': ['game', 'game-data', 'old-orphan'], 'autoremove': ['old-orphan'],
      'purge game game-data': ['game', 'game-data']})
command, gone, refused = apps.remove_command('game')
assert not refused and gone == ['game', 'game-data'] and command[-3:] == ['purge', 'game', 'game-data']
fake({'purge --auto-remove game': ['game', 'sudo'], 'autoremove': [], 'purge game sudo': ['game', 'sudo'],
      'purge game': ['game']})
assert apps.remove_command('game')[1] == ['game']
fake({'purge game': ['game', 'xfwm4']})
assert apps.remove_command('game')[2] == 'Meow OS needs xfwm4.'
# Unpacked apps: real archives, installed and removed.
import shutil  # noqa: E402
import subprocess  # noqa: E402
if shutil.which('bsdtar'):
    tree = Path(temporary) / 'tree'
    (tree / 'opt/Cool').mkdir(parents=True)
    (tree / 'usr/bin').mkdir(parents=True)
    (tree / 'usr/share/applications').mkdir(parents=True)
    program = tree / 'opt/Cool/cool'
    program.write_text('#!/bin/sh\necho hi\n')
    program.chmod(0o755)
    (tree / 'usr/bin/cool').symlink_to('/opt/Cool/cool')       # absolute, as packages ship them
    (tree / 'usr/share/applications/cool.desktop').write_text('[Desktop Entry]\nName=Cool App\nExec=cool %U\n')
    archive = Path(temporary) / 'cool-1.2.tar.gz'
    subprocess.run(['bsdtar', '-czf', str(archive), '-C', str(tree), '.'], check=True)
    entry = apps.install_portable(str(archive))
    folder = Path(apps.appimage_of(entry))
    text = Path(entry).read_text()
    assert 'Name=Cool App' in text and f'"{folder}/opt/Cool/cool"' in text, text
    apps.remove_appimage(entry)
    assert not folder.exists() and not Path(entry).exists() and archive.exists()
    # A link that leads out of the app is never chosen, and source code is refused.
    empty = Path(temporary) / 'src'
    empty.mkdir()
    (empty / 'main.c').write_text('int main;')
    (empty / 'src').symlink_to('/bin/sh')
    bad = Path(temporary) / 'src.tar.gz'
    subprocess.run(['bsdtar', '-czf', str(bad), '-C', str(empty), '.'], check=True)
    try:
        apps.install_portable(str(bad))
        raise AssertionError('installed something with no program')
    except OSError:
        pass
    assert not list(Path(apps.PORTABLE_DIR).iterdir())
print('app manager: PASS')
