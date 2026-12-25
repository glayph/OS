#!/usr/bin/env bash
# Safe airootfs trimming script invoked during ISO build before mksquashfs.
# Preserves boot, kernel, initramfs, pacman DB, networking, and Meow OS assets.
set -euo pipefail

ROOTFS=${1:?usage: iso-trim.sh <airootfs-path>}
[[ -d $ROOTFS ]] || { echo "Missing airootfs dir: $ROOTFS" >&2; exit 1; }

# Clear package download caches and stale logs
rm -rf "$ROOTFS/var/cache/pacman/pkg/"* "$ROOTFS/var/log/"*.log "$ROOTFS/var/log/journal/"* "$ROOTFS/tmp/"* 2>/dev/null || true

# Remove static archives and headers unneeded on a live installer medium
find "$ROOTFS/usr/lib" -name '*.a' -delete 2>/dev/null || true
rm -rf "${ROOTFS:?}/usr/include" 2>/dev/null || true

# Remove docs/man/info that may bypass NoExtract
rm -rf "$ROOTFS/usr/share/man" "$ROOTFS/usr/share/doc" "$ROOTFS/usr/share/info" "$ROOTFS/usr/share/gtk-doc" 2>/dev/null || true

# Preserve only English locales + locale.alias
if [[ -d $ROOTFS/usr/share/locale ]]; then
    find "$ROOTFS/usr/share/locale" -mindepth 1 -maxdepth 1 \
        ! -name 'en*' ! -name 'locale.alias' -exec rm -rf {} + 2>/dev/null || true
fi
