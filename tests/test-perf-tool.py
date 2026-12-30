#!/usr/bin/env python3
"""meowos-perf: the figures it reports and how it changes and restores the compositor."""
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
perf = runpy.run_path(str(ROOT / 'desktop/apps/meowos-perf'))

# 60 steady frames, a one-second pause between two actions, then one slow frame.
stamps = [i * 16_000 for i in range(60)]
stamps += [stamps[-1] + 1_000_000, stamps[-1] + 1_050_000]
stats = perf['frame_stats'](stamps)
assert stats['frames'] == 62 and stats['p50'] == 16 and stats['max'] == 50, stats
assert 60 < stats['fps'] < 63, 'the pause must not count as a slow frame'
assert perf['frame_stats']([0, 16_000]) is None

conf = (ROOT / 'desktop/animations/picom.conf').read_text(encoding='utf-8')
assert 'no-frame-pacing = false;' in perf['variant_config'](conf, pacing=True)
assert '\nvsync = false;' in perf['variant_config'](conf, vsync=False)
assert perf['variant_config']('shadow = true;\n', pacing=False).startswith('no-frame-pacing = true;\n')
assert 'blur-background = true' not in perf['variant_config'](conf, blur=False)
assert perf['variant_config'](conf) == conf

argv = ['picom', '--config', '/a.conf', '--backend', 'glx', '--daemon']
assert perf['with_options'](argv) == ['picom', '--config', '/a.conf', '--backend', 'glx']
assert perf['with_options'](argv, '/b.conf', 'egl') == ['picom', '--config', '/b.conf', '--backend', 'egl']

patch = (ROOT / 'build/common/picom-framelog.patch').read_text(encoding='utf-8')
assert 'MEOWOS_FRAMELOG' in patch
desktop = (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8')
assert 'picom-framelog.patch' in desktop and 'meowos-perf' in desktop
print('performance tool: PASS')
