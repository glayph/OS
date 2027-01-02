#!/usr/bin/env bash
# Build the Meow OS live ISO on an Arch base: the same desktop as the Debian image.
# Run as root on Arch.   build/arch/build-arch.sh [workdir]
# Host packages: arch-install-scripts squashfs-tools libisoburn grub mtools librsvg ttf-dejavu curl patch
#   for picom: meson ninja gcc pkgconf cmake libconfig dbus libev libgl libepoxy pcre2 pixman xcb-util-* uthash
#   for Calamares: extra-cmake-modules boost python pybind11 qt6-base qt6-svg qt6-tools qt6-declarative kpmcore
#   yaml-cpp libpwquality kcoreaddons kconfig ki18n kwidgetsaddons
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
SHARED=$SRC/build/common
WORK=$(realpath -m "${1:-$SRC/work-arch}")
R=$WORK/root
D=$SRC/desktop
CALAMARES_VER=v3.3.14
((EUID == 0)) || { echo "Run as root." >&2; exit 1; }
[[ ! -e $R ]] || { echo "$R already exists; choose an empty work directory." >&2; exit 1; }
mkdir -p "$R" "$WORK/dl" "$WORK/iso/arch/x86_64" "$WORK/iso/arch/boot/x86_64" "$WORK/iso/boot/grub/themes/meowos" "$WORK/out"
in_root() { arch-chroot "$R" "$@"; }

echo "== base system and packages"
mapfile -t packages < <(grep -v '^#' "$HERE/packages.txt" | tr -s ' ' '\n' | grep .)
# The archlinux container's pacman.conf has NoExtract rules, one of them for /etc/pacman.conf itself,
# and pacstrap applies them: the image came out unable to install or update anything.
sed '/^[[:space:]]*NoExtract/d' /etc/pacman.conf >"$WORK/pacman.conf"
pacstrap -C "$WORK/pacman.conf" -K "$R" "${packages[@]}"
[[ -s $R/etc/pacman.conf ]] || { echo "The image has no /etc/pacman.conf." >&2; exit 1; }
rm -f "$R/etc/xdg/autostart/picom.desktop"

. "$SRC/build/common/desktop.sh"
meowos_session_defaults
for f in Regular:be3d8ce18188bc559de37e4355f5f902b4960a7b65a99efb78c03bb65bb782e6 \
         Bold:5255b383fc8aa432e4e7e5f8005210477c0983370adc6ad6205c9bd2cd1ceb76; do
    ttf=LobsterTwo-${f%:*}.ttf
    curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$WORK/dl/$ttf" "https://raw.githubusercontent.com/google/fonts/main/ofl/lobstertwo/$ttf"
    echo "${f#*:}  $WORK/dl/$ttf" | sha256sum -c
    install -Dm644 "$WORK/dl/$ttf" "$R/usr/share/fonts/lobstertwo/$ttf"
done
meowos_desktop_files
sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="Meow OS 2.0 (Arch base)"/' "$R/usr/lib/os-release"
meowos_picom
# Arch's polkit agent ships no autostart entry.
cat >"$R/etc/xdg/autostart/meowos-polkit.desktop" <<'EOT'
[Desktop Entry]
Type=Application
Name=Authentication agent
Exec=/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1
NoDisplay=true
EOT

echo "== boot theme"
mkdir -p "$R/etc/plymouth"
printf '[Daemon]\nTheme=meowos\nShowDelay=0\n' >"$R/etc/plymouth/plymouthd.conf"
meowos_boot_theme

echo "== installer"
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 "https://github.com/calamares/calamares/archive/refs/tags/$CALAMARES_VER.tar.gz" -o "$WORK/dl/calamares.tar.gz"
mkdir -p "$WORK/calamares" && tar -xf "$WORK/dl/calamares.tar.gz" -C "$WORK/calamares" --strip-components=1
cmake -S "$WORK/calamares" -B "$WORK/calamares/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib -DWITH_QT6=ON -DBUILD_TESTING=OFF -DINSTALL_CONFIG=ON
ninja -C "$WORK/calamares/build"
DESTDIR=$R cmake --install "$WORK/calamares/build"
for module in partition mount unpackfs users initcpiocfg initcpio grubcfg bootloader shellprocess; do
    [[ -d $R/usr/lib/calamares/modules/$module ]] || { echo "Calamares was built without the $module module" >&2; exit 1; }
done
install -d "$R/etc/calamares"
cp -R "$SHARED/calamares/modules" "$SHARED/calamares/branding" "$R/etc/calamares/"
cp -R "$HERE/calamares/settings.conf" "$HERE/calamares/modules" "$R/etc/calamares/"
install -Dm755 "$HERE/calamares/meowos-finish-install" "$R/usr/local/sbin/meowos-finish-install"
install -Dm755 "$SHARED/calamares/meowos-install" "$R/usr/local/bin/meowos-install"
install -Dm644 "$SHARED/calamares/meowos-install.desktop" "$R/usr/share/applications/meowos-install.desktop"
rsvg-convert -w 256 -h 256 "$D/icons/MeowOS-Icons/scalable/apps/meowos-install.svg" -o "$R/etc/calamares/branding/meowos/logo.png"
rm -f "$R/usr/share/applications/calamares.desktop"

