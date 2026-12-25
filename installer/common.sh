#!/usr/bin/env bash
# Shared helpers. Sourced by install.sh.
LOG=${LOG:-/var/log/glayphos-install.log}
DRY_RUN=${DRY_RUN:-0}
TARGET=${TARGET:-/mnt}

log() { printf '[%s] %s\n' "$(date +%T)" "$*" | tee -a "$LOG" >&2; }
die() { log "ERROR: $*"; exit 1; }
# Every state-changing command goes through run, so --dry-run is complete.
run() {
    if ((DRY_RUN)); then printf 'DRY-RUN: %s\n' "$*"; else log "+ $*"; "$@" 2>&1 | tee -a "$LOG"; return "${PIPESTATUS[0]}"; fi
}
# write_file PATH, content on stdin
write_file() {
    if ((DRY_RUN)); then echo "DRY-RUN: write $1"; cat >/dev/null; else mkdir -p "$(dirname "$1")" && cat >"$1"; fi
}
part_path() { if [[ $1 =~ [0-9]$ ]]; then echo "${1}p$2"; else echo "$1$2"; fi; }
ram_mb() { awk '/MemTotal/{print int($2/1024)}' /proc/meminfo; }
retry() {
    local n
    for n in 1 2 3; do "$@" && return 0; log "attempt $n failed: $*"; sleep $((n * 5)); done
    return 1
}
