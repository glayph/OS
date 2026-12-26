#!/usr/bin/env bash
# Build the Meow OS live ISO on an Ubuntu 24.04 (noble) base. Run as root on Ubuntu 24.04.
#   sudo build/ubuntu/build-ubuntu.sh [workdir]
# Host packages: debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin (arm64 host: grub-efi-arm64-bin) grub-common mtools librsvg2-bin fonts-dejavu-core
# For picom: meson ninja-build gcc pkg-config cmake libconfig-dev libdbus-1-dev libegl-dev libev-dev libgl-dev libepoxy-dev
#   libpcre2-dev libpixman-1-dev libx11-xcb-dev libxcb1-dev libxcb-*-dev uthash-dev
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
WORK=$(realpath -m "${1:-$SRC/work-ubuntu}")
# Native builds only: run on an x86_64 host for the PC image, on an arm64 host for the Arm one.
ARCH=$(dpkg --print-architecture)
case $ARCH in
    amd64) NAME_ARCH=x86_64; DEFAULT_MIRROR=https://archive.ubuntu.com/ubuntu ;;
    arm64) NAME_ARCH=arm64; DEFAULT_MIRROR=http://ports.ubuntu.com/ubuntu-ports ;;
    *) echo "Unsupported architecture: $ARCH" >&2; exit 1 ;;
esac
MIRROR=${MIRROR:-$DEFAULT_MIRROR}
VERSION=$(<"$SRC/VERSION")
CA_BUNDLE=${CA_BUNDLE:-}   # only needed behind a TLS-intercepting proxy; never shipped
R=$WORK/root
D=$SRC/desktop
ADW_VER=v5.10
ADW_SHA=186918e9b5fddcab5ad9857743c3fb45fd76c716f7f8d8e339ff72af7c973fbc
((EUID == 0)) || { echo "Run as root." >&2; exit 1; }
[[ ! -e $R ]] || { echo "$R already exists; choose an empty work directory." >&2; exit 1; }
mkdir -p "$WORK/dl" "$WORK/iso/casper" "$WORK/iso/boot/grub" "$WORK/iso/.disk" "$WORK/out"

cleanup() {
    for m in "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys"; do
        mountpoint -q "$m" && umount "$m" || true
    done
}
trap cleanup EXIT
in_root() { DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 chroot "$R" "$@"; }

echo "== base system"
debootstrap --variant=minbase --components=main,universe --include=ca-certificates noble "$R" "$MIRROR"
mount --bind /dev "$R/dev"; mount --bind /dev/pts "$R/dev/pts"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"
cp /etc/resolv.conf "$R/etc/resolv.conf"
printf 'APT::Install-Recommends "false";\n' >"$R/etc/apt/apt.conf.d/99build"
if [[ -n $CA_BUNDLE ]]; then
    mkdir -p "$R/tmp/px"; cp "$CA_BUNDLE" "$R/tmp/px/ca.crt"
    echo 'Acquire::https::CaInfo "/tmp/px/ca.crt";' >>"$R/etc/apt/apt.conf.d/99build"
fi
for s in noble noble-updates noble-security; do
    echo "deb $MIRROR $s main universe restricted multiverse"
done >"$R/etc/apt/sources.list"
printf '#!/bin/sh\nexit 101\n' >"$R/usr/sbin/policy-rc.d"; chmod +x "$R/usr/sbin/policy-rc.d"

echo "== packages"
in_root apt-get update -q
# shellcheck disable=SC2046
in_root apt-get install -y -q $(grep -hv '^#' "$HERE/packages.txt" "$HERE/packages-$ARCH.txt")
in_root apt-get upgrade -y -q

# The image ships without a browser: "Set up this PC" downloads Chromium (and the video player).
# BROWSER=chromium puts it in the image; BROWSER=epiphany is for hosts that cannot reach the PPA.
if [[ ${BROWSER:-} == epiphany ]]; then
echo "== GNOME Web (Ubuntu archive; for build hosts that cannot reach the Chromium PPA)"
in_root apt-get install -y -q epiphany-browser
else
echo "== Chromium source"
# Ubuntu's own chromium package only installs a snap. The real .deb comes from the xtradeb PPA,
# pinned so that nothing but Chromium is ever taken from it. Its .sources file stays for updates.
in_root apt-get install -y -q software-properties-common
in_root add-apt-repository -y -n ppa:xtradeb/apps
cat >"$R/etc/apt/preferences.d/meowos-chromium" <<'PIN'
Package: *
Pin: release o=LP-PPA-xtradeb-apps
Pin-Priority: 100

Package: chromium chromium-*
Pin: release o=LP-PPA-xtradeb-apps
Pin-Priority: 700
PIN
if [[ ${BROWSER:-} == chromium ]]; then
    in_root apt-get update -q
    in_root apt-get install -y -q chromium
fi
in_root apt-get purge -y -q software-properties-common
in_root apt-get autoremove -y -q --purge
fi

# Ubuntu's picom package autostarts picom with no config; meowos-profile owns the compositor.
rm -f "$R/etc/xdg/autostart/picom.desktop"
# x11-common's Xsession.d scripts call has_option, which LightDM's session wrapper does not define.
cat >"$R/etc/X11/Xsession.d/20meowos_has_option" <<'SH'
has_option() { grep -qs "^$1\$" /etc/X11/Xsession.options; }
SH

. "$SRC/build/common/desktop.sh"
HERE_UBUNTU=$HERE
meowos_session_defaults

