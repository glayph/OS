#!/usr/bin/env python3
"""The root helper on a fake /sys: each mode writes its tunables, Balanced restores the boot values."""
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / 'desktop/animations/meowos-power-helper'
CPU = 'sys/devices/system/cpu/cpufreq/policy0/'
BOOT = {
    CPU + 'scaling_governor': 'powersave',
    CPU + 'scaling_available_governors': 'performance powersave',
    CPU + 'energy_performance_preference': 'balance_performance',
    'sys/devices/system/cpu/intel_pstate/no_turbo': '0',
    'sys/class/drm/card0/device/power_dpm_force_performance_level': 'auto',
    'sys/class/drm/card0/gt_min_freq_mhz': '300',
    'sys/class/drm/card0/gt_RP0_freq_mhz': '1100',
    'sys/module/pcie_aspm/parameters/policy': '[default] performance powersave powersupersave',
    'proc/sys/vm/dirty_writeback_centisecs': '500',
    'proc/sys/kernel/nmi_watchdog': '1',
}

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary) / 'root'
    for name, text in BOOT.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text + '\n')
    # Run as an ordinary user, or the helper rightly ignores the fake root.
    if os.geteuid() == 0:
        for path in [Path(temporary), *Path(temporary).rglob('*')]:
            os.chown(path, 65534, 65534)
    env = {'MEOWOS_SYSROOT': str(root), 'MEOWOS_POWER_STATE': f'{temporary}/state', 'PATH': '/usr/bin:/bin'}
    who = {'user': 65534, 'group': 65534, 'extra_groups': []} if os.geteuid() == 0 else {}

    def run(mode):
        done = subprocess.run(['bash', str(HELPER), mode], env=env, capture_output=True, text=True, **who)
        return done.returncode, done.stdout

    def read(name):
        return (root / name).read_text().strip()

    assert run('smooth')[0] == 0
    assert read(CPU + 'scaling_governor') == 'performance'
    assert read('sys/class/drm/card0/device/power_dpm_force_performance_level') == 'high'
    assert read('sys/class/drm/card0/gt_min_freq_mhz') == '1100'
    assert run('eco')[0] == 0
    assert read(CPU + 'scaling_governor') == 'powersave' and read(CPU + 'energy_performance_preference') == 'power'
    assert read('sys/devices/system/cpu/intel_pstate/no_turbo') == '1'
    assert read('sys/module/pcie_aspm/parameters/policy') == 'powersave'
    assert read('proc/sys/vm/dirty_writeback_centisecs') == '1500'
    assert read('sys/class/drm/card0/gt_min_freq_mhz') == '300'
    code, report = run('balanced')
    assert code == 0 and 'default' in report
    for name, text in BOOT.items():
        wanted = 'default' if name.endswith('parameters/policy') else text
        assert read(name) == wanted, (name, read(name))
    assert run('anything; rm -rf /')[0] == 2
print('power helper: PASS')
