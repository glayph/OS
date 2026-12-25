#!/usr/bin/env python3
"""Control center tile layout rules."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop/lib'))
import meowos_prefs as prefs  # noqa: E402
import meowos_tiles as tiles  # noqa: E402

base = [['wifi', 2], ['night', 1], ['mute', 1], ['dark', 2]]
assert [t[0] for t in tiles.move(base, 'dark', 0)] == ['dark', 'wifi', 'night', 'mute']
assert [t[0] for t in tiles.move(base, 'wifi', 99)] == ['night', 'mute', 'dark', 'wifi']
assert tiles.resize(base, 'wifi')[0] == ['wifi', 1] and base[0] == ['wifi', 2]
assert tiles.add(tiles.remove(base, 'mute'), 'mute')[-1] == ['mute', 1]
assert tiles.add(base, 'wifi') == base and tiles.add(base, 'nonsense') == base
assert tiles.pack(base) == [('wifi', 0, 0, 2), ('night', 2, 0, 1), ('mute', 3, 0, 1), ('dark', 0, 1, 2)]
assert tiles.clean([['wifi', 2], ['wifi', 1], ['x', 1], ['dark', 3], 'bad', [1, 1]]) == [['wifi', 2]]
assert tiles.clean('nope') is None and tiles.clean([]) == []

with tempfile.TemporaryDirectory() as conf:
    assert prefs.load(conf)['tiles'] == tiles.DEFAULT
    prefs.save('tiles', [['dark', 1]], conf)
    assert prefs.load(conf)['tiles'] == [['dark', 1]]
    exported = json.loads(json.dumps(prefs.export_profile(conf)))
    prefs.reset(conf)
    assert prefs.load(conf)['tiles'] == tiles.DEFAULT
    prefs.import_profile(exported, conf)
    assert prefs.load(conf)['tiles'] == [['dark', 1]]
print('control center tile layout: PASS')
