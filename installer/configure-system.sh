#!/usr/bin/env bash
# Configure the installed system. Sourced by install.sh.

install_files() {
    local d=$SRC/desktop t=$TARGET
    run install -Dm644 "$SRC/system/memory/zram-generator.conf" "$t/etc/systemd/zram-generator.conf"
    run install -Dm644 "$SRC/system/memory/99-zram.conf" "$t/etc/sysctl.d/99-zram.conf"
    run install -Dm644 "$SRC/system/services/journald-size.conf" "$t/etc/systemd/journald.conf.d/size.conf"
    run install -Dm644 "$SRC/system/networking/wifi-powersave.conf" "$t/etc/NetworkManager/conf.d/wifi-powersave.conf"
    run install -Dm644 "$SRC/system/networking/20-meowos-dns.conf" "$t/etc/NetworkManager/conf.d/20-meowos-dns.conf"
    run install -Dm755 "$SRC/system/boot/startx.sh" "$t/etc/profile.d/meowos-startx.sh"

    run mkdir -p "$t/etc/skel/.config" "$t/usr/share/themes" "$t/usr/share/icons" \
        "$t/usr/share/backgrounds/meowos" "$t/usr/share/meowos"

    run cp -R "$d/xfce/." "$t/etc/skel/.config/xfce4/"
    run cp -R "$d/panels/launcher-12" "$t/etc/skel/.config/xfce4/panel/"
    run cp -R "$d/themes/MeowOS-Light" "$d/themes/MeowOS-Dark" "$t/usr/share/themes/"
    run cp -R "$d/icons/MeowOS-Icons" "$t/usr/share/icons/"
    run cp "$d/themes/design-system.json" "$t/usr/share/meowos/"
    run cp "$d/wallpapers/light.svg" "$d/wallpapers/dark.svg" "$t/usr/share/backgrounds/meowos/"
    run cp -R "$d/wallpapers/." "$t/usr/share/backgrounds/meowos/"

    run install -Dm644 "$d/fonts/Outfit.ttf" "$t/usr/share/fonts/outfit/Outfit.ttf"
    run install -Dm644 "$d/fonts/OFL.txt" "$t/usr/share/fonts/outfit/OFL.txt"
    run install -Dm644 "$d/apps/90_meowos.gschema.override" "$t/usr/share/glib-2.0/schemas/90_meowos.gschema.override"
    run install -Dm755 "$d/apps/meowos-app" "$t/usr/local/bin/meowos-app"
    run bash "$SRC/system/rustyfiles/install.sh" "$t"
    run cp "$d/apps/meowos-editor.desktop" "$d/apps/meowos-photos.desktop" "$d/apps/meowos-terminal.desktop" "$t/usr/share/applications/"
    run install -Dm755 "$d/themes/meowos-theme" "$t/usr/local/bin/meowos-theme"
    run install -Dm644 "$d/themes/xfce-portals.conf" "$t/etc/xdg/xdg-desktop-portal/xfce-portals.conf"
    run install -Dm755 "$d/animations/meowos-profile" "$t/usr/local/bin/meowos-profile"
    run install -Dm755 "$d/animations/meowos-power-helper" "$t/usr/local/libexec/meowos-power-helper"
    run install -Dm644 "$d/animations/org.meowos.power.policy" "$t/usr/share/polkit-1/actions/org.meowos.power.policy"
    run install -Dm755 "$d/xfce-session/meowos-session" "$t/usr/local/bin/meowos-session"
    run install -Dm644 "$d/animations/picom.conf" "$t/etc/xdg/meowos/picom.conf"
    run install -Dm644 "$d/animations/glass.glsl" "$t/etc/xdg/meowos/glass.glsl"
    run install -Dm644 "$d/animations/focus-blur.glsl" "$t/etc/xdg/meowos/focus-blur.glsl"
    run install -Dm644 "$d/animations/sidebar.glsl" "$t/etc/xdg/meowos/sidebar.glsl"
    run install -Dm644 "$d/animations/title.glsl" "$t/etc/xdg/meowos/title.glsl"
    run install -Dm644 "$d/xfce-session/meowos-session.desktop" "$t/etc/xdg/autostart/meowos-session.desktop"
    run install -Dm755 "$d/shell/meowos-dock" "$t/usr/local/bin/meowos-dock"
    run install -Dm755 "$d/shell/meowos-shell-run" "$t/usr/local/bin/meowos-shell-run"
    run install -Dm644 "$d/shell/meowos_windows.py" "$t/usr/local/lib/meowos/meowos_windows.py"
    run cp -R "$d/icons/brightness" "$t/usr/share/meowos/"
    run mkdir -p "$t/usr/share/meowos/settings-icons"
    run cp -R "$d/icons/settings/." "$t/usr/share/meowos/settings-icons/"
    local style
    for style in "$d"/apps/styles/*.xml; do
        run install -Dm644 "$style" "$t/usr/share/gtksourceview-4/styles/${style##*/}"
    done
    # Modules and tools the dock imports or launches: without them it cannot start.
    local f
    for f in "$d"/lib/*.py "$d/update/meowos_updates.py"; do
        run install -Dm644 "$f" "$t/usr/local/lib/meowos/${f##*/}"
    done
    run install -Dm755 "$d/update/meowos-update-helper" "$t/usr/local/libexec/meowos-update-helper"
    run install -Dm755 "$d/update/meowos-update-notify" "$t/usr/local/bin/meowos-update-notify"
    run install -Dm644 "$d/update/org.meowos.update.policy" "$t/usr/share/polkit-1/actions/org.meowos.update.policy"
    for f in shell/meowos-power shell/meowos-settings apps/meowos-tasks apps/meowos-disks apps/meowos-installer apps/meowos-capture; do
        run install -Dm755 "$d/$f" "$t/usr/local/bin/${f##*/}"
    done
    run cp "$d/shell/meowos-settings.desktop" "$d/apps/meowos-tasks.desktop" "$d/apps/meowos-disks.desktop" "$d/apps/meowos-installer.desktop" "$d/apps/meowos-capture.desktop" "$t/usr/share/applications/"
    run install -Dm644 "$d/apps/meowos-packages.xml" "$t/usr/share/mime/packages/meowos-packages.xml"
    run install -Dm755 "$d/shell/meowos-wallpaper" "$t/usr/local/bin/meowos-wallpaper"
    run install -Dm755 "$d/shell/meowos-displays" "$t/usr/local/bin/meowos-displays"
    run install -Dm644 "$d/shell/meowos-dock.desktop" "$t/etc/xdg/autostart/meowos-dock.desktop"
    run install -Dm644 "$d/shell/meowos-live.desktop" "$t/etc/xdg/autostart/meowos-live.desktop"
    run install -Dm644 "$d/shell/meowos-wallpaper.desktop" "$t/usr/share/applications/meowos-wallpaper.desktop"
    run install -Dm644 "$d/shell/meowos-customize.desktop" "$t/usr/share/applications/meowos-customize.desktop"
    write_file "$t/etc/skel/.xinitrc" <<<'exec startxfce4'
    install_boot_splash
}

