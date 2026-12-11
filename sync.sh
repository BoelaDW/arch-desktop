#!/usr/bin/env bash
# sync.sh - copy this PC's live desktop setup into home/ so it can be committed.
#
#   ./sync.sh          refresh home/ from $HOME, then show what changed
#
# Paths under your home folder are stored as __HOME__ and filled back in by
# install.sh, so the setup works for any username. Wallpapers that belong to
# other people (Omarchy's, Windows XP's Bliss) are left out; install.sh
# downloads Omarchy's from their GitHub instead.
#
# Safety net: if ~/.config/arch-desktop/private-words exists (one grep -E
# pattern per line), the sync fails when any of them appear in home/. Keep
# your email, local IPs, printer names etc. in there. That file is never
# copied into the repo.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$REPO/home"
PRIVATE="$HOME/.config/arch-desktop/private-words"

FILES=(
    .bashrc
    .config/dunst/dunstrc
    .config/gtk-3.0/gtk.css .config/gtk-3.0/settings.ini
    .config/gtk-4.0/gtk.css .config/gtk-4.0/settings.ini
    .config/hypr/hypridle.conf .config/hypr/hyprland.lua .config/hypr/hyprlock.conf
    .config/kitty/kitty.conf
    .config/matugen
    .config/rofi
    .config/screensaver
    .config/starship.toml
    .config/theme
    .config/waybar
    .config/mpd/mpd.conf
    .config/rmpc
    .config/systemd/user/freecad-update.service .config/systemd/user/freecad-update.timer
    .local/lib/python/theme_tui.py .local/lib/python/tui_kit.py
    .local/lib/python/tui_fx.py .local/lib/python/tui_grad.py
    .local/share/ly-theme/starfield.py .local/share/ly-theme/starfield.dur
)
SCRIPTS=(
    apply-theme.sh bt-menu.sh claude-usage.sh clip-menu crackhead-mode.sh freecad-update
    keybinds-menu.sh liftoff liftoff-launch notes power-menu screensaver-launch screensaver-run
    screenshot-region sweep theme theme-folder-icons toolbox toolbox-launch wallpaper-theme.sh
    waybar-sparkline.sh
    airwave airwave-launch beltline bluewave firefox-theme glance hello inkwell inkwell-launch
    jot keymap lightsout lock-starfield palette pasteboard press skywatch stylebook stylelab
    tui-float
)
SKIP=(.config/theme/own-wallpaper)                      # points at a personal photo
OMARCHY=(catppuccin everforest gruvbox kanagawa matte-black nord tokyo-night)

copy() {
    local rel="$1" src="$HOME/$1"
    if [[ ! -e $src ]]; then
        printf '  \e[33mmissing\e[0m %s\n' "$rel"
        return
    fi
    mkdir -p "$DEST/$(dirname "$rel")"
    cp -a "$src" "$DEST/$rel"
}

rm -rf "$DEST"
mkdir -p "$DEST"
for f in "${FILES[@]}"; do copy "$f"; done
for s in "${SCRIPTS[@]}"; do copy ".local/bin/$s"; done
for s in "${SKIP[@]}"; do rm -f "$DEST/$s"; done

# theme presets: palettes always, wallpapers only when they're free to share
P=.local/share/theme-presets
for dir in "$HOME/$P"/*/; do
    name="$(basename "$dir")"
    out="$DEST/$P/$name"
    mkdir -p "$out"
    for item in "$dir"*; do
        base="$(basename "$item")"
        [[ $base == backgrounds || $base == backgrounds-generated ]] && continue
        cp -a "$item" "$out/"
    done
    if [[ " ${OMARCHY[*]} " == *" $name "* ]]; then
        : # install.sh fetches these from github.com/basecamp/omarchy
    elif [[ -d $dir/backgrounds-generated ]]; then
        cp -a "$dir/backgrounds-generated" "$out/backgrounds"   # xp: our own, not Bliss
    elif [[ -d $dir/backgrounds ]]; then
        cp -a "$dir/backgrounds" "$out/backgrounds"
    fi
done

find "$DEST" -name __pycache__ -prune -exec rm -rf {} +
find "$DEST" \( -name '*.bak' -o -name '*.direct-*' \) -delete

# store home paths as __HOME__
grep -rlIF "$HOME" "$DEST" | while read -r f; do
    sed -i "s|$HOME|__HOME__|g" "$f"
done

# safety net
if [[ -f $PRIVATE ]]; then
    hits="$(grep -v '^\s*#' "$PRIVATE" | grep . | grep -rniEI -f - "$DEST" || true)"
    if [[ -n $hits ]]; then
        printf '\e[31mprivate words found, not safe to commit:\e[0m\n%s\n' "$hits" | cut -c1-200
        exit 1
    fi
fi
leftover="$(grep -rlI "/home/" "$DEST" || true)"
[[ -n $leftover ]] && printf '\e[33mstill mentions /home/:\e[0m\n%s\n' "$leftover"

n=$(find "$DEST" -type f | wc -l)
printf '\e[32m✓\e[0m synced %s files into home/ (%s)\n' "$n" "$(du -sh "$DEST" | cut -f1)"
git -C "$REPO" status --short 2>/dev/null | head -40 || true
