# Sourced by the X session wrapper before any desktop process starts: cover the screen at once.
# LightDM's session wrapper sources both xinitrc.d and Xsession.d, so this file can run twice:
# the flag stops a second splash from stacking on the first and fighting it for the top.
if [ -z "${meowos_splash_started:-}" ] && [ -n "${DISPLAY:-}" ] && [ -x /usr/local/bin/meowos-splash ]; then
    meowos_splash_started=1
    meowos_run=${XDG_RUNTIME_DIR:-}
    meowos_tail=
    [ -n "$meowos_run" ] || { meowos_run=/tmp; meowos_tail="-$(id -u)"; }
    rm -f "$meowos_run/meowos-compositor-ready$meowos_tail" "$meowos_run/meowos-shell-ready$meowos_tail"
    : >"$meowos_run/meowos-starting$meowos_tail" 2>/dev/null || true
    /usr/local/bin/meowos-splash >/dev/null 2>&1 &
    unset meowos_run meowos_tail
fi
