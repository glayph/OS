<a id="top"></a>

<p align="center"><img src="assets/animation.svg" alt="Animation system" width="100%"/></p>

<p align="center"><a href="../README.md"><b>🏠 Home</b></a> · <a href="ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="redesign/create-big-plan.md"><b>✨ Redesign</b></a></p>

# 🎞️ Animation system

Stack: X11, XFCE (xfwm4), picom 12.5 with Meow OS patches, and a Python / GTK 3 shell.
Two renderers, one source of values:

- **picom** draws application windows, menus and notifications.
- **the shell** draws its own surfaces through `meowos_motion`.

## 📸 Surfaces

<table>
<tr>
<td width="50%" align="center"><img src="screenshots/task-view.png" alt="Task view"/><br/><sub>Task view</sub></td>
<td width="50%" align="center"><img src="screenshots/dock-preview.png" alt="Dock preview"/><br/><sub>Dock preview</sub></td>
</tr>
</table>

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><img src="assets/windows.gif" alt="A Settings window opening, maximising, restoring, minimising to the dock and closing" width="720"/><br/><sub>Recorded in a virtual display with software rendering; not a measure of speed on real hardware.</sub></p>

## Layout

```
desktop/lib/meowos_curves.py          cubic-bezier, steps, analytic spring, velocity-keeping handoff
desktop/lib/meowos_tokens.py          role -> duration, curve or spring, reduced-motion fallback, lane
desktop/lib/meowos_motion.py          FrameClock, Scheduler, Governor, Inspector, VelocityTracker (no GTK)
desktop/lib/meowos_motion_gtk.py      frame source, teardown, settings policy
desktop/animations/generate_motion.py tokens -> animation blocks in picom.conf
desktop/animations/meowos-profile     picom variants: animations off, reduce motion, no glass
tests/test-motion-core.py             engine tests (no display)
tests/test-motion-gtk.py              driver tests (Xvfb)
```

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Data flow

```
                        meowos_tokens.py
                    (only place with timings)
                  /                           \
     generate_motion.py                  meowos_motion.Scheduler <--- Governor
              |                            ^   ^        |              ^
         picom.conf                        |   |        | update(value)| frame interval
              |                            |   |        v              |
  meowos-profile <--- settings.json ---> Policy |   shell surfaces      |
              |       software-render           |        |             |
              v                                 |        v             |
            picom                     meowos_motion_gtk.Driver --------+
        (windows, menus,               GdkFrameClock (vsync) of a mapped owner,
         notifications)                16 ms timer if nothing is drawing; none when idle
```

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Interfaces

```python
scheduler.animate(owner, prop, target, role, update,
                  start=None, velocity=None, done=None, lane=None,
                  layout=False, shader=False, paint=False)
scheduler.retarget(owner, prop, target)      # keeps position and speed
scheduler.cancel(owner, prop)                # no callbacks
scheduler.cancel_owner(owner)                # teardown
scheduler.set_mode(FULL | REDUCED | OFF, low_power=None)
scheduler.tick(now, cadence=0.0)             # seconds; True while work remains
scheduler.snapshot()                         # counters for debugging

motion.animate(...), motion.fade(window, target, role)    # GTK; widgets are torn down on destroy
```

`opacity`, `x`, `y` and `scale` need no flag. Anything else must say `layout=True`, `shader=True`
or `paint=True`, so its cost is visible at the call site.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Tokens

| Role | ms | Curve or spring | Reduced motion |
|---|---|---|---|
| `window.open` | 240 | cubic-bezier(0.16, 1, 0.3, 1) | fade |
| `window.close` | 180 | cubic-bezier(0.4, 0, 1, 1) | fade |
| `window.minimize` | 360 | cubic-bezier(0.55, 0, 0.3, 1) | none |
| `window.restore` | 320 | cubic-bezier(0.16, 1, 0.3, 1) | none |
| `window.zoom` | 260 | cubic-bezier(0.16, 1, 0.3, 1) | none |
| `menu.open` | 100 | cubic-bezier(0.18, 0.72, 0.24, 1) | fade |
| `menu.close` | 80 | cubic-bezier(0.4, 0, 1, 1) | fade |
| `toast.enter` | 160 | cubic-bezier(0.18, 0.72, 0.24, 1) | fade |
| `toast.exit` | 120 | cubic-bezier(0.4, 0, 1, 1) | fade |
| `popup.open` | 160 | cubic-bezier(0.18, 0.72, 0.24, 1) | fade |
| `popup.close` | 100 | cubic-bezier(0.4, 0, 1, 1) | fade |
| `panel.open` | 100 | cubic-bezier(0.18, 0.72, 0.24, 1) | fade |
| `panel.close` | 80 | cubic-bezier(0.4, 0, 1, 1) | fade |
| `switcher.reveal` | 90 | linear | fade |
| `focus.shift` | 120 | spring snap | none |
| `control.follow` | 140 | spring snap | none |
| `workspace.switch` | 180 | spring glide | none |
| `gesture.settle` | 180 | spring glide | none |
| `wallpaper.fade` | 300 | cubic-bezier(0.4, 0, 0.6, 1) | fade |
| `splash.fade` | 160 | cubic-bezier(0.4, 0, 0.6, 1) | fade |
| `greeter.enter` | 160 | cubic-bezier(0.18, 0.72, 0.24, 1) | fade |
| `greeter.error` | 300 | linear | none |
| `page.switch` | 160 | cubic-bezier(0.18, 0.72, 0.24, 1) | fade |
| `reveal` | 140 | cubic-bezier(0.18, 0.72, 0.24, 1) | none |
| `control.press` | 60 | cubic-bezier(0.18, 0.72, 0.24, 1) | none |
| `control.release` | 180 | cubic-bezier(0.18, 0.72, 0.24, 1) | none |

