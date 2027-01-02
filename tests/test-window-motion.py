#!/usr/bin/env python3
"""Static integration contracts for Picom motion, Dock targets and Snap Assist."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
picom = (ROOT / "desktop/animations/picom.conf").read_text(encoding="utf-8")
dock = (ROOT / "desktop/shell/meowos-dock").read_text(encoding="utf-8")
patch = (ROOT / "build/common/picom-shadow-strength.patch").read_text(encoding="utf-8")
xfwm = (ROOT / "desktop/xfce/xfconf/xfce-perchannel-xml/xfwm4.xml").read_text(encoding="utf-8")
common = (ROOT / "build/common/desktop.sh").read_text(encoding="utf-8")
design = json.loads((ROOT / "desktop/themes/design-system.json").read_text(encoding="utf-8"))

assert "fading = false;" in picom
# Picom 12 rejects comparisons and ternaries, which silently drops the whole animation.
expressions = [line for line in picom.splitlines() if not line.lstrip().startswith("#")]
assert not any("?" in line for line in expressions), "picom expressions cannot use ?:"
for trigger in ("open", "close", "hide", "show"):
    assert f'triggers = [ "{trigger}" ]' in picom
assert "window-dock-target-valid" in picom
assert "window-dock-target-x" in picom and "window-dock-target-y" in picom
# Maximise/snap animate only with the patch that keeps moves and interactive resizing direct.
zoom_patch = (ROOT / "build/common/picom-zoom-jump.patch").read_text(encoding="utf-8")
assert 'triggers = [ "geometry" ]' in picom and "ANIMATION_TRIGGER_GEOMETRY" in zoom_patch
assert "width - win_ctx.width_before) < 96" in zoom_patch
assert "picom-zoom-jump.patch" in (ROOT / "build/common/desktop.sh").read_text(encoding="utf-8")
assert "meowos-snap-assist" in picom and "animations = ();" in picom
# No blur under an app window while it animates (it would be redrawn over the whole window each frame).
blur_patch = (ROOT / "build/common/picom-motion-blur.patch").read_text(encoding="utf-8")
assert "running_animation_instance != NULL" in blur_patch and "blur_opacity = 0" in blur_patch
assert "picom-motion-blur.patch" in (ROOT / "build/common/desktop.sh").read_text(encoding="utf-8")

assert "_MEOWOS_DOCK_TARGET" in patch
assert "window-dock-target-x" in patch and "window-dock-target-y" in patch
assert "meowos_dock_target_valid" in patch

assert "def update_minimize_targets(self):" in dock
assert "target_publisher.publish(changed)" in dock
assert "xprop" in dock and "_MEOWOS_DOCK_TARGET" in dock  # fallback only
assert "meowos_x11.py" in common
assert "self.snap_assist.observe(window)" in dock
assert "set_pass_through(True)" in dock
assert "wmctrl" in dock
assert "button.translate_coordinates(bar.win" in dock

assert 'name="tile_on_move" type="bool" value="false"' in xfwm
assert "meowos_snap.py" in common
for package_file in ("build/arch/packages.txt", "build/debian/packages.txt", "installer/install-desktop.sh"):
    assert "wmctrl" in (ROOT / package_file).read_text(encoding="utf-8")

# The shell moves popups in and out itself (picom must not add a second animation): every popup
# opens with popup_motion() and closes through dismiss().
assert "def dismiss(window, on_done=None):" in dock and dock.count("dismiss(") == 8     # definition + seven popups
for needle in ("role = 'meowos-popup'", "role = 'meowos-popup-top'"):
    assert needle in picom
assert "def popup_motion(" in dock and dock.count("popup_motion(") >= 5 and "'popup.open'" in dock and "'popup.close'" in dock
# One frame source: no surface runs its own animation loop.
assert "add_tick_callback" not in dock and "fade_step" not in dock
assert "Gtk.Revealer" not in dock and "add_tick_callback(self.animate)" not in dock

# Alt+Tab and Super+Tab open while their hotkey still holds the keyboard: never close on one refusal.
windows = (ROOT / "desktop/shell/meowos_windows.py").read_text(encoding="utf-8")
assert windows.count("seat.grab(win.get_window()") == 1 and windows.count("grab_when_free(") == 4

# One source of truth: picom.conf and the design system follow desktop/lib/meowos_tokens.py.
import subprocess
import sys
subprocess.run([sys.executable, str(ROOT / "desktop/animations/generate_motion.py"), "--check"], check=True)
# Interrupting keeps the window where it is: each pair hands over one variable with one meaning.
picom_conf = (ROOT / "desktop/animations/picom.conf").read_text(encoding="utf-8")
assert picom_conf.count("var-shrink = {") == 2 and picom_conf.count("var-p = {") == 2
sys.path.insert(0, str(ROOT / "desktop/lib"))
from meowos_tokens import TOKENS, seconds
motion = design["motion"]
for key, role in (("open", "window.open"), ("close", "window.close"), ("minimize", "window.minimize"),
                  ("restore", "window.restore"), ("menu", "menu.open")):
    assert motion[f"{key}_duration_s"] == seconds(role), key
assert motion["geometry_duration_s"] == seconds("window.zoom")
assert max(token.duration_ms for token in TOKENS.values()) <= 400, "keep it snappy"

# The GTK theme's CSS fades use the same durations.
theme = (ROOT / "desktop/themes/meowos-theme").read_text(encoding="utf-8")
import re
used = {int(value) for value in re.findall(r"animation: meowos_fade_in (\d+)ms", theme)}
assert used == {TOKENS["menu.open"].duration_ms, TOKENS["toast.enter"].duration_ms}, used
print("window motion / Dock target / Snap Assist integration: PASS")

# A window's shadow has its own transform: every animation that moves or shrinks a window takes it along.
block = (ROOT / 'desktop/animations/picom.conf').read_text(encoding='utf-8')
block = block.split('# >motion:windows', 1)[1].split('# <motion:windows', 1)[0]
animations = block.split('{ triggers = ')[1:]
assert len(animations) == 5
for animation in animations:
    for key in ('shadow-scale-x', 'shadow-scale-y', 'shadow-offset-x', 'shadow-offset-y'):
        assert key in animation, (animation.splitlines()[0], key)
