#!/usr/bin/env bash
# Build the Meow OS live ISO on a Debian 13 (trixie) base. Run as root on Debian 13 (CI uses a privileged
# debian:trixie container). Native builds only: x86_64 on x86_64, arm64 on arm64.
#   sudo build/debian/build-debian.sh [workdir]
# Host packages: see the "debian" job in .github/workflows/build.yml.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
WORK=$(realpath -m "${1:-$SRC/work-debian}")
# Native builds only: run on an x86_64 host for the PC image, on an arm64 host for the Arm one.
ARCH=$(dpkg --print-architecture)
case $ARCH in
    amd64) NAME_ARCH=x86_64 ;;
    arm64) NAME_ARCH=arm64 ;;
    *) echo "Unsupported architecture: $ARCH" >&2; exit 1 ;;
esac
SUITE=trixie
MIRROR=${MIRROR:-http://deb.debian.org/debian}
SECURITY=${SECURITY:-http://deb.debian.org/debian-security}
VERSION=$(<"$SRC/VERSION")
CA_BUNDLE=${CA_BUNDLE:-}   # only needed behind a TLS-intercepting proxy; never shipped
R=$WORK/root
D=$SRC/desktop
ADW_VER=v5.10
ADW_SHA=186918e9b5fddcab5ad9857743c3fb45fd76c716f7f8d8e339ff72af7c973fbc
((EUID == 0)) || { echo "Run as root." >&2; exit 1; }
[[ ! -e $R ]] || { echo "$R already exists; choose an empty work directory." >&2; exit 1; }
mkdir -p "$WORK/dl" "$WORK/iso/live" "$WORK/iso/boot/grub" "$WORK/iso/.disk" "$WORK/out"

cleanup() {
    for m in "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys"; do
        mountpoint -q "$m" && umount "$m" || true
    done
}
trap cleanup EXIT
in_root() { DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 chroot "$R" "$@"; }

echo "== base system"
debootstrap --variant=minbase --components=main,contrib,non-free,non-free-firmware --include=ca-certificates "$SUITE" "$R" "$MIRROR"
mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"
cp /etc/resolv.conf "$R/etc/resolv.conf"
printf 'APT::Install-Recommends "false";\n' >"$R/etc/apt/apt.conf.d/99build"
if [[ -n $CA_BUNDLE ]]; then
    mkdir -p "$R/tmp/px"; cp "$CA_BUNDLE" "$R/tmp/px/ca.crt"
    echo 'Acquire::https::CaInfo "/tmp/px/ca.crt";' >>"$R/etc/apt/apt.conf.d/99build"
fi
{
    for s in "$SUITE" "$SUITE-updates"; do echo "deb $MIRROR $s main contrib non-free non-free-firmware"; done
    echo "deb $SECURITY $SUITE-security main contrib non-free non-free-firmware"
} >"$R/etc/apt/sources.list"
printf '#!/bin/sh\nexit 101\n' >"$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"

echo "== packages"
in_root apt-get update -q
# shellcheck disable=SC2046
in_root apt-get install -y -q $(grep -hv '^#' "$HERE/packages.txt" "$HERE/packages-$ARCH.txt")
in_root apt-get upgrade -y -q

# Debian's picom package autostarts picom with no config; meowos-profile owns the compositor.
rm -f "$R/etc/xdg/autostart/picom.desktop"
# x11-common's Xsession.d scripts call has_option, which LightDM's session wrapper does not define.
cat >"$R/etc/X11/Xsession.d/20meowos_has_option" <<'SH'
has_option() { grep -qs "^$1\$" /etc/X11/Xsession.options; }
SH

. "$SRC/build/common/desktop.sh"
SHARED=$SRC/build/common
meowos_session_defaults

echo "== GTK theme"
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$WORK/dl/adw.tar.xz" "https://github.com/lassekongo83/adw-gtk3/releases/download/$ADW_VER/adw-gtk3$ADW_VER.tar.xz"
echo "$ADW_SHA  $WORK/dl/adw.tar.xz" | sha256sum -c
tar -xf "$WORK/dl/adw.tar.xz" -C "$R/usr/share/themes"

meowos_desktop_files
# Password prompts: lxpolkit's own autostart entry only runs under LXDE.
cat >"$R/etc/xdg/autostart/meowos-polkit.desktop" <<'EOT'
[Desktop Entry]
Type=Application
Name=Authentication agent
Exec=/usr/bin/lxpolkit
NoDisplay=true
EOT
if [[ ${BROWSER:-} == epiphany ]]; then
    sed -i 's/chromium\.desktop/org.gnome.Epiphany.desktop/' "$R/etc/xdg/mimeapps.list"
    sed -i 's/^WebBrowser=.*/WebBrowser=epiphany/' "$R/etc/xdg/xfce4/helpers.rc"
    sed -i "s/'chromium.desktop'/'org.gnome.Epiphany.desktop'/" "$R/usr/local/bin/meowos-dock"
fi
sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="Meow OS '"$VERSION"' (Debian 13 base)"/' "$R/usr/lib/os-release"
meowos_picom
meowos_boot_theme
mkdir -p "$R/etc/plymouth"
printf '[Daemon]\nTheme=meowos\nShowDelay=0\n' >"$R/etc/plymouth/plymouthd.conf"

echo "== installer"
install -d "$R/etc/calamares"
cp -R "$SHARED/calamares/settings.conf" "$SHARED/calamares/modules" "$SHARED/calamares/branding" "$R/etc/calamares/"
install -Dm755 "$SHARED/calamares/meowos-finish-install" "$R/usr/local/sbin/meowos-finish-install"
install -Dm755 "$SHARED/calamares/meowos-install" "$R/usr/local/bin/meowos-install"
install -Dm644 "$SHARED/calamares/meowos-install.desktop" "$R/usr/share/applications/meowos-install.desktop"
rsvg-convert -w 256 -h 256 "$D/icons/MeowOS-Icons/scalable/apps/meowos-install.svg" -o "$R/etc/calamares/branding/meowos/logo.png"
# calamares ships its own launcher; ours replaces it.
rm -f "$R/usr/share/applications/calamares.desktop"

echo "== live boot"
# live-boot brings up the read-only image; this service adds the live user. It does nothing once installed.
install -Dm755 "$HERE/meowos-live-user" "$R/usr/local/sbin/meowos-live-user"
install -Dm644 "$HERE/meowos-live-user.service" "$R/etc/systemd/system/meowos-live-user.service"
in_root systemctl enable meowos-live-user.service lightdm.service NetworkManager.service power-profiles-daemon.service earlyoom.service
in_root systemctl set-default graphical.target
in_root update-initramfs -u

echo "== trim"
fw=$R/usr/lib/firmware
# Drop server NIC and datacentre firmware; keep PC Wi-Fi, Bluetooth, wired, GPU and audio.
(cd "$fw" && rm -rf netronome liquidio qed mellanox mrvl/prestera dpaa2 cxgb3 cxgb4 bnx2x cirrus/*.wmfw.bak \
    ueagle-atm vsc myricom slicoss tigon)
# Arm SoC firmware is dead weight on a PC, but the Arm image needs it.
[[ $ARCH != amd64 ]] || (cd "$fw" && rm -rf qcom ti-connectivity amlogic meson imx nxp arm)
rm -rf "$R"/usr/share/{doc,man,info,gtk-doc}/* "$R"/usr/share/zoneinfo/{right,posix}/* "${R:?}"/usr/include/*
find "$R/usr/lib" -type f -name '*.a' -delete
find "$R/usr/share/locale" -mindepth 1 -maxdepth 1 ! -name 'en*' ! -name 'bn*' ! -name locale.alias -exec rm -rf {} +
in_root apt-get clean
rm -rf "$R"/var/lib/apt/lists/* "$R"/var/log/*.log "$R"/var/log/journal/* "$R"/tmp/* "$R"/usr/sbin/policy-rc.d "$R/etc/apt/apt.conf.d/99build"
# NetworkManager writes this file; without the link the image has no DNS.
ln -sfn /run/NetworkManager/resolv.conf "$R/etc/resolv.conf"; : >"$R/etc/machine-id"
umount "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys"

echo "== ISO"
cp "$(ls -v "$R"/boot/vmlinuz-* | tail -1)" "$WORK/iso/live/vmlinuz"
cp "$(ls -v "$R"/boot/initrd.img-* | tail -1)" "$WORK/iso/live/initrd"
mksquashfs "$R" "$WORK/iso/live/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 12 -b 256K -no-exports -no-recovery -wildcards -e 'boot/initrd*' 'boot/vmlinuz*'
echo "Meow OS $VERSION $ARCH" >"$WORK/iso/.disk/info"
cp "$SHARED/grub/grub.cfg" "$WORK/iso/boot/grub/grub.cfg"
mkdir -p "$WORK/iso/boot/grub/themes/meowos"
cp "$SHARED/grub/theme.txt" "$WORK/iso/boot/grub/themes/meowos/"
rsvg-convert -w 1280 -h 720 "$D/wallpapers/dark.svg" -o "$WORK/iso/boot/grub/themes/meowos/background.png"
rsvg-convert -w 16 -h 16 "$SHARED/grub/select.svg" -o "$WORK/iso/boot/grub/themes/meowos/select_c.png"
for size in 16 20 36; do
    grub-mkfont -s "$size" -n "Meow OS $size" -o "$WORK/iso/boot/grub/themes/meowos/sans$size.pf2" \
        /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
done
(cd "$WORK/iso" && find . -type f ! -name md5sum.txt ! -path './boot/grub/*' -exec md5sum {} + >md5sum.txt)
iso=$WORK/out/meow-OS-debian-$NAME_ARCH-$VERSION+$(date -u +%Y%m%d).iso
grub-mkrescue -o "$iso" "$WORK/iso" -volid MEOWOS
(cd "$WORK/out" && sha256sum "$(basename "$iso")" >"$(basename "$iso").sha256")
ls -l "$iso"
