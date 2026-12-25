#!/usr/bin/env bash
# Build the GlayphOS live ISO on an Ubuntu 24.04 (noble) base. Run as root on Ubuntu 24.04.
#   sudo build/ubuntu/build-ubuntu.sh [workdir]
# Host packages: debootstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin grub-common mtools librsvg2-bin fonts-dejavu-core
# For picom: meson ninja-build gcc pkg-config cmake libconfig-dev libdbus-1-dev libegl-dev libev-dev libgl-dev libepoxy-dev
#   libpcre2-dev libpixman-1-dev libx11-xcb-dev libxcb1-dev libxcb-*-dev uthash-dev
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
in_root apt-get install -y -q $(grep -v '^#' "$HERE/packages.txt")
in_root apt-get upgrade -y -q

# Ubuntu's picom package autostarts picom with no config; glayphos-profile owns the compositor.
rm -f "$R/etc/xdg/autostart/picom.desktop"
# The stock failsafe session starts xfce4-panel and xfdesktop, which this image replaces and does not ship.
in_root python3 - <<'PY'
import xml.etree.ElementTree as ET
path = '/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-session.xml'
tree = ET.parse(path)
safe = tree.find("./property[@name='sessions']/property[@name='Failsafe']")
keep = []
for n in range(int(safe.find("./property[@name='Count']").get('value'))):
    group = [safe.find(f"./property[@name='Client{n}_{k}']") for k in ('Command', 'Priority', 'PerScreen')]
    for item in group:
        safe.remove(item)
    if group[0][0].get('value') not in ('xfce4-panel', 'xfdesktop'):
        keep.append(group)
for n, group in enumerate(keep):
    for item in group:
        item.set('name', f"Client{n}_{item.get('name').split('_')[1]}")
        safe.append(item)
safe.find("./property[@name='Count']").set('value', str(len(keep)))
tree.write(path, encoding='UTF-8', xml_declaration=True)

# Alt+Tab, Super+Tab and Ctrl+Esc (Start) belong to the GlayphOS shell.
path = '/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml'
tree = ET.parse(path)
for parent in tree.iter('property'):
    for item in list(parent):
        if item.get('name') in ('<Alt>Tab', '<Alt><Shift>Tab', '<Primary>Escape', '<Super>Tab'):
            parent.remove(item)
tree.write(path, encoding='UTF-8', xml_declaration=True)
PY
# x11-common's Xsession.d scripts call has_option, which LightDM's session wrapper does not define.
cat >"$R/etc/X11/Xsession.d/20glayphos_has_option" <<'SH'
has_option() { grep -qs "^$1\$" /etc/X11/Xsession.options; }
SH

if [[ -f $R/etc/xdg/autostart/blueman.desktop ]]; then
    sed -i 's|^Exec=.*|Exec=sh -c "ls /sys/class/bluetooth/hci* >/dev/null 2>\&1 \&\& exec blueman-applet"|' "$R/etc/xdg/autostart/blueman.desktop"
fi

# Without its firmware nouveau can leave NVIDIA cards with a black screen: stay on the
# firmware framebuffer until Update & Security has installed it.
cat >"$R/etc/modprobe.d/glayphos-nouveau.conf" <<'CONF'
install nouveau if [ -d /lib/firmware/nvidia/tu102 ]; then /sbin/modprobe --ignore-install nouveau $CMDLINE_OPTS; fi
CONF

echo "== GTK theme"
curl -sfL -o "$WORK/dl/adw.tar.xz" "https://github.com/lassekongo83/adw-gtk3/releases/download/$ADW_VER/adw-gtk3$ADW_VER.tar.xz"
echo "$ADW_SHA  $WORK/dl/adw.tar.xz" | sha256sum -c
tar -xf "$WORK/dl/adw.tar.xz" -C "$R/usr/share/themes"