install_boot_splash() {
    local d=$SRC/desktop/boot t=$TARGET
    run install -Dm644 -t "$t/usr/share/plymouth/themes/meowos" "$d/meowos.plymouth" "$d/meowos.script" "$d"/theme/*.png
    run install -Dm755 "$d/meowos-bootlog" "$t/usr/local/libexec/meowos-bootlog"
    run install -Dm644 "$d/meowos-bootlog.service" "$t/etc/systemd/system/meowos-bootlog.service"
    run systemctl --root="$t" enable meowos-bootlog.service
    write_file "$t/etc/plymouth/plymouthd.conf" <<<$'[Daemon]\nTheme=meowos\nShowDelay=0'
}

configure_system() {
    local disk=$1 mode=$2 user=$3 password=$4 root t=$TARGET
    root=$(part_path "$disk" 2)
    install_files
    write_file "$t/etc/hostname" <<<meowos
    write_file "$t/etc/locale.conf" <<<'LANG=en_US.UTF-8'
    run sed -i 's/^#en_US.UTF-8/en_US.UTF-8/' "$t/etc/locale.gen"
    run arch-chroot "$t" locale-gen || die "locale-gen failed"
    run ln -sf "/usr/share/zoneinfo/${TIMEZONE:-UTC}" "$t/etc/localtime"
    if ((!DRY_RUN)); then genfstab -U "$t" >>"$t/etc/fstab"; else echo "DRY-RUN: genfstab"; fi

    run arch-chroot "$t" useradd -m -G wheel "$user" || die "useradd failed"
    if ((!DRY_RUN)); then
        # Passed on stdin so the password never reaches the log or process list.
        printf '%s:%s\n' "$user" "$password" | arch-chroot "$t" chpasswd || die "setting password failed"
    fi
    run arch-chroot "$t" passwd -l root
    write_file "$t/etc/sudoers.d/10-wheel" <<<'%wheel ALL=(ALL:ALL) ALL'
    run chmod 440 "$t/etc/sudoers.d/10-wheel"
    run arch-chroot "$t" python3 -m compileall -q /usr/local/lib/meowos
    run arch-chroot "$t" gtk-update-icon-cache -f -t /usr/share/icons/MeowOS-Icons
    run arch-chroot "$t" glib-compile-schemas /usr/share/glib-2.0/schemas
    run arch-chroot "$t" update-mime-database /usr/share/mime
    run arch-chroot "$t" update-desktop-database /usr/share/applications
    run arch-chroot "$t" fc-cache -f
    run systemctl --root="$t" enable lightdm.service NetworkManager.service systemd-timesyncd.service fstrim.timer power-profiles-daemon.service earlyoom.service

    # One initramfs only; the fallback image roughly doubles /boot use.
    run sed -i "s/^PRESETS=.*/PRESETS=('default')/" "$t/etc/mkinitcpio.d/linux.preset"
    run rm -f "$t/boot/initramfs-linux-fallback.img"
    run sed -i '/^HOOKS=/{/plymouth/!s/\budev\b/udev plymouth/;/plymouth/!s/\bsystemd\b/systemd plymouth/}' "$t/etc/mkinitcpio.conf"
    run arch-chroot "$t" mkinitcpio -P || die "initramfs build failed"
    install_bootloader "$disk" "$mode" "$root"
    # Keep Wi-Fi profiles created in the live session.
    if compgen -G '/etc/NetworkManager/system-connections/*' >/dev/null; then
        run cp -a /etc/NetworkManager/system-connections/. "$t/etc/NetworkManager/system-connections/"
    fi
    run rm -rf "$t/var/cache/pacman/pkg"
    run mkdir -p "$t/var/cache/pacman/pkg"
}

