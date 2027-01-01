<p align="center"><img src="docs/assets/hero.svg" alt="Meow OS" width="100%"/></p>
<p align="center"><img src="desktop/icons/meowos-logo-animated.svg" alt="Meow OS logo" width="130"/></p>

<p align="center"><a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

A light XFCE-based Linux desktop with its own shell: top bar, dock, Start menu, Settings and apps.
The desktop is built into two live images with an installer: Debian 13 and Arch. Chromium ships in it.

> [!WARNING]
> **Status:** not tested on real hardware. Treat every image as experimental.

<p align="center"><img src="docs/assets/tour.gif" alt="Desktop tour: Start menu, control centre, window animations, Alt+Tab, task view and snapping" width="800"/></p>

<details>
<summary><b>📸 All screenshots</b></summary>
<br/>

| | |
|---|---|
| ![Settings](docs/screenshots/settings-home.png) Settings |  |
| ![Desktop](docs/screenshots/desktop.png) Desktop | ![Alt+Tab](docs/screenshots/alt-tab.png) Alt+Tab |
| ![Control centre](docs/screenshots/control-center.png) Control centre | ![Dock preview](docs/screenshots/dock-preview.png) Window preview |
| | ![Task view](docs/screenshots/task-view.png) Task view |

</details>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## ✨ Features

- Floating dock that becomes a full bar when a window is maximised; compact Start menu with search and pinning.
- Top bar with quick settings and a Windows-style date flyout.
- Settings: opens on **Home**, with a profile sidebar, breadcrumbs, colour icons, desktop previews and wallpaper thumbnails.
- Window previews, Alt+Tab, Super+Tab task view, edge Snap Assist, Task Manager, Disk Manager.
- Profiles: `meowos-profile eco|balanced|smooth|auto`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🎨 Customisation

| Area | Options |
|---|---|
| Look | Light, dark or auto; preset or any accent; glass, neumorphic or retro surface; wallpapers, including live ones |
| Shape and size | Corners, panel opacity, interface scale, pointer size, window button side |
| Top bar | Height, clock position, date, seconds, 12/24 h, first day of week |
| Dock | Size, floating, left or centre |
| Control center | Edit: drag to reorder, resize between icon and wide, add or remove tiles, reset |
| Backup | Export, import, reset |

Settings live in `~/.config/meowos` and are validated by `desktop/lib/meowos_prefs.py`; changes apply live.
Terminal equivalents: `meowos-theme light|dark|auto|toggle`, `meowos-theme accent '#e0567a'`,
`meowos-theme style glass|neu|retro`, `meowos-theme tune scale 100|110|125`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 📸 Meow Capture

Screenshots and screen recording, like the Windows Snipping Tool. Open **Meow Capture** from Start, or use the keys.

| Keys | Action |
|---|---|
| `Print` or `Super+Shift+S` | Pick a region, window, full screen or freeform shape |
| `Alt+Print` | Pick a window |
| `Super+Print` | Save the full screen at once |
| `Super+Shift+R` | Start a region recording, or stop it |

- Delay of 3, 5 or 10 seconds; pen, highlighter, box, arrow, crop and undo.
- Screenshots go to `Pictures/Screenshots` and the clipboard; recordings (MP4) to `Videos/Recordings`.
- System sound and microphone are optional. They have not been tested on real hardware.

## 🖼️ Wallpapers

<p align="center"><img src="docs/assets/wallpapers.gif" alt="Choosing a still wallpaper, then two live wallpapers, then turning live wallpaper off" width="720"/><br/><sub>Recorded in a virtual display with software rendering; not a measure of speed on real hardware.</sub></p>

Open **Wallpapers**, or Settings > Personalization. The tick marks the one in use.

- **Add file…** copies a picture (SVG, PNG, JPEG, WebP) or video (MP4, WebM, MKV, MOV, GIF) into
  `~/.local/share/meowos/wallpapers`. The trash button removes files you added; shipped ones stay.
- Live wallpapers need `mpv` and play on every monitor, one player each. A monitor's video pauses under a
  maximised or fullscreen window, and all pause in the `eco` profile.
- Terminal: `meowos-wallpaper set FILE`, `meowos-wallpaper live FILE`, `meowos-wallpaper stop`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 📥 Installing apps

Double-click an app file to install it: `.deb`, `.rpm`, `.pkg.tar.zst`, AppImage, tar archives, Flatpak, Snap (Debian only), `.run` or `.jar`. Packages made for another distribution are unpacked into the home folder and may not start. AppImages let you pick the folder and a
desktop shortcut; packages go to system folders. From a terminal:
`meowos-installer --install FILE [--to FOLDER] [--desktop]`. Remove apps in Settings > Apps.

