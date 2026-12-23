#!/usr/bin/env bash
# Unattended end-to-end install into a VM disk. Usage: test-installer.sh ISO [bios|uefi] [RAM_MB]
set -euo pipefail
# shellcheck source=tests/qemu-common.sh
source "$(dirname "$0")/qemu-common.sh"
iso=${1:?ISO path} fw=${2:-bios} ram=${3:-1024}
disk=$VM/installed-$fw.qcow2 log=$VM/install-$fw-$ram.log
rm -f "$disk" "$VM/vars.fd"
qemu-img create -q -f qcow2 "$disk" 8G
label=$(blkid -s LABEL -o value "$iso")
xorriso -osirrox on -indev "$iso" \
    -extract /arch/boot/x86_64/vmlinuz-linux "$VM/vmlinuz" \
    -extract /arch/boot/x86_64/initramfs-linux.img "$VM/initramfs" >/dev/null 2>&1
qemu_base "$ram" "$fw"
timeout 3600 "${QEMU[@]}" -drive "file=$disk,if=virtio" -cdrom "$iso" -kernel "$VM/vmlinuz" -initrd "$VM/initramfs" \
    -append "archisobasedir=arch archisolabel=$label copytoram=n console=ttyS0 customos.auto=/dev/vda" | tee "$log"
grep -q 'done. Remove the USB drive' "$log" && echo "PASS install ($fw, $ram MB)" || { echo "FAIL install ($fw, $ram MB)"; exit 1; }
