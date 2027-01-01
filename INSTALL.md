<a id="top"></a>

<p align="center"><img src="docs/assets/install.svg" alt="Install" width="100%"/></p>

<p align="center"><a href="README.md"><b>🏠 Home</b></a> · <a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

# 💿 Install

<p align="center"><img src="docs/assets/flow-install.svg" alt="Install steps" width="100%"/></p>

> [!CAUTION]
> Installing **erases the whole disk**. Back up your data first.

## 📸 Graphical installer in the live session

<table>
<tr>
<td width="50%" align="center"><img src="docs/screenshots/desktop.png" alt="Live desktop"/><br/><sub>Live desktop</sub></td>
<td width="50%" align="center"><img src="docs/screenshots/installer.png" alt="Welcome page (test VM had no disk, hence the warnings)"/><br/><sub>Welcome page (test VM had no disk, hence the warnings)</sub></td>
</tr>
</table>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 📋 Steps

1. Verify: `sha256sum -c meowos-*.iso.sha256`
2. Write to USB (erases the stick): `sudo dd if=meowos.iso of=/dev/sdX bs=4M status=progress oflag=sync`
3. Boot it with Secure Boot disabled. BIOS and UEFI are both configured.
4. Wi-Fi: run `nmtui`. Wired networks connect automatically.
5. Preview with `meowos-install --dry-run`, then run `meowos-install`.
6. Pick the disk and type `ERASE /dev/...` exactly. The whole disk is erased; there is no dual boot.
7. Reboot, log in on the text prompt; XFCE starts.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 💽 Disk

The installer refuses under 3 GiB; 8 GiB or more is recommended. Below 16 GiB it uses btrfs with zstd compression.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 📦 Extra software

Install with `sudo pacman -S firefox` (or any package). Update with `sudo pacman -Syu`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
