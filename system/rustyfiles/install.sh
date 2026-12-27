#!/usr/bin/env bash
# Install rustyfiles, the only Meow OS file manager, into a target root. Usage: install.sh TARGET_ROOT
# Upstream: https://github.com/gelenmedya/rustyfiles (MIT, Linux port is beta). Pinned by version and checksum.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
R=${1?usage: install.sh TARGET_ROOT}
VER=v1.3.4
case $(uname -m) in
    x86_64) ARCH=x86_64 SHA=81121eb6a46a3678a572b990a1f331434a704a684482efd9f672078a3b029ec0 ;;
    aarch64) ARCH=aarch64 SHA=b69e990ce0c93455231223da0b3b1ff17807bcf437a931c4222b5f68078d3fc2 ;;
    *) echo "rustyfiles has no build for $(uname -m)." >&2; exit 1 ;;
esac
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$tmp/rf.deb" \
    "https://github.com/gelenmedya/rustyfiles/releases/download/$VER/rustyfiles-linux-$ARCH.deb"
echo "$SHA  $tmp/rf.deb" | sha256sum -c
# A .deb is an "ar" archive; unpack it here so the same script works on Arch, which has no dpkg.
python3 - "$tmp/rf.deb" "$tmp" <<'PY'
import sys
data = open(sys.argv[1], 'rb').read()
assert data[:8] == b'!<arch>\n', 'not a .deb'
at = 8
while at + 60 <= len(data):
    name = data[at:at + 16].decode().strip().rstrip('/')
    size = int(data[at + 48:at + 58])
    if name.startswith('data.tar'):
        open(f'{sys.argv[2]}/data.tar.xz', 'wb').write(data[at + 60:at + 60 + size])
    at += 60 + size + size % 2
PY
mkdir "$tmp/root" && tar -xJf "$tmp/data.tar.xz" -C "$tmp/root"
u=$tmp/root/usr
install -Dm755 "$u/bin/rustyfiles" "$R/usr/bin/rustyfiles"
install -Dm644 "$u/share/icons/hicolor/scalable/apps/rustyfiles.svg" "$R/usr/share/icons/hicolor/scalable/apps/rustyfiles.svg"
install -Dm644 "$u/share/icons/hicolor/256x256/apps/rustyfiles.png" "$R/usr/share/icons/hicolor/256x256/apps/rustyfiles.png"
install -Dm644 "$u/share/doc/rustyfiles/copyright" "$R/usr/share/doc/rustyfiles/copyright"
install -Dm644 "$HERE/rustyfiles.desktop" "$R/usr/share/applications/rustyfiles.desktop"
