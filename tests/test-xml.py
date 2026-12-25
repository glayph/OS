#!/usr/bin/env python3
"""Validate XFCE XML and wallpaper SVG files without external XML tooling."""
import pathlib
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
paths = sorted((ROOT / 'desktop/xfce/xfconf/xfce-perchannel-xml').glob('*.xml'))
paths += sorted((ROOT / 'desktop/wallpapers').glob('*.svg'))
for path in paths:
    ET.parse(path)
print(f'XML/SVG well-formedness: PASS ({len(paths)} files)')
