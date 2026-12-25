<p align="center"><img src="desktop/icons/meowos-logo-animated.svg" alt="Meow OS Animated Logo" width="160"/></p>

# Meow OS

Arch Linux + XFCE with a small network installer, thin status bar, taskbar/dock, light and dark glass themes.

**Status: source complete, NOT yet built or booted.** See TEST-REPORT.md before using it on real hardware.

- Real Arch packages, pacman, systemd. No custom repository, no stripped libraries.
- Installer downloads the desktop, picks firmware for the detected hardware, supports BIOS and UEFI.
- Profiles: `meowos-profile eco|balanced|smooth|auto`
- Themes: `meowos-theme light|dark|auto|toggle`, `meowos-theme accent '#e0567a'`
- Targets: ISO < 500 MB, 512 MB RAM. Neither is verified yet.

Preview (XFCE configs loaded on Ubuntu 24.04, not the finished OS; the dock plugin is absent there):

## Screenshots

| | |
|---|---|
| ![Desktop](docs/screenshots/desktop.png) Desktop | ![Alt+Tab](docs/screenshots/alt-tab.png) Alt+Tab switcher |
| ![Control center](docs/screenshots/control-center.png) Control center and Settings | ![Dock preview](docs/screenshots/dock-preview.png) Minimized window preview |
| ![Files](docs/screenshots/files.png) Files | ![Task view](docs/screenshots/task-view.png) Super+Tab task view |

## ISO builds (GitHub Actions)

Every push to `main` builds two images and publishes them under **Releases**:

| Image | What it is |
|---|---|
| `meowos-arch-buildN-x86_64.iso` | Arch live desktop, same as the Ubuntu one (`build/arch/build-arch.sh`) |
| `meowos-ubuntu-buildN-amd64.iso` | Ubuntu 24.04 live desktop (`build/ubuntu/build-ubuntu.sh`) |

Ubuntu live login: user `meow`, password `root`.

The Ubuntu image adds LightDM (login screen). Both images ship Chromium as their only web browser; on Ubuntu it is the `.deb` from the `ppa:xtradeb/apps` archive (Ubuntu itself only offers a snap). It is live-only: the Arch installer does not work on it.
Neither image has been tested on real hardware.

## Desktop shell

- Floating dock that turns into a full-width bar when a window is maximized.
- Compact Start card; its search field unfolds inside the dock.
- One button on the top bar opens the control center; Customize holds appearance options.
- 12 wallpapers and 2 live wallpapers.
- Aurora Glass look: frosted surfaces (blur needs the `smooth` profile, picom 12), light by default, dark via `meowos-theme dark`.
- App defaults: Files hides its menubar, Terminal hides its menubar, Editor shows line numbers.
