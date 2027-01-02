#!/usr/bin/env bash
# Build meowos-desktop_<version>_all.deb: the desktop's own programs and assets, so that an installed
# PC gets Meow OS fixes through apt. Usage: build-deb.sh OUTPUT_DIR [BUILD_NUMBER]
# The files come from the same function that fills the ISO. System configuration that belongs to the
# PC (network, host name, login, browser, home skeleton) is deliberately left out.
set -euo pipefail
SRC=$(cd "$(dirname "$0")/../.." && pwd)
D=$SRC/desktop
SHARED=$SRC/build/common
out=${1:?usage: build-deb.sh OUTPUT_DIR [BUILD_NUMBER]}
version=$(<"$SRC/VERSION").${2:-0}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
R=$tmp/full WORK=$tmp/work
pkg=$tmp/pkg
in_root() { :; }     # these steps run on the PC instead, from postinst
# shellcheck source=../common/desktop.sh
source "$SHARED/desktop.sh"
mkdir -p "$R/etc" "$R/usr/share/themes" "$R/usr/share/icons" "$WORK" "$pkg/DEBIAN" "$out"
meowos_desktop_files >/dev/null

keep=(usr/local/bin usr/local/lib/meowos usr/local/libexec usr/share/meowos usr/share/backgrounds/meowos
      usr/share/themes usr/share/icons/MeowOS-Icons usr/share/fonts/truetype/outfit etc/xdg/meowos
      etc/profile.d etc/environment.d etc/xdg/xdg-desktop-portal etc/X11
      usr/share/xgreeters/meowos-greeter.desktop usr/share/glib-2.0/schemas/90_meowos.gschema.override
      usr/share/mime/packages/meowos-packages.xml)
for path in "$R"/usr/share/applications/meowos-*.desktop "$R"/etc/xdg/autostart/meowos-*.desktop \
    "$R"/usr/share/polkit-1/actions/org.meowos.*.policy; do
    keep+=("${path#"$R"/}")
done
for style in "$D"/apps/styles/*.xml; do keep+=("usr/share/gtksourceview-4/styles/${style##*/}"); done
(cd "$R" && cp -a --parents "${keep[@]}" "$pkg/")
rm -f "$pkg/usr/share/icons/MeowOS-Icons/icon-theme.cache"

# The update source travels with the package once the signing key's public half is in the repository.
key=$SRC/build/package/meowos-archive.asc
if [[ -s $key ]]; then
    install -Dm644 "$key" "$pkg/usr/share/keyrings/meowos-archive.asc"
    install -d "$pkg/etc/apt/sources.list.d"
    echo "deb [signed-by=/usr/share/keyrings/meowos-archive.asc] ${MEOWOS_REPO:-https://github.com/glayph/OS/releases/download apt/}" \
        >"$pkg/etc/apt/sources.list.d/meowos.list"
fi

# No conffiles on purpose: picom.conf and friends are program data and must follow the code.
cat >"$pkg/DEBIAN/control" <<CONTROL
Package: meowos-desktop
Version: $version
Architecture: all
Maintainer: Meow OS <noreply@users.noreply.github.com>
Depends: python3, python3-gi, python3-gi-cairo, python3-xlib, gir1.2-gtk-3.0, gir1.2-wnck-3.0
Section: x11
Priority: optional
Description: Meow OS desktop shell, apps, themes and icons
 Updates the Meow OS part of an installed system through the normal update page.
CONTROL

cat >"$pkg/DEBIAN/postinst" <<'POSTINST'
#!/bin/sh
set -e
# Each step only refreshes a cache: a missing tool must not leave the update half installed.
glib-compile-schemas /usr/share/glib-2.0/schemas || true
gtk-update-icon-cache -qf /usr/share/icons/MeowOS-Icons || true
update-mime-database /usr/share/mime || true
fc-cache -f >/dev/null || true
python3 -m compileall -q /usr/local/lib/meowos || true
POSTINST
cat >"$pkg/DEBIAN/prerm" <<'PRERM'
#!/bin/sh
set -e
rm -rf /usr/local/lib/meowos/__pycache__
PRERM
chmod 755 "$pkg/DEBIAN/postinst" "$pkg/DEBIAN/prerm"
chmod 755 "$pkg"
dpkg-deb --root-owner-group --build "$pkg" "$out/meowos-desktop_${version}_all.deb" >/dev/null
echo "$out/meowos-desktop_${version}_all.deb"
