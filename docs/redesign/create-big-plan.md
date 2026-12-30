<a id="top"></a>

<p align="center"><img src="../assets/redesign.svg" alt="Meow OS Aurora Glass Redesign: A to Z প্ল্যান" width="100%"/></p>

<p align="center"><a href="../../README.md"><b>🏠 Home</b></a> · <a href="../ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="../ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="../UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="../THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="../PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="../FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="create-big-plan.md"><b>✨ Redesign</b></a></p>

# ✨ Meow OS "Aurora Glass" Redesign: A to Z প্ল্যান

Repo: `glayph/OS`, branch `main`

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ০. বর্তমান অবস্থা

| বিষয় | অবস্থা |
|---|---|
| Ubuntu 24.04 live ISO | অস্থায়ী কন্টেইনারে বিল্ড হয়েছে, প্রায় ৯০০ MB (`zstd`; মূল স্ক্রিপ্টে `xz`) |
| বুট ও লগইন | যাচাই হয়নি, টেস্ট মাঝপথে থেমেছিল |
| Arch installer ISO | বিল্ড করা হয়নি |
| Animation | config-এ picom 12+ দরকার, বিল্ডে আছে picom 10.2 |
| বর্তমান ডিজাইন | monochrome, "Meow OS 3.0" design system |
| Size target | `SIZE-BUDGET.md`-এ ৫০০ MB-এর নিচে, Ubuntu ISO তা ছাড়িয়ে গেছে |

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ১. লক্ষ্য ও নিয়ম

- **লুক:** frosted glass, হালকা gloss, গভীরতা, মসৃণ motion।
- **Start menu ও top bar:** layout, অবস্থান ও আচরণ আপনারটাই থাকবে। শুধু polish হবে।
- **বাকি সব:** নতুন করে ডিজাইন হবে।
- **পড়তে পারা আগে:** লেখার contrast অন্তত 4.5:1।
- **দুর্বল হার্ডওয়্যার:** blur ও animation বন্ধ করা যাবে।
- **ভাষা:** ইংরেজি ও বাংলা দুই লেখাই ঠিকমতো দেখাবে।

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ২. Design system

### রং

| Token | Dark | Light | ব্যবহার |
|---|---|---|---|
| `bg_base` | `#0E1020` | `#EEF0FA` | পেছনের রং |
| `surface` | `rgba(28,31,54,0.72)` | `rgba(255,255,255,0.70)` | glass panel, menu |
| `surface_solid` | `#1B1E36` | `#FFFFFF` | অ্যাপ window |
| `text` | `#F2F3FF` | `#15172B` | মূল লেখা |
| `text_soft` | `#B4B7D6` | `#51557A` | গৌণ লেখা |
| `accent` | `#8B7CFF` | `#5B48E0` | focus, selection |
| `accent_2` | `#4FD8E8` | `#0E8FA8` | gradient-এর অন্য প্রান্ত |
| `danger` | `#FF6B8A` | `#C92A4E` | close, error |

### Glass recipe

1. আধা-স্বচ্ছ fill
2. ২০-৩০ px background blur (picom)
3. ওপরের ধারে ১ px সাদা highlight
4. চারদিকে ১ px হালকা border
5. নরম, বড় shadow

Gloss থাকবে শুধু panel, menu, card ও button-এ। লেখার পেছনে জোরালো gradient থাকবে না। Blur না থাকলে fill-এর opacity ০.৯৪ হবে।

### আকার

- Radius: window 14, dock 22, card 16, button 10, input 999
- Spacing: 4, 8, 12, 16, 24, 32
- Titlebar 34 px, window button 14 px, ক্লিক করার জায়গা অন্তত ২৪ px

### Font (আপনি বেছে নেবেন)

| জায়গা | প্রস্তাব | বিকল্প |
|---|---|---|
| UI | Inter (আগে থেকেই আছে) | Manrope |
| Lock screen ঘড়ি | Outfit Thin/Light | Sora, Space Grotesk |
| বাংলা | Hind Siliguri | Noto Sans Bengali |
| Terminal | JetBrains Mono | DejaVu Sans Mono |

নতুন font-এর license (OFL) যাচাই করে repo বা package থেকে যুক্ত হবে।

### Motion

| Action | সময় | ধরন |
|---|---|---|
| Hover, press | 120 ms | ease-out |
| Menu, tooltip | 160 ms | fade + scale 0.96 |
| Window open | 240 ms | fade + scale 0.94 |
| Window close | 160 ms | ease-in |
| Maximize, tile | 220 ms | geometry |
| Notification | 260 ms | পাশ থেকে slide |
| Lock screen প্রবেশ | 450 ms | fade + ওপরে ওঠা |

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ৩. ধাপে ধাপে কাজ

### ধাপ ১: Baseline ও টেস্ট ব্যবস্থা

