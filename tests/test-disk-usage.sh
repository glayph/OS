#!/usr/bin/env bash
# On an installed system: real usage. On an Arch build host with --estimate:
# sum of installed sizes of the whole dependency closure (before NoExtract trimming).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
if [[ ${1:-} == --estimate ]]; then
    # shellcheck source=installer/install-desktop.sh
    source "$ROOT/installer/install-desktop.sh"
    mapfile -t all < <(for p in "${BASE_PKGS[@]}" "${DESKTOP_PKGS[@]}"; do pactree -slu "$p"; done | sort -u)
    LC_ALL=C pacman -Si "${all[@]}" | awk '
        /^Name/{n=$3} /^Installed Size/{v=$4; if($5=="KiB")v/=1024; if($5=="GiB")v*=1024; if($5=="B")v/=1048576; s[n]=v}
        END{for(i in s){t+=s[i]; printf "%8.1f MiB  %s\n", s[i], i} printf "%8.1f MiB  TOTAL\n", t}' | sort -rn | head -30
else
    df -h / /boot
    du -shx /boot /var/cache /var/log /tmp 2>/dev/null
    pacman -Q | wc -l
fi
