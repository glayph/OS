<a id="top"></a>

<p align="center"><img src="assets/theme.svg" alt="Meow OS Theme Audit and Fixes" width="100%"/></p>

<p align="center"><a href="../README.md"><b>🏠 Home</b></a> · <a href="ANIMATION-SYSTEM.md"><b>🎞️ Animation</b></a> · <a href="ANIMATION-SNAP-ASSIST.md"><b>🪟 Snap Assist</b></a> · <a href="UI-DESIGN-SYSTEM.md"><b>🎨 UI System</b></a> · <a href="THEME-AUDIT-FIXES.md"><b>🌗 Theme Audit</b></a> · <a href="PERFORMANCE-AUDIT.md"><b>📈 Perf Audit</b></a> · <a href="FIX-PLAN.md"><b>🛠️ Fix Plan</b></a> · <a href="redesign/create-big-plan.md"><b>✨ Redesign</b></a></p>

# 🌗 Meow OS Theme Audit and Fixes

**Scope:** shared Light/Dark palette, Glass Hybrid and Neumorphic Hybrid materials, generated GTK 3/GTK 4 styles, Dock, Settings, login greeter, Qt integration, and XFWM window decorations.

**Baseline:** `main` at `3848b8a435d87a8124cd4b9e115518da2b38383c`.

## 📸 Light and Dark today

<table>
<tr>
<td width="50%" align="center"><img src="screenshots/settings-home.png" alt="Light"/><br/><sub>Light</sub></td>
<td width="50%" align="center"><img src="screenshots/dark-mode.png" alt="Dark"/><br/><sub>Dark</sub></td>
</tr>
</table>

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Findings and repairs

| Priority | Problem | When it appears | Repair |
|---|---|---|---|
| P1 | Theme colors were duplicated across the GTK generator, Dock, Settings, and greeter. | After switching Light/Dark, changing a custom accent, launching an app from a different shell surface, or returning from the greeter, surfaces could disagree in background, text, border, or accent. | `desktop/themes/design-system.json` is the shared palette owner. `desktop/lib/meowos_colors.py` exposes semantic colors to all four consumers. |
| P1 | Muted text did not maintain readable contrast on all theme surfaces. | Secondary labels, captions, notes, or low-emphasis controls on light/dark base, sidebar, surface, and elevated backgrounds. | Light `text_muted` is `#595e82`; dark is `#b0b0b0`. WCAG contrast tests check each solid core background and require at least 4.5:1. |
| P1 | Custom accent foreground used an RGB weighted-average threshold rather than actual relative luminance. | When users choose saturated green, teal, blue, pink, or other custom accent colors, white text could become difficult to read. | Shared `best_foreground()` compares WCAG contrast for dark and light foregrounds and chooses the stronger one. Dock, Settings, GTK checked controls, and greeter now use it. |
| P1 | Material gradients could obscure hover and pressed-state feedback. | Hovering, pressing, focusing, or checking buttons/tiles in Glass Hybrid and especially Neumorphic Hybrid. | Explicit interaction-state CSS now follows the material rules. Hover/active remove the competing gradient; checked/focus/disabled states have dedicated styling. |
| P1 | Generated theme cache accepted only the old v1 marker. | Existing installations upgrading the CSS generator or changing material could reuse stale generated CSS instead of rebuilding it. | Theme directory and marker use v2 (`MeowOS-GTK-…-v2`, `.meowos-cache-v2`), forcing regeneration from old v1 caches. |
| P1 | Qt platform theme was set to `qt5ct:qt6ct`. | Qt applications starting in a session with that environment value; the platform-theme variable expects one plugin name, not a colon-separated list. | Default is now the single `qt6ct` plugin. Qt 5 applications can explicitly set `QT_QPA_PLATFORMTHEME=qt5ct`; Fusion remains the shared widget-style fallback. |
| P2 | XFWM titlebar layout was inconsistent (`CHM|` versus documented `CHM|O`). | Windows using the runtime XFWM settings could lose the right-side menu button even though generated themes and design tokens declared it. | Runtime settings now use the same `CHM|O` layout as the design tokens and both Light/Dark XFWM themes. |
| P1 | Login greeter pinned the GTK theme to Dark. | Users selecting Light mode could still see a dark greeter before login, unlike the desktop theme. | Greeter now uses the neutral GTK theme and applies the matching GTK dark preference and shared palette at runtime. |

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

## Verification

The following repository checks pass in the available Linux test environment:

- `bash tests/test-build.sh`
- `python3 tests/test-meowos-colors.py`
- `python3 tests/test-surface-styles.py`
- `python3 tests/test-theme-generation.py`

The generation integration test exercises Light/Dark × Glass/Neumorphic (four combinations), checks GTK 3 and GTK 4 output, verifies v2-to-v3 cache regeneration, and checks a saturated green accent's foreground.

The build test runner reports `shellcheck` skipped because it is not installed, and package-name validation skipped because `pacman` is not available on the host. A real GTK/Qt display session, actual screenshot comparison, and physical multi-monitor validation were not available; generated CSS and source-level integration are tested, but those runtime visuals remain unverified.

<p align="center"><img src="assets/divider.svg" alt="" width="100%"/></p>

<p align="center"><a href="#top">⬆ Back to top</a></p>