`none` means jump to the end. For spring tokens the duration is nominal; the spring decides.
After changing window, menu or toast tokens run `python3 desktop/animations/generate_motion.py`
and update `design-system.json`; `test-window-motion.py` fails otherwise.

No curve or spring overshoots. A launching dock icon bounces until its window appears, as in macOS. Icons play a short one-shot animation on hover, check and arrival (CSS keyframes, GTK3 only); nothing animates while idle.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Behaviour

- **Delta time:** `dt` is clamped to 33 ms, so a hitch never skips motion past its path.
- **Interruption:** springs keep position and velocity; timed curves continue on a Hermite segment.
- **Priority:** chrome is updated before app surfaces; app drawing waits a frame when half the
  budget is spent.
- **Governor:** after 8 late frames in a row, decorative motion is skipped; after 8 more, app-surface
  motion jumps and chrome runs twice as fast. 60 good frames restore one level.
- **Settings:** Animations off or software rendering: no motion. Reduce motion: short fades only.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Debugging

Start a shell process with `MEOWOS_MOTION_DEBUG=1`, then `kill -USR2 <pid>` to print active
animations by role and lane, frames, dropped, deferred, errors and spring settle times. With it on,
`motion.driver().scheduler.inspector.at(t)` returns the recorded values at time `t`.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Removal of the old system

| Old | Now | State |
|---|---|---|
| `animate_window`, popup safety timeouts (dock) | `popup.open` / `popup.close` | removed |
| `fade()` 16 ms timer (switcher, task view) | `panel.*`, `switcher.reveal` | removed |
| exponential glide (Alt+Tab, sliders) | `focus.shift`, `control.follow` springs | removed |
| wallpaper `fade_step` | `wallpaper.fade` | removed |
| splash, power screen, greeter loops | `splash.fade`, `popup.open`, `greeter.*` | removed |
| hand-written durations in picom.conf | generated blocks | removed |
| CSS and `Gtk.Stack` durations | read from tokens (GTK still runs them) | re-pointed |

Polling timers that do not animate (snap-assist pointer poll, debounces) stay as they were.
The animated icon frame sequences in Settings run their own 16 ms timer, outside the scheduler.

Rollback: the work is in the commits titled `Motion ...`; `git revert` them newest first.
Before release: build both ISOs, then on real hardware check open, close, minimise, Alt+Tab,
popups, login, Reduce motion and Animations off, at 60 Hz and a higher refresh rate.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Tests

| Case | Where |
|---|---|
| Same result at 40 to 240 fps | core |
| Interrupt mid-flight, fling release | core |
| Retarget and resize during motion | core, gtk |
| 2 s hitch, sustained low fps, 30 Hz and 144 Hz screens | core |
| Destroy mid-animation: no callbacks, sources or references | core, gtk |
| Reduce motion, off, software rendering | core, gtk, test-power |

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Limits

- Window animations belong to picom: an interrupted one keeps its position (shared variables), but
  not its speed, and picom has curves only, no springs.
- `workspace.switch` slides a picture of the old desktop (Ctrl+Super+Left/Right). Desktop changes made
  any other way are instant.
- No shell gesture uses `gesture.settle` yet; the velocity handoff is tested only in the engine.
- At governor level 2 the Dock flags windows `_MEOWOS_LOWFX`: picom drops their blur and shadow until
  frames recover or 30 s pass. It only measures while the shell animates.
- `low_power` exists in the scheduler but Battery Saver does not set it, for the same reason.
- The inspector has no on-screen view.
- Not measured on real hardware.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Window zoom (maximise, restore down, snap)

Uses picom's `geometry` trigger. `build/common/picom-zoom-jump.patch` fires it only when width or height jumps by 96px or more, so dragging and interactive resizing are never animated. Minimise narrows ahead of its height for a genie-like shape.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Frame cost while animating

`build/common/picom-motion-blur.patch` turns background blur off under a normal or dialog window while it is animating; it returns when the window settles. A translucent window would otherwise have its whole area blurred again on every frame. Measured on a software GL renderer (2 cores, 1920x1080): with "All apps" glass, maximise/restore went from 56-61 to 79-80 frames in the same run; with the default glass coverage the difference was within noise. Not yet measured on a real GPU.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Measuring on a real machine (`meowos-perf`)

Run `meowos-perf` in the desktop and leave the mouse alone for about three minutes. It drags, maximises and minimises its own window under the settings in use and under trial settings (frame pacing, vsync, egl, xrender, no blur), then writes `~/meowos-perf-report.txt` and puts the compositor back. `--quick` measures only the settings in use. Frame times come from `build/common/picom-framelog.patch`, which writes nothing unless `MEOWOS_FRAMELOG` is set; on an image built before that patch the report says "no frame data".

Performance work is decided from these reports: a change stays only if it improves them on real hardware by more than the difference between the two "settings in use" runs.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
