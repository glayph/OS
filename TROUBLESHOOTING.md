# Troubleshooting

- Install failed: read `/var/log/customos-install.log`, fix the cause, run again (the disk is re-formatted).
- No network in installer: `nmtui`, `ip a`, `dmesg | grep -i firmware`. With a `--slim` ISO, use a cable.
- Keyring errors: check the clock (`timedatectl`), then `pacman -Sy archlinux-keyring`.
- Black screen or XFCE exits: `~/.local/share/xorg/Xorg.0.log`. Try `customos-profile eco` from a second console (needs DISPLAY=:0).
- Slow or glitchy effects: `customos-profile balanced` or `eco`.
- Dock empty: right-click the bottom panel, check that Docklike Taskbar is loaded, pin apps from their menu.
- Restore man pages: remove the `NoExtract` lines in `/etc/pacman.conf`, then `sudo pacman -S $(pacman -Qnq)`.
