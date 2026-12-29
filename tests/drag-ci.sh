#!/usr/bin/env bash
# Drags a real window inside a freshly built root filesystem (Debian or Arch) and checks the frame
# rate. Usage: drag-ci.sh <root>. Run as root after the ISO is made: it installs Xvfb into <root>.
set -euo pipefail
R=$1
here=$(cd "$(dirname "$0")" && pwd)
cleanup() { umount -R "$R/dev" "$R/proc" "$R/sys" 2>/dev/null || true; }
trap cleanup EXIT
mount --rbind /dev "$R/dev"; mount --make-rslave "$R/dev"
mount -t proc proc "$R/proc"; mount -t sysfs sys "$R/sys"
rm -f "$R/etc/resolv.conf"; cp /etc/resolv.conf "$R/etc/resolv.conf"
chmod 1777 "$R/tmp"
if [[ -x $R/usr/bin/apt-get ]]; then
    chroot "$R" sh -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq xvfb' >/tmp/drag-deps.log
else
    # The image ships without signing keys, and a chroot is not a mount point pacman can measure.
    chroot "$R" sh -c 'pacman-key --init && pacman-key --populate archlinux' >/tmp/drag-deps.log
    sed '/^CheckSpace/d' "$R/etc/pacman.conf" >"$R/tmp/pacman.conf"
    chroot "$R" pacman --config /tmp/pacman.conf -Sy --noconfirm --needed xorg-server-xvfb >>/tmp/drag-deps.log
fi
install -m644 "$here/drag-bench.py" "$R/tmp/drag-bench.py"
cat >"$R/tmp/drag-inside.sh" <<'EOT'
export HOME=$(mktemp -d) LANG=C.UTF-8 DISPLAY=:7
Xvfb :7 -screen 0 1280x720x24 >/dev/null 2>&1 &
sleep 2
xfwm4 >/dev/null 2>&1 &
sleep 2
meowos-dock >/dev/null 2>&1 &
sleep 2
xfce4-terminal --disable-server >/dev/null 2>&1 &
sleep 3
for mode in balanced smooth; do
    meowos-profile $mode >/dev/null 2>&1
    sleep 3
    echo "$mode $(python3 /tmp/drag-bench.py 6)"
done
rustyfiles "$HOME" >/tmp/rustyfiles.log 2>&1 &
sleep 8
if wmctrl -lx | grep -q com.rustyfiles.linux; then echo "files ok"; else echo "rustyfiles error: no window"; tail -5 /tmp/rustyfiles.log; fi
pkill -x rustyfiles; pkill -x meowos-dock; pkill -x picom; kill %4 %3 %2 %1 2>/dev/null
EOT
timeout 120 chroot "$R" dbus-run-session -- bash /tmp/drag-inside.sh | tee /tmp/drag.txt || true
# Software rendering on a CI machine: well below a real PC, far above the 15 fps of the old fault.
grep -qx 'files ok' /tmp/drag.txt || { echo "rustyfiles did not open a window" >&2; exit 1; }
awk '/fps=/ {
    n++
    for (i = 1; i <= NF; i++) {
        if ($i ~ /^fps=/) { split($i, a, "="); if (a[2] + 0 < 35) slow = 1 }
        if ($i ~ /^p95_gap_ms=/) { split($i, a, "="); if (a[2] + 0 > 35) jank = 1 }
        if ($i ~ /^worst_ms=/) { split($i, a, "="); if (a[2] + 0 > 120) stall = 1 }
    }
}
END {
    if (slow) print "FAIL: fps < 35" > "/dev/stderr"
    if (jank) print "FAIL: p95_gap_ms > 35" > "/dev/stderr"
    if (stall) print "FAIL: worst_ms > 120" > "/dev/stderr"
    exit !(n == 2 && !slow && !jank && !stall)
}' /tmp/drag.txt
