<a id="top"></a>

<p align="center"><img src="docs/assets/troubleshooting.svg" alt="Troubleshooting" width="100%"/></p>

<p align="center"><a href="README.md"><b>🏠 Home</b></a> · <a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

# 🩺 Troubleshooting

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🔍 Problems and fixes

| Problem | What to do |
|---|---|
| **Install failed** | Read `/var/log/meowos-install.log`, fix the cause, run again (the disk is re-formatted). |
| **No network in installer** | `nmtui`, `ip a`, `dmesg \| grep -i firmware`. With a `--slim` ISO, use a cable. |
| **Keyring errors** | Check the clock (`timedatectl`), then `pacman -Sy archlinux-keyring`. |
| **Black screen or XFCE exits** | `~/.local/share/xorg/Xorg.0.log`. Try `meowos-profile eco` from a second console (needs DISPLAY=:0). |
| **Slow or glitchy effects** | `meowos-profile balanced` or `eco`. |
| **Dock empty** | Right-click the bottom panel, check that Docklike Taskbar is loaded, pin apps from their menu. |
| **Restore man pages** | Remove the `NoExtract` lines in `/etc/pacman.conf`, then `sudo pacman -S $(pacman -Qnq)`. |

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
