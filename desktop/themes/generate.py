#!/usr/bin/env python3
"""Generate Meow OS 4.0 Aurora Glass assets:
- Anti-aliased rounded xfwm4 window decorations (28px, Aurora Glass controls)
- Tonal SVG wallpapers (subtle depth)
- Minimal SVG icon theme (MeowOS-Icons, inherits Adwaita)
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT_DESKTOP = HERE.parent
DS = json.loads((HERE / "design-system.json").read_text())

H = DS["dimensions"]["titlebar_height"]   # 28px
B = DS["dimensions"]["window_border"]     # 1px
GRIP = DS["dimensions"]["window_grip"]     # width of the frame the pointer can resize by
CORNER = 16                                # a bottom corner is wider, to resize both ways
SZ = 18
RADIUS_TOP = DS["radii"]["xfwm_top"]      # 8px
SS = 4


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def blend(bg: tuple[int, int, int], fg: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    return tuple(int(round(bg[i] * (1.0 - alpha) + fg[i] * alpha)) for i in range(3))


def write_xpm_from_image(path: Path, img: Image.Image) -> None:
    w, h = img.size
    px = img.load()
    alphabet = (
        ".+#@$%&*=-;>,')!~{]^/(_:<[}|1234567890"
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    )
    palette_map: dict[str, str] = {}
    used_chars: list[tuple[str, str]] = []

    def sym(color_str: str) -> str:
        if color_str not in palette_map:
            idx = len(used_chars)
            if idx >= len(alphabet):
                if color_str == "None":
                    return used_chars[0][0]
                cr, cg, cb = hex_to_rgb(color_str)
                best_ch = used_chars[0][0]
                best_d = 10**9
                for ch, col in used_chars:
                    if col == "None":
                        continue
                    er, eg, eb = hex_to_rgb(col)
                    d = (cr - er) ** 2 + (cg - eg) ** 2 + (cb - eb) ** 2
                    if d < best_d:
                        best_d = d
                        best_ch = ch
                return best_ch
            ch = alphabet[idx]
            palette_map[color_str] = ch
            used_chars.append((ch, color_str))
        return palette_map[color_str]

    rows = []
    for y in range(h):
        row_chars = []
        for x in range(w):
            r, g, b, a = px[x, y]
            col = "None" if a < 128 else rgb_to_hex((r & 0xFE, g & 0xFE, b & 0xFE))
            row_chars.append(sym(col))
        rows.append("".join(row_chars))

    lines = [f'"{w} {h} {len(used_chars)} 1"']
    for ch, col in used_chars:
        lines.append(f'"{ch} c {col}"')
    for row in rows:
        lines.append(f'"{row}"')
    path.write_text("/* XPM */\nstatic char *i[] = {\n" + ",\n".join(lines) + "};\n")


def make_solid_img(w: int, h: int, hex_col: str) -> Image.Image:
    return Image.new("RGBA", (w, h), (*hex_to_rgb(hex_col), 255))


def make_title_slice(bg_hex: str, top_hi: str, border_hex: str) -> Image.Image:
    img = make_solid_img(4, H, bg_hex)
    px = img.load()
    th = (*hex_to_rgb(top_hi), 255)
    bd = (*hex_to_rgb(border_hex), 255)
    for x in range(4):
        px[x, 0] = bd
        px[x, 1] = th
        px[x, H - 1] = (*blend(hex_to_rgb(bg_hex), hex_to_rgb(border_hex), 0.3), 255)
    return img


def make_grip_img(width: int, height: int, edges: str, bg_hex: str, border_hex: str) -> Image.Image:
    """A piece of the resize frame with a B px outline on the named outer edges (l, r, b)."""
    img = Image.new("RGBA", (width, height), (*hex_to_rgb(bg_hex), 255))
    draw = ImageDraw.Draw(img)
    line = (*hex_to_rgb(border_hex), 255)
    if "l" in edges:
        draw.rectangle((0, 0, B - 1, height - 1), fill=line)
    if "r" in edges:
        draw.rectangle((width - B, 0, width - 1, height - 1), fill=line)
    if "b" in edges:
        draw.rectangle((0, height - B, width - 1, height - 1), fill=line)
    return img


def make_corner_top(side: str, bg_hex: str, border_hex: str, hi_hex: str) -> Image.Image:
    cw = max(RADIUS_TOP, B + 2)
    img = Image.new("RGBA", (cw * SS, H * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bg = (*hex_to_rgb(bg_hex), 255)
    bd = (*hex_to_rgb(border_hex), 255)
    hi = (*hex_to_rgb(hi_hex), 255)
    ext = 20 * SS
    r = RADIUS_TOP * SS
    if side == "left":
        box = (0, 0, cw * SS + ext, H * SS + ext)
        inner_box = (B * SS, B * SS, cw * SS + ext, H * SS + ext)
    else:
        box = (-ext, 0, cw * SS - 1, H * SS + ext)
        inner_box = (-ext, B * SS, cw * SS - 1 - B * SS, H * SS + ext)
    draw.rounded_rectangle(box, radius=r, fill=bd)
    draw.rounded_rectangle(inner_box, radius=max(0, r - B * SS), fill=bg)
    draw.line(
        [(r if side == "left" else 0, B * SS + SS // 2),
         (cw * SS if side == "left" else cw * SS - r, B * SS + SS // 2)],
        fill=hi, width=SS,
    )
    return img.resize((cw, H), Image.Resampling.LANCZOS)


def make_button_img(
    bg_hex: str,
    hi_hex: str,
    border_hex: str,
    dot_hex: str,
    glyph: str | None,
    glyph_hex: str,
    radius_px: float = 5.0,
) -> Image.Image:
    img = Image.new("RGBA", (SZ * SS, H * SS), (*hex_to_rgb(bg_hex), 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, SZ * SS, SS - 1], fill=(*hex_to_rgb(border_hex), 255))
    draw.rectangle([0, SS, SZ * SS, 2 * SS - 1], fill=(*hex_to_rgb(hi_hex), 255))
    line = blend(hex_to_rgb(bg_hex), hex_to_rgb(border_hex), 0.3)
    draw.rectangle([0, (H - 1) * SS, SZ * SS, H * SS], fill=(*line, 255))

    cx = (SZ * SS) / 2.0
    cy = (H * SS) / 2.0 + SS * 0.2
    r = radius_px * SS
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*hex_to_rgb(dot_hex), 255))

    if glyph:
        gc = (*hex_to_rgb(glyph_hex), 255)
        lw = int(round(1.25 * SS))
        d = r * 0.44
        if glyph == "close":
            draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=gc, width=lw)
            draw.line([(cx + d, cy - d), (cx - d, cy + d)], fill=gc, width=lw)
        elif glyph == "hide":
            draw.line([(cx - d * 1.1, cy), (cx + d * 1.1, cy)], fill=gc, width=lw)
        elif glyph == "maximize":
            draw.line([(cx - d * 0.9, cy), (cx + d * 0.9, cy)], fill=gc, width=lw)
            draw.line([(cx, cy - d * 0.9), (cx, cy + d * 0.9)], fill=gc, width=lw)
        elif glyph == "menu":
            # Wider apart than the other glyphs, or the three lines blur into one blob.
            for off in (-d * 1.3, 0, d * 1.3):
                draw.line([(cx - d * 1.4, cy + off), (cx + d * 1.4, cy + off)], fill=gc, width=lw)

    return img.resize((SZ, H), Image.Resampling.LANCZOS)


def generate_xfwm4() -> None:
    controls = DS["window_controls"]
    for mode_key, theme_name in (("light", "MeowOS-Light"), ("dark", "MeowOS-Dark")):
        t = DS["themes"][mode_key]
        out = HERE / theme_name / "xfwm4"
        out.mkdir(parents=True, exist_ok=True)
        bg_act = t["bg_titlebar"]
        bg_ina = t["bg_titlebar_inactive"]
        # Window outline: darker than UI dividers so tiled windows stay distinct.
        border = "#aeb3d0" if mode_key == "light" else "#4b5080"
        fg = t["text_primary"]
        fg_ina = t["text_muted"]
        idle = t["inactive_dot"]
        hi_act = rgb_to_hex(blend(hex_to_rgb(bg_act), (255, 255, 255), 0.50 if mode_key == "light" else 0.06))
        hi_ina = rgb_to_hex(blend(hex_to_rgb(bg_ina), (255, 255, 255), 0.35 if mode_key == "light" else 0.03))

        (out / "themerc").write_text(
            f"active_text_color={fg}\n"
            f"inactive_text_color={fg_ina}\n"
            "full_width_title=true\n"
            "title_shadow_active=false\n"
            "title_shadow_inactive=false\n"
            "button_offset=10\n"
            "button_spacing=2\n"
            "button_layout=CHM|O\n"
            "title_vertical_offset_active=1\n"
            "title_vertical_offset_inactive=1\n"
            "shadow_delta_height=4\n"
            "shadow_delta_width=0\n"
            "shadow_delta_x=0\n"
            "shadow_delta_y=-4\n"
            "show_app_icon=false\n"
        )

        # xfwm4 resizes only where the frame is drawn. A 1 px frame could hardly be grabbed, so the
        # sides and bottom are GRIP px: the outline, then the window's own background colour.
        for state, bg, hi in (("active", bg_act, hi_act), ("inactive", bg_ina, hi_ina)):
            title_img = make_title_slice(bg, hi, border)
            for i in range(1, 6):
                write_xpm_from_image(out / f"title-{i}-{state}.xpm", title_img)
            for name, width, height, edges in (
                    ("left", GRIP, 4, "l"), ("right", GRIP, 4, "r"), ("bottom", 4, GRIP, "b"),
                    ("bottom-left", CORNER, GRIP, "lb"), ("bottom-right", CORNER, GRIP, "rb")):
                write_xpm_from_image(out / f"{name}-{state}.xpm", make_grip_img(width, height, edges, bg, border))
            write_xpm_from_image(out / f"top-left-{state}.xpm", make_corner_top("left", bg, border, hi))
            write_xpm_from_image(out / f"top-right-{state}.xpm", make_corner_top("right", bg, border, hi))

        glyph_col = "#09090b"
        if mode_key == "light":
            btn_specs = (
                ("close", controls["close_light"]),
                ("hide", controls["minimize_light"]),
                ("maximize", controls["maximize_light"]),
            )
        else:
            btn_specs = (
                ("close", controls["close_dark"]),
                ("hide", controls["minimize_dark"]),
                ("maximize", controls["maximize_dark"]),
            )

        for btn_name, col_hex in btn_specs:
            press_col = rgb_to_hex(blend(hex_to_rgb(col_hex), (0, 0, 0) if mode_key == "light" else (255, 255, 255), 0.25))
            write_xpm_from_image(
                out / f"{btn_name}-active.xpm",
                make_button_img(bg_act, hi_act, border, col_hex, None, glyph_col, 4.8),
            )
            write_xpm_from_image(
                out / f"{btn_name}-inactive.xpm",
                make_button_img(bg_ina, hi_ina, border, idle, None, fg_ina, 4.8),
            )
            write_xpm_from_image(
                out / f"{btn_name}-prelight.xpm",
                make_button_img(bg_act, hi_act, border, col_hex, btn_name, glyph_col, 5.8),
            )
            write_xpm_from_image(
                out / f"{btn_name}-pressed.xpm",
                make_button_img(bg_act, hi_act, border, press_col, btn_name, glyph_col, 5.4),
            )

        menu_hov = rgb_to_hex(blend(hex_to_rgb(bg_act), hex_to_rgb(fg), 0.12))
        write_xpm_from_image(out / "menu-active.xpm", make_button_img(bg_act, hi_act, border, bg_act, "menu", t["text_secondary"], 5.5))
        write_xpm_from_image(out / "menu-inactive.xpm", make_button_img(bg_ina, hi_ina, border, bg_ina, "menu", t["text_muted"], 5.5))
        write_xpm_from_image(out / "menu-prelight.xpm", make_button_img(bg_act, hi_act, border, menu_hov, "menu", fg, 6.0))
        write_xpm_from_image(out / "menu-pressed.xpm", make_button_img(bg_act, hi_act, border, border, "menu", fg, 6.0))


def generate_wallpapers() -> None:
    wdir = ROOT_DESKTOP / "wallpapers"
    wdir.mkdir(parents=True, exist_ok=True)

    # Pure minimal silver-gelatin monochrome light wallpaper
    (wdir / "light.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#fcfcfc"/>
      <stop offset="52%" stop-color="#ededef"/>
      <stop offset="100%" stop-color="#d4d4d8"/>
    </linearGradient>
    <radialGradient id="halo" cx="72%" cy="28%" r="55%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.95"/>
      <stop offset="60%" stop-color="#e4e4e7" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#a1a1aa" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="arc" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#18181b" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#18181b" stop-opacity="0.16"/>
    </linearGradient>
  </defs>
  <rect width="1920" height="1080" fill="url(#bg)"/>
  <rect width="1920" height="1080" fill="url(#halo)"/>
  <circle cx="1380" cy="760" r="680" fill="url(#arc)"/>
  <circle cx="1380" cy="760" r="680" fill="none" stroke="#ffffff" stroke-opacity="0.65" stroke-width="1.5"/>
  <path d="M-40 840 C480 620 980 960 1960 660 L1960 1080 L-40 1080 Z" fill="#18181b" fill-opacity="0.05"/>
</svg>
""")

    # Pure minimal deep carbon monochrome dark wallpaper
    (wdir / "dark.svg").write_text("""<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#050506"/>
      <stop offset="52%" stop-color="#0f0f12"/>
      <stop offset="100%" stop-color="#18181c"/>
    </linearGradient>
    <radialGradient id="halo" cx="72%" cy="28%" r="55%">
      <stop offset="0%" stop-color="#e4e4e7" stop-opacity="0.20"/>
      <stop offset="52%" stop-color="#71717a" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="arc" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#f4f4f5" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#52525b" stop-opacity="0.02"/>
    </linearGradient>
  </defs>
  <rect width="1920" height="1080" fill="url(#bg)"/>
  <rect width="1920" height="1080" fill="url(#halo)"/>
  <circle cx="1380" cy="760" r="680" fill="url(#arc)"/>
  <circle cx="1380" cy="760" r="680" fill="none" stroke="#f4f4f5" stroke-opacity="0.12" stroke-width="1.2"/>
  <path d="M-40 840 C480 620 980 960 1960 660 L1960 1080 L-40 1080 Z" fill="#f4f4f5" fill-opacity="0.035"/>
</svg>
""")


