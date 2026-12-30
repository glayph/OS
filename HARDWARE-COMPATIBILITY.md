<a id="top"></a>

<p align="center"><img src="docs/assets/hardware.svg" alt="Hardware compatibility" width="100%"/></p>

<p align="center"><a href="README.md"><b>🏠 Home</b></a> · <a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

# 🖥️ Hardware compatibility

> [!WARNING]
> No hardware or VM has been tested yet.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## ✅ Support

- Required: x86_64 CPU (no 32-bit), 3 GiB disk minimum, internet during installation.
- Firmware chosen by vendor ID: Intel, AMD, NVIDIA (open driver), Realtek, Atheros, MediaTek, Broadcom. If a device is missed: `sudo pacman -S linux-firmware`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## ❌ Not handled

- Secure Boot, dual boot, 32-bit UEFI on installed systems, Broadcom chips needing `broadcom-wl`, fingerprint readers, printing, Bluetooth management UI.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
