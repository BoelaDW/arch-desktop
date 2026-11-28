#!/usr/bin/env bash
# Sets the wallpaper (via awww) and regenerates the Hyprland/kitty/waybar/hyprlock
# theme to match it (via matugen). Run with an image path to switch wallpaper +
# theme; run with no arguments to just re-apply the theme for the current wallpaper
# (e.g. on Hyprland startup).

set -euo pipefail

STATE_DIR="$HOME/.config/theme"
STATE_FILE="$STATE_DIR/current"
mkdir -p "$STATE_DIR"

if [[ $# -ge 1 ]]; then
    IMAGE="$1"
elif [[ -s "$STATE_FILE" ]]; then
    IMAGE="$(cat "$STATE_FILE")"
else
    echo "Usage: $(basename "$0") <image>" >&2
    echo "(no wallpaper set yet, so an image path is required the first time)" >&2
    exit 1
fi

IMAGE="$(realpath "$IMAGE")"
if [[ ! -f "$IMAGE" ]]; then
    echo "No such file: $IMAGE" >&2
    exit 1
fi

echo "$IMAGE" > "$STATE_FILE"

awww img "$IMAGE"

# A preset picked with ~/.local/bin/theme is active: keep its colors instead of
# regenerating from the wallpaper. Passing an image explicitly drops back to
# wallpaper mode, same as `theme auto <image>`.
MODE="$(cat "$STATE_DIR/mode" 2>/dev/null || echo wallpaper)"
if [[ "$MODE" != wallpaper ]]; then
    if [[ $# -ge 1 ]]; then
        echo wallpaper > "$STATE_DIR/mode"
    else
        exec "$HOME/.local/bin/apply-theme.sh"
    fi
fi

matugen image "$IMAGE" -m dark --source-color-index 0 --quiet
