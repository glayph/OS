#!/usr/bin/env python3
"""Render ultra-minimal pure monochrome Meow OS 3.0 preview mockups
and side-by-side comparison against the original baseline screenshots.
"""
from __future__ import annotations

import json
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
    c = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(c, size) if Path(c).exists() else ImageFont.load_default()


def draw_mono_bg(mode: str) -> Image.Image:
    c0, c1 = (rgb("#050506"), rgb("#18181c")) if mode == "dark" else (rgb("#fcfcfc"), rgb("#d4d4d8"))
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

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    # Soft studio halo
    cx, cy = int(W * 0.72), int(H * 0.28)
    for step in range(30, 0, -1):
        rr = int(420 * (step / 30))
        a = int((2.8 if mode == "dark" else 6.0) * (1 - step / 32))
        col = (244, 244, 245, a) if mode == "dark" else (255, 255, 255, a)
        od.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)

    # Architectural monochrome circle arc
    arc_fill = (244, 244, 245, 11) if mode == "dark" else (24, 24, 27, 16)
    arc_stroke = (244, 244, 245, 34) if mode == "dark" else (255, 255, 255, 165)
    od.ellipse([480, 120, 1400, 1040], fill=arc_fill, outline=arc_stroke, width=1)
    return Image.alpha_composite(base, ov)


def draw_mono_icon(d: ImageDraw.ImageDraw, x: int, y: int, s: int, c1: str, c2: str, kind: str) -> None:
    d.rounded_rectangle([x, y, x + s, y + s], radius=int(s * 0.24), fill=(*rgb(c1), 255),
                        outline=(255, 255, 255, 48), width=1)
    d.rounded_rectangle([x + 1, y + s // 2, x + s - 1, y + s - 1], radius=int(s * 0.20), fill=(*rgb(c2), 185))
    cx, cy = x + s // 2, y + s // 2
    ink = (244, 244, 245, 240)
    if kind == "grid":
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                d.ellipse([cx + gx * 6 - 1.5, cy + gy * 6 - 1.5, cx + gx * 6 + 1.5, cy + gy * 6 + 1.5], fill=ink)
    elif kind == "files":
        d.rounded_rectangle([x + 7, y + 10, x + s - 7, y + s - 8], radius=3, outline=ink, width=2)
        d.line([(x + 7, y + 14), (x + s - 7, y + 14)], fill=ink, width=1)
    elif kind == "term":
        d.line([(x + 10, y + 11), (cx - 1, cy), (x + 10, y + s - 11)], fill=ink, width=2)
        d.line([(cx + 1, y + s - 11), (x + s - 9, y + s - 11)], fill=(161, 161, 170, 240), width=2)
    elif kind == "notes":
        d.rounded_rectangle([x + 9, y + 7, x + s - 9, y + s - 7], radius=3, outline=ink, width=2)
        for off in (-4, 0, 4):
            d.line([(x + 13, cy + off), (x + s - 13, cy + off)], fill=ink, width=1)
    elif kind == "photos":
        d.rounded_rectangle([x + 7, y + 10, x + s - 7, y + s - 10], radius=3, outline=ink, width=2)
        d.ellipse([x + 11, y + 13, x + 15, y + 17], fill=ink)
        d.line([(x + 9, y + s - 12), (cx - 2, cy + 1), (cx + 3, cy + 5), (x + s - 9, y + s - 12)], fill=ink, width=2)
    elif kind == "settings":
        d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], outline=ink, width=2)
        d.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=ink)


