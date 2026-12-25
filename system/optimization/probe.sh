#!/usr/bin/env bash
# Test-only: start a session, let it settle, report real numbers on the serial console.
if [[ -w /dev/ttyS0 ]]; then
    exec >/dev/ttyS0 2>&1
fi
# tty1 autologs in the test user, so XFCE starts exactly as it does for a real login.
sleep "${1:-180}"
echo "PROBE-BEGIN"
free -m
df -B1 / /boot
du -sxb /var/log /var/cache /tmp 2>/dev/null
systemd-analyze
echo "enabled_units=$(systemctl list-unit-files --state=enabled --no-legend | wc -l)"
echo "processes=$(ps --ppid 2 -p 2 --deselect --no-headers | wc -l)"
for p in xfwm4 xfce4-panel xfdesktop; do pgrep -x "$p" >/dev/null && echo "$p=ok" || echo "$p=MISSING"; done
top -bn2 -d5 | grep 'Cpu(s)' | tail -1
ps -eo rss,comm --sort=-rss | head -15
echo "PROBE-END"
if grep -qw 'meowos\.probe=1' /proc/cmdline 2>/dev/null; then
    systemctl poweroff
fi
