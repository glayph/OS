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

mapfile -t scripts < <(grep -rlE '^#!/usr/bin/env bash|^#!/bin/bash' build installer desktop system tests iso)
for f in "${scripts[@]}" system/boot/startx.sh iso/airootfs/root/.bash_profile; do check "bash -n $f" bash -n "$f"; done
if command -v shellcheck >/dev/null; then
    check "shellcheck (${#scripts[@]} scripts)" shellcheck -x -S warning "${scripts[@]}"
else echo "SKIP  shellcheck not installed"; fi
if command -v xmllint >/dev/null; then
    for f in desktop/xfce/xfconf/xfce-perchannel-xml/*.xml desktop/wallpapers/*.svg; do check "xml $f" xmllint --noout "$f"; done
else
    check "XML/SVG well-formedness (Python fallback)" python3 tests/test-xml.py
fi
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
check "greeter uses only GTK 3 accessibility calls" bash -c '! grep -q "\.set_accessible_name(" desktop/greeter/meowos-greeter'
check "hybrid material/theme and Qt contract" python3 tests/test-surface-styles.py
check "WCAG contrast and shared theme tokens" python3 tests/test-meowos-colors.py
check "Light/Dark material theme generation" python3 tests/test-theme-generation.py
check "motion engine (timing, interruption, degradation, teardown)" python3 tests/test-motion-core.py
if python3 -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
    check "desktop slide, low effects and icon frames" python3 tests/test-motion-shell.py
else echo "SKIP  motion shell features (PyGObject missing)"; fi
if command -v xvfb-run >/dev/null && python3 -c 'import gi, cairo; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
    check "motion GTK driver (stall, teardown, resize)" timeout 60s xvfb-run -a python3 tests/test-motion-gtk.py
else echo "SKIP  motion GTK driver (xvfb-run or PyGObject missing)"; fi
check "window motion / Dock-target contract" python3 tests/test-window-motion.py
check "Snap Assist edge geometry" python3 tests/test-snap-assist.py
check "held-back updates are reported" python3 tests/test-updates-held.py
check "Flatpak updates" python3 tests/test-updates-flatpak.py
check "multi-monitor bars and struts" python3 tests/test-multi-monitor.py
check "display layout planning" python3 tests/test-displays.py
check "power helper contract" python3 tests/test-power-helper.py
check "Wi-Fi parsing and connection contracts" python3 tests/test-wifi.py
check "responsive window layout" python3 tests/test-layout.py
check "preferences, calendar grid and profiles" python3 tests/test-prefs.py
check "control center tile layout" python3 tests/test-tiles.py
check "login hand-over" python3 tests/test-session.py
check "power modes" python3 tests/test-power.py
check "performance tool" python3 tests/test-perf-tool.py
check "lock screen look" python3 tests/test-lock-look.py
check "app manager" python3 tests/test-apps.py
check "screenshot and screen recording" python3 tests/test-capture.py
check "control center vector sliders" python3 tests/test-sliders.py
check "high-cardinality UI performance and responsive contracts" python3 tests/test-ui-performance.py
check "frosted glass contract" python3 tests/test-glass.py
check "button reactions contract" python3 tests/test-reactions.py
check "light and dark contract" python3 tests/test-light-dark.py
check "right-click menu contract" python3 tests/test-context-menu.py
if command -v xvfb-run >/dev/null && python3 -c 'import Xlib' >/dev/null 2>&1; then
    check "batched X11 Dock target publishing (64 windows)" timeout 20s xvfb-run -a python3 tests/test-x11-publisher.py
else echo "SKIP  X11 property benchmark (xvfb-run or python-xlib missing)"; fi

if command -v pacman >/dev/null; then
    # shellcheck source=installer/install-desktop.sh
    source installer/install-desktop.sh
    mapfile -t pk < <(grep -hv '^#' iso/packages.x86_64 build/arch/packages.txt | tr -s ' ' '\n' | grep .; printf '%s\n' "${BASE_PKGS[@]}" "${DESKTOP_PKGS[@]}" grub intel-ucode amd-ucode linux-firmware-{amdgpu,radeon,nvidia})
    check "all package names resolve in Arch repositories" pacman -Sp --print-format '%n' "${pk[@]}"
else echo "SKIP  package names (no pacman on this host)"; fi
check "release requires a passing QEMU job and valid ISO checksums" python3 tests/test-workflow-release.py
check "Settings responsiveness and recovery contracts" python3 tests/test-settings-performance.py
check "P3 performance, CSS hygiene, compositor, and contrast gates" python3 tests/test-perf-gates.py
exit $fail
