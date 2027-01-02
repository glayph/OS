#!/usr/bin/env bash
# The Meow OS desktop itself, shared by the Debian and Arch images so that only the base differs.
# Sourced by the build scripts, which set SRC, D, R, WORK, SHARED and in_root().

meowos_session_defaults() {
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
    if group[0][0].get('value') not in ('xfce4-panel', 'xfdesktop', 'Thunar', 'thunar'):
        keep.append(group)
for n, group in enumerate(keep):
    for item in group:
        item.set('name', f"Client{n}_{item.get('name').split('_')[1]}")
        safe.append(item)
safe.find("./property[@name='Count']").set('value', str(len(keep)))
tree.write(path, encoding='UTF-8', xml_declaration=True)

# Alt+Tab, Super+Tab and Ctrl+Esc (Start) belong to the Meow OS shell.
path = '/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml'
tree = ET.parse(path)
for parent in tree.iter('property'):
    for item in list(parent):
        if item.get('name') in ('<Alt>Tab', '<Alt><Shift>Tab', '<Primary>Escape', '<Super>Tab'):
            parent.remove(item)
# The stock shortcuts for these call programs this image does not ship, so the keys did nothing.
replacements = {'xfce4-screenshooter': 'meowos-capture --region', 'xfce4-appfinder': 'meowos-dock --menu',
                'xfce4-popup-applicationsmenu': 'meowos-dock --menu', 'xfce4-taskmanager': 'meowos-tasks'}
for item in tree.iter('property'):
    if item.get('value') == 'exo-open --launch FileManager':
        item.set('value', 'rustyfiles')
    words = (item.get('value') or '').split()
    if item.get('type') == 'string' and words and words[0] in replacements:
        item.set('value', replacements[words[0]])

# Ctrl+Alt+Del and friends open the Meow OS power screen, not the stock XFCE dialog.
for item in tree.iter('property'):
    if item.get('value') in ('xfce4-session-logout', 'xfce4-session-logout --fast'):
        item.set('value', 'meowos-power')
tree.write(path, encoding='UTF-8', xml_declaration=True)
PY
if [[ -f $R/etc/xdg/autostart/blueman.desktop ]]; then
    sed -i 's|^Exec=.*|Exec=sh -c "ls /sys/class/bluetooth/hci* >/dev/null 2>\&1 \&\& exec blueman-applet"|' "$R/etc/xdg/autostart/blueman.desktop"
fi

# Allow nouveau when NVIDIA firmware is present; fall back safely only if explicitly disabled
# via kernel cmdline (nouveau.modeset=0) in the GRUB NVIDIA compatibility entry.
cat >"$R/etc/modprobe.d/meowos-nouveau.conf" <<'CONF'
install nouveau if [ -d /lib/firmware/nvidia ]; then /sbin/modprobe --ignore-install nouveau $CMDLINE_OPTS; else echo "meowos: NVIDIA firmware missing, skipping nouveau (use Update & Security to install firmware)" >&2; exit 1; fi
CONF
}

