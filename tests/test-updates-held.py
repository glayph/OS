#!/usr/bin/env python3
"""A package apt keeps back is not "up to date": it must be reported."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop/update'))
import meowos_updates as u  # noqa: E402

u.ARCH = False
subprocess.run = lambda *a, **k: subprocess.CompletedProcess(
    a, 0, 'The following packages have been kept back:\n  alpha beta\n  gamma\nInst delta [1] (2 Debian [all])\n', '')
assert u.upgrades() == [('delta', '2')]
assert u.HELD == ['alpha', 'beta', 'gamma']
print('PASS  held-back packages are reported')
