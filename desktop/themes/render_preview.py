#!/usr/bin/env python3
"""Render design-system preview mockups of Meow OS 2.0 (Light & Dark)
reading exact tokens from desktop/themes/design-system.json, plus a
before-and-after comparison sheet against the original baseline screenshots.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
DS = json.loads((ROOT / "desktop" / "themes" / "design-system.json").read_text())
DOCS = ROOT / "docs"
W, H = 1280, 720


def rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def draw_aurora_bg(mode: str) -> Image.Image:
    base = Image.new("RGBA", (W, H), (*rgb("#0b0f19" if mode == "dark" else "#eef3fc"), 255))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    # Diagonal gradient
    if mode == "dark":
        c0, c1 = rgb("#0b0f19"), rgb("#131c36")
    else:
        c0, c1 = rgb("#f4f7fd"), rgb("#ccdcf7")
    strip = Image.new("RGBA", (1, H))
    strip.putdata([
        (
            int(c0[0] + (c1[0] - c0[0]) * (y / H)),
            int(c0[1] + (c1[1] - c0[1]) * (y / H)),
            int(c0[2] + (c1[2] - c0[2]) * (y / H)),
            255,
        )
        for y in range(H)
    ])
    base = strip.resize((W, H), Image.Resampling.NEAREST)

    # Luminous layered aurora orbs
    orbs = (
        [(980, 140, 460, (*rgb("#3b82f6"), 95)),
         (240, 560, 440, (*rgb("#2563eb"), 72)),
         (680, 360, 360, (*rgb("#8b5cf6"), 44))]
        if mode == "dark"
        else
        [(1020, 120, 440, (255, 255, 255, 195)),
         (260, 580, 420, (*rgb("#3b82f6"), 58)),
         (720, 380, 340, (*rgb("#38bdf8"), 44))]
    )
    for cx, cy, rad, col in orbs:
        for step in range(28, 0, -1):
            rr = int(rad * (step / 28))
            a = int(col[3] * (1.0 - step / 30) * 0.14)
            od.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(col[0], col[1], col[2], a))

    # Sweeping translucent ribbons
    ribbon1 = [(0, 490)] + [(x, int(440 + 75 * math.sin(x / 230.0) - (x / W) * 140)) for x in range(0, W + 40, 40)] + [(W, H), (0, H)]
    ribbon2 = [(0, 590)] + [(x, int(540 + 55 * math.cos(x / 260.0) - (x / W) * 90)) for x in range(0, W + 40, 40)] + [(W, H), (0, H)]
    if mode == "dark":
        od.polygon(ribbon1, fill=(*rgb("#3b82f6"), 42))
        od.polygon(ribbon2, fill=(*rgb("#1d4ed8"), 58))
        od.line(ribbon1[1:-2], fill=(*rgb("#93c5fd"), 75), width=2)
    else:
        od.polygon(ribbon1, fill=(*rgb("#3b82f6"), 36))
        od.polygon(ribbon2, fill=(*rgb("#2563eb"), 46))
        od.line(ribbon1[1:-2], fill=(255, 255, 255, 130), width=2)

    return Image.alpha_composite(base, overlay)


def draw_squircle_icon(d: ImageDraw.ImageDraw, x: int, y: int, s: int, c1: str, c2: str, kind: str) -> None:
    d.rounded_rectangle([x, y, x + s, y + s], radius=int(s * 0.24), fill=(*rgb(c1), 255), outline=(255, 255, 255, 70), width=1)
    # Inner bottom shade strip
    d.rounded_rectangle([x + 1, y + s // 2, x + s - 1, y + s - 1], radius=int(s * 0.20), fill=(*rgb(c2), 200))
    cx, cy = x + s // 2, y + s // 2
    if kind == "grid":
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                d.ellipse([cx + gx * 7 - 2, cy + gy * 7 - 2, cx + gx * 7 + 2, cy + gy * 7 + 2], fill=(255, 255, 255, 240))
    elif kind == "files":
        d.rounded_rectangle([x + 7, y + 10, x + s - 7, y + s - 8], radius=4, fill=(255, 255, 255, 240))
        d.line([(x + 12, cy + 4), (x + s - 12, cy + 4)], fill=(*rgb("#3b82f6"), 255), width=2)
    elif kind == "term":
        d.line([(x + 10, y + 12), (cx, cy), (x + 10, y + s - 12)], fill=(*rgb("#60a5fa"), 255), width=3)
        d.line([(cx + 1, y + s - 12), (x + s - 9, y + s - 12)], fill=(255, 255, 255, 240), width=2)
    elif kind == "notes":
        d.rounded_rectangle([x + 9, y + 7, x + s - 9, y + s - 7], radius=3, fill=(255, 255, 255, 240))
        for off in (-5, 0, 5):
            d.line([(x + 13, cy + off), (x + s - 13, cy + off)], fill=(*rgb("#b45309"), 170), width=2)
    elif kind == "photos":
        d.rounded_rectangle([x + 7, y + 10, x + s - 7, y + s - 10], radius=4, fill=(255, 255, 255, 240))
        d.ellipse([x + 11, y + 13, x + 17, y + 19], fill=(*rgb("#f59e0b"), 255))
        d.polygon([(x + 9, y + s - 12), (cx - 2, cy), (cx + 4, cy + 5), (x + s - 9, y + s - 12)], fill=(*rgb("#6366f1"), 230))
    elif kind == "settings":
        d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], outline=(255, 255, 255, 240), width=3)
        d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(255, 255, 255, 240))


def render_desktop(mode: str, show_launcher: bool = False) -> Image.Image:
    t = DS["themes"][mode]
    accent = DS["accent"]["default"]
    img = draw_aurora_bg(mode)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 1. Top menu bar (28px frosted glass)
    bar_bg = (*rgb("#14171f" if mode == "dark" else "#f8fafd"), 206)
    bd_sub = (255, 255, 255, 28) if mode == "dark" else (15, 23, 42, 26)
    fg = (*rgb(t["text_primary"]), 255)
    fg_sec = (*rgb(t["text_secondary"]), 255)
    fg_mut = (*rgb(t["text_muted"]), 255)

    d.rectangle([0, 0, W, 28], fill=bar_bg)
    d.line([(0, 28), (W, 28)], fill=bd_sub, width=1)
    # Left workspace pills
    for i in range(4):
        col = (*rgb(accent), 220) if i == 0 else (255, 255, 255, 55) if mode == "dark" else (15, 23, 42, 42)
        pw = 18 if i == 0 else 8
        px_x = 14 + (0 if i == 0 else 18 + (i - 1) * 14 + 6)
        d.rounded_rectangle([px_x, 11, px_x + pw, 17], radius=3, fill=col)

    # Center clock
    clk = "Wed 23 Dec   14:22"
    d.text((W // 2 - 58, 7), clk, fill=fg, font=font(12, bold=True))
    # Right status icons (minimal clean pills)
    d.text((W - 148, 7), "Wi-Fi   Vol   100%", fill=fg_sec, font=font(11))
    d.ellipse([W - 26, 7, W - 12, 21], fill=(*rgb(accent), 220))

    # 2. Redesigned Thunar File Manager window
    wx, wy, ww, wh = 68, 74, 650, 440
    # Soft drop shadow
    for s in range(18, 0, -2):
        a = int((20 - s) * (4.0 if mode == "dark" else 2.2))
        d.rounded_rectangle([wx - s // 2, wy - s // 4 + 8, wx + ww + s // 2, wy + wh + s], radius=16, fill=(0, 0, 0, a))
    # Window shell
    d.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=12, fill=(*rgb(t["bg_surface"]), 255),
                        outline=(*rgb(t["border"]), 255), width=1)
    # Title bar (32px)
    d.rounded_rectangle([wx + 1, wy + 1, wx + ww - 1, wy + 34], radius=11, fill=(*rgb(t["bg_titlebar"]), 255))
    d.rectangle([wx + 1, wy + 20, wx + ww - 1, wy + 34], fill=(*rgb(t["bg_titlebar"]), 255))
    d.line([(wx + 1, wy + 34), (wx + ww - 1, wy + 34)], fill=bd_sub, width=1)
    # macOS traffic lights (left-aligned)
    wc = DS["window_controls"]
    for i, col in enumerate((wc[f"close_{mode}"], wc[f"minimize_{mode}"], wc[f"maximize_{mode}"])):
        cx = wx + 18 + i * 20
        d.ellipse([cx - 6, wy + 11, cx + 6, wy + 23], fill=(*rgb(col), 255))
    d.text((wx + ww // 2 - 22, wy + 9), "Files", fill=fg, font=font(13, bold=True))

    # Clean toolbar with pill address bar
    tb_y = wy + 35
    d.rectangle([wx + 1, tb_y, wx + ww - 1, tb_y + 42], fill=(*rgb(t["bg_base"]), 255))
    d.line([(wx + 1, tb_y + 42), (wx + ww - 1, tb_y + 42)], fill=bd_sub, width=1)
    d.rounded_rectangle([wx + 78, tb_y + 8, wx + ww - 60, tb_y + 34], radius=8,
                        fill=(*rgb(t["bg_elevated"]), 255), outline=bd_sub, width=1)
    d.text((wx + 24, tb_y + 12), "<   >", fill=fg_sec, font=font(13, bold=True))
    d.text((wx + 94, tb_y + 13), "Home  /  Projects  /  Meow OS", fill=fg_sec, font=font(12))

    # Recessed sidebar
    sb_w = 164
    d.rectangle([wx + 1, tb_y + 43, wx + sb_w, wy + wh - 24], fill=(*rgb(t["bg_sidebar"]), 255))
    d.line([(wx + sb_w, tb_y + 43), (wx + sb_w, wy + wh - 24)], fill=bd_sub, width=1)
    d.text((wx + 16, tb_y + 56), "PLACES", fill=fg_mut, font=font(10, bold=True))
    places = ["Home", "Documents", "Downloads", "Pictures", "Music", "Trash"]
    for idx, name in enumerate(places):
        py = tb_y + 78 + idx * 30
        if idx == 0:
            d.rounded_rectangle([wx + 10, py - 3, wx + sb_w - 10, py + 23], radius=7, fill=(*rgb(accent), 48))
            d.text((wx + 24, py + 2), name, fill=fg, font=font(12, bold=True))
        else:
            d.text((wx + 24, py + 2), name, fill=fg_sec, font=font(12))

    # Modern layered folder grid inside canvas
    folders = ["Documents", "Downloads", "Projects", "Pictures", "Music", "Videos"]
    for idx, nm in enumerate(folders):
        fx = wx + sb_w + 38 + (idx % 3) * 146
        fy = tb_y + 74 + (idx // 3) * 124
        d.rounded_rectangle([fx, fy + 4, fx + 72, fy + 56], radius=9, fill=(*rgb("#2563eb"), 255))
        d.rounded_rectangle([fx, fy, fx + 34, fy + 16], radius=6, fill=(*rgb("#3b82f6"), 255))
        d.rounded_rectangle([fx, fy + 14, fx + 72, fy + 58], radius=9, fill=(*rgb("#60a5fa"), 255),
                            outline=(255, 255, 255, 95), width=1)
        d.text((fx + 6, fy + 66), nm, fill=fg, font=font(11))

    # Subtle statusbar
    d.rectangle([wx + 1, wy + wh - 24, wx + ww - 1, wy + wh - 1], fill=(*rgb(t["bg_base"]), 255))
    d.line([(wx + 1, wy + wh - 24), (wx + ww - 1, wy + wh - 24)], fill=bd_sub, width=1)
    d.text((wx + 16, wy + wh - 19), "6 items   |   42.8 GiB free", fill=fg_mut, font=font(10))

    # 3. Sleek Terminal window overlapping right side
    tx, ty, tw, th = 752, 168, 466, 304
    for s in range(16, 0, -2):
        a = int((18 - s) * (3.8 if mode == "dark" else 2.0))
        d.rounded_rectangle([tx - s // 2, ty - s // 4 + 8, tx + tw + s // 2, ty + th + s], radius=16, fill=(0, 0, 0, a))
    d.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=12, fill=(*rgb(t["terminal_bg"]), 248),
                        outline=(*rgb(t["border"]), 255), width=1)
    d.rounded_rectangle([tx + 1, ty + 1, tx + tw - 1, ty + 32], radius=11, fill=(*rgb(t["bg_titlebar_inactive"]), 255))
    d.rectangle([tx + 1, ty + 18, tx + tw - 1, ty + 32], fill=(*rgb(t["bg_titlebar_inactive"]), 255))
    d.line([(tx + 1, ty + 32), (tx + tw - 1, ty + 32)], fill=bd_sub, width=1)
    for i in range(3):
        cx = tx + 18 + i * 20
        d.ellipse([cx - 6, ty + 10, cx + 6, ty + 22], fill=(*rgb(t["inactive_dot"]), 255))
    d.text((tx + tw // 2 - 28, ty + 8), "Terminal", fill=fg_mut, font=font(12, bold=True))

    tfg = (*rgb(t["terminal_fg"]), 255)
    tacc = (*rgb(accent), 255)
    lines = [
        ("user@meowos ~ $ ", "meowos-theme status"),
        ("", f"mode: {mode}   accent: {accent}"),
        ("", "icons: MeowOS-Icons   wm: MeowOS-" + mode.title()),
        ("user@meowos ~ $ ", "meowos-profile start"),
        ("", "compositor: picom (smooth, 12px radius)"),
        ("user@meowos ~ $ ", "_"),
    ]
    for i, (prompt, cmd) in enumerate(lines):
        ly = ty + 54 + i * 28
        pf = font(12, bold=True)
        d.text((tx + 20, ly), prompt, fill=tacc, font=pf)
        pw = int(d.textlength(prompt, font=pf)) if prompt else 0
        d.text((tx + 20 + pw, ly), cmd, fill=tfg, font=font(12))

    # 4. Floating notification toast (top-right)
    nx, ny, nw, nh = W - 294, 46, 272, 68
    d.rounded_rectangle([nx, ny, nx + nw, ny + nh], radius=14,
                        fill=(*rgb(t["bg_elevated"]), 238), outline=bd_sub, width=1)
    d.ellipse([nx + 14, ny + 18, nx + 44, ny + 48], fill=(*rgb(accent), 235))
    d.text((nx + 58, ny + 16), f"Meow OS {mode.title()} Mode", fill=fg, font=font(12, bold=True))
    d.text((nx + 58, ny + 36), "Unified theme & icons applied.", fill=fg_sec, font=font(11))

    # 5. Floating centered glass bottom dock
    dock_icons = [
        ("#475569", "#334155", "grid"),
        ("#5fb0ff", "#2563eb", "files"),
        ("#272d3a", "#11151d", "term"),
        ("#fbbf24", "#d97706", "notes"),
        ("#fb7185", "#7c3aed", "photos"),
        ("#94a3b8", "#475569", "settings"),
    ]
    icon_s, gap, pad_x = 38, 12, 16
    dock_w = len(dock_icons) * icon_s + (len(dock_icons) - 1) * gap + pad_x * 2 + 16
    dock_h = 56
    dx = (W - dock_w) // 2
    dy = H - dock_h - 14
    for s in range(14, 0, -2):
        d.rounded_rectangle([dx - s // 2, dy + 4, dx + dock_w + s // 2, dy + dock_h + s], radius=22,
                            fill=(0, 0, 0, int((16 - s) * 3.0)))
    dock_bg = (*rgb("#1c2029" if mode == "dark" else "#ffffff"), 205)
    d.rounded_rectangle([dx, dy, dx + dock_w, dy + dock_h], radius=18, fill=dock_bg, outline=bd_sub, width=1)
    for i, (c1, c2, kind) in enumerate(dock_icons):
        extra = 12 if i >= 1 else 0
        ix = dx + pad_x + i * (icon_s + gap) + extra
        iy = dy + (dock_h - icon_s) // 2
        if i == 1:
            d.line([(ix - 8, dy + 12), (ix - 8, dy + dock_h - 12)], fill=bd_sub, width=1)
        draw_squircle_icon(d, ix, iy, icon_s, c1, c2, kind)
        if kind in ("files", "term"):
            d.ellipse([ix + icon_s // 2 - 2, dy + dock_h - 7, ix + icon_s // 2 + 2, dy + dock_h - 3],
                      fill=(*rgb(accent), 255))

    # Subtle bottom-left label
    d.text((16, H - 22), f"Meow OS 2.0 Design-System Preview ({mode.title()})", fill=fg_mut, font=font(10))
    return Image.alpha_composite(img, ov).convert("RGB")


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    after_dark = render_desktop("dark")
    after_light = render_desktop("light")
    after_dark.save(DOCS / "after-dark.png")
    after_light.save(DOCS / "after-light.png")

    # Side-by-side comparison sheet (Original vs Redesigned)
    dark_path = DOCS / "preview-dark.png"
    light_path = DOCS / "preview-light.png"
    if not (dark_path.exists() and light_path.exists()):
        print("Rendered after-dark.png, after-light.png (skipped comparison: baseline previews missing)")
        return
    before_dark = Image.open(dark_path).convert("RGB").resize((620, 349), Image.Resampling.LANCZOS)
    before_light = Image.open(light_path).convert("RGB").resize((620, 349), Image.Resampling.LANCZOS)
    comp = Image.new("RGB", (1300, 810), rgb("#0f172a"))
    cd = ImageDraw.Draw(comp)
    cd.text((24, 14), "Meow OS Redesign: Before (Original Baseline) vs After (2.0 Design-System Preview)", fill=(241, 245, 249), font=font(18, bold=True))
    cd.text((24, 48), "BEFORE — Original Dark (preview-dark.png)", fill=(148, 163, 184), font=font(12, bold=True))
    cd.text((658, 48), "AFTER — Meow OS 2.0 Dark (design-system preview)", fill=(96, 165, 250), font=font(12, bold=True))
    comp.paste(before_dark, (24, 70))
    comp.paste(after_dark.resize((620, 349), Image.Resampling.LANCZOS), (658, 70))

    cd.text((24, 434), "BEFORE — Original Light (preview-light.png)", fill=(148, 163, 184), font=font(12, bold=True))
    cd.text((658, 434), "AFTER — Meow OS 2.0 Light (design-system preview)", fill=(96, 165, 250), font=font(12, bold=True))
    comp.paste(before_light, (24, 456))
    comp.paste(after_light.resize((620, 349), Image.Resampling.LANCZOS), (658, 456))
    comp.save(DOCS / "before-after-comparison.png")
    print("Rendered after-dark.png, after-light.png, and before-after-comparison.png")


if __name__ == "__main__":
    main()
