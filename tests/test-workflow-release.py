#!/usr/bin/env python3
"""Guard the CI rule that only boot-tested, checksum-verified ISOs may be released."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
workflow = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")


def job(name):
    pattern = r"(?ms)^  " + re.escape(name) + r":\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|\Z)"
    match = re.search(pattern, workflow)
    assert match, f"missing workflow job: {name}"
    return match.group(1)


debian_boot = job("boot-debian")
assert "needs.debian.result == 'success'" in debian_boot, (
    "Debian boot test must not run when its ISO build failed"
)

release = job("release")
needs = re.search(r"(?m)^    needs: \[([^\]]+)\]$", release)
assert needs, "release job must declare its dependencies"
assert set(re.findall(r"[A-Za-z0-9_-]+", needs.group(1))) >= {
    "arch", "debian", "boot-arch", "boot-debian"
}, "release must wait for both build and matching boot jobs"

assert "needs.arch.result == 'success' && needs['boot-arch'].result == 'success'" in release, (
    "Arch ISO must be gated by the Arch boot job"
)
assert "needs.debian.result == 'success' && needs['boot-debian'].result == 'success'" in release, (
    "Debian ISO must be gated by the Debian boot job"
)
assert "sha256sum -c" in release, "release must verify each ISO checksum"
assert "Missing SHA-256 checksum" in release, "missing checksum must fail release"

print("release gate: PASS (boot-tested images only; SHA-256 verified)")
