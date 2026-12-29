#!/usr/bin/env bash
# Meow OS installer.
set -Euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SRC=$(dirname "$HERE")
# shellcheck source=installer/common.sh
source "$HERE/common.sh"
# shellcheck source=installer/partition.sh
source "$HERE/partition.sh"
# shellcheck source=installer/install-desktop.sh
source "$HERE/install-desktop.sh"
# shellcheck source=installer/configure-system.sh
source "$HERE/configure-system.sh"

usage() {
    cat <<'EOT'
Usage: meowos-install [options]
  --dry-run        print every action, change nothing
  --disk DEV       target disk
  --fs auto|ext4|btrfs   (auto: btrfs+zstd below 16 GiB, else ext4)
  --keep-docs      keep man pages and translations
  --firmware BIOS|uefi   override detection (dry-run only)
  --unattended     no prompts; test VMs only, needs --disk
  --test-probe     install a one-shot first-boot measurement (testing)
EOT
}

cleanup() {
    local rc=$?
    if ((!DRY_RUN)) && mountpoint -q "$TARGET"; then umount -R "$TARGET" || true; fi
    if ((rc)); then
        if ((DRY_RUN)); then
            log "dry-run did not finish (exit $rc)."
        else
            log "installation did not finish (exit $rc). Log: $LOG. It is safe to run again."
        fi
    fi
    if ((DRY_RUN)) && [[ -n ${LOG:-} ]]; then rm -f "$LOG"; fi
}

main() {
    local disk='' fs=auto trim=1 unattended=0 probe=0 mode='' user password password2
    while (($#)); do
        case $1 in
            --dry-run) DRY_RUN=1 ;;
            --disk) [[ $# -ge 2 ]] || { usage; die "missing argument for $1"; }; disk=$2; shift ;;
            --fs) [[ $# -ge 2 ]] || { usage; die "missing argument for $1"; }; fs=$2; shift ;;
            --keep-docs) trim=0 ;;
            --firmware) [[ $# -ge 2 ]] || { usage; die "missing argument for $1"; }; mode=${2,,}; shift ;;
            --unattended) unattended=1 ;;
            --test-probe) probe=1 ;;
            -h | --help) usage; return 0 ;;
            *) usage; die "unknown option $1" ;;
        esac
        shift
    done
    ((DRY_RUN)) && LOG=$(mktemp)
    [[ $fs =~ ^(auto|ext4|btrfs)$ ]] || die "bad --fs"
    ((DRY_RUN || EUID == 0)) || die "run as root"
    if [[ -z $mode ]] || ((!DRY_RUN)); then
        if [[ -d /sys/firmware/efi ]]; then mode=uefi; else mode=bios; fi
    fi
    if ((unattended && !DRY_RUN)); then
        systemd-detect-virt --quiet --vm || die "--unattended is refused outside a virtual machine"
        [[ -n $disk ]] || die "--unattended needs --disk"
    fi
    trap cleanup EXIT
    trap 'exit 130' INT TERM

    if ((!DRY_RUN)); then
        ping -c1 -W5 archlinux.org >/dev/null 2>&1 || curl -sfI -m 10 https://archlinux.org >/dev/null \
            || die "no internet connection. Run nmtui, then retry"
        retry run pacman -Sy --noconfirm archlinux-keyring || die "cannot reach package mirrors"
    fi

    if [[ -z $disk ]]; then
        echo "Available disks:"; list_disks
        read -r -p "Target disk (for example /dev/sda): " disk
    fi
    if ((!DRY_RUN)); then check_disk "$disk"; fi
    if [[ $fs == auto ]]; then
        fs=ext4
        if ((!DRY_RUN)) && (($(blockdev --getsize64 "$disk") < 16 * 1024 ** 3)); then fs=btrfs; fi
    fi

    if ((unattended || DRY_RUN)); then
        user=tester password=meowos-test
    else
        read -r -p "User name: " user
        [[ $user =~ ^[a-z_][a-z0-9_-]{0,30}$ && $user != root ]] || die "invalid user name"
        read -rs -p "Password: " password; echo
        read -rs -p "Repeat password: " password2; echo
        [[ -n $password && $password == "$password2" ]] || die "passwords are empty or differ"
        read -r -p "Time zone [UTC]: " TIMEZONE
        TIMEZONE=${TIMEZONE:-UTC}
        [[ -e /usr/share/zoneinfo/$TIMEZONE ]] || die "unknown time zone"
    fi

    log "firmware=$mode disk=$disk fs=$fs"
    if ((!unattended && !DRY_RUN)); then confirm_erase "$disk"; fi
    partition_disk "$disk" "$mode"
    format_and_mount "$disk" "$mode" "$fs"
    install_packages "$trim"
    configure_system "$disk" "$mode" "$user" "$password"
    if ((probe)); then
        run install -Dm755 "$SRC/system/optimization/probe.sh" "$TARGET/usr/local/bin/meowos-probe"
        run install -Dm644 "$SRC/system/optimization/probe.service" "$TARGET/etc/systemd/system/meowos-probe.service"
        run systemctl --root="$TARGET" enable meowos-probe.service
        write_file "$TARGET/etc/systemd/system/getty@tty1.service.d/test-autologin.conf" <<<$'[Service]\nExecStart=\nExecStart=-/sbin/agetty --autologin tester --noclear - $TERM'
    fi
    if ((!DRY_RUN)); then
        cp "$LOG" "$TARGET/var/log/meowos-install.log"
        sync
    fi
    log "done. Remove the USB drive and reboot."
}

main "$@"
