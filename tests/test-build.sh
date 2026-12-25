#!/usr/bin/env bash
# Static and unit checks. Runs on any Linux; no root needed.
set -u
cd "$(dirname "$0")/.." || exit 1
fail=0
ok() { echo "PASS  $1"; }
bad() { echo "FAIL  $1"; fail=1; }
check() { local n=$1; shift; if "$@" >/tmp/check.out 2>&1; then ok "$n"; else bad "$n"; sed 's/^/      /' /tmp/check.out | head -20
         # In GitHub Actions, put the reason in an annotation as well.
         [[ -z ${GITHUB_ACTIONS:-} ]] || echo "::error::$n: $(tail -8 /tmp/check.out | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')"; fi; }

mapfile -t scripts < <(grep -rlE '^#!/usr/bin/env bash' build installer desktop system tests iso)
for f in "${scripts[@]}" system/boot/startx.sh iso/airootfs/root/.bash_profile; do check "bash -n $f" bash -n "$f"; done
if command -v shellcheck >/dev/null; then
    check "shellcheck (${#scripts[@]} scripts)" shellcheck -x -S warning "${scripts[@]}"
else echo "SKIP  shellcheck not installed"; fi
for f in desktop/xfce/xfconf/xfce-perchannel-xml/*.xml desktop/wallpapers/*.svg; do check "xml $f" xmllint --noout "$f"; done
check "xpm decorations present" test -s desktop/themes/MeowOS-Dark/xfwm4/close-active.xpm

# shellcheck source=installer/common.sh
source installer/common.sh
# shellcheck source=installer/partition.sh
source installer/partition.sh
check "partition names" test "$(part_path /dev/sda 2) $(part_path /dev/nvme0n1 2)" = "/dev/sda2 /dev/nvme0n1p2"
if command -v sfdisk >/dev/null; then
    for mode in bios uefi; do
        img=$(mktemp); truncate -s 4G "$img"
        if partition_layout $mode | sfdisk -q "$img" >/dev/null 2>&1 && [[ $(sfdisk -d "$img" | grep -c 'start=') == 2 ]]; then
            ok "$mode partition table on a disk image"
        else bad "$mode partition table"; fi
        rm -f "$img"
    done
fi
for mode in bios uefi; do
    out=$(installer/install.sh --dry-run --disk /dev/fake --firmware $mode 2>&1)
    if [[ $? == 0 && $out == *"DRY-RUN: pacstrap"* && $out == *"done."* ]]; then ok "installer dry run ($mode)"; else bad "installer dry run ($mode)"; echo "$out" | tail -5; fi
done

check "boot microcode/initramfs contract" python3 tests/test-boot.py
check "hybrid material/theme and Qt contract" python3 tests/test-surface-styles.py
check "window motion / Dock-target contract" python3 tests/test-window-motion.py
check "Snap Assist edge geometry" python3 tests/test-snap-assist.py

if command -v pacman >/dev/null; then
    # shellcheck source=installer/install-desktop.sh
    source installer/install-desktop.sh
    mapfile -t pk < <(grep -hv '^#' iso/packages.x86_64 build/arch/packages.txt | tr -s ' ' '\n' | grep .; printf '%s\n' "${BASE_PKGS[@]}" "${DESKTOP_PKGS[@]}" grub intel-ucode amd-ucode linux-firmware-{amdgpu,radeon,nvidia})
    check "all package names resolve in Arch repositories" pacman -Sp --print-format '%n' "${pk[@]}"
else echo "SKIP  package names (no pacman on this host)"; fi
exit $fail
