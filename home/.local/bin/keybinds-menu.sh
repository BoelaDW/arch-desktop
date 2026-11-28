#!/usr/bin/env bash
# SUPER+K cheatsheet: reads every hl.bind(...) straight from hyprland.lua, so
# it can't drift from the real config. A trailing `-- comment` on a bind line
# is used as its label; binds without one get a label from describe() below.
set -euo pipefail
exec python3 -I - "$HOME/.config/hypr/hyprland.lua" <<'PY' |
import re, sys

BIND = re.compile(r'hl\.bind\((?P<key>.+?),\s*(?P<act>hl\.dsp\..*?)\)\s*(?:,\s*\{[^}]*\}\s*\))?\s*(?:--\s*(?P<note>.*))?$')

def key_name(k):
    k = k.replace('mainMod .. " + " .. key', 'SUPER + [1-0]')
    k = k.replace('mainMod .. " + SHIFT + " .. key', 'SUPER + SHIFT + [1-0]')
    k = k.replace('mainMod .. " + ', 'SUPER + ')
    return k.replace('"', '').replace('mouse:272', 'LMB').replace('mouse:273', 'RMB').strip()

def describe(action):
    """Turn a raw action like 'hl.dsp.exec_cmd("firefox")' into a short label."""
    # TODO(human)
    return action.removeprefix("hl.dsp.")

for line in open(sys.argv[1]):
    line = line.strip()
    if line.startswith("--"):
        continue
    m = BIND.search(line)
    if not m:
        continue
    label = m["note"] or describe(m["act"])
    print(f"{key_name(m['key']):<26} {label}")
PY
rofi -dmenu -i -p "keybinds" -theme-str 'window {width: 700px;} listview {lines: 15;}'
