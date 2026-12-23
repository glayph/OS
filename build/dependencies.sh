#!/usr/bin/env bash
# Install build and test tools on an Arch Linux host.
set -euo pipefail
[[ -e /etc/arch-release ]] || { echo "An Arch Linux host (or privileged Arch container) is required." >&2; exit 1; }
((EUID == 0)) || { echo "Run as root." >&2; exit 1; }
pacman -Syu --needed --noconfirm archiso grub mtools libisoburn pacman-contrib shellcheck libxml2 python qemu-base edk2-ovmf
