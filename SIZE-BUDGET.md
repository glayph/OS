<a id="top"></a>

<p align="center"><img src="docs/assets/size.svg" alt="Size budget" width="100%"/></p>

<p align="center"><a href="README.md"><b>🏠 Home</b></a> · <a href="ARCHITECTURE.md"><b>🏗️ Architecture</b></a> · <a href="BUILD.md"><b>🔨 Build</b></a> · <a href="INSTALL.md"><b>💿 Install</b></a> · <a href="HARDWARE-COMPATIBILITY.md"><b>🖥️ Hardware</b></a> · <a href="PERFORMANCE.md"><b>⚡ Performance</b></a> · <a href="SIZE-BUDGET.md"><b>📦 Size</b></a> · <a href="TROUBLESHOOTING.md"><b>🩺 Troubleshooting</b></a></p>

# 📦 Size budget

> [!NOTE]
> **Nothing below is measured.** These are engineering estimates to be replaced with output from `verify.sh` and the tests.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🎯 Targets and estimates

| Item | Target | Estimate |
|---|---|---|
| ISO, default (with Wi-Fi firmware) | < 500 MB | 450-700 MB, may miss |
| ISO, `--slim` | < 500 MB | 300-450 MB |
| Installed, ext4 | < 1 GB | 1.8-3 GB, miss expected |
| Installed, btrfs zstd | < 1 GB | 1-1.8 GB |
| 512 MB stretch | 512 MB | not realistic |

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 🧩 Why 1 GB is hard

 the kernel and its modules, glibc and base, Mesa with LLVM (pulled in by Xorg), GTK and firmware are all required. 300 MB for the ISO is unlikely with a stock kernel and Wi-Fi firmware.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 💾 Savings applied

 vendor-specific firmware, one initramfs, pacman `NoExtract` for docs and unused locales (`en*` and `bn*` preserved; `--keep-docs` disables), emptied package cache, journald capped at `SystemMaxUse=64M` and `RuntimeMaxUse=32M` (see `system/services/journald-size.conf`), Adwaita icons only (already a GTK dependency).

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

## 📏 How to measure

 `tests/test-disk-usage.sh` on the installed system (root, boot, cache, logs, free space).

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
