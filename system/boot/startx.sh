# shellcheck shell=bash
# Start XFCE after a login on the first console. A display manager is omitted to save RAM.
if [ -z "${DISPLAY:-}" ] && [ "$(tty 2>/dev/null || true)" = /dev/tty1 ] && [ "$(id -u)" -ne 0 ]; then
    mkdir -p "$HOME/.local/share/xorg"
    startx >>"$HOME/.local/share/xorg/startx.log" 2>&1 || echo "startx failed; see ~/.local/share/xorg/startx.log" >&2
fi