meowos_desktop_files() {
echo "== Meow OS desktop files"
install -Dm644 "$SRC/system/memory/zram-generator.conf" "$R/etc/systemd/zram-generator.conf"
install -Dm644 "$SRC/system/memory/99-zram.conf" "$R/etc/sysctl.d/99-zram.conf"
install -Dm644 "$SRC/system/services/journald-size.conf" "$R/etc/systemd/journald.conf.d/size.conf"
install -Dm644 "$SRC/system/networking/wifi-powersave.conf" "$R/etc/NetworkManager/conf.d/wifi-powersave.conf"
install -Dm644 "$SRC/system/networking/20-meowos-dns.conf" "$R/etc/NetworkManager/conf.d/20-meowos-dns.conf"
# NetworkManager's DHCP/VPN resolver list is consumed by browsers and other apps.
ln -sfn /run/NetworkManager/resolv.conf "$R/etc/resolv.conf"
# Some bases leave wired devices unmanaged unless this file exists.
: >"$R/etc/NetworkManager/conf.d/10-globally-managed-devices.conf"
mkdir -p "$R/etc/skel/.config/xfce4" "$R/usr/share/backgrounds/meowos" "$R/usr/share/meowos"
cp -R "$D/xfce/." "$R/etc/skel/.config/xfce4/"
cp -R "$D/themes/MeowOS-Light" "$D/themes/MeowOS-Dark" "$R/usr/share/themes/"
cp -R "$D/icons/MeowOS-Icons" "$R/usr/share/icons/"
cp "$D/themes/design-system.json" "$R/usr/share/meowos/"
cp -R "$D/icons/brightness" "$R/usr/share/meowos/"
mkdir -p "$R/usr/share/meowos/settings-icons" && cp "$D/icons/settings/"*.svg "$R/usr/share/meowos/settings-icons/"
install -Dm755 "$D/themes/meowos-theme" "$R/usr/local/bin/meowos-theme"
# Universal XFWM decorations own server-side titlebars; Qt receives a shared widget style.
install -Dm755 "$D/themes/meowos-qt-theme.sh" "$R/etc/profile.d/90-meowos-qt-theme.sh"
install -Dm644 "$D/themes/xfce-portals.conf" "$R/etc/xdg/xdg-desktop-portal/xfce-portals.conf"
install -Dm755 "$D/themes/meowos-qt-xsession" "$R/etc/X11/Xsession.d/95meowos-qt-theme"
install -d "$R/etc/environment.d"
printf 'QT_QPA_PLATFORMTHEME=qt6ct\nQT_STYLE_OVERRIDE=Fusion\nQT_QUICK_CONTROLS_STYLE=Fusion\n' \
    >"$R/etc/environment.d/90-meowos-qt.conf"
install -Dm755 "$D/animations/meowos-profile" "$R/usr/local/bin/meowos-profile"
install -Dm755 "$D/xfce-session/meowos-session" "$R/usr/local/bin/meowos-session"
install -Dm644 "$D/animations/picom.conf" "$R/etc/xdg/meowos/picom.conf"
install -Dm644 "$D/animations/glass.glsl" "$R/etc/xdg/meowos/glass.glsl"
install -Dm644 "$D/animations/focus-blur.glsl" "$R/etc/xdg/meowos/focus-blur.glsl"
install -Dm644 "$D/animations/sidebar.glsl" "$R/etc/xdg/meowos/sidebar.glsl"
install -Dm644 "$D/animations/title.glsl" "$R/etc/xdg/meowos/title.glsl"
install -Dm644 "$D/xfce-session/meowos-session.desktop" "$R/etc/xdg/autostart/meowos-session.desktop"
install -Dm644 "$D/shell/meowos_windows.py" "$R/usr/local/lib/meowos/meowos_windows.py"
install -Dm644 "$D/lib/meowos_layout.py" "$R/usr/local/lib/meowos/meowos_layout.py"
install -Dm644 "$D/lib/meowos_worker.py" "$R/usr/local/lib/meowos/meowos_worker.py"
for f in meowos_curves meowos_tokens meowos_motion meowos_motion_gtk; do
    install -Dm644 "$D/lib/$f.py" "$R/usr/local/lib/meowos/$f.py"
done
install -Dm644 "$D/lib/meowos_sliders.py" "$R/usr/local/lib/meowos/meowos_sliders.py"
install -Dm644 "$D/lib/meowos_network.py" "$R/usr/local/lib/meowos/meowos_network.py"
install -Dm644 "$D/lib/meowos_snap.py" "$R/usr/local/lib/meowos/meowos_snap.py"
install -Dm644 "$D/lib/meowos_x11.py" "$R/usr/local/lib/meowos/meowos_x11.py"
install -Dm644 "$D/lib/meowos_colors.py" "$R/usr/local/lib/meowos/meowos_colors.py"
install -Dm644 "$D/lib/meowos_session.py" "$R/usr/local/lib/meowos/meowos_session.py"
install -Dm755 "$D/shell/meowos-splash" "$R/usr/local/bin/meowos-splash"
# Debian sources Xsession.d, Arch sources xinitrc.d: the splash must start before the desktop does.
install -Dm644 "$D/xfce-session/meowos-splash.xsession" "$R/etc/X11/Xsession.d/96meowos-splash"
install -Dm755 "$D/xfce-session/meowos-splash.xsession" "$R/etc/X11/xinit/xinitrc.d/45-meowos-splash.sh"
install -Dm644 "$D/lib/meowos_tiles.py" "$R/usr/local/lib/meowos/meowos_tiles.py"
install -Dm644 "$D/lib/meowos_prefs.py" "$R/usr/local/lib/meowos/meowos_prefs.py"
install -Dm644 "$D/lib/meowos_flyout.py" "$R/usr/local/lib/meowos/meowos_flyout.py"
install -Dm644 "$D/lib/meowos_apps.py" "$R/usr/local/lib/meowos/meowos_apps.py"
install -Dm644 "$D/apps/meowos-installer.desktop" "$R/usr/share/applications/meowos-installer.desktop"
install -Dm644 "$D/lib/meowos_capture.py" "$R/usr/local/lib/meowos/meowos_capture.py"
install -Dm644 "$D/apps/meowos-capture.desktop" "$R/usr/share/applications/meowos-capture.desktop"
for f in meowos-tasks meowos-disks meowos-installer meowos-perf meowos-capture; do
    install -Dm755 "$D/apps/$f" "$R/usr/local/bin/$f"
done
for f in meowos-dock meowos-shell-run meowos-wallpaper meowos-displays meowos-power; do install -Dm755 "$D/shell/$f" "$R/usr/local/bin/$f"; done
for f in meowos-dock meowos-live; do install -Dm644 "$D/shell/$f.desktop" "$R/etc/xdg/autostart/$f.desktop"; done
install -Dm644 "$D/shell/meowos-wallpaper.desktop" "$R/usr/share/applications/meowos-wallpaper.desktop"
install -Dm644 "$D/shell/meowos-customize.desktop" "$R/usr/share/applications/meowos-customize.desktop"
cp -R "$D/wallpapers/." "$R/usr/share/backgrounds/meowos/"
rm "$R/usr/share/backgrounds/meowos/generate.py"
install -Dm644 "$SHARED/lightdm-gtk-greeter.conf" "$R/etc/lightdm/lightdm-gtk-greeter.conf"
install -Dm755 "$D/shell/meowos-settings" "$R/usr/local/bin/meowos-settings"
install -Dm644 "$D/shell/meowos-settings.desktop" "$R/usr/share/applications/meowos-settings.desktop"
install -Dm755 "$D/update/meowos-update-helper" "$R/usr/local/libexec/meowos-update-helper"
install -Dm755 "$D/update/meowos-update-notify" "$R/usr/local/bin/meowos-update-notify"
install -Dm644 "$D/update/meowos_updates.py" "$R/usr/local/lib/meowos/meowos_updates.py"
install -Dm644 "$D/update/org.meowos.update.policy" "$R/usr/share/polkit-1/actions/org.meowos.update.policy"
install -Dm755 "$D/animations/meowos-power-helper" "$R/usr/local/libexec/meowos-power-helper"
install -Dm644 "$D/animations/org.meowos.power.policy" "$R/usr/share/polkit-1/actions/org.meowos.power.policy"
install -Dm755 "$D/greeter/meowos-greeter" "$R/usr/local/bin/meowos-greeter"
install -Dm644 "$D/greeter/meowos-greeter.desktop" "$R/usr/share/xgreeters/meowos-greeter.desktop"
printf '[Seat:*]\nuser-session=xfce\ngreeter-session=meowos-greeter\n' >"$R/etc/lightdm/lightdm.conf"
in_root gtk-update-icon-cache -f -t /usr/share/icons/MeowOS-Icons
install -Dm644 "$D/apps/90_meowos.gschema.override" "$R/usr/share/glib-2.0/schemas/90_meowos.gschema.override"
install -Dm755 "$D/apps/meowos-app" "$R/usr/local/bin/meowos-app"
install -Dm644 -t "$R/usr/share/gtksourceview-4/styles" "$D"/apps/styles/*.xml
install -Dm644 -t "$R/usr/share/applications" "$D"/apps/meowos-*.desktop
bash "$SRC/system/rustyfiles/install.sh" "$R"
# It has no --version flag (it would open a window), so only check that every library resolves.
in_root sh -c '! ldd /usr/bin/rustyfiles | grep "not found"'
in_root update-desktop-database /usr/share/applications
in_root glib-compile-schemas /usr/share/glib-2.0/schemas
# Users cannot write here, so without this every app start recompiles the libraries.
in_root python3 -m compileall -q /usr/local/lib/meowos
echo meowos >"$R/etc/hostname"
meowos_browser_defaults

(cd "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml" && rm -f xfce4-panel.xml xfce4-desktop.xml xfce4-screensaver.xml)
# This image locks with light-locker, which shows our greeter. The Arch installer keeps its own locker.
sed -i 's/xfce4-screensaver-command --lock/light-locker-command -l/' "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-session.xml"

install -Dm644 -t "$R/usr/share/fonts/truetype/outfit" "$D/fonts/Outfit.ttf" "$D/fonts/OFL.txt"
in_root fc-cache -f
# picom is built here, with the Meow OS patch, against the libraries of the build host.
}

meowos_browser_defaults() {
# Chromium is the only browser: default for links, pages and the "web browser" shortcut.
for type in text/html application/xhtml+xml x-scheme-handler/http x-scheme-handler/https x-scheme-handler/about \
    x-scheme-handler/unknown; do
    echo "$type=chromium.desktop"
done | sed '1i [Default Applications]' >"$R/etc/xdg/mimeapps.list"
echo "inode/directory=rustyfiles.desktop" >>"$R/etc/xdg/mimeapps.list"
install -Dm644 "$D/apps/meowos-packages.xml" "$R/usr/share/mime/packages/meowos-packages.xml"
# Shell scripts keep opening in the editor; the installer is offered under "Open with".
for type in application/vnd.debian.binary-package application/x-alpm-package application/vnd.appimage \
    application/x-iso9660-appimage application/x-rpm application/vnd.flatpak \
    application/vnd.flatpak.ref application/vnd.snap application/x-meowos-run \
    application/java-archive application/x-java-archive application/x-compressed-tar \
    application/x-xz-compressed-tar application/x-bzip-compressed-tar application/x-bzip2-compressed-tar \
    application/x-zstd-compressed-tar application/x-tar; do
    echo "$type=meowos-installer.desktop"
done >>"$R/etc/xdg/mimeapps.list"
in_root update-mime-database /usr/share/mime
mkdir -p "$R/etc/xdg/xfce4"
echo 'WebBrowser=chromium' >"$R/etc/xdg/xfce4/helpers.rc"
# First run: the Meow OS title bar (not the browser's own) and the system light/dark theme.
prefs='{"browser":{"custom_chrome_frame":false,"theme":{"color_scheme2":0}},"extensions":{"theme":{"system_theme":1}},"distribution":{"skip_first_run_ui":true},"first_run_tabs":[]}'
for f in etc/chromium/master_preferences etc/chromium/initial_preferences usr/lib/chromium/initial_preferences; do
    install -d "$R/${f%/*}"
    echo "$prefs" >"$R/$f"
done
}

meowos_picom() {
PICOM_VER=v12.5
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$WORK/dl/picom.tar.gz" "https://codeload.github.com/yshui/picom/tar.gz/refs/tags/$PICOM_VER"
echo "627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904  $WORK/dl/picom.tar.gz" | sha256sum -c
mkdir -p "$WORK/picom" && tar -xf "$WORK/dl/picom.tar.gz" -C "$WORK/picom" --strip-components=1
patch -d "$WORK/picom" -p1 <"$SHARED/picom-shadow-strength.patch"
patch -d "$WORK/picom" -p1 <"$SHARED/picom-minimize-only.patch"
patch -d "$WORK/picom" -p1 <"$SHARED/picom-glass-vibrancy.patch"
patch -d "$WORK/picom" -p1 <"$SHARED/picom-zoom-jump.patch"
patch -d "$WORK/picom" -p1 <"$SHARED/picom-motion-blur.patch"
patch -d "$WORK/picom" -p1 <"$SHARED/picom-framelog.patch"
meson setup --buildtype=release "$WORK/picom/build" "$WORK/picom"
ninja -C "$WORK/picom/build"
install -Dm755 "$WORK/picom/build/src/picom" "$R/usr/local/bin/picom"

}

meowos_boot_theme() {
P=$R/usr/share/plymouth/themes/meowos
install -Dm644 -t "$P" "$D/boot/meowos.plymouth" "$D/boot/meowos.script" "$D"/boot/theme/*.png
install -Dm755 "$D/boot/meowos-bootlog" "$R/usr/local/libexec/meowos-bootlog"
install -Dm644 "$D/boot/meowos-bootlog.service" "$R/etc/systemd/system/meowos-bootlog.service"
in_root systemctl enable meowos-bootlog.service
}
