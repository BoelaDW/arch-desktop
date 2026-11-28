#!/usr/bin/env bash
# install.sh - turn a fresh Arch install into this Hyprland desktop.
#
#   ./install.sh               asks a few questions, shows the plan, then runs
#   ./install.sh -y            take the default answer to every question
#   ./install.sh --all         yes to everything (apps, drivers, FreeCAD...)
#   ./install.sh --dotfiles    only copy the configs + scripts, no packages
#   ./install.sh --dry-run     show what it would do, change nothing
#   ./install.sh --plain       no animations
#
# Safe to run again: packages use --needed, and any of your own files it
# would overwrite are backed up to ~/.config/.backups/arch-desktop-<date>/.
# Everything it runs is logged to ~/.cache/arch-desktop-install.log.
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$REPO/home"
PKG="$REPO/packages"
LOG="${XDG_CACHE_HOME:-$HOME/.cache}/arch-desktop-install.log"
BACKUP="$HOME/.config/.backups/arch-desktop-$(date +%Y-%m-%d_%H%M%S)"

# Omarchy's theme wallpapers (other artists' work, so fetched rather than
# copied into this repo), pinned to the last commit that shipped them.
OMARCHY_REV=c2ea2d87ce0330a318c7bd9e8c6352b7bfa29d35
declare -A OMARCHY_BG=(
    [catppuccin]="1-totoro.webp 2-waves.webp 3-blue-eye.webp omarchy.webp"
    [everforest]="1-tree-tops.webp omarchy.webp"
    [gruvbox]="1-the-backwater.jpg 2-flower-basket.webp 3-village-square.jpg 4-idyllic-procession.jpg 5-leaves.jpg omarchy.webp"
    [kanagawa]="1-kanagawa.jpg omarchy.webp"
    [matte-black]="0-ship-at-sea.jpg 1-dark-waters.webp 2-dot-hands.webp omarchy.webp"
    [nord]="0-black-moon.jpg 1-city-view.webp 2-night-hawks.webp omarchy.webp"
    [tokyo-night]="0-liftoff.webp 1-winding-road.webp 2-quattro.webp 3-swirl-buck.webp 4-sunset-lake.webp 5-omakub.webp 6-oma-cityscape.jpg 7-oma.webp omarchy.webp"
)

YES=0 ALL=0 DRY=0 PLAIN=0 ONLY=""
while (($#)); do
    case $1 in
        -y|--yes) YES=1 ;;
        --all) ALL=1; YES=1 ;;
        --dry-run) DRY=1 ;;
        --plain) PLAIN=1 ;;
        --dotfiles) ONLY=dotfiles ;;
        -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
    esac
    shift
done

# ── looks ──────────────────────────────────────────────────────────────────
# Colours come from the theme (yours if this PC already has one, otherwise
# the one this repo ships), same as every other tool in the setup.
COLOR=0; [[ -t 1 && -z ${NO_COLOR:-} ]] && COLOR=1
ANIM=$COLOR; ((PLAIN)) && ANIM=0
for conf in "$HOME/.config/theme/colors.conf" "$SRC/.config/theme/colors.conf"; do
    [[ -f $conf ]] || continue
    # shellcheck disable=SC1090
    source <(grep -E '^[a-z_0-9]+="#[0-9a-fA-F]{6}"' "$conf")
    break
