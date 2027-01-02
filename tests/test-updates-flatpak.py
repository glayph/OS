#!/usr/bin/env python3
"""Flatpak apps are listed and updated as the user, outside the root helper."""
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'desktop/update'))
import meowos_updates as u  # noqa: E402

u.shutil.which = lambda name, **_: '/usr/bin/' + name
u.query = lambda *_: (0, 'org.b.App\norg.a.App\norg.b.App\n')
assert u.flatpaks() == ['org.a.App', 'org.b.App']
u.query = lambda *_: (1, 'error')
assert u.flatpaks() == []
assert '--user' in u.FLATPAK_UPDATE
assert 'self.updates.FLATPAK_UPDATE if arguments' in (root / 'desktop/shell/meowos-settings').read_text(encoding='utf-8')
print('PASS  Flatpak updates')