echo "== GlayphOS desktop files"
install -Dm644 "$SRC/system/memory/zram-generator.conf" "$R/etc/systemd/zram-generator.conf"
install -Dm644 "$SRC/system/memory/99-zram.conf" "$R/etc/sysctl.d/99-zram.conf"
install -Dm644 "$SRC/system/services/journald-size.conf" "$R/etc/systemd/journald.conf.d/size.conf"
install -Dm644 "$SRC/system/networking/wifi-powersave.conf" "$R/etc/NetworkManager/conf.d/wifi-powersave.conf"
# Ubuntu leaves wired devices unmanaged unless this file is overridden.
: >"$R/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"
mkdir -p "$R/etc/skel/.config/xfce4" "$R/usr/share/backgrounds/glayphos" "$R/usr/share/glayphos"
cp -R "$D/xfce/." "$R/etc/skel/.config/xfce4/"
cp -R "$D/themes/GlayphOS-Light" "$D/themes/GlayphOS-Dark" "$R/usr/share/themes/"
cp -R "$D/icons/GlayphOS-Icons" "$R/usr/share/icons/"
cp "$D/themes/design-system.json" "$R/usr/share/glayphos/"
cp "$D/wallpapers/light.svg" "$D/wallpapers/dark.svg" "$R/usr/share/backgrounds/glayphos/"
install -Dm755 "$D/themes/glayphos-theme" "$R/usr/local/bin/glayphos-theme"
install -Dm755 "$D/animations/glayphos-profile" "$R/usr/local/bin/glayphos-profile"
install -Dm755 "$D/xfce-session/glayphos-session" "$R/usr/local/bin/glayphos-session"
install -Dm644 "$D/animations/picom.conf" "$R/etc/xdg/glayphos/picom.conf"
install -Dm644 "$D/xfce-session/glayphos-session.desktop" "$R/etc/xdg/autostart/glayphos-session.desktop"
install -Dm644 "$D/shell/glayphos_windows.py" "$R/usr/local/lib/glayphos/glayphos_windows.py"
for f in glayphos-tasks glayphos-disks; do
    install -Dm755 "$D/apps/$f" "$R/usr/local/bin/$f"
done
for f in glayphos-dock glayphos-wallpaper; do install -Dm755 "$D/shell/$f" "$R/usr/local/bin/$f"; done
for f in glayphos-dock glayphos-live; do install -Dm644 "$D/shell/$f.desktop" "$R/etc/xdg/autostart/$f.desktop"; done
install -Dm644 "$D/shell/glayphos-wallpaper.desktop" "$R/usr/share/applications/glayphos-wallpaper.desktop"
install -Dm644 "$D/shell/glayphos-customize.desktop" "$R/usr/share/applications/glayphos-customize.desktop"
cp -R "$D/wallpapers/." "$R/usr/share/backgrounds/glayphos/"
rm "$R/usr/share/backgrounds/glayphos/generate.py"
install -Dm644 "$HERE/lightdm-gtk-greeter.conf" "$R/etc/lightdm/lightdm-gtk-greeter.conf"
install -Dm755 "$D/shell/glayphos-settings" "$R/usr/local/bin/glayphos-settings"
install -Dm644 "$D/shell/glayphos-settings.desktop" "$R/usr/share/applications/glayphos-settings.desktop"
install -Dm755 "$D/update/glayphos-update-helper" "$R/usr/local/libexec/glayphos-update-helper"
install -Dm755 "$D/update/glayphos-update-notify" "$R/usr/local/bin/glayphos-update-notify"
install -Dm644 "$D/update/glayphos_updates.py" "$R/usr/local/lib/glayphos/glayphos_updates.py"
install -Dm644 "$D/update/org.glayphos.update.policy" "$R/usr/share/polkit-1/actions/org.glayphos.update.policy"
install -Dm755 "$D/greeter/glayphos-greeter" "$R/usr/local/bin/glayphos-greeter"
install -Dm644 "$D/greeter/glayphos-greeter.desktop" "$R/usr/share/xgreeters/glayphos-greeter.desktop"
printf '[Seat:*]\nuser-session=xfce\ngreeter-session=glayphos-greeter\n' >"$R/etc/lightdm/lightdm.conf"
gtk-update-icon-cache -f "$R/usr/share/icons/GlayphOS-Icons" 2>/dev/null || true
install -Dm644 "$D/apps/90_glayphos.gschema.override" "$R/usr/share/glib-2.0/schemas/90_glayphos.gschema.override"
install -Dm755 "$D/apps/glayphos-app" "$R/usr/local/bin/glayphos-app"
install -Dm644 -t "$R/usr/share/applications" "$D"/apps/glayphos-*.desktop
in_root glib-compile-schemas /usr/share/glib-2.0/schemas
sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="GlayphOS 2.0 (Ubuntu 24.04 base)"/' "$R/usr/lib/os-release"
echo glayphos >"$R/etc/hostname"

(cd "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml" && rm -f xfce4-panel.xml xfce4-desktop.xml xfce4-screensaver.xml)
# This image locks with light-locker, which shows our greeter. The Arch installer keeps its own locker.
sed -i 's/xfce4-screensaver-command --lock/light-locker-command -l/' "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-session.xml"

