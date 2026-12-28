from pathlib import Path
#!/usr/bin/env python3
"""Unprivileged checks for the hardware rules and the helper's argument guard."""
import fcntl
import os
import subprocess
import sys
import tempfile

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
# A failed query is not the same as "nothing to update".
real_query = u.query
u.query = lambda *_: (100, '')
u.ARCH = False
assert u.upgrades() is None
u.query = lambda *_: (0, 'Inst vim [1] (2 Debian:13 [amd64])\n')
assert u.upgrades() == [('vim', '2')]
u.query = real_query

# The page can tell that a helper started elsewhere is still working.
with tempfile.NamedTemporaryFile() as lock:
    u.LOCK = lock.name
    assert not u.running()
    fcntl.flock(lock, fcntl.LOCK_EX)
    assert u.running()

# Closing Settings must not stop an installation half way.
with tempfile.TemporaryDirectory() as folder:
    marker = os.path.join(folder, 'finished')
    child = ("import runpy; g = runpy.run_path(%r, run_name='x'); "
             "g['stream'](['sh', '-c', 'for i in 1 2 3 4; do echo $i; sleep 0.2; done; touch %s'])"
             % (os.path.join(root, 'meowos-update-helper'), marker))
    helper_process = subprocess.Popen([sys.executable, '-c', child], stdout=subprocess.PIPE)
    helper_process.stdout.readline()
    helper_process.stdout.close()           # the window goes away
    assert helper_process.wait(timeout=30) == 0 and os.path.exists(marker)
print('PASS update rules')
