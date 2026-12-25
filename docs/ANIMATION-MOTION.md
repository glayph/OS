# Window Motion Repair

## Problems confirmed in source

- The previous Picom `hide` animation always moved every minimized window to the monitor's bottom centre. It did not know the Dock button belonging to that application.
- `close` used a generic 0.95 scale and a short disappearance.
- Legacy compositor fading and per-trigger script opacity could both modify a window's opacity.
- An experimental Picom `geometry` trigger was enabled for normal/dialog windows. Picom documents that geometry triggers can run for manual move/resize, allowing compositor animation to compete with pointer-driven window movement.

## Changes

- New windows open with a restrained centre-origin 200ms scale/opacity transition.
- Closing windows use a 160ms centre-collapse/fade.
- Minimize is now a 300ms zoom toward the actual app button in the Dock. Restore follows the same Dock-to-window route in reverse (280ms).
- The Dock publishes the app button's centre as a two-cardinal `_MEOWOS_DOCK_TARGET` window property.
- The Meow OS Picom 12.5 patch validates this property and exposes its coordinates to animation scripts. If a target is not available, the compositor uses a bottom-centre fallback.
- Picom's legacy fade engine is disabled so the script opacity curve remains the only motion clock.
- The generic `geometry` animation is removed. XFWM owns move/resize and the pointer is no longer animated by Picom during manual drag.

## Limits

This produces a Dock-targeted zoom with macOS-like easing, not a pixel-identical macOS Genie mesh warp. Picom's script animation outputs support scale, translation and opacity, not a curved mesh deformation. A true Genie warp would need a custom renderer/shader path.

This implementation targets the existing X11/XFWM4 desktop. Live animation quality and frame pacing still require an actual session and hardware measurements.
