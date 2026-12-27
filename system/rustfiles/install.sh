#!/usr/bin/env bash
# Install RustFiles, the Meow OS file manager, into a target root. Usage: install.sh TARGET_ROOT
# Upstream ships an x86_64 binary only. It is pinned by version and checksum.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
R=${1?usage: install.sh TARGET_ROOT}
VER=v0.3.9
SHA=947b83c85f6366ef3359d928c70b9d709446e17b47a05bc19739fc8fca5bdbc7

[[ $(uname -m) == x86_64 ]] || { echo "RustFiles has no build for $(uname -m)." >&2; exit 1; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 5 --retry-all-errors --retry-delay 5 -o "$tmp/rf.tar.gz" \
    "https://github.com/Lexsah/RustFiles/releases/download/$VER/rustfiles-linux-x86_64.tar.gz"
echo "$SHA  $tmp/rf.tar.gz" | sha256sum -c
tar -xzf "$tmp/rf.tar.gz" -C "$tmp" rustfiles/rustfiles
# The release asks for glibc 2.43; Debian 13 has 2.41. Arch is new enough either way.
if command -v python3 >/dev/null; then python3 "$HERE/glibc-compat.py" "$tmp/rustfiles/rustfiles"; fi
install -Dm755 "$tmp/rustfiles/rustfiles" "$R/usr/local/bin/rustfiles"
install -Dm644 "$HERE/rustfiles.desktop" "$R/usr/share/applications/rustfiles.desktop"
