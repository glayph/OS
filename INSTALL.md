# Install

1. Verify: `sha256sum -c glayphos-*.iso.sha256`
2. Write to USB (erases the stick): `sudo dd if=glayphos.iso of=/dev/sdX bs=4M status=progress oflag=sync`
3. Boot it with Secure Boot disabled. BIOS and UEFI are both configured.
4. Wi-Fi: run `nmtui`. Wired networks connect automatically.
5. Preview with `glayphos-install --dry-run`, then run `glayphos-install`.
6. Pick the disk and type `ERASE /dev/...` exactly. The whole disk is erased; there is no dual boot.
7. Reboot, log in on the text prompt; XFCE starts.

Disk: the installer refuses under 3 GiB; 8 GiB or more is recommended. Below 16 GiB it uses btrfs with zstd compression.
Extra software: `sudo pacman -S firefox` (or any package). Update with `sudo pacman -Syu`.