- নতুন branch `redesign/aurora-glass`।
- Build script-কে ধাপে ভাগ করা ও cache রাখা।
- QEMU বুট, লগইন ও স্ক্রিনশট script। KVM ছাড়া ধীর হবে।
- দ্রুত preview-এর জন্য Xvfb-তে XFCE চালানো।
- `tests/test-build.sh` চালিয়ে বর্তমান ফল রেকর্ড করা।

**শেষ হবে যখন:** লগইন হয়ে desktop দেখা যাবে এবং আগের স্ক্রিনশট থাকবে।

### ধাপ ২: Token ও theme engine

- `desktop/themes/design-system.json` নতুন করে লেখা।
- `generate.py`, `meowos-theme` ও dock-এর CSS যেন একই token থেকে রং নেয়।
- Light, dark, auto এবং accent বদলানো আগের মতো কাজ করবে।

**শেষ হবে যখন:** এক জায়গায় রং বদলালে সব জায়গায় বদলাবে।

### ধাপ ৩: Compositor ও animation

- picom 12 সিরিজের একটি নির্দিষ্ট release source থেকে বিল্ড করে ISO-তে রাখা।
- `picom.conf`-এ blur, shadow, radius ও animation।
- `meowos-profile`:

| Profile | Compositor | Effect |
|---|---|---|
| `eco` | নেই | কিছু নেই |
| `balanced` | xfwm4 | shadow, transparency |
| `smooth` | picom 12 | blur, animation |

- VM বা GPU ছাড়া মেশিনে `auto` এখন `balanced` বেছে নেয়। এটি তেমনই থাকবে।

**ঝুঁকি:** software rendering-এ blur ধীর হতে পারে। আসল GPU-তে পরীক্ষা দরকার।

### ধাপ ৪: GTK theme

- `adw-gtk3`-এর ওপর নিজস্ব CSS layer।
- Button, entry, switch, checkbox, slider, tab, menu, popover, tooltip, scrollbar, list, header bar, dialog, progress bar।
- প্রতিটির normal, hover, pressed, focus ও disabled অবস্থা।
- GTK4 অ্যাপের জন্য আলাদা CSS।

### ধাপ ৫: Window decoration

- `MeowOS-Light` ও `MeowOS-Dark`-এর XPM নতুন করে generate।
- গোল কোণ, নরম titlebar, রঙিন close/minimize/maximize।
- `xfwm4.xml`-এ font, shadow, opacity।
- Active ও inactive window-এর পার্থক্য স্পষ্ট করা।

### ধাপ ৬: Top bar ও dock (শুধু উন্নতি)

```
+----------------------------------------------+
| [control]          ঘড়ি          wifi vol bat |
+----------------------------------------------+
```

ওপরের ছকটি শুধু বোঝানোর জন্য। আপনার বর্তমান সাজানোই থাকবে।

- Glass background ও নিচে হালকা highlight।
- Icon-এর spacing ও মাপ সমান করা।
- Hover-এ নরম pill, active অ্যাপে accent চিহ্ন।
- Floating dock থেকে maximized bar-এ যাওয়া মসৃণ করা।

### ধাপ ৭: Start menu (শুধু উন্নতি)

- Home page, all apps, search ও footer-এর বর্তমান গঠন থাকবে।
- Glass card, tile hover, keyboard selection স্পষ্ট করা।
- পেজ বদল ও search-এ ছোট transition।
- ফলাফল না পেলে পরিষ্কার বার্তা।

### ধাপ ৮: Control center

- Wi-Fi, night light, theme ইত্যাদির toggle tile।
- Brightness ও volume-এর মোটা গোল slider।
- Battery card (ব্যাটারি না থাকলে দেখাবে না)।

### ধাপ ৯: Settings অ্যাপ

```
+-------------+--------------------------------+
| System      |  Display                       |
| Display     |  +--------------------------+  |
| Sound       |  | Resolution      [  v  ]  |  |
| Network     |  +--------------------------+  |
| Personalize |  +--------------------------+  |
| Taskbar     |  | Night light     ( o )    |  |
| Apps        |  +--------------------------+  |
+-------------+--------------------------------+
```

- Icon-সহ sidebar, card ভিত্তিক content।
- Personalize-এ theme preview, accent swatch, wallpaper grid।
- Animation ও blur চালু/বন্ধের switch।

### ধাপ ১০: Lock ও login screen

```
                   10:24
          Thursday, 24 December

                    (C)
                 Meow OS User
            [ Password          > ]

                                   [power]
```

- Outfit-এর বড় পাতলা ঘড়ি, ইংরেজি ও বাংলা font fallback।
- Blurred wallpaper। GTK greeter-এ live blur কঠিন, তাই আগে থেকে blur করা ছবি।
- প্রবেশ animation, ভুল password-এ shake (আগের ব্যবস্থা উন্নত করা)।
- Caps Lock সতর্কতা ও password দেখার বোতাম।
- Font নির্বাচনের জন্য তিনটি preview আপনাকে দেখানো হবে।