def render_desktop(mode: str) -> Image.Image:
    t = DS["themes"][mode]
    accent = t["accent"]
    img = draw_mono_bg(mode)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    bar_bg = (*rgb("#0c0c0e" if mode == "dark" else "#ffffff"), 198)
    bd = (255, 255, 255, 24) if mode == "dark" else (0, 0, 0, 22)
    fg = (*rgb(t["text_primary"]), 255)
    fg_sec = (*rgb(t["text_secondary"]), 255)
    fg_mut = (*rgb(t["text_muted"]), 255)

    # 1. Razor-thin 26px top bar
    d.rectangle([0, 0, W, 26], fill=bar_bg)
    d.line([(0, 26), (W, 26)], fill=bd, width=1)
    for i in range(4):
        pw = 16 if i == 0 else 6
        px_x = 14 + (0 if i == 0 else 16 + (i - 1) * 12 + 6)
        col = (*rgb(accent), 230) if i == 0 else (255, 255, 255, 45) if mode == "dark" else (0, 0, 0, 38)
        d.rounded_rectangle([px_x, 10, px_x + pw, 16], radius=3, fill=col)

    d.text((W // 2 - 54, 6), "Wed 23 Dec   14:37", fill=fg, font=font(11, bold=True))
    d.text((W - 122, 6), "Wi-Fi   Vol   100%", fill=fg_sec, font=font(10))
    d.ellipse([W - 22, 8, W - 12, 18], outline=fg, width=1)
    d.pieslice([W - 22, 8, W - 12, 18], -90, 90, fill=fg)

    # 2. Minimal monochrome Files window
    wx, wy, ww, wh = 76, 80, 636, 430
    for s in range(18, 0, -2):
        d.rounded_rectangle([wx - s // 2, wy + 8, wx + ww + s // 2, wy + wh + s], radius=16,
                            fill=(0, 0, 0, int((20 - s) * (4.4 if mode == "dark" else 1.8))))
    d.rounded_rectangle([wx, wy, wx + ww, wy + wh], radius=12, fill=(*rgb(t["bg_surface"]), 255),
                        outline=(*rgb(t["border"]), 255), width=1)
    d.rounded_rectangle([wx + 1, wy + 1, wx + ww - 1, wy + 29], radius=11, fill=(*rgb(t["bg_titlebar"]), 255))
    d.rectangle([wx + 1, wy + 16, wx + ww - 1, wy + 29], fill=(*rgb(t["bg_titlebar"]), 255))
    d.line([(wx + 1, wy + 29), (wx + ww - 1, wy + 29)], fill=bd, width=1)
    ctrls = (DS["window_controls"]["close_dark"], DS["window_controls"]["minimize_dark"], DS["window_controls"]["maximize_dark"]) if mode == "dark" else (DS["window_controls"]["close_light"], DS["window_controls"]["minimize_light"], DS["window_controls"]["maximize_light"])
    for i, c in enumerate(ctrls):
        cx = wx + 18 + i * 18
        d.ellipse([cx - 4.8, wy + 10, cx + 4.8, wy + 19.6], fill=(*rgb(c), 255))
    d.text((wx + ww // 2 - 18, wy + 7), "Files", fill=fg, font=font(12, bold=True))

    tb_y = wy + 30
    d.rectangle([wx + 1, tb_y, wx + ww - 1, tb_y + 40], fill=(*rgb(t["bg_base"]), 255))
    d.line([(wx + 1, tb_y + 40), (wx + ww - 1, tb_y + 40)], fill=bd, width=1)
    d.rounded_rectangle([wx + 76, tb_y + 8, wx + ww - 54, tb_y + 32], radius=12,
                        fill=(*rgb(t["bg_elevated"]), 255), outline=bd, width=1)
    d.text((wx + 22, tb_y + 11), "<   >", fill=fg_sec, font=font(12, bold=True))
    d.text((wx + 92, tb_y + 12), "Home  /  Meow OS", fill=fg_sec, font=font(11))

    sb_w = 156
    d.rectangle([wx + 1, tb_y + 41, wx + sb_w, wy + wh - 24], fill=(*rgb(t["bg_sidebar"]), 255))
    d.line([(wx + sb_w, tb_y + 41), (wx + sb_w, wy + wh - 24)], fill=bd, width=1)
    for idx, nm in enumerate(("Home", "Documents", "Downloads", "Pictures", "Music", "Trash")):
        py = tb_y + 62 + idx * 30
        if idx == 0:
            d.rounded_rectangle([wx + 10, py - 3, wx + sb_w - 10, py + 21], radius=7,
                                fill=(*rgb(accent), 32 if mode == "dark" else 22))
            d.text((wx + 22, py + 2), nm, fill=fg, font=font(11, bold=True))
        else:
            d.text((wx + 22, py + 2), nm, fill=fg_sec, font=font(11))

    for idx, nm in enumerate(("Documents", "Downloads", "Projects", "Pictures", "Music", "Videos")):
        fx = wx + sb_w + 38 + (idx % 3) * 144
        fy = tb_y + 72 + (idx // 3) * 120
        d.rounded_rectangle([fx, fy + 4, fx + 70, fy + 54], radius=8, fill=(*rgb("#3f3f46"), 255))
        d.rounded_rectangle([fx, fy, fx + 32, fy + 14], radius=5, fill=(*rgb("#27272a"), 255))
        d.rounded_rectangle([fx, fy + 14, fx + 70, fy + 56], radius=8, fill=(*rgb("#52525b"), 255),
                            outline=(255, 255, 255, 48), width=1)
        d.text((fx + 6, fy + 64), nm, fill=fg, font=font(11))

    d.rectangle([wx + 1, wy + wh - 24, wx + ww - 1, wy + wh - 1], fill=(*rgb(t["bg_base"]), 255))
    d.line([(wx + 1, wy + wh - 24), (wx + ww - 1, wy + wh - 24)], fill=bd, width=1)
    d.text((wx + 16, wy + wh - 18), "6 items   |   42.8 GiB free", fill=fg_mut, font=font(10))

    # 3. Minimal monochrome Terminal window
    tx, ty, tw, th = 744, 174, 464, 294
    for s in range(16, 0, -2):
        d.rounded_rectangle([tx - s // 2, ty + 8, tx + tw + s // 2, ty + th + s], radius=16,
                            fill=(0, 0, 0, int((18 - s) * (4.0 if mode == "dark" else 1.7))))
    d.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=12, fill=(*rgb(t["terminal_bg"]), 246),
                        outline=(*rgb(t["border"]), 255), width=1)
    d.rounded_rectangle([tx + 1, ty + 1, tx + tw - 1, ty + 29], radius=11, fill=(*rgb(t["bg_titlebar_inactive"]), 255))
    d.rectangle([tx + 1, ty + 16, tx + tw - 1, ty + 29], fill=(*rgb(t["bg_titlebar_inactive"]), 255))
    d.line([(tx + 1, ty + 29), (tx + tw - 1, ty + 29)], fill=bd, width=1)
    for i in range(3):
        cx = tx + 18 + i * 18
        d.ellipse([cx - 4.8, ty + 10, cx + 4.8, ty + 19.6], fill=(*rgb(t["inactive_dot"]), 255))
    d.text((tx + tw // 2 - 26, ty + 7), "Terminal", fill=fg_mut, font=font(11, bold=True))

    pf = font(11, bold=True)
    tf = font(11)
    for i, (prompt, cmd) in enumerate([
        ("user@meowos ~ $ ", "meowos-theme status"),
        ("", f"mode: {mode}   motion: smooth (picom 12+)"),
        ("", "radius: 12px   dock: 20px   fade: 6ms"),
        ("user@meowos ~ $ ", "meowos-theme motion smooth"),
        ("", "animations: open · close · geometry · fly-in"),
        ("user@meowos ~ $ ", "_"),
    ]):
        ly = ty + 52 + i * 28
        d.text((tx + 20, ly), prompt, fill=fg, font=pf)
        pw = int(d.textlength(prompt, font=pf)) if prompt else 0
        d.text((tx + 20 + pw, ly), cmd, fill=fg_sec if not prompt else fg, font=tf)

    # 4. Minimal monochrome notification toast
    nx, ny, nw, nh = W - 282, 44, 260, 62
    d.rounded_rectangle([nx, ny, nx + nw, ny + nh], radius=14, fill=(*rgb(t["bg_elevated"]), 238), outline=bd, width=1)
    d.ellipse([nx + 14, ny + 18, nx + 40, ny + 44], fill=(*rgb(accent), 230))
    d.text((nx + 54, ny + 14), f"Meow OS {mode.title()}", fill=fg, font=font(11, bold=True))
    d.text((nx + 54, ny + 33), "Dynamic motion active.", fill=fg_sec, font=font(10))

    # 5. Ultra-minimal floating glass dock
    dock_icons = [
        ("#3f3f46", "#18181b", "grid"),
        ("#3f3f46", "#18181b", "files"),
        ("#27272a", "#09090b", "term"),
        ("#52525b", "#27272a", "notes"),
        ("#3f3f46", "#18181b", "photos"),
        ("#52525b", "#27272a", "settings"),
    ]
    icon_s, gap, pad_x = 34, 12, 14
    dock_w = len(dock_icons) * icon_s + (len(dock_icons) - 1) * gap + pad_x * 2 + 14
    dock_h = 52
    dx, dy = (W - dock_w) // 2, H - dock_h - 14
    for s in range(14, 0, -2):
        d.rounded_rectangle([dx - s // 2, dy + 4, dx + dock_w + s // 2, dy + dock_h + s], radius=24,
                            fill=(0, 0, 0, int((16 - s) * 2.8)))
    d.rounded_rectangle([dx, dy, dx + dock_w, dy + dock_h], radius=20,
                        fill=(*rgb("#141418" if mode == "dark" else "#ffffff"), 200), outline=bd, width=1)
    for i, (c1, c2, kind) in enumerate(dock_icons):
        extra = 10 if i >= 1 else 0
        ix = dx + pad_x + i * (icon_s + gap) + extra
        iy = dy + (dock_h - icon_s) // 2 - (3 if kind == "files" else 0)  # show subtle hover lift
        if i == 1:
            d.line([(ix - 7, dy + 12), (ix - 7, dy + dock_h - 12)], fill=bd, width=1)
        draw_mono_icon(d, ix, iy, icon_s, c1, c2, kind)
        if kind in ("files", "term"):
            d.rounded_rectangle([ix + icon_s // 2 - 5, dy + dock_h - 5, ix + icon_s // 2 + 5, dy + dock_h - 3],
                                radius=1, fill=(*rgb(accent), 240))

    d.text((16, H - 22), f"Meow OS 3.0 Monochrome Minimal Preview ({mode.title()})", fill=fg_mut, font=font(10))
    return Image.alpha_composite(img, ov).convert("RGB")


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    dark = render_desktop("dark")
    light = render_desktop("light")
    dark.save(DOCS / "v3-monochrome-dark.png")
    light.save(DOCS / "v3-monochrome-light.png")

    dark_path = DOCS / "preview-dark.png"
    light_path = DOCS / "preview-light.png"
    if not (dark_path.exists() and light_path.exists()):
        print("Rendered v3-monochrome-dark.png, v3-monochrome-light.png (skipped comparison: baseline previews missing)")
        return
    bd = Image.open(dark_path).convert("RGB").resize((620, 349), Image.Resampling.LANCZOS)
    bl = Image.open(light_path).convert("RGB").resize((620, 349), Image.Resampling.LANCZOS)
    comp = Image.new("RGB", (1300, 810), rgb("#09090b"))
    cd = ImageDraw.Draw(comp)
    cd.text((24, 14), "Meow OS 3.0: Original Baseline vs Ultra-Minimal Monochrome + Dynamic Motion", fill=(244, 244, 245), font=font(17, bold=True))
    cd.text((24, 48), "BEFORE — Original Dark", fill=(113, 113, 122), font=font(12, bold=True))
    cd.text((658, 48), "AFTER — Minimal Monochrome Dark (design-system preview)", fill=(244, 244, 245), font=font(12, bold=True))
    comp.paste(bd, (24, 70))
    comp.paste(dark.resize((620, 349), Image.Resampling.LANCZOS), (658, 70))

    cd.text((24, 434), "BEFORE — Original Light", fill=(113, 113, 122), font=font(12, bold=True))
    cd.text((658, 434), "AFTER — Minimal Monochrome Light (design-system preview)", fill=(244, 244, 245), font=font(12, bold=True))
    comp.paste(bl, (24, 456))
    comp.paste(light.resize((620, 349), Image.Resampling.LANCZOS), (658, 456))
    comp.save(DOCS / "before-after-v3-monochrome.png")
    print("Rendered v3-monochrome-dark.png, v3-monochrome-light.png, before-after-v3-monochrome.png")


if __name__ == "__main__":
    main()
