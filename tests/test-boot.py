#!/usr/bin/env python3
"""Source-level boot contract checks for BIOS/UEFI live and installed images."""
from pathlib import Path
import re
ROOT = Path(__file__).resolve().parents[1]
arch_live = (ROOT / 'build/arch/build-arch.sh').read_text(encoding='utf-8')
arch_iso = (ROOT / 'iso/airootfs/etc/mkinitcpio.conf.d/archiso.conf').read_text(encoding='utf-8')
arch_packages = (ROOT / 'build/arch/packages.txt').read_text(encoding='utf-8')
installer_packages = (ROOT / 'installer/install-desktop.sh').read_text(encoding='utf-8')
iso_packages = (ROOT / 'iso/packages.x86_64').read_text(encoding='utf-8')
ubuntu_packages = (ROOT / 'build/ubuntu/packages-amd64.txt').read_text(encoding='utf-8')
manual_installer = (ROOT / 'installer/configure-system.sh').read_text(encoding='utf-8')
noextract = (ROOT / 'system/optimization/noextract.conf').read_text(encoding='utf-8')
assert 'microcode' in re.search(r'HOOKS=\(([^)]*)\)', arch_live).group(1)
assert 'COMPRESSION="zstd"' in arch_live and 'COMPRESSION_OPTIONS=(-6)' in arch_live
assert 'microcode' in arch_iso.split('HOOKS=(', 1)[1].split(')', 1)[0]
assert 'COMPRESSION="zstd"' in arch_iso
assert 'intel-ucode' in arch_packages and 'amd-ucode' in arch_packages
assert 'intel-ucode' in iso_packages and 'amd-ucode' in iso_packages
assert 'intel-microcode' in ubuntu_packages and 'amd64-microcode' in ubuntu_packages
assert 'intel-ucode' in installer_packages and 'amd-ucode' in installer_packages
assert 'mkinitcpio -P' in manual_installer
assert 'usr/include/*' not in noextract
print('boot microcode, initramfs compression and package compatibility: PASS')
