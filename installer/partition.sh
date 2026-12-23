#!/usr/bin/env bash
# Disk selection checks, partitioning and formatting. Sourced by install.sh.

live_disk() {
    local src parent
    src=$(findmnt -no SOURCE /run/archiso/bootmnt 2>/dev/null) || return 0
    parent=$(lsblk -no PKNAME "$src" 2>/dev/null | head -n1)
    echo "/dev/${parent:-${src#/dev/}}"
}

list_disks() {
    local live; live=$(live_disk)
    lsblk -dpno NAME,SIZE,TYPE,MODEL | awk -v live="$live" '$3=="disk" && $1!=live && $1!~/zram|loop/'
}

check_disk() {
    local disk=$1 bytes
    [[ -b $disk ]] || die "$disk is not a block device"
    [[ $(lsblk -dno TYPE "$disk") == disk ]] || die "$disk is not a whole disk"
    [[ $disk != "$(live_disk)" ]] || die "$disk is the installation medium"
    if lsblk -nro MOUNTPOINTS "$disk" | grep -q .; then die "$disk has mounted partitions"; fi
    bytes=$(blockdev --getsize64 "$disk")
    ((bytes >= 3 * 1024 * 1024 * 1024)) || die "$disk is smaller than 3 GiB"
}

confirm_erase() {
    local disk=$1 answer
    echo
    echo "ALL DATA ON $disk WILL BE DESTROYED. Current contents:"
    lsblk -o NAME,SIZE,FSTYPE,LABEL,PARTTYPENAME "$disk"
    echo "Dual boot is not supported. To keep an existing system, stop now."
    read -r -p "Type 'ERASE $disk' to continue: " answer
    [[ $answer == "ERASE $disk" ]] || die "not confirmed; nothing was changed"
}

# Print the sfdisk script for the firmware type.
partition_layout() {
    if [[ $1 == uefi ]]; then
        printf 'label: gpt\n,256MiB,U\n,,L\n'
    else
        printf 'label: gpt\n,1MiB,21686148-6449-6E6F-744E-656564454649\n,,L\n'
    fi
}

partition_disk() {
    local disk=$1 mode=$2
    if ((DRY_RUN)); then
        echo "DRY-RUN: sfdisk $disk <<"; partition_layout "$mode"
    else
        run wipefs -af "$disk" || die "wipefs failed"
        partition_layout "$mode" | sfdisk --wipe-partitions always "$disk" >>"$LOG" 2>&1 || die "partitioning failed"
        partprobe "$disk" 2>/dev/null || true
        udevadm settle
    fi
}

format_and_mount() {
    local disk=$1 mode=$2 fs=$3 root opts=noatime
    root=$(part_path "$disk" 2)
    if [[ $fs == btrfs ]]; then
        run mkfs.btrfs -f -L customos "$root" || die "mkfs failed"
        opts=noatime,compress-force=zstd:3
    else
        run mkfs.ext4 -F -m 1 -L customos "$root" || die "mkfs failed"
    fi
    run mount -o "$opts" "$root" "$TARGET" || die "mount failed"
    if [[ $mode == uefi ]]; then
        run mkfs.fat -F 32 -n ESP "$(part_path "$disk" 1)" || die "mkfs ESP failed"
        run mkdir -p "$TARGET/boot"
        run mount -o umask=0077 "$(part_path "$disk" 1)" "$TARGET/boot" || die "mount ESP failed"
    fi
}