### ধাপ ১১: Wallpaper

পুরোনো সব static ও live wallpaper সরবে। নতুন, নিজস্ব তৈরি সেট:

| নাম | ধরন |
|---|---|
| Aurora Veil (default) | light ও dark জোড়া |
| Glass Dunes | light ও dark জোড়া |
| Deep Current | dark |
| Peach Mist | light |
| Prism Fold | abstract glass |
| Night Ridge | পাহাড় |
| Soft Orbit | abstract |
| Mono Silk | শান্ত monochrome |
| Aurora Flow, Nebula Drift | live, ছোট loop |

- `generate.py` দুটো (themes ও wallpapers) হালনাগাদ করতে হবে, না হলে পুরোনো ছবি ফিরে আসতে পারে।
- `light.svg` ও `dark.svg` নাম রাখা হবে, কারণ build script ও greeter এগুলো ব্যবহার করে।
- Picker-এ thumbnail grid ও hover preview।
- `eco` profile-এ live wallpaper বন্ধ।

### ধাপ ১২: XFCE অ্যাপ ও অন্যান্য অংশ

| অংশ | কী হবে |
|---|---|
| Thunar | sidebar, toolbar, selection, path bar |
| Terminal | রঙের palette, padding, স্বচ্ছতা, font |
| Mousepad | editor color scheme |
| Ristretto, Xarchiver | GTK theme ও toolbar |
| Notification | নতুন `xfce4-notifyd` theme, glass card |
| Volume, brightness OSD | মাঝখানে ছোট glass popup |
| Alt+Tab, right-click menu | গোল কোণ, accent selection |
| Icon | নতুন folder ও app icon |
| Cursor | আধুনিক open-source cursor theme |
| Sound | ঐচ্ছিক, default বন্ধ |

### ধাপ ১৩: Boot অভিজ্ঞতা

- GRUB theme।
- Plymouth boot splash (নতুন package, size বাড়বে)।
- Boot থেকে login পর্যন্ত একই রং ও logo।

### ধাপ ১৪: Arch installer-এ প্রয়োগ

- `installer/install-desktop.sh` ও `iso/packages.x86_64`-এ একই theme, font ও picom।
- Arch আলাদা locker ব্যবহার করে, তাই lock screen আলাদা করে পরীক্ষা।
- BIOS ও UEFI dry run।

### ধাপ ১৫: চূড়ান্ত টেস্ট ও release

- Static check ও `tests/` script।
- দুই ISO বিল্ড।
- Light ও dark-এ প্রতিটি screen-এর স্ক্রিনশট।
- 1366x768, 1920x1080 ও HiDPI।
- তিন profile-এ RAM, idle CPU ও ISO size মাপা।
- `README.md`, `PERFORMANCE.md`, `SIZE-BUDGET.md` হালনাগাদ।

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ৪. কাজের ক্রম ও নির্ভরতা

```
১ -> ২ -> ৩ -> ৪ -> ৫
               |
               +-> ৬ -> ৭ -> ৮ -> ৯ -> ১০
                                          |
          ১১ -> ১২ -> ১৩ -> ১৪ -> ১৫ <---+
```

প্রতিটি ধাপ আলাদা commit হবে। Push করা হবে শুধু আপনি বললে। `main`-এ push করলে GitHub Actions ISO বিল্ড করে release প্রকাশ করে।

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ৫. ঝুঁকি

| ঝুঁকি | সমাধান |
|---|---|
| Blur-এ ধীরগতি | profile অনুযায়ী বন্ধ |
| picom crash | আগের মতো xfwm4-এ fallback |
| ISO বড় হওয়া | font subset, ছোট live wallpaper |
| GTK অ্যাপে অমিল | অ্যাপ ধরে ধরে স্ক্রিনশট পরীক্ষা |
| কন্টেইনারে GPU নেই | মসৃণতা আসল হার্ডওয়্যারে আপনাকে যাচাই করতে হবে |
| অস্থায়ী কন্টেইনার | কাজ হারানো এড়াতে patch ফাইল দেওয়া বা branch push |

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

## ৬. আপনার সিদ্ধান্ত দরকার

1. Accent: violet-cyan, নাকি অন্য রং?
2. Default mode: dark, light, নাকি auto?
3. প্রথম লক্ষ্য: শুধু Ubuntu ISO, নাকি Arch-ও সঙ্গে?
4. "Glossix" বলতে যা বোঝাচ্ছেন তার reference ছবি আছে?

উত্তর না দিলে ধরে নেব violet-cyan, dark, আগে Ubuntu।

<p align="center"><img src="../assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
