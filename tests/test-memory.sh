#!/usr/bin/env bash
# Run on an installed system, a few minutes after login.
set -u
free -m
zramctl 2>/dev/null
echo "Top processes by proportional set size (MB):"
for d in /proc/[0-9]*; do
    k=$(awk '/^Pss:/{print $2}' "$d/smaps_rollup" 2>/dev/null)
    [[ -n $k ]] && echo "$((k / 1024)) $(cat "$d/comm" 2>/dev/null)"
done | sort -rn | head -15
systemd-analyze 2>/dev/null
