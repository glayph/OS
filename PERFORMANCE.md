# Performance

- zram: zstd, size = min(RAM, 4 GB), swappiness 180, page-cluster 0. No disk swap.
- Enabled by the installer: NetworkManager (network), systemd-timesyncd (clock), fstrim.timer (SSD upkeep). Nothing shipped by Arch is disabled.
- Profiles: **eco** no compositor (auto below 900 MB); **balanced** reduced effects/blur (auto below 3 GB, in VMs, without a GPU render node, or with a software/unknown GL renderer); **smooth** picom with open/close animations and blur when a hardware renderer is available.

## Shell performance safeguards

- Window thumbnails are cached at 220×138 and bounded to 32 entries; snapshots are debounced after focus changes rather than captured continuously.
- Dock preview and Task View draw from cached window/workspace state. A hover or pointer redraw does not trigger full-window X11 capture.
- Dock animation targets are published over one persistent X11 connection, with updates limited to actual layout/placement changes.
- Task Manager process scans run off the GTK thread, cannot overlap, and refresh only while the Processes page is visible. Performance graphs are sampled only while their page is visible.
- Settings background commands use a four-worker pool; Dock Control Center probes use the shell's coalescing worker.
- Generic button surfaces avoid per-button multi-layer shadows/gradients. Shared card/panel depth remains available.

See [docs/PERFORMANCE-AUDIT.md](docs/PERFORMANCE-AUDIT.md) for the trigger-by-trigger findings, fixes, workload measurements, layout breakpoints, tests and runtime limitations.

## Preview measurement (not a benchmark of this OS)

Ubuntu 24.04, XFCE 4.18, Xvfb, software rendering, Thunar open: the XFCE processes summed to roughly 165 MB PSS (xfwm4 60, session 30, desktop 17, panel and plugins about 46). This excludes the X server, kernel, system services, nm-applet and PipeWire, so real Arch idle usage will be higher. Boot time, idle CPU and service counts are unmeasured.
