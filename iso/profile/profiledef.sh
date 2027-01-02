#!/usr/bin/env bash
# shellcheck disable=SC2034
iso_name="meowos"
iso_label="MEOWOS_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="Meow OS"
iso_application="Meow OS 2.0 network installer"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
buildmodes=('iso')
# uefi.grub keeps the kernel on ISO9660 only; uefi.systemd-boot would duplicate it in the ESP image.
bootmodes=('bios.syslinux' 'uefi.grub')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
# Balanced zstd compression (256K blocks) for faster SquashFS random reads with stripped unused NFS export tables and recovery metadata
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '12' '-b' '256K' '-no-exports' '-no-recovery')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/root"]="0:0:750"
  ["/usr/local/bin/meowos-install"]="0:0:755"
  ["/usr/local/libexec/meowos-bootlog"]="0:0:755"
  ["/usr/local/share/meowos/installer/install.sh"]="0:0:755"
  ["/usr/local/share/meowos/desktop/themes/meowos-theme"]="0:0:755"
  ["/usr/local/share/meowos/desktop/animations/meowos-profile"]="0:0:755"
  ["/usr/local/share/meowos/system/optimization/iso-trim.sh"]="0:0:755"
)
