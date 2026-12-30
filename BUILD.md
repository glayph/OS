<a id="top"></a>

<p align="center"><img src="docs/assets/build.svg" alt="Build" width="100%"/></p>

<p align="center"><a href="README.md"><b>🏠 Home</b></a> · <a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

# 🔨 Build

<p align="center"><img src="docs/assets/flow-build.svg" alt="Build pipeline" width="100%"/></p>

> [!IMPORTANT]
> Needs an x86_64 Arch Linux host or privileged `archlinux` container, about 10 GB free, internet.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🚀 Commands

```bash
sudo bash build/dependencies.sh
bash tests/test-build.sh                     # also resolves every package name
bash tests/test-disk-usage.sh --estimate     # installed-size estimate from the repos
sudo bash build/build.sh                     # or: sudo bash build/build.sh --slim
sudo bash tests/test-installer.sh out/*.iso bios 1024
sudo bash tests/test-boot.sh bios            # 512, 768, 1024, 2048 MB
sudo bash tests/test-installer.sh out/*.iso uefi 1024 && sudo bash tests/test-boot.sh uefi
```

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## ☁️ Building on GitHub Actions

No Arch machine: push this folder to GitHub. `.github/workflows/build.yml` runs the static checks, builds the Arch and Debian 13 x86_64 live ISOs, runs the window-drag benchmark, and boots each built image in QEMU while saving screenshots to `boot-shots` and `boot-shots-debian`. A release includes only images whose matching QEMU job succeeds, and verifies the accompanying SHA-256 checksum before publishing. QEMU smoke tests do not prove real-hardware compatibility.

The Arch build resolves current repository package versions, so builds are not bit-for-bit reproducible. To pin inputs, point `iso/` pacman.conf at an Arch Linux Archive date.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🩺 Common errors

"failed to mount" in a container means it is not privileged. A missing package name means Arch renamed or dropped it; fix the list in `installer/install-desktop.sh`.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
