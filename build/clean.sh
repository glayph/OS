#!/usr/bin/env bash
# Remove build products. Refuses while anything is still mounted under work/.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
if grep -q "^$ROOT/work" <<<"$(findmnt -rno TARGET)"; then echo "Unmount $ROOT/work first." >&2; exit 1; fi
rm -rf "$ROOT/work" "$ROOT/out"
