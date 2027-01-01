#!/usr/bin/env python3
"""Shared Meow OS design tokens and WCAG contrast helpers."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_DARK_TEXT = "#09090b"
_LIGHT_TEXT = "#ffffff"


def parse_hex(value: str) -> tuple[int, int, int]:
    """Parse an exact #RRGGBB colour, rejecting shorthand and malformed values."""
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        raise ValueError(f"expected #RRGGBB colour, got {value!r}")
    return tuple(int(value[index:index + 2], 16) for index in (1, 3, 5))


def _linear(channel: int) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    red, green, blue = parse_hex(color)
    return (0.2126 * _linear(red) + 0.7152 * _linear(green) + 0.0722 * _linear(blue))


def contrast_ratio(foreground: str, background: str) -> float:
    first = relative_luminance(foreground)
    second = relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def readable_alpha(surface: str, text: str, wanted: float, ratio: float = 4.5) -> float:
    """The least alpha, not below `wanted`, at which `text` stays readable on a translucent `surface`
    over the worst possible backdrop: white behind light text, black behind dark text."""
    backdrop = 255 if relative_luminance(text) > 0.18 else 0
    rgb = parse_hex(surface)
    for step in range(max(0, round(wanted * 100)), 101):
        shown = "#" + "".join(f"{round(c * step / 100 + backdrop * (1 - step / 100)):02x}" for c in rgb)
        if contrast_ratio(text, shown) >= ratio:
            return max(wanted, step / 100)
    return 1.0


def best_foreground(background: str) -> str:
    """Return the darker or lighter UI text colour with the stronger WCAG ratio."""
    parse_hex(background)
    dark_ratio = contrast_ratio(_DARK_TEXT, background)
    light_ratio = contrast_ratio(_LIGHT_TEXT, background)
    return _DARK_TEXT if dark_ratio >= light_ratio else _LIGHT_TEXT


def _design_system_path() -> Path:
    configured = os.environ.get("MEOWOS_DESIGN_SYSTEM")
    if configured:
        path = Path(configured).expanduser()
        if path.is_file():
            return path
    installed = Path("/usr/share/meowos/design-system.json")
    if installed.is_file():
        return installed
    source = Path(__file__).resolve().parents[1] / "themes" / "design-system.json"
    if source.is_file():
        return source
    raise FileNotFoundError("Meow OS design-system.json was not found")


_DESIGN_SYSTEM_CACHE: dict[tuple[str, int, int], dict[str, Any]] = {}


def load_design_system(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    source = Path(path) if path else _design_system_path()
    stat = source.stat()
    key = (str(source), stat.st_mtime_ns, stat.st_size)
    cached = _DESIGN_SYSTEM_CACHE.get(key)
    if cached is not None:
        return dict(cached)
    with source.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("themes"), dict):
        raise ValueError(f"invalid Meow OS design system: {source}")
    _DESIGN_SYSTEM_CACHE[key] = data
    return dict(data)


def palette_for(mode: str, design_system: dict[str, Any] | None = None) -> dict[str, Any]:
    """Expose stable semantic aliases consumed by GTK, shell and greeter surfaces."""
    mode = "dark" if mode == "dark" else "light"
    source = design_system or load_design_system()
    colors = source["themes"][mode]
    return {
        "bg_base": colors["bg_base"],
        "bg_surface": colors["bg_surface"],
        "bg_sidebar": colors["bg_sidebar"],
        "bg_elevated": colors["bg_elevated"],
        "bg_panel": colors["bg_panel"],
        "bg_panel_rgba": colors["bg_panel_rgba"],
        "bg_dock": colors["bg_dock"],
        "bg_dock_rgba": colors["bg_dock_rgba"],
        "bg_hover": colors["bg_hover"],
        "bg_active": colors["bg_active"],
        "border": colors["border"],
        "border_subtle": colors["border_subtle"],
        "fg": colors["text_primary"],
        "fg_sec": colors["text_secondary"],
        "fg_muted": colors["text_muted"],
        "accent": colors["accent"],
        "accent_fg": colors.get("accent_foreground") or best_foreground(colors["accent"]),
        "accent_container": colors.get("accent_container", colors["bg_active"]),
        "term_bg": colors["terminal_bg"],
        "term_fg": colors["terminal_fg"],
        "term_cursor": colors["terminal_cursor"],
        "root_bg": colors["root_banner_bg"],
        "root_fg": colors["root_banner_fg"],
        "root_bd": colors["root_banner_border"],
    }


def cli(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "foreground":
        print(best_foreground(argv[1]))
        return 0
    if len(argv) == 2 and argv[0] == "palette" and argv[1] in ("light", "dark"):
        for key, value in palette_for(argv[1]).items():
            if isinstance(value, list):
                value = ",".join(str(part) for part in value)
            print(f"{key}\t{value}")
        return 0
    print("usage: meowos_colors.py foreground '#rrggbb' | palette light|dark", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(cli(sys.argv[1:]))
