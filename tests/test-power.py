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
    for name, body in {'powerprofilesctl': f'echo "$2" >>"{temporary}/log"', 'pkill': 'exit 0',
                       'pgrep': 'exit 1', 'xfconf-query': 'exit 0',
                       'picom': f'echo "$*" >>"{temporary}/picom"', 'timeout': 'shift; exec "$@"',
                       'glxinfo': 'echo "OpenGL renderer string: llvmpipe (LLVM 19)"'}.items():
        (tools / name).write_text(f'#!/bin/sh\n{body}\n')
        (tools / name).chmod(0o755)
    env = {**os.environ, 'PATH': f'{tools}:{os.environ["PATH"]}', 'XDG_CONFIG_HOME': temporary,
           'MEOWOS_PICOM_CONF': str(ROOT / 'desktop/animations/picom.conf')}
    for mode, wanted in (('eco', 'power-saver'), ('balanced', 'balanced'), ('smooth', 'performance')):
        subprocess.run(['bash', str(ROOT / 'desktop/animations/meowos-profile'), mode], env=env,
                       capture_output=True, timeout=30)
        assert (Path(temporary) / 'log').read_text().split()[-1] == wanted, mode
    # Without a GPU no mode may use GL: a dragged window would crawl.
    calls = (Path(temporary) / 'picom').read_text().splitlines()
    assert len(calls) == 2 and all('--backend xrender' in call for call in calls), calls
print('power modes: PASS')
