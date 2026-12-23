# Start XFCE after a login on the first console. A display manager is omitted to save RAM.
if [ -z "${DISPLAY:-}" ] && [ "$(tty)" = /dev/tty1 ] && [ "$(id -u)" -ne 0 ]; then
    exec startx
fi
