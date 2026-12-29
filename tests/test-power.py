#!/usr/bin/env python3
"""The power modes must set the CPU profile, not only the visual effects."""
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory() as temporary:
    tools = Path(temporary) / 'bin'
    tools.mkdir()
    # picom fails while xfwm4 still holds the screen: the first two starts here.
    picom = (f'echo "$*" >>"{temporary}/picom"; [ $(wc -l <"{temporary}/picom") -gt 2 ] || exit 1; '
             f'touch "{temporary}/running"')
    for name, body in {'powerprofilesctl': f'echo "$2" >>"{temporary}/log"',
                       'pkill': f'rm -f "{temporary}/running"', 'pgrep': f'test -e "{temporary}/running"',
                       'xfconf-query': f'echo "$*" >>"{temporary}/wm"', 'picom': picom,
                       'timeout': 'shift; exec "$@"',
                       'glxinfo': 'echo "OpenGL renderer string: llvmpipe (LLVM 19)"'}.items():
        (tools / name).write_text(f'#!/bin/sh\n{body}\n')
        (tools / name).chmod(0o755)
    env = {**os.environ, 'PATH': f'{tools}:{os.environ["PATH"]}', 'XDG_CONFIG_HOME': temporary,
           'XDG_RUNTIME_DIR': temporary,
           'MEOWOS_PICOM_CONF': str(ROOT / 'desktop/animations/picom.conf')}
    for mode, wanted in (('eco', 'power-saver'), ('balanced', 'balanced'), ('smooth', 'performance')):
        subprocess.run(['bash', str(ROOT / 'desktop/animations/meowos-profile'), mode], env=env,
                       capture_output=True, timeout=30)
        assert (Path(temporary) / 'log').read_text().split()[-1] == wanted, mode
        active = (Path(temporary) / 'meowos/profile-active').read_text().strip()
        assert active == mode, (mode, active)
    # Without a GPU picom never starts: xfwm4's compositor is far cheaper on the processor.
    assert not (Path(temporary) / 'picom').exists()
    calls = (Path(temporary) / 'wm').read_text().splitlines()
    assert sum('use_compositing' in c and c.endswith('-s true') for c in calls) == 3, calls
    assert [c for c in calls if 'EnableAnimations' in c][-1].endswith('-s false'), calls
    assert (Path(temporary) / 'meowos/software-render').read_text().strip() == '1'

    # With one, picom runs on GL, retrying until xfwm4 has let go of the screen.
    (tools / 'glxinfo').write_text('#!/bin/sh\necho "OpenGL renderer string: Mesa Intel(R) UHD"\n')
    (tools / 'systemd-detect-virt').write_text('#!/bin/sh\nexit 1\n')
    (tools / 'systemd-detect-virt').chmod(0o755)
    (tools / 'compgen').write_text('')
    script = (ROOT / 'desktop/animations/meowos-profile').read_text().replace(
        "! compgen -G '/dev/dri/renderD*' >/dev/null ||", 'false ||')
    (tools / 'profile').write_text(script)
    subprocess.run(['bash', str(tools / 'profile'), 'smooth'], env=env, capture_output=True, timeout=30)
    calls = (Path(temporary) / 'picom').read_text().splitlines()
    assert len(calls) == 3 and all('--backend glx' in call for call in calls), calls
    assert (Path(temporary) / 'meowos/software-render').read_text().strip() == '0'
    quick = (Path(temporary) / 'meowos/picom-smooth.conf').read_text()
    assert 'duration = 0.084' in quick and 'blur-background = true' not in quick
print('power modes: PASS')
