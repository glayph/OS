#!/usr/bin/env bash
# Package selection and pacstrap. Sourced by install.sh.

BASE_PKGS=(base linux mkinitcpio sudo networkmanager wpa_supplicant wireless-regdb zram-generator)
DESKTOP_PKGS=(
    xorg-server xorg-xinit xf86-input-libinput
    xfce4-session xfwm4 xfce4-panel xfdesktop xfce4-settings xfconf
    thunar gvfs xfce4-terminal mousepad ristretto xarchiver zip unzip 7zip
    xfce4-notifyd xfce4-power-manager xfce4-screensaver
    xfce4-pulseaudio-plugin python-gobject libwnck3 xorg-xprop mpv tumbler inter-font
    network-manager-applet polkit-gnome
    pipewire pipewire-pulse wireplumber
    adw-gtk-theme adwaita-icon-theme vte3 webkit2gtk-4.1 gtksourceview4 python-gobject ttf-dejavu inter-font ttf-jetbrains-mono noto-fonts breeze-cursors librsvg picom xorg-xrandr xorg-xrdb
)

# Choose only the firmware and microcode this machine needs, from PCI/USB vendor IDs.
hardware_pkgs() {
    local ids
    ids=$(cat /sys/bus/pci/devices/*/vendor /sys/bus/usb/devices/*/idVendor 2>/dev/null | sed 's/^0x//' | sort -u)
    local -A map=([8086]=intel [8087]=intel [10ec]=realtek [0bda]=realtek [168c]=atheros [17cb]=atheros
                  [0cf3]=atheros [14c3]=mediatek [0e8d]=mediatek [14e4]=broadcom [1002]="amdgpu radeon" [10de]=nvidia)
    local id name
    for id in $ids; do
        for name in ${map[$id]:-}; do echo "linux-firmware-$name"; done
    done | sort -u
    if grep -q GenuineIntel /proc/cpuinfo; then echo intel-ucode; fi
    if grep -q AuthenticAMD /proc/cpuinfo; then echo amd-ucode; fi
}

install_packages() {
    local trim=$1 conf=/tmp/customos-pacman.conf
    local -a hw
    mapfile -t hw < <(hardware_pkgs)
    if ((!DRY_RUN)); then
        cp /etc/pacman.conf "$conf"
        if ((trim)); then sed -i "/^\[options\]/r $SRC/system/optimization/noextract.conf" "$conf"; fi
    fi
    log "hardware packages: ${hw[*]:-none}"
    # -K creates a fresh keyring in the target. Rerunning pacstrap resumes downloads.
    retry run pacstrap -C "$conf" -K "$TARGET" "${BASE_PKGS[@]}" "${DESKTOP_PKGS[@]}" "${hw[@]}" \
        || die "package installation failed (check network, then rerun)"
    if ((trim && !DRY_RUN)); then sed -i "/^\[options\]/r $SRC/system/optimization/noextract.conf" "$TARGET/etc/pacman.conf"; fi
}