install -Dm644 -t "$R/usr/share/fonts/truetype/outfit" "$D/fonts/Outfit.ttf" "$D/fonts/OFL.txt"
in_root fc-cache -f
# picom 12 (noble ships 10.2, which has no animations). Built on the noble host.
PICOM_VER=v12.5
curl -sfL -o "$WORK/dl/picom.tar.gz" "https://codeload.github.com/yshui/picom/tar.gz/refs/tags/$PICOM_VER"
echo "627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904  $WORK/dl/picom.tar.gz" | sha256sum -c
mkdir -p "$WORK/picom" && tar -xf "$WORK/dl/picom.tar.gz" -C "$WORK/picom" --strip-components=1
patch -d "$WORK/picom" -p1 <"$HERE/picom-shadow-strength.patch"
meson setup --buildtype=release "$WORK/picom/build" "$WORK/picom"
ninja -C "$WORK/picom/build"
install -Dm755 "$WORK/picom/build/src/picom" "$R/usr/local/bin/picom"

P=$R/usr/share/plymouth/themes/glayphos
install -Dm644 -t "$P" "$D/boot/glayphos.plymouth" "$D/boot/glayphos.script" "$D"/boot/theme/*.png
install -Dm755 "$D/boot/glayphos-bootlog" "$R/usr/local/libexec/glayphos-bootlog"
install -Dm644 "$D/boot/glayphos-bootlog.service" "$R/etc/systemd/system/glayphos-bootlog.service"
in_root systemctl enable glayphos-bootlog.service
in_root update-alternatives --install /usr/share/plymouth/themes/default.plymouth default.plymouth /usr/share/plymouth/themes/glayphos/glayphos.plymouth 200
in_root update-alternatives --set default.plymouth /usr/share/plymouth/themes/glayphos/glayphos.plymouth

echo "== installer"
install -d "$R/etc/calamares"
cp -R "$HERE/calamares/settings.conf" "$HERE/calamares/modules" "$HERE/calamares/branding" "$R/etc/calamares/"
install -Dm755 "$HERE/calamares/glayphos-finish-install" "$R/usr/local/sbin/glayphos-finish-install"
install -Dm755 "$HERE/calamares/glayphos-install" "$R/usr/local/bin/glayphos-install"
install -Dm644 "$HERE/calamares/glayphos-install.desktop" "$R/usr/share/applications/glayphos-install.desktop"
rsvg-convert -w 256 -h 256 "$D/icons/GlayphOS-Icons/scalable/apps/glayphos-install.svg" -o "$R/etc/calamares/branding/glayphos/logo.png"
# calamares ships its own launcher; ours replaces it.
rm -f "$R/usr/share/applications/calamares.desktop"

echo "== live boot"
cat >"$R/etc/casper.conf" <<EOT
export USERNAME="glayph"
export USERFULLNAME="GlayphOS User"
export HOST="glayphos"
export BUILD_SYSTEM="Ubuntu"
export FLAVOUR="GlayphOS"
EOT
install -Dm755 "$HERE/casper-glayphos" "$R/usr/share/initramfs-tools/scripts/casper-bottom/56glayphos"
in_root update-initramfs -u

echo "== trim"
fw=$R/usr/lib/firmware
# Drop server NIC, datacentre and Arm SoC firmware; keep PC Wi-Fi, Bluetooth, wired, GPU and audio.
(cd "$fw" && rm -rf netronome liquidio qed mellanox mrvl/prestera dpaa2 cxgb3 cxgb4 bnx2x qcom ti-connectivity \
    amlogic meson imx nxp arm cirrus/*.wmfw.bak ueagle-atm vsc myricom slicoss tigon)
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
mksquashfs "$R" "$WORK/iso/casper/filesystem.squashfs" -noappend -comp xz -Xbcj x86 -b 1M -no-exports -no-recovery -wildcards -e 'boot/initrd*' 'boot/vmlinuz*'
echo "GlayphOS 2.0 amd64" >"$WORK/iso/.disk/info"
cp "$HERE/grub/grub.cfg" "$WORK/iso/boot/grub/grub.cfg"
mkdir -p "$WORK/iso/boot/grub/themes/glayphos"
cp "$HERE/grub/theme.txt" "$WORK/iso/boot/grub/themes/glayphos/"
rsvg-convert -w 1280 -h 720 "$D/wallpapers/dark.svg" -o "$WORK/iso/boot/grub/themes/glayphos/background.png"
rsvg-convert -w 16 -h 16 "$HERE/grub/select.svg" -o "$WORK/iso/boot/grub/themes/glayphos/select_c.png"
for size in 16 20 36; do
    grub-mkfont -s "$size" -n "GlayphOS $size" -o "$WORK/iso/boot/grub/themes/glayphos/sans$size.pf2" \
        /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
done
(cd "$WORK/iso" && find . -type f ! -name md5sum.txt ! -path './boot/grub/*' -exec md5sum {} + >md5sum.txt)
iso=$WORK/out/glayphos-2.0-amd64.iso
grub-mkrescue -o "$iso" "$WORK/iso" -volid GLAYPHOS
(cd "$WORK/out" && sha256sum "$(basename "$iso")" >"$(basename "$iso").sha256")
ls -l "$iso"
