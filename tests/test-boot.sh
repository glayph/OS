#!/usr/bin/env bash
# First boot of the installed disk at several RAM sizes. Usage: test-boot.sh [bios|uefi] [RAM_MB...]
# Run test-installer.sh first. Each run uses a fresh overlay.
set -uo pipefail
# shellcheck source=tests/qemu-common.sh
source "$(dirname "$0")/qemu-common.sh"
fw=${1:-bios}; shift || true
sizes=("${@:-}"); [[ -n ${sizes[0]} ]] || sizes=(512 768 1024 2048)
rc=0
for ram in "${sizes[@]}"; do
    rm -f "$VM/boot.qcow2"
    qemu-img create -q -f qcow2 -F qcow2 -b "$VM/installed-$fw.qcow2" "$VM/boot.qcow2" || exit 1
    qemu_base "$ram" "$fw"
    log=$VM/boot-$fw-$ram.log
    timeout 900 "${QEMU[@]}" -drive "file=$VM/boot.qcow2,if=virtio" >"$log" 2>&1
    if grep -q PROBE-END "$log" && ! grep -q MISSING "$log"; then echo "PASS boot+session $ram MB"; else echo "FAIL boot+session $ram MB (see $log)"; rc=1; fi
    sed -n '/PROBE-BEGIN/,/PROBE-END/p' "$log"
done
exit $rc
