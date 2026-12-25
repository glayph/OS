#!/usr/bin/env python3
"""Exercise the actual GTK theme generator in an isolated XDG environment."""
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
THEME = ROOT / 'desktop/themes/meowos-theme'
HELPER = ROOT / 'desktop/lib/meowos_colors.py'
DESIGN = ROOT / 'desktop/themes/design-system.json'

with tempfile.TemporaryDirectory(prefix='meowos-theme-check-') as tmp:
    base = pathlib.Path(tmp)
    home = base / 'home'
    config = home / 'config'
    data = home / 'data'
    runtime = base / 'runtime'
    bin_dir = base / 'bin'
    for directory in (home, config / 'meowos', data, runtime, bin_dir):
        directory.mkdir(parents=True, exist_ok=True)
    runtime.chmod(0o700)

    # Isolate the generator's one lock-screen state filename from a real session.
    fake_id = bin_dir / 'id'
    fake_id.write_text('#!/bin/sh\n[ "${1:-}" = "-un" ] && { echo theme-test; exit 0; }\nexec /usr/bin/id "$@"\n', encoding='utf-8')
    fake_id.chmod(0o755)
    # Never let a test run update a real XFCE session or user settings on the host.
    for command in ('xfconf-query', 'gsettings', 'notify-send', 'xrandr'):
        stub = bin_dir / command
        stub.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
        stub.chmod(0o755)

    env = os.environ.copy()
    env.update({
        'HOME': str(home),
        'XDG_CONFIG_HOME': str(config),
        'XDG_DATA_HOME': str(data),
        'XDG_RUNTIME_DIR': str(runtime),
        'MEOWOS_COLORS_HELPER': str(HELPER),
        'MEOWOS_DESIGN_SYSTEM': str(DESIGN),
        'MEOWOS_SYSTEM_THEMES': str(base / 'no-system-themes'),
        'MEOWOS_WALLPAPERS': str(base / 'no-wallpapers'),
        'PATH': f'{bin_dir}:{env.get("PATH", "/usr/bin:/bin")}',
    })

    def apply(mode: str, material: str, accent: str | None = None) -> pathlib.Path:
        (config / 'meowos' / 'surface-style').write_text(material + '\n', encoding='utf-8')
        accent_file = config / 'meowos' / 'accent'
        if accent is None:
            accent_file.unlink(missing_ok=True)
        else:
            accent_file.write_text(accent + '\n', encoding='utf-8')
        subprocess.run(['bash', str(THEME), mode, '--no-restart'], env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=20)
        suffix = f'-{accent[1:]}' if accent else ''
        folder = data / 'themes' / f'MeowOS-GTK-{mode}-{material}-v2{suffix}' / 'gtk-3.0'
        assert (folder / '.meowos-cache-v2').is_file(), folder
        assert (folder / 'gtk.css').is_file() and (folder / 'body.css').is_file(), folder
        assert (config / 'gtk-4.0' / 'gtk.css').is_file()
        body = (folder / 'body.css').read_text(encoding='utf-8')
        assert 'button:hover {' in body and 'button:checked, .tile:checked' in body
        assert '@define-color meowos_fg_muted' in body
        return folder

    for mode in ('light', 'dark'):
        for material in ('glass-hybrid', 'neu-hybrid'):
            apply(mode, material)

    # A v1 marker must never suppress generation under the v2 cache contract.
    target = data / 'themes' / 'MeowOS-GTK-dark-neu-hybrid-v2' / 'gtk-3.0'
    (target / '.meowos-cache-v2').unlink()
    (target / '.meowos-cache-v1').write_text('1\n', encoding='utf-8')
    refreshed = apply('dark', 'neu-hybrid')
    assert (refreshed / '.meowos-cache-v2').read_text(encoding='utf-8').strip() == '2'

    # Saturated green needs dark text, not the old fixed white foreground.
    custom = apply('dark', 'neu-hybrid', '#22c55e')
    assert '@define-color accent_fg_color #09090b;' in (custom / 'body.css').read_text(encoding='utf-8')

    mode_file = pathlib.Path('/var/tmp/meowos-mode-theme-test')
    mode_file.unlink(missing_ok=True)

print('Light/Dark Glass/Neumorphic generation and v2 cache refresh: PASS')
