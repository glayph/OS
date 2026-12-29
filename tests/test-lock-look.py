#!/usr/bin/env python3
"""The lock screen shows the desktop's wallpaper and accent, through files only that user can fill."""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'desktop/lib'))
import meowos_session as session  # noqa: E402


class Picture:      # GTK is not needed to test which files are written and believed
    def savev(self, path, *_):
        Path(path).write_bytes(b'jpeg')


session.soften = lambda path, width=1280: Picture()

with tempfile.TemporaryDirectory() as temporary:
    base = Path(temporary)
    conf, shared = base / 'conf', base / 'shared'
    conf.mkdir()
    shared.mkdir()
    (conf / 'accent').write_text('#ff8800\n')
    picture = base / 'mine.svg'
    picture.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180">'
                       '<rect width="160" height="180" fill="red"/></svg>')
    (conf / 'wallpaper.json').write_text(json.dumps(str(picture)))
    session.publish_look(str(conf), 'me', shared=str(shared))
    look, copy = session.read_look('me', shared=str(shared))
    assert look['accent'] == '#ff8800' and copy and os.stat(copy).st_mode & 0o777 == 0o644
    # Another account's files are not believed.
    assert session.read_look('me', uid=os.getuid() + 1, shared=str(shared)) == ({}, None)
    # Back to the stock wallpaper: the copy goes away.
    (conf / 'wallpaper.json').write_text('""')
    session.publish_look(str(conf), 'me', shared=str(shared))
    assert session.read_look('me', shared=str(shared))[1] is None and not os.path.exists(copy)
    # A light/dark pair follows the theme, as the desktop does.
    for mode in ('light', 'dark'):
        (base / f'dunes-{mode}.svg').write_text(picture.read_text())
    (conf / 'wallpaper.json').write_text(json.dumps(str(base / 'dunes-light.svg')))
    (conf / 'applied').write_text('dark\n')
    assert session.wallpaper_for(str(conf)) == str(base / 'dunes-dark.svg')
    # A planted link is not followed.
    target = base / 'target'
    target.write_text('keep')
    state = session.lock_paths('other', str(shared))[0]
    os.symlink(target, state)
    session.publish_look(str(conf), 'other', shared=str(shared))
    assert target.read_text() == 'keep'
print('lock screen look: PASS')