def _write_svg(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.strip() + "\n")


def _folder_svg(glyph: str = "") -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="front" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#c4bcff"/>
      <stop offset="100%" stop-color="#7f70f5"/>
    </linearGradient>
    <linearGradient id="tab" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#8fdcea"/>
      <stop offset="100%" stop-color="#4a9fd0"/>
    </linearGradient>
  </defs>
  <path d="M6 16a6 6 0 0 1 6-6h12.5a5 5 0 0 1 3.7 1.6L32 16h20a6 6 0 0 1 6 6v28a6 6 0 0 1-6 6H12a6 6 0 0 1-6-6Z" fill="url(#tab)"/>
  <rect x="6" y="21" width="52" height="35" rx="6" fill="url(#front)"/>
  <rect x="6.5" y="21.5" width="51" height="34" rx="5.5" fill="none" stroke="#ffffff" stroke-opacity="0.22" stroke-width="1"/>
  {glyph}
</svg>"""


def _mono_squircle(c1: str, c2: str, inner: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="56" height="56" rx="14" fill="url(#bg)"/>
  <rect x="4.75" y="4.75" width="54.5" height="54.5" rx="13.25" fill="none" stroke="#ffffff" stroke-opacity="0.18" stroke-width="1"/>
  {inner}
</svg>"""