echo "== GTK theme"
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$WORK/dl/adw.tar.xz" "https://github.com/lassekongo83/adw-gtk3/releases/download/$ADW_VER/adw-gtk3$ADW_VER.tar.xz"
echo "$ADW_SHA  $WORK/dl/adw.tar.xz" | sha256sum -c
tar -xf "$WORK/dl/adw.tar.xz" -C "$R/usr/share/themes"

meowos_desktop_files
if [[ ${BROWSER:-} == epiphany ]]; then
    sed -i 's/chromium\.desktop/org.gnome.Epiphany.desktop/' "$R/etc/xdg/mimeapps.list"
    sed -i 's/^WebBrowser=.*/WebBrowser=epiphany/' "$R/etc/xdg/xfce4/helpers.rc"
    sed -i "s/'chromium.desktop'/'org.gnome.Epiphany.desktop'/" "$R/usr/local/bin/meowos-dock"
fi
sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="Meow OS '"$VERSION"' (Ubuntu 24.04 base)"/' "$R/usr/lib/os-release"
meowos_picom
meowos_boot_theme
in_root update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/meowos/meowos.plymouth 200
in_root update-alternatives --set default.plymouth /usr/share/plymouth/themes/meowos/meowos.plymouth

echo "== installer"
install -d "$R/etc/calamares"
cp -R "$HERE/calamares/settings.conf" "$HERE/calamares/modules" "$HERE/calamares/branding" "$R/etc/calamares/"
install -Dm755 "$HERE/calamares/meowos-finish-install" "$R/usr/local/sbin/meowos-finish-install"
install -Dm755 "$HERE/calamares/meowos-install" "$R/usr/local/bin/meowos-install"
install -Dm644 "$HERE/calamares/meowos-install.desktop" "$R/usr/share/applications/meowos-install.desktop"
rsvg-convert -w 256 -h 256 "$D/icons/MeowOS-Icons/scalable/apps/meowos-install.svg" -o "$R/etc/calamares/branding/meowos/logo.png"
# calamares ships its own launcher; ours replaces it.
rm -f "$R/usr/share/applications/calamares.desktop"

echo "== live boot"
cat >"$R/etc/casper.conf" <<EOT
export USERNAME="meow"
export USERFULLNAME="Meow OS User"
export HOST="meowos"
export BUILD_SYSTEM="Ubuntu"
export FLAVOUR="Meow OS"
EOT
install -Dm755 "$HERE/casper-meowos" "$R/usr/share/initramfs-tools/scripts/casper-bottom/56meowos"
in_root update-initramfs -u

echo "== trim"
fw=$R/usr/lib/firmware
# Drop server NIC and datacentre firmware; keep PC Wi-Fi, Bluetooth, wired, GPU and audio.
(cd "$fw" && rm -rf netronome liquidio qed mellanox mrvl/prestera dpaa2 cxgb3 cxgb4 bnx2x cirrus/*.wmfw.bak \
    ueagle-atm vsc myricom slicoss tigon)
# Arm SoC firmware is dead weight on a PC, but the Arm image needs it.
[[ $ARCH != amd64 ]] || (cd "$fw" && rm -rf qcom ti-connectivity amlogic meson imx nxp arm)
rm -rf "$R"/usr/share/{doc,man,info}/* "${R:?}"/usr/include/*
find "$R/usr/share/locale" -mindepth 1 -maxdepth 1 ! -name 'en*' ! -name 'bn*' ! -name locale.alias -exec rm -rf {} +
in_root apt-get clean
rm -rf "$R"/var/lib/apt/lists/* "$R"/var/log/*.log "$R"/tmp/* "$R"/usr/sbin/policy-rc.d "$R/etc/apt/apt.conf.d/99build"
# NetworkManager writes this file; without the link the image has no DNS.
ln -sfn ../run/NetworkManager/resolv.conf "$R/etc/resolv.conf"; : >"$R/etc/machine-id"
umount "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys"

echo "== ISO"
cp "$(ls -v "$R"/boot/vmlinuz-* | tail -1)" "$WORK/iso/casper/vmlinuz"
cp "$(ls -v "$R"/boot/initrd.img-* | tail -1)" "$WORK/iso/casper/initrd"
mksquashfs "$R" "$WORK/iso/casper/filesystem.squashfs" -noappend -comp zstd -Xcompression-level 19 -b 256K -no-exports -no-recovery -wildcards -e 'boot/initrd*' 'boot/vmlinuz*'
echo "Meow OS $VERSION $ARCH" >"$WORK/iso/.disk/info"
cp "$HERE/grub/grub.cfg" "$WORK/iso/boot/grub/grub.cfg"
mkdir -p "$WORK/iso/boot/grub/themes/meowos"
cp "$HERE/grub/theme.txt" "$WORK/iso/boot/grub/themes/meowos/"
rsvg-convert -w 1280 -h 720 "$D/wallpapers/dark.svg" -o "$WORK/iso/boot/grub/themes/meowos/background.png"
rsvg-convert -w 16 -h 16 "$HERE/grub/select.svg" -o "$WORK/iso/boot/grub/themes/meowos/select_c.png"
for size in 16 20 36; do
    grub-mkfont -s "$size" -n "Meow OS $size" -o "$WORK/iso/boot/grub/themes/meowos/sans$size.pf2" \
        /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
done
(cd "$WORK/iso" && find . -type f ! -name md5sum.txt ! -path './boot/grub/*' -exec md5sum {} + >md5sum.txt)
iso=$WORK/out/meow-OS-ubuntu-$NAME_ARCH-$VERSION+$(date -u +%Y%m%d).iso
grub-mkrescue -o "$iso" "$WORK/iso" -volid MEOWOS
(cd "$WORK/out" && sha256sum "$(basename "$iso")" >"$(basename "$iso").sha256")
ls -l "$iso"