done
fgc() {
    ((COLOR)) || return 0
    local h=${1#\#}
    [[ ${#h} == 6 ]] || return 0
    printf '\e[38;2;%d;%d;%dm' "0x${h:0:2}" "0x${h:2:2}" "0x${h:4:2}"
}
P="$(fgc "${primary:-#d8a54e}")" S="$(fgc "${secondary:-#7fa29d}")" T3="$(fgc "${tertiary:-#b9727a}")"
G="$(fgc "${color2:-#9aa05e}")" E="$(fgc "${error:-#d4614a}")" D="$(fgc "${fg_dim:-#8c7f6a}")"
F="$(fgc "${foreground:-#e2d4b7}")"
B="" R="" EL=""; ((COLOR)) && B=$'\e[1m' R=$'\e[0m' EL=$'\e[K'
SPIN=(⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏)
NOISE=(░ ▒ ▓ '<' '>' / '\' '|' '*' + '#' % = '~')

BANNER=(
    "┏━┓┏━┓┏━╸╻ ╻   ╺┳┓┏━╸┏━┓╻┏ ╺┳╸┏━┓┏━┓"
    "┣━┫┣┳┛┃  ┣━┫    ┃┃┣╸ ┗━┓┣┻┓ ┃ ┃ ┃┣━┛"
    "╹ ╹╹┗╸┗━╸╹ ╹   ╺┻┛┗━╸┗━┛╹ ╹ ╹ ┗━┛╹  "
)

banner() {
    local frames=14 f r c line out ch col len=${#BANNER[0]}
    ((ANIM)) || frames=1
    ((ANIM)) && printf '\e[?25l'
    for ((f = 1; f <= frames; f++)); do
        for r in 0 1 2; do
            line=${BANNER[r]} out="  "
            for ((c = 0; c < len; c++)); do
                ch=${line:c:1}
                if [[ $ch == " " ]]; then out+=" "; continue; fi
                if ((f < frames && RANDOM % frames >= f)); then
                    out+="$D${NOISE[RANDOM % ${#NOISE[@]}]}"
                else
                    col=$P; ((c * 3 / len == 1)) && col=$S; ((c * 3 / len == 2)) && col=$T3
                    out+="$B$col$ch$R"
                fi
            done
            printf '%s%s'"$EL"'\n' "$out" "$R"
        done
        ((f < frames)) && { sleep 0.03; printf '\e[3A'; }
    done
    ((ANIM)) && printf '\e[?25h'
    printf '  %shyprland · theme presets · liftoff · toolbox · sweep · screensaver%s\n\n' "$D" "$R"
}

type_out() {  # typewriter line, instant when not animating
    local s=$1 i
    if ((ANIM)); then
        for ((i = 0; i < ${#s}; i++)); do printf '%s' "${s:i:1}"; sleep 0.008; done
        printf '\n'
    else
        printf '%s\n' "$s"
    fi
}

section() { printf '\n  %s%s◆%s %s%s%s\n' "$B" "$P" "$R" "$B" "$1" "$R"; }
info()    { printf '    %s%s%s\n' "$D" "$1" "$R"; }
warn()    { printf '    %s!%s %s\n' "$E" "$R" "$1"; }

ask() {  # ask "question" y|n  -> 0 for yes
    local q=$1 def=$2 a hint="[Y/n]"
    [[ $def == n ]] && hint="[y/N]"
    if ((ALL)); then return 0; fi
    if ((YES)); then [[ $def == y ]]; return; fi
    printf '  %s?%s %s %s%s%s ' "$S" "$R" "$q" "$D" "$hint" "$R"
    read -r a </dev/tty || a=""
    a=${a:-$def}
    [[ $a == [yY]* ]]
}

FAILED=()
step() {  # step "label" command args...  (runs in the background with a spinner)
    local label=$1; shift
    if ((DRY)); then
        local cmd="$*"
        ((${#cmd} > 72)) && cmd="${cmd:0:71}…"
        printf '    %s·%s %s %s→ %s%s\n' "$D" "$R" "$label" "$D" "$cmd" "$R"
        return 0
    fi
    printf '\n=== %s (%s)\n$ %s\n' "$label" "$(date +%T)" "$*" >>"$LOG"
    "$@" >>"$LOG" 2>&1 </dev/null &
    local pid=$! t0=$SECONDS i=0 rc
    if ((ANIM)); then
        printf '\e[?25l'
        while kill -0 "$pid" 2>/dev/null; do
            printf '\r    %s%s%s %s %s%ss%s'"$EL"'' "$P" "${SPIN[i++ % 10]}" "$R" "$label" "$D" "$((SECONDS - t0))" "$R"
            sleep 0.1
        done
        printf '\e[?25h'
    fi
    wait "$pid"; rc=$?
    local took=$((SECONDS - t0)) t=""
    ((took >= 60)) && t="$((took / 60))m$((took % 60))s" || t="${took}s"
    if ((rc == 0)); then
        printf '\r    %s✓%s %s %s%s%s'"$EL"'\n' "$G" "$R" "$label" "$D" "$t" "$R"
    else
        printf '\r    %s✗%s %s %s(exit %d, from the log:)%s'"$EL"'\n' "$E" "$R" "$label" "$D" "$rc" "$R"
        tail -n 6 "$LOG" | sed "s/^/        /"
        FAILED+=("$label")
    fi
    return "$rc"
}

pkgs() { grep -v '^\s*#' "$1" | tr -s ' \n' '\n' | grep . ; }

# ── checks ─────────────────────────────────────────────────────────────────
clear_ok() { ((ANIM)) && printf '\e[2J\e[H'; }
clear_ok
printf '\n'
banner

if ((EUID == 0)); then
    warn "run this as your normal user, not root (it asks for sudo when it needs it)"
    exit 1
fi
if [[ ! -f /etc/arch-release ]] && ((!DRY)); then
    warn "this is made for Arch Linux (no /etc/arch-release here)"
    exit 1
fi
[[ -d $SRC ]] || { warn "can't find $SRC, run this from inside the repo"; exit 1; }
mkdir -p "$(dirname "$LOG")"
((DRY)) && info "dry run: nothing will be changed"

# ── questions (all up front, so it can run unattended afterwards) ─────────
DO_PKGS=1 DO_APPS=0 DO_MULTILIB=0 DO_GPU=0 DO_LY=0 DO_FREECAD=0 DO_DOTS_REPO=0
GPU_PKGS=() GPU_NOTE=""
if [[ $ONLY == dotfiles ]]; then
    DO_PKGS=0
else
    section "a few questions"
    ask "install my apps too (browsers, KiCad, OBS, Steam, slicers...)" y && DO_APPS=1
    if ((DO_APPS)) && ! grep -q '^\[multilib\]' /etc/pacman.conf 2>/dev/null; then
        ask "turn on the multilib repo (Steam and the 32-bit game libraries need it)" y && DO_MULTILIB=1
    fi
    # graphics: look at PCI display devices (class 0x03xxxx) by vendor
    for dev in /sys/bus/pci/devices/*; do
        [[ $(cat "$dev/class" 2>/dev/null) == 0x03* ]] || continue
        case $(cat "$dev/vendor") in
            0x1002) GPU_PKGS+=(mesa vulkan-radeon) ;;
            0x8086) GPU_PKGS+=(mesa vulkan-intel intel-media-driver) ;;
            0x10de) GPU_NOTE="NVIDIA card found: install nvidia-open (or nvidia-open-dkms) yourself, it depends on your kernel" ;;
        esac
    done
    if ((${#GPU_PKGS[@]})); then
        if ((DO_APPS)) && { ((DO_MULTILIB)) || grep -q '^\[multilib\]' /etc/pacman.conf; }; then
            [[ " ${GPU_PKGS[*]} " == *" vulkan-radeon "* ]] && GPU_PKGS+=(lib32-mesa lib32-vulkan-radeon)
            [[ " ${GPU_PKGS[*]} " == *" vulkan-intel "* ]] && GPU_PKGS+=(lib32-mesa lib32-vulkan-intel)
        fi
        mapfile -t GPU_PKGS < <(printf '%s\n' "${GPU_PKGS[@]}" | sort -u)
        ask "install graphics drivers for this PC (${GPU_PKGS[*]})" y && DO_GPU=1
    fi
    [[ -n $GPU_NOTE ]] && warn "$GPU_NOTE"
    if [[ ! -e /etc/systemd/system/display-manager.service ]] && ! systemctl is-enabled -q ly@tty1.service 2>/dev/null; then
        ask "use the ly login screen on tty1" y && DO_LY=1
    fi
    ((DO_APPS)) && ask "download FreeCAD weekly now and keep it updated daily (~1 GB)" n && DO_FREECAD=1
fi
[[ -d $HOME/.dotfiles ]] || { ask "track the configs in a bare git repo at ~/.dotfiles (the 'dots' command)" y && DO_DOTS_REPO=1; }

# ── the plan ───────────────────────────────────────────────────────────────
section "the plan"
n_files=$(find "$SRC" -type f | wc -l)
((DO_PKGS)) && info "desktop packages: $(pkgs "$PKG/desktop.txt" | wc -l) from the repos, $(pkgs "$PKG/desktop-aur.txt" | wc -l) from the AUR (builds yay first if needed)"
((DO_APPS)) && info "apps: $(pkgs "$PKG/apps.txt" | wc -l) from the repos, $(pkgs "$PKG/apps-aur.txt" | wc -l) from the AUR"
((DO_MULTILIB)) && info "multilib: uncomment it in /etc/pacman.conf"
((DO_GPU)) && info "graphics: ${GPU_PKGS[*]}"
info "configs + scripts: $n_files files into your home folder (yours backed up first)"
info "theme wallpapers: Omarchy's, downloaded from github.com/basecamp/omarchy"
((DO_PKGS)) && info "services: NetworkManager, bluetooth$( ((DO_LY)) && echo ", ly login screen")$( ((DO_APPS)) && echo ", printing, mpd")"
((DO_FREECAD)) && info "FreeCAD weekly + daily update timer"
((DO_DOTS_REPO)) && info "~/.dotfiles bare repo with a first commit"
printf '\n'
if ((!YES && !DRY)); then
    ask "go" y || { info "nothing changed. bye!"; exit 0; }
fi

# sudo once, then keep it fresh while long AUR builds run
if ((DO_PKGS && !DRY)); then
    sudo -v || { warn "needs sudo for packages"; exit 1; }
    while kill -0 $$ 2>/dev/null; do sudo -n true 2>/dev/null; sleep 50; done &
    KEEPALIVE=$!
    trap 'kill $KEEPALIVE 2>/dev/null' EXIT
fi

# ── packages ───────────────────────────────────────────────────────────────
PACMAN=(sudo pacman -S --needed --noconfirm --ask=4)
YAY=(yay -S --needed --noconfirm --answerdiff None --answerclean None --removemake)

build_yay() {
    local tmp; tmp="$(mktemp -d)"
    git clone --depth 1 https://aur.archlinux.org/yay-bin.git "$tmp/yay-bin" &&
        (cd "$tmp/yay-bin" && makepkg -si --noconfirm)
    local rc=$?; rm -rf "$tmp"; return $rc
}
enable_multilib() {
    sudo sed -i '/^#\[multilib\]/,/^#Include/ s/^#//' /etc/pacman.conf && sudo pacman -Sy --noconfirm
}

if ((DO_PKGS)); then
    section "packages"
    ((DO_MULTILIB)) && step "turning on multilib" enable_multilib
    step "updating the system" sudo pacman -Syu --noconfirm
    mapfile -t list < <(pkgs "$PKG/desktop.txt")
    step "desktop packages (${#list[@]})" "${PACMAN[@]}" "${list[@]}"
    ((DO_GPU)) && step "graphics drivers" "${PACMAN[@]}" "${GPU_PKGS[@]}"
    command -v yay >/dev/null || step "building yay (AUR helper)" build_yay
    mapfile -t list < <(pkgs "$PKG/desktop-aur.txt")
    step "desktop AUR packages (${#list[@]})" "${YAY[@]}" "${list[@]}"
    if ((DO_APPS)); then
        mapfile -t list < <(pkgs "$PKG/apps.txt")
        step "apps (${#list[@]})" "${PACMAN[@]}" "${list[@]}"
        mapfile -t list < <(pkgs "$PKG/apps-aur.txt")
        step "AUR apps (${#list[@]}, building can take a while)" "${YAY[@]}" "${list[@]}"
    fi
    for t in $(pkgs "$PKG/uv-tools.txt"); do
        step "uv tool: $t" uv tool install --upgrade "$t"
    done
fi

# ── configs + scripts ──────────────────────────────────────────────────────
section "configs + scripts"
COPIED=0 BACKED=0
install_files() {
    local src rel dst tmp
    tmp="$(mktemp)"
    while IFS= read -r -d '' src; do
        rel=${src#"$SRC/"}
        dst="$HOME/$rel"
        if grep -qIF __HOME__ "$src"; then
            sed "s|__HOME__|$HOME|g" "$src" >"$tmp"
        else
            cp "$src" "$tmp"
        fi
        if [[ -e $dst ]] && ! cmp -s "$tmp" "$dst"; then
            mkdir -p "$BACKUP/$(dirname "$rel")"
            cp -a "$dst" "$BACKUP/$rel"
            BACKED=$((BACKED + 1))
        fi
        mkdir -p "$(dirname "$dst")"
        cp "$tmp" "$dst"
        chmod --reference="$src" "$dst"
        COPIED=$((COPIED + 1))
        if ((ANIM)); then  # a little progress bar
            local w=30 k=$((COPIED * 30 / n_files))
            printf '\r    %s%s%s%s%s %s%d/%d%s'"$EL"'' "$P" "$(printf '▰%.0s' $(seq 1 $((k > 0 ? k : 1))))" "$D" \
                "$(printf '▱%.0s' $(seq 1 $((w - k > 0 ? w - k : 1))))" "$R" "$D" "$COPIED" "$n_files" "$R"
            sleep 0.004
        fi
    done < <(find "$SRC" -type f -print0 | sort -z)
    rm -f "$tmp"
    printf '\r'"$EL"''
}
if ((DRY)); then
    would=0
    while IFS= read -r -d '' src; do
        rel=${src#"$SRC/"}
        [[ -e $HOME/$rel ]] && would=$((would + 1))
    done < <(find "$SRC" -type f -print0)
    info "would copy $n_files files; $would already exist here and would be backed up if different"
else
    install_files
    printf '    %s✓%s %d files in place' "$G" "$R" "$COPIED"
    ((BACKED)) && printf ' %s(%d of yours backed up to %s)%s' "$D" "$BACKED" "${BACKUP/#$HOME/\~}" "$R"
    printf '\n'
fi

fetch_omarchy() {
    local name file dir url
    for name in "${!OMARCHY_BG[@]}"; do
        dir="$HOME/.local/share/theme-presets/$name/backgrounds"
        mkdir -p "$dir"
        for file in ${OMARCHY_BG[$name]}; do
            [[ -s $dir/$file ]] && continue
            url="https://raw.githubusercontent.com/basecamp/omarchy/$OMARCHY_REV/themes/$name/backgrounds/$file"
            curl -fsSL --retry 2 -o "$dir/$file" "$url" || { rm -f "$dir/$file"; echo "failed: $url"; return 1; }
        done
    done
}
step "Omarchy theme wallpapers" fetch_omarchy
[[ -x $HOME/.local/bin/theme ]] && step "theme picker previews" "$HOME/.local/bin/theme" previews

# ── services ───────────────────────────────────────────────────────────────
if ((DO_PKGS)); then
    section "services"
    step "network + bluetooth" sudo systemctl enable NetworkManager.service bluetooth.service
    if ((DO_LY)); then
        step "ly login screen" bash -c 'sudo systemctl disable getty@tty1.service; sudo systemctl enable ly@tty1.service'
    fi
    if ((DO_APPS)); then
        step "printing" sudo systemctl enable cups.service
        step "music daemon (mpd)" systemctl --user enable mpd.service
    fi
    if ((DO_FREECAD)); then
        step "FreeCAD weekly (big download)" "$HOME/.local/bin/freecad-update"
        step "daily FreeCAD update timer" systemctl --user enable freecad-update.timer
    fi
fi

dots_repo() {
    local git=(git --git-dir="$HOME/.dotfiles" --work-tree="$HOME")
    git init -q --bare "$HOME/.dotfiles" &&
        "${git[@]}" config status.showUntrackedFiles no &&
        (cd "$SRC" && find . -type f ! -path './.local/share/theme-presets/*' -printf '%P\0') |
        (cd "$HOME" && xargs -0 "${git[@]}" add) &&
        if git config --global user.email >/dev/null; then
            "${git[@]}" commit -q -m "Baseline from arch-desktop"
        else
            "${git[@]}" -c user.name="$USER" -c user.email="$USER@$(uname -n)" commit -q -m "Baseline from arch-desktop"
        fi
}
((DO_DOTS_REPO)) && { section "dotfiles repo"; step "~/.dotfiles with a first commit" dots_repo; }

# ── done ───────────────────────────────────────────────────────────────────
printf '\n'
if ((${#FAILED[@]})); then
    printf '  %s%s╳ finished with %d problem(s):%s %s\n' "$B" "$E" "${#FAILED[@]}" "$R" "${FAILED[*]}"
    info "details in ${LOG/#$HOME/\~} — fix and run ./install.sh again, it picks up where it left off"
    exit 1
fi
((DRY)) && { printf '  %s%s✓ dry run done%s\n\n' "$B" "$G" "$R"; exit 0; }

c1=$P c2=$S
printf '  %s' "$B$F"; type_out "▸  ready for liftoff"; printf '%s' "$R"
printf '  %s╭──────────────────────────────────────────────────────╮%s\n' "$c1" "$R"
for line in \
    "reboot, log in, pick Hyprland" \
    "SUPER+SPACE   apps (liftoff)" \
    "SUPER+T       every installed command (toolbox)" \
    "SUPER+SHIFT+T theme picker" \
    "SUPER+K       all the keybinds"; do
    printf '  %s│%s   %s%-51s%s%s│%s\n' "$c1" "$R" "$c2" "$line" "$R" "$c1" "$R"
done
printf '  %s╰──────────────────────────────────────────────────────╯%s\n' "$c1" "$R"
((BACKED)) && info "your old files: ${BACKUP/#$HOME/\~}"
info "log: ${LOG/#$HOME/\~}"
printf '\n'
