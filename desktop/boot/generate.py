#!/usr/bin/env python3
"""Render the boot splash images into desktop/boot/theme (needs Pillow)."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
OUT = HERE / "theme"
STOPS = [(0.0, (139, 92, 246)), (0.55, (91, 124, 250)), (1.0, (34, 193, 220))]
S = 4  # supersampling


def colour(t):
    for (a, ca), (b, cb) in zip(STOPS, STOPS[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            return tuple(round(x + (y - x) * k) for x, y in zip(ca, cb))
    return STOPS[-1][1]


def gradient(size):
    small = Image.new("RGBA", (64, 64))
    for y in range(64):
        for x in range(64):
            small.putpixel((x, y), colour((x + y) / 126) + (255,))
    return small.resize((size, size), Image.BICUBIC)


def bezier(p0, p1, p2, p3, n=40):
    for i in range(n):
        t = i / n
        u = 1 - t
        yield tuple(u**3*a + 3*u*u*t*b + 3*u*t*t*c + t**3*d for a, b, c, d in zip(p0, p1, p2, p3))


def logo(size=144):
    """The Start icon: gradient disc with a four-point star."""
    n = size * S
    k = n / 48
    img = Image.new("RGBA", (n, n))
    disc = Image.new("L", (n, n))
    ImageDraw.Draw(disc).ellipse([3*k, 3*k, 45*k, 45*k], fill=255)
    img.paste(gradient(n), (0, 0), disc)
    curves = [((24, 9), (25.6, 17.4), (30.6, 22.4), (39, 24)), ((39, 24), (30.6, 25.6), (25.6, 30.6), (24, 39)),
              ((24, 39), (22.4, 30.6), (17.4, 25.6), (9, 24)), ((9, 24), (17.4, 22.4), (22.4, 17.4), (24, 9))]
    ImageDraw.Draw(img).polygon([(x*k, y*k) for c in curves for x, y in bezier(*c)], fill="white")
    return img.resize((size, size), Image.LANCZOS)


def glow(size=420):
    a = Image.new("L", (size, size))
    r = size * 0.19
    ImageDraw.Draw(a).ellipse([size/2 - r, size/2 - r, size/2 + r, size/2 + r], fill=120)
    img = Image.new("RGBA", (size, size), (99, 102, 241, 0))
    img.putalpha(a.filter(ImageFilter.GaussianBlur(size * 0.11)))
    return img


def ring(frame, frames, size=232):
    """A faint orbit with one comet travelling round it."""
    n = size * S
    img = Image.new("RGBA", (n, n))
    d = ImageDraw.Draw(img)
    c, r = n / 2, n / 2 - 8 * S
    d.ellipse([c - r, c - r, c + r, c + r], outline=(255, 255, 255, 20), width=S)
    head = 360 * frame / frames - 90
    steps = 70
    for i in range(steps):
        t = i / steps  # 0 = tail, 1 = head
        ang = head - 120 * (1 - t)
        rad = math.radians(ang)
        w = (0.6 + 2.0 * t) * S
        x, y = c + r * math.cos(rad), c + r * math.sin(rad)
        d.ellipse([x - w, y - w, x + w, y + w], fill=colour(t) + (round(255 * t**1.6),))
    return img.resize((size, size), Image.LANCZOS)


def wordmark():
    font = ImageFont.truetype(str(HERE.parent / "fonts/Outfit.ttf"), 40 * S)
    font.set_variation_by_axes([500])
    text, gap = "GlayphOS", 3 * S
    width = round(sum(font.getlength(ch) for ch in text) + gap * (len(text) - 1))
    img = Image.new("RGBA", (width + 8 * S, 60 * S))
    d, x = ImageDraw.Draw(img), 4 * S
    for ch in text:
        d.text((x, 4 * S), ch, font=font, fill=(236, 238, 255, 255))
        x += font.getlength(ch) + gap
    return img.resize((img.width // S, img.height // S), Image.LANCZOS)


def dot(size=12):
    img = Image.new("RGBA", (size * S, size * S))
    ImageDraw.Draw(img).ellipse([0, 0, size*S - 1, size*S - 1], fill=(236, 238, 255, 255))
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    logo().save(OUT / "logo.png")
    glow().save(OUT / "glow.png")
    wordmark().save(OUT / "wordmark.png")
    dot().save(OUT / "dot.png")
    for f in range(60):
        ring(f, 60).save(OUT / f"ring-{f}.png", optimize=True)
