# Size budget

**Nothing below is measured.** These are engineering estimates to be replaced with output from `verify.sh` and the tests.

| Item | Target | Estimate |
|---|---|---|
| ISO, default (with Wi-Fi firmware) | < 500 MB | 450-700 MB, may miss |
| ISO, `--slim` | < 500 MB | 300-450 MB |
| Installed, ext4 | < 1 GB | 1.8-3 GB, miss expected |
| Installed, btrfs zstd | < 1 GB | 1-1.8 GB |
| 512 MB stretch | 512 MB | not realistic |

Why 1 GB is hard: the kernel and its modules, glibc and base, Mesa with LLVM (pulled in by Xorg), GTK and firmware are all required. 300 MB for the ISO is unlikely with a stock kernel and Wi-Fi firmware.

Savings applied: vendor-specific firmware, one initramfs, pacman `NoExtract` for docs and non-English locales (`--keep-docs` disables), emptied package cache, 16 MB journal cap, Adwaita icons only (already a GTK dependency).

To measure: `tests/test-disk-usage.sh` on the installed system (root, boot, cache, logs, free space).
