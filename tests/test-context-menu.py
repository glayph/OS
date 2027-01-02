#!/usr/bin/env python3
"""Right-click menu: its entries, the New submenu, keyboard control and safe file creation."""
import ast
import os
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
source = (ROOT / 'desktop/shell/meowos-dock').read_text(encoding='utf-8')
desktop = next(node for node in ast.parse(source).body
               if isinstance(node, ast.ClassDef) and node.name == 'Desktop')
methods = {node.name: node for node in desktop.body if isinstance(node, ast.FunctionDef)}
popup = ast.get_source_segment(source, methods['popup'])
for label in ("'New'", "'Folder'", "'Text file'", "mode'", "'Lock screen'", "'Power'"):
    assert label in popup, label
for name in ('Escape', 'Down', 'Up', 'Home', 'End', 'Return', 'Left', 'Right'):
    assert f"'{name}'" in popup, name

# new_text_file must never overwrite what is already there.
opened = []
space = {'os': os, 'spawn': opened.append}
exec(compile(ast.Module(body=[methods['new_text_file']], type_ignores=[]), 'dock', 'exec'), space)
with tempfile.TemporaryDirectory() as home:
    os.environ['HOME'] = home
    first = pathlib.Path(home, 'New text file.txt')
    first.write_text('keep me')
    space['new_text_file'](None)
    space['new_text_file'](None)
    assert first.read_text() == 'keep me'
    assert sorted(os.listdir(home)) == ['New text file 2.txt', 'New text file 3.txt', 'New text file.txt']
    assert opened[-1] == ['xdg-open', os.path.join(home, 'New text file 3.txt')]
print('PASS  right-click menu contract')

# Current Adwaita (48 on Debian, 49 on Arch) no longer has these; our theme must ship what the shell asks for.
import xml.etree.ElementTree as ET  # noqa: E402
for name in ('emblem-system-symbolic', 'utilities-system-monitor-symbolic'):
    assert f"'{name}'" in source, name
    ET.parse(ROOT / f'desktop/icons/MeowOS-Icons/scalable/actions/{name}.svg')
