#!/usr/bin/env python3
"""Login hand-over: flags, wallpaper choice and the wiring between the processes."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'desktop/lib'))
import meowos_session as session  # noqa: E402

with tempfile.TemporaryDirectory() as temporary:
    conf = Path(temporary)
    os.environ['XDG_RUNTIME_DIR'] = temporary
    assert not session.must_wait()                   # a shell started by hand
    session.mark(session.STARTING)
    assert session.must_wait()
    session.mark(session.COMPOSITOR)
    assert not session.must_wait()
    assert session.wallpaper_for(temporary, walls='/w') == '/w/light.svg'
    (conf / 'mode').write_text('dark\n')
    assert session.wallpaper_for(temporary, walls='/w') == '/w/dark.svg'
    (conf / 'applied').write_text('light\n')
    assert session.wallpaper_for(temporary, walls='/w') == '/w/light.svg'
    (conf / 'own.png').write_text('x')
    (conf / 'wallpaper.json').write_text(json.dumps(str(conf / 'own.png')))
    assert session.wallpaper_for(temporary, walls='/w') == str(conf / 'own.png')

common = (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')
for name in ('meowos_session.py', 'meowos-splash', '/etc/X11/Xsession.d/96meowos-splash',
             '/etc/X11/xinit/xinitrc.d/45-meowos-splash.sh'):
    assert name in common, name
script = (ROOT / 'desktop/xfce-session/meowos-session').read_text(encoding='utf-8')
assert script.index('meowos-profile start') < script.index('meowos-compositor-ready')
# Both hooks are sourced by one LightDM session shell: only one splash may start.
with tempfile.TemporaryDirectory() as temporary:
    fake = Path(temporary) / 'splash'
    fake.write_text(f'#!/bin/sh\necho started >>"{temporary}/log"\n')
    fake.chmod(0o755)
    hook = Path(temporary) / 'hook.sh'
    hook.write_text((ROOT / 'desktop/xfce-session/meowos-splash.xsession').read_text(encoding='utf-8')
                    .replace('/usr/local/bin/meowos-splash', str(fake)))
    subprocess.run(['sh', '-c', f'. "{hook}"; . "{hook}"; wait'], check=True,
                   env={'PATH': os.environ['PATH'], 'DISPLAY': ':0', 'XDG_RUNTIME_DIR': temporary})
    assert (Path(temporary) / 'log').read_text().count('started') == 1
print('login hand-over: PASS')
