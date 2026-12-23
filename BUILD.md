# Build

Needs an x86_64 Arch Linux host or privileged `archlinux` container, about 10 GB free, internet.

    sudo bash build/dependencies.sh
    bash tests/test-build.sh                     # also resolves every package name
    bash tests/test-disk-usage.sh --estimate     # installed-size estimate from the repos
    sudo bash build/build.sh                     # or: sudo bash build/build.sh --slim
    sudo bash tests/test-installer.sh out/*.iso bios 1024
    sudo bash tests/test-boot.sh bios            # 512, 768, 1024, 2048 MB
    sudo bash tests/test-installer.sh out/*.iso uefi 1024 && sudo bash tests/test-boot.sh uefi

No Arch machine: push this folder to a GitHub repository; `.github/workflows/build.yml` builds the ISO and runs the BIOS tests. The workflow has not been run yet.

Builds use whatever Arch ships that day, so they are repeatable but not bit-for-bit reproducible. To pin, point `iso/` pacman.conf at an Arch Linux Archive date.

Troubleshooting: "failed to mount" in a container means it is not privileged. A missing package name means Arch renamed or dropped it; fix the list in `installer/install-desktop.sh`.
