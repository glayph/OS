#!/usr/bin/env bash
# Build the CustomOS live ISO on an Ubuntu 24.04 (noble) base. Run as root on Ubuntu 24.04.
#   sudo build/ubuntu/build-ubuntu.sh [workdir]
# Host packages: debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin grub-common mtools
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
WORK=$(realpath -m "${1:-$SRC/work-ubuntu}")
MIRROR=${MIRROR:-https://archive.ubuntu.com/ubuntu}
CA_BUNDLE=${CA_BUNDLE:-}   # only needed behind a TLS-intercepting proxy; never shipped
R=$WORK/root
D=$SRC/desktop
ADW_VER=v5.10
ADW_SHA=186918e9b5fddcab5ad9857743c3fb45fd76c716f7f8d8e339ff72af7c973fbc
DOCK_SHA=e81e16b4ab1c655a3202473d78cc81617bb4829e5dd102eecabf9addd7668a9d
((EUID == 0)) || { echo "Run as root." >&2; exit 1; }
[[ ! -e $R ]] || { echo "$R already exists; choose an empty work directory." >&2; exit 1; }
mkdir -p "$WORK/dl" "$WORK/iso/casper" "$WORK/iso/boot/grub" "$WORK/iso/.disk" "$WORK/out"

cleanup() {
    for m in "$WORK/mp/proc" "$WORK/mp/dev" "$WORK/mp" "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys"; do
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
in_root apt-get install -y -q $(grep -v '^#' "$HERE/packages.txt")
in_root apt-get upgrade -y -q

echo "== GTK theme"
curl -sfL -o "$WORK/dl/adw.tar.xz" "https://github.com/lassekongo83/adw-gtk3/releases/download/$ADW_VER/adw-gtk3$ADW_VER.tar.xz"
echo "$ADW_SHA  $WORK/dl/adw.tar.xz" | sha256sum -c
tar -xf "$WORK/dl/adw.tar.xz" -C "$R/usr/share/themes"

echo "== dock plugin (not packaged for noble; built in a throwaway overlay)"
dock=xfce4-docklike-plugin_0.4.3.orig.tar.bz2
curl -sfL -o "$WORK/dl/$dock" "$MIRROR/pool/universe/x/xfce4-docklike-plugin/$dock"
echo "$DOCK_SHA  $WORK/dl/$dock" | sha256sum -c
mkdir -p "$WORK/up" "$WORK/wk" "$WORK/mp"
mount -t overlay overlay -o "lowerdir=$R,upperdir=$WORK/up,workdir=$WORK/wk" "$WORK/mp"
mount --bind /dev "$WORK/mp/dev"; mount -t proc proc "$WORK/mp/proc"
mkdir -p "$WORK/mp/tmp/b"; tar -xf "$WORK/dl/$dock" -C "$WORK/mp/tmp/b"
cp "$HERE/docklike-noble.patch" "$WORK/mp/tmp/b/"
DEBIAN_FRONTEND=noninteractive chroot "$WORK/mp" apt-get install -y -q build-essential pkg-config intltool gettext patch \
    libxfce4panel-2.0-dev libxfce4ui-2-dev libxfce4util-dev libxfce4windowing-0-dev libgtk-3-dev libx11-dev libxi-dev libcairo2-dev
chroot "$WORK/mp" sh -ec 'cd /tmp/b/xfce4-docklike-plugin-*/
    patch -p1 <../docklike-noble.patch
    sed -i "s/4\.19\.4/4.19.3/g" configure
    ./configure --prefix=/usr --libdir=/usr/lib/x86_64-linux-gnu >/dev/null
    make -j"$(nproc)" >/dev/null && make DESTDIR=/tmp/out install >/dev/null'
cp -a "$WORK/mp/tmp/out/usr/." "$R/usr/"
umount "$WORK/mp/proc" "$WORK/mp/dev" "$WORK/mp"
if chroot "$R" ldd /usr/lib/x86_64-linux-gnu/xfce4/panel/plugins/libdocklike.so | grep 'not found'; then
    echo "dock plugin has missing libraries" >&2; exit 1
fi

echo "== CustomOS desktop files"
install -Dm644 "$SRC/system/memory/zram-generator.conf" "$R/etc/systemd/zram-generator.conf"
install -Dm644 "$SRC/system/memory/99-zram.conf" "$R/etc/sysctl.d/99-zram.conf"
install -Dm644 "$SRC/system/services/journald-size.conf" "$R/etc/systemd/journald.conf.d/size.conf"
install -Dm644 "$SRC/system/networking/wifi-powersave.conf" "$R/etc/NetworkManager/conf.d/wifi-powersave.conf"
# Ubuntu leaves wired devices unmanaged unless this file is overridden.
: >"$R/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"
mkdir -p "$R/etc/skel/.config/xfce4/panel" "$R/usr/share/backgrounds/customos" "$R/usr/share/customos"
cp -r "$D/xfce/." "$R/etc/skel/.config/xfce4/"
cp -r "$D/panels/." "$R/etc/skel/.config/xfce4/panel/"
cp -r "$D/themes/CustomOS-Light" "$D/themes/CustomOS-Dark" "$R/usr/share/themes/"
cp -r "$D/icons/CustomOS-Icons" "$R/usr/share/icons/"
cp "$D/themes/design-system.json" "$R/usr/share/customos/"
cp "$D/wallpapers/light.svg" "$D/wallpapers/dark.svg" "$R/usr/share/backgrounds/customos/"
install -Dm755 "$D/themes/customos-theme" "$R/usr/local/bin/customos-theme"
install -Dm755 "$D/animations/customos-profile" "$R/usr/local/bin/customos-profile"
install -Dm755 "$D/xfce-session/customos-session" "$R/usr/local/bin/customos-session"
install -Dm644 "$D/animations/picom.conf" "$R/etc/xdg/customos/picom.conf"
install -Dm644 "$D/xfce-session/customos-session.desktop" "$R/etc/xdg/autostart/customos-session.desktop"
install -Dm644 "$D/icons/customos-theme.desktop" "$R/usr/share/applications/customos-theme.desktop"
# The web browser is new in the live image: pin it in the dock and the menu.
sed -i 's#^pinned=\(.*thunar.desktop;\)#pinned=\1/usr/share/applications/org.gnome.Epiphany.desktop;#' \
    "$R/etc/skel/.config/xfce4/panel/docklike-10.rc"
sed -i 's#\(\s*\)<value type="string" value="thunar.desktop"/>#&\n\1<value type="string" value="org.gnome.Epiphany.desktop"/>#' \
    "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
install -Dm644 "$HERE/lightdm-gtk-greeter.conf" "$R/etc/lightdm/lightdm-gtk-greeter.conf"
printf '[Seat:*]\nuser-session=xfce\n' >"$R/etc/lightdm/lightdm.conf"
gtk-update-icon-cache -f "$R/usr/share/icons/CustomOS-Icons" 2>/dev/null || true
in_root glib-compile-schemas /usr/share/glib-2.0/schemas
sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="CustomOS 2.0 (Ubuntu 24.04 base)"/' "$R/usr/lib/os-release"
echo customos >"$R/etc/hostname"

echo "== live boot"
cat >"$R/etc/casper.conf" <<EOT
export USERNAME="custom"
export USERFULLNAME="CustomOS User"
export HOST="customos"
export BUILD_SYSTEM="Ubuntu"
export FLAVOUR="CustomOS"
EOT
install -Dm755 "$HERE/casper-customos" "$R/usr/share/initramfs-tools/scripts/casper-bottom/56customos"
in_root update-initramfs -u

echo "== trim"
fw=$R/usr/lib/firmware
# Drop server NIC, datacentre and Arm SoC firmware; keep PC Wi-Fi, Bluetooth, wired, GPU and audio.
(cd "$fw" && rm -rf netronome liquidio qed mellanox mrvl/prestera dpaa2 cxgb3 cxgb4 bnx2x qcom ti-connectivity \
    nvidia amlogic meson imx nxp arm cirrus/*.wmfw.bak ueagle-atm vsc myricom slicoss tigon)
rm -rf "$R"/usr/share/{doc,man,info}/* "$R"/usr/include/*
find "$R/usr/share/locale" -mindepth 1 -maxdepth 1 ! -name 'en*' ! -name 'bn*' ! -name locale.alias -exec rm -rf {} +
in_root apt-get clean
rm -rf "$R"/var/lib/apt/lists/* "$R"/var/log/*.log "$R"/tmp/* "$R"/usr/sbin/policy-rc.d "$R/etc/apt/apt.conf.d/99build"
rm -f "$R/etc/resolv.conf"; : >"$R/etc/machine-id"
umount "$R/dev/pts" "$R/dev" "$R/proc" "$R/sys"

echo "== ISO"
cp "$(ls -v "$R"/boot/vmlinuz-* | tail -1)" "$WORK/iso/casper/vmlinuz"
cp "$(ls -v "$R"/boot/initrd.img-* | tail -1)" "$WORK/iso/casper/initrd"
mksquashfs "$R" "$WORK/iso/casper/filesystem.squashfs" -noappend -comp xz -Xbcj x86 -b 1M -no-exports -no-recovery -wildcards -e 'boot/initrd*' 'boot/vmlinuz*'
echo "CustomOS 2.0 amd64" >"$WORK/iso/.disk/info"
cat >"$WORK/iso/boot/grub/grub.cfg" <<'EOT'
set default=0
set timeout=5
insmod all_video
menuentry "CustomOS 2.0 (live)" {
    linux /casper/vmlinuz boot=casper quiet ---
    initrd /casper/initrd
}
menuentry "CustomOS 2.0 (safe graphics)" {
    linux /casper/vmlinuz boot=casper nomodeset ---
    initrd /casper/initrd
}
EOT
iso=$WORK/out/customos-2.0-amd64.iso
grub-mkrescue -o "$iso" "$WORK/iso" -volid CUSTOMOS
(cd "$WORK/out" && sha256sum "$(basename "$iso")" >"$(basename "$iso").sha256")
ls -l "$iso"
