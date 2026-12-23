#!/usr/bin/env python3
"""Original Aurora Glass wallpapers as SVG, plus the pre-blurred greeter backdrop."""
import pathlib, subprocess, io
HERE = pathlib.Path(__file__).parent
# name: (background top, background bottom, three glow colours, shape)
SETS = {
    'light': ('#eef1ff', '#d9e4fb', ('#a99bff', '#8fe3ee', '#ffc4dd'), 'veil'),
    'dark': ('#0e1020', '#1a1c3d', ('#6a55e8', '#1c9db5', '#a8468f'), 'veil'),
    'glass-dunes-light': ('#f6f2ff', '#e3ecff', ('#c4b5fd', '#a5d8ff', '#ffd6e8'), 'dunes'),
    'glass-dunes-dark': ('#11132a', '#252250', ('#7c6cf0', '#2a7fb8', '#8a3f7d'), 'dunes'),
    'deep-current': ('#061621', '#0c2b40', ('#1fb6c9', '#3559c7', '#0f766e'), 'veil'),
    'peach-mist': ('#fff5ef', '#fbe3ec', ('#ffbfa3', '#ffd9a0', '#d7c4ff'), 'orbit'),
    'prism-fold': ('#f2f4ff', '#e2e8fb', ('#8b7cff', '#4fd8e8', '#ff9bbd'), 'prism'),
    'night-ridge': ('#141633', '#3b3470', ('#8b7cff', '#e07aa8', '#4fd8e8'), 'dunes'),
    'soft-orbit': ('#eaf6fa', '#e8e6fc', ('#7ddcea', '#a99bff', '#c6f0da'), 'orbit'),
    'mono-silk': ('#eceef3', '#d6d9e4', ('#ffffff', '#b9bfd1', '#f7f8fc'), 'veil'),
}
SHAPES = {
    'veil': ['M-100 760 C420 420 760 980 1260 560 S1900 300 2040 420 L2040 1200 L-100 1200Z',
             'M-100 900 C520 620 900 1080 1420 760 S1900 560 2040 640 L2040 1200 L-100 1200Z'],
    'dunes': ['M-100 720 Q480 520 1000 760 T2040 660 L2040 1200 L-100 1200Z',
              'M-100 880 Q620 690 1180 900 T2040 850 L2040 1200 L-100 1200Z'],
    'orbit': ['M1180 -80 a520 520 0 1 0 1 0Z', 'M560 520 a380 380 0 1 0 1 0Z'],
    'prism': ['M520 1180 L1080 130 L1420 1180Z', 'M900 1180 L1500 280 L1960 1180Z'],
}

def svg(top, bottom, glows, shape):
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">',
         f'<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient>']
    for i, c in enumerate(glows):
        o.append(f'<radialGradient id="g{i}"><stop stop-color="{c}" stop-opacity=".85"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
    o.append(f'<linearGradient id="s" x1="0" y1="0" x2="0.3" y2="1"><stop stop-color="#fff" stop-opacity=".42"/><stop offset=".25" stop-color="{glows[0]}" stop-opacity=".22"/><stop offset="1" stop-color="{glows[1]}" stop-opacity=".06"/></linearGradient></defs>')
    o.append('<rect width="1920" height="1080" fill="url(#b)"/>')
    for i, (x, y, r) in enumerate(((430, 270, 720), (1520, 420, 680), (980, 1010, 640))):
        o.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#g{i})"/>')
    for d in SHAPES[shape]:
        o.append(f'<path d="{d}" fill="url(#s)" stroke="#fff" stroke-opacity=".45" stroke-width="1.5"/>')
    return ''.join(o) + '</svg>'

if __name__ == '__main__':
    from PIL import Image, ImageFilter
    for name, spec in SETS.items():
        (HERE / f'{name}.svg').write_text(svg(*spec) + '\n')
    png = subprocess.check_output(['rsvg-convert', str(HERE / 'light.svg')])
    Image.open(io.BytesIO(png)).convert('RGB').filter(ImageFilter.GaussianBlur(28)).save(HERE / 'greeter.jpg', quality=92)
