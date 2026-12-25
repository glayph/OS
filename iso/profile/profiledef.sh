#!/usr/bin/env bash
# shellcheck disable=SC2034
iso_name="glayphos"
iso_label="GLAYPHOS_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="GlayphOS"
iso_application="GlayphOS 2.0 network installer"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
buildmodes=('iso')
# uefi.grub keeps the kernel on ISO9660 only; uefi.systemd-boot would duplicate it in the ESP image.
bootmodes=('bios.syslinux' 'uefi.grub')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
# Maximized XZ BCJ compression with stripped unused NFS export tables and recovery metadata
airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86' '-b' '1M' '-Xdict-size' '1M' '-no-exports' '-no-recovery')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/root"]="0:0:750"
  ["/usr/local/bin/glayphos-install"]="0:0:755"
  ["/usr/local/libexec/glayphos-bootlog"]="0:0:755"
  ["/usr/local/share/glayphos/installer/install.sh"]="0:0:755"
  ["/usr/local/share/glayphos/desktop/themes/glayphos-theme"]="0:0:755"
  ["/usr/local/share/glayphos/desktop/animations/glayphos-profile"]="0:0:755"
  ["/usr/local/share/glayphos/system/optimization/iso-trim.sh"]="0:0:755"
)
