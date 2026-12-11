#
# ~/.bashrc
#

# If not running interactively, don't do anything
[[ $- != *i* ]] && return

# ble.sh: live colouring + ghost suggestions as you type (attached at the bottom)
[[ -f ~/.local/share/blesh/ble.sh ]] && source -- ~/.local/share/blesh/ble.sh --noattach

alias grep='grep --color=auto'
PS1='[\u@\h \W]\$ '

export PATH="$HOME/.local/bin:$PATH"

alias aider-local='OLLAMA_API_BASE=http://127.0.0.1:11434 aider --model ollama_chat/qwen2.5-coder:7b'

# --- nicer shell (each line is skipped if the tool isn't installed) -------
HISTSIZE=50000; HISTFILESIZE=100000; HISTCONTROL=ignoreboth:erasedups
shopt -s histappend checkwinsize autocd cdspell

if command -v eza >/dev/null; then
    alias ls='eza --icons=auto --group-directories-first'
    alias ll='eza -l --icons=auto --group-directories-first --git'
    alias la='eza -la --icons=auto --group-directories-first --git'
    alias tree='eza --tree --icons=auto'
else
    alias ls='ls --color=auto'
fi
command -v bat >/dev/null && alias cat='bat --paging=never --style=plain'
command -v btop >/dev/null && alias top='btop'

# fzf: Ctrl+R history search, Ctrl+T file picker, Alt+C cd into a folder
[[ ! ${BLE_VERSION-} ]] && command -v fzf >/dev/null && eval "$(fzf --bash)"   # ble.sh loads its own fzf bindings (~/.blerc)
# fzf colours/pointer follow the desktop theme (written by apply-theme.sh)
[[ -f ~/.config/theme/fzf.conf ]] && export FZF_DEFAULT_OPTS_FILE=~/.config/theme/fzf.conf
# zoxide: `z frog` jumps to the most-used folder matching "frog", `zi` picks one
command -v zoxide >/dev/null && eval "$(zoxide init bash)"   # (~/.blerc adds the ble.sh glue)

# dotfiles: bare repo in ~/.dotfiles tracking hypr/waybar/theme/... configs
alias dots='git --git-dir=$HOME/.dotfiles --work-tree=$HOME'

command -v starship >/dev/null && eval "$(starship init bash)"

# greeting: hostname banner glitching in, once per kitty window (not in nested shells)
if [[ -z $HELLO_DONE && $TERM == xterm-kitty && -x ~/.local/bin/hello ]]; then
    export HELLO_DONE=1
    ~/.local/bin/hello
fi

# keep last
[[ ${BLE_VERSION-} ]] && ble-attach
