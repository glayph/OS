#!/usr/bin/env python3
"""Automated P3 performance, CSS hygiene, compositor, and contrast regression gates."""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def rel_luminance(hex_color):
    h = hex_color.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(fg, bg):
    l1, l2 = rel_luminance(fg), rel_luminance(bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def blend(fg_hex, bg_hex, alpha):
    f = [int(fg_hex.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(bg_hex.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    out = [round(f[i] * alpha + b[i] * (1.0 - alpha)) for i in range(3)]
    return '#' + ''.join(f'{v:02x}' for v in out)


def check_timeout_16_budget():
    allowed_shell = {
        'meowos-dock': 1,       # SnapAssist.tick drag loop
        'meowos-settings': 0,
        'meowos_windows.py': 2, # grab retry + Switcher frame
    }
    shell_dir = ROOT / 'desktop/shell'
    pat = re.compile(r'GLib\.timeout_add\(\s*16\s*,')
    for path in sorted(shell_dir.iterdir()):
        if not path.is_file() or path.suffix == '.desktop':
            continue
        text = path.read_text(encoding='utf-8')
        hits = len(pat.findall(text))
        cap = allowed_shell.get(path.name, 0)
        assert hits <= cap, f'{path.name}: {hits} GLib.timeout_add(16, ...) exceeds cap {cap}'

    apps_dir = ROOT / 'desktop/apps'
    for path in sorted(apps_dir.iterdir()):
        if not path.is_file() or path.suffix in ('.desktop', '.xml', '.gschema.override'):
            continue
        text = path.read_text(encoding='utf-8')
        hits = len(pat.findall(text))
        assert hits == 0, f'{path.name}: unexpected GLib.timeout_add(16, ...) ({hits})'


def check_compositor_gates():
    conf = (ROOT / 'desktop/animations/picom.conf').read_text(encoding='utf-8')
    assert 'unredir-if-possible = true;' in conf, 'picom.conf must keep unredir-if-possible = true'
    m = re.search(r'^blur-strength\s*=\s*(\d+);', conf, re.M)
    assert m and int(m.group(1)) <= 5, f'picom.conf blur-strength too high: {m.group(1) if m else "missing"}'
    focus = re.search(r'# >focus(.*?)# <focus', conf, re.S)
    assert focus and 'blur-background = false;' in focus.group(1), 'focus-blur rule must disable blur-background'


def check_design_tokens_and_contrast():
    ds = json.loads((ROOT / 'desktop/themes/design-system.json').read_text(encoding='utf-8'))
    assert ds['accent']['default'] == ds['themes']['light']['accent'], 'accent.default drift'
    assert ds['accent']['default_dark'] == ds['themes']['dark']['accent'], 'accent.default_dark drift'
    for mode in ('light', 'dark'):
        t = ds['themes'][mode]
        selected_bg = blend(t['accent'], t['bg_elevated'], 0.18)
        ratio = contrast(t['text_muted'], selected_bg)
        assert ratio >= 4.5, f'{mode} text_muted on view:selected contrast {ratio:.2f}:1 < 4.5:1'


def check_generated_css():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        env['XDG_CONFIG_HOME'] = tmp
        env['XDG_DATA_HOME'] = os.path.join(tmp, 'data')
        env['XDG_CACHE_HOME'] = os.path.join(tmp, 'cache')
        for mode in ('light', 'dark'):
            subprocess.run(['bash', str(ROOT / 'desktop/themes/meowos-theme'), 'apply', mode],
                           env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for rel in ('gtk-3.0/gtk.css', 'gtk-4.0/gtk.css'):
                p = Path(tmp) / rel
                if not p.exists():
                    continue
                css = p.read_text(encoding='utf-8')
                # Check for dangling empty rule blocks
                empty = re.findall(r'[^\{\};\n]+\{\s*\}', css)
                assert not empty, f'{mode} {rel} has empty CSS blocks: {empty[:3]}'
                # Ban layout-thrashing scrollbar slider transitions
                assert not re.search(r'transition\s*:[^;]*(?:min-width|min-height)', css), \
                    f'{mode} {rel} transitions min-width/min-height'
                # Check body.css / gtk.css has no accidental 14px tooltip radius
                for m in re.finditer(r'tooltip[^{]*\{([^}]*)\}', css):
                    assert 'border-radius: 14px' not in m.group(1), f'{mode} {rel} tooltip radius regressed to 14px'


def check_static_perf_regressions():
    block_1m = re.compile(r"['\"]?-b['\"]?\s+['\"]?1M['\"]?(?:\s|$|\))")
    for rel in ('build/debian/build-debian.sh', 'build/arch/build-arch.sh', 'iso/profile/profiledef.sh'):
        lines = (ROOT / rel).read_text(encoding='utf-8').splitlines()
        code = '\n'.join(ln for ln in lines if not ln.lstrip().startswith('#'))
        assert not block_1m.search(code), f'{rel}: SquashFS block size must not be 1M'

    desktop_sh_lines = (ROOT / 'build/common/desktop.sh').read_text(encoding='utf-8').splitlines()
    desktop_sh_code = '\n'.join(ln for ln in desktop_sh_lines if not ln.lstrip().startswith('#'))
    assert 'update-desktop-database' in desktop_sh_code, \
        'build/common/desktop.sh must call update-desktop-database'

    for rel in ('build/debian/packages.txt', 'build/arch/packages.txt', 'iso/packages.x86_64'):
        pkgs = {
            tok
            for ln in (ROOT / rel).read_text(encoding='utf-8').splitlines()
            if ln.strip() and not ln.lstrip().startswith('#')
            for tok in ln.split()
        }
        assert 'earlyoom' in pkgs, f'{rel}: earlyoom must be listed'

    dock = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
    assert "'/var/tmp').monitor_directory" not in dock and '"/var/tmp").monitor_directory' not in dock, \
        'desktop/shell/meowos-dock must not call monitor_directory on /var/tmp'


def main():
    check_timeout_16_budget()
    check_compositor_gates()
    check_design_tokens_and_contrast()
    check_generated_css()
    check_static_perf_regressions()
    print('PASS  P3 performance, CSS hygiene, compositor, and contrast gates')


if __name__ == '__main__':
    main()
