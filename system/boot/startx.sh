# shellcheck shell=bash
# Fallback: start the desktop after a manual first-console login if no display manager session is active.
if [ -z "${DISPLAY:-}" ] && [ "$EUID" -ne 0 ] && [ "$(tty 2>/dev/null || true)" = /dev/tty1 ]; then
    mkdir -p "$HOME/.local/share/xorg"
    startx >>"$HOME/.local/share/xorg/startx.log" 2>&1 || echo "startx failed; see ~/.local/share/xorg/startx.log" >&2
fi
