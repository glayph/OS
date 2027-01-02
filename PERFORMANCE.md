<a id="top"></a>

<p align="center"><img src="docs/assets/performance.svg" alt="Performance" width="100%"/></p>

<p align="center"><a href="README.md"><b>🏠 Home</b></a> · <a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

# ⚡ Performance

## 📸 Task Manager

<table>
<tr>
<td width="50%" align="center"><img src="docs/screenshots/task-manager.png" alt="Processes in the live session"/><br/><sub>Processes in the live session</sub></td>
<td width="50%" align="center"><img src="docs/screenshots/dock-preview.png" alt="Dock window preview"/><br/><sub>Dock window preview</sub></td>
</tr>
</table>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🧠 Memory and profiles

- zram: zstd, size = min(RAM, 4 GB), swappiness 180, page-cluster 0. No disk swap.
- Enabled by the installer: NetworkManager (network), systemd-timesyncd (clock), fstrim.timer (SSD upkeep). Nothing shipped by Arch is disabled.
- Profiles: `auto` selects **eco** below 900 MB RAM or with software/VM renderers, and **balanced** on real GPUs (`desktop/animations/meowos-profile`); **smooth** raises power/background priority when selected manually. Picom runs on GPU machines with at least 900 MB RAM; software renderers and `< 900 MB` systems fall back to `xfwm4` with shadows disabled.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🛡️ Shell performance safeguards

- Window thumbnails are cached at 220×138 and bounded to 32 entries; snapshots are debounced after focus changes rather than captured continuously.
- Dock preview and Task View draw from cached window/workspace state. A hover or pointer redraw does not trigger full-window X11 capture.
- Dock animation targets are published over one persistent X11 connection, with updates limited to actual layout/placement changes.
- Task Manager process scans run off the GTK thread, cannot overlap, and refresh only while the Processes page is visible. Performance graphs are sampled only while their page is visible.
- Settings background commands use a four-worker pool; Dock Control Center probes use the shell's coalescing worker.
- Generic button surfaces avoid per-button multi-layer shadows/gradients. Shared card/panel depth remains available.

See [docs/PERFORMANCE-AUDIT.md](docs/PERFORMANCE-AUDIT.md) for the trigger-by-trigger findings, fixes, workload measurements, layout breakpoints, tests and runtime limitations.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🎬 Live wallpaper cost

Each monitor runs its own video player, so two monitors cost about twice as much as one. The video pauses
under a maximised or fullscreen window and in `eco`. On a slow machine use a still wallpaper.

To measure animation smoothness on your machine, run `meowos-perf`; see
[docs/ANIMATION-SYSTEM.md](docs/ANIMATION-SYSTEM.md).

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 📏 Preview measurement (not a benchmark of this OS)

Ubuntu 24.04, XFCE 4.18, Xvfb, software rendering, Thunar open: the XFCE processes summed to roughly 165 MB PSS (xfwm4 60, session 30, desktop 17, panel and plugins about 46). This excludes the X server, kernel, system services, nm-applet and PipeWire, so real Arch idle usage will be higher. Boot time, idle CPU and service counts are unmeasured.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