install_bootloader() {
    local disk=$1 mode=$2 root=$3 uuid=DRY t=$TARGET
    if ((!DRY_RUN)); then
        uuid=$(blkid -s UUID -o value "$root") || die "failed to read root UUID from $root"
        [[ -n $uuid ]] || die "failed to read root UUID from $root"
    fi
    if [[ $mode == uefi ]]; then
        run arch-chroot "$t" bootctl install || die "bootctl failed"
        write_file "$t/boot/loader/loader.conf" <<<$'default meowos.conf\ntimeout 0'
        write_file "$t/boot/loader/entries/meowos.conf" <<EOT
title   Meow OS
linux   /vmlinuz-linux
initrd  /initramfs-linux.img
options root=UUID=$uuid rw quiet splash loglevel=3 systemd.show_status=false rd.udev.log_level=3 vt.global_cursor_default=0
EOT
    else
        run arch-chroot "$t" pacman -S --noconfirm --needed grub || die "grub download failed"
        run arch-chroot "$t" grub-install --target=i386-pc "$disk" || die "grub-install failed"
        run sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=1/;s/^GRUB_TIMEOUT_STYLE=.*/GRUB_TIMEOUT_STYLE=hidden/;s/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="Meow OS"/;s/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 systemd.show_status=false rd.udev.log_level=3 vt.global_cursor_default=0"/' "$t/etc/default/grub"
        run arch-chroot "$t" grub-mkconfig -o /boot/grub/grub.cfg || die "grub-mkconfig failed"
        run sed -i '/echo[[:space:]]*.Loading /d' "$t/boot/grub/grub.cfg"
    fi
}
