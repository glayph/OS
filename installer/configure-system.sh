#!/usr/bin/env bash
# Configure the installed system. Sourced by install.sh.

install_files() {
    local d=$SRC/desktop t=$TARGET
    run install -Dm644 "$SRC/system/memory/zram-generator.conf" "$t/etc/systemd/zram-generator.conf"
    run install -Dm644 "$SRC/system/memory/99-zram.conf" "$t/etc/sysctl.d/99-zram.conf"
    run install -Dm644 "$SRC/system/services/journald-size.conf" "$t/etc/systemd/journald.conf.d/size.conf"
    run install -Dm644 "$SRC/system/networking/wifi-powersave.conf" "$t/etc/NetworkManager/conf.d/wifi-powersave.conf"
    run install -Dm755 "$SRC/system/boot/startx.sh" "$t/etc/profile.d/glayphos-startx.sh"

    run mkdir -p "$t/etc/skel/.config" "$t/usr/share/themes" "$t/usr/share/icons" \
        "$t/usr/share/backgrounds/glayphos" "$t/usr/share/glayphos"

    run cp -R "$d/xfce/." "$t/etc/skel/.config/xfce4/"
    run cp -R "$d/panels/launcher-12" "$t/etc/skel/.config/xfce4/panel/"
    run cp -R "$d/themes/GlayphOS-Light" "$d/themes/GlayphOS-Dark" "$t/usr/share/themes/"
    run cp -R "$d/icons/GlayphOS-Icons" "$t/usr/share/icons/"
    run cp "$d/themes/design-system.json" "$t/usr/share/glayphos/"
    run cp "$d/wallpapers/light.svg" "$d/wallpapers/dark.svg" "$t/usr/share/backgrounds/glayphos/"
    run cp -R "$d/wallpapers/." "$t/usr/share/backgrounds/glayphos/"

    run install -Dm644 "$d/fonts/Outfit.ttf" "$t/usr/share/fonts/outfit/Outfit.ttf"
    run install -Dm644 "$d/fonts/OFL.txt" "$t/usr/share/fonts/outfit/OFL.txt"
    run install -Dm644 "$d/apps/90_glayphos.gschema.override" "$t/usr/share/glib-2.0/schemas/90_glayphos.gschema.override"
    run install -Dm755 "$d/apps/glayphos-app" "$t/usr/local/bin/glayphos-app"
    run cp "$d/apps/glayphos-files.desktop" "$d/apps/glayphos-editor.desktop" "$d/apps/glayphos-photos.desktop" "$d/apps/glayphos-terminal.desktop" "$t/usr/share/applications/"
    run install -Dm755 "$d/themes/glayphos-theme" "$t/usr/local/bin/glayphos-theme"
    run install -Dm755 "$d/animations/glayphos-profile" "$t/usr/local/bin/glayphos-profile"
    run install -Dm755 "$d/xfce-session/glayphos-session" "$t/usr/local/bin/glayphos-session"
    run install -Dm644 "$d/animations/picom.conf" "$t/etc/xdg/glayphos/picom.conf"
    run install -Dm644 "$d/xfce-session/glayphos-session.desktop" "$t/etc/xdg/autostart/glayphos-session.desktop"
    run install -Dm755 "$d/shell/glayphos-dock" "$t/usr/local/bin/glayphos-dock"
    run install -Dm644 "$d/shell/glayphos_windows.py" "$t/usr/local/lib/glayphos/glayphos_windows.py"
    run install -Dm755 "$d/shell/glayphos-wallpaper" "$t/usr/local/bin/glayphos-wallpaper"
    run install -Dm644 "$d/shell/glayphos-dock.desktop" "$t/etc/xdg/autostart/glayphos-dock.desktop"
    run install -Dm644 "$d/shell/glayphos-live.desktop" "$t/etc/xdg/autostart/glayphos-live.desktop"
    run install -Dm644 "$d/shell/glayphos-wallpaper.desktop" "$t/usr/share/applications/glayphos-wallpaper.desktop"
    run install -Dm644 "$d/shell/glayphos-customize.desktop" "$t/usr/share/applications/glayphos-customize.desktop"
    write_file "$t/etc/skel/.xinitrc" <<<'exec startxfce4'
    install_boot_splash
}

install_boot_splash() {
    local d=$SRC/desktop/boot t=$TARGET
    run install -Dm644 -t "$t/usr/share/plymouth/themes/glayphos" "$d/glayphos.plymouth" "$d/glayphos.script" "$d"/theme/*.png
    run install -Dm755 "$d/glayphos-bootlog" "$t/usr/local/libexec/glayphos-bootlog"
    run install -Dm644 "$d/glayphos-bootlog.service" "$t/etc/systemd/system/glayphos-bootlog.service"
    run systemctl --root="$t" enable glayphos-bootlog.service
    write_file "$t/etc/plymouth/plymouthd.conf" <<<$'[Daemon]\nTheme=glayphos\nShowDelay=0'
}

configure_system() {
    local disk=$1 mode=$2 user=$3 password=$4 root t=$TARGET
    root=$(part_path "$disk" 2)
    install_files
    write_file "$t/etc/hostname" <<<glayphos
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
    run systemctl --root="$t" enable NetworkManager.service systemd-timesyncd.service fstrim.timer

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
    if ((!DRY_RUN)); then uuid=$(blkid -s UUID -o value "$root"); fi
    if [[ $mode == uefi ]]; then
        run arch-chroot "$t" bootctl install || die "bootctl failed"
        write_file "$t/boot/loader/loader.conf" <<<$'default glayphos.conf\ntimeout 0'
        write_file "$t/boot/loader/entries/glayphos.conf" <<EOT
title   GlayphOS
linux   /vmlinuz-linux
initrd  /initramfs-linux.img
options root=UUID=$uuid rw quiet splash loglevel=3 systemd.show_status=false rd.udev.log_level=3 vt.global_cursor_default=0
EOT
    else
        run arch-chroot "$t" pacman -S --noconfirm --needed grub || die "grub download failed"
        run arch-chroot "$t" grub-install --target=i386-pc "$disk" || die "grub-install failed"
        run sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=1/;s/^GRUB_TIMEOUT_STYLE=.*/GRUB_TIMEOUT_STYLE=hidden/;s/^GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="GlayphOS"/;s/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 systemd.show_status=false rd.udev.log_level=3 vt.global_cursor_default=0"/' "$t/etc/default/grub"
        run arch-chroot "$t" grub-mkconfig -o /boot/grub/grub.cfg || die "grub-mkconfig failed"
        run sed -i '/echo[[:space:]]*.Loading /d' "$t/boot/grub/grub.cfg"
    fi
}
