#!/usr/bin/env bash
# Build the installer ISO. Usage: build/build.sh [--slim|--minimal]
# --slim drops most Wi-Fi firmware (keeps Realtek/wired/VMs).
# --minimal drops all Wi-Fi firmware (wired networks and VMs only, smallest ISO).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
RELENG=${RELENG:-/usr/share/archiso/configs/releng}
WORK=${WORK:-$ROOT/work}
OUT=${OUT:-$ROOT/out}
mode=default
case ${1:-} in
    --slim) mode=slim ;;
    --minimal) mode=minimal ;;
    '') ;;
    *) echo "usage: build/build.sh [--slim|--minimal]" >&2; exit 2 ;;
esac
((EUID == 0)) || { echo "mkarchiso needs root." >&2; exit 1; }
command -v mkarchiso >/dev/null && [[ -d $RELENG ]] || { echo "Run build/dependencies.sh first." >&2; exit 1; }

P=$WORK/profile
rm -rf "$WORK"
mkdir -p "$P/airootfs/etc/systemd/system/multi-user.target.wants" "$P/syslinux" "$P/grub" "$OUT"
cp "$ROOT/iso/profile/profiledef.sh" "$P/"
cp "$ROOT/iso/profile/grub.cfg" "$P/grub/"
cp "$ROOT/iso/profile/syslinux.cfg" "$P/syslinux/"
cp "$ROOT/iso/packages.x86_64" "$P/"

if [[ $mode == slim ]]; then
    sed -i '/linux-firmware-\(intel\|atheros\|mediatek\|broadcom\)/d' "$P/packages.x86_64"
elif [[ $mode == minimal ]]; then
    sed -i '/^linux-firmware-/d' "$P/packages.x86_64"
fi

# Reuse upstream pacman.conf and inject NoExtract trimming for ISO squashfs savings
cp "$RELENG/pacman.conf" "$P/"
sed -i "/^\[options\]/r $ROOT/system/optimization/noextract.conf" "$P/pacman.conf"

E=$RELENG/airootfs/etc
# Older archiso ships a linux.preset; newer releases use mkinitcpio's default preset.
if [[ -f $E/mkinitcpio.d/linux.preset ]]; then
    install -Dm644 "$E/mkinitcpio.d/linux.preset" "$P/airootfs/etc/mkinitcpio.d/linux.preset"
fi
mkdir -p "$P/airootfs/etc/systemd/system"
for f in shadow passwd systemd/system/pacman-init.service 'systemd/system/etc-pacman.d-gnupg.mount'; do
    cp -a "$E/$f" "$P/airootfs/etc/$f"
done
sed -i '/^root:/s|:[^:]*$|:/usr/bin/bash|' "$P/airootfs/etc/passwd"
cp -a "$ROOT/iso/airootfs/." "$P/airootfs/"

W=$P/airootfs/etc/systemd/system/multi-user.target.wants
ln -sf ../pacman-init.service "$W/pacman-init.service"
ln -sf /usr/lib/systemd/system/NetworkManager.service "$W/NetworkManager.service"

B=$ROOT/desktop/boot
install -Dm644 -t "$P/airootfs/usr/share/plymouth/themes/glayphos" "$B/glayphos.plymouth" "$B/glayphos.script" "$B"/theme/*.png
install -Dm755 "$B/glayphos-bootlog" "$P/airootfs/usr/local/libexec/glayphos-bootlog"
install -Dm644 "$B/glayphos-bootlog.service" "$P/airootfs/etc/systemd/system/glayphos-bootlog.service"
mkdir -p "$P/airootfs/etc/plymouth" "$P/airootfs/etc/systemd/system/sysinit.target.wants"
printf '[Daemon]\nTheme=glayphos\nShowDelay=0\n' >"$P/airootfs/etc/plymouth/plymouthd.conf"
ln -sf ../glayphos-bootlog.service "$P/airootfs/etc/systemd/system/sysinit.target.wants/glayphos-bootlog.service"

S=$P/airootfs/usr/local/share/glayphos
mkdir -p "$S"
cp -a "$ROOT/installer" "$ROOT/desktop" "$ROOT/system" "$S/"

# Trim airootfs payload before final squashfs packing
chmod +x "$ROOT/system/optimization/iso-trim.sh"
"$ROOT/system/optimization/iso-trim.sh" "$P/airootfs"

mkarchiso -v -r -w "$WORK/iso-work" -o "$OUT" "$P"
"$ROOT/build/verify.sh"
