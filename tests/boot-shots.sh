#!/usr/bin/env bash
# Boot an ISO in QEMU and save pictures of the screen. Usage: tests/boot-shots.sh <iso> <dir>
set -euo pipefail
iso=$1 out=$2
mkdir -p "$out"
qemu-system-x86_64 -enable-kvm -cpu host -m 4096 -smp 2 -cdrom "$iso" -boot d -vga std -display none \
    -monitor unix:/tmp/qmon,server,nowait -serial "file:$out/serial.log" &
vm=$!
elapsed=0
for at in 2 4 6 8 10 12 14 16 18 22 35 60 100 150; do
    sleep $((at - elapsed)); elapsed=$at
    echo "screendump /tmp/shot.ppm" | socat - unix-connect:/tmp/qmon >/dev/null
    sleep 1; elapsed=$((elapsed + 1))
    convert /tmp/shot.ppm "$out/t$(printf %03d "$at").png"
done
# Log in to the live session and keep pictures of the desktop appearing.
for key in r o o t ret; do echo "sendkey $key" | socat - unix-connect:/tmp/qmon >/dev/null; sleep 0.2; done
elapsed=0
for at in 3 6 10 20 45; do
    sleep $((at - elapsed)); elapsed=$at
    echo "screendump /tmp/shot.ppm" | socat - unix-connect:/tmp/qmon >/dev/null
    sleep 1; elapsed=$((elapsed + 1))
    convert /tmp/shot.ppm "$out/desktop$(printf %03d "$at").png"
done
kill "$vm"
