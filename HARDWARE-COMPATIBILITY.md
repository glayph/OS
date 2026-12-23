# Hardware compatibility

No hardware or VM has been tested yet.

- Required: x86_64 CPU (no 32-bit), 3 GiB disk minimum, internet during installation.
- Firmware chosen by vendor ID: Intel, AMD, NVIDIA (open driver), Realtek, Atheros, MediaTek, Broadcom. If a device is missed: `sudo pacman -S linux-firmware`.
- Not handled: Secure Boot, dual boot, 32-bit UEFI on installed systems, Broadcom chips needing `broadcom-wl`, fingerprint readers, printing, Bluetooth management UI.