Not done yet: desktop icons, sound themes, a different still wallpaper per monitor, shortcut editor. The login screen does not
show the account photo or display name.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🔨 Build

<img src="docs/assets/flow-build.svg" alt="Build pipeline" width="100%"/>

Every push to `main` runs `.github/workflows/build.yml`. It publishes only ISO images whose matching QEMU boot job passes, after verifying each `.sha256` checksum. QEMU smoke tests do not guarantee real-hardware compatibility.

The file manager is [rustyfiles](https://github.com/gelenmedya/rustyfiles) (its Linux build is beta). The arm64 image is paused.

ISOs are named `meow-OS-<base>-<x86_64|arm64>-<version>+<date>.iso`; the version comes from `VERSION`.
- Live login: user `meow`, password `root`.

Debian image (x86_64, or arm64 for UEFI machines), on Debian 13 as root:

    sudo build/debian/build-debian.sh /path/to/empty/workdir

Arch image, on Arch or in a privileged `archlinux` container with about 10 GB free:

    sudo bash build/dependencies.sh
    sudo bash build/build.sh            # add --slim for a smaller image
    sudo bash tests/test-installer.sh out/*.iso bios 1024
    sudo bash tests/test-boot.sh bios   # repeat both with: uefi

Checks without building: `bash tests/test-build.sh`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 💿 Install

<img src="docs/assets/flow-install.svg" alt="Install steps" width="100%"/>

1. Verify: `sha256sum -c meowos-*.iso.sha256`
2. ⚠️ Write to USB (**erases the stick**): `sudo dd if=meowos.iso of=/dev/sdX bs=4M status=progress oflag=sync`
3. Boot with Secure Boot disabled. BIOS and UEFI are configured.
4. Release image: use the **Install** shortcut.
5. Image from `build/build.sh`: connect with `nmtui`, preview with `meowos-install --dry-run`, then run `meowos-install`.
   It **erases the whole disk** after you type `ERASE /dev/...`; there is no dual boot.

The Arch installer needs internet and at least 3 GiB of disk (8 GiB recommended; below 16 GiB it uses btrfs).

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🏗️ Architecture

| Part | Location |
|---|---|
| Dock, top bar, Start menu, control centre | `desktop/shell/meowos-dock` |
| Window previews, switcher, task view | `desktop/shell/meowos_windows.py` |
| Settings | `desktop/shell/meowos-settings` |
| Apps | `desktop/apps/` |
| Shared libraries | `desktop/lib/` |
| Theme generator and colour tokens | `desktop/themes/` (`design-system.json` owns the palette) |
| Compositor and motion | `desktop/animations/` |
| Login screen | `desktop/greeter/` |
| Image builds | `build/`, `iso/`, `installer/` |

The release image uses `build/common/desktop.sh`, LightDM and Calamares; the text installer
uses a tty login and `startx`, GPT, systemd-boot on UEFI and GRUB on BIOS.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## ⚡ Design and performance

- Inter font, 4 px spacing scale, shared light/dark palette with WCAG contrast tests.
- Motion: macOS-style windows (240 ms open, 180 ms close, 360 ms minimise toward the dock icon); nothing animates while dragging. See [docs/ANIMATION-SYSTEM.md](docs/ANIMATION-SYSTEM.md).
- zram (zstd) instead of disk swap. `eco` runs without a compositor; `balanced` drops blur.
- Thumbnail cache capped at 32; slow commands run off the UI thread.
- X11 only. GTK/XFWM cannot restyle apps that draw their own title bars.

Targets of an ISO under 500 MB and use on 512 MB of RAM are not verified, and the Arch installed size is
likely above 1 GB.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🩺 Hardware and troubleshooting

x86_64 only. Firmware is picked for Intel, AMD, NVIDIA (open driver), Realtek, Atheros, MediaTek and Broadcom.
Not handled: Secure Boot, dual boot (Arch installer), 32-bit UEFI, fingerprint readers.

| Problem (Arch) | Try |
|---|---|
| Install failed | Read `/var/log/meowos-install.log`, fix, run again |
| No network | `nmtui`, `ip a`, `dmesg \| grep -i firmware` |
| Keyring errors | Check `timedatectl`, then `pacman -Sy archlinux-keyring` |
| Black screen | `~/.local/share/xorg/Xorg.0.log`, `meowos-profile eco` |
| Slow effects | `meowos-profile balanced` or `eco` |
| Device not detected | `sudo pacman -S linux-firmware` |