echo "== live system"
sed -i 's/^#\(en_US.UTF-8\|bn_BD\) /\1 /' "$R/etc/locale.gen"
in_root locale-gen
echo 'LANG=en_US.UTF-8' >"$R/etc/locale.conf"
in_root groupadd -rf autologin
in_root useradd -m -c 'Meow OS User' -G wheel,audio,video meow
echo 'meow:root' | in_root chpasswd
# Live boot shows the Meow OS greeter/lock screen; default live password is 'root'.
# Calamares prompts for a custom username and password during installation.
echo '%wheel ALL=(ALL:ALL) ALL' >"$R/etc/sudoers.d/10-wheel"
echo 'meow ALL=(root) NOPASSWD:SETENV: /usr/bin/calamares' >"$R/etc/sudoers.d/meowos-install"
chmod 440 "$R/etc/sudoers.d/10-wheel" "$R/etc/sudoers.d/meowos-install"
# Keep light-locker enabled so live users can experience the lock screen (password: root).
in_root systemctl enable lightdm.service NetworkManager.service bluetooth.service systemd-timesyncd.service power-profiles-daemon.service earlyoom.service
in_root systemctl set-default graphical.target
# The package signing key must be each machine's own, never one published inside the ISO.
cat >"$R/etc/systemd/system/meowos-keyring.service" <<'EOT'
[Unit]
Description=Create this machine's package signing keys
ConditionPathExists=!/etc/pacman.d/gnupg/pubring.gpg
After=local-fs.target

[Service]
Type=oneshot
ExecStart=/usr/bin/pacman-key --init
ExecStart=/usr/bin/pacman-key --populate archlinux

[Install]
WantedBy=multi-user.target
EOT
in_root systemctl enable meowos-keyring.service
echo 'HOOKS=(base udev plymouth microcode modconf kms archiso archiso_loop_mnt block filesystems keyboard)' >"$R/etc/mkinitcpio.conf.d/archiso.conf"
printf 'COMPRESSION="zstd"\nCOMPRESSION_OPTIONS=(-6)\n' >>"$R/etc/mkinitcpio.conf.d/archiso.conf"
version=$(ls "$R/usr/lib/modules" | sort -V | tail -1)
in_root mkinitcpio -k "$version" -g /boot/initramfs-live.img

echo "== ISO"
cp "$R/usr/lib/modules/$version/vmlinuz" "$WORK/iso/arch/boot/x86_64/vmlinuz-linux"
mv "$R/boot/initramfs-live.img" "$WORK/iso/arch/boot/x86_64/initramfs-linux.img"
fw=$R/usr/lib/firmware
if [[ -d $fw ]]; then
    # Drop server NIC, datacentre and Arm SoC firmware on x86_64; keep PC Wi-Fi, Bluetooth, wired, GPU and audio.
    (cd "$fw" && rm -rf netronome liquidio qed mellanox mrvl/prestera dpaa2 cxgb3 cxgb4 bnx2x cirrus/*.wmfw.bak \
        ueagle-atm vsc myricom slicoss tigon qcom ti-connectivity amlogic meson imx nxp arm)
fi
rm -rf "${R:?}"/var/cache/pacman/pkg/* "$R"/var/log/*.log "$R"/var/log/journal/* "$R"/tmp/* \
    "${R:?}"/usr/share/{doc,man,info,gtk-doc,help}/* "${R:?}"/usr/share/zoneinfo/{right,posix}/* "${R:?}"/usr/include/*
find "$R/usr/lib" -type f -name '*.a' -delete
find "$R/usr/share/locale" -mindepth 1 -maxdepth 1 ! -name 'en*' ! -name 'bn*' ! -name locale.alias -exec rm -rf {} +
in_root gpgconf --homedir /etc/pacman.d/gnupg --kill all || true
rm -rf "$R/etc/pacman.d/gnupg"
: >"$R/etc/machine-id"
mksquashfs "$R" "$WORK/iso/arch/x86_64/airootfs.sfs" -noappend -comp zstd -Xcompression-level 12 -b 256K -no-exports -no-recovery -wildcards -e 'boot/*'
# The same boot menu as the Debian image, with Arch's kernel parameters.
sed -e 's|linux /live/vmlinuz boot=live components|linux /arch/boot/x86_64/vmlinuz-linux archisobasedir=arch archisolabel=MEOWOS copytoram=n|' \
    -e 's|initrd /live/initrd|initrd /arch/boot/x86_64/initramfs-linux.img|' -e 's| ---$||' \
    "$SHARED/grub/grub.cfg" | awk '
    { print }
    !added && /^menuentry "Start Meow OS/ { in_first=1 }
    in_first && /^}$/ {
        print "menuentry \"Start Meow OS (copy to RAM, 4 GB+ recommended)\" {"
        print "    linux /arch/boot/x86_64/vmlinuz-linux archisobasedir=arch archisolabel=MEOWOS copytoram=y quiet splash loglevel=3 systemd.show_status=false rd.udev.log_level=3 vt.global_cursor_default=0"
        print "    initrd /arch/boot/x86_64/initramfs-linux.img"
        print "}"
        in_first=0; added=1
    }' >"$WORK/iso/boot/grub/grub.cfg"
theme=$WORK/iso/boot/grub/themes/meowos
cp "$SHARED/grub/theme.txt" "$theme/"
rsvg-convert -w 1280 -h 720 "$D/wallpapers/dark.svg" -o "$theme/background.png"
rsvg-convert -w 16 -h 16 "$SHARED/grub/select.svg" -o "$theme/select_c.png"
for size in 16 20 36; do
    grub-mkfont -s "$size" -n "Meow OS $size" -o "$theme/sans$size.pf2" /usr/share/fonts/TTF/DejaVuSans.ttf
done
iso=$WORK/out/meow-OS-arch-x86_64-$(<"$SRC/VERSION")+$(date -u +%Y%m%d).iso
grub-mkrescue -o "$iso" "$WORK/iso" -volid MEOWOS
(cd "$WORK/out" && sha256sum "$(basename "$iso")" >"$(basename "$iso").sha256")
ls -l "$iso"
