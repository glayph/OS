<a id="top"></a>

<p align="center"><img src="assets/ui.svg" alt="Meow OS Compact Hybrid UI System" width="100%"/></p>

<p align="center"><a href="../README.md"><b>🏠 Home</b></a> · <a href="ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="redesign/create-big-plan.md"><b>✨ Redesign</b></a></p>

# 🎨 Meow OS Compact Hybrid UI System

## 📸 Current UI

<table>
<tr>
<td width="50%" align="center"><img src="screenshots/start-menu.png" alt="Start menu"/><br/><sub>Start menu</sub></td>
<td width="50%" align="center"><img src="screenshots/control-center.png" alt="Control centre"/><br/><sub>Control centre</sub></td>
</tr>
<tr>
<td width="50%" align="center"><img src="screenshots/date-flyout.png" alt="Date flyout"/><br/><sub>Date flyout</sub></td>
<td width="50%" align="center"><img src="screenshots/settings-home.png" alt="Settings"/><br/><sub>Settings</sub></td>
</tr>
</table>

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><img src="assets/shell.gif" alt="Opening the Start menu and the control centre" width="720"/><br/><sub>Recorded in a virtual display with software rendering; not a measure of speed on real hardware.</sub></p>

## Design direction

- **macOS-inspired desktop shell:** slim top bar, floating Dock, soft window shadows, compact corners, short easing transitions and bounded icon hover magnification.
- **Windows-inspired application discovery:** Start Menu with Pinned, Recent, Search, All apps and account/settings/power footer.
- **Native software surfaces:** shared GTK titlebar height, repeatable control sizing, compact spacing and responsive layouts across custom applications.

This is a hybrid design language, not a pixel-for-pixel clone of either operating system.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Hybrid material variants

Both selectable variants deliberately mix glassmorphism and neumorphism.

- **Glass Hybrid (default):** approximately 68% glass language and 32% soft tactile depth. Dock, Start Menu and popovers use translucent layered surfaces and reflective rims; controls/cards keep restrained raised/inset relief. Without compositor blur, surfaces become more opaque rather than unreadable.
- **Neumorphic Hybrid:** approximately 32% glass language and 68% tactile depth. Controls use paired light/shadow edges and pressed/inset states; cards and floating panels retain translucent highlights and a glass rim. It does not require background blur.

Colour mode (Light/Dark/Auto) and surface material are independent. Change the material in Settings → Personalize → Surface style, or run `meowos-theme style glass` / `meowos-theme style neu`. The generated GTK theme name includes colour mode, surface material and a cache schema suffix. Increment that suffix when the CSS generator changes so existing installations regenerate their theme after an upgrade.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Shared tokens

The source of truth is `desktop/themes/design-system.json`. The shell, Settings, generated GTK theme and greeter read its semantic palette through `desktop/lib/meowos_colors.py`; accent foreground selection uses WCAG relative luminance rather than an RGB average. Muted foreground tokens are checked against the base, surface, sidebar and elevated backgrounds.

| Token | Compact value |
|---|---:|
| UI font | Inter, 9pt |
| Small type scale | 10–18px |
| Spacing | 3 / 6 / 8 / 12 / 16px |
| Window corner | 12px |
| Dock corner | 18px |
| Start Menu corner | 16px |
| Button/input corner | 8px |
| TopBar height | 25px |
| Floating Dock reserved height | 44px |
| GTK client titlebar | 28px |
| XFWM server titlebar | 28px, one universal Light and one Dark decoration |
| Control target | 28px; lock-screen power actions retain 42px |
| Start Menu target | 380 × 400px, clamped to work area |
| Motion | tokens in `desktop/lib/meowos_tokens.py`, see [ANIMATION-SYSTEM.md](ANIMATION-SYSTEM.md) |

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Layout ownership

| Surface | Owner | Contract |
|---|---|---|
| TopBar and Dock | `desktop/shell/meowos-dock` | Compact top bar, floating bottom Dock, active/running dots and edge mode for maximized windows |
| Start Menu | `StartMenu` in `desktop/shell/meowos-dock` | Pinned, Recent, Search, All apps and account/power footer |
| Control Center | `ControlCenter` in `desktop/shell/meowos-dock` | Wi-Fi, Bluetooth when present, Focus/DND, theme, Night Light, brightness, volume and power |
| Settings | `desktop/shell/meowos-settings` | Profile sidebar, breadcrumbs, card rows, Home dashboard, theme and wallpaper previews; icons in `desktop/icons/settings/` |
| Native apps | `desktop/apps/meowos-app`, `meowos-disks`, `meowos-tasks` | Responsive initial sizing, compact toolbar/sidebar and shared titlebar geometry |
| Login/lock screen | `desktop/greeter/meowos-greeter` | Centered card, live Light/Dark style and accessible bottom-right power actions |
| Window motion | `desktop/animations/picom.conf`, `meowos-profile` | Bounded open/close/geometry motion and selectable Eco/Balanced/Smooth profiles |

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Motion and performance rules

- Dock hover magnification is small and bounded. Timers are cancelled when widgets are destroyed.
- Start Menu and Control Center use short transitions; changing a setting does not restart the shell.
- Thumbnail cache is bounded; theme and CSS files are written only when contents change.
- Eco removes the external compositor; Balanced suppresses background blur; Smooth enables the optional blur/animation profile.
- With Reduce motion, menus and windows only fade briefly; nothing travels or scales.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Toolkit and new-app compatibility

XFWM4 owns server-side window decorations, with one shared Light and one shared Dark 28px decoration for both material variants. GTK client-side headerbars use the common 28px GTK rule. Qt 6 sessions use the single `qt6ct` platform-theme plugin and Fusion widget/QML fallback through Xsession and profile environment hooks. Qt 5 uses Fusion by default; when the Qt 5 `qt5ct` plugin is installed, select it explicitly with `QT_QPA_PLATFORMTHEME=qt5ct` in that application's launch environment. A platform-theme variable accepts one plugin name, not a colon-separated list.

Client-side custom titlebars, Electron/Chromium web content with custom chrome, Flatpak apps without host theme export, games/Vulkan surfaces and apps that hard-code their own stylesheets cannot be forcibly restyled by GTK/XFWM. Such applications still use XFWM decorations when they request server-side decoration.

Glass blur is an optional compositor enhancement, not a correctness dependency. Glass Hybrid remains readable without blur; Neumorphic Hybrid uses CSS depth and remains usable in Eco mode.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Verification boundary

Source-level token and owner contracts are covered by regression tests. A real X11/GTK/Qt session is still required for screenshots, visual equivalence, interaction checks and CPU/RAM measurements before release.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