def _symbolic_svg(inner: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="#bebebe" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" class="symbolic">
  {inner}
</svg>"""


def generate_icons() -> None:
    base = ROOT_DESKTOP / "icons" / "MeowOS-Icons"
    (base / "index.theme").parent.mkdir(parents=True, exist_ok=True)
    (base / "index.theme").write_text("""[Icon Theme]
Name=MeowOS-Icons
Comment=Aurora Glass SVG icon theme for Meow OS 4.0
Inherits=Adwaita,hicolor
Directories=scalable/apps,scalable/places,scalable/actions,scalable/status

[scalable/apps]
Size=64
MinSize=16
MaxSize=256
Type=Scalable
Context=Applications

[scalable/places]
Size=64
MinSize=16
MaxSize=256
Type=Scalable
Context=Places

[scalable/actions]
Size=16
MinSize=16
MaxSize=64
Type=Scalable
Context=Actions

[scalable/status]
Size=16
MinSize=16
MaxSize=64
Type=Scalable
Context=Status
""")

    places = base / "scalable" / "places"
    apps = base / "scalable" / "apps"
    actions = base / "scalable" / "actions"
    status = base / "scalable" / "status"

    # Monochrome sculpted folders
    _write_svg(places / "folder.svg", _folder_svg())
    _write_svg(places / "user-home.svg", _folder_svg(
        '<path d="M23 39l9-8 9 8" fill="none" stroke="#f4f4f5" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    ))
    _write_svg(places / "folder-documents.svg", _folder_svg(
        '<path d="M26 35h12M26 40h12M26 45h8" stroke="#f4f4f5" stroke-width="2" stroke-linecap="round"/>'
    ))
    _write_svg(places / "folder-download.svg", _folder_svg(
        '<path d="M32 30v13m0 0l-5-5m5 5l5-5M24 47h16" stroke="#f4f4f5" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
    ))
    _write_svg(places / "folder-pictures.svg", _folder_svg(
        '<circle cx="27" cy="34" r="2.2" fill="#f4f4f5"/>'
        '<path d="M23 45l6-6 4 4 3-3 5 5" fill="none" stroke="#f4f4f5" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    ))
    _write_svg(places / "folder-music.svg", _folder_svg(
        '<path d="M29 44V32l10-2v12" fill="none" stroke="#f4f4f5" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="27" cy="44" r="2.6" fill="#f4f4f5"/><circle cx="37" cy="42" r="2.6" fill="#f4f4f5"/>'
    ))
    _write_svg(places / "folder-videos.svg", _folder_svg(
        '<polygon points="28,31 41,38.5 28,46" fill="#f4f4f5"/>'
    ))
    _write_svg(places / "user-desktop.svg", _folder_svg(
        '<rect x="23" y="31" width="18" height="12" rx="2" fill="none" stroke="#f4f4f5" stroke-width="1.8"/>'
        '<path d="M27 47h10" stroke="#f4f4f5" stroke-width="2" stroke-linecap="round"/>'
    ))
    _write_svg(places / "user-trash.svg", _mono_squircle(
        "#52525b", "#27272a",
        '<path d="M22 23h20M27 23v-3a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v3M24 23l1.8 22a3 3 0 0 0 3 2.8h6.4a3 3 0 0 0 3-2.8L40 23" fill="none" stroke="#f4f4f5" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
    ))

    # Minimal monochrome squircle app icons
    files_svg = _mono_squircle(
        "#3f3f46", "#18181b",
        '<rect x="16" y="20" width="32" height="24" rx="5" fill="none" stroke="#f4f4f5" stroke-width="2.6"/>'
        '<path d="M16 26h32" stroke="#f4f4f5" stroke-width="2"/>'
        '<path d="M25 35h14" stroke="#a1a1aa" stroke-width="2.4" stroke-linecap="round"/>'
    )
    for nm in ("org.xfce.thunar.svg", "system-file-manager.svg", "thunar.svg"):
        _write_svg(apps / nm, files_svg)

    term_svg = _mono_squircle(
        "#27272a", "#09090b",
        '<path d="M18 24l8 8-8 8" fill="none" stroke="#f4f4f5" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M30 40h15" stroke="#a1a1aa" stroke-width="3.2" stroke-linecap="round"/>'
    )
    for nm in ("org.xfce.terminal.svg", "utilities-terminal.svg", "xfce4-terminal.svg"):
        _write_svg(apps / nm, term_svg)

    notes_svg = _mono_squircle(
        "#52525b", "#27272a",
        '<rect x="17" y="15" width="30" height="34" rx="5" fill="none" stroke="#f4f4f5" stroke-width="2.4"/>'
        '<path d="M23 25h18M23 32h18M23 39h12" stroke="#f4f4f5" stroke-width="2.2" stroke-linecap="round"/>'
    )
    for nm in ("org.xfce.mousepad.svg", "accessories-text-editor.svg"):
        _write_svg(apps / nm, notes_svg)

    photos_svg = _mono_squircle(
        "#3f3f46", "#18181b",
        '<rect x="15" y="19" width="34" height="26" rx="5" fill="none" stroke="#f4f4f5" stroke-width="2.4"/>'
        '<circle cx="24" cy="27" r="2.8" fill="#f4f4f5"/>'
        '<path d="M17 42l9-9 7 7 5-5 9 7" fill="none" stroke="#f4f4f5" stroke-width="2.2" stroke-linejoin="round"/>'
    )
    for nm in ("org.xfce.ristretto.svg", "image-viewer.svg"):
        _write_svg(apps / nm, photos_svg)

    archive_svg = _mono_squircle(
        "#52525b", "#27272a",
        '<rect x="16" y="16" width="32" height="32" rx="5" fill="none" stroke="#f4f4f5" stroke-width="2.4"/>'
        '<path d="M32 16v22" stroke="#f4f4f5" stroke-width="2.6" stroke-dasharray="3 3"/>'
        '<rect x="28" y="34" width="8" height="9" rx="2" fill="#f4f4f5"/>'
    )
    for nm in ("xarchiver.svg", "package-x-generic.svg"):
        _write_svg(apps / nm, archive_svg)

    settings_svg = _mono_squircle(
        "#3f3f46", "#18181b",
        '<circle cx="32" cy="32" r="10" fill="none" stroke="#f4f4f5" stroke-width="3.6"/>'
        '<circle cx="32" cy="32" r="3.6" fill="#f4f4f5"/>'
        '<path d="M32 15v4M32 45v4M15 32h4M45 32h4M20 20l2.8 2.8M41.2 41.2L44 44M44 20l-2.8 2.8M22.8 41.2L20 44" stroke="#f4f4f5" stroke-width="3" stroke-linecap="round"/>'
    )
    for nm in ("org.xfce.settings.manager.svg", "preferences-system.svg"):
        _write_svg(apps / nm, settings_svg)

    _write_svg(apps / "meowos-theme.svg", _mono_squircle(
        "#27272a", "#09090b",
        '<circle cx="32" cy="32" r="13" fill="none" stroke="#f4f4f5" stroke-width="2.4"/>'
        '<path d="M32 19a13 13 0 0 1 0 26Z" fill="#f4f4f5"/>'
    ))

    # Crisp 1.3px symbolic icons
    _write_svg(actions / "view-app-grid-symbolic.svg", _symbolic_svg(
        '<circle cx="3.5" cy="3.5" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="8" cy="3.5" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="12.5" cy="3.5" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="3.5" cy="8" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="8" cy="8" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="12.5" cy="8" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="3.5" cy="12.5" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="8" cy="12.5" r="1" fill="#bebebe" stroke="none"/>'
        '<circle cx="12.5" cy="12.5" r="1" fill="#bebebe" stroke="none"/>'
    ))
    _write_svg(status / "weather-clear-night-symbolic.svg", _symbolic_svg(
        '<path d="M12.5 9.8A5.2 5.2 0 1 1 6.2 3.5a4.2 4.2 0 0 0 6.3 6.3Z" fill="#bebebe" stroke="none"/>'
    ))
    _write_svg(status / "weather-clear-symbolic.svg", _symbolic_svg(
        '<circle cx="8" cy="8" r="2.8" fill="#bebebe" stroke="none"/>'
        '<path d="M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.4 3.4l1.2 1.2M11.4 11.4l1.2 1.2M12.6 3.4l-1.2 1.2M4.6 11.4l-1.2 1.2"/>'
    ))
    _write_svg(status / "network-wireless-symbolic.svg", _symbolic_svg(
        '<path d="M2 6.5a8.8 8.8 0 0 1 12 0M4.5 9a5.2 5.2 0 0 1 7 0"/>'
        '<circle cx="8" cy="12" r="0.9" fill="#bebebe" stroke="none"/>'
    ))
    _write_svg(status / "audio-volume-high-symbolic.svg", _symbolic_svg(
        '<path d="M2.5 6h2.2l3.1-2.5v9L4.7 10H2.5Z" fill="#bebebe" stroke="none"/>'
        '<path d="M10.4 5.5a3.5 3.5 0 0 1 0 5M12.4 3.7a6 6 0 0 1 0 8.6"/>'
    ))
    _write_svg(status / "battery-full-symbolic.svg", _symbolic_svg(
        '<rect x="1.5" y="4.5" width="11.5" height="7" rx="1.6"/>'
        '<rect x="3.2" y="6.2" width="8.1" height="3.6" rx="0.6" fill="#bebebe" stroke="none"/>'
        '<path d="M14.3 6.6v2.8"/>'
    ))
    _write_svg(status / "preferences-system-notifications-symbolic.svg", _symbolic_svg(
        '<path d="M8 2a3.5 3.5 0 0 0-3.5 3.5v2.7L3 10.5h10l-1.5-2.3V5.5A3.5 3.5 0 0 0 8 2Z"/>'
        '<path d="M6.8 12.6a1.3 1.3 0 0 0 2.4 0"/>'
    ))
    _write_svg(actions / "system-shutdown-symbolic.svg", _symbolic_svg(
        '<path d="M8 2.2v5"/><path d="M5 4a5 5 0 1 0 6 0"/>'
    ))
    _write_svg(actions / "system-lock-screen-symbolic.svg", _symbolic_svg(
        '<rect x="3" y="7" width="10" height="6.5" rx="1.5"/>'
        '<path d="M5.2 7V5.2a2.8 2.8 0 0 1 5.6 0V7"/>'
    ))
    _write_svg(actions / "system-log-out-symbolic.svg", _symbolic_svg(
        '<path d="M6.5 2.5H3.8a1.3 1.3 0 0 0-1.3 1.3v8.4a1.3 1.3 0 0 0 1.3 1.3h2.7"/>'
        '<path d="M10.5 5l3 3-3 3M6 8h7.5"/>'
    ))
    _write_svg(actions / "edit-find-symbolic.svg", _symbolic_svg(
        '<circle cx="7" cy="7" r="4"/><path d="M10.2 10.2L13.5 13.5"/>'
    ))


if __name__ == "__main__":
    generate_xfwm4()
    generate_wallpapers()
    generate_icons()
    print("Generated Meow OS 4.0 Aurora Glass assets.")
