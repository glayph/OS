#!/usr/bin/env bash
# The GlayphOS desktop itself, shared by the Ubuntu and Arch images so that only the base differs.
# Sourced by the build scripts, which set SRC, D, R, WORK, HERE_UBUNTU and in_root().

glayphos_session_defaults() {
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
if [[ -f $R/etc/xdg/autostart/blueman.desktop ]]; then
    sed -i 's|^Exec=.*|Exec=sh -c "ls /sys/class/bluetooth/hci* >/dev/null 2>\&1 \&\& exec blueman-applet"|' "$R/etc/xdg/autostart/blueman.desktop"
fi

# Without its firmware nouveau can leave NVIDIA cards with a black screen: stay on the
# firmware framebuffer until Update & Security has installed it.
cat >"$R/etc/modprobe.d/glayphos-nouveau.conf" <<'CONF'
install nouveau if [ -d /lib/firmware/nvidia/tu102 ]; then /sbin/modprobe --ignore-install nouveau $CMDLINE_OPTS; fi
CONF

# Without its firmware nouveau can leave NVIDIA cards with a black screen: stay on the
# firmware framebuffer until Update & Security has installed it.
cat >"$R/etc/modprobe.d/glayphos-nouveau.conf" <<'CONF'
install nouveau if [ -d /lib/firmware/nvidia/tu102 ]; then /sbin/modprobe --ignore-install nouveau $CMDLINE_OPTS; fi
CONF
}

glayphos_desktop_files() {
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
install -Dm644 "$HERE_UBUNTU/lightdm-gtk-greeter.conf" "$R/etc/lightdm/lightdm-gtk-greeter.conf"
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
echo glayphos >"$R/etc/hostname"

(cd "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml" && rm -f xfce4-panel.xml xfce4-desktop.xml xfce4-screensaver.xml)
# This image locks with light-locker, which shows our greeter. The Arch installer keeps its own locker.
sed -i 's/xfce4-screensaver-command --lock/light-locker-command -l/' "$R/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-session.xml"

install -Dm644 -t "$R/usr/share/fonts/truetype/outfit" "$D/fonts/Outfit.ttf" "$D/fonts/OFL.txt"
in_root fc-cache -f
# picom 12 (noble ships 10.2, which has no animations). Built on the noble host.
}

glayphos_picom() {
PICOM_VER=v12.5
curl -sfL -o "$WORK/dl/picom.tar.gz" "https://codeload.github.com/yshui/picom/tar.gz/refs/tags/$PICOM_VER"
echo "627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904  $WORK/dl/picom.tar.gz" | sha256sum -c
mkdir -p "$WORK/picom" && tar -xf "$WORK/dl/picom.tar.gz" -C "$WORK/picom" --strip-components=1
patch -d "$WORK/picom" -p1 <"$HERE_UBUNTU/picom-shadow-strength.patch"
meson setup --buildtype=release "$WORK/picom/build" "$WORK/picom"
ninja -C "$WORK/picom/build"
install -Dm755 "$WORK/picom/build/src/picom" "$R/usr/local/bin/picom"

}

glayphos_boot_theme() {
P=$R/usr/share/plymouth/themes/glayphos
install -Dm644 -t "$P" "$D/boot/glayphos.plymouth" "$D/boot/glayphos.script" "$D"/boot/theme/*.png
install -Dm755 "$D/boot/glayphos-bootlog" "$R/usr/local/libexec/glayphos-bootlog"
install -Dm644 "$D/boot/glayphos-bootlog.service" "$R/etc/systemd/system/glayphos-bootlog.service"
in_root systemctl enable glayphos-bootlog.service
}
