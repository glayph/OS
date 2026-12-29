#!/usr/bin/env bash
# Run on an installed system, a few minutes after login.
set -u
free -m
zramctl 2>/dev/null
echo "Top processes by CPU and resident memory:"
ps -eo pid,comm,%cpu,rss --sort=-%cpu | head -16
echo "Top processes by proportional set size (MB):"
for d in /proc/[0-9]*; do
    k=$(awk '/^Pss:/{print $2}' "$d/smaps_rollup" 2>/dev/null)
    [[ -n $k ]] && echo "$((k / 1024)) $(cat "$d/comm" 2>/dev/null)"
done | sort -rn | head -15
samples=${MEOWOS_CPU_SAMPLES:-3}
if [[ $samples =~ ^[1-9][0-9]?$ ]]; then
    echo "CPU samples (${samples}s, one-second interval):"
    for ((i = 1; i <= samples; i++)); do
        date '+%H:%M:%S'
        ps -eo pid,comm,%cpu,rss --sort=-%cpu | head -8
        ((i == samples)) || sleep 1
    done
fi
systemd-analyze 2>/dev/null || true
