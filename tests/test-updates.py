from pathlib import Path
#!/usr/bin/env python3
"""Unprivileged checks for the hardware rules and the helper's argument guard."""
import os
import subprocess
import sys

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'desktop', 'update')
sys.path.insert(0, root)
sys.dont_write_bytecode = True
import meowos_updates as u  # noqa: E402

need = u.wanted([('0x8086', '0x030000', True), ('0x8086', '0x040300', True)], 'GenuineIntel', False)
assert {'intel-media-va-driver', 'firmware-sof-signed', 'intel-microcode'} <= set(need)
assert 'mesa-va-drivers' in u.wanted([('0x1002', '0x030000', True)], 'AuthenticAMD', False)
assert 'firmware-nvidia-graphics' in u.wanted([('0x10de', '0x030000', False)], '', False)
assert u.wanted([], '', False) == {}
if os.geteuid() == 0:
    helper = os.path.join(root, 'meowos-update-helper')
    for bad in (['install', 'sudo-'], ['install', '-oX=1'], ['install', './x.deb'], ['remove', 'sudo']):
        assert subprocess.run([helper, *bad], capture_output=True).returncode == 1, bad
arch = u.arch_names(u.wanted([('0x8086', '0x030000', True)], 'GenuineIntel', True), {'0x8086'})
assert {'vulkan-intel', 'intel-media-driver', 'intel-ucode', 'pipewire-audio'} <= set(arch) and None not in arch
# The image stays small: the player is downloaded by setup; the browser ships in it.
assert set(u.BASICS) == {'mpv'}
for listed in ('build/debian/packages.txt', 'build/arch/packages.txt'):
    words = [w for line in (Path(__file__).parent.parent / listed).read_text().splitlines()
             if not line.startswith('#') for w in line.split()]
    assert not set(words) & set(u.BASICS) and 'chromium' in words, listed
print('PASS update rules')
