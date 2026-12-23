#!/usr/bin/env python3
"""Regenerate the 14 extra wallpapers (light.svg and dark.svg are hand made)."""
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
PALETTES = {
    'graphite': ('#0b0b0d', '#27272a', '#71717a'), 'snow': ('#fafafa', '#e4e4e7', '#a1a1aa'),
    'midnight': ('#070b17', '#172554', '#3b82f6'), 'aurora': ('#04110f', '#0f3d3a', '#34d399'),
    'ember': ('#120806', '#4c1d11', '#f97316'), 'rose': ('#fff5f6', '#fecdd3', '#fb7185'),
    'violet': ('#0e0718', '#3b1d6e', '#a78bfa'), 'ocean': ('#041019', '#0c4a6e', '#38bdf8'),
    'sand': ('#faf6ef', '#eadcc2', '#c9a66b'), 'forest': ('#07100a', '#14321f', '#84cc16'),
    'dusk': ('#171126', '#7c2d5e', '#fdba74'), 'mist': ('#eef4f7', '#cfdde6', '#7aa2b8'),
    'carbon': ('#050505', '#1c1c1f', '#e4e4e7'), 'sunrise': ('#fff7ed', '#fed7aa', '#f472b6'),
}


def shapes(style, c, rng):
    if style == 0:      # soft orbs
        return ''.join(f'<circle cx="{rng.randint(0, W)}" cy="{rng.randint(0, H)}" r="{rng.randint(220, 620)}" '
                       f'fill="url(#glow)"/>' for _ in range(5))
    if style == 1:      # layered waves
        out = ''
        for i in range(5):
            y = 480 + i * 120
            out += (f'<path d="M0 {y} C 480 {y - rng.randint(60, 260)}, 1320 {y + rng.randint(60, 260)}, '
                    f'{W} {y - rng.randint(0, 120)} V {H} H 0 Z" fill="{c[2]}" opacity="0.09"/>')
        return out
    if style == 2:      # ridges
        out = ''
        for i in range(4):
            y, pts = 560 + i * 130, []
            for x in range(0, W + 160, 160):
                pts.append(f'{x},{y - rng.randint(0, 220)}')
            out += f'<polygon points="0,{H} {" ".join(pts)} {W},{H}" fill="{c[1]}" opacity="{0.35 + i * 0.15:.2f}"/>'
        return out
    # rings
    cx, cy = rng.randint(1100, 1600), rng.randint(250, 700)
    return ''.join(f'<circle cx="{cx}" cy="{cy}" r="{90 + i * 90}" fill="none" stroke="{c[2]}" '
                   f'stroke-width="2" opacity="{max(0.04, 0.4 - i * 0.033):.3f}"/>' for i in range(12))


for index, (name, c) in enumerate(PALETTES.items()):
    rng = random.Random(name)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
           f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c[0]}"/>'
           f'<stop offset="1" stop-color="{c[1]}"/></linearGradient><radialGradient id="glow">'
           f'<stop offset="0" stop-color="{c[2]}" stop-opacity="0.42"/><stop offset="1" stop-color="{c[2]}" '
           f'stop-opacity="0"/></radialGradient></defs><rect width="{W}" height="{H}" fill="url(#bg)"/>'
           f'{shapes(index % 4, c, rng)}</svg>\n')
    with open(os.path.join(HERE, name + '.svg'), 'w') as f:
        f.write(svg)
