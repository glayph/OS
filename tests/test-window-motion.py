#!/usr/bin/env python3
"""Contracts for app-icon-directed minimize/restore and compositor timing."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
picom = (ROOT / "desktop/animations/picom.conf").read_text(encoding="utf-8")
dock = (ROOT / "desktop/shell/meowos-dock").read_text(encoding="utf-8")
patch = (ROOT / "build/ubuntu/picom-shadow-strength.patch").read_text(encoding="utf-8")
design = json.loads((ROOT / "desktop/themes/design-system.json").read_text(encoding="utf-8"))

assert "fading = false;" in picom
for trigger in ("open", "close", "hide", "show"):
    assert f'triggers = [ "{trigger}" ]' in picom
assert "window-dock-target-valid" in picom
assert "window-dock-target-x" in picom and "window-dock-target-y" in picom
assert 'triggers = [ "geometry" ]' not in picom
assert "animations = ();" in picom
assert "_MEOWOS_DOCK_TARGET" in patch
assert "window-dock-target-x" in patch and "window-dock-target-y" in patch
assert "meowos_dock_target_valid" in patch
assert "def update_minimize_targets(self):" in dock
assert "button.translate_coordinates(self.win" in dock
assert "xprop" in dock and "_MEOWOS_DOCK_TARGET" in dock
motion = design["motion"]
assert motion["open_duration_s"] == 0.20
assert motion["close_duration_s"] == 0.16
assert motion["minimize_duration_s"] == 0.30
assert motion["restore_duration_s"] == 0.28
assert motion["geometry_duration_s"] == 0.0
print("app-icon minimize/restore motion contract: PASS")
