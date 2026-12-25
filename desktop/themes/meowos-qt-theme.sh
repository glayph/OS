# Meow OS Qt integration. Xfwm4 supplies server-side titlebars for Qt windows;
# qt6ct aligns Qt 6 widget palettes/icons with the current desktop. Fusion remains
# the built-in style fallback for Qt 5 or apps that do not load the platform theme.
if [ -z "${QT_QPA_PLATFORMTHEME:-}" ] && command -v qt6ct >/dev/null 2>&1; then
    export QT_QPA_PLATFORMTHEME=qt5ct:qt6ct
fi
if [ -z "${QT_STYLE_OVERRIDE:-}" ]; then
    export QT_STYLE_OVERRIDE=Fusion
fi
