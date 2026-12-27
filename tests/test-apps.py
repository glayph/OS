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
assert apps.classify('/x/setup.exe') is None and apps.classify('/x/a.pkg.tar.zst') is None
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
print('app manager: PASS')
