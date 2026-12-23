#!/usr/bin/env bash
# Measure and inspect the newest ISO. Usage: build/verify.sh [file.iso]
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
iso=${1:-$(find "$ROOT/out" -name '*.iso' -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -n1 | cut -d' ' -f2-)}
[[ -f $iso ]] || { echo "No ISO found." >&2; exit 1; }
bytes=$(stat -c %s "$iso")
printf 'ISO: %s\nbytes: %s\nMB: %s\nMiB: %s\n' "$iso" "$bytes" "$((bytes / 1000000))" "$((bytes / 1048576))"
((bytes < 500000000)) && echo "size target (<500 MB): PASS" || echo "size target (<500 MB): MISS"
files=$(xorriso -indev "$iso" -find / 2>/dev/null)
rc=0
for f in vmlinuz-linux initramfs-linux.img airootfs.sfs syslinux.cfg grub.cfg BOOTx64.EFI; do
    if grep -qi -- "$f" <<<"$files"; then echo "present: $f"; else echo "MISSING: $f"; rc=1; fi
done
report=$(xorriso -indev "$iso" -report_el_torito plain 2>/dev/null)
for p in BIOS UEFI; do
    if grep -q "$p" <<<"$report"; then echo "boot entry: $p"; else echo "MISSING boot entry: $p"; rc=1; fi
done
sha256sum "$iso" >"$iso.sha256"
exit $rc
