# Performance

- zram: zstd, size = min(RAM, 4 GB), swappiness 180, page-cluster 0. No disk swap.
- Enabled by the installer: NetworkManager (network), systemd-timesyncd (clock), fstrim.timer (SSD upkeep). Nothing shipped by Arch is disabled.
- Profiles: **eco** no compositor (auto below 900 MB); **balanced** xfwm4 shadows/transparency (auto below 3 GB, in VMs, or without a GPU render node); **smooth** picom with open/close animations with blur (picom 12; the Ubuntu image builds it from source; not yet tested on a real GPU).

## Preview measurement (not a benchmark of this OS)
Ubuntu 24.04, XFCE 4.18, Xvfb, software rendering, Thunar open: the XFCE processes summed to roughly 165 MB PSS (xfwm4 60, session 30, desktop 17, panel and plugins about 46). This excludes the X server, kernel, system services, nm-applet and PipeWire, so real Arch idle usage will be higher. Boot time, idle CPU and service counts are unmeasured.
