<a id="top"></a>

<p align="center"><img src="assets/perfaudit.svg" alt="Meow OS: Performance ও Layout Audit" width="100%"/></p>

<p align="center"><a href="../README.md"><b>🏠 Home</b></a> · <a href="ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="redesign/create-big-plan.md"><b>✨ Redesign</b></a></p>

# 📈 Meow OS: Performance ও Layout Audit

**Scope:** Desktop shell, Dock, window previews/Task View, Task Manager, Settings, theme CSS, compositor profile, installer dependencies এবং regression tests।

**Source baseline:** `main` commit `3848b8a435d87a8124cd4b9e115518da2b38383c`।

**Evidence labels:** `Source-confirmed` মানে কোডে hot path বা unbounded/duplicated কাজ সরাসরি পাওয়া গেছে। `Measured` মানে এই container-এ নির্দিষ্ট workload চালিয়ে মাপা হয়েছে। `Runtime-unverified` মানে বাস্তব GTK session/GPU/ব্যবহারকারীর hardware-এ এখনো পরীক্ষা করা হয়নি।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## 1. পাওয়া সমস্যা, কখন ঘটত এবং কী পরিবর্তন করা হয়েছে

| এলাকা | আগের কারণ ও trigger | প্রভাব | পরিবর্তন |
|---|---|---|---|
| Window preview | Dock app-এর ওপর hover করলে ৫টি পর্যন্ত window বারবার 500 ms interval-এ full-size screenshot নেওয়া হতো | Hover latency, CPU spike, বড় temporary pixel buffer | Periodic capture বাদ; hover cache-only; নতুন active window স্থির হলে 450 ms debounce করে একবার snapshot |
| Focus / Alt+Tab | প্রতিটি focus change-এ previous ও active দুই window capture | দ্রুত Alt+Tab করলে বারবার X11 readback ও resize | শুধু settled active window snapshot; আগের ও নতুন window একসঙ্গে capture নয় |
| Task View / Switcher | Compositor না থাকলে overlay খোলার সময় পুরো monitor screenshot নেওয়া | 1080p/4K-তে বড় image allocation ও UI-thread delay | Full-screen backdrop capture বাদ; compositor-independent dim backdrop |
| Task View redraw | প্রতিটি pointer redraw-এ workspace window list পুনরায় enumerate | অনেক window/workspace-এ repeated O(window-count) work | Open/close/workspace change-এ snapshot; draw-তে cached workspace list ও window mapping |
| Preview state | Draw path-এ cache miss হলে synchronous capture হতে পারত | GTK expose/draw-এর সময় blocking X11 call | Draw path cache-only; অনুপস্থিত snapshot-এ placeholder |
| Thumbnail retention | Cache memory-এর upper bound 48টি thumbnail ছিল | দীর্ঘ session-এ thumbnail memory বেশি রাখা | LRU bound 32; 220×138 RGBA ধরে pixel-buffer upper bound প্রায় 3.71 MiB, allocator overhead বাদে |
| Dock target update | Dock layout বদলালে প্রতি window-এর জন্য আলাদা `xprop` process | অনেক app/window-এ process-spawn amplification | একটি persistent Xlib connection-এ batch property writes; Xlib অনুপস্থিত/ব্যর্থ হলে fallback |
| Dock button rebuild | যেকোনো window event-এ সব app button destroy/recreate | Widget allocation, icon scale, tooltip churn ও layout reflow | একই app/window signature থাকলে button reuse; active focus event শুধু marker update |
| Dock refresh | Focus change-এ full Wnck window scan ও target update চলত | অনেক window-এ অপ্রয়োজনীয় O(N) work | Focus-only handler cached group ব্যবহার করে; target recalculation শুধু window layout/maximize/placement পরিবর্তনে |
| Task Manager Processes | GTK main thread-এ সব process enumerate; UID, name, RSS, CPU এবং cmdline query | process count বাড়লে window/input freeze | Background scan thread, `oneshot`, overlapping scan lock; Python ছাড়া native process-এর cmdline query নয় |
| Task Manager sampling | Performance graph Processes tab-এ থাকলেও প্রতি 1s sampling | hidden graph-এর অপ্রয়োজনীয় work | Performance page visible থাকলেই graph sample; Processes list visible থাকলে 3s interval |
| Task Manager I/O baseline | `self.io` ও sample deque initialization ভুল করে `set_compact()`-এর ভেতরে ছিল | Default two-column layout-এ প্রথম refresh-এ missing baseline error | Initialization constructor-এ একবার; layout switch-এ baseline reset নয় |
| Task Manager graph | Widget প্রথম allocate হওয়ার আগে draw হলে width/height zero হতে পারত | প্রথম paint-এ division/geometry error | Draw guard যোগ |
| Settings commands | প্রতিটি slow command-এর জন্য নতুন native thread | কয়েকটি page/control একসঙ্গে refresh করলে thread count বাড়তে পারত | চার-worker fixed executor; owner destroyed হলে callback UI update করে না; Sound slider আগের debounce/coalescing বজায় রাখে |
| Settings launched apps | প্রতিটি child process-এর `wait()` করার জন্য আলাদা thread | অনেক অ্যাপ চালু থাকলে thread accumulation | GLib child-watch দিয়ে child lifecycle; per-child Python waiter thread বাদ |
| Control Center | দ্রুত close/open করলে প্রত্যেকবার probe-এর জন্য নতুন thread এবং nmcli/bluez/wpctl command set | probe overlap ও command amplification | Shared coalescing `Worker` key `control-probe`; active probe চলাকালে pending duplicate replace হয় |
| GTK theme | প্রতিটি সাধারণ button-এ multi-gradient, shadow ও inset highlight | অনেক button/control থাকলে paint/composition cost | Dense generic button surface-এ gradient ও layered shadow বাদ; surface/card depth সীমিত রাখা |
| Compositor auto profile | `/dev/dri/renderD*` থাকলেই smooth profile অনুমোদিত ছিল | llvmpipe/softpipe software GL renderer-এ CPU overload হতে পারত | `glxinfo -B` দিয়ে renderer পরীক্ষা; software/unknown renderer হলে balanced profile; virtual/missing GPU-তে XRender |
| Responsive layout | Settings/Task Manager-এ fixed side width ও dense header controls | 640px বা ছোট window-এ overflow/clipping | Shared 620px compact breakpoint, icon-only navigation rail, bounded sidebar width, responsive graph grid ও compact spacing |

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## 2. Layout verification contract

