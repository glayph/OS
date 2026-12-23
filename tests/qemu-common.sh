# Shared QEMU settings. Sourced by the VM tests.
# shellcheck shell=bash
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
VM=$ROOT/out/vm
mkdir -p "$VM"
OVMF=${OVMF:-/usr/share/edk2/x64/OVMF_CODE.4m.fd}
OVMF_VARS=${OVMF_VARS:-/usr/share/edk2/x64/OVMF_VARS.4m.fd}
# qemu_base RAM_MB FIRMWARE: fills the QEMU array
qemu_base() {
    QEMU=(qemu-system-x86_64 -m "$1" -smp 2 -display none -serial mon:stdio -no-reboot
          -nic 'user,model=virtio-net-pci')
    [[ -w /dev/kvm ]] && QEMU+=(-enable-kvm -cpu host)
    if [[ $2 == uefi ]]; then
        [[ -f $VM/vars.fd ]] || cp "$OVMF_VARS" "$VM/vars.fd"
        QEMU+=(-drive "if=pflash,format=raw,readonly=on,file=$OVMF" -drive "if=pflash,format=raw,file=$VM/vars.fd")
    fi
}
