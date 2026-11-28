#!/usr/bin/env bash
# Toggle: inhibit idle/sleep so the screen never dims or locks.
PIDFILE="${XDG_RUNTIME_DIR:-/tmp}/crackhead-mode.pid"
TAG="crackhead-mode-sleep"

is_active() {
    [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null
}

case "$1" in
    toggle)
        if is_active; then
            kill "$(cat "$PIDFILE")" 2>/dev/null
            pkill -f "$TAG" 2>/dev/null
            rm -f "$PIDFILE"
        else
            systemd-inhibit \
                --what=idle:sleep:handle-lid-switch \
                --who=waybar \
                --why="crackhead mode" \
                bash -c "exec -a $TAG sleep infinity" &
            disown
            echo $! > "$PIDFILE"
        fi
        ;;
    *)
        SKULL=$'\U000F068C'
        if is_active; then
            echo "{\"text\":\"$SKULL crackhead\",\"class\":\"active\",\"tooltip\":\"Crackhead mode ON — screen will not sleep/lock. Click to turn off.\"}"
        else
            echo "{\"text\":\"$SKULL\",\"class\":\"inactive\",\"tooltip\":\"Crackhead mode OFF. Click to keep the screen awake.\"}"
        fi
        ;;
esac