`desktop/lib/meowos_layout.py`-এ shared compact rules আছে। যাচাই করা boundary:

- 288px ও 608px window: compact mode এবং 64–80px navigation rail।
- 620px ও 820px window: regular mode।
- 1920×1080 monitor workarea: 960×640 requested window size অপরিবর্তিত।
- 800×600 workarea: 768×560-এ clamp।
- 640×480 workarea: 608×440-এ clamp, compact mode সক্রিয়।
- 320×240 workarea: 288×200-এ clamp।

Settings ও Task Manager-এ `size-allocate` থেকে layout reevaluate হয়। Task Manager compact অবস্থায় graph এক কলামে যায় এবং sidebar label লুকিয়ে icon rail দেখায়। Settings compact অবস্থায় sidebar label/profile search লুকিয়ে থাকে, page padding কমে এবং content horizontal scroll করতে পারে।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## 3. পরিমাপ

### X11 Dock target publisher

Xvfb-তে 64টি X11 window তৈরি করে `_MEOWOS_DOCK_TARGET` property batch publish এবং read-back verify করা হয়েছে। প্রথম warm-up sample বাদ দিয়ে 10টি run:

- Median: **0.28 ms**
- p95 sample: **0.40 ms**
- 64টি property value-ই expected coordinate-এ পাওয়া গেছে।
- dead XID মাঝখানে থাকলেও পরের valid XID publish হয়েছে।

এটি Xvfb connector round-trip benchmark, real GPU বা desktop shell end-to-end frame-time নয়।

### Process-table scan work shape

81টি visible process-এ `psutil` `oneshot()` snapshot, name, RSS ও CPU query-এর 5টি sample:

- Wall-time median: **4.14 ms**
- Process CPU-time median: **4.14 ms**

এটি একই ধরনের process snapshot কাজের bounded microbenchmark; GTK model update ও real user's full `/proc` table-এর benchmark নয়। প্রথম warm-up sample-এ 10.68 ms দেখা গেছে, তাই একক দ্রুত run-কে সাধারণ ফল ধরা হয়নি।

### Thumbnail memory bound

32 × 220 × 138 × 4 bytes = **3,886,080 bytes (প্রায় 3.71 MiB)** pixel payload। এটি শুধু cached thumbnail-এর theoretical maximum; Cairo/GDK object overhead ও capture চলাকালীন temporary source buffer এতে অন্তর্ভুক্ত নয়।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## 4. Reproducible verification

```bash
python3 tests/test-layout.py
python3 tests/test-ui-performance.py
python3 tests/test-window-motion.py
xvfb-run -a python3 tests/test-x11-publisher.py
bash tests/test-build.sh
```

Installed Meow OS-এ login-এর কয়েক মিনিট পরে resource snapshot:

```bash
sudo bash tests/test-memory.sh
MEOWOS_CPU_SAMPLES=10 sudo bash tests/test-memory.sh
```

`test-memory.sh` top CPU/RSS process, `/proc/*/smaps_rollup` PSS, zram এবং CPU sample দেখায়। এটি diagnostic script, benchmark threshold নয়।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## 5. সীমাবদ্ধতা ও বাস্তব যাচাইয়ের checklist

- এই container-এ GTK 3/PyGObject desktop runtime পাওয়া যায়নি; তাই actual GTK widget screenshots, interaction latency, compositor frame pacing এবং user-facing visual layout সরাসরি render করে যাচাই করা যায়নি। বিদ্যমান desktop/preview screenshot-এ overall shell composition পর্যালোচনা করা হয়েছে; নতুন UI-এর screenshot evidence নয়।
- Hardware GPU renderer, 4K/HiDPI, multiple physical monitor, suspend/resume, 100+ live windows এবং long-running desktop memory plateau এখনো physical system-এ পরীক্ষা করা হয়নি।
- `shellcheck` ও `pacman` এই environment-এ অনুপস্থিত ছিল; build test-এ সেগুলো skip হয়েছে। XML, theme, layout, window motion, Snap Assist, X11 batch, boot এবং high-cardinality static regression checks pass করেছে।
- Installed desktop-এ 10-minute idle, 50–100 window open/close cycle, 100 Alt+Tab operations, repeated Control Center open/close, Task Manager tab switching, Settings rapid control changes এবং 30-minute memory plateau নিয়ে `test-memory.sh` output সংগ্রহ করতে হবে।

**সিদ্ধান্ত:** source-level repeated full-window capture, UI-thread process scan, per-window process spawning, repeated Dock widget rebuild, hidden graph polling ও software-GL profile selection-এর ঝুঁকি সংশোধন করা হয়েছে। Microbenchmarks নির্দিষ্ট Xvfb/container workload-এ pass; বাস্তব desktop performance এখনো hardware/runtime verification-এর জন্য pending।

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
