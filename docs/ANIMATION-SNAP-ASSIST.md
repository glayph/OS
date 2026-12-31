<a id="top"></a>

<p align="center"><img src="assets/snap.svg" alt="Window Motion and Snap Assist Repair" width="100%"/></p>

<p align="center"><a href="../README.md"><b>🏠 Home</b></a> · <a href="ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="redesign/create-big-plan.md"><b>✨ Redesign</b></a></p>

# 🪟 Window Motion and Snap Assist Repair

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><img src="assets/switching.gif" alt="Alt+Tab, task view, snapping a window to the left half and switching desktops" width="720"/><br/><sub>Recorded in a virtual display with software rendering; not a measure of speed on real hardware.</sub></p>

## Findings

1. The previous Picom minimise rule always travelled to the bottom-centre of the monitor. It had no per-application Dock destination.
2. The previous close rule used only a 0.95 scale and a short generic disappearance. Open/close, GTK shell transitions and compositor fading used separate timing curves.
3. The compositor's experimental `geometry` trigger was active during window moves and resizes. Picom documents that it can trigger on manual move/resize, so it could compete with the window manager while dragging.
4. XFWM had `tile_on_move=true`. That immediately tiles on edge contact instead of showing a Windows-style choice overlay.
5. The OS had no pointer-tracked Snap Assist overlay or release-to-apply zone handler.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Repair design

### Motion

- Window timings: see [ANIMATION-SYSTEM.md](ANIMATION-SYSTEM.md).
- Pointer-driven move and resize stay immediate; only maximise, restore and snap jumps are animated.
- Legacy Picom fading is disabled; per-trigger opacity curves own the animation. This avoids two clocks modifying the same window opacity.
- Start Menu/Control Center/Dock and preview overlays are excluded from Picom's generic animation rules so GTK's own transitions do not stack with a compositor animation.

The Dock publishes a two-cardinal `_MEOWOS_DOCK_TARGET` property on each running application window. The Meow OS Picom build reads and validates that property, exposes the target coordinates to its animation script context, and uses a bottom-centre fallback until a Dock target is available.

### Snap Assist

- `tile_on_move` is disabled. Existing XFWM border/window snapping stays enabled.
- Dragging a normal window to a screen edge starts a 16ms pointer poll only for the duration of the drag.
- A translucent, input-transparent preview highlights left/right halves, top maximize, and four quarter-screen corner zones.
- On pointer release, the selected target is applied by `wmctrl` from a background thread. Pointer motion and the GTK redraw loop never wait for a subprocess.
- The overlay uses the monitor work area, so existing top-bar and dock struts remain reserved.
- A new helper contains pure zone/geometry logic and is covered by deterministic odd-size and negative-origin tests.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Performance safeguards

- Nothing animates during manual drag or resize: the zoom animation fires only when a size jumps by 96 px or more (`picom-zoom-jump.patch`).
- Pointer polling exists only while a geometry change is observed with Button 1 held, and ends on release, window close, or missing pointer state.
- The overlay reuses one window and only resizes when the snap zone changes.
- Dock target properties are written only when an application's icon coordinate changes.
- `wmctrl` commands are run off the UI thread, with a two-second timeout and bounded command count.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Current limits

- This is an X11/XFWM4 implementation. Wayland compositors use different protocol APIs and need a separate native implementation.
- Picom v12.5 script animations provide smooth scale, translation, shadow and opacity. They do not deform the window into a curved mesh, so the minimize effect is a Dock-targeted zoom, not a pixel-identical macOS Genie warp.
- Live visual smoothness, high-DPI multi-monitor pointer coordinates, and GPU/CPU frame pacing still require an actual X11 session and hardware measurements. Static/unit tests do not prove those runtime results.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Validation

Run `bash tests/test-build.sh` on Linux. Relevant checks include:
- `python3 tests/test-snap-assist.py`
- `python3 tests/test-window-motion.py`
- shell syntax, XML/SVG parsing, installer dry-run and other existing test contracts.

A full ISO build, real login session, close/minimize/restore interaction and multi-monitor edge-drag are release acceptance tests.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
