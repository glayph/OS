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
    assert (Path(temporary) / 'meowos/software-render').read_text().strip() == '1'

    # With one, picom runs on GL, and every mode draws exactly the same thing.
    (tools / 'glxinfo').write_text('#!/bin/sh\necho "OpenGL renderer string: Mesa Intel(R) UHD"\n')
    script = (ROOT / 'desktop/animations/meowos-profile').read_text().replace(
        "! compgen -G '/dev/dri/renderD*' >/dev/null ||", 'false ||').replace(
        "compgen -G '/dev/dri/renderD*' >/dev/null || return 0", ':')
    (tools / 'profile').write_text(script)

    def run(mode):
        subprocess.run(['bash', str(tools / 'profile'), mode], env=env, capture_output=True, timeout=30)
        return (Path(temporary) / 'picom').read_text().splitlines()

    starts = run('smooth')
    assert len(starts) == 3 and all('--backend glx' in call for call in starts), starts
    drawn = Path(starts[-1].split('--config ')[1].split()[0]).read_text()
    assert 'blur-background = true' in drawn and 'duration = 0.12' in drawn
    # Switching between balanced, smooth, and start neither restarts picom nor touches its config.
    for mode in ('balanced', 'smooth', 'start'):
        assert run(mode) == starts, mode
    # Eco mode stops picom for pure-CPU / zero-VRAM compositing via xfwm4.
    run('eco')
    assert not (Path(temporary) / 'running').exists()
    starts = run('smooth')
    assert len(starts) == 4 and (Path(temporary) / 'running').exists()

    # The Frosted glass switch does: no blur, the same motion and shadows. And back again.
    store = Path(temporary) / 'meowos/settings.json'
    store.write_text('{"frosted": false}')
    calls = run('start')
    assert len(calls) == len(starts) + 1
    plain = Path(calls[-1].split('--config ')[1].split()[0]).read_text()
    assert 'blur-background = true' not in plain and '.glsl' not in plain
    assert 'duration = 0.24' in plain and 'shadow = true' in plain
    store.write_text('{"frosted": true}')
    assert len(run('balanced')) == len(calls) + 1
    assert not (Path(temporary) / 'meowos/settings.json').read_text().count('false')

    # Reduce motion: windows still fade, but nothing scales or travels.
    store.write_text('{"reduced_motion": true}')
    calls = run('start')
    calm = Path(calls[-1].split('--config ')[1].split()[0]).read_text()
    lines = [line.strip() for line in calm.splitlines()]
    assert not [l for l in lines if l.startswith(('scale-x', 'scale-y')) and '"1"' not in l
                and not ('window-' in l and 'duration = 0.001;' in l)]
    assert not [l for l in lines if l.startswith(('offset-x', 'offset-y')) and '"0"' not in l
                and 'duration = 0.001;' not in l]
    assert 'duration = 0.24' in calm and 'preset = "fly-in"; direction = "up"; duration = 0.001' in calm
print('power modes: PASS')
